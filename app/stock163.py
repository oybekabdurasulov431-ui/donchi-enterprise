"""Finished-product receipts and stock availability. No cash/payment side effects."""
from datetime import datetime, timezone
from uuid import UUID
from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, Float, DateTime, UniqueConstraint, select
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as m

DEFAULT_MIN=5
class StockMinimum(Base):
    __tablename__="cake163_stock_minimum"
    product_id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    minimum:Mapped[int]=mapped_column(Integer,default=DEFAULT_MIN)

class FinishedReceipt(Base):
    __tablename__="cake163_finished_receipts"
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    request_key:Mapped[str]=mapped_column(String(36))
    product_id:Mapped[str]=mapped_column(String(36),index=True)
    qty:Mapped[int]=mapped_column(Integer)
    reason:Mapped[str]=mapped_column(String(20))
    note:Mapped[str]=mapped_column(String(240))
    before_qty:Mapped[float]=mapped_column(Float)
    after_qty:Mapped[float]=mapped_column(Float)
    actor_id:Mapped[str]=mapped_column(String(36))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
    __table_args__=(UniqueConstraint("tenant_id","request_key",name="uq_cake163_receipt_request"),)

class ReceiptIn(BaseModel):
    product_id:str=Field(min_length=1,max_length=36)
    qty:int=Field(gt=0,le=1000000)
    reason:str=Field(pattern="^(opening|external|prepared)$")
    note:str=Field(min_length=2,max_length=240)
    request_key:UUID

class WriteoffIn(BaseModel):
    product_id:str=Field(min_length=1,max_length=36)
    qty:int=Field(gt=0,le=1000000)
    reason:str=Field(pattern="^(damaged|expired|lost|other)$")
    note:str=Field(min_length=3,max_length=240)
    request_key:UUID

class MinimumIn(BaseModel):
    minimum:int=Field(ge=0,le=1000000)

def availability(stock,minimum=DEFAULT_MIN):
    if stock<0:return "negative"
    if stock==0:return "empty"
    return "low" if stock<=minimum else "available"

def minimums(db,t):
    return {x.product_id:x.minimum for x in db.scalars(select(StockMinimum).where(StockMinimum.tenant_id==t))}

def install(app):
    from .main import tenant_user,allowed,own,save,fail,uid,asdict,make_audit
    from .simple120 import ProductExtra
    from .barcode162 import ProductBarcode
    @app.get("/api/v163/stock")
    def stock(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","warehouse","baker","accountant")
        t=user.tenant_id
        mins=minimums(db,t)
        units={x.product_id:x.unit for x in db.scalars(select(ProductExtra).where(ProductExtra.tenant_id==t))}
        codes={x.product_id:x.code for x in db.scalars(select(ProductBarcode).where(ProductBarcode.tenant_id==t))}
        products=list(db.scalars(select(m.Product).where(m.Product.tenant_id==t).order_by(m.Product.name)))
        rows=[dict(id=p.id,name=p.name,sku=p.sku,barcode=codes.get(p.id),unit=units.get(p.id,"dona"),stock=p.stock,price=p.price,minimum=mins.get(p.id,DEFAULT_MIN),availability=availability(p.stock,mins.get(p.id,DEFAULT_MIN)),value=round(max(0,p.stock)*p.price)) for p in products]
        names={p.id:p.name for p in products}
        actors={u.id:u.full_name for u in db.scalars(select(m.User).where(m.User.tenant_id==t))}
        receipts=[dict(**asdict(r),product=names.get(r.product_id,"—"),actor=actors.get(r.actor_id,"—")) for r in db.scalars(select(FinishedReceipt).where(FinishedReceipt.tenant_id==t).order_by(FinishedReceipt.created_at.desc()).limit(200))]
        return {"products":rows,"receipts":receipts}
    @app.post("/api/v163/receipts")
    def receive(p:ReceiptIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","warehouse")
        if p.reason=="opening":allowed(user,"owner","manager")
        t=user.tenant_id
        product=own(db,m.Product,p.product_id,t,True)
        note=p.note.strip()
        if len(note)<2:fail(422,"Kirim manbasi yoki izohni yozing")
        old=db.scalar(select(FinishedReceipt).where(FinishedReceipt.tenant_id==t,FinishedReceipt.request_key==str(p.request_key)))
        if old:
            if (old.product_id,old.qty,old.reason,old.note)!=(p.product_id,p.qty,p.reason,note):fail(409,"So‘rov takrorlangan, ma’lumotlar mos emas")
            return asdict(old)
        if p.reason=="opening":
            if product.stock!=0 or db.scalar(select(m.StockMovement.id).where(m.StockMovement.tenant_id==t,m.StockMovement.kind=="product",m.StockMovement.item_id==product.id).limit(1)):
                fail(409,"Boshlang‘ich kirim faqat harakati bo‘lmagan, qoldig‘i 0 mahsulot uchun")
        before=product.stock;after=round(before+p.qty,4)
        r=FinishedReceipt(id=uid(),tenant_id=t,request_key=str(p.request_key),product_id=product.id,qty=p.qty,reason=p.reason,note=note,before_qty=before,after_qty=after,actor_id=user.id)
        product.stock=after;db.add(r)
        db.add(m.StockMovement(id=uid(),tenant_id=t,kind="product",item_id=product.id,delta=p.qty,reason="receipt163:"+r.id,actor_id=user.id))
        make_audit(db,user,"FINISHED_STOCK_RECEIPT",r.id);save(db)
        return asdict(r)
    @app.post("/api/v163/writeoffs")
    def writeoff(p:WriteoffIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager")
        t=user.tenant_id;product=own(db,m.Product,p.product_id,t,True)
        note=p.note.strip()
        if len(note)<3:fail(422,"Chiqim sababini yozing")
        old=db.scalar(select(FinishedReceipt).where(FinishedReceipt.tenant_id==t,FinishedReceipt.request_key==str(p.request_key)))
        reason="out_"+p.reason
        if old:
            if (old.product_id,old.qty,old.reason,old.note)!=(p.product_id,-p.qty,reason,note):fail(409,"Takroriy so‘rov mos emas")
            return asdict(old)
        if product.stock<p.qty:fail(409,"Omborda yetarli mahsulot yo‘q")
        before=product.stock;after=round(before-p.qty,4)
        r=FinishedReceipt(id=uid(),tenant_id=t,request_key=str(p.request_key),product_id=product.id,qty=-p.qty,reason=reason,note=note,before_qty=before,after_qty=after,actor_id=user.id)
        product.stock=after;db.add(r)
        db.add(m.StockMovement(id=uid(),tenant_id=t,kind="product",item_id=product.id,delta=-p.qty,reason="writeoff163:"+r.id,actor_id=user.id))
        make_audit(db,user,"FINISHED_STOCK_WRITEOFF",r.id);save(db)
        return asdict(r)
    @app.post("/api/v163/products/{pid}/minimum")
    def set_minimum(pid:str,p:MinimumIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager")
        t=user.tenant_id;own(db,m.Product,pid,t,True)
        row=db.get(StockMinimum,pid)
        if row is None:row=StockMinimum(product_id=pid,tenant_id=t);db.add(row)
        elif row.tenant_id!=t:fail(404,"Mahsulot topilmadi")
        row.minimum=p.minimum
        make_audit(db,user,"PRODUCT_MINIMUM",pid);save(db)
        return {"minimum":row.minimum}
