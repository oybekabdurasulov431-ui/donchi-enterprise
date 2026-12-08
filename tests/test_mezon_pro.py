"""MEZON Pro integration tests on an isolated temporary SQLite database.

Covers: report P&L with voids/returns/expenses, FIFO debt aging, payment
promises, reorder suggestions, cash in/out affecting the shift total and
store isolation. Endpoints are called directly (no HTTP layer needed).
"""
import os
import sys
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

TMP = tempfile.TemporaryDirectory(prefix="mezon-pro-tests-")
os.environ["DONCHI_DB_ENGINE"] = "sqlite"
os.environ["DONCHI_DATA_DIR"] = TMP.name
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import server  # noqa: E402
import mezon_pro  # noqa: E402
from fastapi import HTTPException  # noqa: E402

PASSWORD = "StagingOnly-MezonPro-2026-Test!"


class FakeRequest:
    method = "GET"

    def __init__(self):
        self.headers = {}
        self.cookies = {}


def ep(method, path):
    for r in server.app.routes:
        if getattr(r, "path", None) == path and method in getattr(r, "methods", set()):
            return r.endpoint
    raise LookupError(f"{method} {path}")


def call(method, path, user, *args, **kw):
    return ep(method, path)(*args, request=FakeRequest(), user=user, **kw)


def user_by(username):
    with server.connection() as db:
        return server.onerow(db, "SELECT id,username,full_name,role,store_id,active,created_at,session_version "
                                 "FROM users WHERE username=?", (username,))


def cid():
    return "t-" + uuid.uuid4().hex


class MezonProTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with server.connection(write=True) as db:
            db.execute("INSERT INTO users(id,username,full_name,password_hash,role,store_id,active,created_at) "
                       "VALUES(?,?,?,?,?,?,?,?)",
                       (server.uid(), "proadmin", "Admin", server.pwdhash(PASSWORD), "superadmin", None, 1, server.now()))
        admin = user_by("proadmin")
        for i in (1, 2):
            server.create_store(server.StoreCreate(name=f"Pro Store {i}", username=f"proowner{i}", owner_name="Owner",
                                                   password=PASSWORD, plan="Business", store_type="feed"), user=admin)
        cls.o1, cls.o2 = user_by("proowner1"), user_by("proowner2")
        with server.connection(write=True) as db:
            db.execute("INSERT INTO users(id,username,full_name,password_hash,role,store_id,active,created_at) "
                       "VALUES(?,?,?,?,?,?,?,?)",
                       (server.uid(), "proseller", "Seller", server.pwdhash(PASSWORD), "seller", cls.o1["store_id"], 1, server.now()))
        cls.seller = user_by("proseller")
        o = cls.o1
        P = server.ProductIn
        cls.A = call("POST", "/api/products", o, P(name="Yem A", sku="A1", unit="qop", price=10000, cost=6000, stock=100))["id"]
        cls.B = call("POST", "/api/products", o, P(name="Yem B", sku="B1", unit="qop", price=5000, cost=4000, stock=3, min_stock=2))["id"]
        cls.C = call("POST", "/api/products", o, P(name="Yem C", sku="C1", unit="qop", price=1000, cost=500, stock=50))["id"]
        cls.X = call("POST", "/api/customers", o, server.CustomerIn(name="Mijoz X", phone="+998900000001"))["id"]
        cls.Y = call("POST", "/api/customers", o, server.CustomerIn(name="Mijoz Y"))["id"]
        call("POST", "/api/shifts/open", o, server.ShiftOpen(opening_cash=100000))
        L, S = server.LineIn, server.SaleIn
        cls.s1 = call("POST", "/api/sales", o, S(client_id=cid(), lines=[L(product_id=cls.A, qty=5, unit_price=10000)], cash_paid=50000))["id"]
        cls.s2 = call("POST", "/api/sales", o, S(client_id=cid(), customer_id=cls.X,
                      lines=[L(product_id=cls.A, qty=2, unit_price=10000), L(product_id=cls.B, qty=1, unit_price=5000)]))["id"]
        cls.s3 = call("POST", "/api/sales", o, S(client_id=cid(), lines=[L(product_id=cls.B, qty=1, unit_price=5000)], card_paid=5000))["id"]
        ep("POST", "/api/v10/sales/{sale_id}/void")(cls.s3, __import__("mezon4_controls").VoidRequest(reason="Test bekor"),
                                                      request=FakeRequest(), user=o)
        with server.connection() as db:
            line = server.onerow(db, "SELECT id FROM sale_items WHERE sale_id=?", (cls.s1,))
        call("POST", "/api/sales/{sale_id}/return", o, cls.s1,
             server.ReturnIn(client_id=cid(), items=[server.ReturnLine(sale_item_id=line["id"], qty=1)], refund_method="cash"))
        call("POST", "/api/expenses", o, server.ExpenseIn(category="Ijara", amount=3000))
        call("POST", "/api/debts/pay", o, server.PayIn(client_id=cid(), customer_id=cls.X, amount=5000))

    def test_a1_report_totals(self):
        r = call("GET", "/api/v17/reports/summary", self.o1)
        t = r["totals"]
        self.assertEqual(t["gross_sales"], 75000)       # voided card sale excluded
        self.assertEqual(t["returns"], 10000)
        self.assertEqual(t["net_revenue"], 65000)
        self.assertEqual(t["gross_profit"], 25000)      # 7*4000 + 1000 - 4000 returned
        self.assertEqual(t["expenses"], 3000)
        self.assertEqual(t["net_profit"], 22000)
        self.assertEqual(t["sale_count"], 2)
        self.assertEqual(t["new_debt"], 25000)
        self.assertEqual(t["debt_collected"], 5000)
        self.assertEqual(r["period"]["days"], 30)
        self.assertEqual(sum(d["revenue"] for d in r["daily"]), 65000)
        self.assertEqual(sum(d["net_profit"] for d in r["daily"]), 22000)
        top = r["products"][0]
        self.assertEqual((top["name"], top["qty"], top["revenue"], top["abc"]), ("Yem A", 6, 60000, "A"))
        self.assertEqual(r["cashiers"][0]["count"], 2)
        self.assertEqual(r["expenses_by_category"], [{"category": "Ijara", "amount": 3000}])

    def test_a2_report_validation_and_roles(self):
        with self.assertRaises(HTTPException) as e:
            call("GET", "/api/v17/reports/summary", self.o1, start="2026-05-10", end="2026-05-01")
        self.assertEqual(e.exception.status_code, 422)
        with self.assertRaises(HTTPException) as e:
            call("GET", "/api/v17/reports/summary", self.o1, start="2020-01-01", end="2026-01-01")
        self.assertEqual(e.exception.status_code, 422)
        with self.assertRaises(HTTPException) as e:
            call("GET", "/api/v17/reports/summary", self.seller)
        self.assertEqual(e.exception.status_code, 403)
        empty = call("GET", "/api/v17/reports/summary", self.o2)
        self.assertEqual(empty["totals"]["sale_count"], 0)

    def test_debt_aging_fifo_and_promises(self):
        o = self.o1
        old = call("POST", "/api/sales", o, server.SaleIn(client_id=cid(), customer_id=self.Y,
                   lines=[server.LineIn(product_id=self.C, qty=10, unit_price=1000)]))["id"]
        with server.connection(write=True) as db:
            db.execute("UPDATE sales SET created_at=? WHERE id=?",
                       ((datetime.now(timezone.utc) - timedelta(days=100)).isoformat(timespec="seconds"), old))
        call("POST", "/api/sales", o, server.SaleIn(client_id=cid(), customer_id=self.Y,
             lines=[server.LineIn(product_id=self.C, qty=5, unit_price=1000)]))
        call("POST", "/api/debts/pay", o, server.PayIn(client_id=cid(), customer_id=self.Y, amount=12000))
        ag = call("GET", "/api/v17/debts/aging", o)
        y = next(r for r in ag["rows"] if r["customer_id"] == self.Y)
        self.assertEqual(y["balance"], 3000)
        self.assertEqual(y["buckets"]["90_plus"], 0)    # oldest debt paid first
        self.assertEqual(y["buckets"]["0_30"], 3000)
        x = next(r for r in ag["rows"] if r["customer_id"] == self.X)
        self.assertEqual(x["balance"], 20000)
        # promise
        tomorrow = (datetime.now(server.LOCAL_TZ).date() + timedelta(days=1))
        call("PUT", "/api/v17/debts/{customer_id}/promise", o, self.X,
             mezon_pro.PromiseIn(promise_date=tomorrow, amount=20000, note="Juma kuni"))
        x = next(r for r in call("GET", "/api/v17/debts/aging", o)["rows"] if r["customer_id"] == self.X)
        self.assertEqual(x["promise"]["days_left"], 1)
        self.assertFalse(x["promise"]["overdue"])
        with server.connection(write=True) as db:
            db.execute("UPDATE mezon_debt_promises SET promise_date=? WHERE customer_id=?",
                       ((tomorrow - timedelta(days=3)).isoformat(), self.X))
        ag = call("GET", "/api/v17/debts/aging", o)
        x = next(r for r in ag["rows"] if r["customer_id"] == self.X)
        self.assertTrue(x["promise"]["overdue"])
        self.assertEqual(x["risk"], "yuqori")
        self.assertGreaterEqual(ag["overdue_promises"], 1)
        with self.assertRaises(HTTPException) as e:
            call("PUT", "/api/v17/debts/{customer_id}/promise", o, self.X,
                 mezon_pro.PromiseIn(promise_date=tomorrow - timedelta(days=5)))
        self.assertEqual(e.exception.status_code, 422)
        with self.assertRaises(HTTPException) as e:   # other store can't touch it
            call("PUT", "/api/v17/debts/{customer_id}/promise", self.o2, self.X, mezon_pro.PromiseIn(promise_date=tomorrow))
        self.assertEqual(e.exception.status_code, 404)
        self.assertEqual(call("GET", "/api/v17/debts/aging", self.o2)["rows"], [])
        call("DELETE", "/api/v17/debts/{customer_id}/promise", o, self.X)
        x = next(r for r in call("GET", "/api/v17/debts/aging", o)["rows"] if r["customer_id"] == self.X)
        self.assertIsNone(x["promise"])

    def test_reorder(self):
        r = call("GET", "/api/v17/inventory/reorder", self.o1, days=30, cover=14)
        rows = {x["name"]: x for x in r["rows"]}
        self.assertEqual(rows["Yem B"]["status"], "shoshilinch")   # stock 2 <= min 2
        self.assertEqual(rows["Yem B"]["sold"], 1)                 # voided sale not counted
        self.assertGreaterEqual(rows["Yem B"]["suggest_qty"], 1)
        self.assertEqual(rows["Yem A"]["sold"], 6)                 # 7 sold - 1 returned
        self.assertEqual(rows["Yem A"]["status"], "yetarli")
        with self.assertRaises(HTTPException):
            call("GET", "/api/v17/inventory/reorder", self.o1, days=3)

    def test_zz_cash_movements_change_expected_cash(self):
        o = self.o1
        before = call("GET", "/api/v17/shifts/cash", o)["shift"]["expected_live"]
        key = cid()
        out = call("POST", "/api/v17/shifts/cash", o, mezon_pro.CashMovementIn(client_id=key, kind="out", amount=20000, reason="Inkassatsiya"))
        self.assertEqual(out["expected_cash"], before - 20000)
        dup = call("POST", "/api/v17/shifts/cash", o, mezon_pro.CashMovementIn(client_id=key, kind="out", amount=20000, reason="Inkassatsiya"))
        self.assertTrue(dup["duplicate"])
        call("POST", "/api/v17/shifts/cash", o, mezon_pro.CashMovementIn(client_id=cid(), kind="in", amount=1000, reason="Mayda pul"))
        with self.assertRaises(HTTPException) as e:
            call("POST", "/api/v17/shifts/cash", o, mezon_pro.CashMovementIn(client_id=cid(), kind="out", amount=10**9, reason="Ortiqcha"))
        self.assertEqual(e.exception.status_code, 409)
        state = call("GET", "/api/v17/shifts/cash", o)
        self.assertEqual(state["shift"]["expected_live"], before - 19000)
        self.assertEqual((state["shift"]["cash_in"], state["shift"]["cash_out"]), (1000, 20000))
        closed = call("POST", "/api/shifts/close", o, server.ShiftClose(counted_cash=before - 19000))
        self.assertEqual(closed["variance"], 0)
        with self.assertRaises(HTTPException) as e:
            call("POST", "/api/v17/shifts/cash", o, mezon_pro.CashMovementIn(client_id=cid(), kind="in", amount=1, reason="Yopiq smena"))
        self.assertEqual(e.exception.status_code, 409)


if __name__ == "__main__":
    unittest.main()
