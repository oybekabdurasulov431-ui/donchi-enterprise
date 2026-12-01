"""MEZON 4.0 isolated end-to-end financial cancellation regression.

Uses temporary SQLite and independent application process. Never connects to Railway.
"""
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

class Mezon4FinanceTests(unittest.TestCase):
    def test_full_void_reverses_stock_cash_debt_and_reports(self):
        with tempfile.TemporaryDirectory(prefix="mezon4-") as directory:
            env={k:v for k,v in os.environ.items() if not k.startswith('RAILWAY_')}
            env.update(DONCHI_DATA_DIR=directory,DONCHI_DB_ENGINE='sqlite')
            env.pop('DATABASE_URL',None)
            script=textwrap.dedent('''
                import uuid
                from fastapi.testclient import TestClient
                import server
                def require(response, status=200):
                    assert response.status_code==status, (response.status_code,response.text[:1800])
                    return response.json()
                with server.connection(write=True) as db:
                    db.execute("INSERT INTO users(id,username,full_name,password_hash,role,store_id,active,created_at) VALUES(?,?,?,?,?,?,?,?)",
                      (server.uid(),"root4","Test Administrator",server.pwdhash("TestOnlyAdmin2026!"),"superadmin",None,1,server.now()))
                admin=TestClient(server.app)
                require(admin.post("/api/login",json={"username":"root4","password":"TestOnlyAdmin2026!"}))
                sid=require(admin.post("/api/stores",json={"name":"Feed shop test","username":"owner4","owner_name":"Owner One",
                      "password":"TestOnlyOwner2026!","store_type":"feed"}))["store_id"]
                owner=TestClient(server.app)
                require(owner.post("/api/login",json={"username":"owner4","password":"TestOnlyOwner2026!"}))
                product=require(owner.post("/api/products",json={"name":"Arpa","sku":"ARPA4","unit":"qop",
                      "price":0,"cost":20,"stock":10,"min_stock":1}))["id"]
                customer=require(owner.post("/api/customers",json={"name":"Mijoz","phone":"998900000010"}))["id"]
                require(owner.post("/api/shifts/open",json={"opening_cash":300}))
                sale=require(owner.post("/api/sales",json={"client_id":str(uuid.uuid4()),
                      "customer_id":customer,"lines":[{"product_id":product,"qty":2,"unit_price":100}],
                      "cash_paid":100,"card_paid":0}))["id"]
                before=require(owner.get("/api/bootstrap"))["data"]
                assert before["stats"]["sale_count"]==1,before["stats"]
                assert before["stats"]["debt"]==100,before["stats"]
                assert before["products"][0]["stock"]==8
                assert before["shifts"][0]["expected_live"]==400
                require(owner.post("/api/v10/sales/"+sale+"/void",json={"reason":"Noto'g'ri savdo"}))
                after=require(owner.get("/api/bootstrap"))["data"]
                assert after["stats"]["sale_count"]==0,after["stats"]
                assert after["stats"]["revenue"]==0,after["stats"]
                assert after["stats"]["debt"]==0,after["stats"]
                assert after["products"][0]["stock"]==10,after["products"]
                assert after["shifts"][0]["expected_live"]==300,after["shifts"][0]
                assert after["shifts"][0]["sale_count"]==0,after["shifts"][0]
                assert require(owner.get("/api/v7/sales"))["total"]==0
                assert require(owner.get("/api/v6/customers/"+customer+"/ledger"))["balance"]==0
                require(owner.post("/api/v10/sales/"+sale+"/void",json={"reason":"Takroriy bekor qilish"}),409)
                require(owner.post("/api/sales/"+sale+"/return",json={
                    "client_id":str(uuid.uuid4()),"refund_method":"cash","items":[{"sale_item_id":"missing","qty":1}]}),409)
                assert require(owner.get("/api/v10/backup/health"))["backup_verified"] is False
                assert require(owner.get("/api/v10/attendance"))["items"][0]["status"]=="absent"
                require(owner.post("/api/v10/attendance/check-in",json={}))
                assert require(owner.get("/api/v10/attendance"))["items"][0]["status"]=="working"
                require(owner.post("/api/v10/attendance/check-in",json={}),409)
                require(owner.post("/api/v10/attendance/check-out",json={}))
                assert require(owner.get("/api/v10/attendance"))["items"][0]["status"]=="completed"
                assert require(owner.get("/api/v10/ai/summary"))["answers"]["customer_debt"]["amount"]==0
                assert require(owner.get("/api/v10/audit"))["total"]>=1
                assert require(owner.get("/api/v10/products/"+product+"/overview"))["sales"]==[]
                exported=require(owner.get("/api/export"))
                assert exported["export_version"]>=5
                assert len(exported["sales"])==1
                assert len(exported["sale_items"])==1
                assert len(exported["sale_returns"])==1
                assert len(exported["return_items"])==1
                assert len(exported["sale_voids"])==1
                assert len(exported["attendance"])==1
                with server.connection() as db:
                    assert db.execute("SELECT COUNT(*) FROM mezon_sale_voids WHERE store_id=?",(sid,)).fetchone()[0]==1
                    assert db.execute("SELECT COUNT(*) FROM sale_returns WHERE store_id=?",(sid,)).fetchone()[0]==1
            ''')
            result=subprocess.run([sys.executable,'-c',script],env=env,cwd=ROOT,
                                  capture_output=True,text=True,timeout=75)
            self.assertEqual(result.returncode,0,result.stdout+'\n'+result.stderr)

if __name__=='__main__':unittest.main()
