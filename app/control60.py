"""Non-destructive operational controls. Counts and requests do not post money or stock."""
from datetime import date,datetime,timezone,timedelta
from zoneinfo import ZoneInfo
from fastapi import Depends
from pydantic import BaseModel,Field
from sqlalchemy import String,Integer,Float,Text,DateTime,select
from sqlalchemy.orm import Session,Mapped,mapped_column
from .db import Base,get_db
from . import models as m
TZ=ZoneInfo("Asia/Tashkent")

class InventoryCount(Base):
    __tablename__="qp60_inventory_counts"
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    product_id:Mapped[str]=mapped_column(String(36))
    expected:Mapped[float]=mapped_column(Float)
    counted:Mapped[float]=mapped_column(Float)
    note:Mapped[str]=mapped_column(Text,default="")
    actor_id:Mapped[str]=mapped_column(String(36))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True))

class AdvanceRequest(Base):
    __tablename__="qp60_advance_requests"
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    user_id:Mapped[str]=mapped_column(String(36))
    amount:Mapped[int]=mapped_column(Integer)
    note:Mapped[str]=mapped_column(Text,default="")
    status:Mapped[str]=mapped_column(String(16),default="pending")
    reviewer:Mapped[str|None]=mapped_column(String(36))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True))

class CountIn(BaseModel):
    product_id:str
    counted:float=Field(ge=0,le=1000000,allow_inf_nan=False)
    note:str=Field("",max_length=240)

class AdvanceIn(BaseModel):
    amount:int=Field(gt=0,le=100000000)
    note:str=Field("",max_length=240)

class ReviewIn(BaseModel):
    decision:str=Field(pattern="^(approved|rejected)$")

def install(app):
    from .main import tenant_user,allowed,own,uid,save,fail,make_audit,asdict
    @app.post("/api/v60/inventory")
    def count(p:CountIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","warehouse")
        prod=own(db,m.Product,p.product_id,user.tenant_id,True)
        r=InventoryCount(id=uid(),tenant_id=user.tenant_id,product_id=prod.id,expected=prod.stock,counted=p.counted,note=p.note,actor_id=user.id,created_at=datetime.now(timezone.utc))
        db.add(r);make_audit(db,user,"INVENTORY_COUNT",r.id);save(db);return asdict(r)
    @app.get("/api/v60/inventory")
    def counts(day:date|None=None,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","warehouse")
        from .smart130 import bounds
        t=user.tenant_id
        q=select(InventoryCount).where(InventoryCount.tenant_id==t)
        if day:
            start,end=bounds(day);q=q.where(InventoryCount.created_at>=start,InventoryCount.created_at<end)
        actors={x.id:x.full_name for x in db.scalars(select(m.User).where(m.User.tenant_id==t))}
        return [{**asdict(r),"product":own(db,m.Product,r.product_id,t).name,"difference":round(r.counted-r.expected,4),"actor":actors.get(r.actor_id,"—")} for r in db.scalars(q.order_by(InventoryCount.created_at.desc()).limit(300))]
    @app.get("/api/v60/expiry")
    def expiry(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","warehouse","baker")
        now=datetime.now(timezone.utc)
        rows=[]
        for b in db.scalars(select(m.Batch).where(m.Batch.tenant_id==user.tenant_id,m.Batch.status=="completed",m.Batch.expiry_at.is_not(None),m.Batch.expiry_at<=now+timedelta(days=2)).order_by(m.Batch.expiry_at).limit(300)):
            p=own(db,m.Product,b.product_id,user.tenant_id)
            if p.stock>0:rows.append(dict(product=p.name,lot=b.lot_code,expiry=b.expiry_at,stock=p.stock))
        return rows
    @app.post("/api/v60/advances")
    def request(p:AdvanceIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        if user.role not in ("baker","warehouse","cashier","courier"):fail(403,"Boshqaruv hisobida o‘ziga avans so‘ralmaydi")
        r=AdvanceRequest(id=uid(),tenant_id=user.tenant_id,user_id=user.id,amount=p.amount,note=p.note,status="pending",created_at=datetime.now(timezone.utc))
        db.add(r);make_audit(db,user,"ADVANCE_REQUEST",r.id);save(db);return asdict(r)
    @app.get("/api/v60/advances")
    def advances(mine:bool=False,user=Depends(tenant_user),db:Session=Depends(get_db)):
        q=select(AdvanceRequest).where(AdvanceRequest.tenant_id==user.tenant_id)
        if mine or user.role not in ("owner","manager","accountant"):q=q.where(AdvanceRequest.user_id==user.id)
        return [{**asdict(r),"employee":own(db,m.User,r.user_id,user.tenant_id).full_name} for r in db.scalars(q.order_by(AdvanceRequest.created_at.desc()).limit(300))]
    @app.post("/api/v60/advances/{rid}/review")
    def review(rid:str,p:ReviewIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager")
        r=own(db,AdvanceRequest,rid,user.tenant_id,True)
        if r.user_id==user.id or r.status!="pending":fail(409,"So‘rovni tasdiqlab bo‘lmaydi")
        r.status=p.decision;r.reviewer=user.id;make_audit(db,user,"ADVANCE_REVIEW",r.id);save(db);return asdict(r)
