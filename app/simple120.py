"""CAKE 12: additive metadata, period reporting, employee ledger."""
import base64, io, binascii
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from fastapi import Depends
from pydantic import BaseModel, Field
from sqlalchemy import String, Text, Integer, DateTime, select
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as m
from .unum90 import DriverCollection

TZ=ZoneInfo("Asia/Tashkent")
class ProductExtra(Base):
    __tablename__="cake120_product_extra"
    product_id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    unit:Mapped[str]=mapped_column(String(12),default="dona")
    image:Mapped[str]=mapped_column(Text,default="")
class BusinessExtra(Base):
    __tablename__="cake120_business_extra"
    tenant_id:Mapped[str]=mapped_column(String(36),primary_key=True)
    phone:Mapped[str]=mapped_column(String(40),default="")
    logo:Mapped[str]=mapped_column(Text,default="")
class StaffAdjustment(Base):
    __tablename__="cake120_staff_adjustments"
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    user_id:Mapped[str]=mapped_column(String(36),index=True)
    period:Mapped[str]=mapped_column(String(7))
    kind:Mapped[str]=mapped_column(String(16))
    amount:Mapped[int]=mapped_column(Integer)
    note:Mapped[str]=mapped_column(String(240))
    actor_id:Mapped[str]=mapped_column(String(36))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True))
class ProductIn(BaseModel):
    unit:str=Field(pattern="^(dona|kg|quti|patnis)$")
    image:str|None=Field(None,max_length=1000000)
class BusinessIn(BaseModel):
    name:str=Field(min_length=2,max_length=120)
    phone:str=Field("",max_length=40)
    logo:str|None=Field(None,max_length=1000000)
class AdjustmentIn(BaseModel):
    period:str=Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    kind:str=Field(pattern="^(debt|deduction)$")
    amount:int=Field(gt=0,le=2000000000)
    note:str=Field(min_length=5,max_length=240)
def safe_image(value):
    if not value:return ""
    from PIL import Image
    try:
        prefix,data=value.split(",",1)
        if prefix not in ("data:image/jpeg;base64","data:image/png;base64","data:image/webp;base64"):raise ValueError()
        raw=base64.b64decode(data,validate=True)
        if len(raw)>700000:raise ValueError()
        with Image.open(io.BytesIO(raw)) as img:
            if img.width*img.height>12000000:raise ValueError()
            img.thumbnail((480,480))
            buf=io.BytesIO();img.convert("RGB").save(buf,format="JPEG",quality=80)
        return "data:image/jpeg;base64,"+base64.b64encode(buf.getvalue()).decode("ascii")
    except (ValueError,OSError,binascii.Error,Image.DecompressionBombError):
        raise ValueError("Rasm JPEG, PNG yoki WebP bo‘lsin")
def period_bounds(day,period):
    if period=="day":return day,day
    if period=="week":
        first=day-timedelta(days=day.weekday());return first,first+timedelta(days=6)
    if period=="month":
        first=day.replace(day=1);return first,(first.replace(day=28)+timedelta(days=4)).replace(day=1)-timedelta(days=1)
    if period=="year":return day.replace(month=1,day=1),day.replace(month=12,day=31)
    raise ValueError("Davr noto‘g‘ri")
