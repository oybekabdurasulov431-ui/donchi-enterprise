"""QANDOLAT 3.0 additive POS and operational views. All mutations share the existing order ledger."""
import json
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from uuid import UUID
from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import String, Text, UniqueConstraint, select
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as m

TZ=ZoneInfo("Asia/Tashkent")

class PosReceipt(Base):
    __tablename__="qp30_pos_receipts"
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    request_key:Mapped[str]=mapped_column(String(36))
    request_json:Mapped[str]=mapped_column(Text)
    receipt_json:Mapped[str]=mapped_column(Text)
    __table_args__=(UniqueConstraint("tenant_id","request_key"),)

class PosLine(BaseModel):
    product_id:str=Field(min_length=1,max_length=36)
    qty:int=Field(gt=0,le=100000)
    unit_price:int=Field(ge=0,le=100000000)
    sale_unit:str|None=Field(None,pattern="^(dona|kg|quti|patnis)$")
    units_per_sale:int|None=Field(None,ge=1,le=100000)

class PosInput(BaseModel):
    request_key:UUID
    customer_id:str=Field(min_length=1,max_length=36)
    lines:list[PosLine]=Field(min_length=1,max_length=100)
    cash:int=Field(0,ge=0,le=1000000000000)
    card:int=Field(0,ge=0,le=1000000000000)

def allocate(lines, cash, card):
    total=sum(x.qty*x.unit_price for x in lines)
    if cash+card>total:raise ValueError("To‘lov savdo summasidan oshdi")
    result=[]
    for x in lines:
        value=x.qty*x.unit_price
        a=min(cash,value);cash-=a
        b=min(card,value-a);card-=b
        result.append((a,b))
    return result

def local_day(value):
    if value is None:return None
    if value.tzinfo is None:value=value.replace(tzinfo=timezone.utc)
    return value.astimezone(TZ).date()

