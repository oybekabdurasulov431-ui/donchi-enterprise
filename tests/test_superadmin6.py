"""Disposable MEZON Super Admin 6.0 integration checks. Never touches production."""
import os,subprocess,sys,tempfile,textwrap,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SCRIPT=textwrap.dedent("""
from fastapi.testclient import TestClient
import server
def check(r,status=200):
 assert r.status_code==status,(r.status_code,r.text[:1800])
 return r.json()
with server.connection(write=True) as db:
 db.execute("INSERT INTO users(id,username,full_name,password_hash,role,store_id,active,created_at) VALUES(?,?,?,?,?,?,?,?)",
 (server.uid(),'sa6-root','SA6 Admin',server.pwdhash('IsolatedStrongPass2026!'),'superadmin',None,1,server.now()))
root=TestClient(server.app)
check(root.post('/api/login',json={'username':'sa6-root','password':'IsolatedStrongPass2026!'}))
def shop(name,kind):
 r=check(root.post('/api/stores',json={'name':name,'store_type':kind,'username':name,
   'owner_name':name,'password':'SafeOwnerPass2026!','plan':'Business'}))
 return r['store_id']
sid1=shop('sa6shop1','kilyonka')
sid2=shop('sa6shop2','feed')
owner=TestClient(server.app)
check(owner.post('/api/login',json={'username':'sa6shop1','password':'SafeOwnerPass2026!'}))
other=TestClient(server.app)
check(other.post('/api/login',json={'username':'sa6shop2','password':'SafeOwnerPass2026!'}))
# MEZON UI8: server search and timeline remain tenant and role scoped.
with server.connection(write=True) as db:
 db.execute("INSERT INTO products(id,store_id,name,sku,unit,price,cost,stock,min_stock,active,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
  ('ui8-p1',sid1,'Unique-Ombor-Alpha','ui8-sku-a','dona',100,60,5,1,1,server.now()))
 db.execute("INSERT INTO products(id,store_id,name,sku,unit,price,cost,stock,min_stock,active,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
  ('ui8-p2',sid2,'Unique-Ombor-Beta','ui8-sku-b','dona',100,60,5,1,1,server.now()))
 db.execute("INSERT INTO customers(id,store_id,name,phone,address,created_at) VALUES(?,?,?,?,?,?)",
  ('ui8-c1',sid1,'UI8-Mijoz-A','+998903333333','Denov',server.now()))
 db.execute("INSERT INTO customers(id,store_id,name,phone,address,created_at) VALUES(?,?,?,?,?,?)",
  ('ui8-c2',sid2,'UI8-Mijoz-B','+998904444444','Denov',server.now()))
 db.execute("INSERT INTO audit(id,store_id,user_id,username,action,details,created_at) VALUES(?,?,?,?,?,?,?)",
  ('ui8-a1',sid1,None,'shop-one','UI8_STORE_ONE','{}',server.now()))
 db.execute("INSERT INTO audit(id,store_id,user_id,username,action,details,created_at) VALUES(?,?,?,?,?,?,?)",
  ('ui8-a2',sid2,None,'shop-two','UI8_STORE_TWO','{}',server.now()))
assert any(x['title']=='Unique-Ombor-Alpha' for x in check(owner.get('/api/v16/search?q=Unique-Ombor'))['items'])
assert not any(x['title']=='Unique-Ombor-Beta' for x in check(owner.get('/api/v16/search?q=Unique-Ombor'))['items'])
assert any(x['title']=='Unique-Ombor-Beta' for x in check(other.get('/api/v16/search?q=Unique-Ombor'))['items'])
check(owner.get('/api/v16/search?q=Unique-Ombor',headers={'X-Store-ID':sid2}),403)
assert check(root.get('/api/v16/search?q=sa6shop'))['items'][0]['kind']=='Do‘kon'
assert check(owner.get('/api/v16/activity'))['items'][0]['action']=='UI8_STORE_ONE'
assert not any(x['action']=='UI8_STORE_TWO' for x in check(owner.get('/api/v16/activity'))['items'])
check(root.get('/api/v16/activity'),403)
prefix='/api/v14'
overview=check(root.get(prefix+'/superadmin/overview'))
assert overview['totals']['stores']==2
assert overview['listed_stores']==2 and overview['stores_truncated'] is False
assert overview['totals']['active']==2 and overview['totals']['users']==2
assert overview['billing_integrated']==False
check(owner.get(prefix+'/superadmin/overview'),403)
check(other.get(prefix+'/superadmin/stores/'+sid1),403)
profiles=check(root.get(prefix+'/superadmin/profiles'))
assert 'kilyonka' in profiles['profiles'] and 'feed' in profiles['profiles']
assert 'metr' in profiles['profiles']['kilyonka']['units']
store=check(root.get(prefix+'/superadmin/stores/'+sid1))
assert store['store']['name']=='sa6shop1'
assert store['type']=='kilyonka'
assert len(store['users'])==1
assert 'password_hash' not in str(store)
assert store['sector']['supported'] is True
assert check(root.get(prefix+'/superadmin/health'))['database_reachable'] is True
check(owner.get(prefix+'/superadmin/health'),403)
check(owner.get(prefix+'/superadmin/notifications'),403)
alerts=check(root.get(prefix+'/superadmin/notifications'))
assert alerts['unread']==0 and alerts['items']==[]
with server.connection(write=True) as db:
 db.execute("INSERT INTO demo_inquiries(id,name,phone,business,city,status,created_at) VALUES(?,?,?,?,?,?,?)",
 ('lead-test-1','Test Customer','+998901234567','Metall','Denov','new',server.now()))
 db.execute("INSERT INTO demo_inquiries(id,name,phone,business,city,status,created_at) VALUES(?,?,?,?,?,?,?)",
 ('lead-test-2','Test Customer2','+998901234568','Yem','Denov','new',server.now()))
 db.execute("INSERT INTO demo_inquiries(id,name,phone,business,city,status,created_at) VALUES(?,?,?,?,?,?,?)",
 ('lead-test-3','Test Customer3','+998901234569','Yem','Denov','new',server.now()))
assert check(root.get(prefix+'/superadmin/notifications'))['unread']==3
check(root.post(prefix+'/superadmin/notifications/demo/lead-test-1/read',json={}))
assert check(root.get(prefix+'/superadmin/notifications'))['unread']==2
check(owner.post(prefix+'/superadmin/notifications/read-all',json={}),403)
assert check(root.post(prefix+'/superadmin/notifications/read-all',json={}))['marked']==2
assert check(root.get(prefix+'/superadmin/notifications'))['unread']==0

receipt={'store_id':sid1,'amount':99000,'method':'bank','reference':'BANK-0061','note':'manual',
         'paid_on':'2026-12-02'}
one=check(root.post(prefix+'/superadmin/billing',json=receipt))
assert one['subscription_extended'] is False
check(root.post(prefix+'/superadmin/billing',json=receipt),409)
check(owner.post(prefix+'/superadmin/billing',json={**receipt,'reference':'BAD-001'}),403)
overview=check(root.get(prefix+'/superadmin/overview'))
assert overview['receipts']['total']==99000
assert overview['receipts']['count']==1
store=check(root.get(prefix+'/superadmin/stores/'+sid1))
assert len(store['receipts'])==1
assert check(root.get(prefix+'/superadmin/stores/'+sid2))['receipts']==[]
check(owner.post(prefix+'/support/tickets',json={'store_id':sid2,'subject':'Not ours','description':'Cross-tenant access'}),403)
ticket=check(owner.post(prefix+'/support/tickets',json={'store_id':sid1,'subject':'Printer muammosi','description':'Test issue'}))['id']
check(other.put(prefix+'/superadmin/tickets/'+ticket,json={'status':'closed'}),403)
tickets=check(root.get(prefix+'/superadmin/tickets'))['items']
assert len(tickets)==1 and tickets[0]['store_id']==sid1
check(root.put(prefix+'/superadmin/tickets/'+ticket,json={'status':'in_progress','note':'Tekshirilmoqda'}))
assert check(root.get(prefix+'/superadmin/tickets'))['items'][0]['status']=='in_progress'
check(root.post(prefix+'/superadmin/support-access',json={'store_id':sid1,'reason':'Diagnostic audit only','minutes':15}))
access=check(root.post(prefix+'/superadmin/support-access',json={'store_id':sid2,'reason':'Read only for support','minutes':10}))
assert access['impersonation']==False
with server.connection() as db:
 assert db.execute('SELECT COUNT(*) FROM sa6_billing_receipts WHERE store_id=?',(sid1,)).fetchone()[0]==1
 assert db.execute('SELECT COUNT(*) FROM sa6_support_tickets WHERE store_id=?',(sid1,)).fetchone()[0]==1
 assert db.execute('SELECT COUNT(*) FROM sa6_support_tickets WHERE store_id=?',(sid2,)).fetchone()[0]==0
 assert db.execute('SELECT COUNT(*) FROM audit WHERE action=?',('SA6_MANUAL_BILLING_RECEIPT',)).fetchone()[0]==1
settings=check(root.get('/api/platform-admin/settings'))
assert settings['monitor']['mode'] in ('PostgreSQL','SQLite (doimiy saqlash tasdiqlanmagan)')
assert settings['monitor']['integrity_check'] in ('connection_ok','ok')
if server.DB_ENGINE=='postgres':
 check(root.get('/api/platform-admin/backup'),409)
""")
class SuperAdminSixTest(unittest.TestCase):
 def test_sqlite_or_disposable_postgres(self):
  with tempfile.TemporaryDirectory(prefix='sa6-tests-') as directory:
   env={k:v for k,v in os.environ.items() if not k.startswith('RAILWAY_')}
   env.pop('DATABASE_URL',None)
   env['DONCHI_DATA_DIR']=directory
   if os.environ.get('SA6_ISOLATED_POSTGRES')=='1':
    url=os.environ.get('SA6_TEST_DATABASE_URL','')
    assert '127.0.0.1:5432/sa6_test' in url,'Unsafe Postgres target'
    env.update(DONCHI_DB_ENGINE='postgres',DATABASE_URL=url,
     DONCHI_SESSION_SECRET='tests-only-session-secret-'+('x'*80))
   else:env['DONCHI_DB_ENGINE']='sqlite'
   r=subprocess.run([sys.executable,'-c',SCRIPT],cwd=ROOT,env=env,capture_output=True,text=True,timeout=100)
   self.assertEqual(r.returncode,0,r.stdout+'\n'+r.stderr)
if __name__=='__main__':unittest.main()
