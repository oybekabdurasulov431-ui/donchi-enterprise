"""Regression for Kilyonka Pro: disposable database, no production resources."""
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

class KilyonkaProTests(unittest.TestCase):
    def test_roll_cut_idempotency_tenant_isolation_and_flags(self):
        with tempfile.TemporaryDirectory(prefix="kilyonka-pro-") as directory:
            env={k:v for k,v in os.environ.items() if not k.startswith("RAILWAY_")}
            env.update(DONCHI_DB_ENGINE="sqlite",DONCHI_DATA_DIR=directory)
            env.pop("DATABASE_URL",None)
            program=textwrap.dedent("""
                from fastapi.testclient import TestClient
                import server
                def check(r,status=200):
                    assert r.status_code==status,(r.status_code,r.text[:1300])
                    return r.json()
                with server.connection(write=True) as db:
                    db.execute("INSERT INTO users(id,username,full_name,password_hash,role,store_id,active,created_at) VALUES(?,?,?,?,?,?,?,?)",
                      (server.uid(),'adminroll','Administrator',server.pwdhash('OnlyForTests2026!'),'superadmin',None,1,server.now()))
                admin=TestClient(server.app)
                check(admin.post('/api/login',json={'username':'adminroll','password':'OnlyForTests2026!'}))
                def shop(name,login,kind):
                    return check(admin.post('/api/stores',json={'name':name,'username':login,
                       'owner_name':name,'password':'OwnerForTests2026!','store_type':kind}))['store_id']
                k1=shop('Roll sex 1','kilyonka1','kilyonka')
                k2=shop('Roll sex 2','kilyonka2','kilyonka')
                normal=shop('Yem shop','feedroll','feed')
                def owner(login):
                    c=TestClient(server.app)
                    check(c.post('/api/login',json={'username':login,'password':'OwnerForTests2026!'}))
                    return c
                one=owner('kilyonka1');two=owner('kilyonka2');feed=owner('feedroll')
                assert check(one.get('/api/bootstrap'))['data']['store_type']=='kilyonka'
                assert check(feed.get('/api/bootstrap'))['data']['store_type']=='feed'
                check(feed.get('/api/v12/kilyonka/rolls'),403)
                roll={'code':'R-100','batch':'B-01','length_m':100,'width_m':1.5,
                  'thickness_mm':0.25,'weight_kg':10,'color':'oq','cost_total':200000,'source':'received'}
                r1=check(one.post('/api/v12/kilyonka/rolls',json=roll))['id']
                check(one.post('/api/v12/kilyonka/rolls',json=roll),409)
                r2=check(two.post('/api/v12/kilyonka/rolls',json=roll))['id']
                assert r1!=r2
                assert len(check(one.get('/api/v12/kilyonka/rolls'))['items'])==1
                assert len(check(two.get('/api/v12/kilyonka/rolls'))['items'])==1
                cut={'roll_id':r1,'length_m':25,'note':'mijoz buyurtmasi','client_id':'cut-once-001'}
                first=check(one.post('/api/v12/kilyonka/cuts',json=cut))
                assert first['remaining_m']==75
                assert first['area_m2']==37.5
                assert first['estimated_cost']==50000
                assert check(one.post('/api/v12/kilyonka/cuts',json=cut))['idempotent']
                check(two.post('/api/v12/kilyonka/cuts',json={**cut,'client_id':'cut-other-001'}),404)
                check(one.post('/api/v12/kilyonka/cuts',json={**cut,'client_id':'cut-excess-001','length_m':90}),409)
                assert check(one.get('/api/v12/kilyonka/rolls'))['items'][0]['remaining_m']==75
                assert check(two.get('/api/v12/kilyonka/rolls'))['items'][0]['remaining_m']==100
                check(one.post('/api/v12/kilyonka/quality',json={'roll_id':r1,'result':'pass','note':'sifatli'}))
                assert len(check(one.get('/api/v12/kilyonka/quality'))['items'])==1
                check(two.post('/api/v12/kilyonka/quality',json={'roll_id':r1,'result':'reject','note':'yoq'}),404)
                assert check(feed.get('/api/bootstrap'))['data']['sector']['supported'] is False
                with server.connection() as db:
                    assert db.execute('SELECT COUNT(*) FROM kilyonka_cuts WHERE store_id=?',(k1,)).fetchone()[0]==1
                    assert db.execute('SELECT COUNT(*) FROM kilyonka_quality WHERE store_id=?',(k1,)).fetchone()[0]==1
                config=check(admin.get('/api/bootstrap'))['data']['platform']
                settings=next(s['sector'] for s in config if s['id']==k1)
                flags={k:True for k in settings['available_features']}
                flags['sector_cutting']=False
                flags['sector_quality']=False
                check(admin.put('/api/v11/platform/stores/'+k1+'/sectors',json={'features':flags}))
                check(one.post('/api/v12/kilyonka/cuts',json={**cut,'client_id':'cut-disabled-001'}),403)
                check(one.get('/api/v12/kilyonka/quality'),403)
                assert check(two.get('/api/v12/kilyonka/rolls'))['items'][0]['remaining_m']==100
            """)
            result=subprocess.run([sys.executable,"-c",program],cwd=ROOT,env=env,
                                  capture_output=True,text=True,timeout=80)
            self.assertEqual(result.returncode,0,result.stdout+"\n"+result.stderr)
if __name__=="__main__":unittest.main()
