"""Manual subscription management. Existing tenants without a subscription remain active."""
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
from typing import Literal
from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, Text, ForeignKey, select
from sqlalchemy.orm import Session, Mapped, mapped_column
from .db import Base, get_db
from . import models as m
TZ=ZoneInfo("Asia/Tashkent")

class Subscription(Base):
    __tablename__="qp_subscriptions"
    tenant_id:Mapped[str]=mapped_column(String(36),ForeignKey("tenants.id"),primary_key=True)
    plan:Mapped[str]=mapped_column(String(30))
    expires_on:Mapped[str]=mapped_column(String(10))
    status:Mapped[str]=mapped_column(String(16),default="trial")
    monthly_price:Mapped[int]=mapped_column(Integer,default=0)

class SubscriptionPayment(Base):
    __tablename__="qp_subscription_payments"
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),ForeignKey("tenants.id"),index=True)
    amount:Mapped[int]=mapped_column(Integer)
    paid_on:Mapped[str]=mapped_column(String(10))
    method:Mapped[str]=mapped_column(String(20))
    note:Mapped[str]=mapped_column(Text,default="")

def today():
    return datetime.now(TZ).date()

def trial(db,tenant_id):
    db.add(Subscription(tenant_id=tenant_id,plan="trial",expires_on=(today()+timedelta(days=7)).isoformat(),status="trial",monthly_price=0))

def effective_status(row, day=None):
    if row is None:return "legacy"
    if row.status=="suspended":return "suspended"
    if row.expires_on <= (day or today()).isoformat():return "expired"
    return row.status

def check_access(db,tenant_id):
    if tenant_id:
        status=effective_status(db.get(Subscription,tenant_id))
        if status in ("suspended","expired"):
            from .main import fail
            fail(403,"Obuna faol emas. Administratorga murojaat qiling.")

class PlanIn(BaseModel):
    plan:Literal["trial","basic","pro","enterprise"]
    expires_on:date
    status:Literal["trial","active","suspended"]
    monthly_price:int=Field(0,ge=0,le=100000000)

class PayIn(BaseModel):
    amount:int=Field(gt=0,le=1000000000)
    method:Literal["cash","card","transfer"]
    note:str=Field("",max_length=240)

def install(app):
    from .main import required_user,allowed,own,save,uid,make_audit,asdict,fail
    @app.get("/api/admin/subscriptions")
    def listing(user=Depends(required_user),db:Session=Depends(get_db)):
        allowed(user,"superadmin")
        return [{**asdict(t),"subscription":asdict(row) if (row:=db.get(Subscription,t.id)) else None,"effective_status":effective_status(row)} for t in db.scalars(select(m.Tenant).order_by(m.Tenant.created_at.desc()))]
    @app.post("/api/admin/subscriptions/{tenant_id}")
    def configure(tenant_id:str,p:PlanIn,user=Depends(required_user),db:Session=Depends(get_db)):
        allowed(user,"superadmin")
        tenant=db.scalar(select(m.Tenant).where(m.Tenant.id==tenant_id).with_for_update())
        if tenant is None:fail(404,"Sex topilmadi")
        r=db.get(Subscription,tenant_id)
        if r is None:r=Subscription(tenant_id=tenant_id);db.add(r)
        r.plan=p.plan;r.expires_on=p.expires_on.isoformat();r.status=p.status;r.monthly_price=p.monthly_price
        make_audit(db,user,"SUBSCRIPTION_UPDATED",tenant_id);save(db);return asdict(r)
    @app.get("/api/admin/subscriptions/{tenant_id}/payments")
    def payments(tenant_id:str,user=Depends(required_user),db:Session=Depends(get_db)):
        allowed(user,"superadmin")
        if not db.get(m.Tenant,tenant_id):fail(404,"Sex topilmadi")
        return [asdict(x) for x in db.scalars(select(SubscriptionPayment).where(SubscriptionPayment.tenant_id==tenant_id).order_by(SubscriptionPayment.paid_on.desc()))]
    @app.post("/api/admin/subscriptions/{tenant_id}/payments")
    def pay(tenant_id:str,p:PayIn,user=Depends(required_user),db:Session=Depends(get_db)):
        allowed(user,"superadmin")
        if not db.get(m.Tenant,tenant_id):fail(404,"Sex topilmadi")
        r=SubscriptionPayment(id=uid(),tenant_id=tenant_id,amount=p.amount,method=p.method,note=p.note,paid_on=today().isoformat())
        db.add(r);make_audit(db,user,"SUBSCRIPTION_PAYMENT_RECORDED",tenant_id);save(db);return asdict(r)
