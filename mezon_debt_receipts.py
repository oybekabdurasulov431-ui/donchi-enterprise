"""MEZON: customer debt statement for all store types.

All figures are calculated server-side within the authorized store.
Receipts describe the current outstanding balance, not a historical snapshot.
"""
from fastapi import Depends, Request
from server import app, connection, store_from, get_user, onerow, require_feature, http

def debt_statement(db, sid, customer_id):
    customer=onerow(db,"SELECT id,name,phone FROM customers WHERE id=? AND store_id=?",(customer_id,sid))
    if not customer: http(404,"Mijoz topilmadi")
    total=onerow(db, """SELECT COALESCE(SUM(s.debt),0) AS value FROM sales s
        WHERE s.store_id=? AND s.customer_id=?
        AND NOT EXISTS (SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=s.id)""",(sid,customer_id))["value"]
    paid=onerow(db,"SELECT COALESCE(SUM(amount),0) AS value FROM debt_payments WHERE store_id=? AND customer_id=?",(sid,customer_id))["value"]
    reduced=onerow(db, """SELECT COALESCE(SUM(r.credit_reduction),0) AS value FROM sale_returns r
        WHERE r.store_id=? AND r.customer_id=?
        AND NOT EXISTS (SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=r.sale_id)""",(sid,customer_id))["value"]
    gross=round(float(total or 0),2)
    payments=round(float(paid or 0),2)
    returned=round(float(reduced or 0),2)
    return {"customer_id":customer_id,"customer_name":customer["name"],"customer_phone":customer["phone"],
      "total_debt":gross,"total_paid":payments,"returns_reduction":returned,
      "remaining":round(max(0,gross-payments-returned),2),
      "note":"Jami qarz = nasiya savdolari, chegirilgan qaytarishlardan va to‘lovlardan oldingi summa."}

@app.get("/api/debts/receipt-summary/{customer_id}")
def get_debt_receipt(customer_id:str,request:Request,user=Depends(get_user)):
    with connection() as db:
        store=store_from(request,user,db,allowed=["owner","manager","seller"])
        require_feature(db,store,"debts")
        return debt_statement(db,store["id"],customer_id)

@app.get("/api/debts/payments/{payment_id}/receipt")
def get_debt_payment_receipt(payment_id:str,request:Request,user=Depends(get_user)):
    with connection() as db:
        store=store_from(request,user,db,allowed=["owner","manager","seller"])
        require_feature(db,store,"debts")
        pay=onerow(db, """SELECT id,customer_id,amount,method,cash_paid,card_paid,created_at
            FROM debt_payments WHERE id=? AND store_id=?""",(payment_id,store["id"]))
        if not pay: http(404,"To‘lov topilmadi")
        return {"payment":{"id":pay["id"],"amount":round(float(pay["amount"]),2),
              "method":pay["method"],"cash_paid":pay["cash_paid"],"card_paid":pay["card_paid"],"created_at":pay["created_at"]},
            "store_name":store["name"],
            "summary":debt_statement(db,store["id"],pay["customer_id"])}
