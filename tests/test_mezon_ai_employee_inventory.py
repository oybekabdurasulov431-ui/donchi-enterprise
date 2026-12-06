"""MEZON AI Employee integration: isolated permission and catalog tests."""
import os,sys,tempfile,unittest
from pathlib import Path
TMP=tempfile.TemporaryDirectory(prefix="mezon-agent-inventory-")
os.environ["DONCHI_DATA_DIR"]=TMP.name
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from fastapi.testclient import TestClient

class InventoryAiTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.one=TestClient(server.app)
  cls.two=TestClient(server.app)
  cls.seller=TestClient(server.app)
  cls.anon=TestClient(server.app)
  with server.connection(write=True) as db:
   for sid,name in (("shop-one","First shop"),("shop-two","Second shop")):
    db.execute("INSERT INTO stores(id,name,status,created_at) VALUES(?,?,?,?)",(sid,name,"active",server.now()))
   for login,role,sid in (("owner_one","owner","shop-one"),("owner_two","owner","shop-two"),("seller_one","seller","shop-one")):
    db.execute("INSERT INTO users(id,username,full_name,password_hash,role,store_id,active,created_at) VALUES(?,?,?,?,?,?,?,?)",(server.uid(),login,login,server.pwdhash("InventoryTest-2026!"),role,sid,1,server.now()))
   for data in [
     ("pa","shop-one","Premium Yem 50 kg","YEM50","qop",120000,95000,18,2),
     ("pb","shop-two","Private Yem 50 kg","YEM50","qop",95000,85000,11,1),
     ("pc","shop-one","Hidden Product","PRIV","dona",0,0,1,1)
    ]:
    db.execute("INSERT INTO products(id,store_id,name,sku,unit,price,cost,stock,min_stock) VALUES(?,?,?,?,?,?,?,?,?)",data)
  for client,name in ((cls.one,"owner_one"),(cls.two,"owner_two"),(cls.seller,"seller_one")):
   r=client.post("/api/login",json={"username":name,"password":"InventoryTest-2026!"})
   assert r.status_code==200,r.text
 @classmethod
 def tearDownClass(cls):
  for client in (cls.one,cls.two,cls.seller,cls.anon):client.close()
  TMP.cleanup()
 def test_01_anonymous_is_denied(self):
  self.assertEqual(self.anon.get("/api/ai-employee/inventory?q=yem").status_code,401)
 def test_02_seller_is_denied(self):
  self.assertEqual(self.seller.get("/api/ai-employee/inventory?q=yem").status_code,403)
 def test_03_tenant_isolation(self):
  r=self.one.get("/api/ai-employee/inventory?q=yem")
  self.assertEqual(r.status_code,200,r.text)
  self.assertEqual([z["name"] for z in r.json()["items"]],["Premium Yem 50 kg"])
  self.assertNotIn("Private Yem",r.text)
  self.assertNotIn("95000",r.text)
  s=self.two.get("/api/ai-employee/inventory?q=yem")
  self.assertEqual(s.status_code,200,s.text)
  self.assertEqual([z["name"] for z in s.json()["items"]],["Private Yem 50 kg"])
 def test_04_injected_store_header_denied(self):
  r=self.one.get("/api/ai-employee/inventory?q=yem",headers={"X-Store-ID":"shop-two"})
  self.assertEqual(r.status_code,403)
 def test_05_cost_not_exposed(self):
  r=self.one.get("/api/ai-employee/inventory?q=Premium")
  self.assertEqual(r.status_code,200,r.text)
  self.assertEqual(r.json()["items"][0]["price"],120000)
  self.assertEqual(r.json()["items"][0]["stock"],18)
  self.assertNotIn("cost",r.text.lower())
 def test_06_url_wildcards_literal(self):
  r=self.one.get("/api/ai-employee/inventory?q=%25%5F")
  self.assertEqual(r.status_code,200,r.text)
  self.assertEqual(r.json()["items"],[])
 def test_07_post_denied(self):
  self.assertEqual(self.one.post("/api/ai-employee/inventory?q=yem").status_code,405)
 def test_08_page_is_available(self):
  r=self.anon.get("/ai-employee.html")
  self.assertEqual(r.status_code,200,r.text)
  self.assertIn("inventory_lookup",r.text)
  self.assertIn("/api/ai-employee/inventory",r.text)
if __name__=="__main__":unittest.main()
