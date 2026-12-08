"""QANDOLAT PRO 1.4: additive production, inventory, partner and admin controls.
No automatic backup or CCTV stream claimed. All money fields in integer UZS.
"""
import hashlib, json, secrets, os
from datetime import date, datetime, timedelta, timezone
from fastapi import Depends, Header, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as m

STAGES=('planned','mixing','baking','decorating','packing','ready')


def install(app):
    from .main import tenant_user,required_user,allowed,own,fail,uid,asdict,save,make_audit,order_balance

    class StageIn(BaseModel):
        stage:str
        note:str=Field('',max_length=220)
    @app.post('/api/v14/batches/{batch_id}/stage')
    def change_stage(batch_id:str,p:StageIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','baker')
        if p.stage not in STAGES:fail(422,'Ishlab chiqarish bosqichi noto‘g‘ri')
        batch=own(db,m.Batch,batch_id,user.tenant_id,True)
        if batch.status=='completed' or p.stage=='ready':
            fail(409,'Tayyorlash faqat mavjud partiyani yakunlash endpointida tasdiqlanadi')
        rows=db.scalars(select(m.ProductionStage).where(m.ProductionStage.tenant_id==user.tenant_id,m.ProductionStage.batch_id==batch_id).order_by(m.ProductionStage.created_at,m.ProductionStage.id)).all()
        old=rows[-1].stage if rows else 'planned'
        if STAGES.index(p.stage)!=STAGES.index(old)+1:fail(409,'Bosqichlarni ketma-ket bajaring')
        row=m.ProductionStage(id=uid(),tenant_id=user.tenant_id,batch_id=batch_id,stage=p.stage,note=p.note,actor_id=user.id)
        db.add(row);make_audit(db,user,'PRODUCTION_STAGE',f'{batch_id}:{p.stage}');save(db)
        return asdict(row)
    @app.get('/api/v14/batches/{batch_id}/history')
    def stage_history(batch_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        own(db,m.Batch,batch_id,user.tenant_id)
        return [asdict(x) for x in db.scalars(select(m.ProductionStage).where(m.ProductionStage.tenant_id==user.tenant_id,m.ProductionStage.batch_id==batch_id).order_by(m.ProductionStage.created_at,m.ProductionStage.id))]

    @app.get('/api/v14/calendar')
    def calendar(start:date=Query(default_factory=date.today),days:int=Query(14,ge=1,le=62),user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','baker','warehouse','courier')
        end=start+timedelta(days=days)
        rows=db.scalars(select(m.Order).where(m.Order.tenant_id==user.tenant_id,m.Order.requested_for>=datetime.combine(start,datetime.min.time(),tzinfo=timezone.utc),m.Order.requested_for<datetime.combine(end,datetime.min.time(),tzinfo=timezone.utc)).order_by(m.Order.requested_for)).all()
        return {'start':start,'end':end,'items':[{**asdict(o),'total':o.qty*o.unit_price} for o in rows]}

    @app.get('/api/v14/lots')
    def lots(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','baker','warehouse')
        rows=db.scalars(select(m.Batch).where(m.Batch.tenant_id==user.tenant_id).order_by(m.Batch.created_at.desc()).limit(250)).all()
        holds=db.scalars(select(m.LotHold).where(m.LotHold.tenant_id==user.tenant_id,m.LotHold.active==True)).all()
        h={x.batch_id for x in holds}
        today=datetime.now(timezone.utc)
        return [{'batch':asdict(x),'held':x.id in h,'expired':bool(x.expiry_at and x.expiry_at.replace(tzinfo=timezone.utc)<today)} for x in rows]
    class HoldIn(BaseModel):reason:str=Field(min_length=5,max_length=220)
    @app.post('/api/v14/lots/{batch_id}/hold')
    def lot_hold(batch_id:str,p:HoldIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager')
        own(db,m.Batch,batch_id,user.tenant_id)
        old=db.scalar(select(m.LotHold).where(m.LotHold.tenant_id==user.tenant_id,m.LotHold.batch_id==batch_id,m.LotHold.active==True))
        if old:fail(409,'Partiya oldin karantinga olingan')
        obj=m.LotHold(id=uid(),tenant_id=user.tenant_id,batch_id=batch_id,reason=p.reason,actor_id=user.id)
        db.add(obj);make_audit(db,user,'LOT_HOLD',batch_id);save(db);return asdict(obj)
    @app.post('/api/v14/lots/{batch_id}/release')
    def lot_release(batch_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner')
        own(db,m.Batch,batch_id,user.tenant_id)
        h=db.scalar(select(m.LotHold).where(m.LotHold.tenant_id==user.tenant_id,m.LotHold.batch_id==batch_id,m.LotHold.active==True))
        if not h:fail(404,'Faol karantin topilmadi')
        h.active=False;make_audit(db,user,'LOT_RELEASE',batch_id);save(db);return {'ok':True}

    @app.post('/api/v14/recipes/{product_id}/snapshot')
    def snapshot(product_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager')
        own(db,m.Product,product_id,user.tenant_id)
        lines=db.scalars(select(m.RecipeLine).where(m.RecipeLine.tenant_id==user.tenant_id,m.RecipeLine.product_id==product_id).order_by(m.RecipeLine.ingredient_id)).all()
        if not lines:fail(409,'Retsept bo‘sh')
        versions=db.scalars(select(m.RecipeVersion).where(m.RecipeVersion.tenant_id==user.tenant_id,m.RecipeVersion.product_id==product_id).order_by(m.RecipeVersion.version)).all()
        v=(versions[-1].version+1) if versions else 1
        row=m.RecipeVersion(id=uid(),tenant_id=user.tenant_id,product_id=product_id,version=v,snapshot=json.dumps([{'ingredient_id':x.ingredient_id,'qty':x.qty_per_product} for x in lines]),actor_id=user.id)
        db.add(row);make_audit(db,user,'RECIPE_VERSION',f'{product_id}:v{v}');save(db)
        return asdict(row)
    @app.get('/api/v14/recipes/{product_id}/versions')
    def versions(product_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        own(db,m.Product,product_id,user.tenant_id)
        return [asdict(x) for x in db.scalars(select(m.RecipeVersion).where(m.RecipeVersion.tenant_id==user.tenant_id,m.RecipeVersion.product_id==product_id).order_by(m.RecipeVersion.version.desc()))]

    class CountIn(BaseModel):ingredient_id:str;counted:float=Field(ge=0,le=1e9);reason:str=Field(min_length=3,max_length=220)
    @app.post('/api/v14/inventory/counts')
    def count_create(p:CountIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','warehouse')
        ingredient=own(db,m.Ingredient,p.ingredient_id,user.tenant_id,True)
        old=db.scalar(select(m.InventoryCount).where(m.InventoryCount.tenant_id==user.tenant_id,m.InventoryCount.ingredient_id==p.ingredient_id,m.InventoryCount.status=='pending'))
        if old:fail(409,'Bu xomashyo bo‘yicha ochiq inventarizatsiya mavjud')
        c=m.InventoryCount(id=uid(),tenant_id=user.tenant_id,ingredient_id=ingredient.id,expected=ingredient.stock,counted=p.counted,reason=p.reason,actor_id=user.id)
        db.add(c);make_audit(db,user,'INVENTORY_COUNT_CREATED',c.id);save(db);return asdict(c)
    @app.get('/api/v14/inventory/counts')
    def count_list(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','warehouse')
        return [asdict(x) for x in db.scalars(select(m.InventoryCount).where(m.InventoryCount.tenant_id==user.tenant_id).order_by(m.InventoryCount.created_at.desc()).limit(200))]
    @app.post('/api/v14/inventory/counts/{count_id}/approve')
    def count_approve(count_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner')
        c=own(db,m.InventoryCount,count_id,user.tenant_id,True)
        if c.status!='pending':fail(409,'Inventarizatsiya yakunlangan')
        ingredient=own(db,m.Ingredient,c.ingredient_id,user.tenant_id,True)
        if abs(ingredient.stock-c.expected)>.00001:fail(409,'Ombor qoldig‘i o‘zgargan, qayta sanang')
        delta=round(c.counted-c.expected,4)
        ingredient.stock=round(ingredient.stock+delta,4)
        c.status='approved';c.approved_by=user.id
        db.add(m.StockMovement(id=uid(),tenant_id=user.tenant_id,kind='ingredient',item_id=ingredient.id,delta=delta,reason='inventory14:'+c.id,actor_id=user.id))
        make_audit(db,user,'INVENTORY_APPROVED',f'{c.id}:{delta}');save(db)
        return {'ok':True,'delta':delta}

    class PackagingIn(BaseModel):product_id:str;label:str=Field(min_length=2,max_length=100);cost_per_unit:int=Field(ge=0,le=10000000)
    @app.post('/api/v14/packaging')
    def packaging(p:PackagingIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager')
        own(db,m.Product,p.product_id,user.tenant_id)
        x=m.PackagingCost(id=uid(),tenant_id=user.tenant_id,product_id=p.product_id,label=p.label,cost_per_unit=p.cost_per_unit)
        db.add(x);make_audit(db,user,'PACKAGING_COST',x.id);save(db);return asdict(x)
    @app.get('/api/v14/packaging')
    def packaging_list(user=Depends(tenant_user),db:Session=Depends(get_db)):
        return [asdict(x) for x in db.scalars(select(m.PackagingCost).where(m.PackagingCost.tenant_id==user.tenant_id).limit(300))]

    class HygieneIn(BaseModel):area:str=Field(min_length=2,max_length=120);check_type:str=Field(pattern='^(cleaning|temperature|safety|other)$');result:str=Field(pattern='^(passed|failed|needs_review)$');note:str=Field('',max_length=240)
    @app.post('/api/v14/hygiene')
    def hygiene_create(p:HygieneIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','baker')
        x=m.HygieneLog(id=uid(),tenant_id=user.tenant_id,actor_id=user.id,**p.model_dump())
        db.add(x);make_audit(db,user,'HYGIENE_CHECK',x.id);save(db);return asdict(x)
    @app.get('/api/v14/hygiene')
    def hygiene_list(user=Depends(tenant_user),db:Session=Depends(get_db)):
        return [asdict(x) for x in db.scalars(select(m.HygieneLog).where(m.HygieneLog.tenant_id==user.tenant_id).order_by(m.HygieneLog.created_at.desc()).limit(200))]

    # Shop tokens are issued exclusively to the bakery owner and are not shown again.
    @app.post('/api/v14/shop-portal/grants/{customer_id}')
    def shop_grant(customer_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner')
        customer=own(db,m.Customer,customer_id,user.tenant_id)
        if customer.customer_type not in ('shop','restaurant'):fail(422,'Faqat hamkor do‘kon uchun')
        for grant in db.scalars(select(m.PortalGrant).where(m.PortalGrant.tenant_id==user.tenant_id,m.PortalGrant.customer_id==customer_id,m.PortalGrant.active==True).with_for_update()):grant.active=False
        token=secrets.token_urlsafe(36)
        row=m.PortalGrant(id=uid(),tenant_id=user.tenant_id,customer_id=customer.id,token_hash=hashlib.sha256(token.encode()).hexdigest())
        db.add(row);make_audit(db,user,'SHOP_ACCESS_ROTATED',customer_id);save(db)
        return {'token':token,'customer_id':customer_id,'notice':'Tokenni hamkorga xavfsiz kanalda bering; qayta ko‘rsatilmaydi.'}
    def shop_access(token:str,db):
        if len(token)>180 or len(token)<32:fail(401,'Token noto‘g‘ri')
        row=db.scalar(select(m.PortalGrant).where(m.PortalGrant.token_hash==hashlib.sha256(token.encode()).hexdigest(),m.PortalGrant.active==True))
        if not row:fail(401,'Hamkor ruxsati yo‘q')
        tenant=db.get(m.Tenant,row.tenant_id)
        if not tenant or not tenant.active:fail(403,'Sex faol emas')
        return row
    @app.get('/api/v14/shop-portal/me')
    def shop_me(x_shop_token:str=Header(default='',alias='X-Shop-Token'),db:Session=Depends(get_db)):
        grant=shop_access(x_shop_token,db)
        c=own(db,m.Customer,grant.customer_id,grant.tenant_id)
        orders=db.scalars(select(m.Order).where(m.Order.tenant_id==grant.tenant_id,m.Order.customer_id==c.id).order_by(m.Order.created_at.desc()).limit(150)).all()
        dispatches=db.scalars(select(m.ShopDispatch).where(m.ShopDispatch.tenant_id==grant.tenant_id,m.ShopDispatch.customer_id==c.id).limit(150)).all()
        return {'shop':{'name':c.name},'orders':[{'id':x.id,'qty':x.qty,'status':x.status,**order_balance(db,x)} for x in orders],
                'dispatches':[{'id':x.id,'qty':x.qty,'sold_qty':x.sold_qty,'returned_qty':x.returned_qty,'debt':x.sold_qty*x.unit_price-x.paid} for x in dispatches]}

    @app.get('/api/v14/driver/tasks')
    def driver_tasks(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'courier','owner','manager')
        q=select(m.ShopDispatch).where(m.ShopDispatch.tenant_id==user.tenant_id)
        if user.role=='courier':q=q.where(m.ShopDispatch.driver_id==user.id)
        rows=db.scalars(q.order_by(m.ShopDispatch.created_at.desc()).limit(200)).all()
        return [{'id':x.id,'qty':x.qty,'sold_qty':x.sold_qty,'returned_qty':x.returned_qty,'paid':x.paid,'driver_id':x.driver_id} for x in rows]
    class DriverNote(BaseModel):note:str=Field(min_length=3,max_length=220)
    @app.post('/api/v14/driver/tasks/{dispatch_id}/ack')
    def driver_ack(dispatch_id:str,p:DriverNote,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'courier','owner','manager')
        d=own(db,m.ShopDispatch,dispatch_id,user.tenant_id)
        if user.role=='courier' and d.driver_id!=user.id:fail(403,'Ushbu yetkazma sizga biriktirilmagan')
        x=m.DriverEvent(id=uid(),tenant_id=user.tenant_id,dispatch_id=dispatch_id,courier_id=user.id,kind='acknowledged',note=p.note)
        db.add(x);make_audit(db,user,'DRIVER_ACK',dispatch_id);save(db);return asdict(x)

    @app.get('/api/v14/admin/overview')
    def admin_overview(user=Depends(required_user),db:Session=Depends(get_db)):
        allowed(user,'superadmin')
        tenants=db.scalars(select(m.Tenant).order_by(m.Tenant.created_at.desc())).all()
        return {'tenants':[{'id':x.id,'name':x.name,'active':x.active} for x in tenants],
                'tenant_count':len(tenants),'backups_verified':db.scalar(select(func.count(m.BackupVerification.id)).where(m.BackupVerification.restored_to_test==True,m.BackupVerification.result=='ok')) or 0,
                'notice':'Bu ekran do‘kon ichidagi savdo yoki qarz ma’lumotlarini ochmaydi.'}
    @app.get('/api/v14/admin/backups')
    def backup_status(user=Depends(required_user),db:Session=Depends(get_db)):
        allowed(user,'superadmin')
        checks=db.scalars(select(m.BackupVerification).order_by(m.BackupVerification.timestamp.desc()).limit(20)).all()
        return {'checks':[asdict(x) for x in checks],'automatic_scheduler_configured':False,'restore_verified':any(x.result=='ok' and x.restored_to_test for x in checks),'notice':'Postgres backup/restore alohida server vazifasi; bu API avtomatik backup ishga tushirmaydi.'}


def validate_shop_token(db, token):
    """Shared partner authentication for 1.5; grants remain hashed, revocable."""
    from .main import fail
    if not 32<=len(token)<=180:fail(401,'Token noto‘g‘ri')
    grant=db.scalar(select(m.PortalGrant).where(m.PortalGrant.token_hash==hashlib.sha256(token.encode()).hexdigest(),m.PortalGrant.active.is_(True)))
    if not grant:fail(401,'Hamkor ruxsati yo‘q')
    tenant=db.get(m.Tenant,grant.tenant_id)
    if not tenant or not tenant.active:fail(403,'Sex faol emas')
    return grant
