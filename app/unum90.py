"""UNUM 9 operational controls. Additive, tenant-scoped tables."""
from datetime import date,datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from fastapi import Depends
from pydantic import BaseModel,Field
from sqlalchemy import String,Integer,Boolean,DateTime,Text,select,func,UniqueConstraint
from sqlalchemy.orm import Mapped,mapped_column,Session
from .db import Base,get_db
from . import models as m
TZ=ZoneInfo("Asia/Tashkent")
def today():return datetime.now(TZ).date()
def tomorrow():return today()+timedelta(days=1)
class Repeat(Base):
    __tablename__="unum90_repeats"
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    customer_id:Mapped[str]=mapped_column(String(36))
    product_id:Mapped[str]=mapped_column(String(36))
    qty:Mapped[int]=mapped_column(Integer)
    unit_price:Mapped[int]=mapped_column(Integer)
    active:Mapped[bool]=mapped_column(Boolean,default=True)
class RepeatRun(Base):
    __tablename__="unum90_repeat_runs"
    repeat_id:Mapped[str]=mapped_column(String(36),primary_key=True)
    day:Mapped[str]=mapped_column(String(10),primary_key=True)
    order_id:Mapped[str]=mapped_column(String(36))
class DriverCollection(Base):
    __tablename__="unum90_driver_collections"
    event_id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    driver_id:Mapped[str]=mapped_column(String(36),index=True)
    amount:Mapped[int]=mapped_column(Integer)
    received_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True),nullable=True)
    received_by:Mapped[str|None]=mapped_column(String(36),nullable=True)
class RepeatIn(BaseModel):
    customer_id:str
    product_id:str
    qty:int=Field(gt=0,le=100000)
    unit_price:int=Field(ge=0,le=100000000)
class StateIn(BaseModel):active:bool
class ReceiptConfig(Base):
    __tablename__="unum90_receipt_config"
    tenant_id:Mapped[str]=mapped_column(String(36),primary_key=True)
    paper:Mapped[str]=mapped_column(String(2),default="58")
    footer:Mapped[str]=mapped_column(String(160),default="")
class ReceiptIn(BaseModel):
    paper:str=Field(pattern="^(58|80)$")
    footer:str=Field("",max_length=160)
