from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from decimal import Decimal
from io import BytesIO
from fastapi import Depends, UploadFile, File
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, DateTime, select
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as m
TZ=ZoneInfo("Asia/Tashkent")
class SaleCost(Base):
    __tablename__="cake130_sale_cost"
    source_id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    kind:Mapped[str]=mapped_column(String(12))
    cost:Mapped[int|None]=mapped_column(Integer,nullable=True)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True))
class RoutePlan(Base):
    __tablename__="cake130_route_plan"
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    day:Mapped[str]=mapped_column(String(10))
    driver_id:Mapped[str]=mapped_column(String(36))
    customer_id:Mapped[str]=mapped_column(String(36))
    product_id:Mapped[str]=mapped_column(String(36))
    qty:Mapped[int]=mapped_column(Integer)
class RouteIn(BaseModel):
    day:date
    driver_id:str
    customer_id:str
    product_id:str
    qty:int=Field(gt=0,le=100000)
class PriceIn(BaseModel):
    price:int=Field(ge=0,le=100000000)
def weighted_cost(qty,batches):
    units=sum(n for n,c in batches)
    return int(round(Decimal(sum(c for n,c in batches))*qty/units)) if units>0 else None
def snapshot_cost(db,t,source,kind,product,qty):
    rows=db.scalars(select(m.Batch).where(m.Batch.tenant_id==t,m.Batch.product_id==product,m.Batch.status=="completed"))
    cost=weighted_cost(qty,[(b.qty,b.cost_total) for b in rows if b.qty>0])
    db.add(SaleCost(source_id=source,tenant_id=t,kind=kind,cost=cost,created_at=datetime.now(timezone.utc)))
def bounds(day):
    start=datetime.combine(day,datetime.min.time(),TZ).astimezone(timezone.utc)
    return start,start+timedelta(days=1)
