"""Enterprise 11 staging tests. Runs on disposable SQLite; never touches Railway or production."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

TEMP = tempfile.TemporaryDirectory(prefix="mezon11-staging-")
os.environ["DONCHI_DB_ENGINE"]="sqlite"
os.environ["DONCHI_DATA_DIR"]=TEMP.name
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from fastapi.testclient import TestClient

PASSWORD="TestOnly-MEZON11-Strong!123"
class Enterprise11Staging(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with server.connection(write=True) as db:
            db.execute("""INSERT INTO users(id,username,full_name,password_hash,role,store_id,active,created_at)
              VALUES(?,?,?,?,?,?,?,?)""",(server.uid(),"e11admin","Test Admin",
                 server.pwdhash(PASSWORD),"superadmin",None,1,server.now()))
        cls.admin=TestClient(server.app)
        assert cls.admin.post("/api/login",json={"username":"e11admin","password":PASSWORD}).status_code==200
        a=cls.admin.post("/api/stores",json={"name":"Testing Store A","owner_name":"Owner A",
            "username":"e11ownerA","password":PASSWORD,"plan":"Business"})
        b=cls.admin.post("/api/stores",json={"name":"Testing Store B","owner_name":"Owner B",
            "username":"e11ownerB","password":PASSWORD,"plan":"Business"})
        assert a.status_code==200,a.text
        assert b.status_code==200,b.text
        cls.a=a.json()["store_id"];cls.b=b.json()["store_id"]
        cls.owner=TestClient(server.app); cls.owner_b=TestClient(server.app)
        assert cls.owner.post("/api/login",json={"username":"e11ownerA","password":PASSWORD}).status_code==200
        assert cls.owner_b.post("/api/login",json={"username":"e11ownerB","password":PASSWORD}).status_code==200
    def ok(self,r,code=200):
        self.assertEqual(r.status_code,code,r.text[:1300])
        return r.json() if r.headers.get("content-type","").startswith("application/json") else {}
    def test_01_permissions_and_defaults(self):
        anon=TestClient(server.app)
        self.ok(anon.get("/api/enterprise11/overview"),401)
        self.ok(self.owner.get("/api/enterprise11/flags"),403)
        self.ok(self.owner.get("/api/enterprise11/advisor"),403)
        self.ok(self.owner.get("/api/enterprise11/reorder"),403)
        self.ok(self.owner.get("/api/enterprise11/recovery"),403)
        self.ok(self.admin.get("/api/enterprise11/overview"),403)
        d=self.ok(self.owner.get("/api/enterprise11/overview"))
        self.assertEqual(d["store_id"],self.a)
        self.assertFalse(any(d["enabled"].values()))
        self.assertEqual(self.ok(self.admin.get("/api/enterprise11/flags"))["default_enabled"],False)
    def test_02_store_scoping_and_flags(self):
        for flag in ("ai_advisor","multi_branch","cashflow","auto_reorder","risk_monitor","disaster_recovery"):
            self.ok(self.admin.put(f"/api/enterprise11/flags/{self.a}/{flag}",json={"enabled":True}))
        self.ok(self.owner_b.get("/api/enterprise11/branches"),403)
        self.ok(self.owner_b.get("/api/enterprise11/cashflow"),403)
        self.ok(self.owner_b.get("/api/enterprise11/risk"),403)
        self.ok(self.admin.put(f"/api/enterprise11/flags/{self.a}/not-real",json={"enabled":True}),422)
        self.ok(self.owner.put(f"/api/enterprise11/flags/{self.b}/cashflow",json={"enabled":True}),403)
        branch=self.ok(self.owner.post("/api/enterprise11/branches",json={"name":"Second Shop","address":"Test Street"}))
        self.assertTrue(branch["created"])
        self.assertEqual(len(self.ok(self.owner.get("/api/enterprise11/branches"))["items"]),1)
        self.ok(self.owner_b.get("/api/enterprise11/branches"),403)
        self.assertEqual(len(self.ok(self.owner.get("/api/enterprise11/advisor"))["items"]),1)
        self.assertEqual(self.ok(self.owner.get("/api/enterprise11/advisor"))["ai_model_connected"],False)
        self.assertIn("recorded_net",self.ok(self.owner.get("/api/enterprise11/cashflow")))
        self.assertEqual(self.ok(self.owner.get("/api/enterprise11/risk"))["return_count"],0)
        with server.connection() as db:
            self.assertEqual(int(db.execute("SELECT COUNT(*) FROM mezon11_branches WHERE store_id=?",(self.b,)).fetchone()[0]),0)
    def test_03_reorder_draft_audit_and_recovery(self):
        created=self.ok(self.owner.post("/api/products",json={
            "name":"Test Material","sku":"E11-PROD","unit":"dona","price":90000,
            "cost":55000,"stock":1,"min_stock":4}))
        pid=created["id"]
        rows=self.ok(self.owner.get("/api/enterprise11/reorder"))["items"]
        self.assertTrue(any(x["id"]==pid for x in rows))
        self.ok(self.owner.post("/api/enterprise11/reorder/proposals",json={"product_id":pid,"quantity":3}))
        self.ok(self.owner.post("/api/enterprise11/reorder/proposals",json={"product_id":pid,"quantity":-5}),422)
        self.ok(self.owner_b.post("/api/enterprise11/reorder/proposals",json={"product_id":pid,"quantity":3}),403)
        recovery=self.ok(self.admin.get("/api/enterprise11/recovery"))
        self.assertEqual(recovery["backup_status"],"not_verified")
        self.assertFalse(recovery["restore_enabled"])
        with server.connection() as db:
            n=db.execute("SELECT COUNT(*) FROM audit WHERE action='MEZON11_REORDER_PROPOSED' AND store_id=?",(self.a,)).fetchone()[0]
            self.assertEqual(n,1)

if __name__=="__main__":
    unittest.main(verbosity=2)
