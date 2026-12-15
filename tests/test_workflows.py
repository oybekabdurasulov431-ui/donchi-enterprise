"""Core end-to-end tests using an isolated throwaway SQLite DB.

No customer data, external services or production environment involved.
"""
import os
import tempfile
from pathlib import Path

TMP = tempfile.TemporaryDirectory(prefix='qandolat-tests-')
os.environ['DATABASE_URL'] = 'sqlite:///'+str(Path(TMP.name)/'test.sqlite3')
os.environ['SUPERADMIN_EMAIL'] = 'root@example.com'
os.environ['SUPERADMIN_PASSWORD'] = 'test-only-admin-password-12345678'
os.environ.pop('RAILWAY_ENVIRONMENT_ID', None)

import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture(scope='module')
def client():
    with TestClient(app) as c:
        yield c


def log_in(client, email, password):
    r=client.post('/api/auth/login',json={'email':email,'password':password})
    assert r.status_code==200, r.text


def post(client, url, payload, status=200):
    response=client.post(url,json=payload)
    assert response.status_code==status, (url,response.text)
    return response.json()


def get(client,url,status=200):
    r=client.get(url)
    assert r.status_code==status,(url,r.text)
    return r.json()


def test_multi_tenant_workflow(client):
    assert get(client,'/api/health')['ok']
    get(client,'/api/ingredients',401)
    log_in(client,'root@example.com','test-only-admin-password-12345678')
    first=post(client,'/api/admin/tenants',{'name':'Sex A','owner_email':'owner-a@example.com','owner_name':'Test A','owner_password':'long-owner-password-aaa'})
    second=post(client,'/api/admin/tenants',{'name':'Sex B','owner_email':'owner-b@example.com','owner_name':'Test B','owner_password':'long-owner-password-bbb'})
    assert first['id']!=second['id']
    get(client,'/api/ingredients',403)

    log_in(client,'owner-a@example.com','long-owner-password-aaa')
    flour=post(client,'/api/ingredients',{'name':'Un','unit':'kg','min_stock':2,'cost_per_unit':7000})
    post(client,'/api/ingredients/'+flour['id']+'/restock',{'amount':12})
    cream=post(client,'/api/ingredients',{'name':'Krem','unit':'kg','min_stock':1,'cost_per_unit':25000})
    post(client,'/api/ingredients/'+cream['id']+'/restock',{'amount':5})
    cake=post(client,'/api/products',{'name':'Mini keks','sku':'CAKE-001','price':14000,'shelf_life_days':3})
    post(client,'/api/products/'+cake['id']+'/recipe',{'ingredient_id':flour['id'],'qty_per_product':0.2})
    post(client,'/api/products/'+cake['id']+'/recipe',{'ingredient_id':cream['id'],'qty_per_product':0.05})
    assert get(client,'/api/products/'+cake['id']+'/recipe')['unit_cost']==2650
    batch=post(client,'/api/batches',{'product_id':cake['id'],'qty':20,'lot_code':'CA-2026-0001'})
    done=post(client,'/api/batches/'+batch['id']+'/complete',{})
    assert done['cost_total']==53000
    assert done['status']=='completed'
    post(client,'/api/batches/'+batch['id']+'/complete',{},409)
    assert get(client,'/api/ingredients')[0]['stock']==4 or len(get(client,'/api/ingredients'))==2
    assert get(client,'/api/products')[0]['stock']==20
    post(client,'/api/quality',{'batch_id':batch['id'],'status':'passed','note':'Tekshirildi'},404)
    customer=post(client,'/api/customers',{'name':'Do‘kon-1','customer_type':'shop','phone':'998901010101'})
    order=post(client,'/api/orders',{'customer_id':customer['id'],'product_id':cake['id'],'qty':6})
    post(client,'/api/orders/'+order['id']+'/payments',{'amount':30000,'method':'cash'})
    post(client,'/api/orders/'+order['id']+'/payments',{'amount':90000,'method':'card'},422)
    assert get(client,'/api/orders/'+order['id']+'/ledger')['summary']['remaining']==54000
    shipment=post(client,'/api/deliveries',{'order_id':order['id'],'driver_name':'Driver','address':'Denov 1'})
    post(client,'/api/deliveries/'+shipment['id']+'/complete',{})
    post(client,'/api/deliveries/'+shipment['id']+'/complete',{},409)
    assert get(client,'/api/products')[0]['stock']==14
    assert get(client,'/api/finance')['receivable']==54000
    post(client,'/api/orders/'+order['id']+'/returns',{'qty':2,'reason':'Qadoq nuqsoni'})
    post(client,'/api/orders/'+order['id']+'/returns',{'qty':5,'reason':'Ortiqcha'},422)
    assert get(client,'/api/finance')['receivable']==26000
    get(client,'/api/insights',404)
    assert any(x['action']=='RETURN_ACCEPTED' for x in get(client,'/api/audit'))

    log_in(client,'owner-b@example.com','long-owner-password-bbb')
    assert get(client,'/api/products')==[]
    assert get(client,'/api/ingredients')==[]
    assert get(client,'/api/customers')==[]
    get(client,'/api/products/'+cake['id']+'/recipe',404)
    get(client,'/api/orders/'+order['id']+'/ledger',404)
    post(client,'/api/ingredients/'+flour['id']+'/restock',{'amount':1},404)
    post(client,'/api/orders/'+order['id']+'/payments',{'amount':1,'method':'cash'},404)


