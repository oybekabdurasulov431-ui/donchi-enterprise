"""Disposable DB regression for QANDOLAT 1.5; no production access."""
import os,sys,tempfile
from datetime import datetime,timedelta,timezone
from pathlib import Path
TMP=tempfile.TemporaryDirectory(prefix='qandolat-15-')
os.environ['DATABASE_URL']='sqlite:///'+str(Path(TMP.name)/'db.sqlite')
os.environ['SUPERADMIN_EMAIL']='admin15@example.com'
os.environ['SUPERADMIN_PASSWORD']='testonlystrongadmin15'
os.environ.pop('RAILWAY_ENVIRONMENT_ID',None)
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from app.main import app

def r(c,method,path,data=None,status=200,headers=None):
    resp=getattr(c,method)(path,**({'json':data} if data is not None else {}),headers=headers or {})
    assert resp.status_code==status,(method,path,resp.status_code,status,resp.text[:1200])
    return resp.json() if resp.headers.get('content-type','').startswith('application/json') else resp.text

def test_all():
 with TestClient(app) as admin,TestClient(app) as owner,TestClient(app) as other,TestClient(app) as partner:
    r(admin,'post','/api/auth/login',{'email':'admin15@example.com','password':'testonlystrongadmin15'})
    r(admin,'post','/api/admin/tenants',{'name':'Bakery A','owner_name':'Owner A','owner_email':'owner15@example.com','owner_password':'strongownerpass15'})
    r(admin,'post','/api/admin/tenants',{'name':'Bakery B','owner_name':'Owner B','owner_email':'owner15b@example.com','owner_password':'strongownerpass15b'})
    tenants=r(admin,'get','/api/v14/admin/overview')['tenants']
    plan=r(admin,'post','/api/v15/admin/plans',{'code':'FACTORY15','monthly_price':250000,'max_users':10})
    r(admin,'post','/api/v15/admin/subscriptions',{'tenant_id':tenants[0]['id'],'plan_id':plan['id'],'expires_on':'2027-01-01','status':'trial'})
    assert len(r(admin,'get','/api/v15/admin/subscriptions'))==1
    assert r(admin,'get','/api/v15/admin/backup-guard')['scheduler_configured'] is False
    r(owner,'post','/api/auth/login',{'email':'owner15@example.com','password':'strongownerpass15'})
    r(other,'post','/api/auth/login',{'email':'owner15b@example.com','password':'strongownerpass15b'})
    r(owner,'get','/api/v15/admin/plans',status=403)
    flour=r(owner,'post','/api/ingredients',{'name':'Wheat','unit':'kg','cost_per_unit':5000})
    r(owner,'post',f"/api/ingredients/{flour['id']}/restock",{'amount':20})
    cake=r(owner,'post','/api/products',{'name':'Chocolate Cake','sku':'C15','price':35000,'shelf_life_days':3})
    r(owner,'post',f"/api/products/{cake['id']}/recipe",{'ingredient_id':flour['id'],'qty_per_product':0.2})
    r(owner,'post','/api/v14/packaging',{'product_id':cake['id'],'label':'Cake box','cost_per_unit':1000})
    p=r(owner,'get','/api/v15/products/profitability')['items'][0]
    assert p['ingredient_cost']==1000 and p['packaging_cost']==1000 and p['estimated_unit_margin']==33000,p
    customer=r(owner,'post','/api/customers',{'name':'Cakeshop','customer_type':'shop'})
    due=(datetime.now(timezone.utc)+timedelta(days=3)).isoformat()
    order=r(owner,'post','/api/v15/cakes',{'customer_id':customer['id'],'product_id':cake['id'],'qty':1,'requested_for':due,'cake_weight_kg':2.5,'inscription':'Happy Day'})
    assert r(owner,'get','/api/v15/cakes')[0]['order_id']==order['order']['id']
    r(other,'get','/api/v15/cakes')
    assert r(other,'get','/api/v15/cakes')==[]
    forecast=r(owner,'get','/api/v15/ingredients/forecast?days=7')
    assert forecast['ingredients'][0]['needed']>=.2
    batch=r(owner,'post','/api/batches',{'product_id':cake['id'],'qty':5,'lot_code':'LOT15-A'})
    task=r(owner,'post','/api/v15/manufacturing/tasks',{'batch_id':batch['id'],'note':'Prepare cream'})
    assert r(owner,'get','/api/v15/manufacturing/board')['tasks'][0]['id']==task['id']
    r(other,'post',f"/api/v15/manufacturing/tasks/{task['id']}/finish",status=404)
    r(owner,'post',f"/api/v15/manufacturing/tasks/{task['id']}/finish",{})
    r(owner,'post',f"/api/v15/manufacturing/tasks/{task['id']}/finish",{},409)
    r(owner,'post',f"/api/batches/{batch['id']}/complete",{})
    r(owner,'post',f"/api/v15/quality/gates/{batch['id']}",{'result':'failed','reason':'Packaging inspection failed'})
    assert len(r(owner,'get','/api/v15/quality/gates'))==1
    r(owner,'post','/api/deliveries',{'order_id':order['order']['id'],'driver_name':'Courier','address':'Street 1'})
    delivery=r(owner,'get','/api/deliveries')[0]
    r(owner,'post',f"/api/deliveries/{delivery['id']}/complete",{},409)
    r(owner,'post','/api/v13/dispatches',{'customer_id':customer['id'],'product_id':cake['id'],'qty':1,'unit_price':35000},409)
    r(owner,'post',f"/api/v15/quality/gates/{batch['id']}",{'result':'passed','reason':'Rechecked'})
    r(owner,'post',f"/api/deliveries/{delivery['id']}/complete",{})
    token=r(owner,'post',f"/api/v14/shop-portal/grants/{customer['id']}",{})['token']
    headers={'X-Shop-Token':token}
    assert r(partner,'get','/api/v15/partner/catalog',headers=headers)[0]['id']==cake['id']
    requested=r(partner,'post','/api/v15/partner/requests',{'product_id':cake['id'],'qty':2,'note':'Order cake'},headers=headers)
    assert len(r(partner,'get','/api/v15/partner/requests',headers=headers))==1
    r(other,'post',f"/api/v15/partner/requests/{requested['request_id']}/approve",{},404)
    approved=r(owner,'post',f"/api/v15/partner/requests/{requested['request_id']}/approve",{})
    assert approved['order_id']
    r(owner,'post',f"/api/v15/partner/requests/{requested['request_id']}/approve",{},409)
    r(partner,'get','/api/v15/partner/catalog',headers={'X-Shop-Token':'invalid'},status=401)
    r(other,'get','/api/v15/partner/inbox');assert r(other,'get','/api/v15/partner/inbox')==[]
    courier=r(owner,'post','/api/staff',{'full_name':'Driver V15','email':'driver15@example.com','password':'driver15secretlong','role':'courier'})
    disp=r(owner,'post','/api/v13/dispatches',{'customer_id':customer['id'],'product_id':cake['id'],'driver_id':courier['id'],'qty':1,'unit_price':35000})
    route=r(owner,'post','/api/v15/drivers/routes',{'dispatch_id':disp['id'],'sequence':1,'note':'City center'})
    assert len(r(owner,'get','/api/v15/drivers/routes'))==1
    assert r(owner,'get','/api/v15/drivers/settlement')['dispatches']==1
    with TestClient(app) as driver:
        r(driver,'post','/api/auth/login',{'email':'driver15@example.com','password':'driver15secretlong'})
        assert r(driver,'get','/api/v15/drivers/routes')[0]['id']==route['id']
        r(driver,'get','/api/v15/admin/plans',status=403)
    assert r(other,'get','/api/v15/drivers/routes')==[]
    r(owner,'get','/api/v14/admin/backups',status=403)
    print('PASS 1.5: plan, tenant, recipe, cake, forecast, workflow, quality, partner, profitability')


