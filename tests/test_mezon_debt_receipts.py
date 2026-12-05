"""MEZON debt receipt integrity: sales, partial payments, store isolation and safe access."""
import os,sys,tempfile,unittest,uuid
from pathlib import Path
TMP=tempfile.TemporaryDirectory(prefix="mezon-debt-receipt-")
os.environ["DONCHI_DB_ENGINE"]="sqlite"
os.environ["DONCHI_DATA_DIR"]=TMP.name
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from fastapi.testclient import TestClient
PASSWORD="StagingOnly-Debt-2026!Pass"

class DebtReceipts(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  with server.connection(write=True) as db:
   db.execute("INSERT INTO users(id,username,full_name,password_hash,role,store_id,active,created_at) VALUES(?,?,?,?,?,?,?,?)",(server.uid(),"receipt_admin","Receipt Administrator",server.pwdhash(PASSWORD),"superadmin",None,1,server.now()))
  cls.admin=TestClient(server.app)
  assert cls.admin.post("/api/login",json={"username":"receipt_admin","password":PASSWORD}).status_code==200
  cls.owners=[]
  for idx in (1,2):
   user="receipt_owner"+str(idx)
   resp=cls.admin.post("/api/stores",json={"name":"Receipt Store "+str(idx),"owner_name":"Test Owner","username":user,"password":PASSWORD,"plan":"Business","store_type":"feed"})
   assert resp.status_code==200,resp.text
   client=TestClient(server.app)
   assert client.post("/api/login",json={"username":user,"password":PASSWORD}).status_code==200
   cls.owners.append(client)
 @staticmethod
 def ok(resp,expected=200):
  assert resp.status_code==expected,resp.text[:1700]
  return resp.json() if resp.headers.get("content-type","").startswith("application/json") else {}
 def test_01_debt_sale_payment_and_receipt(self):
  c=self.owners[0]
  self.ok(c.post("/api/shifts/open",json={"opening_cash":0}))
  product=self.ok(c.post("/api/products",json={"name":"Test qop","sku":"RCPT-001","unit":"qop","price":200000,"cost":80000,"stock":10,"min_stock":1}))["id"]
  customer=self.ok(c.post("/api/customers",json={"name":"Customer A","phone":"998901010101"}))["id"]
  sid=self.ok(c.post("/api/sales",json={"client_id":str(uuid.uuid4()),"customer_id":customer,"lines":[{"product_id":product,"qty":2,"unit_price":100000}],"cash_paid":50000,"card_paid":0}))["id"]
  summary=self.ok(c.get("/api/debts/receipt-summary/"+customer))
  self.assertEqual(summary["total_debt"],150000)
  self.assertEqual(summary["total_paid"],0)
  self.assertEqual(summary["remaining"],150000)
  p=self.ok(c.post("/api/debts/pay",json={"client_id":str(uuid.uuid4()),"customer_id":customer,"amount":60000,"method":"cash"}))
  receipt=self.ok(c.get("/api/debts/payments/"+p["id"]+"/receipt"))
  self.assertEqual(receipt["payment"]["amount"],60000)
  self.assertEqual(receipt["summary"]["total_paid"],60000)
  self.assertEqual(receipt["summary"]["remaining"],90000)
  self.ok(c.post("/api/debts/pay",json={"client_id":str(uuid.uuid4()),"customer_id":customer,"amount":90000,"method":"card"}))
  self.assertEqual(self.ok(c.get("/api/debts/receipt-summary/"+customer))["remaining"],0)
  self.ok(self.owners[1].get("/api/debts/receipt-summary/"+customer),404)
  self.ok(self.owners[1].get("/api/debts/payments/"+p["id"]+"/receipt"),404)
  self.ok(self.admin.get("/api/debts/receipt-summary/"+customer),403)
  self.ok(TestClient(server.app).get("/api/debts/receipt-summary/"+customer),401)
 def test_02_invalid_customer_and_missing_payment(self):
  c=self.owners[0]
  self.ok(c.get("/api/debts/receipt-summary/not-found"),404)
  self.ok(c.get("/api/debts/payments/not-found/receipt"),404)
if __name__=="__main__": unittest.main(verbosity=2)
