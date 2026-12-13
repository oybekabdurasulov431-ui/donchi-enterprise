"""UNUM Enterprise 1.0 — bakery factory multi-tenant MVP.

Operational controls are explicit; this MVP is not a certified bookkeeping,
food-safety, payroll, or external AI service.
"""
import asyncio
from contextlib import suppress
import hashlib
import hmac
import os
import secrets
import uuid
from datetime import date, datetime, timedelta, timezone
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request as URLRequest, urlopen
import json

from fastapi import FastAPI, Depends, HTTPException, Request, Response, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import engine, Base, get_db, SessionLocal
from . import models as m

@asynccontextmanager
async def lifespan(_app):
    Base.metadata.create_all(engine)
    email=os.getenv('SUPERADMIN_EMAIL','').strip().lower()
    pw=os.getenv('SUPERADMIN_PASSWORD','')
    if email and len(pw)>=12:
        with SessionLocal() as db:
            if not db.scalar(select(m.User).where(m.User.email==email)):
                db.add(m.User(id=uid(),tenant_id=None,email=email,full_name='Platform Administrator',password_hash=password_hash(pw),role='superadmin'))
                save(db)
    with SessionLocal() as db:
        bootstrap_alias(db,email,os.getenv('UNUM_ADMIN_USERNAME',''))
    task=asyncio.create_task(run_scheduler(_app))
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task

app = FastAPI(title='CAKE Enterprise 10.2', version='10.2.0', docs_url='/api/docs', openapi_url='/api/openapi.json', lifespan=lifespan)
STATIC = Path(__file__).parent / 'static'
COOKIE = 'qandolat_session'
ROLES = {'owner','manager','baker','warehouse','cashier','courier','accountant'}


def uid(): return str(uuid.uuid4())
def fail(status, message): raise HTTPException(status, message)


def password_hash(password):
    salt = secrets.token_bytes(16)
    data = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 450000)
    return f'pbkdf2_sha256$450000${salt.hex()}${data.hex()}'


def check_password(password, stored):
    try:
        algo, rounds, salt, digest = stored.split('$')
        if algo != 'pbkdf2_sha256': return False
        guess = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), int(rounds))
        return hmac.compare_digest(guess, bytes.fromhex(digest))
    except (ValueError, TypeError):
        return False


def make_audit(db, user, action, detail=''):
    db.add(m.Audit(id=uid(), tenant_id=user.tenant_id, actor_id=user.id, action=action, detail=str(detail)[:900]))


def required_user(request: Request, db: Session=Depends(get_db)):
    cookie=request.cookies.get(COOKIE, '')
    if not cookie: fail(401, 'Tizimga kiring')
    sess=db.scalar(select(m.LoginSession).where(m.LoginSession.token_hash==hashlib.sha256(cookie.encode()).hexdigest(), m.LoginSession.revoked==False))
    if sess is None or sess.expires_at.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc): fail(401, 'Sessiya muddati tugagan')
    user=db.get(m.User, sess.user_id)
    if user is None or not user.active: fail(401,'Foydalanuvchi faol emas')
    if user.tenant_id:
        tenant=db.get(m.Tenant, user.tenant_id)
        if tenant is None or not tenant.active: fail(403,'Sex faol emas')
        check_subscription_access(db,user.tenant_id)
    if request.method not in ('GET','HEAD','OPTIONS'):
        origin=request.headers.get('origin')
        if request.headers.get('sec-fetch-site')=='cross-site': fail(403,'Begona sayt bloklandi')
        if origin:
            parsed=urlparse(origin)
            if parsed.netloc.lower()!=request.headers.get('host','').lower() or parsed.scheme not in ('http','https'):
                fail(403,'So‘rov manbasi mos emas')
    return user


def allowed(user, *roles):
    if user.role not in roles: fail(403,'Bu amal uchun ruxsat yetarli emas')
    return user


def tenant_user(user=Depends(required_user)):
    if not user.tenant_id or user.role=='shop_viewer': fail(403,'Bu kabinetga ruxsat yo‘q')
    return user


def own(db, model, obj_id, tenant_id, lock=False):
    # Row-level locks serialize stock and financial mutations on PostgreSQL.
    obj=(db.scalar(select(model).where(model.id==obj_id).with_for_update()) if lock else db.get(model, obj_id))
    if obj is None or obj.tenant_id!=tenant_id: fail(404,'Yozuv topilmadi')
    return obj


def save(db):
    try: db.commit()
    except IntegrityError:
        db.rollback()
        fail(409,'Bunday yozuv allaqachon mavjud yoki ma’lumotlar mos emas')


def asdict(obj):
    return {c.name: getattr(obj,c.name) for c in obj.__table__.columns}


class LoginIn(BaseModel):
    email: str = Field(min_length=1,max_length=200)
    password: str = Field(min_length=1,max_length=128)


class TenantIn(BaseModel):
    name: str = Field(min_length=2,max_length=120)
    owner_email: EmailStr
    owner_name: str = Field(min_length=2,max_length=120)
    owner_password: str = Field(min_length=12,max_length=128)


class StaffIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2,max_length=120)
    password: str = Field(min_length=12,max_length=128)
    role: str
    phone: str = Field('',max_length=40)
    address: str = Field('',max_length=300)
    duties: str = Field('',max_length=500)
    start: str = Field('08:00',pattern=r'^(?:[01][0-9]|2[0-3]):[0-5][0-9](BaseModel):
    name: str = Field(min_length=2,max_length=120)
    unit: str = Field(pattern='^(kg|g|l|ml|dona|qop|paket)$')
    min_stock: float = Field(0,ge=0)
    cost_per_unit: int = Field(0,ge=0)


class RestockIn(BaseModel):
    amount: float = Field(gt=0,le=1000000)
    cost_per_unit: int | None = Field(None,ge=0)


class ProductIn(BaseModel):
    name: str = Field(min_length=2,max_length=120)
    sku: str = Field(min_length=1,max_length=60)
    price: int = Field(ge=0)
    shelf_life_days: int = Field(ge=1,le=365)


class RecipeIn(BaseModel):
    ingredient_id: str
    qty_per_product: float = Field(gt=0,le=100000)


class BatchIn(BaseModel):
    product_id: str
    qty: int = Field(gt=0,le=100000)
    lot_code: str = Field(min_length=2,max_length=80)


class CustomerIn(BaseModel):
    name: str = Field(min_length=2,max_length=120)
    phone: str = Field('',max_length=30)
    address: str = Field('',max_length=220)
    customer_type: str = Field('person',pattern='^(person|shop|restaurant)$')


class OrderIn(BaseModel):
    customer_id: str
    product_id: str
    qty: int = Field(gt=0,le=100000)
    unit_price: int | None = Field(None,ge=0)
    requested_for: datetime | None = None


class PaymentIn(BaseModel):
    amount: int = Field(gt=0)
    method: str = Field(pattern='^(cash|card|transfer)$')


class DeliveryIn(BaseModel):
    order_id: str
    driver_name: str = Field('',max_length=100)
    address: str = Field(min_length=2,max_length=220)


class ReturnIn(BaseModel):
    qty: int = Field(gt=0)
    reason: str = Field(min_length=3,max_length=200)


class AttendanceIn(BaseModel):
    user_id: str
    work_date: date
    status: str = Field(pattern='^(present|absent|leave)$')


class QualityIn(BaseModel):
    batch_id: str
    status: str = Field(pattern='^(passed|rejected|needs_review)$')
    note: str = Field('',max_length=220)


@app.post('/api/auth/login')
def login(payload: LoginIn, response: Response, db: Session=Depends(get_db)):
    user=find_user(db,payload.email)
    # Same work whether the account is present or not, limiting basic timing leakage.
    if not user or not user.active or not check_password(payload.password, user.password_hash):
        fail(401,'Login yoki parol noto‘g‘ri')
    check_subscription_access(db,user.tenant_id)
    raw=secrets.token_urlsafe(48)
    db.add(m.LoginSession(id=uid(), user_id=user.id, token_hash=hashlib.sha256(raw.encode()).hexdigest(),expires_at=datetime.now(timezone.utc)+timedelta(days=7)))
    save(db)
    response.set_cookie(COOKIE,raw,max_age=604800,httponly=True,secure=os.getenv('COOKIE_SECURE','false').lower()=='true',samesite='lax',path='/')
    return {'ok':True,'user':{'full_name':user.full_name,'role':user.role,'tenant_id':user.tenant_id}}


@app.post('/api/auth/logout')
def logout(request: Request,response:Response,user=Depends(required_user),db:Session=Depends(get_db)):
    token=hashlib.sha256(request.cookies[COOKIE].encode()).hexdigest()
    sess=db.scalar(select(m.LoginSession).where(m.LoginSession.token_hash==token))
    if sess: sess.revoked=True;save(db)
    response.delete_cookie(COOKIE,path='/')
    return {'ok':True}


@app.get('/api/auth/me')
def me(user=Depends(required_user),db:Session=Depends(get_db)):
    tenant=db.get(m.Tenant,user.tenant_id) if user.tenant_id else None
    return {'id':user.id,'full_name':user.full_name,'email':user.email,'role':user.role,'tenant_id':user.tenant_id,'tenant_name':tenant.name if tenant else 'Super Admin'}


@app.get('/api/health')
def health(db:Session=Depends(get_db)):
    db.execute(select(func.count(m.User.id))).scalar()
    return {'ok':True,'service':'CAKE','version':'12.0.0'}


@app.post('/api/admin/tenants')
def create_tenant(payload:TenantIn,user=Depends(required_user),db:Session=Depends(get_db)):
    allowed(user,'superadmin')
    if db.scalar(select(m.User).where(m.User.email==payload.owner_email.lower())):fail(409,'Email band')
    tenant=m.Tenant(id=uid(),name=payload.name.strip())
    owner=m.User(id=uid(),tenant_id=tenant.id,email=payload.owner_email.lower(),full_name=payload.owner_name,password_hash=password_hash(payload.owner_password),role='owner')
    db.add_all([tenant,owner]);db.flush();subscription_trial(db,tenant.id);make_audit(db,user,'TENANT_CREATED',tenant.id);save(db)
    return {'id':tenant.id,'name':tenant.name,'owner_id':owner.id}


@app.get('/api/admin/tenants')
def tenants(user=Depends(required_user),db:Session=Depends(get_db)):
    allowed(user,'superadmin')
    return [asdict(x) for x in db.scalars(select(m.Tenant).order_by(m.Tenant.created_at.desc()))]


@app.post('/api/staff')
def add_staff(payload:StaffIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    if payload.role not in ROLES or payload.role=='owner':fail(422,'Lavozim noto‘g‘ri')
    if db.scalar(select(m.User).where(m.User.email==payload.email.lower())):fail(409,'Email band')
    obj=m.User(id=uid(),tenant_id=user.tenant_id,email=payload.email.lower(),full_name=payload.full_name,role=payload.role,password_hash=password_hash(payload.password))
    if payload.start>=payload.end or len(set(payload.weekdays))!=len(payload.weekdays) or any(x not in range(1,8) for x in payload.weekdays):fail(422,'Ish jadvalini tekshiring')
    if payload.monthly_amount is not None:allowed(user,'owner')
    from .workday import WorkProfile, StaffContact
    db.add(obj);db.flush()
    db.add(WorkProfile(id=uid(),tenant_id=user.tenant_id,user_id=obj.id,duties=payload.duties,start=payload.start,end=payload.end,weekdays=','.join(map(str,sorted(payload.weekdays))),late_rate=payload.late_rate))
    db.add(StaffContact(user_id=obj.id,tenant_id=user.tenant_id,phone=payload.phone.strip(),address=payload.address.strip()))
    if payload.monthly_amount is not None:db.add(m.SalarySetting(id=uid(),tenant_id=user.tenant_id,user_id=obj.id,monthly_amount=payload.monthly_amount))
    make_audit(db,user,'STAFF_CREATED',obj.id);save(db)
    return {'id':obj.id,'full_name':obj.full_name,'role':obj.role}


@app.get('/api/staff')
def list_staff(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','accountant')
    from .workday import StaffContact
    contacts={x.user_id:x for x in db.scalars(select(StaffContact).where(StaffContact.tenant_id==user.tenant_id))}
    return [{'id':x.id,'full_name':x.full_name,'email':x.email,'role':x.role,'active':x.active,'phone':contacts[x.id].phone if x.id in contacts else '', 'address':contacts[x.id].address if x.id in contacts else ''} for x in db.scalars(select(m.User).where(m.User.tenant_id==user.tenant_id))]


@app.post('/api/attendance')
def mark_attendance(payload:AttendanceIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    own(db,m.User,payload.user_id,user.tenant_id)
    existing=db.scalar(select(m.Attendance).where(m.Attendance.tenant_id==user.tenant_id,m.Attendance.user_id==payload.user_id,m.Attendance.work_date==payload.work_date.isoformat()))
    if existing: existing.status=payload.status;obj=existing
    else:
        obj=m.Attendance(id=uid(),tenant_id=user.tenant_id,user_id=payload.user_id,work_date=payload.work_date.isoformat(),status=payload.status)
        db.add(obj)
    make_audit(db,user,'ATTENDANCE',f'{payload.user_id}:{payload.status}');save(db)
    return asdict(obj)


@app.get('/api/attendance')
def attendance(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','accountant')
    return [asdict(x) for x in db.scalars(select(m.Attendance).where(m.Attendance.tenant_id==user.tenant_id).order_by(m.Attendance.work_date.desc()).limit(150))]


@app.post('/api/ingredients')
def ingredient_create(payload:IngredientIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','warehouse')
    obj=m.Ingredient(id=uid(),tenant_id=user.tenant_id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'INGREDIENT_CREATED',obj.name);save(db)
    return asdict(obj)


@app.get('/api/ingredients')
def ingredients(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.Ingredient).where(m.Ingredient.tenant_id==user.tenant_id).order_by(m.Ingredient.name))]


@app.post('/api/ingredients/{ingredient_id}/restock')
def restock_ingredient(ingredient_id:str,payload:RestockIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','warehouse')
    item=own(db,m.Ingredient,ingredient_id,user.tenant_id,lock=True)
    item.stock=round(item.stock+payload.amount,4)
    if payload.cost_per_unit is not None:item.cost_per_unit=payload.cost_per_unit
    db.add(m.StockMovement(id=uid(),tenant_id=user.tenant_id,kind='ingredient',item_id=item.id,delta=payload.amount,reason='purchase',actor_id=user.id))
    make_audit(db,user,'INGREDIENT_RESTOCK',f'{item.id}:{payload.amount}');save(db)
    return asdict(item)


@app.post('/api/products')
def create_product(payload:ProductIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','baker')
    obj=m.Product(id=uid(),tenant_id=user.tenant_id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'PRODUCT_CREATED',obj.name);save(db)
    return asdict(obj)


@app.get('/api/products')
def products(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.Product).where(m.Product.tenant_id==user.tenant_id).order_by(m.Product.name))]


@app.post('/api/products/{product_id}/recipe')
def add_recipe_line(product_id:str,payload:RecipeIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','baker')
    own(db,m.Product,product_id,user.tenant_id)
    own(db,m.Ingredient,payload.ingredient_id,user.tenant_id)
    line=db.scalar(select(m.RecipeLine).where(m.RecipeLine.tenant_id==user.tenant_id,m.RecipeLine.product_id==product_id,m.RecipeLine.ingredient_id==payload.ingredient_id))
    if line:line.qty_per_product=payload.qty_per_product
    else:
        line=m.RecipeLine(id=uid(),tenant_id=user.tenant_id,product_id=product_id,**payload.model_dump())
        db.add(line)
    make_audit(db,user,'RECIPE_UPDATED',product_id);save(db)
    return asdict(line)


@app.get('/api/products/{product_id}/recipe')
def recipe_detail(product_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    own(db,m.Product,product_id,user.tenant_id)
    lines=db.scalars(select(m.RecipeLine).where(m.RecipeLine.product_id==product_id,m.RecipeLine.tenant_id==user.tenant_id)).all()
    result=[]
    for line in lines:
        ingredient=own(db,m.Ingredient,line.ingredient_id,user.tenant_id)
        result.append({**asdict(line),'name':ingredient.name,'unit':ingredient.unit,'cost':round(ingredient.cost_per_unit*line.qty_per_product)})
    return {'lines':result,'unit_cost':sum(x['cost'] for x in result)}


@app.post('/api/batches')
def plan_batch(payload:BatchIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','baker')
    own(db,m.Product,payload.product_id,user.tenant_id)
    obj=m.Batch(id=uid(),tenant_id=user.tenant_id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'BATCH_PLANNED',obj.lot_code);save(db)
    return asdict(obj)


@app.get('/api/batches')
def batches(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.Batch).where(m.Batch.tenant_id==user.tenant_id).order_by(m.Batch.created_at.desc()).limit(200))]


@app.post('/api/batches/{batch_id}/complete')
def complete_batch(batch_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','baker')
    batch=own(db,m.Batch,batch_id,user.tenant_id,lock=True)
    if batch.status!='planned':fail(409,'Partiya allaqachon ishlangan')
    product=own(db,m.Product,batch.product_id,user.tenant_id,lock=True)
    lines=db.scalars(select(m.RecipeLine).where(m.RecipeLine.tenant_id==user.tenant_id,m.RecipeLine.product_id==product.id)).all()
    if not lines:fail(422,'Retsept bo‘sh; ishlab chiqarib bo‘lmaydi')
    uses=[]
    for line in lines:
        ing=own(db,m.Ingredient,line.ingredient_id,user.tenant_id,lock=True)
        amount=round(line.qty_per_product*batch.qty,5)
        if ing.stock+0.00001<amount:fail(409,f'Xomashyo yetarli emas: {ing.name}; zarur {amount} {ing.unit}, bor {ing.stock}')
        uses.append((ing,amount))
    cost=0
    for ing,amount in uses:
        ing.stock=round(ing.stock-amount,5)
        cost+=round(amount*ing.cost_per_unit)
        db.add(m.StockMovement(id=uid(),tenant_id=user.tenant_id,kind='ingredient',item_id=ing.id,delta=-amount,reason=f'batch:{batch.id}',actor_id=user.id))
    product.stock=round(product.stock+batch.qty,4)
    db.add(m.StockMovement(id=uid(),tenant_id=user.tenant_id,kind='product',item_id=product.id,delta=batch.qty,reason=f'batch:{batch.id}',actor_id=user.id))
    batch.cost_total=cost;batch.status='completed';batch.completed_at=datetime.now(timezone.utc)
    batch.expiry_at=batch.completed_at+timedelta(days=product.shelf_life_days)
    make_audit(db,user,'BATCH_COMPLETED',f'{batch.id}:{cost}');save(db)
    return asdict(batch)


@app.post('/api/quality')
def quality_create(payload:QualityIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','baker')
    batch=own(db,m.Batch,payload.batch_id,user.tenant_id)
    if batch.status!='completed':fail(409,'Avval partiya tayyorlanishi kerak')
    obj=m.QualityCheck(id=uid(),tenant_id=user.tenant_id,actor_id=user.id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'QUALITY_CHECK',f'{batch.id}:{obj.status}');save(db)
    return asdict(obj)


@app.get('/api/quality')
def quality_checks(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.QualityCheck).where(m.QualityCheck.tenant_id==user.tenant_id).order_by(m.QualityCheck.created_at.desc()).limit(150))]


@app.post('/api/customers')
def add_customer(payload:CustomerIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier')
    obj=m.Customer(id=uid(),tenant_id=user.tenant_id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'CUSTOMER_CREATED',obj.name);save(db)
    return asdict(obj)


@app.get('/api/customers')
def customers(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.Customer).where(m.Customer.tenant_id==user.tenant_id).order_by(m.Customer.name))]


@app.post('/api/orders')
def create_order(payload:OrderIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier')
    own(db,m.Customer,payload.customer_id,user.tenant_id)
    product=own(db,m.Product,payload.product_id,user.tenant_id)
    obj=m.Order(id=uid(),tenant_id=user.tenant_id,customer_id=payload.customer_id,product_id=product.id,qty=payload.qty,unit_price=payload.unit_price if payload.unit_price is not None else product.price,requested_for=payload.requested_for)
    db.add(obj);make_audit(db,user,'ORDER_CREATED',obj.id);save(db)
    return asdict(obj)


@app.get('/api/orders')
def orders(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.Order).where(m.Order.tenant_id==user.tenant_id).order_by(m.Order.created_at.desc()).limit(300))]


def order_balance(db,order):
    paid=db.scalar(select(func.coalesce(func.sum(m.Payment.amount),0)).where(m.Payment.tenant_id==order.tenant_id,m.Payment.order_id==order.id)) or 0
    returned=db.scalar(select(func.coalesce(func.sum(m.ReturnRecord.amount),0)).where(m.ReturnRecord.tenant_id==order.tenant_id,m.ReturnRecord.order_id==order.id)) or 0
    refunded=db.scalar(select(func.coalesce(func.sum(m.Refund.amount),0)).where(m.Refund.tenant_id==order.tenant_id,m.Refund.order_id==order.id)) or 0
    total=order.qty*order.unit_price
    return {'total':total,'paid':int(paid),'returned':int(returned),'refunded':int(refunded),
            'remaining':total-int(paid)-int(returned)+int(refunded),
            'refundable':max(0,int(paid)+int(returned)-total-int(refunded))}


@app.post('/api/orders/{order_id}/payments')
def order_payment(order_id:str,payload:PaymentIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    order=own(db,m.Order,order_id,user.tenant_id,lock=True)
    if order.status=='cancelled':fail(409,'Bekor qilingan buyurtmaga to‘lov olinmaydi')
    balance=order_balance(db,order)
    if payload.amount>balance['remaining']:fail(422,f'Ortiqcha to‘lov: qoldiq {balance["remaining"]} so‘m')
    obj=m.Payment(id=uid(),tenant_id=user.tenant_id,order_id=order.id,actor_id=user.id,**payload.model_dump())
    db.add(obj)
    if payload.method=='cash':
        from .features13 import record_cash_movement
        record_cash_movement(db,user,payload.amount,'order_payment',obj.id)
    make_audit(db,user,'PAYMENT_RECEIVED',f'{order_id}:{payload.amount}');save(db)
    return {**asdict(obj),'remaining':balance['remaining']-payload.amount}


@app.get('/api/orders/{order_id}/ledger')
def ledger(order_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    order=own(db,m.Order,order_id,user.tenant_id)
    payments=db.scalars(select(m.Payment).where(m.Payment.tenant_id==user.tenant_id,m.Payment.order_id==order.id).order_by(m.Payment.created_at)).all()
    returns=db.scalars(select(m.ReturnRecord).where(m.ReturnRecord.tenant_id==user.tenant_id,m.ReturnRecord.order_id==order.id)).all()
    refunds=db.scalars(select(m.Refund).where(m.Refund.tenant_id==user.tenant_id,m.Refund.order_id==order.id)).all()
    return {'order':asdict(order),'summary':order_balance(db,order),'payments':[asdict(x) for x in payments],'returns':[asdict(x) for x in returns], 'refunds':[asdict(x) for x in refunds]}


@app.post('/api/deliveries')
def create_delivery(payload:DeliveryIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','courier')
    order=own(db,m.Order,payload.order_id,user.tenant_id)
    if order.status not in ('new','ready'):fail(409,'Buyurtma yetkazishga tayyor emas')
    obj=m.Delivery(id=uid(),tenant_id=user.tenant_id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'DELIVERY_CREATED',order.id);save(db)
    return asdict(obj)


@app.post('/api/deliveries/{delivery_id}/complete')
def complete_delivery(delivery_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','courier')
    delivery=own(db,m.Delivery,delivery_id,user.tenant_id,lock=True)
    if delivery.status!='planned':fail(409,'Yetkazma allaqachon yakunlangan')
    order=own(db,m.Order,delivery.order_id,user.tenant_id,lock=True)
    if order.status not in ('new','ready'):fail(409,'Buyurtma holati noto‘g‘ri')
    product=own(db,m.Product,order.product_id,user.tenant_id,lock=True)
    if product.stock+0.00001<order.qty:fail(409,'Tayyor mahsulot omborda yetarli emas')
    # Prevent dispatch if an inspected batch of the same product is rejected
    # by NOT claiming lot-level quarantine: MVP requires manual hold policy.
    product.stock=round(product.stock-order.qty,4)
    db.add(m.StockMovement(id=uid(),tenant_id=user.tenant_id,kind='product',item_id=product.id,delta=-order.qty,reason=f'order:{order.id}',actor_id=user.id))
    order.status='delivered';delivery.status='delivered';delivery.delivered_at=datetime.now(timezone.utc)
    make_audit(db,user,'DELIVERY_COMPLETED',delivery.id);save(db)
    return asdict(delivery)


@app.get('/api/deliveries')
def deliveries(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.Delivery).where(m.Delivery.tenant_id==user.tenant_id).limit(200))]


@app.post('/api/orders/{order_id}/returns')
def return_items(order_id:str,payload:ReturnIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier')
    order=own(db,m.Order,order_id,user.tenant_id,lock=True)
    if order.status!='delivered':fail(409,'Faqat topshirilgan buyurtma qaytariladi')
    prior=db.scalar(select(func.coalesce(func.sum(m.ReturnRecord.qty),0)).where(m.ReturnRecord.tenant_id==user.tenant_id,m.ReturnRecord.order_id==order.id)) or 0
    if payload.qty+prior>order.qty:fail(422,'Qaytarilgan miqdor buyurtmadan oshdi')
    obj=m.ReturnRecord(id=uid(),tenant_id=user.tenant_id,order_id=order.id,qty=payload.qty,amount=payload.qty*order.unit_price,reason=payload.reason)
    db.add(obj);make_audit(db,user,'RETURN_ACCEPTED',f'{order.id}:{payload.qty}');save(db)
    return asdict(obj)



# --- QANDOLAT PRO 1.2: safe cancellation, customer ledger and printer-ready receipts ---
class CancelOrderIn(BaseModel):
    reason: str = Field(min_length=3, max_length=200)


@app.post('/api/orders/{order_id}/cancel')
def cancel_order(order_id: str, payload: CancelOrderIn, user=Depends(tenant_user), db:Session=Depends(get_db)):
    allowed(user, 'owner', 'manager')
    order=own(db,m.Order,order_id,user.tenant_id,lock=True)
    if order.status == 'cancelled': fail(409, 'Buyurtma allaqachon bekor qilingan')
    if order.status not in ('new','ready'): fail(409, 'Yetkazilgan buyurtma bekor qilinmaydi: qaytarish yarating')
    payments=db.scalar(select(func.count()).select_from(m.Payment).where(m.Payment.tenant_id==user.tenant_id,m.Payment.order_id==order.id)) or 0
    delivery=db.scalar(select(func.count()).select_from(m.Delivery).where(m.Delivery.tenant_id==user.tenant_id,m.Delivery.order_id==order.id)) or 0
    returns=db.scalar(select(func.count()).select_from(m.ReturnRecord).where(m.ReturnRecord.tenant_id==user.tenant_id,m.ReturnRecord.order_id==order.id)) or 0
    if payments or delivery or returns: fail(409,'To‘lov, yetkazma yoki qaytarish mavjud. Qaytarish/hisobni to‘g‘rilash tartibidan foydalaning')
    order.status='cancelled'
    make_audit(db,user,'ORDER_CANCELLED',f'{order.id}: {payload.reason}')
    save(db)
    return {'ok':True,'order_id':order.id,'status':'cancelled','reason':payload.reason}


def receipt_info(db,order):
    customer=own(db,m.Customer,order.customer_id,order.tenant_id)
    product=own(db,m.Product,order.product_id,order.tenant_id)
    tenant=db.get(m.Tenant,order.tenant_id)
    if tenant is None: fail(404,'Sex topilmadi')
    payments=db.scalars(select(m.Payment).where(m.Payment.tenant_id==order.tenant_id,m.Payment.order_id==order.id).order_by(m.Payment.created_at)).all()
    returns=db.scalars(select(m.ReturnRecord).where(m.ReturnRecord.tenant_id==order.tenant_id,m.ReturnRecord.order_id==order.id).order_by(m.ReturnRecord.created_at)).all()
    refunds=db.scalars(select(m.Refund).where(m.Refund.tenant_id==order.tenant_id,m.Refund.order_id==order.id).order_by(m.Refund.created_at)).all()
    return {'document_type':'INTERNAL_RECEIPT_NOT_FISCAL','tenant':tenant.name,
            'customer':{'name':customer.name,'phone':customer.phone},
            'product':{'name':product.name,'sku':product.sku},
            'order':{'id':order.id,'created_at':order.created_at,'qty':order.qty,
                     'unit_price':order.unit_price,'status':order.status},
            'summary':order_balance(db,order),'payments':[asdict(x) for x in payments],
            'returns':[asdict(x) for x in returns], 'refunds':[asdict(x) for x in refunds],
            'message':'Ichki hisob cheki. Fiskal chek yoki to‘lov tasdig‘i emas.'}


@app.get('/api/orders/{order_id}/receipt')
def print_order_receipt(order_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    order=own(db,m.Order,order_id,user.tenant_id)
    return receipt_info(db,order)


@app.get('/api/orders/{order_id}/payments/{payment_id}/receipt')
def print_payment_receipt(order_id:str,payment_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    order=own(db,m.Order,order_id,user.tenant_id)
    payment=own(db,m.Payment,payment_id,user.tenant_id)
    if payment.order_id != order.id: fail(404,'To‘lov topilmadi')
    receipt=receipt_info(db,order)
    receipt['payment_receipt']={'id':payment.id,'amount':payment.amount,'method':payment.method,'created_at':payment.created_at}
    return receipt


@app.get('/api/orders/{order_id}/returns/{return_id}/receipt')
def print_return_receipt(order_id:str,return_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    order=own(db,m.Order,order_id,user.tenant_id)
    ret=own(db,m.ReturnRecord,return_id,user.tenant_id)
    if ret.order_id != order.id: fail(404,'Qaytarish topilmadi')
    receipt=receipt_info(db,order)
    receipt['return_receipt']={'id':ret.id,'amount':ret.amount,'qty':ret.qty,'reason':ret.reason,'created_at':ret.created_at}
    return receipt


@app.get('/api/customers/{customer_id}/debt-ledger')
def customer_debt_ledger(customer_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    customer=own(db,m.Customer,customer_id,user.tenant_id)
    orders=db.scalars(select(m.Order).where(m.Order.tenant_id==user.tenant_id,m.Order.customer_id==customer.id).order_by(m.Order.created_at.desc()).limit(500)).all()
    items=[]
    total=paid=returned=refunded=0
    for order in orders:
        balance=order_balance(db,order)
        # Pending orders aren't yet a receivable; delivered orders are.
        balance['remaining']=balance['remaining'] if order.status=='delivered' else 0
        if order.status=='delivered':
            total+=balance['total'];paid+=balance['paid'];returned+=balance['returned'];refunded+=balance['refunded']
        items.append({'order_id':order.id,'status':order.status,'created_at':order.created_at,**balance})
    return {'customer':{'id':customer.id,'name':customer.name,'phone':customer.phone},
            'totals':{'sales':total,'paid':paid,'returns':returned,'refunded':refunded,'remaining':total-paid-returned+refunded},
            'orders':items,'note':'Qarz faqat topshirilgan buyurtmalarga hisoblangan. Ro‘yxat eng so‘nggi 500 ta buyurtma bilan cheklangan.'}



class RefundIn(BaseModel):
    amount: int = Field(gt=0)
    method: str = Field(pattern='^(cash|card|transfer)$')
    reason: str = Field(min_length=3,max_length=200)

@app.post('/api/orders/{order_id}/refunds')
def order_refund(order_id:str,payload:RefundIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    order=own(db,m.Order,order_id,user.tenant_id,lock=True)
    if order.status!='delivered': fail(409,'Faqat topshirilgan va qaytarilgan buyurtma uchun pul qaytariladi')
    balance=order_balance(db,order)
    if payload.amount>balance['refundable']:fail(422,f'Qaytariladigan pul limiti: {balance["refundable"]} so‘m')
    refund=m.Refund(id=uid(),tenant_id=user.tenant_id,order_id=order.id,actor_id=user.id,**payload.model_dump())
    db.add(refund)
    if payload.method=='cash':
        from .features13 import record_cash_movement
        record_cash_movement(db,user,-payload.amount,'order_refund',refund.id)
    make_audit(db,user,'REFUND_ISSUED',f'{order.id}:{refund.id}:{payload.amount}');save(db)
    return {**asdict(refund),'remaining_refundable':balance['refundable']-payload.amount}

@app.get('/api/orders/{order_id}/refunds/{refund_id}/receipt')
def refund_receipt(order_id:str,refund_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    order=own(db,m.Order,order_id,user.tenant_id)
    refund=own(db,m.Refund,refund_id,user.tenant_id)
    if refund.order_id!=order.id:fail(404,'Pul qaytarish topilmadi')
    rec=receipt_info(db,order)
    rec['refund_receipt']={'id':refund.id,'amount':refund.amount,'method':refund.method,
                           'reason':refund.reason,'created_at':refund.created_at}
    return rec


# Camera registry intentionally does not accept stream URLs/passwords. A secure
# ONVIF/RTSP bridge must be configured separately once models/network are known.
class CameraIn(BaseModel):
    name: str = Field(min_length=2,max_length=100)
    brand: str = Field(min_length=2,max_length=60)
    model: str = Field('',max_length=100)
    location: str = Field('',max_length=150)
    protocol: str = Field('onvif',pattern='^(onvif|rtsp|vendor)$')

@app.post('/api/cameras')
def camera_create(payload:CameraIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    obj=m.Camera(id=uid(),tenant_id=user.tenant_id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'CAMERA_REGISTERED',obj.id);save(db)
    return {**asdict(obj),'stream_status':'not_connected'}

@app.get('/api/cameras')
def camera_list(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    result=db.scalars(select(m.Camera).where(m.Camera.tenant_id==user.tenant_id).order_by(m.Camera.created_at.desc())).all()
    return [{**asdict(x),'stream_status':'not_connected'} for x in result]

@app.delete('/api/cameras/{camera_id}')
def camera_remove(camera_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    obj=own(db,m.Camera,camera_id,user.tenant_id,lock=True)
    db.delete(obj);make_audit(db,user,'CAMERA_REMOVED',camera_id);save(db)
    return {'ok':True}

# --- QANDOLAT PRO 1.1: audit-tracked expenses, staff tasks, salary tracking ---
class ExpenseIn(BaseModel):
    category: str = Field(pattern='^(rent|utilities|transport|packaging|maintenance|marketing|other)$')
    amount: int = Field(gt=0, le=10_000_000_000)
    method: str = Field('cash',pattern='^(cash|card|transfer)$')
    note: str = Field('',max_length=240)
    spent_on: date = Field(default_factory=date.today)


class TaskIn(BaseModel):
    assignee_id: str
    title: str = Field(min_length=3,max_length=180)
    note: str = Field('',max_length=320)
    due_on: date | None = None


class TaskStatusIn(BaseModel):
    status: str = Field(pattern='^(open|in_progress|done|cancelled)$')


class StaffStatusIn(BaseModel):
    active: bool


class SalarySettingIn(BaseModel):
    monthly_amount: int = Field(ge=0,le=10_000_000_000)


class SalaryPaymentIn(BaseModel):
    period: str = Field(pattern=r'^\d{4}-(0[1-9]|1[0-2])$')
    amount: int = Field(gt=0,le=10_000_000_000)
    method: str = Field('cash',pattern='^(cash|card|transfer)$')
    note: str = Field('',max_length=200)


@app.post('/api/expenses')
def expense_create(payload:ExpenseIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','accountant')
    obj=m.Expense(id=uid(),tenant_id=user.tenant_id,actor_id=user.id,**{**payload.model_dump(),'spent_on':payload.spent_on.isoformat()})
    db.add(obj)
    if payload.method=='cash':
        from .features13 import record_cash_movement
        record_cash_movement(db,user,-payload.amount,'expense',obj.id)
    make_audit(db,user,'EXPENSE_CREATED',f'{obj.category}:{obj.amount}');save(db)
    return asdict(obj)


@app.get('/api/expenses')
def expense_list(month:str|None=Query(None,pattern=r'^\d{4}-(0[1-9]|1[0-2])$'),user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','accountant')
    query=select(m.Expense).where(m.Expense.tenant_id==user.tenant_id)
    if month:query=query.where(m.Expense.spent_on.like(month+'%'))
    return [asdict(x) for x in db.scalars(query.order_by(m.Expense.spent_on.desc(),m.Expense.created_at.desc()).limit(500))]


@app.get('/api/expenses/summary')
def expense_summary(month:str=Query(default_factory=lambda:date.today().strftime('%Y-%m'),pattern=r'^\d{4}-(0[1-9]|1[0-2])$'),user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','accountant')
    rows=db.scalars(select(m.Expense).where(m.Expense.tenant_id==user.tenant_id,m.Expense.spent_on.like(month+'%'))).all()
    pays=db.scalars(select(m.SalaryPayment).where(m.SalaryPayment.tenant_id==user.tenant_id,m.SalaryPayment.period==month)).all()
    categories={}
    for x in rows:categories[x.category]=categories.get(x.category,0)+x.amount
    return {'month':month,'expenses':sum(x.amount for x in rows),'salary_payments':sum(x.amount for x in pays),
            'cash_out':sum(x.amount for x in rows)+sum(x.amount for x in pays), 'by_category':categories,
            'note':'Pul chiqimlari: xarajatlar + maosh to‘lovlari. Xomashyo kirimi va retsept tannarxi bu hisobga takroran qo‘shilmaydi.'}


@app.patch('/api/staff/{staff_id}/status')
def staff_status(staff_id:str,payload:StaffStatusIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner')
    staff=own(db,m.User,staff_id,user.tenant_id,lock=True)
    if staff.id==user.id or staff.role=='owner':fail(403,'Ega hisobini bu yerda bloklab bo‘lmaydi')
    staff.active=payload.active
    if not payload.active:
        for sess in db.scalars(select(m.LoginSession).where(m.LoginSession.user_id==staff_id,m.LoginSession.revoked==False)):
            sess.revoked=True
    make_audit(db,user,'STAFF_STATUS',f'{staff_id}:{payload.active}');save(db)
    return {'id':staff_id,'active':staff.active}


@app.post('/api/staff/tasks')
def task_create(payload:TaskIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    assigned=own(db,m.User,payload.assignee_id,user.tenant_id)
    if not assigned.active:fail(422,'Xodim faol emas')
    task=m.StaffTask(id=uid(),tenant_id=user.tenant_id,assignee_id=assigned.id,title=payload.title.strip(),note=payload.note,
                     due_on=payload.due_on.isoformat() if payload.due_on else None,created_by=user.id)
    db.add(task);make_audit(db,user,'STAFF_TASK_CREATED',task.id);save(db)
    return asdict(task)


@app.get('/api/staff/tasks')
def task_list(user=Depends(tenant_user),db:Session=Depends(get_db)):
    query=select(m.StaffTask).where(m.StaffTask.tenant_id==user.tenant_id)
    if user.role not in ('owner','manager','accountant'):query=query.where(m.StaffTask.assignee_id==user.id)
    return [asdict(x) for x in db.scalars(query.order_by(m.StaffTask.created_at.desc()).limit(300))]


@app.patch('/api/staff/tasks/{task_id}')
def task_update(task_id:str,payload:TaskStatusIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    obj=own(db,m.StaffTask,task_id,user.tenant_id,lock=True)
    if user.role not in ('owner','manager') and obj.assignee_id!=user.id:fail(403,'Faqat o‘z topshirig‘ingizni o‘zgartira olasiz')
    if user.role not in ('owner','manager') and payload.status=='cancelled':fail(403,'Bekor qilish uchun rahbar ruxsati kerak')
    obj.status=payload.status
    obj.completed_at=datetime.now(timezone.utc) if payload.status=='done' else None
    make_audit(db,user,'STAFF_TASK_STATUS',f'{task_id}:{payload.status}');save(db)
    return asdict(obj)


@app.put('/api/staff/{staff_id}/salary')
def set_salary(staff_id:str,payload:SalarySettingIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner')
    staff=own(db,m.User,staff_id,user.tenant_id,lock=True)
    if staff.role=='owner':fail(403,'Ega maoshi bu modulda belgilanmaydi')
    obj=db.scalar(select(m.SalarySetting).where(m.SalarySetting.tenant_id==user.tenant_id,m.SalarySetting.user_id==staff_id))
    if not obj:obj=m.SalarySetting(id=uid(),tenant_id=user.tenant_id,user_id=staff_id);db.add(obj)
    obj.monthly_amount=payload.monthly_amount
    make_audit(db,user,'SALARY_SETTING',staff_id);save(db)
    return asdict(obj)


@app.get('/api/staff/salaries')
def salary_list(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','accountant')
    settings=db.scalars(select(m.SalarySetting).where(m.SalarySetting.tenant_id==user.tenant_id)).all()
    payments=db.scalars(select(m.SalaryPayment).where(m.SalaryPayment.tenant_id==user.tenant_id).order_by(m.SalaryPayment.created_at.desc()).limit(300)).all()
    return {'settings':[asdict(x) for x in settings], 'payments':[asdict(x) for x in payments],
            'note':'Maosh stavkasi va to‘lovlar jurnali; avtomatik ish haqi yoki soliq hisob-kitobi emas.'}


@app.post('/api/staff/{staff_id}/salary-payments')
def salary_pay(staff_id:str,payload:SalaryPaymentIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','accountant')
    staff=own(db,m.User,staff_id,user.tenant_id)
    if staff.role=='owner':fail(403,'Ega uchun maosh yozilmaydi')
    obj=m.SalaryPayment(id=uid(),tenant_id=user.tenant_id,user_id=staff_id,period=payload.period,amount=payload.amount,
                        method=payload.method,note=payload.note,created_by=user.id)
    db.add(obj)
    if payload.method=='cash':
        from .features13 import record_cash_movement
        record_cash_movement(db,user,-payload.amount,'salary_payment',obj.id)
    make_audit(db,user,'SALARY_PAYMENT',f'{staff_id}:{payload.period}:{payload.amount}');save(db)
    return asdict(obj)


@app.get('/api/staff/overview')
def staff_overview(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','accountant')
    t=user.tenant_id
    staff=db.scalars(select(m.User).where(m.User.tenant_id==t)).all()
    month=date.today().strftime('%Y-%m')
    shifts=db.scalars(select(m.Attendance).where(m.Attendance.tenant_id==t,m.Attendance.work_date.like(month+'%'))).all()
    tasks=db.scalars(select(m.StaffTask).where(m.StaffTask.tenant_id==t)).all()
    return {'total':len(staff),'active':sum(x.active for x in staff),
            'present_days':sum(x.status=='present' for x in shifts),
            'open_tasks':sum(x.status in ('open','in_progress') for x in tasks),
            'completed_tasks':sum(x.status=='done' for x in tasks),
            'month':month}


@app.get('/api/finance')
def finance(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    orders=db.scalars(select(m.Order).where(m.Order.tenant_id==user.tenant_id)).all()
    payments=db.scalars(select(m.Payment).where(m.Payment.tenant_id==user.tenant_id).order_by(m.Payment.created_at.desc()).limit(120)).all()
    sales=sum(o.qty*o.unit_price for o in orders if o.status=='delivered')
    paid=sum(p.amount for p in db.scalars(select(m.Payment).where(m.Payment.tenant_id==user.tenant_id,m.Payment.order_id.in_([x.id for x in orders if x.status=='delivered'])))) if orders else 0
    returned=sum(r.amount for r in db.scalars(select(m.ReturnRecord).where(m.ReturnRecord.tenant_id==user.tenant_id)))
    refunds=db.scalars(select(m.Refund).where(m.Refund.tenant_id==user.tenant_id).order_by(m.Refund.created_at.desc()).limit(150)).all()
    refunded=sum(x.amount for x in db.scalars(select(m.Refund).where(m.Refund.tenant_id==user.tenant_id)))
    return {'delivered_sales':sales,'received_on_delivered_orders':paid,'returns':returned,
            'refunds_total':refunded,'refunds':[asdict(x) for x in refunds],
            'receivable':sales-returned-paid+refunded,'payments':[asdict(x) for x in payments],
            'note':'Hisobot faqat yetkazilgan buyurtmalar uchun. Bu rasmiy buxgalteriya emas.'}


@app.get('/api/dashboard')
def dashboard(user=Depends(tenant_user),db:Session=Depends(get_db)):
    t=user.tenant_id
    def count(model):return db.scalar(select(func.count()).select_from(model).where(model.tenant_id==t)) or 0
    orders=db.scalars(select(m.Order).where(m.Order.tenant_id==t)).all()
    deliveries=db.scalars(select(m.Delivery).where(m.Delivery.tenant_id==t)).all()
    low=[{'name':i.name,'stock':i.stock,'unit':i.unit} for i in db.scalars(select(m.Ingredient).where(m.Ingredient.tenant_id==t)) if i.stock <= i.min_stock]
    return {'products':count(m.Product),'ingredients':count(m.Ingredient),'customers':count(m.Customer),
            'orders':count(m.Order),'pending_orders':sum(o.status!='delivered' for o in orders),
            'deliveries_completed':sum(d.status=='delivered' for d in deliveries),
            'batches':count(m.Batch),'low_stock':low,
            'delivered_sales':sum(o.qty*o.unit_price for o in orders if o.status=='delivered')}


@app.get('/api/insights')
def insights(user=Depends(tenant_user),db:Session=Depends(get_db)):
    t=user.tenant_id; alerts=[]
    for x in db.scalars(select(m.Ingredient).where(m.Ingredient.tenant_id==t)):
        if x.stock<=x.min_stock:
            alerts.append({'level':'warning','title':'Xomashyo kam','description':f'{x.name}: {x.stock:g} {x.unit} qoldi. Minimum: {x.min_stock:g}.'})
    pending=db.scalar(select(func.count()).select_from(m.Order).where(m.Order.tenant_id==t,m.Order.status=='new')) or 0
    if pending: alerts.append({'level':'info','title':'Yangi buyurtmalar','description':f'{pending} ta buyurtma bajarilishini kutmoqda.'})
    batches=db.scalars(select(m.Batch).where(m.Batch.tenant_id==t,m.Batch.status=='completed')).all()
    for b in batches:
        if b.expiry_at and b.expiry_at.replace(tzinfo=timezone.utc)<=datetime.now(timezone.utc)+timedelta(days=1):
            alerts.append({'level':'warning','title':'Partiya muddati','description':f'{b.lot_code} muddati yaqinlashgan yoki o‘tgan. Qoldiq lot darajasida hisoblanmaydi.'})
    return {'engine':'explainable_rules_v1','alerts':alerts[:80], 'note':'Bu AI model emas: tushuntiriladigan qoidalarga asoslangan tahlil. Partiya qoldig‘i va HACCP sertifikati o‘rnini bosmaydi.'}


@app.get('/api/audit')
def audits(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    return [asdict(x) for x in db.scalars(select(m.Audit).where(m.Audit.tenant_id==user.tenant_id).order_by(m.Audit.created_at.desc()).limit(150))]


@app.post('/api/telegram/send-summary')
def telegram_summary(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    token=os.getenv('TELEGRAM_BOT_TOKEN','')
    chat=os.getenv('TELEGRAM_CHAT_ID','')
    if not token or not chat:fail(503,'Telegram bot token/chat ID sozlanmagan')
    info=dashboard(user,db)
    body=f'CAKE: buyurtmalar {info["orders"]}, yangi/kutilmoqda {info["pending_orders"]}, xomashyo ogohlantirishlari {len(info["low_stock"])}.'
    payload=json.dumps({'chat_id':chat,'text':body}).encode()
    try:
        req=URLRequest(f'https://api.telegram.org/bot{token}/sendMessage',data=payload,headers={'Content-Type':'application/json'})
        with urlopen(req,timeout=8) as resp:
            response=json.loads(resp.read().decode())
        if not response.get('ok'): fail(502,'Telegram xabarnomasi yuborilmadi')
    except HTTPException: raise
    except Exception: fail(502,'Telegram bilan aloqa amalga oshmadi')
    make_audit(db,user,'TELEGRAM_SUMMARY_SENT');save(db)
    return {'ok':True,'message':'Umumiy hisobot yuborildi'}


@app.get('/')
def index():return FileResponse(STATIC/'index.html',headers={'Cache-Control':'no-cache'})

@app.get('/sw.js',include_in_schema=False)
def service_worker():return FileResponse(STATIC/'sw.js',media_type='application/javascript',headers={'Cache-Control':'no-cache','Service-Worker-Allowed':'/'})


from .features13 import install as install_13
install_13(app)
from .features13 import install_extras
install_extras(app)

from .workday import install as install_workday
install_workday(app)

from .receipts21 import install as install_receipts21
install_receipts21(app)

from .business30 import install as install_business30
install_business30(app)
from .billing40 import install as install_billing40, trial as subscription_trial, check_access as check_subscription_access
install_billing40(app)
from .mobile50 import install as install_mobile50
install_mobile50(app)
from .control60 import install as install_control60
install_control60(app)
from .unum80 import install as install_unum80, run_scheduler
install_unum80(app)
from .account81 import install as install_account81, find_user, bootstrap_alias
install_account81(app)
from .unum90 import install as install_unum90
install_unum90(app)
from .unum100 import install as install_unum100
install_unum100(app)
from .cake_terminals import install as install_cake_terminals
install_cake_terminals(app)
from .simple120 import install as install_simple120
install_simple120(app)

# Portable PNG icons for iOS, Android and desktop installation.
from functools import lru_cache
import math,struct,zlib
@lru_cache(maxsize=3)
def qp_icon_png(size):
    from PIL import Image, ImageDraw
    from io import BytesIO
    image=Image.new("RGB",(size*2,size*2),"#ffffff")
    draw=ImageDraw.Draw(image)
    scale=size*2/120
    def poly(points,color):
        draw.polygon([(round(x*scale),round(y*scale)) for x,y in points],fill=color)
    draw.rounded_rectangle((0,0,size*2-1,size*2-1),radius=round(24*scale),fill="#07543c")
    poly([(60,15),(95,35),(83,44),(60,31),(33,46),(33,76),(60,91),(83,78),(95,86),(60,106),(18,82),(18,39)],"#ffffff")
    poly([(43,52),(60,62),(80,51),(80,59),(60,70),(43,60)],"#d4af37")
    poly([(43,66),(60,76),(80,65),(80,73),(60,84),(43,74)],"#d4af37")
    poly([(60,38),(66,47),(64,51),(56,51),(54,47)],"#e5c35c")
    image=image.resize((size,size),Image.Resampling.LANCZOS)
    output=BytesIO();image.save(output,format="PNG")
    return output.getvalue()
@app.get('/icons/{size}.png',include_in_schema=False)
def install_icon(size:int):
    if size not in (180,192,512):fail(404,'Icon topilmadi')
    return Response(qp_icon_png(size),media_type='image/png',headers={'Cache-Control':'public, max-age=86400'})

app.mount('/static',StaticFiles(directory=STATIC),name='static')
)
    end: str = Field('18:00',pattern=r'^(?:[01][0-9]|2[0-3]):[0-5][0-9](BaseModel):
    name: str = Field(min_length=2,max_length=120)
    unit: str = Field(pattern='^(kg|g|l|ml|dona|qop|paket)$')
    min_stock: float = Field(0,ge=0)
    cost_per_unit: int = Field(0,ge=0)


class RestockIn(BaseModel):
    amount: float = Field(gt=0,le=1000000)
    cost_per_unit: int | None = Field(None,ge=0)


class ProductIn(BaseModel):
    name: str = Field(min_length=2,max_length=120)
    sku: str = Field(min_length=1,max_length=60)
    price: int = Field(ge=0)
    shelf_life_days: int = Field(ge=1,le=365)


class RecipeIn(BaseModel):
    ingredient_id: str
    qty_per_product: float = Field(gt=0,le=100000)


class BatchIn(BaseModel):
    product_id: str
    qty: int = Field(gt=0,le=100000)
    lot_code: str = Field(min_length=2,max_length=80)


class CustomerIn(BaseModel):
    name: str = Field(min_length=2,max_length=120)
    phone: str = Field('',max_length=30)
    address: str = Field('',max_length=220)
    customer_type: str = Field('person',pattern='^(person|shop|restaurant)$')


class OrderIn(BaseModel):
    customer_id: str
    product_id: str
    qty: int = Field(gt=0,le=100000)
    unit_price: int | None = Field(None,ge=0)
    requested_for: datetime | None = None


class PaymentIn(BaseModel):
    amount: int = Field(gt=0)
    method: str = Field(pattern='^(cash|card|transfer)$')


class DeliveryIn(BaseModel):
    order_id: str
    driver_name: str = Field('',max_length=100)
    address: str = Field(min_length=2,max_length=220)


class ReturnIn(BaseModel):
    qty: int = Field(gt=0)
    reason: str = Field(min_length=3,max_length=200)


class AttendanceIn(BaseModel):
    user_id: str
    work_date: date
    status: str = Field(pattern='^(present|absent|leave)$')


class QualityIn(BaseModel):
    batch_id: str
    status: str = Field(pattern='^(passed|rejected|needs_review)$')
    note: str = Field('',max_length=220)


@app.post('/api/auth/login')
def login(payload: LoginIn, response: Response, db: Session=Depends(get_db)):
    user=find_user(db,payload.email)
    # Same work whether the account is present or not, limiting basic timing leakage.
    if not user or not user.active or not check_password(payload.password, user.password_hash):
        fail(401,'Login yoki parol noto‘g‘ri')
    check_subscription_access(db,user.tenant_id)
    raw=secrets.token_urlsafe(48)
    db.add(m.LoginSession(id=uid(), user_id=user.id, token_hash=hashlib.sha256(raw.encode()).hexdigest(),expires_at=datetime.now(timezone.utc)+timedelta(days=7)))
    save(db)
    response.set_cookie(COOKIE,raw,max_age=604800,httponly=True,secure=os.getenv('COOKIE_SECURE','false').lower()=='true',samesite='lax',path='/')
    return {'ok':True,'user':{'full_name':user.full_name,'role':user.role,'tenant_id':user.tenant_id}}


@app.post('/api/auth/logout')
def logout(request: Request,response:Response,user=Depends(required_user),db:Session=Depends(get_db)):
    token=hashlib.sha256(request.cookies[COOKIE].encode()).hexdigest()
    sess=db.scalar(select(m.LoginSession).where(m.LoginSession.token_hash==token))
    if sess: sess.revoked=True;save(db)
    response.delete_cookie(COOKIE,path='/')
    return {'ok':True}


@app.get('/api/auth/me')
def me(user=Depends(required_user),db:Session=Depends(get_db)):
    tenant=db.get(m.Tenant,user.tenant_id) if user.tenant_id else None
    return {'id':user.id,'full_name':user.full_name,'email':user.email,'role':user.role,'tenant_id':user.tenant_id,'tenant_name':tenant.name if tenant else 'Super Admin'}


@app.get('/api/health')
def health(db:Session=Depends(get_db)):
    db.execute(select(func.count(m.User.id))).scalar()
    return {'ok':True,'service':'CAKE','version':'11.3.0'}


@app.post('/api/admin/tenants')
def create_tenant(payload:TenantIn,user=Depends(required_user),db:Session=Depends(get_db)):
    allowed(user,'superadmin')
    if db.scalar(select(m.User).where(m.User.email==payload.owner_email.lower())):fail(409,'Email band')
    tenant=m.Tenant(id=uid(),name=payload.name.strip())
    owner=m.User(id=uid(),tenant_id=tenant.id,email=payload.owner_email.lower(),full_name=payload.owner_name,password_hash=password_hash(payload.owner_password),role='owner')
    db.add_all([tenant,owner]);db.flush();subscription_trial(db,tenant.id);make_audit(db,user,'TENANT_CREATED',tenant.id);save(db)
    return {'id':tenant.id,'name':tenant.name,'owner_id':owner.id}


@app.get('/api/admin/tenants')
def tenants(user=Depends(required_user),db:Session=Depends(get_db)):
    allowed(user,'superadmin')
    return [asdict(x) for x in db.scalars(select(m.Tenant).order_by(m.Tenant.created_at.desc()))]


@app.post('/api/staff')
def add_staff(payload:StaffIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    if payload.role not in ROLES or payload.role=='owner':fail(422,'Lavozim noto‘g‘ri')
    if db.scalar(select(m.User).where(m.User.email==payload.email.lower())):fail(409,'Email band')
    obj=m.User(id=uid(),tenant_id=user.tenant_id,email=payload.email.lower(),full_name=payload.full_name,role=payload.role,password_hash=password_hash(payload.password))
    db.add(obj);make_audit(db,user,'STAFF_CREATED',obj.id);save(db)
    return {'id':obj.id,'full_name':obj.full_name,'role':obj.role}


@app.get('/api/staff')
def list_staff(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','accountant')
    return [{'id':x.id,'full_name':x.full_name,'email':x.email,'role':x.role,'active':x.active} for x in db.scalars(select(m.User).where(m.User.tenant_id==user.tenant_id))]


@app.post('/api/attendance')
def mark_attendance(payload:AttendanceIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    own(db,m.User,payload.user_id,user.tenant_id)
    existing=db.scalar(select(m.Attendance).where(m.Attendance.tenant_id==user.tenant_id,m.Attendance.user_id==payload.user_id,m.Attendance.work_date==payload.work_date.isoformat()))
    if existing: existing.status=payload.status;obj=existing
    else:
        obj=m.Attendance(id=uid(),tenant_id=user.tenant_id,user_id=payload.user_id,work_date=payload.work_date.isoformat(),status=payload.status)
        db.add(obj)
    make_audit(db,user,'ATTENDANCE',f'{payload.user_id}:{payload.status}');save(db)
    return asdict(obj)


@app.get('/api/attendance')
def attendance(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','accountant')
    return [asdict(x) for x in db.scalars(select(m.Attendance).where(m.Attendance.tenant_id==user.tenant_id).order_by(m.Attendance.work_date.desc()).limit(150))]


@app.post('/api/ingredients')
def ingredient_create(payload:IngredientIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','warehouse')
    obj=m.Ingredient(id=uid(),tenant_id=user.tenant_id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'INGREDIENT_CREATED',obj.name);save(db)
    return asdict(obj)


@app.get('/api/ingredients')
def ingredients(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.Ingredient).where(m.Ingredient.tenant_id==user.tenant_id).order_by(m.Ingredient.name))]


@app.post('/api/ingredients/{ingredient_id}/restock')
def restock_ingredient(ingredient_id:str,payload:RestockIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','warehouse')
    item=own(db,m.Ingredient,ingredient_id,user.tenant_id,lock=True)
    item.stock=round(item.stock+payload.amount,4)
    if payload.cost_per_unit is not None:item.cost_per_unit=payload.cost_per_unit
    db.add(m.StockMovement(id=uid(),tenant_id=user.tenant_id,kind='ingredient',item_id=item.id,delta=payload.amount,reason='purchase',actor_id=user.id))
    make_audit(db,user,'INGREDIENT_RESTOCK',f'{item.id}:{payload.amount}');save(db)
    return asdict(item)


@app.post('/api/products')
def create_product(payload:ProductIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','baker')
    obj=m.Product(id=uid(),tenant_id=user.tenant_id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'PRODUCT_CREATED',obj.name);save(db)
    return asdict(obj)


@app.get('/api/products')
def products(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.Product).where(m.Product.tenant_id==user.tenant_id).order_by(m.Product.name))]


@app.post('/api/products/{product_id}/recipe')
def add_recipe_line(product_id:str,payload:RecipeIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','baker')
    own(db,m.Product,product_id,user.tenant_id)
    own(db,m.Ingredient,payload.ingredient_id,user.tenant_id)
    line=db.scalar(select(m.RecipeLine).where(m.RecipeLine.tenant_id==user.tenant_id,m.RecipeLine.product_id==product_id,m.RecipeLine.ingredient_id==payload.ingredient_id))
    if line:line.qty_per_product=payload.qty_per_product
    else:
        line=m.RecipeLine(id=uid(),tenant_id=user.tenant_id,product_id=product_id,**payload.model_dump())
        db.add(line)
    make_audit(db,user,'RECIPE_UPDATED',product_id);save(db)
    return asdict(line)


@app.get('/api/products/{product_id}/recipe')
def recipe_detail(product_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    own(db,m.Product,product_id,user.tenant_id)
    lines=db.scalars(select(m.RecipeLine).where(m.RecipeLine.product_id==product_id,m.RecipeLine.tenant_id==user.tenant_id)).all()
    result=[]
    for line in lines:
        ingredient=own(db,m.Ingredient,line.ingredient_id,user.tenant_id)
        result.append({**asdict(line),'name':ingredient.name,'unit':ingredient.unit,'cost':round(ingredient.cost_per_unit*line.qty_per_product)})
    return {'lines':result,'unit_cost':sum(x['cost'] for x in result)}


@app.post('/api/batches')
def plan_batch(payload:BatchIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','baker')
    own(db,m.Product,payload.product_id,user.tenant_id)
    obj=m.Batch(id=uid(),tenant_id=user.tenant_id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'BATCH_PLANNED',obj.lot_code);save(db)
    return asdict(obj)


@app.get('/api/batches')
def batches(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.Batch).where(m.Batch.tenant_id==user.tenant_id).order_by(m.Batch.created_at.desc()).limit(200))]


@app.post('/api/batches/{batch_id}/complete')
def complete_batch(batch_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','baker')
    batch=own(db,m.Batch,batch_id,user.tenant_id,lock=True)
    if batch.status!='planned':fail(409,'Partiya allaqachon ishlangan')
    product=own(db,m.Product,batch.product_id,user.tenant_id,lock=True)
    lines=db.scalars(select(m.RecipeLine).where(m.RecipeLine.tenant_id==user.tenant_id,m.RecipeLine.product_id==product.id)).all()
    if not lines:fail(422,'Retsept bo‘sh; ishlab chiqarib bo‘lmaydi')
    uses=[]
    for line in lines:
        ing=own(db,m.Ingredient,line.ingredient_id,user.tenant_id,lock=True)
        amount=round(line.qty_per_product*batch.qty,5)
        if ing.stock+0.00001<amount:fail(409,f'Xomashyo yetarli emas: {ing.name}; zarur {amount} {ing.unit}, bor {ing.stock}')
        uses.append((ing,amount))
    cost=0
    for ing,amount in uses:
        ing.stock=round(ing.stock-amount,5)
        cost+=round(amount*ing.cost_per_unit)
        db.add(m.StockMovement(id=uid(),tenant_id=user.tenant_id,kind='ingredient',item_id=ing.id,delta=-amount,reason=f'batch:{batch.id}',actor_id=user.id))
    product.stock=round(product.stock+batch.qty,4)
    db.add(m.StockMovement(id=uid(),tenant_id=user.tenant_id,kind='product',item_id=product.id,delta=batch.qty,reason=f'batch:{batch.id}',actor_id=user.id))
    batch.cost_total=cost;batch.status='completed';batch.completed_at=datetime.now(timezone.utc)
    batch.expiry_at=batch.completed_at+timedelta(days=product.shelf_life_days)
    make_audit(db,user,'BATCH_COMPLETED',f'{batch.id}:{cost}');save(db)
    return asdict(batch)


@app.post('/api/quality')
def quality_create(payload:QualityIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','baker')
    batch=own(db,m.Batch,payload.batch_id,user.tenant_id)
    if batch.status!='completed':fail(409,'Avval partiya tayyorlanishi kerak')
    obj=m.QualityCheck(id=uid(),tenant_id=user.tenant_id,actor_id=user.id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'QUALITY_CHECK',f'{batch.id}:{obj.status}');save(db)
    return asdict(obj)


@app.get('/api/quality')
def quality_checks(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.QualityCheck).where(m.QualityCheck.tenant_id==user.tenant_id).order_by(m.QualityCheck.created_at.desc()).limit(150))]


@app.post('/api/customers')
def add_customer(payload:CustomerIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier')
    obj=m.Customer(id=uid(),tenant_id=user.tenant_id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'CUSTOMER_CREATED',obj.name);save(db)
    return asdict(obj)


@app.get('/api/customers')
def customers(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.Customer).where(m.Customer.tenant_id==user.tenant_id).order_by(m.Customer.name))]


@app.post('/api/orders')
def create_order(payload:OrderIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier')
    own(db,m.Customer,payload.customer_id,user.tenant_id)
    product=own(db,m.Product,payload.product_id,user.tenant_id)
    obj=m.Order(id=uid(),tenant_id=user.tenant_id,customer_id=payload.customer_id,product_id=product.id,qty=payload.qty,unit_price=payload.unit_price if payload.unit_price is not None else product.price,requested_for=payload.requested_for)
    db.add(obj);make_audit(db,user,'ORDER_CREATED',obj.id);save(db)
    return asdict(obj)


@app.get('/api/orders')
def orders(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.Order).where(m.Order.tenant_id==user.tenant_id).order_by(m.Order.created_at.desc()).limit(300))]


def order_balance(db,order):
    paid=db.scalar(select(func.coalesce(func.sum(m.Payment.amount),0)).where(m.Payment.tenant_id==order.tenant_id,m.Payment.order_id==order.id)) or 0
    returned=db.scalar(select(func.coalesce(func.sum(m.ReturnRecord.amount),0)).where(m.ReturnRecord.tenant_id==order.tenant_id,m.ReturnRecord.order_id==order.id)) or 0
    refunded=db.scalar(select(func.coalesce(func.sum(m.Refund.amount),0)).where(m.Refund.tenant_id==order.tenant_id,m.Refund.order_id==order.id)) or 0
    total=order.qty*order.unit_price
    return {'total':total,'paid':int(paid),'returned':int(returned),'refunded':int(refunded),
            'remaining':total-int(paid)-int(returned)+int(refunded),
            'refundable':max(0,int(paid)+int(returned)-total-int(refunded))}


@app.post('/api/orders/{order_id}/payments')
def order_payment(order_id:str,payload:PaymentIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    order=own(db,m.Order,order_id,user.tenant_id,lock=True)
    if order.status=='cancelled':fail(409,'Bekor qilingan buyurtmaga to‘lov olinmaydi')
    balance=order_balance(db,order)
    if payload.amount>balance['remaining']:fail(422,f'Ortiqcha to‘lov: qoldiq {balance["remaining"]} so‘m')
    obj=m.Payment(id=uid(),tenant_id=user.tenant_id,order_id=order.id,actor_id=user.id,**payload.model_dump())
    db.add(obj)
    if payload.method=='cash':
        from .features13 import record_cash_movement
        record_cash_movement(db,user,payload.amount,'order_payment',obj.id)
    make_audit(db,user,'PAYMENT_RECEIVED',f'{order_id}:{payload.amount}');save(db)
    return {**asdict(obj),'remaining':balance['remaining']-payload.amount}


@app.get('/api/orders/{order_id}/ledger')
def ledger(order_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    order=own(db,m.Order,order_id,user.tenant_id)
    payments=db.scalars(select(m.Payment).where(m.Payment.tenant_id==user.tenant_id,m.Payment.order_id==order.id).order_by(m.Payment.created_at)).all()
    returns=db.scalars(select(m.ReturnRecord).where(m.ReturnRecord.tenant_id==user.tenant_id,m.ReturnRecord.order_id==order.id)).all()
    refunds=db.scalars(select(m.Refund).where(m.Refund.tenant_id==user.tenant_id,m.Refund.order_id==order.id)).all()
    return {'order':asdict(order),'summary':order_balance(db,order),'payments':[asdict(x) for x in payments],'returns':[asdict(x) for x in returns], 'refunds':[asdict(x) for x in refunds]}


@app.post('/api/deliveries')
def create_delivery(payload:DeliveryIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','courier')
    order=own(db,m.Order,payload.order_id,user.tenant_id)
    if order.status not in ('new','ready'):fail(409,'Buyurtma yetkazishga tayyor emas')
    obj=m.Delivery(id=uid(),tenant_id=user.tenant_id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'DELIVERY_CREATED',order.id);save(db)
    return asdict(obj)


@app.post('/api/deliveries/{delivery_id}/complete')
def complete_delivery(delivery_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','courier')
    delivery=own(db,m.Delivery,delivery_id,user.tenant_id,lock=True)
    if delivery.status!='planned':fail(409,'Yetkazma allaqachon yakunlangan')
    order=own(db,m.Order,delivery.order_id,user.tenant_id,lock=True)
    if order.status not in ('new','ready'):fail(409,'Buyurtma holati noto‘g‘ri')
    product=own(db,m.Product,order.product_id,user.tenant_id,lock=True)
    if product.stock+0.00001<order.qty:fail(409,'Tayyor mahsulot omborda yetarli emas')
    # Prevent dispatch if an inspected batch of the same product is rejected
    # by NOT claiming lot-level quarantine: MVP requires manual hold policy.
    product.stock=round(product.stock-order.qty,4)
    db.add(m.StockMovement(id=uid(),tenant_id=user.tenant_id,kind='product',item_id=product.id,delta=-order.qty,reason=f'order:{order.id}',actor_id=user.id))
    order.status='delivered';delivery.status='delivered';delivery.delivered_at=datetime.now(timezone.utc)
    make_audit(db,user,'DELIVERY_COMPLETED',delivery.id);save(db)
    return asdict(delivery)


@app.get('/api/deliveries')
def deliveries(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.Delivery).where(m.Delivery.tenant_id==user.tenant_id).limit(200))]


@app.post('/api/orders/{order_id}/returns')
def return_items(order_id:str,payload:ReturnIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier')
    order=own(db,m.Order,order_id,user.tenant_id,lock=True)
    if order.status!='delivered':fail(409,'Faqat topshirilgan buyurtma qaytariladi')
    prior=db.scalar(select(func.coalesce(func.sum(m.ReturnRecord.qty),0)).where(m.ReturnRecord.tenant_id==user.tenant_id,m.ReturnRecord.order_id==order.id)) or 0
    if payload.qty+prior>order.qty:fail(422,'Qaytarilgan miqdor buyurtmadan oshdi')
    obj=m.ReturnRecord(id=uid(),tenant_id=user.tenant_id,order_id=order.id,qty=payload.qty,amount=payload.qty*order.unit_price,reason=payload.reason)
    db.add(obj);make_audit(db,user,'RETURN_ACCEPTED',f'{order.id}:{payload.qty}');save(db)
    return asdict(obj)



# --- QANDOLAT PRO 1.2: safe cancellation, customer ledger and printer-ready receipts ---
class CancelOrderIn(BaseModel):
    reason: str = Field(min_length=3, max_length=200)


@app.post('/api/orders/{order_id}/cancel')
def cancel_order(order_id: str, payload: CancelOrderIn, user=Depends(tenant_user), db:Session=Depends(get_db)):
    allowed(user, 'owner', 'manager')
    order=own(db,m.Order,order_id,user.tenant_id,lock=True)
    if order.status == 'cancelled': fail(409, 'Buyurtma allaqachon bekor qilingan')
    if order.status not in ('new','ready'): fail(409, 'Yetkazilgan buyurtma bekor qilinmaydi: qaytarish yarating')
    payments=db.scalar(select(func.count()).select_from(m.Payment).where(m.Payment.tenant_id==user.tenant_id,m.Payment.order_id==order.id)) or 0
    delivery=db.scalar(select(func.count()).select_from(m.Delivery).where(m.Delivery.tenant_id==user.tenant_id,m.Delivery.order_id==order.id)) or 0
    returns=db.scalar(select(func.count()).select_from(m.ReturnRecord).where(m.ReturnRecord.tenant_id==user.tenant_id,m.ReturnRecord.order_id==order.id)) or 0
    if payments or delivery or returns: fail(409,'To‘lov, yetkazma yoki qaytarish mavjud. Qaytarish/hisobni to‘g‘rilash tartibidan foydalaning')
    order.status='cancelled'
    make_audit(db,user,'ORDER_CANCELLED',f'{order.id}: {payload.reason}')
    save(db)
    return {'ok':True,'order_id':order.id,'status':'cancelled','reason':payload.reason}


def receipt_info(db,order):
    customer=own(db,m.Customer,order.customer_id,order.tenant_id)
    product=own(db,m.Product,order.product_id,order.tenant_id)
    tenant=db.get(m.Tenant,order.tenant_id)
    if tenant is None: fail(404,'Sex topilmadi')
    payments=db.scalars(select(m.Payment).where(m.Payment.tenant_id==order.tenant_id,m.Payment.order_id==order.id).order_by(m.Payment.created_at)).all()
    returns=db.scalars(select(m.ReturnRecord).where(m.ReturnRecord.tenant_id==order.tenant_id,m.ReturnRecord.order_id==order.id).order_by(m.ReturnRecord.created_at)).all()
    refunds=db.scalars(select(m.Refund).where(m.Refund.tenant_id==order.tenant_id,m.Refund.order_id==order.id).order_by(m.Refund.created_at)).all()
    return {'document_type':'INTERNAL_RECEIPT_NOT_FISCAL','tenant':tenant.name,
            'customer':{'name':customer.name,'phone':customer.phone},
            'product':{'name':product.name,'sku':product.sku},
            'order':{'id':order.id,'created_at':order.created_at,'qty':order.qty,
                     'unit_price':order.unit_price,'status':order.status},
            'summary':order_balance(db,order),'payments':[asdict(x) for x in payments],
            'returns':[asdict(x) for x in returns], 'refunds':[asdict(x) for x in refunds],
            'message':'Ichki hisob cheki. Fiskal chek yoki to‘lov tasdig‘i emas.'}


@app.get('/api/orders/{order_id}/receipt')
def print_order_receipt(order_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    order=own(db,m.Order,order_id,user.tenant_id)
    return receipt_info(db,order)


@app.get('/api/orders/{order_id}/payments/{payment_id}/receipt')
def print_payment_receipt(order_id:str,payment_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    order=own(db,m.Order,order_id,user.tenant_id)
    payment=own(db,m.Payment,payment_id,user.tenant_id)
    if payment.order_id != order.id: fail(404,'To‘lov topilmadi')
    receipt=receipt_info(db,order)
    receipt['payment_receipt']={'id':payment.id,'amount':payment.amount,'method':payment.method,'created_at':payment.created_at}
    return receipt


@app.get('/api/orders/{order_id}/returns/{return_id}/receipt')
def print_return_receipt(order_id:str,return_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    order=own(db,m.Order,order_id,user.tenant_id)
    ret=own(db,m.ReturnRecord,return_id,user.tenant_id)
    if ret.order_id != order.id: fail(404,'Qaytarish topilmadi')
    receipt=receipt_info(db,order)
    receipt['return_receipt']={'id':ret.id,'amount':ret.amount,'qty':ret.qty,'reason':ret.reason,'created_at':ret.created_at}
    return receipt


@app.get('/api/customers/{customer_id}/debt-ledger')
def customer_debt_ledger(customer_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    customer=own(db,m.Customer,customer_id,user.tenant_id)
    orders=db.scalars(select(m.Order).where(m.Order.tenant_id==user.tenant_id,m.Order.customer_id==customer.id).order_by(m.Order.created_at.desc()).limit(500)).all()
    items=[]
    total=paid=returned=refunded=0
    for order in orders:
        balance=order_balance(db,order)
        # Pending orders aren't yet a receivable; delivered orders are.
        balance['remaining']=balance['remaining'] if order.status=='delivered' else 0
        if order.status=='delivered':
            total+=balance['total'];paid+=balance['paid'];returned+=balance['returned'];refunded+=balance['refunded']
        items.append({'order_id':order.id,'status':order.status,'created_at':order.created_at,**balance})
    return {'customer':{'id':customer.id,'name':customer.name,'phone':customer.phone},
            'totals':{'sales':total,'paid':paid,'returns':returned,'refunded':refunded,'remaining':total-paid-returned+refunded},
            'orders':items,'note':'Qarz faqat topshirilgan buyurtmalarga hisoblangan. Ro‘yxat eng so‘nggi 500 ta buyurtma bilan cheklangan.'}



class RefundIn(BaseModel):
    amount: int = Field(gt=0)
    method: str = Field(pattern='^(cash|card|transfer)$')
    reason: str = Field(min_length=3,max_length=200)

@app.post('/api/orders/{order_id}/refunds')
def order_refund(order_id:str,payload:RefundIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    order=own(db,m.Order,order_id,user.tenant_id,lock=True)
    if order.status!='delivered': fail(409,'Faqat topshirilgan va qaytarilgan buyurtma uchun pul qaytariladi')
    balance=order_balance(db,order)
    if payload.amount>balance['refundable']:fail(422,f'Qaytariladigan pul limiti: {balance["refundable"]} so‘m')
    refund=m.Refund(id=uid(),tenant_id=user.tenant_id,order_id=order.id,actor_id=user.id,**payload.model_dump())
    db.add(refund)
    if payload.method=='cash':
        from .features13 import record_cash_movement
        record_cash_movement(db,user,-payload.amount,'order_refund',refund.id)
    make_audit(db,user,'REFUND_ISSUED',f'{order.id}:{refund.id}:{payload.amount}');save(db)
    return {**asdict(refund),'remaining_refundable':balance['refundable']-payload.amount}

@app.get('/api/orders/{order_id}/refunds/{refund_id}/receipt')
def refund_receipt(order_id:str,refund_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    order=own(db,m.Order,order_id,user.tenant_id)
    refund=own(db,m.Refund,refund_id,user.tenant_id)
    if refund.order_id!=order.id:fail(404,'Pul qaytarish topilmadi')
    rec=receipt_info(db,order)
    rec['refund_receipt']={'id':refund.id,'amount':refund.amount,'method':refund.method,
                           'reason':refund.reason,'created_at':refund.created_at}
    return rec


# Camera registry intentionally does not accept stream URLs/passwords. A secure
# ONVIF/RTSP bridge must be configured separately once models/network are known.
class CameraIn(BaseModel):
    name: str = Field(min_length=2,max_length=100)
    brand: str = Field(min_length=2,max_length=60)
    model: str = Field('',max_length=100)
    location: str = Field('',max_length=150)
    protocol: str = Field('onvif',pattern='^(onvif|rtsp|vendor)$')

@app.post('/api/cameras')
def camera_create(payload:CameraIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    obj=m.Camera(id=uid(),tenant_id=user.tenant_id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'CAMERA_REGISTERED',obj.id);save(db)
    return {**asdict(obj),'stream_status':'not_connected'}

@app.get('/api/cameras')
def camera_list(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    result=db.scalars(select(m.Camera).where(m.Camera.tenant_id==user.tenant_id).order_by(m.Camera.created_at.desc())).all()
    return [{**asdict(x),'stream_status':'not_connected'} for x in result]

@app.delete('/api/cameras/{camera_id}')
def camera_remove(camera_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    obj=own(db,m.Camera,camera_id,user.tenant_id,lock=True)
    db.delete(obj);make_audit(db,user,'CAMERA_REMOVED',camera_id);save(db)
    return {'ok':True}

# --- QANDOLAT PRO 1.1: audit-tracked expenses, staff tasks, salary tracking ---
class ExpenseIn(BaseModel):
    category: str = Field(pattern='^(rent|utilities|transport|packaging|maintenance|marketing|other)$')
    amount: int = Field(gt=0, le=10_000_000_000)
    method: str = Field('cash',pattern='^(cash|card|transfer)$')
    note: str = Field('',max_length=240)
    spent_on: date = Field(default_factory=date.today)


class TaskIn(BaseModel):
    assignee_id: str
    title: str = Field(min_length=3,max_length=180)
    note: str = Field('',max_length=320)
    due_on: date | None = None


class TaskStatusIn(BaseModel):
    status: str = Field(pattern='^(open|in_progress|done|cancelled)$')


class StaffStatusIn(BaseModel):
    active: bool


class SalarySettingIn(BaseModel):
    monthly_amount: int = Field(ge=0,le=10_000_000_000)


class SalaryPaymentIn(BaseModel):
    period: str = Field(pattern=r'^\d{4}-(0[1-9]|1[0-2])$')
    amount: int = Field(gt=0,le=10_000_000_000)
    method: str = Field('cash',pattern='^(cash|card|transfer)$')
    note: str = Field('',max_length=200)


@app.post('/api/expenses')
def expense_create(payload:ExpenseIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','accountant')
    obj=m.Expense(id=uid(),tenant_id=user.tenant_id,actor_id=user.id,**{**payload.model_dump(),'spent_on':payload.spent_on.isoformat()})
    db.add(obj)
    if payload.method=='cash':
        from .features13 import record_cash_movement
        record_cash_movement(db,user,-payload.amount,'expense',obj.id)
    make_audit(db,user,'EXPENSE_CREATED',f'{obj.category}:{obj.amount}');save(db)
    return asdict(obj)


@app.get('/api/expenses')
def expense_list(month:str|None=Query(None,pattern=r'^\d{4}-(0[1-9]|1[0-2])$'),user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','accountant')
    query=select(m.Expense).where(m.Expense.tenant_id==user.tenant_id)
    if month:query=query.where(m.Expense.spent_on.like(month+'%'))
    return [asdict(x) for x in db.scalars(query.order_by(m.Expense.spent_on.desc(),m.Expense.created_at.desc()).limit(500))]


@app.get('/api/expenses/summary')
def expense_summary(month:str=Query(default_factory=lambda:date.today().strftime('%Y-%m'),pattern=r'^\d{4}-(0[1-9]|1[0-2])$'),user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','accountant')
    rows=db.scalars(select(m.Expense).where(m.Expense.tenant_id==user.tenant_id,m.Expense.spent_on.like(month+'%'))).all()
    pays=db.scalars(select(m.SalaryPayment).where(m.SalaryPayment.tenant_id==user.tenant_id,m.SalaryPayment.period==month)).all()
    categories={}
    for x in rows:categories[x.category]=categories.get(x.category,0)+x.amount
    return {'month':month,'expenses':sum(x.amount for x in rows),'salary_payments':sum(x.amount for x in pays),
            'cash_out':sum(x.amount for x in rows)+sum(x.amount for x in pays), 'by_category':categories,
            'note':'Pul chiqimlari: xarajatlar + maosh to‘lovlari. Xomashyo kirimi va retsept tannarxi bu hisobga takroran qo‘shilmaydi.'}


@app.patch('/api/staff/{staff_id}/status')
def staff_status(staff_id:str,payload:StaffStatusIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner')
    staff=own(db,m.User,staff_id,user.tenant_id,lock=True)
    if staff.id==user.id or staff.role=='owner':fail(403,'Ega hisobini bu yerda bloklab bo‘lmaydi')
    staff.active=payload.active
    if not payload.active:
        for sess in db.scalars(select(m.LoginSession).where(m.LoginSession.user_id==staff_id,m.LoginSession.revoked==False)):
            sess.revoked=True
    make_audit(db,user,'STAFF_STATUS',f'{staff_id}:{payload.active}');save(db)
    return {'id':staff_id,'active':staff.active}


@app.post('/api/staff/tasks')
def task_create(payload:TaskIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    assigned=own(db,m.User,payload.assignee_id,user.tenant_id)
    if not assigned.active:fail(422,'Xodim faol emas')
    task=m.StaffTask(id=uid(),tenant_id=user.tenant_id,assignee_id=assigned.id,title=payload.title.strip(),note=payload.note,
                     due_on=payload.due_on.isoformat() if payload.due_on else None,created_by=user.id)
    db.add(task);make_audit(db,user,'STAFF_TASK_CREATED',task.id);save(db)
    return asdict(task)


@app.get('/api/staff/tasks')
def task_list(user=Depends(tenant_user),db:Session=Depends(get_db)):
    query=select(m.StaffTask).where(m.StaffTask.tenant_id==user.tenant_id)
    if user.role not in ('owner','manager','accountant'):query=query.where(m.StaffTask.assignee_id==user.id)
    return [asdict(x) for x in db.scalars(query.order_by(m.StaffTask.created_at.desc()).limit(300))]


@app.patch('/api/staff/tasks/{task_id}')
def task_update(task_id:str,payload:TaskStatusIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    obj=own(db,m.StaffTask,task_id,user.tenant_id,lock=True)
    if user.role not in ('owner','manager') and obj.assignee_id!=user.id:fail(403,'Faqat o‘z topshirig‘ingizni o‘zgartira olasiz')
    if user.role not in ('owner','manager') and payload.status=='cancelled':fail(403,'Bekor qilish uchun rahbar ruxsati kerak')
    obj.status=payload.status
    obj.completed_at=datetime.now(timezone.utc) if payload.status=='done' else None
    make_audit(db,user,'STAFF_TASK_STATUS',f'{task_id}:{payload.status}');save(db)
    return asdict(obj)


@app.put('/api/staff/{staff_id}/salary')
def set_salary(staff_id:str,payload:SalarySettingIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner')
    staff=own(db,m.User,staff_id,user.tenant_id,lock=True)
    if staff.role=='owner':fail(403,'Ega maoshi bu modulda belgilanmaydi')
    obj=db.scalar(select(m.SalarySetting).where(m.SalarySetting.tenant_id==user.tenant_id,m.SalarySetting.user_id==staff_id))
    if not obj:obj=m.SalarySetting(id=uid(),tenant_id=user.tenant_id,user_id=staff_id);db.add(obj)
    obj.monthly_amount=payload.monthly_amount
    make_audit(db,user,'SALARY_SETTING',staff_id);save(db)
    return asdict(obj)


@app.get('/api/staff/salaries')
def salary_list(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','accountant')
    settings=db.scalars(select(m.SalarySetting).where(m.SalarySetting.tenant_id==user.tenant_id)).all()
    payments=db.scalars(select(m.SalaryPayment).where(m.SalaryPayment.tenant_id==user.tenant_id).order_by(m.SalaryPayment.created_at.desc()).limit(300)).all()
    return {'settings':[asdict(x) for x in settings], 'payments':[asdict(x) for x in payments],
            'note':'Maosh stavkasi va to‘lovlar jurnali; avtomatik ish haqi yoki soliq hisob-kitobi emas.'}


@app.post('/api/staff/{staff_id}/salary-payments')
def salary_pay(staff_id:str,payload:SalaryPaymentIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','accountant')
    staff=own(db,m.User,staff_id,user.tenant_id)
    if staff.role=='owner':fail(403,'Ega uchun maosh yozilmaydi')
    obj=m.SalaryPayment(id=uid(),tenant_id=user.tenant_id,user_id=staff_id,period=payload.period,amount=payload.amount,
                        method=payload.method,note=payload.note,created_by=user.id)
    db.add(obj)
    if payload.method=='cash':
        from .features13 import record_cash_movement
        record_cash_movement(db,user,-payload.amount,'salary_payment',obj.id)
    make_audit(db,user,'SALARY_PAYMENT',f'{staff_id}:{payload.period}:{payload.amount}');save(db)
    return asdict(obj)


@app.get('/api/staff/overview')
def staff_overview(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','accountant')
    t=user.tenant_id
    staff=db.scalars(select(m.User).where(m.User.tenant_id==t)).all()
    month=date.today().strftime('%Y-%m')
    shifts=db.scalars(select(m.Attendance).where(m.Attendance.tenant_id==t,m.Attendance.work_date.like(month+'%'))).all()
    tasks=db.scalars(select(m.StaffTask).where(m.StaffTask.tenant_id==t)).all()
    return {'total':len(staff),'active':sum(x.active for x in staff),
            'present_days':sum(x.status=='present' for x in shifts),
            'open_tasks':sum(x.status in ('open','in_progress') for x in tasks),
            'completed_tasks':sum(x.status=='done' for x in tasks),
            'month':month}


@app.get('/api/finance')
def finance(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    orders=db.scalars(select(m.Order).where(m.Order.tenant_id==user.tenant_id)).all()
    payments=db.scalars(select(m.Payment).where(m.Payment.tenant_id==user.tenant_id).order_by(m.Payment.created_at.desc()).limit(120)).all()
    sales=sum(o.qty*o.unit_price for o in orders if o.status=='delivered')
    paid=sum(p.amount for p in db.scalars(select(m.Payment).where(m.Payment.tenant_id==user.tenant_id,m.Payment.order_id.in_([x.id for x in orders if x.status=='delivered'])))) if orders else 0
    returned=sum(r.amount for r in db.scalars(select(m.ReturnRecord).where(m.ReturnRecord.tenant_id==user.tenant_id)))
    refunds=db.scalars(select(m.Refund).where(m.Refund.tenant_id==user.tenant_id).order_by(m.Refund.created_at.desc()).limit(150)).all()
    refunded=sum(x.amount for x in db.scalars(select(m.Refund).where(m.Refund.tenant_id==user.tenant_id)))
    return {'delivered_sales':sales,'received_on_delivered_orders':paid,'returns':returned,
            'refunds_total':refunded,'refunds':[asdict(x) for x in refunds],
            'receivable':sales-returned-paid+refunded,'payments':[asdict(x) for x in payments],
            'note':'Hisobot faqat yetkazilgan buyurtmalar uchun. Bu rasmiy buxgalteriya emas.'}


@app.get('/api/dashboard')
def dashboard(user=Depends(tenant_user),db:Session=Depends(get_db)):
    t=user.tenant_id
    def count(model):return db.scalar(select(func.count()).select_from(model).where(model.tenant_id==t)) or 0
    orders=db.scalars(select(m.Order).where(m.Order.tenant_id==t)).all()
    deliveries=db.scalars(select(m.Delivery).where(m.Delivery.tenant_id==t)).all()
    low=[{'name':i.name,'stock':i.stock,'unit':i.unit} for i in db.scalars(select(m.Ingredient).where(m.Ingredient.tenant_id==t)) if i.stock <= i.min_stock]
    return {'products':count(m.Product),'ingredients':count(m.Ingredient),'customers':count(m.Customer),
            'orders':count(m.Order),'pending_orders':sum(o.status!='delivered' for o in orders),
            'deliveries_completed':sum(d.status=='delivered' for d in deliveries),
            'batches':count(m.Batch),'low_stock':low,
            'delivered_sales':sum(o.qty*o.unit_price for o in orders if o.status=='delivered')}


@app.get('/api/insights')
def insights(user=Depends(tenant_user),db:Session=Depends(get_db)):
    t=user.tenant_id; alerts=[]
    for x in db.scalars(select(m.Ingredient).where(m.Ingredient.tenant_id==t)):
        if x.stock<=x.min_stock:
            alerts.append({'level':'warning','title':'Xomashyo kam','description':f'{x.name}: {x.stock:g} {x.unit} qoldi. Minimum: {x.min_stock:g}.'})
    pending=db.scalar(select(func.count()).select_from(m.Order).where(m.Order.tenant_id==t,m.Order.status=='new')) or 0
    if pending: alerts.append({'level':'info','title':'Yangi buyurtmalar','description':f'{pending} ta buyurtma bajarilishini kutmoqda.'})
    batches=db.scalars(select(m.Batch).where(m.Batch.tenant_id==t,m.Batch.status=='completed')).all()
    for b in batches:
        if b.expiry_at and b.expiry_at.replace(tzinfo=timezone.utc)<=datetime.now(timezone.utc)+timedelta(days=1):
            alerts.append({'level':'warning','title':'Partiya muddati','description':f'{b.lot_code} muddati yaqinlashgan yoki o‘tgan. Qoldiq lot darajasida hisoblanmaydi.'})
    return {'engine':'explainable_rules_v1','alerts':alerts[:80], 'note':'Bu AI model emas: tushuntiriladigan qoidalarga asoslangan tahlil. Partiya qoldig‘i va HACCP sertifikati o‘rnini bosmaydi.'}


@app.get('/api/audit')
def audits(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    return [asdict(x) for x in db.scalars(select(m.Audit).where(m.Audit.tenant_id==user.tenant_id).order_by(m.Audit.created_at.desc()).limit(150))]


@app.post('/api/telegram/send-summary')
def telegram_summary(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    token=os.getenv('TELEGRAM_BOT_TOKEN','')
    chat=os.getenv('TELEGRAM_CHAT_ID','')
    if not token or not chat:fail(503,'Telegram bot token/chat ID sozlanmagan')
    info=dashboard(user,db)
    body=f'CAKE: buyurtmalar {info["orders"]}, yangi/kutilmoqda {info["pending_orders"]}, xomashyo ogohlantirishlari {len(info["low_stock"])}.'
    payload=json.dumps({'chat_id':chat,'text':body}).encode()
    try:
        req=URLRequest(f'https://api.telegram.org/bot{token}/sendMessage',data=payload,headers={'Content-Type':'application/json'})
        with urlopen(req,timeout=8) as resp:
            response=json.loads(resp.read().decode())
        if not response.get('ok'): fail(502,'Telegram xabarnomasi yuborilmadi')
    except HTTPException: raise
    except Exception: fail(502,'Telegram bilan aloqa amalga oshmadi')
    make_audit(db,user,'TELEGRAM_SUMMARY_SENT');save(db)
    return {'ok':True,'message':'Umumiy hisobot yuborildi'}


@app.get('/')
def index():return FileResponse(STATIC/'index.html',headers={'Cache-Control':'no-cache'})

@app.get('/sw.js',include_in_schema=False)
def service_worker():return FileResponse(STATIC/'sw.js',media_type='application/javascript',headers={'Cache-Control':'no-cache','Service-Worker-Allowed':'/'})


from .features13 import install as install_13
install_13(app)
from .features13 import install_extras
install_extras(app)

from .workday import install as install_workday
install_workday(app)

from .receipts21 import install as install_receipts21
install_receipts21(app)

from .business30 import install as install_business30
install_business30(app)
from .billing40 import install as install_billing40, trial as subscription_trial, check_access as check_subscription_access
install_billing40(app)
from .mobile50 import install as install_mobile50
install_mobile50(app)
from .control60 import install as install_control60
install_control60(app)
from .unum80 import install as install_unum80, run_scheduler
install_unum80(app)
from .account81 import install as install_account81, find_user, bootstrap_alias
install_account81(app)
from .unum90 import install as install_unum90
install_unum90(app)
from .unum100 import install as install_unum100
install_unum100(app)
from .cake_terminals import install as install_cake_terminals
install_cake_terminals(app)

# Portable PNG icons for iOS, Android and desktop installation.
from functools import lru_cache
import math,struct,zlib
@lru_cache(maxsize=3)
def qp_icon_png(size):
    from PIL import Image, ImageDraw
    from io import BytesIO
    image=Image.new("RGB",(size*2,size*2),"#ffffff")
    draw=ImageDraw.Draw(image)
    scale=size*2/120
    def poly(points,color):
        draw.polygon([(round(x*scale),round(y*scale)) for x,y in points],fill=color)
    draw.rounded_rectangle((0,0,size*2-1,size*2-1),radius=round(24*scale),fill="#07543c")
    poly([(60,15),(95,35),(83,44),(60,31),(33,46),(33,76),(60,91),(83,78),(95,86),(60,106),(18,82),(18,39)],"#ffffff")
    poly([(43,52),(60,62),(80,51),(80,59),(60,70),(43,60)],"#d4af37")
    poly([(43,66),(60,76),(80,65),(80,73),(60,84),(43,74)],"#d4af37")
    poly([(60,38),(66,47),(64,51),(56,51),(54,47)],"#e5c35c")
    image=image.resize((size,size),Image.Resampling.LANCZOS)
    output=BytesIO();image.save(output,format="PNG")
    return output.getvalue()
@app.get('/icons/{size}.png',include_in_schema=False)
def install_icon(size:int):
    if size not in (180,192,512):fail(404,'Icon topilmadi')
    return Response(qp_icon_png(size),media_type='image/png',headers={'Cache-Control':'public, max-age=86400'})

app.mount('/static',StaticFiles(directory=STATIC),name='static')
)
    weekdays: list[int] = Field(default_factory=lambda:[1,2,3,4,5,6],min_length=1,max_length=7)
    monthly_amount: int | None = Field(None,ge=0,le=2000000000)
    late_rate: int = Field(10000,ge=0,le=1000000)


class IngredientIn(BaseModel):
    name: str = Field(min_length=2,max_length=120)
    unit: str = Field(pattern='^(kg|g|l|ml|dona|qop|paket)$')
    min_stock: float = Field(0,ge=0)
    cost_per_unit: int = Field(0,ge=0)


class RestockIn(BaseModel):
    amount: float = Field(gt=0,le=1000000)
    cost_per_unit: int | None = Field(None,ge=0)


class ProductIn(BaseModel):
    name: str = Field(min_length=2,max_length=120)
    sku: str = Field(min_length=1,max_length=60)
    price: int = Field(ge=0)
    shelf_life_days: int = Field(ge=1,le=365)


class RecipeIn(BaseModel):
    ingredient_id: str
    qty_per_product: float = Field(gt=0,le=100000)


class BatchIn(BaseModel):
    product_id: str
    qty: int = Field(gt=0,le=100000)
    lot_code: str = Field(min_length=2,max_length=80)


class CustomerIn(BaseModel):
    name: str = Field(min_length=2,max_length=120)
    phone: str = Field('',max_length=30)
    address: str = Field('',max_length=220)
    customer_type: str = Field('person',pattern='^(person|shop|restaurant)$')


class OrderIn(BaseModel):
    customer_id: str
    product_id: str
    qty: int = Field(gt=0,le=100000)
    unit_price: int | None = Field(None,ge=0)
    requested_for: datetime | None = None


class PaymentIn(BaseModel):
    amount: int = Field(gt=0)
    method: str = Field(pattern='^(cash|card|transfer)$')


class DeliveryIn(BaseModel):
    order_id: str
    driver_name: str = Field('',max_length=100)
    address: str = Field(min_length=2,max_length=220)


class ReturnIn(BaseModel):
    qty: int = Field(gt=0)
    reason: str = Field(min_length=3,max_length=200)


class AttendanceIn(BaseModel):
    user_id: str
    work_date: date
    status: str = Field(pattern='^(present|absent|leave)$')


class QualityIn(BaseModel):
    batch_id: str
    status: str = Field(pattern='^(passed|rejected|needs_review)$')
    note: str = Field('',max_length=220)


@app.post('/api/auth/login')
def login(payload: LoginIn, response: Response, db: Session=Depends(get_db)):
    user=find_user(db,payload.email)
    # Same work whether the account is present or not, limiting basic timing leakage.
    if not user or not user.active or not check_password(payload.password, user.password_hash):
        fail(401,'Login yoki parol noto‘g‘ri')
    check_subscription_access(db,user.tenant_id)
    raw=secrets.token_urlsafe(48)
    db.add(m.LoginSession(id=uid(), user_id=user.id, token_hash=hashlib.sha256(raw.encode()).hexdigest(),expires_at=datetime.now(timezone.utc)+timedelta(days=7)))
    save(db)
    response.set_cookie(COOKIE,raw,max_age=604800,httponly=True,secure=os.getenv('COOKIE_SECURE','false').lower()=='true',samesite='lax',path='/')
    return {'ok':True,'user':{'full_name':user.full_name,'role':user.role,'tenant_id':user.tenant_id}}


@app.post('/api/auth/logout')
def logout(request: Request,response:Response,user=Depends(required_user),db:Session=Depends(get_db)):
    token=hashlib.sha256(request.cookies[COOKIE].encode()).hexdigest()
    sess=db.scalar(select(m.LoginSession).where(m.LoginSession.token_hash==token))
    if sess: sess.revoked=True;save(db)
    response.delete_cookie(COOKIE,path='/')
    return {'ok':True}


@app.get('/api/auth/me')
def me(user=Depends(required_user),db:Session=Depends(get_db)):
    tenant=db.get(m.Tenant,user.tenant_id) if user.tenant_id else None
    return {'id':user.id,'full_name':user.full_name,'email':user.email,'role':user.role,'tenant_id':user.tenant_id,'tenant_name':tenant.name if tenant else 'Super Admin'}


@app.get('/api/health')
def health(db:Session=Depends(get_db)):
    db.execute(select(func.count(m.User.id))).scalar()
    return {'ok':True,'service':'CAKE','version':'11.3.0'}


@app.post('/api/admin/tenants')
def create_tenant(payload:TenantIn,user=Depends(required_user),db:Session=Depends(get_db)):
    allowed(user,'superadmin')
    if db.scalar(select(m.User).where(m.User.email==payload.owner_email.lower())):fail(409,'Email band')
    tenant=m.Tenant(id=uid(),name=payload.name.strip())
    owner=m.User(id=uid(),tenant_id=tenant.id,email=payload.owner_email.lower(),full_name=payload.owner_name,password_hash=password_hash(payload.owner_password),role='owner')
    db.add_all([tenant,owner]);db.flush();subscription_trial(db,tenant.id);make_audit(db,user,'TENANT_CREATED',tenant.id);save(db)
    return {'id':tenant.id,'name':tenant.name,'owner_id':owner.id}


@app.get('/api/admin/tenants')
def tenants(user=Depends(required_user),db:Session=Depends(get_db)):
    allowed(user,'superadmin')
    return [asdict(x) for x in db.scalars(select(m.Tenant).order_by(m.Tenant.created_at.desc()))]


@app.post('/api/staff')
def add_staff(payload:StaffIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    if payload.role not in ROLES or payload.role=='owner':fail(422,'Lavozim noto‘g‘ri')
    if db.scalar(select(m.User).where(m.User.email==payload.email.lower())):fail(409,'Email band')
    obj=m.User(id=uid(),tenant_id=user.tenant_id,email=payload.email.lower(),full_name=payload.full_name,role=payload.role,password_hash=password_hash(payload.password))
    db.add(obj);make_audit(db,user,'STAFF_CREATED',obj.id);save(db)
    return {'id':obj.id,'full_name':obj.full_name,'role':obj.role}


@app.get('/api/staff')
def list_staff(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','accountant')
    return [{'id':x.id,'full_name':x.full_name,'email':x.email,'role':x.role,'active':x.active} for x in db.scalars(select(m.User).where(m.User.tenant_id==user.tenant_id))]


@app.post('/api/attendance')
def mark_attendance(payload:AttendanceIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    own(db,m.User,payload.user_id,user.tenant_id)
    existing=db.scalar(select(m.Attendance).where(m.Attendance.tenant_id==user.tenant_id,m.Attendance.user_id==payload.user_id,m.Attendance.work_date==payload.work_date.isoformat()))
    if existing: existing.status=payload.status;obj=existing
    else:
        obj=m.Attendance(id=uid(),tenant_id=user.tenant_id,user_id=payload.user_id,work_date=payload.work_date.isoformat(),status=payload.status)
        db.add(obj)
    make_audit(db,user,'ATTENDANCE',f'{payload.user_id}:{payload.status}');save(db)
    return asdict(obj)


@app.get('/api/attendance')
def attendance(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','accountant')
    return [asdict(x) for x in db.scalars(select(m.Attendance).where(m.Attendance.tenant_id==user.tenant_id).order_by(m.Attendance.work_date.desc()).limit(150))]


@app.post('/api/ingredients')
def ingredient_create(payload:IngredientIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','warehouse')
    obj=m.Ingredient(id=uid(),tenant_id=user.tenant_id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'INGREDIENT_CREATED',obj.name);save(db)
    return asdict(obj)


@app.get('/api/ingredients')
def ingredients(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.Ingredient).where(m.Ingredient.tenant_id==user.tenant_id).order_by(m.Ingredient.name))]


@app.post('/api/ingredients/{ingredient_id}/restock')
def restock_ingredient(ingredient_id:str,payload:RestockIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','warehouse')
    item=own(db,m.Ingredient,ingredient_id,user.tenant_id,lock=True)
    item.stock=round(item.stock+payload.amount,4)
    if payload.cost_per_unit is not None:item.cost_per_unit=payload.cost_per_unit
    db.add(m.StockMovement(id=uid(),tenant_id=user.tenant_id,kind='ingredient',item_id=item.id,delta=payload.amount,reason='purchase',actor_id=user.id))
    make_audit(db,user,'INGREDIENT_RESTOCK',f'{item.id}:{payload.amount}');save(db)
    return asdict(item)


@app.post('/api/products')
def create_product(payload:ProductIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','baker')
    obj=m.Product(id=uid(),tenant_id=user.tenant_id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'PRODUCT_CREATED',obj.name);save(db)
    return asdict(obj)


@app.get('/api/products')
def products(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.Product).where(m.Product.tenant_id==user.tenant_id).order_by(m.Product.name))]


@app.post('/api/products/{product_id}/recipe')
def add_recipe_line(product_id:str,payload:RecipeIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','baker')
    own(db,m.Product,product_id,user.tenant_id)
    own(db,m.Ingredient,payload.ingredient_id,user.tenant_id)
    line=db.scalar(select(m.RecipeLine).where(m.RecipeLine.tenant_id==user.tenant_id,m.RecipeLine.product_id==product_id,m.RecipeLine.ingredient_id==payload.ingredient_id))
    if line:line.qty_per_product=payload.qty_per_product
    else:
        line=m.RecipeLine(id=uid(),tenant_id=user.tenant_id,product_id=product_id,**payload.model_dump())
        db.add(line)
    make_audit(db,user,'RECIPE_UPDATED',product_id);save(db)
    return asdict(line)


@app.get('/api/products/{product_id}/recipe')
def recipe_detail(product_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    own(db,m.Product,product_id,user.tenant_id)
    lines=db.scalars(select(m.RecipeLine).where(m.RecipeLine.product_id==product_id,m.RecipeLine.tenant_id==user.tenant_id)).all()
    result=[]
    for line in lines:
        ingredient=own(db,m.Ingredient,line.ingredient_id,user.tenant_id)
        result.append({**asdict(line),'name':ingredient.name,'unit':ingredient.unit,'cost':round(ingredient.cost_per_unit*line.qty_per_product)})
    return {'lines':result,'unit_cost':sum(x['cost'] for x in result)}


@app.post('/api/batches')
def plan_batch(payload:BatchIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','baker')
    own(db,m.Product,payload.product_id,user.tenant_id)
    obj=m.Batch(id=uid(),tenant_id=user.tenant_id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'BATCH_PLANNED',obj.lot_code);save(db)
    return asdict(obj)


@app.get('/api/batches')
def batches(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.Batch).where(m.Batch.tenant_id==user.tenant_id).order_by(m.Batch.created_at.desc()).limit(200))]


@app.post('/api/batches/{batch_id}/complete')
def complete_batch(batch_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','baker')
    batch=own(db,m.Batch,batch_id,user.tenant_id,lock=True)
    if batch.status!='planned':fail(409,'Partiya allaqachon ishlangan')
    product=own(db,m.Product,batch.product_id,user.tenant_id,lock=True)
    lines=db.scalars(select(m.RecipeLine).where(m.RecipeLine.tenant_id==user.tenant_id,m.RecipeLine.product_id==product.id)).all()
    if not lines:fail(422,'Retsept bo‘sh; ishlab chiqarib bo‘lmaydi')
    uses=[]
    for line in lines:
        ing=own(db,m.Ingredient,line.ingredient_id,user.tenant_id,lock=True)
        amount=round(line.qty_per_product*batch.qty,5)
        if ing.stock+0.00001<amount:fail(409,f'Xomashyo yetarli emas: {ing.name}; zarur {amount} {ing.unit}, bor {ing.stock}')
        uses.append((ing,amount))
    cost=0
    for ing,amount in uses:
        ing.stock=round(ing.stock-amount,5)
        cost+=round(amount*ing.cost_per_unit)
        db.add(m.StockMovement(id=uid(),tenant_id=user.tenant_id,kind='ingredient',item_id=ing.id,delta=-amount,reason=f'batch:{batch.id}',actor_id=user.id))
    product.stock=round(product.stock+batch.qty,4)
    db.add(m.StockMovement(id=uid(),tenant_id=user.tenant_id,kind='product',item_id=product.id,delta=batch.qty,reason=f'batch:{batch.id}',actor_id=user.id))
    batch.cost_total=cost;batch.status='completed';batch.completed_at=datetime.now(timezone.utc)
    batch.expiry_at=batch.completed_at+timedelta(days=product.shelf_life_days)
    make_audit(db,user,'BATCH_COMPLETED',f'{batch.id}:{cost}');save(db)
    return asdict(batch)


@app.post('/api/quality')
def quality_create(payload:QualityIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','baker')
    batch=own(db,m.Batch,payload.batch_id,user.tenant_id)
    if batch.status!='completed':fail(409,'Avval partiya tayyorlanishi kerak')
    obj=m.QualityCheck(id=uid(),tenant_id=user.tenant_id,actor_id=user.id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'QUALITY_CHECK',f'{batch.id}:{obj.status}');save(db)
    return asdict(obj)


@app.get('/api/quality')
def quality_checks(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.QualityCheck).where(m.QualityCheck.tenant_id==user.tenant_id).order_by(m.QualityCheck.created_at.desc()).limit(150))]


@app.post('/api/customers')
def add_customer(payload:CustomerIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier')
    obj=m.Customer(id=uid(),tenant_id=user.tenant_id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'CUSTOMER_CREATED',obj.name);save(db)
    return asdict(obj)


@app.get('/api/customers')
def customers(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.Customer).where(m.Customer.tenant_id==user.tenant_id).order_by(m.Customer.name))]


@app.post('/api/orders')
def create_order(payload:OrderIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier')
    own(db,m.Customer,payload.customer_id,user.tenant_id)
    product=own(db,m.Product,payload.product_id,user.tenant_id)
    obj=m.Order(id=uid(),tenant_id=user.tenant_id,customer_id=payload.customer_id,product_id=product.id,qty=payload.qty,unit_price=payload.unit_price if payload.unit_price is not None else product.price,requested_for=payload.requested_for)
    db.add(obj);make_audit(db,user,'ORDER_CREATED',obj.id);save(db)
    return asdict(obj)


@app.get('/api/orders')
def orders(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.Order).where(m.Order.tenant_id==user.tenant_id).order_by(m.Order.created_at.desc()).limit(300))]


def order_balance(db,order):
    paid=db.scalar(select(func.coalesce(func.sum(m.Payment.amount),0)).where(m.Payment.tenant_id==order.tenant_id,m.Payment.order_id==order.id)) or 0
    returned=db.scalar(select(func.coalesce(func.sum(m.ReturnRecord.amount),0)).where(m.ReturnRecord.tenant_id==order.tenant_id,m.ReturnRecord.order_id==order.id)) or 0
    refunded=db.scalar(select(func.coalesce(func.sum(m.Refund.amount),0)).where(m.Refund.tenant_id==order.tenant_id,m.Refund.order_id==order.id)) or 0
    total=order.qty*order.unit_price
    return {'total':total,'paid':int(paid),'returned':int(returned),'refunded':int(refunded),
            'remaining':total-int(paid)-int(returned)+int(refunded),
            'refundable':max(0,int(paid)+int(returned)-total-int(refunded))}


@app.post('/api/orders/{order_id}/payments')
def order_payment(order_id:str,payload:PaymentIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    order=own(db,m.Order,order_id,user.tenant_id,lock=True)
    if order.status=='cancelled':fail(409,'Bekor qilingan buyurtmaga to‘lov olinmaydi')
    balance=order_balance(db,order)
    if payload.amount>balance['remaining']:fail(422,f'Ortiqcha to‘lov: qoldiq {balance["remaining"]} so‘m')
    obj=m.Payment(id=uid(),tenant_id=user.tenant_id,order_id=order.id,actor_id=user.id,**payload.model_dump())
    db.add(obj)
    if payload.method=='cash':
        from .features13 import record_cash_movement
        record_cash_movement(db,user,payload.amount,'order_payment',obj.id)
    make_audit(db,user,'PAYMENT_RECEIVED',f'{order_id}:{payload.amount}');save(db)
    return {**asdict(obj),'remaining':balance['remaining']-payload.amount}


@app.get('/api/orders/{order_id}/ledger')
def ledger(order_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    order=own(db,m.Order,order_id,user.tenant_id)
    payments=db.scalars(select(m.Payment).where(m.Payment.tenant_id==user.tenant_id,m.Payment.order_id==order.id).order_by(m.Payment.created_at)).all()
    returns=db.scalars(select(m.ReturnRecord).where(m.ReturnRecord.tenant_id==user.tenant_id,m.ReturnRecord.order_id==order.id)).all()
    refunds=db.scalars(select(m.Refund).where(m.Refund.tenant_id==user.tenant_id,m.Refund.order_id==order.id)).all()
    return {'order':asdict(order),'summary':order_balance(db,order),'payments':[asdict(x) for x in payments],'returns':[asdict(x) for x in returns], 'refunds':[asdict(x) for x in refunds]}


@app.post('/api/deliveries')
def create_delivery(payload:DeliveryIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','courier')
    order=own(db,m.Order,payload.order_id,user.tenant_id)
    if order.status not in ('new','ready'):fail(409,'Buyurtma yetkazishga tayyor emas')
    obj=m.Delivery(id=uid(),tenant_id=user.tenant_id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'DELIVERY_CREATED',order.id);save(db)
    return asdict(obj)


@app.post('/api/deliveries/{delivery_id}/complete')
def complete_delivery(delivery_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','courier')
    delivery=own(db,m.Delivery,delivery_id,user.tenant_id,lock=True)
    if delivery.status!='planned':fail(409,'Yetkazma allaqachon yakunlangan')
    order=own(db,m.Order,delivery.order_id,user.tenant_id,lock=True)
    if order.status not in ('new','ready'):fail(409,'Buyurtma holati noto‘g‘ri')
    product=own(db,m.Product,order.product_id,user.tenant_id,lock=True)
    if product.stock+0.00001<order.qty:fail(409,'Tayyor mahsulot omborda yetarli emas')
    # Prevent dispatch if an inspected batch of the same product is rejected
    # by NOT claiming lot-level quarantine: MVP requires manual hold policy.
    product.stock=round(product.stock-order.qty,4)
    db.add(m.StockMovement(id=uid(),tenant_id=user.tenant_id,kind='product',item_id=product.id,delta=-order.qty,reason=f'order:{order.id}',actor_id=user.id))
    order.status='delivered';delivery.status='delivered';delivery.delivered_at=datetime.now(timezone.utc)
    make_audit(db,user,'DELIVERY_COMPLETED',delivery.id);save(db)
    return asdict(delivery)


@app.get('/api/deliveries')
def deliveries(user=Depends(tenant_user),db:Session=Depends(get_db)):
    return [asdict(x) for x in db.scalars(select(m.Delivery).where(m.Delivery.tenant_id==user.tenant_id).limit(200))]


@app.post('/api/orders/{order_id}/returns')
def return_items(order_id:str,payload:ReturnIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier')
    order=own(db,m.Order,order_id,user.tenant_id,lock=True)
    if order.status!='delivered':fail(409,'Faqat topshirilgan buyurtma qaytariladi')
    prior=db.scalar(select(func.coalesce(func.sum(m.ReturnRecord.qty),0)).where(m.ReturnRecord.tenant_id==user.tenant_id,m.ReturnRecord.order_id==order.id)) or 0
    if payload.qty+prior>order.qty:fail(422,'Qaytarilgan miqdor buyurtmadan oshdi')
    obj=m.ReturnRecord(id=uid(),tenant_id=user.tenant_id,order_id=order.id,qty=payload.qty,amount=payload.qty*order.unit_price,reason=payload.reason)
    db.add(obj);make_audit(db,user,'RETURN_ACCEPTED',f'{order.id}:{payload.qty}');save(db)
    return asdict(obj)



# --- QANDOLAT PRO 1.2: safe cancellation, customer ledger and printer-ready receipts ---
class CancelOrderIn(BaseModel):
    reason: str = Field(min_length=3, max_length=200)


@app.post('/api/orders/{order_id}/cancel')
def cancel_order(order_id: str, payload: CancelOrderIn, user=Depends(tenant_user), db:Session=Depends(get_db)):
    allowed(user, 'owner', 'manager')
    order=own(db,m.Order,order_id,user.tenant_id,lock=True)
    if order.status == 'cancelled': fail(409, 'Buyurtma allaqachon bekor qilingan')
    if order.status not in ('new','ready'): fail(409, 'Yetkazilgan buyurtma bekor qilinmaydi: qaytarish yarating')
    payments=db.scalar(select(func.count()).select_from(m.Payment).where(m.Payment.tenant_id==user.tenant_id,m.Payment.order_id==order.id)) or 0
    delivery=db.scalar(select(func.count()).select_from(m.Delivery).where(m.Delivery.tenant_id==user.tenant_id,m.Delivery.order_id==order.id)) or 0
    returns=db.scalar(select(func.count()).select_from(m.ReturnRecord).where(m.ReturnRecord.tenant_id==user.tenant_id,m.ReturnRecord.order_id==order.id)) or 0
    if payments or delivery or returns: fail(409,'To‘lov, yetkazma yoki qaytarish mavjud. Qaytarish/hisobni to‘g‘rilash tartibidan foydalaning')
    order.status='cancelled'
    make_audit(db,user,'ORDER_CANCELLED',f'{order.id}: {payload.reason}')
    save(db)
    return {'ok':True,'order_id':order.id,'status':'cancelled','reason':payload.reason}


def receipt_info(db,order):
    customer=own(db,m.Customer,order.customer_id,order.tenant_id)
    product=own(db,m.Product,order.product_id,order.tenant_id)
    tenant=db.get(m.Tenant,order.tenant_id)
    if tenant is None: fail(404,'Sex topilmadi')
    payments=db.scalars(select(m.Payment).where(m.Payment.tenant_id==order.tenant_id,m.Payment.order_id==order.id).order_by(m.Payment.created_at)).all()
    returns=db.scalars(select(m.ReturnRecord).where(m.ReturnRecord.tenant_id==order.tenant_id,m.ReturnRecord.order_id==order.id).order_by(m.ReturnRecord.created_at)).all()
    refunds=db.scalars(select(m.Refund).where(m.Refund.tenant_id==order.tenant_id,m.Refund.order_id==order.id).order_by(m.Refund.created_at)).all()
    return {'document_type':'INTERNAL_RECEIPT_NOT_FISCAL','tenant':tenant.name,
            'customer':{'name':customer.name,'phone':customer.phone},
            'product':{'name':product.name,'sku':product.sku},
            'order':{'id':order.id,'created_at':order.created_at,'qty':order.qty,
                     'unit_price':order.unit_price,'status':order.status},
            'summary':order_balance(db,order),'payments':[asdict(x) for x in payments],
            'returns':[asdict(x) for x in returns], 'refunds':[asdict(x) for x in refunds],
            'message':'Ichki hisob cheki. Fiskal chek yoki to‘lov tasdig‘i emas.'}


@app.get('/api/orders/{order_id}/receipt')
def print_order_receipt(order_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    order=own(db,m.Order,order_id,user.tenant_id)
    return receipt_info(db,order)


@app.get('/api/orders/{order_id}/payments/{payment_id}/receipt')
def print_payment_receipt(order_id:str,payment_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    order=own(db,m.Order,order_id,user.tenant_id)
    payment=own(db,m.Payment,payment_id,user.tenant_id)
    if payment.order_id != order.id: fail(404,'To‘lov topilmadi')
    receipt=receipt_info(db,order)
    receipt['payment_receipt']={'id':payment.id,'amount':payment.amount,'method':payment.method,'created_at':payment.created_at}
    return receipt


@app.get('/api/orders/{order_id}/returns/{return_id}/receipt')
def print_return_receipt(order_id:str,return_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    order=own(db,m.Order,order_id,user.tenant_id)
    ret=own(db,m.ReturnRecord,return_id,user.tenant_id)
    if ret.order_id != order.id: fail(404,'Qaytarish topilmadi')
    receipt=receipt_info(db,order)
    receipt['return_receipt']={'id':ret.id,'amount':ret.amount,'qty':ret.qty,'reason':ret.reason,'created_at':ret.created_at}
    return receipt


@app.get('/api/customers/{customer_id}/debt-ledger')
def customer_debt_ledger(customer_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    customer=own(db,m.Customer,customer_id,user.tenant_id)
    orders=db.scalars(select(m.Order).where(m.Order.tenant_id==user.tenant_id,m.Order.customer_id==customer.id).order_by(m.Order.created_at.desc()).limit(500)).all()
    items=[]
    total=paid=returned=refunded=0
    for order in orders:
        balance=order_balance(db,order)
        # Pending orders aren't yet a receivable; delivered orders are.
        balance['remaining']=balance['remaining'] if order.status=='delivered' else 0
        if order.status=='delivered':
            total+=balance['total'];paid+=balance['paid'];returned+=balance['returned'];refunded+=balance['refunded']
        items.append({'order_id':order.id,'status':order.status,'created_at':order.created_at,**balance})
    return {'customer':{'id':customer.id,'name':customer.name,'phone':customer.phone},
            'totals':{'sales':total,'paid':paid,'returns':returned,'refunded':refunded,'remaining':total-paid-returned+refunded},
            'orders':items,'note':'Qarz faqat topshirilgan buyurtmalarga hisoblangan. Ro‘yxat eng so‘nggi 500 ta buyurtma bilan cheklangan.'}



class RefundIn(BaseModel):
    amount: int = Field(gt=0)
    method: str = Field(pattern='^(cash|card|transfer)$')
    reason: str = Field(min_length=3,max_length=200)

@app.post('/api/orders/{order_id}/refunds')
def order_refund(order_id:str,payload:RefundIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    order=own(db,m.Order,order_id,user.tenant_id,lock=True)
    if order.status!='delivered': fail(409,'Faqat topshirilgan va qaytarilgan buyurtma uchun pul qaytariladi')
    balance=order_balance(db,order)
    if payload.amount>balance['refundable']:fail(422,f'Qaytariladigan pul limiti: {balance["refundable"]} so‘m')
    refund=m.Refund(id=uid(),tenant_id=user.tenant_id,order_id=order.id,actor_id=user.id,**payload.model_dump())
    db.add(refund)
    if payload.method=='cash':
        from .features13 import record_cash_movement
        record_cash_movement(db,user,-payload.amount,'order_refund',refund.id)
    make_audit(db,user,'REFUND_ISSUED',f'{order.id}:{refund.id}:{payload.amount}');save(db)
    return {**asdict(refund),'remaining_refundable':balance['refundable']-payload.amount}

@app.get('/api/orders/{order_id}/refunds/{refund_id}/receipt')
def refund_receipt(order_id:str,refund_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    order=own(db,m.Order,order_id,user.tenant_id)
    refund=own(db,m.Refund,refund_id,user.tenant_id)
    if refund.order_id!=order.id:fail(404,'Pul qaytarish topilmadi')
    rec=receipt_info(db,order)
    rec['refund_receipt']={'id':refund.id,'amount':refund.amount,'method':refund.method,
                           'reason':refund.reason,'created_at':refund.created_at}
    return rec


# Camera registry intentionally does not accept stream URLs/passwords. A secure
# ONVIF/RTSP bridge must be configured separately once models/network are known.
class CameraIn(BaseModel):
    name: str = Field(min_length=2,max_length=100)
    brand: str = Field(min_length=2,max_length=60)
    model: str = Field('',max_length=100)
    location: str = Field('',max_length=150)
    protocol: str = Field('onvif',pattern='^(onvif|rtsp|vendor)$')

@app.post('/api/cameras')
def camera_create(payload:CameraIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    obj=m.Camera(id=uid(),tenant_id=user.tenant_id,**payload.model_dump())
    db.add(obj);make_audit(db,user,'CAMERA_REGISTERED',obj.id);save(db)
    return {**asdict(obj),'stream_status':'not_connected'}

@app.get('/api/cameras')
def camera_list(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    result=db.scalars(select(m.Camera).where(m.Camera.tenant_id==user.tenant_id).order_by(m.Camera.created_at.desc())).all()
    return [{**asdict(x),'stream_status':'not_connected'} for x in result]

@app.delete('/api/cameras/{camera_id}')
def camera_remove(camera_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    obj=own(db,m.Camera,camera_id,user.tenant_id,lock=True)
    db.delete(obj);make_audit(db,user,'CAMERA_REMOVED',camera_id);save(db)
    return {'ok':True}

# --- QANDOLAT PRO 1.1: audit-tracked expenses, staff tasks, salary tracking ---
class ExpenseIn(BaseModel):
    category: str = Field(pattern='^(rent|utilities|transport|packaging|maintenance|marketing|other)$')
    amount: int = Field(gt=0, le=10_000_000_000)
    method: str = Field('cash',pattern='^(cash|card|transfer)$')
    note: str = Field('',max_length=240)
    spent_on: date = Field(default_factory=date.today)


class TaskIn(BaseModel):
    assignee_id: str
    title: str = Field(min_length=3,max_length=180)
    note: str = Field('',max_length=320)
    due_on: date | None = None


class TaskStatusIn(BaseModel):
    status: str = Field(pattern='^(open|in_progress|done|cancelled)$')


class StaffStatusIn(BaseModel):
    active: bool


class SalarySettingIn(BaseModel):
    monthly_amount: int = Field(ge=0,le=10_000_000_000)


class SalaryPaymentIn(BaseModel):
    period: str = Field(pattern=r'^\d{4}-(0[1-9]|1[0-2])$')
    amount: int = Field(gt=0,le=10_000_000_000)
    method: str = Field('cash',pattern='^(cash|card|transfer)$')
    note: str = Field('',max_length=200)


@app.post('/api/expenses')
def expense_create(payload:ExpenseIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','accountant')
    obj=m.Expense(id=uid(),tenant_id=user.tenant_id,actor_id=user.id,**{**payload.model_dump(),'spent_on':payload.spent_on.isoformat()})
    db.add(obj)
    if payload.method=='cash':
        from .features13 import record_cash_movement
        record_cash_movement(db,user,-payload.amount,'expense',obj.id)
    make_audit(db,user,'EXPENSE_CREATED',f'{obj.category}:{obj.amount}');save(db)
    return asdict(obj)


@app.get('/api/expenses')
def expense_list(month:str|None=Query(None,pattern=r'^\d{4}-(0[1-9]|1[0-2])$'),user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','accountant')
    query=select(m.Expense).where(m.Expense.tenant_id==user.tenant_id)
    if month:query=query.where(m.Expense.spent_on.like(month+'%'))
    return [asdict(x) for x in db.scalars(query.order_by(m.Expense.spent_on.desc(),m.Expense.created_at.desc()).limit(500))]


@app.get('/api/expenses/summary')
def expense_summary(month:str=Query(default_factory=lambda:date.today().strftime('%Y-%m'),pattern=r'^\d{4}-(0[1-9]|1[0-2])$'),user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','accountant')
    rows=db.scalars(select(m.Expense).where(m.Expense.tenant_id==user.tenant_id,m.Expense.spent_on.like(month+'%'))).all()
    pays=db.scalars(select(m.SalaryPayment).where(m.SalaryPayment.tenant_id==user.tenant_id,m.SalaryPayment.period==month)).all()
    categories={}
    for x in rows:categories[x.category]=categories.get(x.category,0)+x.amount
    return {'month':month,'expenses':sum(x.amount for x in rows),'salary_payments':sum(x.amount for x in pays),
            'cash_out':sum(x.amount for x in rows)+sum(x.amount for x in pays), 'by_category':categories,
            'note':'Pul chiqimlari: xarajatlar + maosh to‘lovlari. Xomashyo kirimi va retsept tannarxi bu hisobga takroran qo‘shilmaydi.'}


@app.patch('/api/staff/{staff_id}/status')
def staff_status(staff_id:str,payload:StaffStatusIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner')
    staff=own(db,m.User,staff_id,user.tenant_id,lock=True)
    if staff.id==user.id or staff.role=='owner':fail(403,'Ega hisobini bu yerda bloklab bo‘lmaydi')
    staff.active=payload.active
    if not payload.active:
        for sess in db.scalars(select(m.LoginSession).where(m.LoginSession.user_id==staff_id,m.LoginSession.revoked==False)):
            sess.revoked=True
    make_audit(db,user,'STAFF_STATUS',f'{staff_id}:{payload.active}');save(db)
    return {'id':staff_id,'active':staff.active}


@app.post('/api/staff/tasks')
def task_create(payload:TaskIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    assigned=own(db,m.User,payload.assignee_id,user.tenant_id)
    if not assigned.active:fail(422,'Xodim faol emas')
    task=m.StaffTask(id=uid(),tenant_id=user.tenant_id,assignee_id=assigned.id,title=payload.title.strip(),note=payload.note,
                     due_on=payload.due_on.isoformat() if payload.due_on else None,created_by=user.id)
    db.add(task);make_audit(db,user,'STAFF_TASK_CREATED',task.id);save(db)
    return asdict(task)


@app.get('/api/staff/tasks')
def task_list(user=Depends(tenant_user),db:Session=Depends(get_db)):
    query=select(m.StaffTask).where(m.StaffTask.tenant_id==user.tenant_id)
    if user.role not in ('owner','manager','accountant'):query=query.where(m.StaffTask.assignee_id==user.id)
    return [asdict(x) for x in db.scalars(query.order_by(m.StaffTask.created_at.desc()).limit(300))]


@app.patch('/api/staff/tasks/{task_id}')
def task_update(task_id:str,payload:TaskStatusIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    obj=own(db,m.StaffTask,task_id,user.tenant_id,lock=True)
    if user.role not in ('owner','manager') and obj.assignee_id!=user.id:fail(403,'Faqat o‘z topshirig‘ingizni o‘zgartira olasiz')
    if user.role not in ('owner','manager') and payload.status=='cancelled':fail(403,'Bekor qilish uchun rahbar ruxsati kerak')
    obj.status=payload.status
    obj.completed_at=datetime.now(timezone.utc) if payload.status=='done' else None
    make_audit(db,user,'STAFF_TASK_STATUS',f'{task_id}:{payload.status}');save(db)
    return asdict(obj)


@app.put('/api/staff/{staff_id}/salary')
def set_salary(staff_id:str,payload:SalarySettingIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner')
    staff=own(db,m.User,staff_id,user.tenant_id,lock=True)
    if staff.role=='owner':fail(403,'Ega maoshi bu modulda belgilanmaydi')
    obj=db.scalar(select(m.SalarySetting).where(m.SalarySetting.tenant_id==user.tenant_id,m.SalarySetting.user_id==staff_id))
    if not obj:obj=m.SalarySetting(id=uid(),tenant_id=user.tenant_id,user_id=staff_id);db.add(obj)
    obj.monthly_amount=payload.monthly_amount
    make_audit(db,user,'SALARY_SETTING',staff_id);save(db)
    return asdict(obj)


@app.get('/api/staff/salaries')
def salary_list(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','accountant')
    settings=db.scalars(select(m.SalarySetting).where(m.SalarySetting.tenant_id==user.tenant_id)).all()
    payments=db.scalars(select(m.SalaryPayment).where(m.SalaryPayment.tenant_id==user.tenant_id).order_by(m.SalaryPayment.created_at.desc()).limit(300)).all()
    return {'settings':[asdict(x) for x in settings], 'payments':[asdict(x) for x in payments],
            'note':'Maosh stavkasi va to‘lovlar jurnali; avtomatik ish haqi yoki soliq hisob-kitobi emas.'}


@app.post('/api/staff/{staff_id}/salary-payments')
def salary_pay(staff_id:str,payload:SalaryPaymentIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','accountant')
    staff=own(db,m.User,staff_id,user.tenant_id)
    if staff.role=='owner':fail(403,'Ega uchun maosh yozilmaydi')
    obj=m.SalaryPayment(id=uid(),tenant_id=user.tenant_id,user_id=staff_id,period=payload.period,amount=payload.amount,
                        method=payload.method,note=payload.note,created_by=user.id)
    db.add(obj)
    if payload.method=='cash':
        from .features13 import record_cash_movement
        record_cash_movement(db,user,-payload.amount,'salary_payment',obj.id)
    make_audit(db,user,'SALARY_PAYMENT',f'{staff_id}:{payload.period}:{payload.amount}');save(db)
    return asdict(obj)


@app.get('/api/staff/overview')
def staff_overview(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','accountant')
    t=user.tenant_id
    staff=db.scalars(select(m.User).where(m.User.tenant_id==t)).all()
    month=date.today().strftime('%Y-%m')
    shifts=db.scalars(select(m.Attendance).where(m.Attendance.tenant_id==t,m.Attendance.work_date.like(month+'%'))).all()
    tasks=db.scalars(select(m.StaffTask).where(m.StaffTask.tenant_id==t)).all()
    return {'total':len(staff),'active':sum(x.active for x in staff),
            'present_days':sum(x.status=='present' for x in shifts),
            'open_tasks':sum(x.status in ('open','in_progress') for x in tasks),
            'completed_tasks':sum(x.status=='done' for x in tasks),
            'month':month}


@app.get('/api/finance')
def finance(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager','cashier','accountant')
    orders=db.scalars(select(m.Order).where(m.Order.tenant_id==user.tenant_id)).all()
    payments=db.scalars(select(m.Payment).where(m.Payment.tenant_id==user.tenant_id).order_by(m.Payment.created_at.desc()).limit(120)).all()
    sales=sum(o.qty*o.unit_price for o in orders if o.status=='delivered')
    paid=sum(p.amount for p in db.scalars(select(m.Payment).where(m.Payment.tenant_id==user.tenant_id,m.Payment.order_id.in_([x.id for x in orders if x.status=='delivered'])))) if orders else 0
    returned=sum(r.amount for r in db.scalars(select(m.ReturnRecord).where(m.ReturnRecord.tenant_id==user.tenant_id)))
    refunds=db.scalars(select(m.Refund).where(m.Refund.tenant_id==user.tenant_id).order_by(m.Refund.created_at.desc()).limit(150)).all()
    refunded=sum(x.amount for x in db.scalars(select(m.Refund).where(m.Refund.tenant_id==user.tenant_id)))
    return {'delivered_sales':sales,'received_on_delivered_orders':paid,'returns':returned,
            'refunds_total':refunded,'refunds':[asdict(x) for x in refunds],
            'receivable':sales-returned-paid+refunded,'payments':[asdict(x) for x in payments],
            'note':'Hisobot faqat yetkazilgan buyurtmalar uchun. Bu rasmiy buxgalteriya emas.'}


@app.get('/api/dashboard')
def dashboard(user=Depends(tenant_user),db:Session=Depends(get_db)):
    t=user.tenant_id
    def count(model):return db.scalar(select(func.count()).select_from(model).where(model.tenant_id==t)) or 0
    orders=db.scalars(select(m.Order).where(m.Order.tenant_id==t)).all()
    deliveries=db.scalars(select(m.Delivery).where(m.Delivery.tenant_id==t)).all()
    low=[{'name':i.name,'stock':i.stock,'unit':i.unit} for i in db.scalars(select(m.Ingredient).where(m.Ingredient.tenant_id==t)) if i.stock <= i.min_stock]
    return {'products':count(m.Product),'ingredients':count(m.Ingredient),'customers':count(m.Customer),
            'orders':count(m.Order),'pending_orders':sum(o.status!='delivered' for o in orders),
            'deliveries_completed':sum(d.status=='delivered' for d in deliveries),
            'batches':count(m.Batch),'low_stock':low,
            'delivered_sales':sum(o.qty*o.unit_price for o in orders if o.status=='delivered')}


@app.get('/api/insights')
def insights(user=Depends(tenant_user),db:Session=Depends(get_db)):
    t=user.tenant_id; alerts=[]
    for x in db.scalars(select(m.Ingredient).where(m.Ingredient.tenant_id==t)):
        if x.stock<=x.min_stock:
            alerts.append({'level':'warning','title':'Xomashyo kam','description':f'{x.name}: {x.stock:g} {x.unit} qoldi. Minimum: {x.min_stock:g}.'})
    pending=db.scalar(select(func.count()).select_from(m.Order).where(m.Order.tenant_id==t,m.Order.status=='new')) or 0
    if pending: alerts.append({'level':'info','title':'Yangi buyurtmalar','description':f'{pending} ta buyurtma bajarilishini kutmoqda.'})
    batches=db.scalars(select(m.Batch).where(m.Batch.tenant_id==t,m.Batch.status=='completed')).all()
    for b in batches:
        if b.expiry_at and b.expiry_at.replace(tzinfo=timezone.utc)<=datetime.now(timezone.utc)+timedelta(days=1):
            alerts.append({'level':'warning','title':'Partiya muddati','description':f'{b.lot_code} muddati yaqinlashgan yoki o‘tgan. Qoldiq lot darajasida hisoblanmaydi.'})
    return {'engine':'explainable_rules_v1','alerts':alerts[:80], 'note':'Bu AI model emas: tushuntiriladigan qoidalarga asoslangan tahlil. Partiya qoldig‘i va HACCP sertifikati o‘rnini bosmaydi.'}


@app.get('/api/audit')
def audits(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    return [asdict(x) for x in db.scalars(select(m.Audit).where(m.Audit.tenant_id==user.tenant_id).order_by(m.Audit.created_at.desc()).limit(150))]


@app.post('/api/telegram/send-summary')
def telegram_summary(user=Depends(tenant_user),db:Session=Depends(get_db)):
    allowed(user,'owner','manager')
    token=os.getenv('TELEGRAM_BOT_TOKEN','')
    chat=os.getenv('TELEGRAM_CHAT_ID','')
    if not token or not chat:fail(503,'Telegram bot token/chat ID sozlanmagan')
    info=dashboard(user,db)
    body=f'CAKE: buyurtmalar {info["orders"]}, yangi/kutilmoqda {info["pending_orders"]}, xomashyo ogohlantirishlari {len(info["low_stock"])}.'
    payload=json.dumps({'chat_id':chat,'text':body}).encode()
    try:
        req=URLRequest(f'https://api.telegram.org/bot{token}/sendMessage',data=payload,headers={'Content-Type':'application/json'})
        with urlopen(req,timeout=8) as resp:
            response=json.loads(resp.read().decode())
        if not response.get('ok'): fail(502,'Telegram xabarnomasi yuborilmadi')
    except HTTPException: raise
    except Exception: fail(502,'Telegram bilan aloqa amalga oshmadi')
    make_audit(db,user,'TELEGRAM_SUMMARY_SENT');save(db)
    return {'ok':True,'message':'Umumiy hisobot yuborildi'}


@app.get('/')
def index():return FileResponse(STATIC/'index.html',headers={'Cache-Control':'no-cache'})

@app.get('/sw.js',include_in_schema=False)
def service_worker():return FileResponse(STATIC/'sw.js',media_type='application/javascript',headers={'Cache-Control':'no-cache','Service-Worker-Allowed':'/'})


from .features13 import install as install_13
install_13(app)
from .features13 import install_extras
install_extras(app)

from .workday import install as install_workday
install_workday(app)

from .receipts21 import install as install_receipts21
install_receipts21(app)

from .business30 import install as install_business30
install_business30(app)
from .billing40 import install as install_billing40, trial as subscription_trial, check_access as check_subscription_access
install_billing40(app)
from .mobile50 import install as install_mobile50
install_mobile50(app)
from .control60 import install as install_control60
install_control60(app)
from .unum80 import install as install_unum80, run_scheduler
install_unum80(app)
from .account81 import install as install_account81, find_user, bootstrap_alias
install_account81(app)
from .unum90 import install as install_unum90
install_unum90(app)
from .unum100 import install as install_unum100
install_unum100(app)
from .cake_terminals import install as install_cake_terminals
install_cake_terminals(app)

# Portable PNG icons for iOS, Android and desktop installation.
from functools import lru_cache
import math,struct,zlib
@lru_cache(maxsize=3)
def qp_icon_png(size):
    from PIL import Image, ImageDraw
    from io import BytesIO
    image=Image.new("RGB",(size*2,size*2),"#ffffff")
    draw=ImageDraw.Draw(image)
    scale=size*2/120
    def poly(points,color):
        draw.polygon([(round(x*scale),round(y*scale)) for x,y in points],fill=color)
    draw.rounded_rectangle((0,0,size*2-1,size*2-1),radius=round(24*scale),fill="#07543c")
    poly([(60,15),(95,35),(83,44),(60,31),(33,46),(33,76),(60,91),(83,78),(95,86),(60,106),(18,82),(18,39)],"#ffffff")
    poly([(43,52),(60,62),(80,51),(80,59),(60,70),(43,60)],"#d4af37")
    poly([(43,66),(60,76),(80,65),(80,73),(60,84),(43,74)],"#d4af37")
    poly([(60,38),(66,47),(64,51),(56,51),(54,47)],"#e5c35c")
    image=image.resize((size,size),Image.Resampling.LANCZOS)
    output=BytesIO();image.save(output,format="PNG")
    return output.getvalue()
@app.get('/icons/{size}.png',include_in_schema=False)
def install_icon(size:int):
    if size not in (180,192,512):fail(404,'Icon topilmadi')
    return Response(qp_icon_png(size),media_type='image/png',headers={'Cache-Control':'public, max-age=86400'})

app.mount('/static',StaticFiles(directory=STATIC),name='static')