def install(app):
    from .main import tenant_user,required_user,allowed,own,uid,save,asdict,make_audit,fail
    from .features13 import record_cash_movement
    @app.get("/api/v90/repeats")
    def repeats(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","cashier")
        return [{**asdict(r),"customer":own(db,m.Customer,r.customer_id,user.tenant_id).name,"product":own(db,m.Product,r.product_id,user.tenant_id).name} for r in db.scalars(select(Repeat).where(Repeat.tenant_id==user.tenant_id))]
    @app.post("/api/v90/repeats")
    def repeat_create(p:RepeatIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","cashier")
        c=own(db,m.Customer,p.customer_id,user.tenant_id);own(db,m.Product,p.product_id,user.tenant_id)
        if c.customer_type not in ("shop","restaurant"):fail(422,"Do‘kon yoki restoran tanlang")
        r=Repeat(id=uid(),tenant_id=user.tenant_id,**p.model_dump(),active=True)
        db.add(r);make_audit(db,user,"REPEAT_CREATED",r.id);save(db);return asdict(r)
    @app.post("/api/v90/repeats/{rid}/state")
    def repeat_state(rid:str,p:StateIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","cashier")
        r=own(db,Repeat,rid,user.tenant_id,True);r.active=p.active;make_audit(db,user,"REPEAT_STATE",rid);save(db);return asdict(r)
    @app.post("/api/v90/repeats/generate/{day}")
    def generate(day:date,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","cashier")
        if day<today() or day>today()+timedelta(days=30):fail(422,"Bugun yoki keyingi 30 kunni tanlang")
        db.scalar(select(m.Tenant).where(m.Tenant.id==user.tenant_id).with_for_update())
        count=0
        for r in db.scalars(select(Repeat).where(Repeat.tenant_id==user.tenant_id,Repeat.active==True)):
            if db.get(RepeatRun,(r.id,day.isoformat())):continue
            own(db,m.Customer,r.customer_id,user.tenant_id);own(db,m.Product,r.product_id,user.tenant_id)
            o=m.Order(id=uid(),tenant_id=user.tenant_id,customer_id=r.customer_id,product_id=r.product_id,qty=r.qty,unit_price=r.unit_price,requested_for=datetime.combine(day,datetime.min.time(),TZ).astimezone(timezone.utc))
            db.add(o);db.add(RepeatRun(repeat_id=r.id,day=day.isoformat(),order_id=o.id));count+=1
        make_audit(db,user,"REPEAT_GENERATED",f"{day}: {count}");save(db);return {"created":count}
    @app.get("/api/v90/drivers")
    def drivers(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","cashier","accountant","courier")
        t=user.tenant_id
        query=select(m.User).where(m.User.tenant_id==t,m.User.role=="courier")
        if user.role=="courier":query=query.where(m.User.id==user.id)
        out=[]
        for u in db.scalars(query):
            ds=list(db.scalars(select(m.ShopDispatch).where(m.ShopDispatch.tenant_id==t,m.ShopDispatch.driver_id==u.id)))
            cs=list(db.scalars(select(DriverCollection).where(DriverCollection.tenant_id==t,DriverCollection.driver_id==u.id)))
            shops={x.id:x.name for x in db.scalars(select(m.Customer).where(m.Customer.tenant_id==t))}
            products={x.id:x.name for x in db.scalars(select(m.Product).where(m.Product.tenant_id==t))}
            routes=[dict(shop=shops.get(x.customer_id,"—"),product=products.get(x.product_id,"—"),qty=x.qty,returned=x.returned_qty,paid=x.paid,created_at=x.created_at) for x in sorted(ds,key=lambda x:x.created_at,reverse=True)[:200]]
            out.append(dict(routes=routes,id=u.id,name=u.full_name,issued=sum(d.qty for d in ds),sold=sum(d.sold_qty for d in ds),returned=sum(d.returned_qty for d in ds),remaining=sum(d.qty-d.sold_qty-d.returned_qty for d in ds),collected=sum(c.amount for c in cs),handed=sum(c.amount for c in cs if c.received_at),pending=[asdict(c) for c in cs if not c.received_at]))
        return out
    @app.post("/api/v90/drivers/receive/{event_id}")
    def receive(event_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","cashier")
        c=db.scalar(select(DriverCollection).where(DriverCollection.event_id==event_id,DriverCollection.tenant_id==user.tenant_id).with_for_update())
        if not c:fail(404,"To‘lov topilmadi")
        if c.received_at:fail(409,"Pul allaqachon topshirilgan")
        shift=db.scalar(select(m.CashShift).where(m.CashShift.tenant_id==user.tenant_id,m.CashShift.cashier_id==user.id,m.CashShift.closed_at==None).with_for_update())
        if not shift:fail(409,"Avval kassa smenasini oching")
        c.received_at=datetime.now(timezone.utc);c.received_by=user.id
        record_cash_movement(db,user,c.amount,"driver_handover",c.event_id)
        make_audit(db,user,"DRIVER_CASH_RECEIVED",event_id);save(db);return {"ok":True}
    @app.get("/api/v90/receipt-settings")
    def receipt_config(user=Depends(tenant_user),db:Session=Depends(get_db)):
        r=db.get(ReceiptConfig,user.tenant_id)
        return {"paper":r.paper if r else "58","footer":r.footer if r else ""}
    @app.post("/api/v90/receipt-settings")
    def receipt_update(p:ReceiptIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager")
        db.scalar(select(m.Tenant).where(m.Tenant.id==user.tenant_id).with_for_update())
        r=db.get(ReceiptConfig,user.tenant_id)
        if not r:r=ReceiptConfig(tenant_id=user.tenant_id);db.add(r)
        r.paper=p.paper;r.footer=p.footer;make_audit(db,user,"RECEIPT_SETTINGS");save(db);return {"ok":True}
    @app.post("/api/v90/admin/tenants/{tid}/state")
    def tenant_state(tid:str,p:StateIn,user=Depends(required_user),db:Session=Depends(get_db)):
        allowed(user,"superadmin")
        t=db.scalar(select(m.Tenant).where(m.Tenant.id==tid).with_for_update())
        if not t:fail(404,"Sex topilmadi")
        t.active=p.active
        make_audit(db,user,"TENANT_STATE",f"{tid}: {p.active}");save(db);return {"active":t.active}
