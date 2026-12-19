"""Control module isolation and non-financial restore regression."""
import os, subprocess, sys
from pathlib import Path

def test_control(tmp_path):
    script=r'''
from fastapi.testclient import TestClient
from server import app,connection,create_store,StoreCreate,onerow
from datetime import datetime,timedelta,timezone
admin={'role':'superadmin','id':None,'username':'system'}
password='Strong-Local-Test-Password!!'
def make(name):
    return create_store(StoreCreate(name=name,username=name,owner_name=name,password=password,plan='Enterprise'),user=admin)['store_id']
sid=make('controlowner')
other=make('controlother')
c=TestClient(app,base_url='https://testserver')
def post(path,body={}):
    r=c.post(path,json=body,headers={'Origin':'https://testserver'})
    assert r.status_code in (200,201),r.text
    return r.json()
def get(path):
    r=c.get(path)
    assert r.status_code==200,r.text
    return r.json()
post('/api/login',{'username':'controlowner','password':password})
product={'name':'Yem old','sku':'SKU-01','unit':'qop','price':200,'cost':100,'stock':1,'min_stock':5}
pid=post('/api/products',product)['id']
cid=post('/api/customers',{'name':'Old name','phone':'123'})['id']
supplier=post('/api/v6/companies',{'name':'Supplier'})['id']
post('/api/v6/purchases',{'company_id':supplier,'reference':'P-1','lines':[{'product_id':pid,'qty':1,'unit_cost':100}],'paid':0,'due_on':'2020-01-01'})
post('/api/shifts/open',{'opening_cash':100})
post('/api/shifts/close',{'counted_cash':80,'note':'test'})
alerts=get('/api/control/alerts')
assert len(alerts['stock'])==1 and len(alerts['supplier'])==1 and len(alerts['cash'])==1,alerts
bid=post('/api/control/backups')['id']
data=get('/api/control/backups/'+bid+'/download')
assert data['store_id']==sid and len(data['tables']['products'])==1 and 'password_hash' not in data['tables']['users'][0]
r=c.put('/api/products/'+pid,json={**product,'name':'Updated name','price':250},headers={'Origin':'https://testserver'})
assert r.status_code==200,r.text
logs=get('/api/control/audit?q=PRODUCT_UPDATED')
assert logs['total']==1 and 'Yem old' in logs['items'][0]['details'],logs
preview=get('/api/control/backups/'+bid+'/preview')
assert preview['products']==1,preview
assert post('/api/control/backups/'+bid+'/restore',{'confirm':'TIKLASH','version':preview['version']})['updated']==1
with connection() as db:
    p=onerow(db,'SELECT * FROM products WHERE id=?',(pid,))
    assert p['name']=='Yem old' and p['price']==250 and p['stock']==2,p
assert any(x['kind']=='before_restore' for x in get('/api/control/backups')['items'])
d=TestClient(app,base_url='https://testserver')
assert d.post('/api/login',json={'username':'controlother','password':password}).status_code==200
assert d.get('/api/control/backups/'+bid+'/download').status_code==404
assert d.get('/api/control/audit?q=PRODUCT_UPDATED').json()['total']==0
'''
    env={**os.environ,'DONCHI_DB_ENGINE':'sqlite','DONCHI_DATA_DIR':str(tmp_path)}
    p=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1],env=env,capture_output=True,text=True,timeout=60)
    assert p.returncode==0,p.stdout+'\n'+p.stderr
