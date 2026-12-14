"""UNUM persistent in-app notifications. No browser push credentials required."""
import asyncio, logging, json
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from fastapi import Depends, Query
from sqlalchemy import String, Text, DateTime, select, func
from sqlalchemy.orm import Mapped, mapped_column, Session
from sqlalchemy.exc import IntegrityError
from .db import Base, get_db, SessionLocal
from . import models as m
TZ=ZoneInfo("Asia/Tashkent")
REPORT_ROLES=("owner","manager","accountant")
ORDER_ROLES=("owner","manager","cashier")

class DailyNotice(Base):
    __tablename__="unum_daily_notices"
    tenant_id:Mapped[str]=mapped_column(String(36),primary_key=True)
    day:Mapped[str]=mapped_column(String(10),primary_key=True)
    content:Mapped[str]=mapped_column(Text)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True))

class NoticeRead(Base):
    __tablename__="unum_notice_reads"
    user_id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),primary_key=True)
    key:Mapped[str]=mapped_column(String(64),primary_key=True)

def due_day(now):
    local=now.astimezone(TZ)
    return local.date() if local.hour>=20 else local.date()-timedelta(days=1)

def create_report(db,app,tenant_id,day,now):
    if db.get(DailyNotice,(tenant_id,day.isoformat())):return
    report=app.state.unum_daily(day,tenant_id,db)
    db.add(DailyNotice(tenant_id=tenant_id,day=day.isoformat(),content=json.dumps(report,ensure_ascii=False),created_at=now))
    try:db.commit()
    except IntegrityError:db.rollback()

def sweep(app):
    now=datetime.now(timezone.utc);day=due_day(now)
    with SessionLocal() as db:
        tenants=list(db.scalars(select(m.Tenant).where(m.Tenant.active==True)))
        for t in tenants:
            try:
                created=t.created_at
                if created.tzinfo is None:created=created.replace(tzinfo=timezone.utc)
                if created.astimezone(TZ).date()>day:continue
                create_report(db,app,t.id,day,now)
            except Exception:
                db.rollback();logging.exception("UNUM daily notification generation failed")

async def run_scheduler(app):
    while True:
        try:await asyncio.to_thread(sweep,app)
        except Exception:logging.exception("UNUM notification scheduler failed")
        await asyncio.sleep(30)

