"""MEZON -> AI limited read-only bridge, explicitly scoped to one store.
Do not expose the existing /api/bootstrap data to AI agents.
Never enable in production without the store owner's authorization.
"""
import os
import hmac
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException, Header, Response

def install(app):
    from server import connection, onerow, allrows, LOCAL_TZ

    def authorize(authorization: str):
        token = os.getenv("MEZON_AI_READ_TOKEN", "").strip()
        store_id = os.getenv("MEZON_AI_READ_STORE_ID", "").strip()
        if len(token) < 32 or not store_id:
            raise HTTPException(503, "MEZON AI read bridge is not configured")
        if not hmac.compare_digest("Bearer " + token, authorization or ""):
            raise HTTPException(401, "A scoped MEZON AI bearer credential is required")
        return store_id

    def no_cache(response: Response):
        response.headers["Cache-Control"]="no-store, private"
        response.headers["X-Content-Type-Options"]="nosniff"

    @app.get("/api/ai/v1/summary")
    def ai_summary(response: Response, authorization: str = Header(default="")):
        sid = authorize(authorization)
        no_cache(response)
        local = datetime.now(LOCAL_TZ)
        midnight = local.replace(hour=0,minute=0,second=0,microsecond=0)
        start = midnight.astimezone(timezone.utc).isoformat(timespec="seconds")
        end = (midnight + timedelta(days=1)).astimezone(timezone.utc).isoformat(timespec="seconds")
        with connection() as db:
            store = onerow(db, "SELECT id,name,status FROM stores WHERE id=?", (sid,))
            if not store or store["status"] != "active":
                raise HTTPException(403,"The authorized store is unavailable")
            sales = onerow(db,"""SELECT COUNT(*) AS n, COALESCE(SUM(subtotal),0) AS gross
                FROM sales WHERE store_id=? AND created_at>=? AND created_at<?
                AND NOT EXISTS (SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=sales.id)""",(sid,start,end))
            refunds = onerow(db,"""SELECT COALESCE(SUM(total),0) AS total FROM sale_returns
                WHERE store_id=? AND created_at>=? AND created_at<?
                AND NOT EXISTS (SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=sale_returns.sale_id)""",(sid,start,end))
            inventory = onerow(db,"""SELECT COUNT(*) AS products,
                  COALESCE(SUM(CASE WHEN min_stock>0 AND stock<=min_stock THEN 1 ELSE 0 END),0) AS low_stock
                  FROM products WHERE store_id=? AND active=1""",(sid,))
        return {"store_name":store["name"],"local_date":midnight.date().isoformat(),
                "currency":"UZS","sales_count":int(sales["n"]),
                "net_sales":round(float(sales["gross"])-float(refunds["total"]),2),
                "active_products":int(inventory["products"]),
                "low_stock_products":int(inventory["low_stock"]),
                "read_only":True}

    @app.get("/api/ai/v1/low-stock")
    def ai_low_stock(response: Response, authorization: str = Header(default="")):
        sid = authorize(authorization)
        no_cache(response)
        with connection() as db:
            store=onerow(db,"SELECT id,status FROM stores WHERE id=?",(sid,))
            if not store or store["status"]!="active":
                raise HTTPException(403,"The authorized store is unavailable")
            rows=allrows(db,"""SELECT name,unit,stock,min_stock FROM products
                WHERE store_id=? AND active=1 AND min_stock>0 AND stock<=min_stock
                ORDER BY stock ASC,name ASC LIMIT 25""",(sid,))
        return {"items":[{"name":r["name"],"unit":r["unit"],
                          "stock":r["stock"],"min_stock":r["min_stock"]} for r in rows],
                "limit":25,"read_only":True}
