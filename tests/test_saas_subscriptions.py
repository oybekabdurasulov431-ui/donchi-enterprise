"""Regression tests for tenant-safe DONCHI subscription entitlements."""
import sqlite3
import unittest
from datetime import datetime, timedelta, timezone
from fastapi import HTTPException
from saas_subscriptions import (
    PLANS, add_subscription, entitlements, require_active, require_limit,
    require_module,
)


def http(code, detail):
    raise HTTPException(code, detail)


def row(db, sql, params=()):
    found = db.execute(sql, params).fetchone()
    return dict(found) if found else None


class SaaSTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        CREATE TABLE stores(id TEXT PRIMARY KEY, plan TEXT);
        CREATE TABLE products(id TEXT, store_id TEXT, active INTEGER);
        CREATE TABLE users(id TEXT, store_id TEXT, active INTEGER);
        CREATE TABLE branches(id TEXT, store_id TEXT);
        CREATE TABLE saas_subscriptions(store_id TEXT PRIMARY KEY,plan TEXT,expires_at TEXT,updated_at TEXT);
        CREATE TABLE saas_subscription_events(id TEXT PRIMARY KEY,store_id TEXT,plan TEXT,amount_uzs INTEGER,days INTEGER,actor_id TEXT,created_at TEXT);
        INSERT INTO stores VALUES('a','Business');
        INSERT INTO stores VALUES('b','Business');
        """)
        self.i = 0

    def tearDown(self):
        self.db.close()

    def uid(self):
        self.i += 1
        return "id-" + str(self.i)

    def now(self):
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    def assign(self, store="a", plan="START", days=30):
        return add_subscription(self.db, store, plan, days, "admin", self.uid, self.now)

    def test_prices_are_exact(self):
        self.assertEqual([PLANS[k]["monthly_uzs"] for k in ("START", "PLUS", "PRO")],
                         [149000, 299000, 599000])

    def test_legacy_shop_keeps_access_until_manually_assigned(self):
        info = entitlements(self.db, "a", row)
        self.assertEqual(info["status"], "grandfathered")
        require_limit(self.db, "a", "products", row, http)
        require_module(self.db, "a", "telegram", row, http)
        self.assertEqual(row(self.db, "SELECT plan FROM stores WHERE id='a'")["plan"], "Business")

    def test_limits_are_scoped_by_store(self):
        self.assign()
        for i in range(1000):
            self.db.execute("INSERT INTO products VALUES(?,?,1)", (str(i), "a"))
        self.db.execute("INSERT INTO products VALUES('other','b',1)")
        with self.assertRaises(HTTPException) as fail:
            require_limit(self.db, "a", "products", row, http)
        self.assertEqual(fail.exception.status_code, 409)
        require_limit(self.db, "b", "products", row, http)

    def test_disabled_items_not_counted_against_limit(self):
        self.assign()
        self.db.execute("INSERT INTO users VALUES('a1','a',1)")
        self.db.execute("INSERT INTO users VALUES('a2','a',0)")
        require_limit(self.db, "a", "users", row, http)
        self.db.execute("INSERT INTO users VALUES('a3','a',1)")
        with self.assertRaises(HTTPException):
            require_limit(self.db, "a", "users", row, http)

    def test_branch_count_and_plan_upgrade(self):
        self.assign()
        self.db.execute("INSERT INTO branches VALUES('b1','a')")
        with self.assertRaises(HTTPException):
            require_limit(self.db, "a", "branches", row, http)
        self.assign(plan="PLUS")
        require_limit(self.db, "a", "branches", row, http)
        self.assertEqual(entitlements(self.db, "a", row)["limits"]["branches"], 3)

    def test_modules_are_enforced(self):
        self.assign()
        with self.assertRaises(HTTPException) as fail:
            require_module(self.db, "a", "telegram", row, http)
        self.assertEqual(fail.exception.status_code, 403)
        require_module(self.db, "a", "debts", row, http)
        self.assign(plan="PRO")
        require_module(self.db, "a", "telegram", row, http)

    def test_expiry_has_grace_and_blocks_later_writes(self):
        self.assign()
        past = (datetime.now(timezone.utc) - timedelta(days=4)).isoformat(timespec="seconds")
        self.db.execute("UPDATE saas_subscriptions SET expires_at=? WHERE store_id='a'", (past,))
        with self.assertRaises(HTTPException) as fail:
            require_active(self.db, "a", row, http)
        self.assertEqual(fail.exception.status_code, 402)
        self.assertEqual(row(self.db, "SELECT COUNT(*) AS n FROM products")["n"], 0)
        recent = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="seconds")
        self.db.execute("UPDATE saas_subscriptions SET expires_at=? WHERE store_id='a'", (recent,))
        self.assertEqual(require_active(self.db, "a", row, http)["status"], "grace")

    def test_changes_are_audited_and_do_not_touch_other_store(self):
        self.assign()
        self.assign(plan="PLUS")
        self.assertEqual(row(self.db, "SELECT COUNT(*) AS n FROM saas_subscription_events WHERE store_id='a'")["n"], 2)
        self.assertEqual(row(self.db, "SELECT plan FROM stores WHERE id='b'")["plan"], "Business")
        self.assertIsNone(row(self.db, "SELECT * FROM saas_subscriptions WHERE store_id='b'"))


if __name__ == "__main__":
    unittest.main()
