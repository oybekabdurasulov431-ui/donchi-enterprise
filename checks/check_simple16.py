"""Standalone 1.6 tenant isolation and accounting smoke test; temporary SQLite only."""
import os,tempfile,sys
from pathlib import Path
from datetime import datetime, timedelta, timezone
T=tempfile.TemporaryDirectory(prefix='qandolat16-')
os.environ['DATABASE_URL']='sqlite:///'+str(Path(T.name)/'test.db')
os.environ['SUPERADMIN_EMAIL']='root16@example.com'
os.environ['SUPERADMIN_PASSWORD']='TestStrongRootPass16'
os.environ.pop('RAILWAY_ENVIRONMENT_ID',None)
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from app.main import app

def call(client,method,url,body=None,code=200):
    kw={'json':body} if body is not None else {}
    response=getattr(client,method)(url,**kw)
    assert response.status_code==code,(url,response.status_code,response.text[:700])
    return response.json() if response.headers.get('content-type','').startswith('application/json') else response.text

def test_simple16():
    with TestClient(app) as admin,TestClient(app) as one,TestClient(app) as two:
        call(admin,'post','/api/auth/login',{'email':'root16@example.com','password':'TestStrongRootPass16'})
        for tag in ('a','b'):
            call(admin,'post','/api/admin/tenants',{'name':'Sex '+tag,'owner_email':'owner16'+tag+'@example.com','owner_name':'Owner '+tag,'owner_password':'TestOwnerPass16'+tag})
        for c,tag in [(one,'a'),(two,'b')]:
            call(c,'post','/api/auth/login',{'email':'owner16'+tag+'@example.com','password':'TestOwnerPass16'+tag})
        assert call(one,'get','/oddiy16').find('Do‘konga berish')>=0
        assert call(one,'get','/api/v16/today')['baked_qty']==0
        p=call(one,'post','/api/products',{'name':'Pechenye','sku':'P16','price':10000,'shelf_life_days':5})
        assert call(two,'get','/api/v16/today')['new_orders']==0
        c=call(one,'post','/api/customers',{'name':'Do‘kon 16','customer_type':'shop'})
        tomorrow=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()
        order=call(one,'post','/api/orders',{'customer_id':c['id'],'product_id':p['id'],'qty':3,'unit_price':10000,'requested_for':tomorrow})
        s=call(one,'get','/api/v16/today')
        assert s['new_orders']==1 and s['pending_order_debt']==30000 and s['tomorrow_orders']==3,s
        call(one,'post',f"/api/orders/{order['id']}/payments",{'amount':10000,'method':'card'})
        s=call(one,'get','/api/v16/today')
        assert s['pending_order_debt']==20000 and s['money_received_orders']==10000,s
        assert call(two,'get','/api/v16/today')['pending_order_debt']==0
        bad=call(admin,'get','/api/v16/today',code=403)
        flour=call(one,'post','/api/ingredients',{'name':'Un','unit':'kg','cost_per_unit':5000,'min_stock':1})
        call(one,'post',f"/api/ingredients/{flour['id']}/restock",{'amount':3})
        call(one,'post',f"/api/products/{p['id']}/recipe",{'ingredient_id':flour['id'],'qty_per_product':0.5})
        b=call(one,'post','/api/batches',{'product_id':p['id'],'qty':4,'lot_code':'P16-001'})
        call(one,'post',f"/api/batches/{b['id']}/complete",{})
        assert call(one,'get','/api/products')[0]['stock']==4
        call(one,'post','/api/v13/dispatches',{'customer_id':c['id'],'product_id':p['id'],'qty':2,'unit_price':10000})
        assert call(one,'get','/api/products')[0]['stock']==2
        assert call(two,'get','/api/products')==[]
        print('Simple16: tenant isolation, sale-debt, payment, inventory, dispatch OK')
if __name__=='__main__':test_simple16()
