"""Read-only internal receipt archive. No new financial or inventory mutations."""
from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import get_db
from . import models as m

def install(app):
    from .main import tenant_user, allowed, own, receipt_info, fail
    from .business30 import PosReceipt
    import json
    from datetime import datetime
    roles=("owner","manager","cashier","accountant")
    dispatch_roles=roles+("warehouse","courier")
    @app.get("/api/v21/receipts")
    def archive(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,*dispatch_roles)
        t=user.tenant_id
        rows=[]
        def add(kind,obj,customer,amount,url):
            rows.append(dict(id=obj.id,kind=kind,customer=customer,amount=amount,created_at=obj.created_at,url=url))
        if user.role in roles:
            for pos in db.scalars(select(PosReceipt).where(PosReceipt.tenant_id==t).limit(1000)):
                doc=json.loads(pos.receipt_json)
                rows.append(dict(id=pos.id,kind="Express POS",customer=doc["customer"]["name"],amount=doc["total"],created_at=datetime.fromisoformat(doc["created_at"]),url="/api/v30/pos/"+pos.id+"/receipt"))
            orders=list(db.scalars(select(m.Order).where(m.Order.tenant_id==t).order_by(m.Order.created_at.desc()).limit(300)))
            for o in orders:
                customer=own(db,m.Customer,o.customer_id,t).name
                path="/api/orders/"+o.id
                add("Bekor qilingan buyurtma" if o.status=="cancelled" else "Savdo" if o.status=="delivered" else "Buyurtma",o,customer,o.qty*o.unit_price,path+"/receipt")
                for model,kind,suffix in ((m.Payment,"To‘lov / avans","payments"),(m.ReturnRecord,"Qaytarish","returns"),(m.Refund,"Pul qaytarish","refunds")):
                    for x in db.scalars(select(model).where(model.tenant_id==t,model.order_id==o.id)):
                        add(kind,x,customer,x.amount,path+"/"+suffix+"/"+x.id+"/receipt")
        q=select(m.ShopDispatch).where(m.ShopDispatch.tenant_id==t)
        if user.role=="courier":q=q.where(m.ShopDispatch.driver_id==user.id)
        for d in db.scalars(q.order_by(m.ShopDispatch.created_at.desc()).limit(300)):
            customer=own(db,m.Customer,d.customer_id,t).name
            path="/api/v21/dispatches/"+d.id
            add("Mahsulot berish",d,customer,d.qty*d.unit_price,path+"/receipt")
            for e in db.scalars(select(m.DispatchEvent).where(m.DispatchEvent.tenant_id==t,m.DispatchEvent.dispatch_id==d.id)):
                add({"sold":"Do‘kon savdosi","return":"Do‘kon qaytarishi","paid":"Qarz to‘lovi"}.get(e.kind,e.kind),e,customer,e.amount,path+"/events/"+e.id+"/receipt")
        rows.sort(key=lambda x:x["created_at"].isoformat(),reverse=True)
        return rows[:1000]

    def dispatch_doc(db,user,dispatch_id,event_id=None):
        allowed(user,*dispatch_roles)
        d=own(db,m.ShopDispatch,dispatch_id,user.tenant_id)
        if user.role=="courier" and d.driver_id!=user.id:fail(403,"Ruxsat yo‘q")
        tenant=db.get(m.Tenant,user.tenant_id)
        customer=own(db,m.Customer,d.customer_id,user.tenant_id)
        product=own(db,m.Product,d.product_id,user.tenant_id)
        title="Mahsulot berish";rid=d.id;stamp=d.created_at
        rows=[["Mahsulot",product.name],["Tarqatish raqami",d.id[:8].upper()],["Birlik narxi",str(d.unit_price)+" so‘m"]]
        if event_id:
            e=own(db,m.DispatchEvent,event_id,user.tenant_id)
            if e.dispatch_id!=d.id:fail(404,"Harakat topilmadi")
            rid=e.id;stamp=e.created_at
            title={"sold":"Do‘kon savdosi","return":"Qaytarish","paid":"Qarz to‘lovi"}.get(e.kind,"Tarqatish harakati")
            if e.kind!="paid":rows.append(["Miqdor",str(e.qty)+" dona"])
            rows.extend([["Amal summasi",str(e.amount)+" so‘m"],["Izoh",e.note or "—"]])
        else:
            rows.extend([["Berilgan",str(d.qty)+" dona"],["Mahsulot qiymati",str(d.qty*d.unit_price)+" so‘m"]])
        paid_events=list(db.scalars(select(m.DispatchEvent).where(m.DispatchEvent.tenant_id==user.tenant_id,m.DispatchEvent.dispatch_id==d.id,m.DispatchEvent.kind=="paid")))
        if event_id and e.kind=="paid":paid_events=[e]
        elif event_id:paid_events=[]
        if paid_events:
            splits=[db.get(m.DispatchPaymentSplit,x.id) for x in paid_events]
            rows.extend([["Naqd (qayd etilgan)",str(sum(x.cash for x in splits if x and x.tenant_id==user.tenant_id))+" so‘m"],["Karta (qayd etilgan)",str(sum(x.card for x in splits if x and x.tenant_id==user.tenant_id))+" so‘m"],["Avvalgi turi aniqlanmagan to‘lov",str(sum(x.amount for x,y in zip(paid_events,splits) if y is None))+" so‘m"]])
        rows.extend([["Joriy sotilgan",str(d.sold_qty)+" dona"],["Joriy qaytgan",str(d.returned_qty)+" dona"],["Joriy to‘langan",str(d.paid)+" so‘m"],["Joriy qarz",str(d.sold_qty*d.unit_price-d.paid)+" so‘m"]])
        return dict(document_type="INTERNAL_RECEIPT_NOT_FISCAL",title=title,id=rid,created_at=stamp,tenant=tenant.name,customer={"name":customer.name},rows=rows,message="Ichki hisob hujjati. Fiskal chek emas. Joriy qoldiqlar qayta chop etilganda yangilanadi.")
    @app.get("/api/v21/dispatches/{dispatch_id}/receipt")
    def dispatch_receipt(dispatch_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        return dispatch_doc(db,user,dispatch_id)
    @app.get("/api/v21/dispatches/{dispatch_id}/events/{event_id}/receipt")
    def event_receipt(dispatch_id:str,event_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        return dispatch_doc(db,user,dispatch_id,event_id)