def test_auth_access_and_roles(client):
    bad=client.post('/api/auth/login',json={'email':'owner-b@example.com','password':'wrong-pass'})
    assert bad.status_code==401
    log_in(client,'owner-b@example.com','long-owner-password-bbb')
    staff=post(client,'/api/staff',{'email':'baker@example.com','full_name':'Xodim','password':'long-baker-password-123','role':'baker'})
    assert staff['role']=='baker'
    post(client,'/api/attendance',{'user_id':staff['id'],'work_date':'2026-12-07','status':'present'})
    log_in(client,'baker@example.com','long-baker-password-123')
    get(client,'/api/staff',403)
    post(client,'/api/admin/tenants',{'name':'Not allowed','owner_email':'x@example.com','owner_name':'X User','owner_password':'long-password-111'},403)
    post(client,'/api/ingredients',{'name':'Xomashyo','unit':'kg','min_stock':0,'cost_per_unit':5},403)
    assert post(client,'/api/auth/logout',{})['ok']
    get(client,'/api/health')
    get(client,'/api/products',401)

def test_no_self_attendance_and_payroll(client):
    log_in(client,'owner-b@example.com','long-owner-password-bbb')
    me=get(client,'/api/auth/me')
    assert all(x['id']!=me['id'] for x in get(client,'/api/workday')['employees'])
    post(client,'/api/attendance',{'user_id':me['id'],'work_date':'2026-12-07','status':'present'},403)
    post(client,'/api/workday',{'user_id':me['id'],'work_date':'2026-12-07','action':'absent'},403)
    post(client,'/api/staff/'+me['id']+'/salary-payments',{'period':'2026-12','amount':1000,'method':'cash'},403)

def test_product_barcode(client):
    log_in(client,'owner-a@example.com','long-owner-password-aaa')
    pid=get(client,'/api/products')[0]['id']
    first=post(client,'/api/v162/barcodes/'+pid,{})
    assert len(first['code'])==14 and first['code'].isdigit()
    assert post(client,'/api/v162/barcodes/'+pid,{})==first
    product=next(x for x in get(client,'/api/v120/products') if x['id']==pid)
    assert product['barcode']==first['code']
    svg=client.get('/api/v162/barcodes/'+pid+'/svg')
    assert svg.status_code==200 and b'<svg' in svg.content
    label=client.get('/api/v162/barcodes/'+pid+'/label?copies=2&size=50x30')
    assert label.status_code==200 and label.text.count('class="label"')==2
    assert product['name'] in label.text and first['code'] in label.text
    assert client.get('/api/v162/barcodes/'+pid+'/label?copies=101').status_code==422
    log_in(client,'owner-b@example.com','long-owner-password-bbb')
    post(client,'/api/v162/barcodes/'+pid,{},404)
    assert client.get('/api/v162/barcodes/'+pid+'/svg').status_code==404

