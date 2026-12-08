"""QANDOLAT PRO 1.5: additive tenant-safe smart factory and SaaS APIs.

Safety: quarantine is a conservative product-wide hold while finished inventory
is not tracked by batch; no automated production release or claim of certified
food-safety validation. Money remains integer UZS. Backup process external.
"""
import hashlib
from datetime import date, datetime, timedelta, timezone
from fastapi import Depends, Header, Query
from pydantic import BaseModel, Field
from sqlalchemy import select,func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as m


def sale_allowed(db,tenant_id,product_id):
    """Conservatively block whole SKU when any finished lot is on hold or expired.
    Requires future lot-attribution to release good units independently.
    """
    from .main import fail
    active=db.scalar(select(m.Batch.id).join(m.LotHold,m.LotHold.batch_id==m.Batch.id).where(
        m.Batch.tenant_id==tenant_id,m.Batch.product_id==product_id,
        m.Batch.status=='completed',m.LotHold.tenant_id==tenant_id,m.LotHold.active.is_(True)).limit(1))
    if active:fail(409,'Mahsulotning kamida bitta partiyasi karantinda; sifat nazorati talab qilinadi')
    # Without per-lot allocations, any expired finished lot still in stock means
    # we cannot safely claim the pooled stock contains only unexpired goods.
    product=db.scalar(select(m.Product).where(m.Product.tenant_id==tenant_id,m.Product.id==product_id))
    if product and product.stock>0:
        expired=db.scalar(select(m.Batch.id).where(m.Batch.tenant_id==tenant_id,m.Batch.product_id==product_id,
            m.Batch.status=='completed',m.Batch.expiry_at < datetime.now(timezone.utc)).limit(1))
        if expired:fail(409,'Mahsulot uchun muddati tugagan partiya mavjud: omborni tekshiring')


