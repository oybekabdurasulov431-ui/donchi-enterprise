"""QANDOLAT 1.4 end-to-end regression; disposable SQLite, no Railway writes."""
import os, tempfile, sys
from pathlib import Path
TMP=tempfile.TemporaryDirectory(prefix='qandolat-14-')
os.environ['DATABASE_URL']='sqlite:///'+str(Path(TMP.name)/'isolated.sqlite')
os.environ['SUPERADMIN_EMAIL']='qa14@example.com'
os.environ['SUPERADMIN_PASSWORD']='qa-test-admin-long-secret-2026'
os.environ.pop('RAILWAY_ENVIRONMENT_ID',None)
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from app.main import app

def req(c,verb,path,body=None,status=200,headers=None):
    r=getattr(c,verb)(path,**({'json':body} if body is not None else {}),headers=headers or {})
    assert r.status_code==status,(verb,path,status,r.status_code,r.text[:1200])
    if r.headers.get('content-type','').startswith('application/json'):return r.json()
    return r.text

def workflow():
 with TestClient(app) as c:
    req(c,'post','/api/auth/login',{'email':'qa14@example.com','password':'qa-test-admin-long-secret-2026'})
    assert req(c,'get','/api/v14/admin/overview')['tenant_count']==0
    req(c,'post','/api/admin/tenants',{'name':'Factory 1','owner_email':'owner14@example.com','owner_name':'Owner 14','owner_password':'factory-strong-owner-000'})
    req(c,'post','/api/admin/tenants',{'name':'Factory 2','owner_email':'other14@example.com','owner_name':'Owner 2','owner_password':'factory-strong-owner-111'})
    assert req(c,'get','/api/v14/admin/overview')['tenant_count']==2
    assert req(c,'get','/api/v14/admin/backups')['restore_verified'] is False
    req(c,'post','/api/auth/login',{'email':'owner14@example.com','password':'factory-strong-owner-000'})
    req(c,'get','/api/v14/admin/overview',status=403)
    i=req(c,'post','/api/ingredients',{'name':'Flour','unit':'kg','cost_per_unit':5000})
    req(c,'post',f"/api/ingredients/{i['id']}/restock",{'amount':50})
    p=req(c,'post','/api/products',{'name':'Cake','sku':'CAKE14','price':23000,'shelf_life_days':2})
    req(c,'post',f"/api/products/{p['id']}/recipe",{'ingredient_id':i['id'],'qty_per_product':0.1})
    v=req(c,'post',f"/api/v14/recipes/{p['id']}/snapshot",{})
    assert v['version']==1
    assert len(req(c,'get',f"/api/v14/recipes/{p['id']}/versions"))==1
    b=req(c,'post','/api/batches',{'product_id':p['id'],'qty':10,'lot_code':'LOT-14-A'})
    req(c,'post',f"/api/v14/batches/{b['id']}/stage",{'stage':'baking'},409)
    for stage in ('mixing','baking','decorating','packing'):
        req(c,'post',f"/api/v14/batches/{b['id']}/stage",{'stage':stage})
    assert len(req(c,'get',f"/api/v14/batches/{b['id']}/history"))==4
    req(c,'post',f"/api/batches/{b['id']}/complete",{})
    req(c,'post',f"/api/v14/batches/{b['id']}/stage",{'stage':'mixing'},409)
    hold=req(c,'post',f"/api/v14/lots/{b['id']}/hold",{'reason':'Temperature check failed'})
    assert req(c,'get','/api/v14/lots')[0]['held']
    req(c,'post',f"/api/v14/lots/{b['id']}/hold",{'reason':'Repeated quarantine'},409)
    req(c,'post',f"/api/v14/lots/{b['id']}/release",{})
    assert not req(c,'get','/api/v14/lots')[0]['held']
    cnt=req(c,'post','/api/v14/inventory/counts',{'ingredient_id':i['id'],'counted':40,'reason':'Weekly count'})
    req(c,'post',f"/api/v14/inventory/counts/{cnt['id']}/approve",{})
    req(c,'post',f"/api/v14/inventory/counts/{cnt['id']}/approve",{},409)
    assert req(c,'get','/api/ingredients')[0]['stock']==40
    req(c,'post','/api/v14/packaging',{'product_id':p['id'],'label':'Cardboard box','cost_per_unit':700})
    assert len(req(c,'get','/api/v14/packaging'))==1
    req(c,'post','/api/v14/hygiene',{'area':'Oven','check_type':'temperature','result':'passed'})
    assert len(req(c,'get','/api/v14/hygiene'))==1
    shop=req(c,'post','/api/customers',{'name':'Store 14','customer_type':'shop'})
    order=req(c,'post','/api/orders',{'customer_id':shop['id'],'product_id':p['id'],'qty':1,'requested_for':'2026-12-09T10:00:00Z'})
    assert len(req(c,'get','/api/v14/calendar?start=2026-12-09&days=1')['items'])==1
    req(c,'post',f"/api/orders/{order['id']}/payments",{'amount':1000,'method':'cash'})
    token=req(c,'post',f"/api/v14/shop-portal/grants/{shop['id']}",{})['token']
    data=req(c,'get','/api/v14/shop-portal/me',headers={'X-Shop-Token':token})
    assert data['shop']['name']=='Store 14' and data['orders'][0]['remaining']==22000
    req(c,'post',f"/api/v14/shop-portal/grants/{shop['id']}",{})
    req(c,'get','/api/v14/shop-portal/me',headers={'X-Shop-Token':token},status=401)
    courier=req(c,'post','/api/staff',{'full_name':'Courier 14','email':'courier14@example.com','password':'courier-long-secret-2026','role':'courier'})
    dispatch=req(c,'post','/api/v13/dispatches',{'customer_id':shop['id'],'product_id':p['id'],'qty':2,'unit_price':23000,'driver_id':courier['id']})
    req(c,'post','/api/auth/login',{'email':'courier14@example.com','password':'courier-long-secret-2026'})
    assert req(c,'get','/api/v14/driver/tasks')[0]['id']==dispatch['id']
    req(c,'post',f"/api/v14/driver/tasks/{dispatch['id']}/ack",{'note':'Accepted 2 boxes'})
    req(c,'post','/api/auth/login',{'email':'other14@example.com','password':'factory-strong-owner-111'})
    assert req(c,'get','/api/v14/packaging')==[]
    assert req(c,'get','/api/v14/hygiene')==[]
    assert req(c,'get','/api/v14/driver/tasks')==[]
    req(c,'get',f"/api/v14/recipes/{p['id']}/versions",status=404)
    req(c,'post',f"/api/v14/inventory/counts/{cnt['id']}/approve",{},404)
    req(c,'get','/api/v14/shop-portal/me',headers={'X-Shop-Token':'f'*42},status=401)
 print('PASS 1.4: 11 modules, existing POS/debts, roles, tenant isolation')

def test_enterprise14():workflow()