def install(app):
    from .main import tenant_user,allowed,own,uid,save,fail,make_audit,asdict,order_balance
    @app.get("/api/v120/products")
    def catalog(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","baker","warehouse","cashier","accountant")
        t=user.tenant_id
        from .stock163 import minimums,availability,DEFAULT_MIN
        mins=minimums(db,t)
        from .barcode162 import ProductBarcode
        codes={x.product_id:x.code for x in db.scalars(select(ProductBarcode).where(ProductBarcode.tenant_id==t))}
        extras={x.product_id:x for x in db.scalars(select(ProductExtra).where(ProductExtra.tenant_id==t))}
        prices={x.id:x.cost_per_unit for x in db.scalars(select(m.Ingredient).where(m.Ingredient.tenant_id==t))}
        costs={}
        for x in db.scalars(select(m.RecipeLine).where(m.RecipeLine.tenant_id==t)):
            if x.ingredient_id in prices:costs[x.product_id]=costs.get(x.product_id,0)+round(prices[x.ingredient_id]*x.qty_per_product)
        return [dict(**asdict(p),barcode=codes.get(p.id),minimum=mins.get(p.id,DEFAULT_MIN),availability=availability(p.stock,mins.get(p.id,DEFAULT_MIN)),unit=extras[p.id].unit if p.id in extras else "dona",image=extras[p.id].image if p.id in extras else "",unit_cost=costs.get(p.id)) for p in db.scalars(select(m.Product).where(m.Product.tenant_id==t).order_by(m.Product.name))]
    @app.post("/api/v120/products/{pid}")
    def product_extra(pid:str,p:ProductIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","baker")
        own(db,m.Product,pid,user.tenant_id,True)
        r=db.get(ProductExtra,pid)
        if not r:r=ProductExtra(product_id=pid,tenant_id=user.tenant_id);db.add(r)
        r.unit=p.unit
        if p.image is not None:
            try:r.image=safe_image(p.image)
            except ValueError as e:fail(422,str(e))
        make_audit(db,user,"PRODUCT_DETAILS",pid);save(db);return {"ok":True}
    @app.get("/api/v120/business")
    def business(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager")
        t=db.get(m.Tenant,user.tenant_id);r=db.get(BusinessExtra,user.tenant_id)
        return dict(name=t.name,phone=r.phone if r else "",logo=r.logo if r else "")
    @app.post("/api/v120/business")
    def business_save(p:BusinessIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner")
        t=db.scalar(select(m.Tenant).where(m.Tenant.id==user.tenant_id).with_for_update())
        if not t:fail(404,"Korxona topilmadi")
        r=db.get(BusinessExtra,t.id)
        if not r:r=BusinessExtra(tenant_id=t.id);db.add(r)
        t.name=p.name.strip();r.phone=p.phone.strip()
        if p.logo is not None:
            try:r.logo=safe_image(p.logo)
            except ValueError as e:fail(422,str(e))
        make_audit(db,user,"BUSINESS_PROFILE",t.id);save(db);return {"ok":True}
    @app.get("/api/v120/orders")
    def order_list(day:date|None=None,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","cashier","accountant","baker","warehouse")
        t=user.tenant_id
        customers={x.id:x for x in db.scalars(select(m.Customer).where(m.Customer.tenant_id==t))}
        q=select(m.Order).where(m.Order.tenant_id==t)
        if day:
            start=datetime.combine(day,datetime.min.time(),TZ).astimezone(timezone.utc)
            q=q.where(m.Order.requested_for>=start,m.Order.requested_for<start+timedelta(days=1),m.Order.status.in_(["new","ready"]))
        result=[]
        for o in db.scalars(q.order_by(m.Order.created_at.desc()).limit(300)):
            c=customers.get(o.customer_id);b=order_balance(db,o)
            result.append(dict(**asdict(o),phone=c.phone if c else "",**b))
        return result
    @app.get("/api/v120/report")
    def report(day:date|None=None,period:str="day",user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","accountant","cashier")
        t=user.tenant_id
        try:first,last=period_bounds(day or datetime.now(TZ).date(),period)
        except ValueError as e:fail(422,str(e))
        start=datetime.combine(first,datetime.min.time(),TZ).astimezone(timezone.utc)
        end=datetime.combine(last+timedelta(days=1),datetime.min.time(),TZ).astimezone(timezone.utc)
        def records(model,field):
            return list(db.scalars(select(model).where(model.tenant_id==t,field>=start,field<end)))
        sales=sum(o.qty*o.unit_price for d in records(m.Delivery,m.Delivery.delivered_at) if d.status=="delivered" and (o:=db.get(m.Order,d.order_id)) is not None and o.tenant_id==t and o.status=="delivered")
        events=records(m.DispatchEvent,m.DispatchEvent.created_at)
        dispatch_sales=sum(e.amount for e in events if e.kind=="sold")
        returns=sum(x.amount for x in records(m.ReturnRecord,m.ReturnRecord.created_at))
        payments=records(m.Payment,m.Payment.created_at);refunds=records(m.Refund,m.Refund.created_at)
        expenses=list(db.scalars(select(m.Expense).where(m.Expense.tenant_id==t,m.Expense.spent_on>=first.isoformat(),m.Expense.spent_on<=last.isoformat())))
        wages=sum(x.amount for x in records(m.SalaryPayment,m.SalaryPayment.created_at))
        collected=sum(e.amount for e in events if e.kind=="paid")
        splits=[db.get(m.DispatchPaymentSplit,e.id) for e in events if e.kind=="paid"]
        dispatch_cash=sum(x.cash for x in splits if x and x.tenant_id==t)
        dispatch_card=sum(x.card for x in splits if x and x.tenant_id==t)
        handed=sum(x.amount for x in records(DriverCollection,DriverCollection.received_at))
        debt=sum(max(0,order_balance(db,o)["remaining"]) for o in db.scalars(select(m.Order).where(m.Order.tenant_id==t,m.Order.status=="delivered")))
        debt+=sum(max(0,d.sold_qty*d.unit_price-d.paid) for d in db.scalars(select(m.ShopDispatch).where(m.ShopDispatch.tenant_id==t)))
        incoming=sum(x.amount for x in payments)+collected
        outgoing=sum(x.amount for x in refunds)+sum(x.amount for x in expenses)+wages
        from .smart130 import SaleCost
        cost_rows=list(db.scalars(select(SaleCost).where(SaleCost.tenant_id==t,SaleCost.created_at>=start,SaleCost.created_at<end)))
        sale_count=sum(1 for d in records(m.Delivery,m.Delivery.delivered_at) if d.status=='delivered')+sum(e.kind=='sold' for e in events)
        missing=max(0,sale_count-len(cost_rows))+sum(x.cost is None for x in cost_rows)
        estimated_cost=sum(x.cost or 0 for x in cost_rows)
        estimate=None if missing or returns else sales+dispatch_sales-estimated_cost-sum(x.amount for x in expenses)-wages
        return dict(first=first.isoformat(),last=last.isoformat(),net_sales=sales+dispatch_sales-returns,returns=returns,cash=sum(x.amount for x in payments if x.method=="cash"),card=sum(x.amount for x in payments if x.method=="card"),transfer=sum(x.amount for x in payments if x.method=="transfer"),dispatch_paid=collected,dispatch_cash=dispatch_cash,dispatch_card=dispatch_card,dispatch_unknown=collected-dispatch_cash-dispatch_card,driver_handed=handed,incoming=incoming,outgoing=outgoing,refunds=sum(x.amount for x in refunds),expenses=sum(x.amount for x in expenses),salary_paid=wages,debt=debt,cashflow=incoming-outgoing,net_profit=None,estimated_cost=estimated_cost,missing_cost=missing,estimated_profit=estimate,note="Qarz — joriy qoldiq. Haydovchi topshirgan pul qayta hisoblanmaydi. Tarixiy sotuv tannarxi va to‘liq hisob yetishmagani uchun sof foyda aniqlanmagan.")
    @app.get("/api/v120/staff/{eid}/ledger")
    def staff_ledger(eid:str,period:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","accountant")
        t=user.tenant_id;employee=own(db,m.User,eid,t)
        try:date.fromisoformat(period+"-01")
        except ValueError:fail(422,"Oy noto‘g‘ri")
        payments=list(db.scalars(select(m.SalaryPayment).where(m.SalaryPayment.tenant_id==t,m.SalaryPayment.user_id==eid,m.SalaryPayment.period==period)))
        adjustments=list(db.scalars(select(StaffAdjustment).where(StaffAdjustment.tenant_id==t,StaffAdjustment.user_id==eid,StaffAdjustment.period==period)))
        return dict(name=employee.full_name,payments=[asdict(x) for x in payments],adjustments=[asdict(x) for x in adjustments],paid=sum(x.amount for x in payments),advances=sum(x.amount for x in payments if x.note.startswith("Avans:")),debt=sum(x.amount for x in adjustments if x.kind=="debt"),deductions=sum(x.amount for x in adjustments if x.kind=="deduction"))
    @app.post("/api/v120/staff/{eid}/adjustments")
    def adjust(eid:str,p:AdjustmentIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner")
        t=user.tenant_id;employee=own(db,m.User,eid,t,True)
        if employee.role in ("owner","shop_viewer"):fail(422,"Xodimni tanlang")
        row=StaffAdjustment(id=uid(),tenant_id=t,user_id=eid,period=p.period,kind=p.kind,amount=p.amount,note=p.note,actor_id=user.id,created_at=datetime.now(timezone.utc))
        db.add(row);make_audit(db,user,"STAFF_ADJUSTMENT",row.id);save(db);return asdict(row)