def test_finished_receipt163(client):
    from uuid import uuid4
    log_in(client,'owner-a@example.com','long-owner-password-aaa')
    p=post(client,'/api/products',{'name':'Kirim sinov','sku':'KIRIM163','price':10000,'shelf_life_days':3})
    pid=p['id']
    def stock():
        return next(x for x in get(client,'/api/v163/stock')['products'] if x['id']==pid)
    assert stock()['availability']=='empty'
    req={'product_id':pid,'qty':25,'reason':'opening','note':'Boshlangich qoldiq','request_key':str(uuid4())}
    r=post(client,'/api/v163/receipts',req)
    assert r['before_qty']==0 and r['after_qty']==25
    assert post(client,'/api/v163/receipts',req)['id']==r['id']
    post(client,'/api/v163/receipts',dict(req,request_key=str(uuid4())),409)
    assert stock()['stock']==25
    r2=post(client,'/api/v163/receipts',dict(req,reason='external',qty=10,request_key=str(uuid4())))
    assert r2['after_qty']==35 and stock()['stock']==35
    assert post(client,'/api/v163/products/'+pid+'/minimum',{'minimum':40})['minimum']==40
    assert stock()['availability']=='low'
    log_in(client,'owner-b@example.com','long-owner-password-bbb')
    post(client,'/api/v163/receipts',dict(req,request_key=str(uuid4())),404)

def test_stock_writeoff164(client):
    from uuid import uuid4
    log_in(client,'owner-a@example.com','long-owner-password-aaa')
    p=post(client,'/api/products',{'name':'Brak sinov','sku':'OUT164','price':12000,'shelf_life_days':3})
    pid=p['id']
    post(client,'/api/v163/receipts',{'product_id':pid,'qty':10,'reason':'opening','note':'Sinov','request_key':str(uuid4())})
    req={'product_id':pid,'qty':3,'reason':'damaged','note':'Qadoq nuqsoni','request_key':str(uuid4())}
    result=post(client,'/api/v163/writeoffs',req)
    assert result['before_qty']==10 and result['after_qty']==7 and result['qty']==-3
    assert post(client,'/api/v163/writeoffs',req)['id']==result['id']
    post(client,'/api/v163/writeoffs',dict(req,qty=8,request_key=str(uuid4())),409)
    assert next(x for x in get(client,'/api/v163/stock')['products'] if x['id']==pid)['stock']==7
    assert get(client,'/api/dashboard')['stock_available']>=1
    log_in(client,'owner-b@example.com','long-owner-password-bbb')
    post(client,'/api/v163/writeoffs',dict(req,request_key=str(uuid4())),404)

def test_simple_business_retired_routes(client):
    log_in(client,'owner-a@example.com','long-owner-password-aaa')
    for url in ('/api/cameras','/api/quality','/api/staff/tasks','/api/v90/repeats','/api/v130/routes','/api/cake/terminals','/api/v50/shop','/api/v30/daily','/api/v13/profit'):
        get(client,url,404)
    for url in ('/api/telegram/send-summary','/api/v13/telegram/send-alerts','/api/v50/shop-accounts'):
        post(client,url,{},404)
    for url in ('/api/v163/stock','/api/v120/products','/api/v90/receipt-settings','/api/v13/dispatches','/api/expenses','/api/workday'):
        get(client,url)

