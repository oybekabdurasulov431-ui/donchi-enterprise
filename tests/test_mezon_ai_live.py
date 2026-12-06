"""Isolated tenant, authorization and read-only metrics regression for MEZON Business AI."""
import os,sys,tempfile,unittest
from pathlib import Path
from datetime import datetime,timezone
TEMP=tempfile.TemporaryDirectory(prefix="mezon-ai-safe-")
os.environ["DONCHI_DATA_DIR"]=TEMP.name
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from fastapi.testclient import TestClient

class BusinessAiLiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=TestClient(server.app)
        cls.b=TestClient(server.app)
        cls.seller=TestClient(server.app)
        cls.anon=TestClient(server.app)
        cls.today=datetime.now(timezone.utc).isoformat(timespec="seconds")
        with server.connection(write=True) as db:
            for sid,name in (("a","First Store"),("b","Private Second Store")):
                db.execute("INSERT INTO stores(id,name,status,created_at) VALUES(?,?,?,?)",(sid,name,"active",server.now()))
            for name,role,store in (("owner_a","owner","a"),("owner_b","owner","b"),("seller_a","seller","a")):
                db.execute("INSERT INTO users(id,username,full_name,password_hash,role,store_id,active,created_at) VALUES(?,?,?,?,?,?,?,?)",
                           (server.uid(),name,name,server.pwdhash("Test-only-password_2026"),role,store,1,server.now()))
            db.execute("""INSERT INTO products(id,store_id,name,sku,unit,price,cost,stock,min_stock,active)
                        VALUES(?,?,?,?,?,?,?,?,?,1)""",
                       ("product_a","a","Yem A","YA","qop",90000,60000,2,4))
            db.execute("""INSERT INTO products(id,store_id,name,sku,unit,price,cost,stock,min_stock,active)
                        VALUES(?,?,?,?,?,?,?,?,?,1)""",
                       ("product_b","b","Secret product B","YB","dona",100000,50000,1,2))
            db.execute("""INSERT INTO sales(id,store_id,cashier_id,subtotal,cash_paid,card_paid,debt,method,client_id,created_at)
                        VALUES(?,?,?,?,?,?,?,?,?,?)""",
                        ("sale_a","a",db.execute("SELECT id FROM users WHERE username='owner_a'").fetchone()[0],90000,90000,0,0,"cash","client_a",server.now()))
            db.execute("""INSERT INTO sales(id,store_id,cashier_id,subtotal,cash_paid,card_paid,debt,method,client_id,created_at)
                        VALUES(?,?,?,?,?,?,?,?,?,?)""",
                        ("sale_b","b",db.execute("SELECT id FROM users WHERE username='owner_b'").fetchone()[0],1000000,1000000,0,0,"cash","client_b",server.now()))
        for client,username in ((cls.a,"owner_a"),(cls.b,"owner_b"),(cls.seller,"seller_a")):
            resp=client.post("/api/login",json={"username":username,"password":"Test-only-password_2026"})
            assert resp.status_code==200,resp.text

    def test_01_anonymous_denied(self):
        self.assertEqual(self.anon.get("/api/ai/live/summary").status_code,401)
        self.assertEqual(self.anon.get("/api/ai/live/low-stock").status_code,401)
    def test_02_seller_denied(self):
        self.assertEqual(self.seller.get("/api/ai/live/summary").status_code,403)
    def test_03_session_scoped_summary(self):
        a=self.a.get("/api/ai/live/summary")
        b=self.b.get("/api/ai/live/summary")
        self.assertEqual(a.status_code,200,a.text)
        self.assertEqual(b.status_code,200,b.text)
        self.assertEqual(a.json()["store"]["name"],"First Store")
        self.assertEqual(a.json()["today_sales_count"],1)
        self.assertEqual(a.json()["today_net_sales"],90000)
        self.assertEqual(b.json()["today_net_sales"],1000000)
        self.assertEqual(a.json()["low_stock_count"],1)
        self.assertTrue(a.json()["read_only"])
        self.assertNotIn("password",str(a.json()).lower())
    def test_04_cross_store_header_denied(self):
        response=self.a.get("/api/ai/live/summary",headers={"X-Store-ID":"b"})
        self.assertEqual(response.status_code,403,response.text)
    def test_05_low_stock_no_leakage(self):
        response=self.a.get("/api/ai/live/low-stock")
        self.assertEqual(response.status_code,200,response.text)
        names=[x["name"] for x in response.json()["items"]]
        self.assertEqual(names,["Yem A"])
        self.assertNotIn("Secret product B",str(response.json()))
        self.assertNotIn("cost",str(response.json()).lower())
    def test_06_status_protects_details(self):
        self.assertEqual(self.anon.get("/api/ai/live/status").status_code,401)
        status=self.a.get("/api/ai/live/status")
        self.assertEqual(status.status_code,200)
        self.assertEqual(status.json()["external_ai"],"not_connected")
    def test_07_browser_page_present(self):
        page=self.anon.get("/ai-live.html")
        self.assertEqual(page.status_code,200)
        self.assertIn("MEZON",page.text)
        self.assertIn("/api/ai/live/summary",page.text)
    def test_08_http_read_only(self):
        for path in ("/api/ai/live/summary","/api/ai/live/low-stock"):
            self.assertEqual(self.a.post(path,json={}).status_code,405)
    @classmethod
    def tearDownClass(cls):
        for client in (cls.a,cls.b,cls.seller,cls.anon):client.close()
        TEMP.cleanup()

if __name__=="__main__": unittest.main()
