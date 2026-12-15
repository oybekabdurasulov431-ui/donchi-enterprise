"""UNUM 1.3: tenant-scoped operational controls and reporting.
All amounts integer UZS. Dispatch is separate from ordinary orders to prevent
stock or debt being counted twice. Not certified accounting or fiscal receipts.
"""
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from io import BytesIO
import csv, io, os, json
from urllib.request import Request as URLRequest, urlopen
from fastapi import Depends, Query, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as m



def record_cash_movement(db, user, amount:int, source:str, source_id:str):
    """Record cash in the currently open shift, if any (no retroactive importing)."""
    shift=db.scalar(select(m.CashShift).where(m.CashShift.tenant_id==user.tenant_id,m.CashShift.cashier_id==user.id,m.CashShift.closed_at.is_(None)).with_for_update())
    if shift:
        from .main import uid
        db.add(m.ShiftCashEvent(id=uid(),tenant_id=user.tenant_id,shift_id=shift.id,
                                amount=amount,source=source,source_id=source_id,actor_id=user.id))


def install(app):
    from .main import tenant_user, allowed, own, save, asdict, make_audit, fail, uid, order_balance

    def records(db, typ, tid, limit=300):
        return db.scalars(select(typ).where(typ.tenant_id==tid).limit(limit)).all()
    def current_shift(db,user,lock=False):
        q=select(m.CashShift).where(m.CashShift.tenant_id==user.tenant_id,m.CashShift.cashier_id==user.id,m.CashShift.closed_at.is_(None))
        if lock:q=q.with_for_update()
        return db.scalar(q)
    def cash_event(db,user,amount,source,source_id=''):
        shift=current_shift(db,user,True)
        if shift:
            db.add(m.ShiftCashEvent(id=uid(),tenant_id=user.tenant_id,shift_id=shift.id,amount=amount,source=source,source_id=source_id,actor_id=user.id))
    def dispatch_summary(x):
        return {**asdict(x),'unsold_qty':x.qty-x.sold_qty-x.returned_qty,'debt':x.sold_qty*x.unit_price-x.paid}

    class DispatchIn(BaseModel):
        customer_id:str; product_id:str; driver_id:str|None=None
        qty:int=Field(gt=0,le=100000);unit_price:int=Field(ge=0,le=100000000)
        due_on:date|None=None
        settlement:str=Field(default='consignment',pattern='^(consignment|sale)$')
        cash:int=Field(default=0,ge=0,le=2147483647)
        card:int=Field(default=0,ge=0,le=2147483647)
    @app.post('/api/v13/dispatches')
    def create_dispatch(p:DispatchIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','warehouse')
        c=own(db,m.Customer,p.customer_id,user.tenant_id)
        if c.customer_type not in ('shop','restaurant'):fail(422,'Tarqatish uchun do‘kon yoki restoran mijozini tanlang')
        prod=own(db,m.Product,p.product_id,user.tenant_id,True)
        if p.driver_id:
            driver=own(db,m.User,p.driver_id,user.tenant_id)
            if driver.role not in ('courier','manager','owner'):fail(422,'Haydovchi rolini tanlang')
        if prod.stock+0.00001<p.qty:fail(409,'Tayyor mahsulot yetarli emas')
        total=p.qty*p.unit_price
        if total>2147483647:fail(422,'Tarqatish summasi juda katta')
        if p.settlement=='sale':
            allowed(user,'owner','manager')
            if p.cash+p.card>total:fail(422,'To‘lov jami summadan oshdi')
        elif p.cash or p.card:fail(422,'Realizatsiyada avval sotilgan miqdorni qayd eting')
        prod.stock-=p.qty
        obj=m.ShopDispatch(id=uid(),tenant_id=user.tenant_id,customer_id=p.customer_id,product_id=p.product_id,driver_id=p.driver_id,qty=p.qty,unit_price=p.unit_price,due_on=p.due_on.isoformat() if p.due_on else None)
        db.add(obj)
        db.add(m.StockMovement(id=uid(),tenant_id=user.tenant_id,kind='product',item_id=p.product_id,delta=-p.qty,reason='dispatch:'+obj.id,actor_id=user.id))
        if p.settlement=='sale':
            obj.sold_qty=p.qty;obj.paid=p.cash+p.card
            db.flush()
            sold=m.DispatchEvent(id=uid(),tenant_id=user.tenant_id,dispatch_id=obj.id,kind='sold',qty=p.qty,amount=total,note='Do‘konga bevosita savdo')
            db.add(sold)
            from .smart130 import snapshot_cost
            snapshot_cost(db,user.tenant_id,sold.id,'dispatch',obj.product_id,p.qty)
            if obj.paid:
                event=m.DispatchEvent(id=uid(),tenant_id=user.tenant_id,dispatch_id=obj.id,kind='paid',qty=0,amount=obj.paid,note='Aralash to‘lov')
                db.add(event);db.flush()
                db.add(m.DispatchPaymentSplit(event_id=event.id,tenant_id=user.tenant_id,cash=p.cash,card=p.card))
                if p.cash:cash_event(db,user,p.cash,'dispatch_payment',obj.id)
        make_audit(db,user,'DISPATCH_CREATED',obj.id);save(db)
        return dispatch_summary(obj)
    @app.get('/api/v13/dispatches')
    def dispatches(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','warehouse','cashier','courier','accountant')
        q=select(m.ShopDispatch).where(m.ShopDispatch.tenant_id==user.tenant_id)
        if user.role=='courier':q=q.where(m.ShopDispatch.driver_id==user.id)
        return [dispatch_summary(x) for x in db.scalars(q.order_by(m.ShopDispatch.created_at.desc()).limit(300))]
    class DispatchUpdate(BaseModel):
        kind:str=Field(pattern='^(sold|return|paid)$')
        qty:int=Field(default=0,ge=0);amount:int=Field(default=0,ge=0);note:str=Field(default='',max_length=200)
        cash:int|None=Field(default=None,ge=0,le=2147483647);card:int|None=Field(default=None,ge=0,le=2147483647)
    @app.post('/api/v13/dispatches/{dispatch_id}/events')
    def dispatch_event(dispatch_id:str,p:DispatchUpdate,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','cashier','courier')
        x=own(db,m.ShopDispatch,dispatch_id,user.tenant_id,True)
        if user.role=='courier' and x.driver_id!=user.id:fail(403,'Boshqa haydovchining tarqatishi')
        if p.kind!='paid' and (p.cash or p.card):fail(422,'To‘lovni alohida qayd eting')
        cash=p.amount if p.cash is None and p.card is None else (p.cash or 0)
        card=p.card or 0
        if p.kind=='paid' and (cash+card!=p.amount or (user.role=='courier' and card)):fail(422,'To‘lov summasi yoki turi noto‘g‘ri')
        available=x.qty-x.sold_qty-x.returned_qty
        if p.kind in ('sold','return'):
            if p.qty<=0 or p.qty>available:fail(422,'Miqdor tarqatilgan qoldiqdan oshdi')
            if p.kind=='sold':x.sold_qty+=p.qty
            else:
                prod=own(db,m.Product,x.product_id,user.tenant_id,True)
                prod.stock+=p.qty
                db.add(m.StockMovement(id=uid(),tenant_id=user.tenant_id,kind='product',item_id=prod.id,delta=p.qty,reason='dispatch-return:'+x.id,actor_id=user.id))
                x.returned_qty+=p.qty
        else:
            due=x.sold_qty*x.unit_price-x.paid
            if p.amount<=0 or p.amount>due:fail(422,'To‘lov qarz qoldig‘idan oshdi')
            x.paid+=p.amount
            if cash and user.role in ('owner','manager','cashier'):cash_event(db,user,cash,'dispatch_payment',x.id)
        event=m.DispatchEvent(id=uid(),tenant_id=user.tenant_id,dispatch_id=x.id,kind=p.kind,qty=p.qty if p.kind!='paid' else 0,amount=p.amount if p.kind=='paid' else p.qty*x.unit_price,note=p.note)
        db.add(event)
        if p.kind=='paid':
            db.flush()
            db.add(m.DispatchPaymentSplit(event_id=event.id,tenant_id=user.tenant_id,cash=cash,card=card))
        if p.kind=='sold':
            from .smart130 import snapshot_cost
            snapshot_cost(db,user.tenant_id,event.id,'dispatch',x.product_id,p.qty)
        if p.kind=='paid' and user.role=='courier':
            from .unum90 import DriverCollection
            db.add(DriverCollection(event_id=event.id,tenant_id=user.tenant_id,driver_id=user.id,amount=p.amount))
        make_audit(db,user,'DISPATCH_'+p.kind.upper(),x.id);save(db)
        return {**dispatch_summary(x),'event_id':event.id}
    @app.get('/api/v13/dispatches/{dispatch_id}/ledger')
    def dispatch_ledger(dispatch_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','cashier','courier','accountant')
        x=own(db,m.ShopDispatch,dispatch_id,user.tenant_id)
        if user.role=='courier' and x.driver_id!=user.id:fail(403,'Ruxsat yo‘q')
        ev=db.scalars(select(m.DispatchEvent).where(m.DispatchEvent.tenant_id==user.tenant_id,m.DispatchEvent.dispatch_id==x.id).order_by(m.DispatchEvent.created_at)).all()
        return {'dispatch':dispatch_summary(x),'events':[asdict(y) for y in ev]}

    class ShiftOpen(BaseModel):opening_cash:int=Field(ge=0,le=1000000000)
    @app.post('/api/v13/shifts/open')
    def shift_open(p:ShiftOpen,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','cashier')
        if current_shift(db,user):fail(409,'Smena allaqachon ochiq')
        sh=m.CashShift(id=uid(),tenant_id=user.tenant_id,cashier_id=user.id,opening_cash=p.opening_cash)
        db.add(sh);make_audit(db,user,'SHIFT_OPEN',sh.id);save(db);return asdict(sh)
    @app.get('/api/v13/shifts')
    def shifts(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','cashier','accountant')
        q=select(m.CashShift).where(m.CashShift.tenant_id==user.tenant_id)
        if user.role=='cashier':q=q.where(m.CashShift.cashier_id==user.id)
        rows=[]
        for x in db.scalars(q.order_by(m.CashShift.opened_at.desc()).limit(100)):
            row=asdict(x)
            if x.closed_at is None:
                cash=db.scalar(select(func.coalesce(func.sum(m.ShiftCashEvent.amount),0)).where(m.ShiftCashEvent.shift_id==x.id,m.ShiftCashEvent.tenant_id==user.tenant_id)) or 0
                row["expected_cash"]=x.opening_cash+int(cash)
            row["variance"]=x.closing_cash-x.expected_cash if x.closed_at and x.closing_cash is not None and x.expected_cash is not None else None
            rows.append(row)
        return rows
    class ShiftClose(BaseModel):actual_cash:int=Field(ge=0);note:str=Field(default='',max_length=200)
    @app.post('/api/v13/shifts/{shift_id}/close')
    def shift_close(shift_id:str,p:ShiftClose,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','cashier')
        sh=own(db,m.CashShift,shift_id,user.tenant_id,True)
        if sh.cashier_id!=user.id and user.role!='owner':fail(403,'Faqat o‘z smenangizni yoping')
        if sh.closed_at:fail(409,'Smena yopilgan')
        cash=db.scalar(select(func.coalesce(func.sum(m.ShiftCashEvent.amount),0)).where(m.ShiftCashEvent.shift_id==sh.id,m.ShiftCashEvent.tenant_id==user.tenant_id)) or 0
        sh.expected_cash=sh.opening_cash+int(cash);sh.closing_cash=p.actual_cash
        sh.closed_at=datetime.now(timezone.utc);sh.note=p.note
        make_audit(db,user,'SHIFT_CLOSE',f'{sh.id} difference={p.actual_cash-sh.expected_cash}');save(db)
        return {**asdict(sh),'variance':p.actual_cash-sh.expected_cash,'notice':'Faqat smenaga bog‘langan naqd hodisalar. Oldingi 1.2 to‘lovlar avtomatik kiritilmagan.'}

    class DebtDueIn(BaseModel):
        order_id:str;due_on:date;amount:int=Field(gt=0);note:str=Field(default='',max_length=200)
    @app.post('/api/v13/debt-schedules')
    def debt_due_create(p:DebtDueIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','accountant')
        o=own(db,m.Order,p.order_id,user.tenant_id,True)
        if o.status=='cancelled':fail(409,'Bekor qilingan buyurtma')
        rem=order_balance(db,o)['remaining']
        prior=db.scalar(select(func.coalesce(func.sum(m.DebtSchedule.amount),0)).where(m.DebtSchedule.tenant_id==user.tenant_id,m.DebtSchedule.order_id==o.id)) or 0
        if p.amount+prior>rem:fail(422,'Jadval qoldiq qarzdan oshdi')
        x=m.DebtSchedule(id=uid(),tenant_id=user.tenant_id,order_id=o.id,due_on=p.due_on.isoformat(),amount=p.amount,note=p.note)
        db.add(x);make_audit(db,user,'DEBT_DUE',x.id);save(db);return asdict(x)
    @app.get('/api/v13/debt-schedules')
    def debt_due_list(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','cashier','accountant')
        data=[]
        for x in records(db,m.DebtSchedule,user.tenant_id):
            order=own(db,m.Order,x.order_id,user.tenant_id)
            rem=max(0,order_balance(db,order)['remaining'])
            data.append({**asdict(x),'order_remaining':rem,'overdue':x.due_on<date.today().isoformat() and rem>0,'notice':'To‘lovlar alohida jadval qatoriga biriktirilmaydi'})
        return data

    class WasteIn(BaseModel):
        product_id:str;qty:int=Field(gt=0);reason:str=Field(min_length=3,max_length=180)
    @app.post('/api/v13/waste')
    def waste_create(p:WasteIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','warehouse','baker')
        prod=own(db,m.Product,p.product_id,user.tenant_id,True)
        if prod.stock<p.qty:fail(409,'Tayyor mahsulot qoldig‘i yetmaydi')
        batch=db.scalar(select(m.Batch).where(m.Batch.tenant_id==user.tenant_id,m.Batch.product_id==prod.id,m.Batch.status=='completed').order_by(m.Batch.completed_at.desc()))
        per_unit=round(batch.cost_total/batch.qty) if batch and batch.qty else 0
        prod.stock-=p.qty
        w=m.Waste(id=uid(),tenant_id=user.tenant_id,product_id=prod.id,qty=p.qty,estimated_loss=per_unit*p.qty,reason=p.reason)
        db.add(w);db.add(m.StockMovement(id=uid(),tenant_id=user.tenant_id,kind='product',item_id=prod.id,delta=-p.qty,reason='waste:'+w.id,actor_id=user.id))
        make_audit(db,user,'WASTE_CREATED',w.id);save(db);return asdict(w)
    @app.get('/api/v13/waste')
    def waste_list(user=Depends(tenant_user),db:Session=Depends(get_db)):
        return [asdict(x) for x in records(db,m.Waste,user.tenant_id)]

    class SupplierIn(BaseModel):name:str=Field(min_length=2,max_length=120);phone:str=Field(default='',max_length=40)
    @app.post('/api/v13/suppliers')
    def supplier_create(p:SupplierIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','accountant')
        s=m.Supplier(id=uid(),tenant_id=user.tenant_id,**p.model_dump())
        db.add(s);make_audit(db,user,'SUPPLIER_CREATED',s.id);save(db);return asdict(s)
    @app.get('/api/v13/suppliers')
    def suppliers(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','accountant','warehouse')
        t=user.tenant_id;items=[]
        for s in records(db,m.Supplier,t):
            rows=db.scalars(select(m.SupplierTransaction).where(m.SupplierTransaction.tenant_id==t,m.SupplierTransaction.supplier_id==s.id)).all()
            items.append({**asdict(s),'balance':sum(x.amount*(1 if x.kind=='bill' else -1) for x in rows),'billed':sum(x.amount for x in rows if x.kind=='bill'),'paid':sum(x.amount for x in rows if x.kind=='payment')})
        return items
    class SupplierTxIn(BaseModel):kind:str=Field(pattern='^(bill|payment)$');amount:int=Field(gt=0);note:str=Field(default='',max_length=180)
    @app.post('/api/v13/suppliers/{supplier_id}/transactions')
    def supplier_tx(supplier_id:str,p:SupplierTxIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','accountant')
        s=own(db,m.Supplier,supplier_id,user.tenant_id,True)
        rows=db.scalars(select(m.SupplierTransaction).where(m.SupplierTransaction.tenant_id==user.tenant_id,m.SupplierTransaction.supplier_id==s.id)).all()
        balance=sum(x.amount*(1 if x.kind=='bill' else -1) for x in rows)
        if p.kind=='payment' and p.amount>balance:fail(422,'Yetkazib beruvchi qarzidan ortiq to‘lov')
        x=m.SupplierTransaction(id=uid(),tenant_id=user.tenant_id,supplier_id=s.id,**p.model_dump());db.add(x)
        if p.kind=='payment':cash_event(db,user,-p.amount,'supplier_payment',x.id)
        make_audit(db,user,'SUPPLIER_'+p.kind.upper(),x.id);save(db);return asdict(x)
    @app.get('/api/v13/suppliers/{supplier_id}/transactions')
    def supplier_history(supplier_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','accountant')
        own(db,m.Supplier,supplier_id,user.tenant_id)
        return [asdict(x) for x in db.scalars(select(m.SupplierTransaction).where(m.SupplierTransaction.tenant_id==user.tenant_id,m.SupplierTransaction.supplier_id==supplier_id).order_by(m.SupplierTransaction.created_at.desc()))]

    class PieceworkIn(BaseModel):
        staff_id:str;product_id:str;qty:int=Field(gt=0);rate:int=Field(ge=0);work_date:date
    @app.post('/api/v13/piecework')
    def piecework_create(p:PieceworkIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager')
        own(db,m.User,p.staff_id,user.tenant_id);own(db,m.Product,p.product_id,user.tenant_id)
        x=m.Piecework(id=uid(),tenant_id=user.tenant_id,staff_id=p.staff_id,product_id=p.product_id,qty=p.qty,rate=p.rate,work_date=p.work_date.isoformat())
        db.add(x);make_audit(db,user,'PIECEWORK',x.id);save(db);return asdict(x)
    @app.get('/api/v13/piecework')
    def piecework_list(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','accountant')
        items=[asdict(x) for x in records(db,m.Piecework,user.tenant_id)]
        return {'items':items,'total_accrued':sum(x['qty']*x['rate'] for x in items),'notice':'Hisoblangan ishbay ish haqi; to‘langan pul emas. To‘lovlar maosh modulida.'}

    @app.get('/api/v13/production/plan')
    def production_plan(on:date=Query(default_factory=lambda: date.today()+timedelta(days=1)),user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','baker','warehouse')
        t=user.tenant_id
        orders=db.scalars(select(m.Order).where(m.Order.tenant_id==t,m.Order.status.in_(['new','ready']))).all()
        lines={}
        for o in orders:
            if o.requested_for and (o.requested_for if o.requested_for.tzinfo else o.requested_for.replace(tzinfo=timezone.utc)).astimezone(ZoneInfo('Asia/Tashkent')).date()==on:
                lines[o.product_id]=lines.get(o.product_id,0)+o.qty
        result=[];needs={}
        for pid,qty in lines.items():
            product=own(db,m.Product,pid,t)
            to_make=max(0,qty-int(product.stock))
            recipe=db.scalars(select(m.RecipeLine).where(m.RecipeLine.tenant_id==t,m.RecipeLine.product_id==pid)).all()
            result.append({'product_id':pid,'name':product.name,'ordered':qty,'ready_stock':product.stock,'produce':to_make,'recipe_available':bool(recipe)})
            for r in recipe:
                i=own(db,m.Ingredient,r.ingredient_id,t)
                k=needs.setdefault(i.id,{'name':i.name,'unit':i.unit,'stock':i.stock,'needed':0})
                k['needed']+=r.qty_per_product*to_make
        for val in needs.values():val['shortage']=round(max(0,val['needed']-val['stock']),4)
        return {'date':on.isoformat(),'products':result,'ingredients':list(needs.values()),'notice':'Reja faqat sanasi belgilangan ochiq buyurtmalardan; avtomatik ishlab chiqarish buyrug‘i emas.'}

    @app.get('/api/v13/batches/{batch_id}/label')
    def batch_label(batch_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        batch=own(db,m.Batch,batch_id,user.tenant_id)
        prod=own(db,m.Product,batch.product_id,user.tenant_id)
        ingredients=db.scalars(select(m.RecipeLine).where(m.RecipeLine.tenant_id==user.tenant_id,m.RecipeLine.product_id==prod.id)).all()
        names=[own(db,m.Ingredient,x.ingredient_id,user.tenant_id).name for x in ingredients]
        return {'batch':batch.lot_code,'name':prod.name,'ingredients':names,'produced_at':batch.completed_at,'expires_at':batch.expiry_at,'qr_value':f'QANDOLAT:{user.tenant_id}:{batch.lot_code}',
                'allergens':'Tarkibni mas’ul mutaxassis tekshirib to‘ldirishi kerak','notice':'Yuridik/ovqat xavfsizligi uchun yakuniy yorliq emas. QR oddiy identifikator; soxtalashtirishdan himoyalanmagan.'}

    @app.get('/api/v13/profit')
    def profit(from_date:date|None=None,to_date:date|None=None,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','accountant')
        t=user.tenant_id
        delivered=db.scalars(select(m.Order).where(m.Order.tenant_id==t,m.Order.status=='delivered')).all()
        order_ids={x.id for x in delivered}
        returns=[x for x in records(db,m.ReturnRecord,t,100000) if x.order_id in order_ids]
        sales=sum(o.qty*o.unit_price for o in delivered)-sum(x.amount for x in returns)
        batches=records(db,m.Batch,t,100000)
        production_cost=sum(x.cost_total for x in batches if x.status=='completed')
        expenses=sum(x.amount for x in records(db,m.Expense,t,100000))
        wages=sum(x.amount for x in records(db,m.SalaryPayment,t,100000))
        waste=sum(x.estimated_loss for x in records(db,m.Waste,t,100000))
        return {'sales_net':sales,'production_cost':production_cost,'expenses':expenses,'salary_paid':wages,'waste_estimated_loss':waste,
                'illustrative_margin':sales-production_cost-expenses-wages-waste,
                'notice':'Turli davr va sotilmagan qoldiqlar aralashgan taxminiy ko‘rsatkich; bu sof foyda emas. Ish haqi ishlab chiqarish tannarxida ham bo‘lishi mumkin.'}

    @app.get('/api/v13/reports')
    def reports(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','accountant')
        t=user.tenant_id
        return {'dispatches':len(records(db,m.ShopDispatch,t,100000)),'waste':len(records(db,m.Waste,t,100000)),
                'suppliers':len(records(db,m.Supplier,t,100000)),'piecework_records':len(records(db,m.Piecework,t,100000)),
                'expenses':len(records(db,m.Expense,t,100000))}
    @app.get('/api/v13/reports/export/{kind}')
    def export_report(kind:str,format:str=Query('csv',pattern='^(csv|xlsx|pdf)$'),user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','accountant')
        model={'dispatches':m.ShopDispatch,'waste':m.Waste,'suppliers':m.Supplier,'piecework':m.Piecework,'expenses':m.Expense}.get(kind)
        if not model:fail(404,'Hisobot turi topilmadi')
        items=[asdict(x) for x in records(db,model,user.tenant_id,10000)]
        cols=[x for x in model.__table__.columns.keys() if x not in ('tenant_id',)]
        if format=='csv':
            out=io.StringIO();writer=csv.writer(out);writer.writerow(cols)
            for item in items:writer.writerow([str(item.get(k,'')) for k in cols])
            data='\ufeff'+out.getvalue();media='text/csv; charset=utf-8'
            return Response(data,media_type=media,headers={'Content-Disposition':f'attachment; filename="qandolat-{kind}.csv"'})
        if format=='xlsx':
            from openpyxl import Workbook
            wb=Workbook();ws=wb.active;ws.title='Hisobot';ws.append(cols)
            for item in items:ws.append([item.get(k) if not isinstance(item.get(k),datetime) else item[k].isoformat() for k in cols])
            stream=BytesIO();wb.save(stream);stream.seek(0)
            return StreamingResponse(stream,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':f'attachment; filename="qandolat-{kind}.xlsx"'})
        from reportlab.pdfgen import canvas
        b=BytesIO();c=canvas.Canvas(b,pagesize=(595,842));y=805;c.setFont('Helvetica',14);c.drawString(35,y,f'UNUM / {kind}');y-=32
        c.setFont('Helvetica',8)
        for row in items:
            line=' | '.join(f'{k}:{str(row.get(k,""))[:24]}' for k in cols[:4])
            c.drawString(35,y,line[:115]);y-=13
            if y<40:c.showPage();y=800;c.setFont('Helvetica',8)
        c.save();b.seek(0)
        return StreamingResponse(b,media_type='application/pdf',headers={'Content-Disposition':f'attachment; filename="qandolat-{kind}.pdf"'})

    @app.get('/api/v13/alerts')
    def alerts(user=Depends(tenant_user),db:Session=Depends(get_db)):
        t=user.tenant_id;out=[]
        for x in records(db,m.Ingredient,t):
            if x.stock<=x.min_stock:out.append({'kind':'stock','message':f'{x.name} kam qoldi: {x.stock:g} {x.unit}'})
        for x in records(db,m.DebtSchedule,t):
            if x.due_on<=date.today().isoformat():
                o=own(db,m.Order,x.order_id,t)
                if order_balance(db,o)['remaining']>0:out.append({'kind':'debt','message':f'Qarz muddati: {x.due_on} / buyurtma #{o.id[:8]}'})
        for x in records(db,m.Order,t):
            if x.status=='new' and x.requested_for and x.requested_for.date()<date.today():out.append({'kind':'late','message':f'Kechikkan buyurtma #{x.id[:8]}'})
        return {'items':out[:100]}
    @app.post('/api/v13/telegram/send-alerts')
    def send_alerts(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager')
        token=os.environ.get('TELEGRAM_BOT_TOKEN','');chat=os.environ.get('TELEGRAM_CHAT_ID','')
        if not token or not chat:fail(503,'Telegram token/chat sozlanmagan')
        entries=alerts(user,db)['items']
        text='UNUM ogohlantirishlari:\n'+'\n'.join('• '+x['message'] for x in entries[:20]) if entries else 'UNUM: ogohlantirish yo‘q.'
        req=URLRequest(f'https://api.telegram.org/bot{token}/sendMessage',data=json.dumps({'chat_id':chat,'text':text}).encode(),headers={'Content-Type':'application/json'})
        try:
            with urlopen(req,timeout=8) as resp: ans=json.loads(resp.read().decode())
            if not ans.get('ok'):fail(502,'Telegram xato qaytardi')
        except Exception:fail(502,'Telegram aloqasi bajarilmadi')
        make_audit(db,user,'TELEGRAM_ALERTS_SENT');save(db);return {'ok':True,'sent':len(entries)}

# Registration occurs after the core application is imported and base models initialized.
def install_extras(app):
    from .main import tenant_user, allowed, own, fail
    from fastapi.responses import HTMLResponse
    import base64
    from html import escape
    from .db import get_db
    from sqlalchemy.orm import Session
    from fastapi import Depends

    @app.get('/api/v13/drivers/summary')
    def driver_summary(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,'owner','manager','accountant','courier')
        q=select(m.ShopDispatch).where(m.ShopDispatch.tenant_id==user.tenant_id)
        if user.role=='courier':q=q.where(m.ShopDispatch.driver_id==user.id)
        result={}
        for d in db.scalars(q):
            key=d.driver_id or 'unassigned'
            x=result.setdefault(key,{'driver_id':key,'delivered_qty':0,'sold_qty':0,'returned_qty':0,'money_collected':0,'unpaid':0})
            x['delivered_qty']+=d.qty;x['sold_qty']+=d.sold_qty;x['returned_qty']+=d.returned_qty
            x['money_collected']+=d.paid;x['unpaid']+=d.sold_qty*d.unit_price-d.paid
        return list(result.values())

    @app.get('/api/v13/batches/{batch_id}/label/print', response_class=HTMLResponse)
    def print_label(batch_id:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        batch=own(db,m.Batch,batch_id,user.tenant_id)
        product=own(db,m.Product,batch.product_id,user.tenant_id)
        rows=db.scalars(select(m.RecipeLine).where(m.RecipeLine.tenant_id==user.tenant_id,m.RecipeLine.product_id==product.id)).all()
        ingredients=', '.join(own(db,m.Ingredient,r.ingredient_id,user.tenant_id).name for r in rows) or 'Kiritilmagan'
        try:
            import qrcode
            qr=qrcode.make(f'QANDOLAT:{user.tenant_id}:{batch.lot_code}')
            b=BytesIO();qr.save(b,format='PNG')
            src='data:image/png;base64,'+base64.b64encode(b.getvalue()).decode()
        except ImportError:fail(503,'QR kutubxonasi o‘rnatilmagan')
        dateval=lambda d: d.strftime('%Y-%m-%d') if d else '—'
        return HTMLResponse('''<!doctype html><html lang="uz"><meta charset="utf-8"><title>UNUM yorliq</title>
<style>@page{size:80mm 60mm;margin:3mm}body{font:11px Arial,sans-serif;width:73mm;margin:0 auto;color:#111}
h1{font-size:16px;margin:3px 0}p{margin:3px 0}img{width:20mm;height:20mm;float:right}small{font-size:9px}button{padding:10px}
@media print{button{display:none}}</style><img src="'''+src+'''" alt="QR"><h1>UNUM</h1><strong>'''+escape(product.name)+'''</strong>
<p>Partiya: '''+escape(batch.lot_code)+'''</p><p>Tayyorlangan: '''+escape(dateval(batch.completed_at))+'''</p>
<p>Yaroqlilik: '''+escape(dateval(batch.expiry_at))+'''</p><p>Tarkib: '''+escape(ingredients)+'''</p>
<small>Allergenlar: mutaxassis tomonidan tekshirilsin. Sinov etiketkasi.</small><p><button onclick="window.print()">Chop etish</button></p></html>''')
