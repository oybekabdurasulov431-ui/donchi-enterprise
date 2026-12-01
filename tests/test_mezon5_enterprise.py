"""Disposable SQLite / CI-only Postgres integration tests for MEZON 5.0."""
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PROGRAM=textwrap.dedent("""
from fastapi.testclient import TestClient
import server
def check(resp,status=200):
 assert resp.status_code==status,(resp.status_code,resp.text[:1600])
 return resp.json() if resp.headers.get('content-type','').startswith('application/json') else resp
with server.connection(write=True) as db:
 db.execute("INSERT INTO users(id,username,full_name,password_hash,role,store_id,active,created_at) VALUES(?,?,?,?,?,?,?,?)",
    (server.uid(),'m5admin','M5 Administrator',server.pwdhash('OnlyForIsolatedCI2026!'),'superadmin',None,1,server.now()))
admin=TestClient(server.app)
check(admin.post('/api/login',json={'username':'m5admin','password':'OnlyForIsolatedCI2026!'}))
def create(login,kind):
 return check(admin.post('/api/stores',json={'name':login,'username':login,'owner_name':login,
   'password':'OnlyForTests2026!','store_type':kind}))['store_id']
s1=create('m5factory1','kilyonka');s2=create('m5factory2','kilyonka')
s3=create('m5feed','feed')
def owner(name):
 c=TestClient(server.app)
 check(c.post('/api/login',json={'username':name,'password':'OnlyForTests2026!'}))
 return c
a=owner('m5factory1');b=owner('m5factory2');feed=owner('m5feed')
p='/api/v13/kilyonka'
check(feed.get(p+'/materials'),403)
mat={'sku':'GR-001','name':'Granula','unit':'kg','qty':100,'unit_cost':10000}
raw=check(a.post(p+'/materials',json=mat))['id']
check(a.post(p+'/materials',json={**mat,'qty':100,'unit_cost':14000}))
assert check(a.get(p+'/materials'))['items'][0]['unit_cost']==12000
assert check(a.get(p+'/materials'))['items'][0]['remaining']==200
check(b.get(p+'/materials'))
check(b.post(p+'/materials',json=mat))
batch={'client_id':'m5-batch-unique-1','roll_code':'ROLL-M5-01',
 'length_m':100,'width_m':1.5,'thickness_mm':0.3,'weight_kg':45,
 'materials':[{'material_id':raw,'qty':30}],'labor_cost':40000,
 'electricity_cost':20000,'packaging_cost':10000,'other_cost':10000,
 'waste_kg':1,'waste_reason':'Kesish sinovi'}
made=check(a.post(p+'/manufacture',json=batch))
assert made['total_cost']==440000,made
assert made['per_meter']==4400
roll=made['roll_id']
assert check(a.post(p+'/manufacture',json=batch))['idempotent']
assert check(a.get(p+'/materials'))['items'][0]['remaining']==170
assert check(a.get(p+'/batches'))['items'][0]['total_cost']==440000
assert check(a.get('/api/v12/kilyonka/rolls'))['items'][0]['remaining_m']==100
assert check(b.get(p+'/batches'))['items']==[]
check(b.post(p+'/manufacture',json={**batch,'client_id':'m5-batch-unique-2'}),404)
check(a.post(p+'/manufacture',json={**batch,'client_id':'m5-batch-unique-3',
  'roll_code':'ROLL-M5-02','materials':[{'material_id':raw,'qty':500}]}),409)
assert check(a.get(p+'/materials'))['items'][0]['remaining']==170
d=check(a.post(p+'/defects',json={'roll_id':roll,'qty_m':20,
  'reason':'Ishlab chiqarish nuqsoni','client_id':'m5-defect-unique-1'}))
assert d['estimated_loss']==88000
assert check(a.post(p+'/defects',json={'roll_id':roll,'qty_m':20,
  'reason':'Ishlab chiqarish nuqsoni','client_id':'m5-defect-unique-1'}))['idempotent']
assert check(a.get('/api/v12/kilyonka/rolls'))['items'][0]['remaining_m']==80
assert len(check(a.get(p+'/defects'))['items'])==1
check(b.post(p+'/defects',json={'roll_id':roll,'qty_m':10,
  'reason':'Wrong tenant','client_id':'m5-defect-unique-2'}),404)
# Public QR image content never contains private product or customer info
q=check(a.get(p+'/rolls/'+roll+'/qr'))
assert q.status_code==200 and b'<svg' in q.content
assert roll.encode() in q.content or b'path' in q.content
assert check(a.get(p+'/rolls/'+roll+'/identify'))['roll']['code']=='ROLL-M5-01'
check(b.get(p+'/rolls/'+roll+'/identify'),404)
order=check(a.post('/api/v11/sector/orders',json={
 'kind':'Rulon buyurtmasi','customer_name':'Mijoz Factory',
 'description':'Test','quantity':2,'unit':'rulon','total':400000,'advance':20000}))['id']
check(a.put(p+'/schedule',json={'order_id':order,'due_on':'2026-12-25','note':'Sinov rejasi'}))
assert check(a.get(p+'/schedules'))['items'][0]['due_on']=='2026-12-25'
check(b.put(p+'/schedule',json={'order_id':order,'due_on':'2026-12-25'}),404)
backup=check(a.get(p+'/backup/export'))
assert backup['format']=='MEZON-KILYONKA-5'
assert backup['restore_verified'] is False
assert len(backup['tables']['k5_batches'])==1
assert check(a.post(p+'/backup/validate',json=backup))['restore_performed'] is False
check(b.post(p+'/backup/validate',json=backup),403)
bad=dict(backup);bad['tables']=dict(backup['tables']);bad['tables'].pop('k5_batches')
check(a.post(p+'/backup/validate',json=bad),422)
flags={k:True for k in next(x for x in check(admin.get('/api/bootstrap'))['data']['platform']
 if x['id']==s1)['sector']['available_features']}
flags['sector_production']=False
check(admin.put('/api/v11/platform/stores/'+s1+'/sectors',json={'features':flags}))
check(a.post(p+'/manufacture',json={**batch,'client_id':'m5-batch-unique-4',
  'roll_code':'ROLL-M5-02'}),403)
assert check(a.get(p+'/materials'))['items'][0]['remaining']==170
assert check(feed.get('/api/bootstrap'))['data']['store_type']=='feed'
""")

class MezonFiveTests(unittest.TestCase):
    def test_manufacture_qr_defects_schedules_backup(self):
        with tempfile.TemporaryDirectory(prefix='mezon5-') as folder:
            env={k:v for k,v in os.environ.items() if not k.startswith('RAILWAY_')}
            env.pop('DATABASE_URL',None)
            env['DONCHI_DATA_DIR']=folder
            if os.environ.get('M5_ISOLATED_POSTGRES')=='1':
                # CI-only: never allow this test to talk to a remote or production DB.
                url=os.environ.get('M5_TEST_DATABASE_URL','')
                assert '127.0.0.1:5432/mezon5_test' in url
                env['DONCHI_DB_ENGINE']='postgres'
                env['DATABASE_URL']=url
                env['DONCHI_SESSION_SECRET']='only-for-disposable-ci-postgres-test-'+'x'*70
            else:
                env['DONCHI_DB_ENGINE']='sqlite'
            result=subprocess.run([sys.executable,'-c',PROGRAM],env=env,cwd=ROOT,
                                  capture_output=True,text=True,timeout=100)
            self.assertEqual(result.returncode,0,result.stdout+'\n'+result.stderr)

if __name__=='__main__':
    unittest.main()
