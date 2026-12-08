"""1.3 separate clean tenant SQLite tests; no access to MEZON or live data."""
import os, tempfile
from pathlib import Path
TMP=tempfile.TemporaryDirectory(prefix='qandolat-13-')
os.environ['DATABASE_URL']='sqlite:///'+str(Path(TMP.name)/'run.sqlite3')
os.environ['SUPERADMIN_EMAIL']='root13@example.com'
os.environ['SUPERADMIN_PASSWORD']='test-only-admin-password-12345678'
os.environ.pop('RAILWAY_ENVIRONMENT_ID',None)
from fastapi.testclient import TestClient
from app.main import app

def post(c,path,content,status=200):
    r=c.post(path,json=content);assert r.status_code==status,(path,r.text);return r.json()
def get(c,path,status=200):
    r=c.get(path);assert r.status_code==status,(path,r.text);return r.json()

def test_enterprise13_workflows():
    with TestClient(app) as c:
        post(c,'/api/auth/login',{'email':'root13@example.com','password':'test-only-admin-password-12345678'})
        post(c,'/api/admin/tenants',{'name':'One','owner_email':'a13@example.com','owner_name':'Owner A','owner_password':'owner-A-strong-password-000'})
        post(c,'/api/admin/tenants',{'name':'Two','owner_email':'b13@example.com','owner_name':'Owner B','owner_password':'owner-B-strong-password-000'})
        get(c,'/api/v13/dispatches',403)
        post(c,'/api/auth/login',{'email':'a13@example.com','password':'owner-A-strong-password-000'})
        p=post(c,'/api/products',{'name':'Bulochka','sku':'BX','price':3000,'shelf_life_days':2})
        i=post(c,'/api/ingredients',{'name':'Un','unit':'kg','cost_per_unit':10000})
        post(c,'/api/ingredients/'+i['id']+'/restock',{'amount':20})
        post(c,'/api/products/'+p['id']+'/recipe',{'ingredient_id':i['id'],'qty_per_product':0.1})
        batch=post(c,'/api/batches',{'product_id':p['id'],'qty':50,'lot_code':'LOT13-ONE'})
        post(c,'/api/batches/'+batch['id']+'/complete',{})
        label=get(c,'/api/v13/batches/'+batch['id']+'/label');assert label['name']=='Bulochka'
        shop=post(c,'/api/customers',{'name':'Market','customer_type':'shop'})
        dispatch=post(c,'/api/v13/dispatches',{'customer_id':shop['id'],'product_id':p['id'],'qty':15,'unit_price':3000})
        assert dispatch['unsold_qty']==15
        get(c,'/api/v13/dispatches/'+dispatch['id']+'/ledger')['dispatch']['id']==dispatch['id']
        post(c,'/api/v13/dispatches/'+dispatch['id']+'/events',{'kind':'sold','qty':8})
        post(c,'/api/v13/dispatches/'+dispatch['id']+'/events',{'kind':'return','qty':4})
        post(c,'/api/v13/dispatches/'+dispatch['id']+'/events',{'kind':'paid','amount':10000})
        post(c,'/api/v13/dispatches/'+dispatch['id']+'/events',{'kind':'paid','amount':20000},422)
        d=get(c,'/api/v13/dispatches')[0];assert d['debt']==14000 and d['unsold_qty']==3
        prod=get(c,'/api/products')[0];assert prod['stock']==39
        sh=post(c,'/api/v13/shifts/open',{'opening_cash':5000})
        post(c,'/api/v13/shifts/open',{'opening_cash':5000},409)
        post(c,'/api/v13/dispatches/'+dispatch['id']+'/events',{'kind':'paid','amount':7000})
        close=post(c,'/api/v13/shifts/'+sh['id']+'/close',{'actual_cash':12000})
        assert close['expected_cash']==12000 and close['variance']==0
        post(c,'/api/v13/shifts/'+sh['id']+'/close',{'actual_cash':12000},409)
        order=post(c,'/api/orders',{'customer_id':shop['id'],'product_id':p['id'],'qty':2})
        post(c,'/api/v13/debt-schedules',{'order_id':order['id'],'due_on':'2026-12-15','amount':3000})
        assert len(get(c,'/api/v13/debt-schedules'))==1
        waste=post(c,'/api/v13/waste',{'product_id':p['id'],'qty':2,'reason':'Buzilgan'})
        assert waste['estimated_loss']>=0
        supplier=post(c,'/api/v13/suppliers',{'name':'Un korxona'})
        post(c,'/api/v13/suppliers/'+supplier['id']+'/transactions',{'kind':'bill','amount':30000})
        post(c,'/api/v13/suppliers/'+supplier['id']+'/transactions',{'kind':'payment','amount':10000})
        post(c,'/api/v13/suppliers/'+supplier['id']+'/transactions',{'kind':'payment','amount':21000},422)
        assert get(c,'/api/v13/suppliers')[0]['balance']==20000
        staff=post(c,'/api/staff',{'full_name':'Worker','email':'w13@example.com','password':'long-worker-password-000','role':'baker'})
        post(c,'/api/v13/piecework',{'staff_id':staff['id'],'product_id':p['id'],'qty':10,'rate':200,'work_date':'2026-12-07'})
        assert get(c,'/api/v13/piecework')['total_accrued']==2000
        assert get(c,'/api/v13/production/plan')['products']==[]
        assert 'illustrative_margin' in get(c,'/api/v13/profit')
        assert 'items' in get(c,'/api/v13/alerts')
        for fmt in ['csv','xlsx','pdf']:
            r=c.get('/api/v13/reports/export/dispatches?format='+fmt);assert r.status_code==200 and len(r.content)>20
        post(c,'/api/auth/login',{'email':'b13@example.com','password':'owner-B-strong-password-000'})
        assert get(c,'/api/v13/dispatches')==[]
        get(c,'/api/v13/dispatches/'+dispatch['id']+'/ledger',404)
        assert get(c,'/api/v13/suppliers')==[]
