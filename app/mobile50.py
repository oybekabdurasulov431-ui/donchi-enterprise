"""Mobile customer portal: one login, one customer, read-only financial access."""
from fastapi import Depends
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import String, ForeignKey, select
from sqlalchemy.orm import Session, Mapped, mapped_column
from .db import Base, get_db
from . import models as m

class ShopLogin(Base):
    __tablename__="qp50_shop_logins"
    user_id:Mapped[str]=mapped_column(String(36),ForeignKey("users.id"),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    customer_id:Mapped[str]=mapped_column(String(36),ForeignKey("customers.id"),index=True)

class ShopAccountIn(BaseModel):
    customer_id:str
    email:EmailStr
    full_name:str=Field(min_length=2,max_length=120)
    password:str=Field(min_length=12,max_length=128)

def install(app):
    from .main import required_user,tenant_user,allowed,own,uid,save,fail,make_audit,password_hash,order_balance
    @app.post("/api/v50/shop-accounts")
    def account(p:ShopAccountIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager")
        c=own(db,m.Customer,p.customer_id,user.tenant_id)
        if c.customer_type not in ("shop","restaurant"):fail(422,"Do‘kon yoki restoran tanlang")
        if db.scalar(select(m.User).where(m.User.email==p.email.lower())):fail(409,"Email band")
        u=m.User(id=uid(),tenant_id=user.tenant_id,email=p.email.lower(),full_name=p.full_name,password_hash=password_hash(p.password),role="shop_viewer")
        db.add(u);db.flush()
        db.add(ShopLogin(user_id=u.id,tenant_id=user.tenant_id,customer_id=c.id))
        make_audit(db,user,"SHOP_ACCOUNT_CREATED",u.id);save(db)
        return {"id":u.id,"customer_id":c.id}
    @app.get("/api/v50/shop")
    def portal(user=Depends(required_user),db:Session=Depends(get_db)):
        allowed(user,"shop_viewer")
        link=db.get(ShopLogin,user.id)
        if not link or link.tenant_id!=user.tenant_id:fail(403,"Do‘kon biriktirilmagan")
        t=link.tenant_id;c=own(db,m.Customer,link.customer_id,t)
        names={p.id:p.name for p in db.scalars(select(m.Product).where(m.Product.tenant_id==t))}
        orders=[];dispatches=[];debt=0
        for o in db.scalars(select(m.Order).where(m.Order.tenant_id==t,m.Order.customer_id==c.id).order_by(m.Order.created_at.desc())):
            balance=order_balance(db,o)
            remaining=balance["remaining"] if o.status=="delivered" else 0
            debt+=remaining
            if len(orders)<300:orders.append(dict(id=o.id,product=names.get(o.product_id,"—"),qty=o.qty,status=o.status,total=balance["total"],remaining=remaining,created_at=o.created_at))
        for d in db.scalars(select(m.ShopDispatch).where(m.ShopDispatch.tenant_id==t,m.ShopDispatch.customer_id==c.id).order_by(m.ShopDispatch.created_at.desc())):
            owing=d.sold_qty*d.unit_price-d.paid;debt+=owing
            if len(dispatches)<300:dispatches.append(dict(id=d.id,product=names.get(d.product_id,"—"),qty=d.qty,sold=d.sold_qty,returned=d.returned_qty,unsold=d.qty-d.sold_qty-d.returned_qty,paid=d.paid,debt=owing,created_at=d.created_at))
        return dict(name=c.name,debt=debt,orders=orders,dispatches=dispatches)