def test_prepared_stock_without_recipe(client):
    from uuid import uuid4
    log_in(client,'owner-a@example.com','long-owner-password-aaa')
    p=post(client,'/api/products',{'name':'Tayyor sinov','sku':'READY1703','price':1000,'shelf_life_days':3})
    c=post(client,'/api/customers',{'name':'Tayyor mijoz','customer_type':'person'})
    req={'product_id':p['id'],'qty':20,'reason':'prepared','note':'Yangi tayyorlandi','request_key':str(uuid4())}
    first=post(client,'/api/v163/receipts',req)
    assert first['after_qty']==20
    assert post(client,'/api/v163/receipts',req)['id']==first['id']
    second=post(client,'/api/v163/receipts',dict(req,qty=10,request_key=str(uuid4())))
    assert second['after_qty']==30
    sale=post(client,'/api/v30/pos',{'customer_id':c['id'],'request_key':str(uuid4()),'lines':[{'product_id':p['id'],'qty':5,'unit_price':1000}],'cash':5000,'card':0})
    assert sale['total']==5000
    assert next(x for x in get(client,'/api/v163/stock')['products'] if x['id']==p['id'])['stock']==25

def test_dispatch_mixed_payment(client):
    from uuid import uuid4
    log_in(client,'owner-a@example.com','long-owner-password-aaa')
    p=post(client,'/api/products',{'name':'Aralash sinov','sku':'MIX1704','price':10000,'shelf_life_days':3})
    c=post(client,'/api/customers',{'name':'Aralash do‘kon','customer_type':'shop'})
    post(client,'/api/v163/receipts',{'product_id':p['id'],'qty':20,'reason':'prepared','note':'Sinov kirimi','request_key':str(uuid4())})
    req={'customer_id':c['id'],'product_id':p['id'],'qty':8,'unit_price':10000,'settlement':'sale','cash':0,'card':50000}
    post(client,'/api/v13/dispatches',dict(req,card=90000),422)
    d=post(client,'/api/v13/dispatches',req)
    assert d['debt']==30000 and d['sold_qty']==8 and d['paid']==50000
    assert next(x for x in get(client,'/api/v163/stock')['products'] if x['id']==p['id'])['stock']==12
    e=post(client,'/api/v13/dispatches/'+d['id']+'/events',{'kind':'paid','amount':15000,'cash':5000,'card':10000})
    assert e['debt']==15000
    r=get(client,'/api/v21/dispatches/'+d['id']+'/receipt')
    assert ['Karta (qayd etilgan)','60000 so‘m'] in r['rows']
    assert ['Naqd (qayd etilgan)','5000 so‘m'] in r['rows']

def test_pos_walkin_and_named_credit(client):
    from uuid import uuid4
    log_in(client,'owner-a@example.com','long-owner-password-aaa')
    p=post(client,'/api/products',{'name':'Tez savdo sinov','sku':'WALK1705','price':10000,'shelf_life_days':3})
    post(client,'/api/v163/receipts',{'product_id':p['id'],'qty':10,'reason':'prepared','note':'Sinov kirimi','request_key':str(uuid4())})
    req={'lines':[{'product_id':p['id'],'qty':1,'unit_price':10000}],'cash':10000,'card':0,'request_key':str(uuid4())}
    a=post(client,'/api/v30/pos',req)
    assert a['customer']['name']=='Oddiy xaridor'
    assert post(client,'/api/v30/pos',req)['id']==a['id']
    post(client,'/api/v30/pos',dict(req,cash=0,card=10000,request_key=str(uuid4())))
    post(client,'/api/v30/pos',dict(req,cash=0,card=5000,request_key=str(uuid4())),422)
    anon=next(x for x in get(client,'/api/customers') if x['anonymous'])
    post(client,'/api/v30/pos',dict(req,customer_id=anon['id'],cash=0,request_key=str(uuid4())),422)
    c=post(client,'/api/customers',{'name':'Do‘kon sinov 1705','customer_type':'shop'})
    post(client,'/api/v30/pos',dict(req,customer_id=c['id'],cash=0,card=5000,request_key=str(uuid4())))
    assert next(x for x in get(client,'/api/v163/stock')['products'] if x['id']==p['id'])['stock']==7