def install(app):
    from .main import tenant_user, allowed, own, uid, save, fail, make_audit, order_balance, asdict
    from .features13 import record_cash_movement
    @app.post("/api/v30/pos")
    def sell(p:PosInput,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","cashier")
        t=user.tenant_id
        # Serialize duplicate request keys for the same tenant; do not touch old data.
        tenant=db.scalar(select(m.Tenant).where(m.Tenant.id==t).with_for_update())
        key=str(p.request_key); request=p.model_dump_json(exclude_none=True)
        previous=db.scalar(select(PosReceipt).where(PosReceipt.tenant_id==t,PosReceipt.request_key==key))
        if previous:
            if previous.request_json!=request:fail(409,"Savdo so‘rovi o‘zgargan")
            return json.loads(previous.receipt_json)
        customer=own(db,m.Customer,p.customer_id,t)
        if len({x.product_id for x in p.lines})!=len(p.lines):fail(422,"Bir mahsulotni bitta qatorda kiriting")
        for x in p.lines:
            factor=x.units_per_sale or 1
            if x.qty % factor or (x.sale_unit in (None,"dona") and factor!=1):fail(422,"O‘lchov birligi yoki ombor birligi noto‘g‘ri")
        try:payments=allocate(p.lines,p.cash,p.card)
        except ValueError as exc:fail(422,str(exc))
        products={pid:own(db,m.Product,pid,t,True) for pid in sorted(x.product_id for x in p.lines)}
        for x in p.lines:
            if products[x.product_id].stock+0.00001<x.qty:fail(409,products[x.product_id].name+": qoldiq yetarli emas")
        stamp=datetime.now(timezone.utc)
        rid=uid();rows=[];ids=[]
        for x,(cash,card) in zip(p.lines,payments):
            prod=products[x.product_id]
            prod.stock=round(prod.stock-x.qty,4)
            o=m.Order(id=uid(),tenant_id=t,customer_id=customer.id,product_id=prod.id,qty=x.qty,unit_price=x.unit_price,status="delivered",created_at=stamp)
            db.add(o);db.flush();ids.append(o.id)
            db.add(m.Delivery(id=uid(),tenant_id=t,order_id=o.id,address="POS — joyida savdo",status="delivered",delivered_at=stamp))
            db.add(m.StockMovement(id=uid(),tenant_id=t,kind="product",item_id=prod.id,delta=-x.qty,reason="order:"+o.id,actor_id=user.id))
            for method,amount in (("cash",cash),("card",card)):
                if amount:
                    pay=m.Payment(id=uid(),tenant_id=t,order_id=o.id,amount=amount,method=method,actor_id=user.id,created_at=stamp)
                    db.add(pay)
                    if method=="cash":record_cash_movement(db,user,amount,"order_payment",pay.id)
            factor=x.units_per_sale or 1
            unit=x.sale_unit or "dona"
            rows.append([prod.name,f"{x.qty//factor} {unit} × {x.unit_price*factor:,} = {x.qty*x.unit_price:,} so‘m".replace(","," ")])
        total=sum(x.qty*x.unit_price for x in p.lines)
        rows.extend([["Jami",str(total)+" so‘m"],["Naqd",str(p.cash)+" so‘m"],["Karta",str(p.card)+" so‘m"],["Nasiya",str(total-p.cash-p.card)+" so‘m"]])
        doc=dict(id=rid,title="Tezkor savdo",document_type="INTERNAL_RECEIPT_NOT_FISCAL",tenant=tenant.name,customer={"name":customer.name},created_at=stamp.isoformat(),rows=rows,order_ids=ids,total=total,message="Ichki hisob cheki. Fiskal chek emas. Savdo vaqtidagi qiymatlar.")
        db.add(PosReceipt(id=rid,tenant_id=t,request_key=key,request_json=request,receipt_json=json.dumps(doc,ensure_ascii=False)))
        make_audit(db,user,"POS30_SALE",rid);save(db)
        return doc

    @app.get("/api/v30/pos/{rid}/receipt")
    def receipt(rid:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","cashier","accountant")
        return json.loads(own(db,PosReceipt,rid,user.tenant_id).receipt_json)

    @app.get("/api/v30/shops")
    def shops(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","cashier","accountant")
        t=user.tenant_id
        customers=list(db.scalars(select(m.Customer).where(m.Customer.tenant_id==t)))
        result={c.id:dict(id=c.id,name=c.name,kind=c.customer_type,issued=0,sold=0,returned=0,unsold=0,dispatch_debt=0,order_debt=0,dispatch_paid=0) for c in customers}
        for x in db.scalars(select(m.ShopDispatch).where(m.ShopDispatch.tenant_id==t)):
            r=result.get(x.customer_id)
            if not r:continue
            r["issued"]+=x.qty;r["sold"]+=x.sold_qty;r["returned"]+=x.returned_qty;r["unsold"]+=x.qty-x.sold_qty-x.returned_qty;r["dispatch_paid"]+=x.paid;r["dispatch_debt"]+=x.sold_qty*x.unit_price-x.paid
        for o in db.scalars(select(m.Order).where(m.Order.tenant_id==t,m.Order.status=="delivered")):
            if o.customer_id in result:result[o.customer_id]["order_debt"]+=order_balance(db,o)["remaining"]
        return sorted(result.values(),key=lambda x:x["name"].lower())

    @app.get("/api/v110/shops/{customer_id}/ledger")
    def shop_ledger(customer_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","cashier","accountant")
        t=user.tenant_id
        c=own(db,m.Customer,customer_id,t)
        products={p.id:p.name for p in db.scalars(select(m.Product).where(m.Product.tenant_id==t))}
        dispatches=[]
        orders=[]
        totals=dict(order_debt=0,dispatch_debt=0,order_sales=0,order_paid=0,order_returns=0,order_refunds=0,dispatch_sales=0,dispatch_paid=0)
        for o in db.scalars(select(m.Order).where(m.Order.tenant_id==t,m.Order.customer_id==c.id,m.Order.status=="delivered").order_by(m.Order.created_at.desc())):
            b=order_balance(db,o)
            for a,k in [("order_debt","remaining"),("order_sales","total"),("order_paid","paid"),("order_returns","returned"),("order_refunds","refunded")]:totals[a]+=b[k]
            if len(orders)<200:orders.append(dict(id=o.id,product=products.get(o.product_id,"—"),created_at=o.created_at,**b))
        for d in db.scalars(select(m.ShopDispatch).where(m.ShopDispatch.tenant_id==t,m.ShopDispatch.customer_id==c.id).order_by(m.ShopDispatch.created_at.desc())):
            debt=d.sold_qty*d.unit_price-d.paid
            totals["dispatch_debt"]+=debt
            totals["dispatch_sales"]+=d.sold_qty*d.unit_price
            totals["dispatch_paid"]+=d.paid
            if len(dispatches)<200:dispatches.append(dict(id=d.id,product=products.get(d.product_id,"—"),created_at=d.created_at,issued=d.qty,sold=d.sold_qty,returned=d.returned_qty,unsold=d.qty-d.sold_qty-d.returned_qty,paid=d.paid,debt=debt))
        return dict(customer=c.name,totals=totals,orders=orders,dispatches=dispatches)

    @app.get("/api/v30/calendar")
    def calendar(day:date|None=None,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","cashier","baker","warehouse")
        start=day or datetime.now(TZ).date()
        t=user.tenant_id
        names={x.id:x.name for x in db.scalars(select(m.Product).where(m.Product.tenant_id==t))}
        customers={x.id:x.name for x in db.scalars(select(m.Customer).where(m.Customer.tenant_id==t))}
        result=[]
        for o in db.scalars(select(m.Order).where(m.Order.tenant_id==t,m.Order.status.in_(["new","ready"]))):
            d=local_day(o.requested_for) or local_day(o.created_at)
            if d and start<=d<start+timedelta(days=7):
                result.append(dict(id=o.id,day=d.isoformat(),product=names.get(o.product_id,"—"),customer=customers.get(o.customer_id,"—"),qty=o.qty,status=o.status))
        return sorted(result,key=lambda x:(x["day"],x["product"]))

    @app.get("/api/v30/stock")
    def stock(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","warehouse","baker")
        t=user.tenant_id
        rows={p.id:dict(id=p.id,name=p.name,stock=p.stock,produced=0,sold=0,distributed=0,returned=0) for p in db.scalars(select(m.Product).where(m.Product.tenant_id==t))}
        for b in db.scalars(select(m.Batch).where(m.Batch.tenant_id==t,m.Batch.status=="completed")):
            if b.product_id in rows:rows[b.product_id]["produced"]+=b.qty
        for o in db.scalars(select(m.Order).where(m.Order.tenant_id==t,m.Order.status=="delivered")):
            if o.product_id in rows:rows[o.product_id]["sold"]+=o.qty
        for d in db.scalars(select(m.ShopDispatch).where(m.ShopDispatch.tenant_id==t)):
            if d.product_id in rows:
                rows[d.product_id]["distributed"]+=d.qty;rows[d.product_id]["returned"]+=d.returned_qty;rows[d.product_id]["sold"]+=d.sold_qty
        return sorted(rows.values(),key=lambda x:x["name"].lower())

    def daily_data(day,t,db):
        day=day or datetime.now(TZ).date()
        start=datetime.combine(day,datetime.min.time(),TZ).astimezone(timezone.utc)
        end=start+timedelta(days=1)
        def records(model,field):
            return db.scalars(select(model).where(model.tenant_id==t,field>=start,field<end)).all()
        deliveries=records(m.Delivery,m.Delivery.delivered_at)
        sales=sum(o.qty*o.unit_price for d in deliveries if d.status=="delivered" and (o:=db.get(m.Order,d.order_id)) is not None and o.tenant_id==t and o.status=="delivered")
        events=records(m.DispatchEvent,m.DispatchEvent.created_at)
        dispatch_sales=sum(e.amount for e in events if e.kind=="sold")
        returns=sum(x.amount for x in records(m.ReturnRecord,m.ReturnRecord.created_at))
        payments=records(m.Payment,m.Payment.created_at)
        refunds=records(m.Refund,m.Refund.created_at)
        expenses=db.scalars(select(m.Expense).where(m.Expense.tenant_id==t,m.Expense.spent_on==day.isoformat())).all()
        wages=sum(x.amount for x in records(m.SalaryPayment,m.SalaryPayment.created_at))
        batches=records(m.Batch,m.Batch.completed_at)
        waste=records(m.Waste,m.Waste.created_at)
        return dict(day=day.isoformat(),sales=sales,dispatch_sales=dispatch_sales,returns=returns,net_sales=sales+dispatch_sales-returns,
                    cash=sum(x.amount for x in payments if x.method=="cash"),card=sum(x.amount for x in payments if x.method=="card"),
                    transfer=sum(x.amount for x in payments if x.method=="transfer"),dispatch_paid=sum(e.amount for e in events if e.kind=="paid"),
                    refunds=sum(x.amount for x in refunds),expenses=sum(e.amount for e in expenses),salary_paid=wages,
                    production_material_cost=sum(x.cost_total for x in batches if x.status=="completed"),produced=sum(x.qty for x in batches if x.status=="completed"),
                    waste_estimated=sum(x.estimated_loss for x in waste),new_orders=len(records(m.Order,m.Order.created_at)),
                    note="Savdo va pul tushumi alohida. Ishlab chiqarilgan mahsulot tannarxi sotilgan mahsulot tannarxi emas. Oylik to‘lovi va xarajatlar takrorlanishi mumkin; shu sabab sof foyda avtomatik e’lon qilinmaydi.")

    app.state.unum_daily=daily_data
    @app.get("/api/v30/daily")
    def daily(day:date|None=None,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","accountant")
        return daily_data(day,user.tenant_id,db)

    @app.get("/api/v30/notices")
    def notices(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","accountant")
        now=datetime.now(TZ);day=now.date()
        t=user.tenant_id
        items=[]
        for x in db.scalars(select(m.Ingredient).where(m.Ingredient.tenant_id==t,m.Ingredient.stock<=m.Ingredient.min_stock)):
            items.append({"kind":"stock","title":x.name+" kam qoldi","description":str(x.stock)+" "+x.unit})
        for x in db.scalars(select(m.Order).where(m.Order.tenant_id==t,m.Order.status=="new").order_by(m.Order.created_at.desc()).limit(30)):
            items.append({"kind":"order","title":"Yangi buyurtma #"+x.id[:8],"description":str(x.qty)+" dona"})
        # The daily report becomes visible at 20:00 local time, including after server restart.
        report_day=day if now.hour>=20 else day-timedelta(days=1)
        report=daily(report_day,user,db)
        items.insert(0,{"kind":"daily","title":report_day.isoformat()+" · 20:00 hisobot","description":"Savdo: "+str(report["net_sales"])+" so‘m; xarajat: "+str(report["expenses"])+" so‘m; yangi buyurtma: "+str(report["new_orders"])})
        return {"items":items,"report":report,"note":"Saytdagi hisobot ochilganda yangilanadi; tashqi push yoki Telegram jo‘natmasi emas."}
