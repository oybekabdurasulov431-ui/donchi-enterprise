"""MEZON Telegram debt reminders: bot connect, customer linking (contact + deep link),
reminder with answer buttons, promise capture, group notice, webhook secret, isolation. Telegram is faked."""
import asyncio
import json
import os
import sys
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

TMP = tempfile.TemporaryDirectory(prefix="mezon-tg-tests-")
os.environ["DONCHI_DB_ENGINE"] = "sqlite"
os.environ["DONCHI_DATA_DIR"] = TMP.name
os.environ["MEZON_PUBLIC_URL"] = "https://mezon.example.uz"
os.environ["MEZON_TG_SCHEDULER"] = "0"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import server  # noqa: E402
import mezon_voice  # noqa: E402
import mezon_tg_remind as tgr  # noqa: E402
from fastapi import HTTPException  # noqa: E402

PASSWORD = "StagingOnly-Tg-2026-Test!"
TOKEN = "123456789:" + "A" * 35
TG = []


class FakeRequest:
    method = "POST"

    def __init__(self, headers=None, body=b""):
        self.headers, self.cookies, self._body = headers or {}, {}, body

    async def body(self):
        return self._body


def ep(method, path):
    for r in server.app.routes:
        if getattr(r, "path", None) == path and method in getattr(r, "methods", set()):
            return r.endpoint
    raise LookupError(path)


def call(method, path, user, *a, **kw):
    return ep(method, path)(*a, request=FakeRequest(), user=user, **kw)


def user_by(name):
    with server.connection() as db:
        return server.onerow(db, "SELECT id,username,full_name,role,store_id,active,created_at,session_version FROM users WHERE username=?", (name,))


def fake_tg(method, fields, file=None, token=""):
    TG.append((method, fields, token))
    if method == "getMe":
        return {"ok": True, "result": {"username": "donchi_test_bot"}}
    if method == "sendMessage" and str(fields.get("chat_id")) == "999":
        raise RuntimeError("Telegram HTTP 403: Forbidden: bot was blocked by the user")
    return {"ok": True, "result": {"message_id": 77}}


def sent(method, chat=None):
    return [f for m, f, _ in TG if m == method and (chat is None or str(f.get("chat_id")) == str(chat))]


class TgRemindTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        mezon_voice.module_clock = lambda: datetime.now(server.LOCAL_TZ).replace(hour=11, minute=0)
        mezon_voice.module_tg = fake_tg
        tgr.run_async = lambda fn: fn()
        with server.connection(write=True) as db:
            db.execute("INSERT INTO users(id,username,full_name,password_hash,role,store_id,active,created_at) VALUES(?,?,?,?,?,?,?,?)",
                       (server.uid(), "tadmin", "Admin", server.pwdhash(PASSWORD), "superadmin", None, 1, server.now()))
        admin = user_by("tadmin")
        for i in (1, 2):
            server.create_store(server.StoreCreate(name=f"Tg Store {i}", username=f"towner{i}", owner_name="Owner",
                                                   password=PASSWORD, plan="Business", store_type="feed"), user=admin)
        cls.o1, cls.o2 = user_by("towner1"), user_by("towner2")
        o = cls.o1
        cls.P = call("POST", "/api/products", o, server.ProductIn(name="Yem", sku="Y1", unit="qop", price=1, cost=1, stock=10000))["id"]
        mk = lambda name, phone: call("POST", "/api/customers", o, server.CustomerIn(name=name, phone=phone))["id"]
        cls.A, cls.B, cls.C = mk("Akmal do‘kon", "+998 90 111-22-33"), mk("Bobur market", "901112244"), mk("Blokchi", "901112255")
        call("POST", "/api/shifts/open", o, server.ShiftOpen(opening_cash=0))
        sale = lambda cid, amount: call("POST", "/api/sales", o, server.SaleIn(
            client_id=uuid.uuid4().hex, customer_id=cid, lines=[server.LineIn(product_id=cls.P, qty=1, unit_price=amount)]))["id"]
        sale(cls.A, 1500000)
        old = sale(cls.B, 300000)
        sale(cls.C, 10000)
        with server.connection(write=True) as db:
            db.execute("UPDATE sales SET created_at=? WHERE id=?",
                       ((datetime.now(timezone.utc) - timedelta(days=40)).isoformat(timespec="seconds"), old))

    def code(self, fn, *a, **kw):
        with self.assertRaises(HTTPException) as e:
            fn(*a, **kw)
        return e.exception.status_code

    def hook(self, sid, upd, secret):
        req = FakeRequest({"x-telegram-bot-api-secret-token": secret}, json.dumps(upd).encode())
        return asyncio.run(ep("POST", "/api/tg/hook/{store_id}")(store_id=sid, request=req))

    def secret(self, sid):
        with server.connection() as db:
            return server.onerow(db, "SELECT hook_secret FROM mezon_tg_bot WHERE store_id=?", (sid,))["hook_secret"]

    def test_a1_flow(self):
        o, sid = self.o1, self.o1["store_id"]
        # no token yet -> 409
        self.assertEqual(self.code(call, "POST", "/api/v19/tg/connect", o), 409)
        call("PUT", "/api/v18/voice/settings", o, mezon_voice.VoiceSettingsIn(telegram_chat_id="-1001234567890", tg_bot_token=TOKEN))
        res = call("POST", "/api/v19/tg/connect", o)
        self.assertEqual(res["bot_username"], "donchi_test_bot")
        hookset = sent("setWebhook")[-1]
        self.assertEqual(hookset["url"], f"https://mezon.example.uz/api/tg/hook/{sid}")
        secret = self.secret(sid)
        self.assertEqual(hookset["secret_token"], secret)
        # webhook: wrong secret -> 401
        with self.assertRaises(HTTPException) as e:
            self.hook(sid, {"message": {}}, "wrong")
        self.assertEqual(e.exception.status_code, 401)
        # not linked -> reminder refused
        self.assertEqual(self.code(call, "POST", "/api/v19/tg/remind", o, tgr.RemindIn(customer_id=self.A)), 409)
        # someone else's contact is refused
        msg = lambda chat, **kw: {"message": {"chat": {"id": chat, "type": "private"}, "from": {"id": chat, "first_name": "Akmal"}, **kw}}
        self.hook(sid, msg(501, contact={"phone_number": "998901112233", "user_id": 777}), secret)
        with server.connection() as db:
            self.assertIsNone(server.onerow(db, "SELECT * FROM mezon_tg_links WHERE store_id=?", (sid,)))
        # own contact links by phone
        self.hook(sid, msg(501, contact={"phone_number": "998901112233", "user_id": 501}), secret)
        self.assertIn("1 500 000", sent("sendMessage", 501)[-1]["text"])
        # signed deep link links a customer; a forged one does not
        url = call("GET", "/api/v19/tg/link/{customer_id}", o, self.B)["url"]
        payload = url.split("start=")[1]
        self.hook(sid, msg(502, text="/start " + payload[:-1] + ("0" if payload[-1] != "0" else "1")), secret)
        self.hook(sid, msg(502, text="/start " + payload), secret)
        self.hook(sid, msg(999, text="/start " + call("GET", "/api/v19/tg/link/{customer_id}", o, self.C)["url"].split("start=")[1]), secret)
        with server.connection() as db:
            links = {r["customer_id"]: r["chat_id"] for r in server.allrows(db, "SELECT * FROM mezon_tg_links WHERE store_id=?", (sid,))}
        self.assertEqual(links[self.A], "501")
        self.assertEqual(links[self.B], "502")
        # reminder with buttons
        res = call("POST", "/api/v19/tg/remind", o, tgr.RemindIn(customer_id=self.A))
        rem = sent("sendMessage", 501)[-1]
        self.assertIn("Qarzingiz: 1 500 000", rem["text"])
        self.assertEqual(rem["reply_markup"]["inline_keyboard"][0][1]["callback_data"], f"r:{res['id']}:1")
        # same day again -> refused
        self.assertEqual(self.code(call, "POST", "/api/v19/tg/remind", o, tgr.RemindIn(customer_id=self.A)), 409)
        # outside hours -> refused
        keep = mezon_voice.module_clock
        mezon_voice.module_clock = lambda: datetime.now(server.LOCAL_TZ).replace(hour=22)
        self.assertEqual(self.code(call, "POST", "/api/v19/tg/remind", o, tgr.RemindIn(customer_id=self.B)), 409)
        mezon_voice.module_clock = keep
        # a different chat cannot answer
        cbq = lambda chat, data: {"callback_query": {"id": "q1", "data": data, "message": {"message_id": 77, "chat": {"id": chat}, "text": rem["text"]}}}
        self.hook(sid, cbq(502, f"r:{res['id']}:1"), secret)
        with server.connection() as db:
            self.assertIsNone(server.onerow(db, "SELECT answer FROM mezon_tg_reminders WHERE id=?", (res["id"],))["answer"])
        # customer taps "Ertaga" -> promise saved, group notified
        self.hook(sid, cbq(501, f"r:{res['id']}:1"), secret)
        tomorrow = (keep().date() + timedelta(days=1)).isoformat()
        with server.connection() as db:
            p = server.onerow(db, "SELECT * FROM mezon_debt_promises WHERE store_id=? AND customer_id=?", (sid, self.A))
        self.assertEqual(p["promise_date"], tomorrow)
        self.assertEqual(p["amount"], 1500000)
        self.assertIn("Telegram orqali javob berdi", sent("sendMessage", "-1001234567890")[-1]["text"])
        self.assertTrue(sent("editMessageText"))
        # second tap ignored
        n = len(sent("sendMessage", "-1001234567890"))
        self.hook(sid, cbq(501, f"r:{res['id']}:7"), secret)
        self.assertEqual(len(sent("sendMessage", "-1001234567890")), n)
        # bulk: A has a promise not due yet -> skipped; B (40 days) -> sent; C blocked the bot -> link removed
        res = call("POST", "/api/v19/tg/remind-bulk", o, tgr.BulkIn(min_days=0))
        self.assertEqual(res["queued"], 2)
        self.assertIn("300 000", sent("sendMessage", 502)[-1]["text"])
        with server.connection() as db:
            self.assertIsNone(server.onerow(db, "SELECT * FROM mezon_tg_links WHERE store_id=? AND customer_id=?", (sid, self.C)))
        st = call("GET", "/api/v19/tg/status", o)
        self.assertTrue(st["connected"])
        self.assertEqual(st["store_link"], "https://t.me/donchi_test_bot?start=s")
        self.assertEqual({r["answer_label"] for r in st["reminders"] if r["answer"]}, {"Ertaga"})
        # automatic mode: B was reminded just now, so nothing is sent again
        call("PUT", "/api/v19/tg/settings", o, tgr.TgSettingsIn(auto_enabled=True, auto_min_days=15, auto_every_days=3))
        self.assertEqual(tgr.AUTO_RUN()["sent"], 0)
        # /stop unlinks
        self.hook(sid, msg(502, text="/stop"), secret)
        with server.connection() as db:
            self.assertIsNone(server.onerow(db, "SELECT * FROM mezon_tg_links WHERE store_id=? AND customer_id=?", (sid, self.B)))

    def test_a2_isolation(self):
        o2 = self.o2
        # store 2 cannot see or link store 1 customers, nor use store 1's hook secret
        self.assertEqual(self.code(call, "GET", "/api/v19/tg/link/{customer_id}", o2, self.A), 404)
        self.assertEqual(self.code(call, "POST", "/api/v19/tg/remind", o2, tgr.RemindIn(customer_id=self.A)), 409)
        with self.assertRaises(HTTPException) as e:
            self.hook(o2["store_id"], {"message": {}}, self.secret(self.o1["store_id"]))
        self.assertEqual(e.exception.status_code, 401)
        self.assertEqual(call("GET", "/api/v19/tg/status", o2)["linked"], [])


if __name__ == "__main__":
    unittest.main()
