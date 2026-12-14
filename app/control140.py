"""Additive CAKE 14 controls; no migration or rewriting of existing stock."""
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, select
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as m
from .workday import StaffContact

class BatchExtra(Base):
    __tablename__="cake140_batch_extra"
    batch_id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    packaging:Mapped[int]=mapped_column(Integer,default=0)
    overhead:Mapped[int]=mapped_column(Integer,default=0)

class ExtraIn(BaseModel):
    packaging:int=Field(ge=0,le=500000000)
    overhead:int=Field(ge=0,le=500000000)

class StaffEdit(BaseModel):
    full_name:str=Field(min_length=2,max_length=120)
    phone:str=Field("",max_length=40)
    address:str=Field("",max_length=300)

class PurchaseIn(BaseModel):
    ingredient_id:str
    qty:Decimal=Field(gt=0,le=1000000,max_digits=11,decimal_places=4)
    unit_cost:int=Field(gt=0,le=100000000)
    note:str=Field("",max_length=100)

def purchase_total(qty,unit_cost):
    return int((Decimal(qty)*unit_cost).quantize(Decimal("1"),rounding=ROUND_HALF_UP))

def extra_cost(db,tid,batch_id):
    row=db.get(BatchExtra,batch_id)
    return row.packaging+row.overhead if row and row.tenant_id==tid else 0

def install(app):
    from .main import tenant_user,allowed,own,uid,save,fail,make_audit,asdict
    @app.post("/api/v140/staff/{eid}")
    def staff_edit(eid:str,p:StaffEdit,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager")
        t=user.tenant_id;e=own(db,m.User,eid,t,True)
        if e.role in ("owner","shop_viewer","superadmin") or (user.role=="manager" and e.role=="manager"):fail(403,"Tahrirlashga ruxsat yo‘q")
        if len(p.full_name.strip())<2:fail(422,"Ism familiyani tekshiring")
        c=db.get(StaffContact,e.id)
        if not c:c=StaffContact(user_id=e.id,tenant_id=t);db.add(c)
        if c.tenant_id!=t:fail(404,"Xodim topilmadi")
        e.full_name=p.full_name.strip();c.phone=p.phone.strip();c.address=p.address.strip()
        make_audit(db,user,"STAFF_PROFILE_EDIT",e.id);save(db);return {"ok":True}
    @app.get("/api/v140/batches/{bid}/extra")
    def batch_extra(bid:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","baker")
        own(db,m.Batch,bid,user.tenant_id)
        row=db.get(BatchExtra,bid)
        return dict(packaging=row.packaging if row else 0,overhead=row.overhead if row else 0)
    @app.post("/api/v140/batches/{bid}/extra")
    def batch_extra_save(bid:str,p:ExtraIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager")
        t=user.tenant_id;b=own(db,m.Batch,bid,t,True)
        if b.status!="planned":fail(409,"Faqat rejalashtirilgan partiya xarajatlari tahrirlanadi")
        row=db.get(BatchExtra,bid)
        if not row:row=BatchExtra(batch_id=bid,tenant_id=t);db.add(row)
        row.packaging=p.packaging;row.overhead=p.overhead
        make_audit(db,user,"BATCH_EXTRA_COST",bid);save(db);return {"ok":True}
    @app.post("/api/v140/suppliers/{sid}/purchase")
    def purchase(sid:str,p:PurchaseIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","accountant")
        t=user.tenant_id;own(db,m.Supplier,sid,t,True)
        ing=own(db,m.Ingredient,p.ingredient_id,t,True)
        amount=purchase_total(p.qty,p.unit_cost)
        if not 0<amount<=1000000000:fail(422,"Xarid summasi chegaradan tashqari")
        qty=float(p.qty);old=max(0,ing.stock)
        # Weighted average stock cost, rounded to whole so'm as in existing schema.
        ing.cost_per_unit=round((old*ing.cost_per_unit+qty*p.unit_cost)/(old+qty))
        ing.stock=round(ing.stock+qty,4)
        tx=m.SupplierTransaction(id=uid(),tenant_id=t,supplier_id=sid,kind="bill",amount=amount,note=("Xarid: "+ing.name+" · "+str(p.qty)+" "+ing.unit+" "+p.note)[:180])
        db.add(tx);db.add(m.StockMovement(id=uid(),tenant_id=t,kind="ingredient",item_id=ing.id,delta=qty,reason="supplier:"+tx.id,actor_id=user.id))
        make_audit(db,user,"SUPPLIER_PURCHASE",tx.id);save(db);return asdict(tx)
