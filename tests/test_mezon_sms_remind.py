"""MEZON SMS debt reminders (Eskiz faked): settings, safety checks, SMS text and link,
customer answer page (buttons, custom date, one answer only, expiry), promise capture, group notice, isolation."""
import asyncio
import os
import sys
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

TMP = tempfile.TemporaryDirectory(prefix="mezon-sms-tests-")
os.environ["DONCHI_DB_ENGINE"] = "sqlite"
os.environ["DONCHI_DATA_DIR"] = TMP.name
os.environ["MEZON_PUBLIC_URL"] = "https://mezon.example.uz"
os.environ["MEZON_TG_SCHEDULER"] = "0"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import server  # noqa: E402
import mezon_voice  # noqa: E402
import mezon_sms_remind as sms  # noqa: E402
from fastapi import HTTPException  # noqa: E402

PASSWORD = "StagingOnly-Sms-2026-Test!"
SMS, TG = [], []


class FakeRequest:
    method = "POST"

    def __init__(self, body=b""):
        self.headers, self.cookies, self._body = {}, {}, body

    async def body(self):
        return self._body


def ep(method, path):
    for r in server.app.routes:
        if getattr(r, "path", None) == path and method in getattr(r, "methods", set()):
            return r.endpoint
    raise LookupError(path)


def call(method, path, user, *a, **kw):
    return ep(method, path)(*a, request=FakeRequest(), user=user, **kw)


def txt(resp):
    b = resp.body
    return b.decode() if isinstance(b, bytes) else str(b)


def user_by(name):
    with server.connection() as db:
        return server.onerow(db, "SELECT id,username,full_name,role,store_id,active,created_at,session_version FROM users WHERE username=?", (name,))


def fake_sms(email, password, sender, phone, text):
    if phone == "998901112299":
        raise RuntimeError("SMS matni Eskiz’da shablon sifatida tasdiqlanmagan.")
    SMS.append((email, password, sender, phone, text))
    return "eskiz-" + uuid.uuid4().hex[:6]


class SmsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        mezon_voice.module_clock = lambda: datetime.now(server.LOCAL_TZ).replace(hour=11, minute=0)
        mezon_voice.module_tg = lambda m, f, file=None, token="": TG.append((m, f)) or {"ok": True}
        sms.module_sms = fake_sms
        sms.run_async = lambda fn: fn()
        with server.connection(write=True) as db:
            db.execute("INSERT INTO users(id,username,full_name,password_hash,role,store_id,active,created_at) VALUES(?,?,?,?,?,?,?,?)",
                       (server.uid(), "sadmin", "Admin", server.pwdhash(PASSWORD), "superadmin", None, 1, server.now()))
        admin = user_by("sadmin")
        for i in (1, 2):
            server.create_store(server.StoreCreate(name=f"Donchi {i}", username=f"sowner{i}", owner_name="Owner",
                                                   password=PASSWORD, plan="Business", store_type="feed"), user=admin)
        cls.o1, cls.o2 = user_by("sowner1"), user_by("sowner2")
        o = cls.o1
        P = call("POST", "/api/products", o, server.ProductIn(name="Yem", sku="Y1", unit="qop", price=1, cost=1, stock=10000))["id"]
        mk = lambda name, phone: call("POST", "/api/customers", o, server.CustomerIn(name=name, phone=phone))["id"]
        cls.A, cls.B, cls.N, cls.F = mk("Akmal", "+998 90 111-22-33"), mk("Bobur", "901112244"), mk("Raqamsiz", ""), mk("Xato", "901112299")
        call("POST", "/api/shifts/open", o, server.ShiftOpen(opening_cash=0))
        sale = lambda cid, amount: call("POST", "/api/sales", o, server.SaleIn(
            client_id=uuid.uuid4().hex, customer_id=cid, lines=[server.LineIn(product_id=P, qty=1, unit_price=amount)]))["id"]
        sale(cls.A, 1500000)
        old = sale(cls.B, 300000)
        sale(cls.N, 5000)
        sale(cls.F, 7000)
        with server.connection(write=True) as db:
            db.execute("UPDATE sales SET created_at=? WHERE id=?",
                       ((datetime.now(timezone.utc) - timedelta(days=40)).isoformat(timespec="seconds"), old))

    def code(self, fn, *a, **kw):
        with self.assertRaises(HTTPException) as e:
            fn(*a, **kw)
        return e.exception.status_code

    def post(self, code, body):
        return asyncio.run(ep("POST", "/q/{code}")(code=code, request=FakeRequest(body.encode())))

    def promise(self, cid):
        with server.connection() as db:
            return server.onerow(db, "SELECT * FROM mezon_debt_promises WHERE store_id=? AND customer_id=?", (self.o1["store_id"], cid))

    def test_a1_flow(self):
        o = self.o1
        self.assertEqual(self.code(call, "POST", "/api/v20/sms/send", o, sms.SmsOneIn(customer_id=self.A)), 409)
        # template must keep {havola}
        self.assertEqual(self.code(call, "PUT", "/api/v20/sms/settings", o, sms.SmsSettingsIn(template="Qarz {summa}")), 422)
        call("PUT", "/api/v18/voice/settings", o, mezon_voice.VoiceSettingsIn(telegram_chat_id="-1001234567890", tg_bot_token="123456789:" + "B" * 35))
        call("PUT", "/api/v20/sms/settings", o, sms.SmsSettingsIn(enabled=True, eskiz_email="shop@example.uz", eskiz_password="secret-pw"))
        st = call("GET", "/api/v20/sms/settings", o)
        self.assertTrue(st["settings"]["has_password"])
        self.assertNotIn("secret-pw", str(st))
        self.assertEqual(st["sample_parts"], 1)
        # password kept when not retyped
        call("PUT", "/api/v20/sms/settings", o, sms.SmsSettingsIn(enabled=True, eskiz_email="shop@example.uz"))
        # send
        call("POST", "/api/v20/sms/send", o, sms.SmsOneIn(customer_id=self.A))
        email, pw, sender, phone, text = SMS[-1]
        self.assertEqual((email, pw, sender, phone), ("shop@example.uz", "secret-pw", "4546", "998901112233"))
        self.assertIn("Hurmatli Akmal! Donchi 1: qarzingiz 1 500 000 so'm.", text)
        code = text.rsplit("/q/", 1)[1]
        self.assertRegex(code, r"^[A-Za-z0-9]{10}$")
        self.assertTrue(text.startswith("Hurmatli") and "https://mezon.example.uz/q/" in text)
        # checks
        self.assertEqual(self.code(call, "POST", "/api/v20/sms/send", o, sms.SmsOneIn(customer_id=self.A)), 409)  # same day
        self.assertEqual(self.code(call, "POST", "/api/v20/sms/send", o, sms.SmsOneIn(customer_id=self.N)), 409)  # no phone
        self.assertEqual(self.code(call, "POST", "/api/v20/sms/send", o, sms.SmsOneIn(customer_id=self.F)), 400)  # Eskiz refused
        keep = mezon_voice.module_clock
        mezon_voice.module_clock = lambda: datetime.now(server.LOCAL_TZ).replace(hour=21)
        self.assertEqual(self.code(call, "POST", "/api/v20/sms/send", o, sms.SmsOneIn(customer_id=self.B)), 409)  # hours
        mezon_voice.module_clock = keep
        # customer page
        html = txt(ep("GET", "/q/{code}")(code=code))
        self.assertIn("1 500 000 so‘m", html)
        self.assertIn("Qachon to‘lay olasiz?", html)
        self.assertIn("Havola topilmadi", txt(ep("GET", "/q/{code}")(code="AAAAAAAAAA")))
        # bad custom date, then "Ertaga"
        self.assertIn("Sana", txt(self.post(code, "choice=d&date=2001-01-01")))
        self.assertIn("Rahmat", txt(self.post(code, "choice=1")))
        self.assertEqual(self.promise(self.A)["promise_date"], (keep().date() + timedelta(days=1)).isoformat())
        self.assertIn("Akmal SMS orqali javob berdi", TG[-1][1]["text"])
        # second answer ignored
        n = len(TG)
        self.post(code, "choice=7")
        self.assertEqual(len(TG), n)
        self.assertEqual(self.promise(self.A)["promise_date"], (keep().date() + timedelta(days=1)).isoformat())
        # bulk: A has a promise not due -> skipped; B sent; N (no phone) skipped; F fails at Eskiz
        before = len(SMS)
        res = call("POST", "/api/v20/sms/send-bulk", o, sms.SmsBulkIn(min_days=0))
        self.assertEqual(res["queued"], 2)
        self.assertEqual(len(SMS), before + 1)
        self.assertEqual(SMS[-1][3], "998901112244")
        # custom date via page for B
        code_b = SMS[-1][4].rsplit("/q/", 1)[1]
        d = (keep().date() + timedelta(days=10)).isoformat()
        self.post(code_b, f"choice=d&date={d}")
        self.assertEqual(self.promise(self.B)["promise_date"], d)
        # expired link
        with server.connection(write=True) as db:
            db.execute("UPDATE mezon_sms_reminders SET created_at=?,answer=NULL WHERE code=?",
                       ((datetime.now(timezone.utc) - timedelta(days=20)).isoformat(timespec="seconds"), code_b))
        self.assertIn("muddati tugagan", txt(ep("GET", "/q/{code}")(code=code_b)))
        # journal
        rem = call("GET", "/api/v20/sms/settings", o)["reminders"]
        self.assertEqual({r["status"] for r in rem}, {"answered", "failed"})
        # test SMS
        res = call("POST", "/api/v20/sms/test", o, sms.SmsTestIn(phone="+998 91 910 26 22"))
        self.assertTrue(res["link"].startswith("https://mezon.example.uz/q/"))
        # automatic mode: nothing new is due
        call("PUT", "/api/v20/sms/settings", o, sms.SmsSettingsIn(enabled=True, eskiz_email="shop@example.uz", auto_enabled=True))
        self.assertEqual(sms.AUTO_RUN()["sent"], 0)

    def test_a2_isolation(self):
        o2 = self.o2
        self.assertEqual(self.code(call, "POST", "/api/v20/sms/send", o2, sms.SmsOneIn(customer_id=self.A)), 409)
        self.assertEqual(call("GET", "/api/v20/sms/settings", o2)["reminders"], [])
        self.assertEqual(self.code(call, "PUT", "/api/v20/sms/settings", self.o1 | {"role": "seller"}, sms.SmsSettingsIn()), 403)


if __name__ == "__main__":
    unittest.main()
