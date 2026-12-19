"""MEZON Customer & Debt 360.

Read-only, tenant-scoped CRM reporting. Financial ledger data is never
modified, and branch-level debt allocation is intentionally not inferred:
debt repayments in the existing schema are store-wide, not branch-linked.
"""
from fastapi import Depends, Query, Request

def install(app):
    from server import connection, allrows, onerow, get_user, store_from, require_feature, http

    @app.get("/api/customer360")
    def customer360_list(request: Request, user=Depends(get_user),
                         q: str = Query("", max_length=100),
                         offset: int = Query(0, ge=0),
                         limit: int = Query(40, ge=1, le=100)):
        with connection() as db:
            store = store_from(request, user, db, ["owner", "manager", "seller"])
            require_feature(db, store, "debts")
            sid = store["id"]
            # All amounts are store-scoped; voided sales and their returns are excluded.
            items = allrows(db, """
                SELECT c.id, c.name, c.phone, c.address, c.customer_type, c.created_at,
                       COALESCE((
                           SELECT SUM(s.debt) FROM sales s
                           WHERE s.store_id=c.store_id AND s.customer_id=c.id
                           AND NOT EXISTS(SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=s.id)
                       ),0) AS total_debt,
                       COALESCE((
                           SELECT SUM(p.amount) FROM debt_payments p
                           WHERE p.store_id=c.store_id AND p.customer_id=c.id
                       ),0) AS total_paid,
                       COALESCE((
                           SELECT SUM(r.credit_reduction) FROM sale_returns r
                           WHERE r.store_id=c.store_id AND r.customer_id=c.id
                           AND NOT EXISTS(SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=r.sale_id)
                       ),0) AS return_credit,
                       (SELECT COUNT(*) FROM sales s WHERE s.store_id=c.store_id AND s.customer_id=c.id
                        AND NOT EXISTS(SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=s.id)) AS sale_count
                FROM customers c WHERE c.store_id=?
                AND (LOWER(c.name) LIKE ? ESCAPE '!' OR LOWER(c.phone) LIKE ? ESCAPE '!')
                ORDER BY c.name, c.id
                LIMIT ? OFFSET ?
            """, (sid, "%" + q.lower().replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%",
                  "%" + q.lower().replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%",
                  limit, offset))
            for item in items:
                item["remaining"] = round(float(item["total_debt"] or 0)
                                          - float(item["total_paid"] or 0)
                                          - float(item["return_credit"] or 0), 2)
            return {"items": items, "limit": limit, "offset": offset,
                    "scope": "store", "currency": "UZS",
                    "notice": "To'lovlar filialga emas, do'konga bog'langan."}

    @app.get("/api/customer360/{customer_id}")
    def customer360_detail(customer_id: str, request: Request, user=Depends(get_user),
                           limit: int = Query(100, ge=1, le=200),
                           offset: int = Query(0, ge=0)):
        with connection() as db:
            store = store_from(request, user, db, ["owner", "manager", "seller"])
            require_feature(db, store, "debts")
            sid = store["id"]
            customer = onerow(db, """
                SELECT id,name,phone,address,customer_type,created_at,tag,notes,credit_limit
                FROM customers WHERE store_id=? AND id=?
            """, (sid, customer_id))
            if customer is None:
                http(404, "Mijoz topilmadi")

            totals = onerow(db, """
                SELECT
                (SELECT COALESCE(SUM(s.debt),0) FROM sales s
                 WHERE s.store_id=? AND s.customer_id=?
                 AND NOT EXISTS(SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=s.id)) AS issued,
                (SELECT COALESCE(SUM(p.amount),0) FROM debt_payments p
                 WHERE p.store_id=? AND p.customer_id=?) AS paid,
                (SELECT COALESCE(SUM(r.credit_reduction),0) FROM sale_returns r
                 WHERE r.store_id=? AND r.customer_id=?
                 AND NOT EXISTS(SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=r.sale_id)) AS returned
            """, (sid, customer_id, sid, customer_id, sid, customer_id))
            issued = round(float(totals["issued"] or 0), 2)
            paid = round(float(totals["paid"] or 0), 2)
            returned = round(float(totals["returned"] or 0), 2)

            # Unified chronological ledger; payment date and return date are real records.
            events = allrows(db, """
                SELECT id, created_at, 'sale' AS kind, debt AS amount, branch_id,
                       subtotal AS gross, method,cash_paid,card_paid,debt
                FROM sales s WHERE store_id=? AND customer_id=?
                  AND NOT EXISTS(SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=s.id)
                UNION ALL
                SELECT id, created_at, 'payment' AS kind, -amount AS amount, NULL AS branch_id,
                       NULL AS gross, method,COALESCE(cash_paid,CASE WHEN method='cash' THEN amount ELSE 0 END),COALESCE(card_paid,CASE WHEN method='card' THEN amount ELSE 0 END),NULL
                FROM debt_payments WHERE store_id=? AND customer_id=?
                UNION ALL
                SELECT id, created_at, 'return' AS kind, -credit_reduction AS amount,
                       NULL AS branch_id, NULL AS gross, NULL AS method,NULL,NULL,NULL
                FROM sale_returns r WHERE store_id=? AND customer_id=?
                  AND NOT EXISTS(SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=r.sale_id)
                  AND credit_reduction>0
                ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?
            """, (sid, customer_id, sid, customer_id, sid, customer_id, limit, offset))
            return {"customer": customer,
                    "totals": {"issued": issued, "paid": paid, "return_credit": returned,
                               "remaining": round(issued-paid-returned, 2)},
                    "events": events, "limit": limit, "offset": offset,
                    "currency": "UZS", "scope": "store",
                    "notice": "Filial qarzi alohida hisoblanmaydi: to'lovlar butun do'konga tegishli."}
