"""Simple 1.6 read-only daily overview using existing audited stock and money tables.
This deliberately does not invent a second accounting ledger.
"""
from datetime import date, timedelta
from fastapi import Depends
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from .db import get_db
from . import models as m


def install(app):
    from .main import tenant_user, allowed, order_balance

    @app.get('/api/v16/today')
    def today(user=Depends(tenant_user), db: Session=Depends(get_db)):
        allowed(user,'owner','manager','cashier','baker','warehouse','accountant','courier')
        tid=user.tenant_id
        today=date.today();tomorrow=today+timedelta(days=1)
        orders=db.scalars(select(m.Order).where(m.Order.tenant_id==tid)).all()
        batches=db.scalars(select(m.Batch).where(m.Batch.tenant_id==tid)).all()
        dispatches=db.scalars(select(m.ShopDispatch).where(m.ShopDispatch.tenant_id==tid)).all()
        ingredients=db.scalars(select(m.Ingredient).where(m.Ingredient.tenant_id==tid)).all()
        payments=db.scalars(select(m.Payment).where(m.Payment.tenant_id==tid)).all()
        expenses=db.scalars(select(m.Expense).where(m.Expense.tenant_id==tid,m.Expense.spent_on==today.isoformat())).all()
        returns=db.scalars(select(m.ReturnRecord).where(m.ReturnRecord.tenant_id==tid)).all()
        wages=db.scalars(select(m.Piecework).where(m.Piecework.tenant_id==tid,m.Piecework.work_date==today.isoformat())).all()
        def local_day(v): return v.date().isoformat() if v else None
        today_orders=[o for o in orders if local_day(o.created_at)==today.isoformat()]
        tomorrow_orders=[o for o in orders if o.requested_for and local_day(o.requested_for)==tomorrow.isoformat() and o.status!='cancelled']
        today_batches=[b for b in batches if local_day(b.completed_at)==today.isoformat() and b.status=='completed']
        today_paid=sum(x.amount for x in payments if local_day(x.created_at)==today.isoformat())
        today_expense=sum(x.amount for x in expenses)
        pending_debt=sum(max(0,order_balance(db,o)['remaining']) for o in orders if o.status!='cancelled')
        dispatch_debt=sum(max(0,d.sold_qty*d.unit_price-d.paid) for d in dispatches)
        today_returns=sum(x.qty for x in returns if local_day(x.created_at)==today.isoformat())
        return {'date':today.isoformat(), 'baked_qty':sum(b.qty for b in today_batches),
                'batches_completed':len(today_batches),'new_orders':len(today_orders),
                'tomorrow_orders':sum(o.qty for o in tomorrow_orders),
                'tomorrow_order_count':len(tomorrow_orders),
                'money_received_orders':today_paid,'expenses_recorded':today_expense,
                'pending_order_debt':pending_debt,'dispatch_debt':dispatch_debt,
                'returned_order_qty':today_returns,
                'low_ingredients':[{'name':i.name,'stock':i.stock,'unit':i.unit} for i in ingredients if i.stock<=i.min_stock],
                'piecework_accrued_today':sum(w.qty*w.rate for w in wages),
                'note':'Pul ko‘rsatkichi buyurtmalardan olingan to‘lovlar; tarqatish puli, avvalgi qarz undirish, maosh va boshqa naqd amallar qo‘shilmagan. Qarzlar ikki alohida daftar bo‘yicha ko‘rsatiladi.'}