def install(app):
    from .main import tenant_user,allowed,own,uid,save,fail,make_audit,asdict
    from .simple120 import BusinessExtra
    @app.get("/api/v130/receipt-brand")
    def brand(user=Depends(tenant_user),db:Session=Depends(get_db)):
        r=db.get(BusinessExtra,user.tenant_id)
        return {"phone":r.phone if r else "", "logo":r.logo if r else ""}
    @app.get("/api/v130/stock")
    def stock(day:date|None=None,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","warehouse","baker","accountant")
        t=user.tenant_id
        products={x.id:x.name for x in db.scalars(select(m.Product).where(m.Product.tenant_id==t))}
        actors={x.id:x.full_name for x in db.scalars(select(m.User).where(m.User.tenant_id==t))}
        q=select(m.StockMovement).where(m.StockMovement.tenant_id==t,m.StockMovement.kind=="product")
        if day:
            start,end=bounds(day);q=q.where(m.StockMovement.created_at>=start,m.StockMovement.created_at<end)
        return [dict(product=products.get(x.item_id,"—"),actor=actors.get(x.actor_id,"—"),delta=x.delta,reason=x.reason,created_at=x.created_at) for x in db.scalars(q.order_by(m.StockMovement.created_at.desc()).limit(500))]
    @app.get("/api/v130/routes")
    def routes(day:date|None=None,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","warehouse","courier")
        t=user.tenant_id;day=day or datetime.now(TZ).date()
        users={x.id:x.full_name for x in db.scalars(select(m.User).where(m.User.tenant_id==t,m.User.role=="courier",m.User.active==True))}
        shops={x.id:x.name for x in db.scalars(select(m.Customer).where(m.Customer.tenant_id==t,m.Customer.customer_type.in_(["shop","restaurant"])))}
        products={x.id:x.name for x in db.scalars(select(m.Product).where(m.Product.tenant_id==t))}
        q=select(RoutePlan).where(RoutePlan.tenant_id==t,RoutePlan.day==day.isoformat())
        if user.role=="courier":q=q.where(RoutePlan.driver_id==user.id)
        rows=[dict(**asdict(x),driver=users.get(x.driver_id,"—"),shop=shops.get(x.customer_id,"—"),product=products.get(x.product_id,"—")) for x in db.scalars(q)]
        return dict(day=day.isoformat(),rows=rows,drivers=users if user.role!="courier" else {},shops=shops if user.role!="courier" else {},products=products if user.role!="courier" else {})
    @app.post("/api/v130/routes")
    def route_add(p:RouteIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","warehouse")
        t=user.tenant_id;driver=own(db,m.User,p.driver_id,t);shop=own(db,m.Customer,p.customer_id,t);own(db,m.Product,p.product_id,t)
        if driver.role!="courier" or not driver.active or shop.customer_type not in ("shop","restaurant"):fail(422,"Haydovchi va do‘konni tekshiring")
        row=RoutePlan(id=uid(),tenant_id=t,day=p.day.isoformat(),driver_id=p.driver_id,customer_id=p.customer_id,product_id=p.product_id,qty=p.qty)
        db.add(row);make_audit(db,user,"ROUTE_PLAN_CREATED",row.id);save(db);return asdict(row)
    @app.get("/api/v130/shop-balance/{cid}")
    def shop_balance(cid:str,day:date|None=None,period:str='day',user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","cashier","accountant")
        t=user.tenant_id;c=own(db,m.Customer,cid,t);day=day or datetime.now(TZ).date()
        from .simple120 import period_bounds
        try:first,last=period_bounds(day,period)
        except ValueError:fail(422,'Davr noto‘g‘ri')
        start,_=bounds(first);_,end=bounds(last)
        opening=0;new=0;paid=0;returns=0;refunds=0
        def add(stamp,kind,value):
            nonlocal opening,new,paid,returns,refunds
            if stamp is None:return
            if stamp.tzinfo is None:stamp=stamp.replace(tzinfo=timezone.utc)
            sign=1 if kind in ("sale","refund") else -1
            if stamp<start:opening+=sign*value
            elif stamp<end:
                if kind=="sale":new+=value
                elif kind=="paid":paid+=value
                elif kind=="return":returns+=value
                else:refunds+=value
        for o in db.scalars(select(m.Order).where(m.Order.tenant_id==t,m.Order.customer_id==cid,m.Order.status=="delivered")):
            d=db.scalar(select(m.Delivery).where(m.Delivery.tenant_id==t,m.Delivery.order_id==o.id,m.Delivery.status=="delivered"))
            if d:add(d.delivered_at,"sale",o.qty*o.unit_price)
            for model,kind in [(m.Payment,"paid"),(m.ReturnRecord,"return"),(m.Refund,"refund")]:
                for x in db.scalars(select(model).where(model.tenant_id==t,model.order_id==o.id)):add(x.created_at,kind,x.amount)
        ids=select(m.ShopDispatch.id).where(m.ShopDispatch.tenant_id==t,m.ShopDispatch.customer_id==cid)
        for e in db.scalars(select(m.DispatchEvent).where(m.DispatchEvent.tenant_id==t,m.DispatchEvent.dispatch_id.in_(ids))):
            if e.kind in ("sold","paid"):add(e.created_at,"sale" if e.kind=="sold" else "paid",e.amount)
        return dict(name=c.name,day=day.isoformat(),first=first.isoformat(),last=last.isoformat(),opening=opening,new=new,paid=paid,returns=returns,refunds=refunds,closing=opening+new-paid-returns+refunds,note="Faqat qayd etilgan operatsiyalar; kiritilmagan eski qarzlar va topshirilmagan buyurtma avanslari kirmaydi.")
    @app.post("/api/v130/products/{pid}/price")
    def price(pid:str,p:PriceIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager")
        obj=own(db,m.Product,pid,user.tenant_id,True);old=obj.price;obj.price=p.price
        make_audit(db,user,"PRODUCT_PRICE_CHANGED",f"{pid}: {old} -> {p.price}");save(db);return {"ok":True}
    @app.get("/api/v130/audit")
    def audit(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager")
        t=user.tenant_id;actors={x.id:x.full_name for x in db.scalars(select(m.User).where(m.User.tenant_id==t))}
        return [dict(**asdict(x),actor=actors.get(x.actor_id,"—")) for x in db.scalars(select(m.Audit).where(m.Audit.tenant_id==t).order_by(m.Audit.created_at.desc()).limit(500))]
    @app.get("/api/v130/export/{kind}")
    def export(kind:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","accountant")
        from openpyxl import Workbook
        t=user.tenant_id
        fields={"products":(m.Product,["name","sku","price","shelf_life_days"]),"shops":(m.Customer,["name","phone","address","customer_type"]),"orders":(m.Order,["id","customer_id","product_id","qty","unit_price","status"]),"stock":(m.StockMovement,["item_id","delta","reason","actor_id"])}
        if kind not in fields:fail(404,"Hisobot topilmadi")
        model,cols=fields[kind];wb=Workbook();ws=wb.active;ws.append(cols)
        q=select(model).where(model.tenant_id==t)
        if kind=="shops":q=q.where(m.Customer.customer_type.in_(["shop","restaurant"]))
        for x in db.scalars(q.limit(10000)):
            ws.append([getattr(x,k) for k in cols])
            for cell in ws[ws.max_row]:
                if isinstance(cell.value,str):cell.data_type="s"
        out=BytesIO();wb.save(out)
        return Response(out.getvalue(),media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",headers={"Content-Disposition":f'attachment; filename="cake-{kind}.xlsx"'})
    @app.post("/api/v130/import/{kind}")
    def import_sheet(kind:str,file:UploadFile=File(...),user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner")
        from openpyxl import load_workbook
        import zipfile
        raw=file.file.read(1000001)
        if len(raw)>1000000:fail(422,"Fayl 1 MB dan oshmasin")
        try:
            with zipfile.ZipFile(BytesIO(raw)) as z:
                if sum(x.file_size for x in z.infolist())>12000000:raise ValueError()
            wb=load_workbook(BytesIO(raw),read_only=True,data_only=False)
            it=wb.active.iter_rows(values_only=True);header=tuple(next(it))
            expected=("name","sku","price","shelf_life_days") if kind=="products" else ("name","phone","address","customer_type") if kind=="shops" else ()
            if not expected or header!=expected:raise ValueError()
            rows=[]
            for row in it:
                if not any(v is not None for v in row):continue
                if len(rows)>=500 or len(row)!=4 or any(isinstance(v,str) and v.startswith("=") for v in row):raise ValueError()
                rows.append(row)
            wb.close()
        except Exception:fail(422,"Excel shabloni yoki qatorlari noto‘g‘ri")
        t=user.tenant_id
        db.scalar(select(m.Tenant).where(m.Tenant.id==t).with_for_update())
        seen=set(db.scalars(select(m.Product.sku).where(m.Product.tenant_id==t))) if kind=="products" else set(db.scalars(select(m.Customer.name).where(m.Customer.tenant_id==t)))
        for a,b,c,d in rows:
            name=str(a or "").strip()
            if not 2<=len(name)<=120:fail(422,"Nom noto‘g‘ri")
            if kind=="products":
                sku=str(b or "").strip()
                if not sku or len(sku)>60 or sku in seen or type(c)!=int or not 0<=c<=100000000 or type(d)!=int or not 1<=d<=365:fail(422,"Kod, narx, yaroqlilik yoki takroriy mahsulotni tekshiring")
                seen.add(sku);db.add(m.Product(id=uid(),tenant_id=t,name=name,sku=sku,price=c,shelf_life_days=d))
            else:
                phone=str(b or "");address=str(c or "")
                if name in seen or len(phone)>30 or len(address)>220 or d not in ("shop","restaurant"):fail(422,"Do‘kon yoki takroriy nomni tekshiring")
                seen.add(name);db.add(m.Customer(id=uid(),tenant_id=t,name=name,phone=phone,address=address,customer_type=d))
        make_audit(db,user,"EXCEL_IMPORT",f"{kind}: {len(rows)}");save(db);return {"count":len(rows)}
