"""Integration tests for Customer & Debt 360; isolated temporary SQLite database."""
import os
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

TMP = tempfile.TemporaryDirectory(prefix="mezon-c360-tests-")
os.environ["DONCHI_DB_ENGINE"] = "sqlite"
os.environ["DONCHI_DATA_DIR"] = TMP.name
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import server
from fastapi.testclient import TestClient

PASSWORD = "StagingOnly-Customer360-2026-Test!"

class Customer360Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with server.connection(write=True) as db:
            db.execute(
                "INSERT INTO users(id,username,full_name,password_hash,role,store_id,active,created_at) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (server.uid(), "c360admin", "Test Admin", server.pwdhash(PASSWORD),
                 "superadmin", None, 1, server.now())
            )
        cls.admin = TestClient(server.app)
        assert cls.admin.post("/api/login", json={"username": "c360admin", "password": PASSWORD}).status_code == 200
        cls.owners = []
        for i in (1, 2):
            name = f"c360owner{i}"
            r = cls.admin.post("/api/stores", json={
                "name": f"Customer360 Store {i}", "owner_name": "Test Owner",
                "username": name, "password": PASSWORD, "plan": "Business",
                "store_type": "feed"
            })
            assert r.status_code == 200, r.text
            owner = TestClient(server.app)
            assert owner.post("/api/login", json={"username": name, "password": PASSWORD}).status_code == 200
            cls.owners.append(owner)

    def ok(self, r, expected=200):
        self.assertEqual(r.status_code, expected, r.text[:1000])
        return r.json()

    def test_debts_payments_and_store_isolation(self):
        c = self.owners[0]
        self.ok(c.post("/api/shifts/open", json={"opening_cash": 0}))
        prod = self.ok(c.post("/api/products", json={
            "name": "Test Feed", "sku": "C360-001", "unit": "qop",
            "price": 100000, "cost": 40000, "stock": 10, "min_stock": 1
        }))["id"]
        cust = self.ok(c.post("/api/customers", json={
            "name": "Customer 360 Test", "phone": "998900000001"
        }))["id"]
        self.ok(c.post("/api/sales", json={
            "client_id": str(uuid.uuid4()), "customer_id": cust,
            "lines": [{"product_id": prod, "qty": 2, "unit_price": 100000}],
            "cash_paid": 50000, "card_paid": 0
        }))
        self.ok(c.post("/api/debts/pay", json={
            "client_id": str(uuid.uuid4()), "customer_id": cust,
            "amount": 40000, "method": "cash"
        }))

        r = self.ok(c.get("/api/customer360?q=Customer%20360"))
        item = next(v for v in r["items"] if v["id"] == cust)
        self.assertEqual(item["total_debt"], 150000)
        self.assertEqual(item["total_paid"], 40000)
        self.assertEqual(item["remaining"], 110000)
        detail = self.ok(c.get("/api/customer360/" + cust))
        self.assertEqual(detail["totals"]["remaining"], 110000)
        self.assertIn("sale", {x["kind"] for x in detail["events"]})
        self.assertIn("payment", {x["kind"] for x in detail["events"]})

        self.ok(self.owners[1].get("/api/customer360/" + cust), 404)
        other = self.ok(self.owners[1].get("/api/customer360"))
        self.assertNotIn(cust, {x["id"] for x in other["items"]})
        self.ok(self.admin.get("/api/customer360"), 403)
        self.ok(TestClient(server.app).get("/api/customer360"), 401)
        self.ok(c.get("/api/customer360?limit=101"), 422)
        self.ok(c.get("/api/customer360?offset=-1"), 422)

    def test_invalid_customer_not_disclosed(self):
        self.ok(self.owners[0].get("/api/customer360/no-such-customer"), 404)

if __name__ == "__main__":
    unittest.main(verbosity=2)
