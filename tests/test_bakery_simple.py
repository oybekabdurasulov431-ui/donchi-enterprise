"""Qandolat sexi isolated regression: existing MEZON POS preserved, no cross-store journal access."""
import os, subprocess, sys, tempfile, textwrap, unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

class BakerySimpleTests(unittest.TestCase):
    def test_tenant_role_and_existing_pos(self):
        with tempfile.TemporaryDirectory(prefix='mezon-bakery-') as directory:
            env={k:v for k,v in os.environ.items() if not k.startswith('RAILWAY_')}
            env.update(DONCHI_DATA_DIR=directory,DONCHI_DB_ENGINE='sqlite')
            env.pop('DATABASE_URL',None)
            program=textwrap.dedent("""
                import uuid
                from fastapi.testclient import TestClient
                import server
                def ok(r,code=200):
                    assert r.status_code==code,(r.status_code,r.text[:1500])
                    return r.json()
                with server.connection(write=True) as db:
                    db.execute('INSERT INTO users(id,username,full_name,password_hash,role,store_id,active,created_at) VALUES(?,?,?,?,?,?,?,?)',
                        (server.uid(),'bakery-admin','Test Admin',server.pwdhash('Test-Admin-2026!'),'superadmin',None,1,server.now()))
                admin=TestClient(server.app)
                ok(admin.post('/api/login',json={'username':'bakery-admin','password':'Test-Admin-2026!'}))
                ids=[]
                for name,typ in [('Baker 1','confectionery'),('Baker 2','confectionery'),('Feed Store','feed')]:
                    n=len(ids)+1
                    sid=ok(admin.post('/api/stores',json={'name':name,'username':'bakerowner'+str(n),'owner_name':'Owner '+str(n),
                        'password':'Test-Owner-2026!','store_type':typ}))['store_id']
                    client=TestClient(server.app)
                    ok(client.post('/api/login',json={'username':'bakerowner'+str(n),'password':'Test-Owner-2026!'}))
                    ids.append((sid,client))
                (sid,baker),(sid2,other),(feedid,feed)=ids
                assert ok(baker.get('/api/bootstrap'))['data']['store_type']=='confectionery'
                assert ok(feed.get('/api/bootstrap'))['data']['store_type']=='feed'
                assert ok(baker.get('/api/v16/bakery/summary'))['items']==[]
                ok(feed.get('/api/v16/bakery/summary'),403)
                product=ok(baker.post('/api/products',json={'name':'Keks','sku':'KEKS-001','unit':'dona','price':2500,'cost':1500,'stock':20,'min_stock':2}))['id']
                customer=ok(baker.post('/api/customers',json={'name':'Ali aka do‘koni'}))['id']
                ok(baker.post('/api/v16/bakery/journal',json={'kind':'production','product_id':product,'quantity':15,'unit':'dona','note':'Bugun pishirildi'}),201)
                ok(baker.post('/api/v16/bakery/journal',json={'kind':'delivery','product_id':product,'customer_id':customer,
                    'quantity':7,'unit':'dona','amount':17500}),201)
                ok(baker.post('/api/v16/bakery/journal',json={'kind':'tray_out','customer_id':customer,'quantity':3,'unit':'patnis'}),201)
                ok(baker.post('/api/v16/bakery/journal',json={'kind':'tray_in','customer_id':customer,'quantity':1,'unit':'patnis'}),201)
                ok(baker.post('/api/v16/bakery/journal',json={'kind':'delivery','product_id':product,'quantity':1}),422)
                ok(other.post('/api/v16/bakery/journal',json={'kind':'delivery','product_id':product,'customer_id':customer,'quantity':1}),404)
                assert not ok(other.get('/api/v16/bakery/summary'))['items']
                check=ok(baker.get('/api/v16/bakery/summary'))
                assert len(check['items'])==4,check
                assert check['tray_net_recent']==2,check
                # Registering a journal must not unexpectedly double-count any business ledgers.
                snap=ok(baker.get('/api/bootstrap'))['data']
                assert snap['products'][0]['stock']==20,snap['products']
                assert snap['stats']['revenue']==0 and snap['stats']['debt']==0,snap['stats']
                ok(baker.post('/api/shifts/open',json={'opening_cash':200000}))
                sale=ok(baker.post('/api/sales',json={'client_id':str(uuid.uuid4()),'customer_id':customer,'lines':[{'product_id':product,'qty':2,'unit_price':2500}],'cash_paid':2500,'card_paid':0}))
                after=ok(baker.get('/api/bootstrap'))['data']
                assert after['products'][0]['stock']==18,after['products']
                assert after['stats']['debt']==2500,after['stats']
                assert ok(baker.get('/api/v16/bakery/summary'))['items'][0]['kind'] in ('tray_in','tray_out')
                print('Bakery profile + existing POS integration OK')
            """)
            run=subprocess.run([sys.executable,'-c',program],cwd=ROOT,env=env,text=True,
                               capture_output=True,timeout=120)
            self.assertEqual(run.returncode,0,run.stdout+'\n'+run.stderr)