def install(app):
    from .main import tenant_user,fail
    def entries(user,db):
        t=user.tenant_id
        items=[]
        if user.role in REPORT_ROLES:
            for n in db.scalars(select(DailyNotice).where(DailyNotice.tenant_id==t).order_by(DailyNotice.day.desc())):
                r=json.loads(n.content)
                items.append(dict(key="day:"+n.day,kind="daily",title=n.day+" · 20:00 hisobot",description=f"Savdo: {r['net_sales']:,} so‘m · Tushum: {r['cash']+r['card']+r['transfer']+r['dispatch_paid']:,} so‘m · Xarajat: {r['expenses']:,} so‘m · Pishirildi: {r['produced']} dona",created_at=n.created_at,day=n.day))
        if user.role in ORDER_ROLES:
            cutoff=datetime.now(timezone.utc)-timedelta(days=7)
            for o in db.scalars(select(m.Order).where(m.Order.tenant_id==t,m.Order.status.in_(["new","ready"]))):
                items.append(dict(key="order:"+o.id,kind="order",title="Bajarilmagan buyurtma #"+o.id[:8],description=str(o.qty)+" dona",created_at=o.created_at))
        if user.role in REPORT_ROLES:
            now=datetime.now(timezone.utc);day=now.astimezone(TZ).date()
            for i in db.scalars(select(m.Ingredient).where(m.Ingredient.tenant_id==t,m.Ingredient.stock<=m.Ingredient.min_stock)):
                items.append(dict(key="stock:"+i.id+":"+day.isoformat(),kind="stock",title=i.name+" kam qoldi",description=f"{i.stock} {i.unit}",created_at=now))
            for d in db.scalars(select(m.ShopDispatch).where(m.ShopDispatch.tenant_id==t)):
                remaining=d.sold_qty*d.unit_price-d.paid
                if remaining>0:items.append(dict(key="debt:"+d.id+":"+day.isoformat(),kind="debt",title="Do‘kon qarzi",description=f"{remaining:,} so‘m",created_at=now))
            for b in db.scalars(select(m.Batch).where(m.Batch.tenant_id==t,m.Batch.status=="completed",m.Batch.expiry_at<=now+timedelta(days=2))):
                product=db.get(m.Product,b.product_id)
                if product and product.tenant_id==t and product.stock>0:items.append(dict(key="expiry:"+b.id+":"+day.isoformat(),kind="expiry",title=product.name+" — partiya muddatini tekshiring",description="Partiya qoldig‘i alohida yuritilmaydi; ombordagi mahsulotni tekshiring.",created_at=now))
        reads=set(db.scalars(select(NoticeRead.key).where(NoticeRead.user_id==user.id,NoticeRead.tenant_id==t)))
        for item in items:item["read"]=item["key"] in reads
        items.sort(key=lambda x:x["created_at"].replace(tzinfo=timezone.utc) if x["created_at"].tzinfo is None else x["created_at"],reverse=True)
        return items
    @app.get("/api/v80/notices")
    def notices(user=Depends(tenant_user),db:Session=Depends(get_db)):
        items=entries(user,db)
        return dict(unread=sum(not x["read"] for x in items),items=items[:200],note="Hisobot har kuni Toshkent vaqti bilan 20:00 dan keyin serverda saqlanadi. Bu ichki xabarnoma, telefon push xabari emas.")
    @app.post("/api/v80/notices/read")
    def mark(payload:dict,user=Depends(tenant_user),db:Session=Depends(get_db)):
        keys={x["key"] for x in entries(user,db) if not x["read"]}
        if payload.get("all") is True:chosen=keys
        else:
            key=payload.get("key")
            if not isinstance(key,str) or key not in keys:return {"ok":True}
            chosen={key}
        for key in chosen:db.add(NoticeRead(user_id=user.id,tenant_id=user.tenant_id,key=key))
        try:db.commit()
        except IntegrityError:db.rollback()
        return {"ok":True}
    @app.get("/api/v80/search")
    def search(q:str=Query(min_length=2,max_length=80),user=Depends(tenant_user),db:Session=Depends(get_db)):
        t=user.tenant_id;out=[]
        def match(model,field,page,label,extra=None):
            conditions=[model.tenant_id==t,func.lower(field).contains(q.lower(),autoescape=True)]
            if extra is not None:conditions.append(extra)
            for r in db.scalars(select(model).where(*conditions).limit(8)):
                out.append({"page":page,"label":getattr(r,field.key),"kind":label,"id":r.id})
        if user.role in ("owner","manager","cashier","warehouse","baker","accountant"):
            match(m.Product,m.Product.name,"products","Mahsulot")
        if user.role in ("owner","manager","cashier","accountant"):
            match(m.Customer,m.Customer.name,"customers","Mijoz")
        if user.role in ("owner","manager","accountant"):
            match(m.User,m.User.full_name,"staff","Xodim",m.User.role!="shop_viewer")
        if user.role in ("owner","manager","warehouse","baker"):
            match(m.Ingredient,m.Ingredient.name,"ingredients","Xomashyo")
        if user.role in ("owner","manager","cashier","accountant","baker","warehouse","courier"):
            customers=select(m.Customer.id).where(m.Customer.tenant_id==t,func.lower(m.Customer.name).contains(q.lower(),autoescape=True))
            from sqlalchemy import or_
            for o in db.scalars(select(m.Order).where(m.Order.tenant_id==t,or_(func.lower(m.Order.id).contains(q.lower(),autoescape=True),m.Order.customer_id.in_(customers))).order_by(m.Order.created_at.desc()).limit(8)):
                c=db.get(m.Customer,o.customer_id)
                out.append({"page":"orders","label":"#"+o.id[:8]+" · "+(c.name if c and c.tenant_id==t else "—"),"kind":"Buyurtma","id":o.id})
        return out