def install(app):
    from .main import tenant_user,required_user,allowed,own,save,asdict,make_audit,fail,uid,order_balance

    @app.get('/api/v15/manufacturing/board')
    def board(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','baker','warehouse')
        batch=db.scalars(select(m.Batch).where(m.Batch.tenant_id==user.tenant_id).order_by(m.Batch.created_at.desc()).limit(250)).all()
        stages=db.scalars(select(m.ProductionStage).where(m.ProductionStage.tenant_id==user.tenant_id).order_by(m.ProductionStage.created_at,m.ProductionStage.id)).all()
        bybatch={}
        for stage in stages:bybatch[stage.batch_id]=stage.stage
        tasks=db.scalars(select(m.ManufacturingTask).where(m.ManufacturingTask.tenant_id==user.tenant_id).order_by(m.ManufacturingTask.created_at.desc()).limit(300)).all()
        return {'batches':[{**asdict(x),'stage':'ready' if x.status=='completed' else bybatch.get(x.id,'planned')} for x in batch], 'tasks':[asdict(t) for t in tasks]}

    class TaskIn(BaseModel):
        batch_id:str;assignee_id:str|None=None;note:str=Field('',max_length=240);due_at:datetime|None=None
    @app.post('/api/v15/manufacturing/tasks')
    def task_add(p:TaskIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager')
        own(db,m.Batch,p.batch_id,user.tenant_id)
        if p.assignee_id:
            worker=own(db,m.User,p.assignee_id,user.tenant_id)
            if worker.role not in ('baker','manager','owner'):fail(422,'Faqat ishlab chiqarish xodimi')
        t=m.ManufacturingTask(id=uid(),tenant_id=user.tenant_id,**p.model_dump())
        db.add(t);make_audit(db,user,'MANUFACTURING_TASK_CREATED',t.id);save(db);return asdict(t)
    @app.post('/api/v15/manufacturing/tasks/{task_id}/finish')
    def task_finish(task_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','baker')
        t=own(db,m.ManufacturingTask,task_id,user.tenant_id,True)
        if t.status!='open':fail(409,'Vazifa allaqachon yakunlangan')
        if user.role=='baker' and t.assignee_id!=user.id:fail(403,'Vazifa sizga biriktirilmagan')
        t.status='done';make_audit(db,user,'MANUFACTURING_TASK_DONE',t.id);save(db);return asdict(t)

    class CakeIn(BaseModel):
        customer_id:str;product_id:str;qty:int=Field(gt=0,le=1000)
        requested_for:datetime;cake_weight_kg:float=Field(gt=0,le=100)
        design_note:str=Field('',max_length=500);inscription:str=Field('',max_length=120)
        design_reference:str=Field('',max_length=300)
    @app.post('/api/v15/cakes')
    def new_cake(p:CakeIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','cashier')
        own(db,m.Customer,p.customer_id,user.tenant_id)
        product=own(db,m.Product,p.product_id,user.tenant_id)
        if p.requested_for.replace(tzinfo=timezone.utc) < datetime.now(timezone.utc)-timedelta(days=1):fail(422,'Sana o‘tib ketgan')
        order=m.Order(id=uid(),tenant_id=user.tenant_id,customer_id=p.customer_id,product_id=p.product_id,qty=p.qty,unit_price=product.price,requested_for=p.requested_for)
        studio=m.CakeStudioOrder(id=uid(),tenant_id=user.tenant_id,order_id=order.id,cake_weight_kg=p.cake_weight_kg,design_note=p.design_note,inscription=p.inscription,design_reference=p.design_reference)
        db.add(order);db.flush();db.add(studio);make_audit(db,user,'CAKE_STUDIO_ORDER',order.id);save(db)
        return {'order':asdict(order),'studio':asdict(studio)}
    @app.get('/api/v15/cakes')
    def cakes(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','baker','cashier')
        rows=db.scalars(select(m.CakeStudioOrder).where(m.CakeStudioOrder.tenant_id==user.tenant_id).order_by(m.CakeStudioOrder.created_at.desc()).limit(150)).all()
        return [asdict(x) for x in rows]

    @app.get('/api/v15/ingredients/forecast')
    def forecast(days:int=Query(7,ge=1,le=60),user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','baker','warehouse')
        end=datetime.now(timezone.utc)+timedelta(days=days)
        orders=db.scalars(select(m.Order).where(m.Order.tenant_id==user.tenant_id,m.Order.requested_for.is_not(None),m.Order.requested_for<=end,m.Order.status.in_(['new','ready']))).all()
        plans=db.scalars(select(m.Batch).where(m.Batch.tenant_id==user.tenant_id,m.Batch.status=='planned')).all()
        needed={}
        for oid,qty in ([(o.product_id,o.qty) for o in orders]+[(b.product_id,b.qty) for b in plans]):
            for line in db.scalars(select(m.RecipeLine).where(m.RecipeLine.tenant_id==user.tenant_id,m.RecipeLine.product_id==oid)):
                needed[line.ingredient_id]=needed.get(line.ingredient_id,0)+qty*line.qty_per_product
        items=db.scalars(select(m.Ingredient).where(m.Ingredient.tenant_id==user.tenant_id)).all()
        return {'days':days,'is_estimate':True,'warning':'Bu taxmin: buyurtma va rejalashtirilgan partiyalar bir mahsulot uchun takror sanalishi mumkin.',
                'ingredients':[{'id':x.id,'name':x.name,'unit':x.unit,'on_hand':x.stock,'needed':round(needed.get(x.id,0),4),'shortage':round(max(0,needed.get(x.id,0)-x.stock),4)} for x in items]}

    class PartnerIn(BaseModel):
        product_id:str;qty:int=Field(gt=0,le=100000);requested_for:datetime|None=None;note:str=Field('',max_length=240)
    @app.post('/api/v15/partner/requests')
    def partner_request(p:PartnerIn,x_shop_token:str=Header(default='',alias='X-Shop-Token'),db:Session=Depends(get_db)):
        from .features14 import validate_shop_token
        grant=validate_shop_token(db,x_shop_token)
        product=own(db,m.Product,p.product_id,grant.tenant_id)
        req=m.PartnerOrderRequest(id=uid(),tenant_id=grant.tenant_id,customer_id=grant.customer_id,product_id=product.id,qty=p.qty,requested_for=p.requested_for,note=p.note)
        db.add(req);save(db);return {'ok':True,'request_id':req.id,'status':'pending'}
    @app.get('/api/v15/partner/requests')
    def partner_requests(x_shop_token:str=Header(default='',alias='X-Shop-Token'),db:Session=Depends(get_db)):
        from .features14 import validate_shop_token
        grant=validate_shop_token(db,x_shop_token)
        rows=db.scalars(select(m.PartnerOrderRequest).where(m.PartnerOrderRequest.tenant_id==grant.tenant_id,m.PartnerOrderRequest.customer_id==grant.customer_id).order_by(m.PartnerOrderRequest.created_at.desc()).limit(100)).all()
        return [asdict(r) for r in rows]
    @app.get('/api/v15/partner/catalog')
    def partner_catalog(x_shop_token:str=Header(default='',alias='X-Shop-Token'),db:Session=Depends(get_db)):
        from .features14 import validate_shop_token
        grant=validate_shop_token(db,x_shop_token)
        rows=db.scalars(select(m.Product).where(m.Product.tenant_id==grant.tenant_id)).all()
        return [{'id':x.id,'name':x.name,'price':x.price} for x in rows]
    @app.get('/api/v15/partner/inbox')
    def partner_inbox(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager')
        rows=db.scalars(select(m.PartnerOrderRequest).where(m.PartnerOrderRequest.tenant_id==user.tenant_id).order_by(m.PartnerOrderRequest.created_at.desc()).limit(150)).all()
        return [asdict(x) for x in rows]
    @app.post('/api/v15/partner/requests/{request_id}/approve')
    def approve_partner(request_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager')
        req=own(db,m.PartnerOrderRequest,request_id,user.tenant_id,True)
        if req.status!='pending':fail(409,'So‘rov allaqachon ko‘rib chiqilgan')
        prod=own(db,m.Product,req.product_id,user.tenant_id)
        order=m.Order(id=uid(),tenant_id=user.tenant_id,customer_id=req.customer_id,product_id=req.product_id,qty=req.qty,unit_price=prod.price,requested_for=req.requested_for)
        req.status='approved';req.order_id=order.id
        db.add(order);make_audit(db,user,'PARTNER_REQUEST_APPROVED',req.id);save(db)
        return {'ok':True,'order_id':order.id}

    class RouteIn(BaseModel):
        dispatch_id:str;sequence:int=Field(ge=1,le=1000);note:str=Field('',max_length=240)
    @app.post('/api/v15/drivers/routes')
    def create_route(p:RouteIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager')
        disp=own(db,m.ShopDispatch,p.dispatch_id,user.tenant_id)
        if not disp.driver_id:fail(409,'Tarqatmaga haydovchi biriktirilmagan')
        r=m.DriverRoute(id=uid(),tenant_id=user.tenant_id,driver_id=disp.driver_id,**p.model_dump())
        db.add(r);make_audit(db,user,'DRIVER_ROUTE_CREATED',r.id);save(db);return asdict(r)
    @app.get('/api/v15/drivers/routes')
    def driver_routes(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','courier')
        q=select(m.DriverRoute).where(m.DriverRoute.tenant_id==user.tenant_id)
        if user.role=='courier':q=q.where(m.DriverRoute.driver_id==user.id)
        rows=db.scalars(q.order_by(m.DriverRoute.sequence).limit(200)).all()
        return [asdict(x) for x in rows]
    @app.get('/api/v15/drivers/settlement')
    def driver_settlement(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','courier')
        q=select(m.ShopDispatch).where(m.ShopDispatch.tenant_id==user.tenant_id)
        if user.role=='courier':q=q.where(m.ShopDispatch.driver_id==user.id)
        ds=db.scalars(q).all()
        return {'dispatches':len(ds),'delivered_qty':sum(d.qty for d in ds), 'sold_qty':sum(d.sold_qty for d in ds),
                'returned_qty':sum(d.returned_qty for d in ds),'cash_collected':sum(d.paid for d in ds),
                'outstanding':sum(max(0,d.sold_qty*d.unit_price-d.paid) for d in ds),'note':'Bu haydovchi zimmasidagi pulni tasdiqlash emas, operatsiyalar jamlanmasi.'}

    class GateIn(BaseModel):result:str=Field(pattern='^(passed|failed)$');reason:str=Field('',max_length=240)
    @app.post('/api/v15/quality/gates/{batch_id}')
    def gate(batch_id:str,p:GateIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager')
        batch=own(db,m.Batch,batch_id,user.tenant_id,True)
        if batch.status!='completed':fail(409,'Partiya tayyor bo‘lishi kerak')
        row=m.QualityGate(id=uid(),tenant_id=user.tenant_id,batch_id=batch.id,result=p.result,reason=p.reason,actor_id=user.id)
        db.add(row)
        active=db.scalar(select(m.LotHold).where(m.LotHold.tenant_id==user.tenant_id,m.LotHold.batch_id==batch_id,m.LotHold.active.is_(True)).with_for_update())
        if p.result=='failed' and not active:
            db.add(m.LotHold(id=uid(),tenant_id=user.tenant_id,batch_id=batch.id,reason=p.reason or 'Sifat tekshiruvidan o‘tmadi',actor_id=user.id))
        if p.result=='passed' and active:
            active.active=False
        make_audit(db,user,'QUALITY_GATE_'+p.result.upper(),batch.id);save(db);return asdict(row)
    @app.get('/api/v15/quality/gates')
    def quality_gates(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','baker')
        rows=db.scalars(select(m.QualityGate).where(m.QualityGate.tenant_id==user.tenant_id).order_by(m.QualityGate.created_at.desc()).limit(200)).all()
        return [asdict(x) for x in rows]

    @app.get('/api/v15/products/profitability')
    def profitability(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','accountant')
        products=db.scalars(select(m.Product).where(m.Product.tenant_id==user.tenant_id)).all()
        result=[]
        for p in products:
            recipe=db.scalars(select(m.RecipeLine).where(m.RecipeLine.tenant_id==user.tenant_id,m.RecipeLine.product_id==p.id)).all()
            ingredient_cost=0
            for x in recipe:
                ing=own(db,m.Ingredient,x.ingredient_id,user.tenant_id)
                ingredient_cost+=round(x.qty_per_product*ing.cost_per_unit)
            pack=db.scalar(select(func.coalesce(func.sum(m.PackagingCost.cost_per_unit),0)).where(m.PackagingCost.tenant_id==user.tenant_id,m.PackagingCost.product_id==p.id)) or 0
            cost=ingredient_cost+int(pack)
            result.append({'id':p.id,'name':p.name,'price':p.price,'ingredient_cost':ingredient_cost,'packaging_cost':int(pack),'estimated_unit_margin':p.price-cost,'margin_percent':round(100*(p.price-cost)/p.price,1) if p.price else None})
        return {'items':result,'warning':'Bu taxmin: mehnat, energiya, transport, soliq va isrof avtomatik taqsimlanmagan.'}

    @app.get('/api/v15/admin/backup-guard')
    def backup_guard(user=Depends(required_user),db:Session=Depends(get_db)):
        allowed(user,'superadmin')
        checks=db.scalars(select(m.BackupVerification).order_by(m.BackupVerification.timestamp.desc()).limit(20)).all()
        last=checks[0] if checks else None
        last_restore=next((x for x in checks if x.restored_to_test and x.result=='ok'),None)
        age_hours=None
        if last:
            age_hours=round((datetime.now(timezone.utc)-last.timestamp.replace(tzinfo=timezone.utc)).total_seconds()/3600,2)
        return {'archive_checks':[asdict(x) for x in checks],'last_check_hours_ago':age_hours,
                'has_recent_backup_check':bool(last and age_hours<=25 and last.result in ('ok','archive_ok')),
                'restore_test_verified':bool(last_restore),
                'scheduler_configured':False,
                'note':'Backup cron va persistent tashqi saqlash bu API ichida sozlanmaydi. Alohida deployment talab etiladi.'}

    class PlanIn(BaseModel):
        code:str=Field(pattern='^[A-Z][A-Z0-9_-]{2,30}$');monthly_price:int=Field(ge=0);max_users:int=Field(ge=1,le=100000)
    @app.post('/api/v15/admin/plans')
    def plan(p:PlanIn,user=Depends(required_user),db:Session=Depends(get_db)):
        allowed(user,'superadmin')
        v=m.BillingPlan(id=uid(),**p.model_dump());db.add(v);make_audit(db,user,'BILLING_PLAN_CREATED',p.code);save(db);return asdict(v)
    @app.get('/api/v15/admin/plans')
    def plans(user=Depends(required_user),db:Session=Depends(get_db)):
        allowed(user,'superadmin')
        return [asdict(p) for p in db.scalars(select(m.BillingPlan))]
    class SubscriptionIn(BaseModel):
        tenant_id:str;plan_id:str;expires_on:date;status:str=Field(pattern='^(trial|active|paused|expired)$')
    @app.post('/api/v15/admin/subscriptions')
    def subscription(p:SubscriptionIn,user=Depends(required_user),db:Session=Depends(get_db)):
        allowed(user,'superadmin')
        if not db.get(m.Tenant,p.tenant_id):fail(404,'Sex topilmadi')
        if not db.get(m.BillingPlan,p.plan_id):fail(404,'Tarif topilmadi')
        row=db.scalar(select(m.TenantSubscription).where(m.TenantSubscription.tenant_id==p.tenant_id).with_for_update())
        if not row:
            row=m.TenantSubscription(id=uid(),tenant_id=p.tenant_id,plan_id=p.plan_id,expires_on=p.expires_on.isoformat(),status=p.status);db.add(row)
        else:
            row.plan_id=p.plan_id;row.expires_on=p.expires_on.isoformat();row.status=p.status
        make_audit(db,user,'SUBSCRIPTION_CHANGED',p.tenant_id);save(db)
        return asdict(row)
    @app.get('/api/v15/admin/subscriptions')
    def subscriptions(user=Depends(required_user),db:Session=Depends(get_db)):
        allowed(user,'superadmin')
        return [asdict(x) for x in db.scalars(select(m.TenantSubscription))]
