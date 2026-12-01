"""MEZON Smart Sectors isolated integration: admin activation and kilyonka roll order."""
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class SectorTests(unittest.TestCase):
 def test_profiles_roll_orders_and_tenant_gates(self):
  with tempfile.TemporaryDirectory(prefix='mezon-sectors-') as folder:
   env={k:v for k,v in os.environ.items() if not k.startswith('RAILWAY_')}
   env.update(DONCHI_DATA_DIR=folder,DONCHI_DB_ENGINE='sqlite')
   env.pop('DATABASE_URL',None)
   script=textwrap.dedent("""
    import uuid
    from fastapi.testclient import TestClient
    import server
    def ok(r,status=200):
     assert r.status_code==status,(r.status_code,r.text[:1800])
     return r.json()
    with server.connection(write=True) as db:
     db.execute("INSERT INTO users(id,username,full_name,password_hash,role,store_id,active,created_at) VALUES(?,?,?,?,?,?,?,?)",
       (server.uid(),'adminsector','Test Administrator',server.pwdhash('Admin_Only_2026!'),'superadmin',None,1,server.now()))
    admin=TestClient(server.app)
    ok(admin.post('/api/login',json={'username':'adminsector','password':'Admin_Only_2026!'}))
    profiles=ok(admin.get('/api/v11/platform/sectors'))['profiles']
    assert len(profiles)==10
    for key in ('veterinary','agroshop','plumbing','furniture_workshop','tyres','appliances','flowers','confectionery','carpets','kilyonka'):
     assert key in profiles
    a=ok(admin.post('/api/stores',json={'name':'Kilyonka Sex','store_type':'kilyonka',
          'username':'rollowner','owner_name':'Rulon Owner','password':'Owner_Only_2026!'}))['store_id']
    b=ok(admin.post('/api/stores',json={'name':'Mebel Sex','store_type':'furniture_workshop',
          'username':'mebelowner','owner_name':'Mebel Owner','password':'Owner_Only_2026!'}))['store_id']
    platform=ok(admin.get('/api/bootstrap'))['data']['platform']
    ka=next(s for s in platform if s['id']==a)
    assert ka['store_type']=='kilyonka'
    assert 'metr' in ka['units'] and ka['sector']['features']['sector_cutting']
    owner=TestClient(server.app)
    other=TestClient(server.app)
    ok(owner.post('/api/login',json={'username':'rollowner','password':'Owner_Only_2026!'}))
    ok(other.post('/api/login',json={'username':'mebelowner','password':'Owner_Only_2026!'}))
    assert ok(owner.get('/api/bootstrap'))['data']['sector']['label']=='Kilyonka sexi'
    ok(owner.post('/api/products',json={'name':'Kilyonka rulon','sku':'ROLL-1','unit':'rulon',
      'price':0,'cost':10000,'stock':10,'min_stock':1}))
    ok(owner.post('/api/products',json={'name':'Yomon birlik','sku':'BAD-1','unit':'qop',
      'price':0,'cost':1,'stock':1}),422)
    body={'kind':'Kilyonka kesish','customer_name':'Buyurtmachi','description':'1-rolik',
      'quantity':2,'unit':'metr','length_m':4,'width_m':1.5,'thickness_mm':0.3,
      'roll_code':'R-100','total':300000,'advance':50000}
    ok(owner.post('/api/v11/sector/orders',json={**body,'length_m':None}),422)
    job=ok(owner.post('/api/v11/sector/orders',json=body))['id']
    items=ok(owner.get('/api/v11/sector/orders'))['items']
    assert len(items)==1 and items[0]['roll_code']=='R-100'
    assert items[0]['width_m']==1.5
    assert ok(other.get('/api/v11/sector/orders'))['items']==[]
    ok(other.put('/api/v11/sector/orders/'+job+'/status',json={'status':'ready'}),404)
    ok(owner.put('/api/v11/sector/orders/'+job+'/status',json={'status':'in_progress'}))
    ok(owner.put('/api/v11/sector/orders/'+job+'/status',json={'status':'ready'}))
    ok(owner.put('/api/v11/sector/orders/'+job+'/status',json={'status':'completed'}))
    ok(owner.put('/api/v11/sector/orders/'+job+'/status',json={'status':'new'}),409)
    ok(owner.put('/api/v11/platform/stores/'+a+'/sectors',
       json={'features':{'sector_orders':False}},status=403)
    flags={k:True for k in ka['sector']['available_features']}
    flags['sector_cutting']=False
    ok(admin.put('/api/v11/platform/stores/'+a+'/sectors',json={'features':flags}))
    ok(owner.post('/api/v11/sector/orders',json=body),403)
    flags['sector_orders']=False
    ok(admin.put('/api/v11/platform/stores/'+a+'/sectors',json={'features':flags}))
    assert ok(owner.get('/api/v11/sector/config'))['features']['sector_orders'] is False
    ok(owner.get('/api/v11/sector/orders'),403)
    assert ok(other.get('/api/v11/sector/config'))['store_type']=='furniture_workshop'
    with server.connection() as db:
     assert db.execute('SELECT COUNT(*) FROM sector_orders WHERE store_id=?',(a,)).fetchone()[0]==1
   """)
   result=subprocess.run([sys.executable,'-c',script],cwd=ROOT,env=env,
      capture_output=True,text=True,timeout=80)
   self.assertEqual(result.returncode,0,result.stdout+'\n'+result.stderr)
if __name__=='__main__':unittest.main()
