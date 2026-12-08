"""MEZON AI debt-reminder calls: safety checks, webhook signature, promise capture,
Telegram audio delivery, do-not-call and store isolation. ElevenLabs and Telegram are faked."""
import base64
import hashlib
import hmac
import json
import os
import sys
import tempfile
import time
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

TMP = tempfile.TemporaryDirectory(prefix="mezon-voice-tests-")
os.environ["DONCHI_DB_ENGINE"] = "sqlite"
os.environ["DONCHI_DATA_DIR"] = TMP.name
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import server  # noqa: E402
import mezon_voice  # noqa: E402
from fastapi import HTTPException  # noqa: E402

PASSWORD = "StagingOnly-Voice-2026-Test!"
SECRET = "whsec_test_secret"
HTTP_CALLS, TG_CALLS = [], []


class FakeRequest:
    method = "GET"

    def __init__(self):
        self.headers, self.cookies = {}, {}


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


def signed(event, ts=None):
    raw = json.dumps(event).encode()
    ts = str(ts or int(time.time()))
    sig = hmac.new(SECRET.encode(), ts.encode() + b"." + raw, hashlib.sha256).hexdigest()
    return raw, f"t={ts},v0={sig}"


class VoiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        mezon_voice.module_clock = lambda: datetime.now(server.LOCAL_TZ).replace(hour=11, minute=0)
        def fake_http(url, payload, headers, method="POST"):
            HTTP_CALLS.append((url, payload, headers))
            if url.endswith("/v1/convai/agents/create"):
                return {"agent_id": "agent_auto_123"}
            if url.endswith("/v1/convai/phone-numbers"):
                return [{"phone_number_id": "phnum_tw1", "phone_number": "+15551234567", "label": "Twilio", "provider": "twilio"},
                        {"phone_number_id": "phnum_sip1", "phone_number": "+998712000000", "label": "Uztelecom", "provider": "sip_trunk"}]
            if "/v1/convai/agents/" in url:
                return {"agent_id": url.rsplit("/", 1)[-1]}
            return {"success": True, "conversation_id": "conv_" + uuid.uuid4().hex[:10], "callSid": "CA1"}
        mezon_voice.module_http = fake_http
        mezon_voice.module_tg = lambda m, f, file=None, token='': TG_CALLS.append((m, f, file, token)) or {"ok": True}
        for k in ("ELEVENLABS_API_KEY", "ELEVENLABS_AGENT_ID", "ELEVENLABS_PHONE_NUMBER_ID"):
            os.environ.pop(k, None)
        os.environ["ELEVENLABS_WEBHOOK_SECRET"] = SECRET
        with server.connection(write=True) as db:
            db.execute("INSERT INTO users(id,username,full_name,password_hash,role,store_id,active,created_at) VALUES(?,?,?,?,?,?,?,?)",
                       (server.uid(), "vadmin", "Admin", server.pwdhash(PASSWORD), "superadmin", None, 1, server.now()))
        admin = user_by("vadmin")
        for i in (1, 2):
            server.create_store(server.StoreCreate(name=f"Voice Store {i}", username=f"vowner{i}", owner_name="Owner",
                                                   password=PASSWORD, plan="Business", store_type="feed"), user=admin)
        cls.o1, cls.o2 = user_by("vowner1"), user_by("vowner2")
        with server.connection(write=True) as db:
            db.execute("INSERT INTO users(id,username,full_name,password_hash,role,store_id,active,created_at) VALUES(?,?,?,?,?,?,?,?)",
                       (server.uid(), "vseller", "Seller", server.pwdhash(PASSWORD), "seller", cls.o1["store_id"], 1, server.now()))
        cls.seller = user_by("vseller")
        o = cls.o1
        cls.P = call("POST", "/api/products", o, server.ProductIn(name="Yem", sku="Y1", unit="qop", price=1, cost=1, stock=10000))["id"]
        mk = lambda name, phone: call("POST", "/api/customers", o, server.CustomerIn(name=name, phone=phone))["id"]
        cls.X, cls.Z, cls.W, cls.V, cls.D = (mk("Akmal fermer", "+998 90 111-22-33"), mk("Telefonsiz", ""),
                                             mk("Qarzsiz", "901112244"), mk("Eski qarzdor", "901112255"), mk("Bezovta qilmang", "901112266"))
        call("POST", "/api/shifts/open", o, server.ShiftOpen(opening_cash=0))
        sale = lambda cid, amount: call("POST", "/api/sales", o, server.SaleIn(
            client_id=uuid.uuid4().hex, customer_id=cid, lines=[server.LineIn(product_id=cls.P, qty=1, unit_price=amount)]))["id"]
        sale(cls.X, 1361000); sale(cls.Z, 50000); sale(cls.D, 70000)
        old = sale(cls.V, 250000)
        with server.connection(write=True) as db:
            db.execute("UPDATE sales SET created_at=? WHERE id=?",
                       ((datetime.now(timezone.utc) - timedelta(days=40)).isoformat(timespec="seconds"), old))

    def code(self, fn, *a, **kw):
        with self.assertRaises(HTTPException) as e:
            fn(*a, **kw)
        return e.exception.status_code

    def test_1_end_to_end(self):
        o = self.o1
        # disabled -> 409
        self.assertEqual(self.code(call, "POST", "/api/v18/voice/calls", o, mezon_voice.CallIn(customer_id=self.X)), 409)
        call("PUT", "/api/v18/voice/settings", o, mezon_voice.VoiceSettingsIn(enabled=True, telegram_chat_id="-1001234567890"))
        # ElevenLabs not configured -> 409
        self.assertEqual(self.code(call, "POST", "/api/v18/voice/calls", o, mezon_voice.CallIn(customer_id=self.X)), 409)
        os.environ.update(ELEVENLABS_API_KEY="k", ELEVENLABS_AGENT_ID="agent_1", ELEVENLABS_PHONE_NUMBER_ID="ph_1")
        # seller may not start calls
        self.assertEqual(self.code(call, "POST", "/api/v18/voice/calls", self.seller, mezon_voice.CallIn(customer_id=self.X)), 403)
        # outside calling hours
        keep = mezon_voice.module_clock
        mezon_voice.module_clock = lambda: datetime.now(server.LOCAL_TZ).replace(hour=21)
        self.assertEqual(self.code(call, "POST", "/api/v18/voice/calls", o, mezon_voice.CallIn(customer_id=self.X)), 409)
        mezon_voice.module_clock = keep
        # bad phone / no debt
        self.assertEqual(self.code(call, "POST", "/api/v18/voice/calls", o, mezon_voice.CallIn(customer_id=self.Z)), 422)
        self.assertEqual(self.code(call, "POST", "/api/v18/voice/calls", o, mezon_voice.CallIn(customer_id=self.W)), 409)
        # real call
        res = call("POST", "/api/v18/voice/calls", o, mezon_voice.CallIn(customer_id=self.X))
        url, payload, headers = HTTP_CALLS[-1]
        self.assertTrue(url.endswith("/v1/convai/twilio/outbound-call"))
        self.assertEqual(payload["to_number"], "+998901112233")
        dyn = payload["conversation_initiation_client_data"]["dynamic_variables"]
        self.assertEqual(dyn["customer_name"], "Akmal fermer")
        self.assertEqual(dyn["debt_amount_words"], "bir million uch yuz oltmish bir ming so‘m")
        self.assertEqual(headers["xi-api-key"], "k")
        # same day again -> blocked
        self.assertEqual(self.code(call, "POST", "/api/v18/voice/calls", o, mezon_voice.CallIn(customer_id=self.X)), 409)
        conv = res["conversation_id"]
        # webhook: bad / stale signature
        raw, sig = signed({"type": "post_call_transcription", "data": {"conversation_id": conv}})
        self.assertEqual(self.code(mezon_voice.PROCESS_WEBHOOK, raw, sig.replace("v0=", "v0=00")), 401)
        raw2, sig2 = signed({"type": "x", "data": {}}, ts=int(time.time()) - 4000)
        self.assertEqual(self.code(mezon_voice.PROCESS_WEBHOOK, raw2, sig2), 401)
        # transcription
        promise = (mezon_voice.module_clock().date() + timedelta(days=4)).isoformat()
        event = {"type": "post_call_transcription", "data": {
            "conversation_id": conv, "has_audio": True,
            "metadata": {"call_duration_secs": 72},
            "transcript": [{"role": "agent", "message": "Assalomu alaykum"}, {"role": "user", "message": "Juma kuni beraman"}],
            "analysis": {"transcript_summary": "Customer promised.", "data_collection_results": {
                "outcome": {"value": "promised"}, "promise_date": {"value": promise},
                "promise_amount": {"value": 500000}, "customer_note": {"value": "Hosil sotilgach juma kuni 500 ming beradi."}}}}}
        tg_before = len(TG_CALLS)
        mezon_voice.PROCESS_WEBHOOK(*signed(event))
        self.assertEqual(len(TG_CALLS), tg_before)  # waits for audio
        with server.connection() as db:
            p = server.onerow(db, "SELECT * FROM mezon_debt_promises WHERE customer_id=?", (self.X,))
            c = server.onerow(db, "SELECT * FROM mezon_voice_calls WHERE conversation_id=?", (conv,))
        self.assertEqual((p["promise_date"], p["amount"]), (promise, 500000))
        self.assertEqual((c["status"], c["outcome"], c["duration_secs"]), ("completed", "promised", 72))
        # aging now shows the promise
        aging = ep("GET", "/api/v17/debts/aging")(request=FakeRequest(), user=o)
        self.assertEqual(next(r for r in aging["rows"] if r["customer_id"] == self.X)["promise"]["date"], promise)
        # audio -> Telegram
        mp3 = b"ID3fake-mp3-bytes"
        mezon_voice.PROCESS_WEBHOOK(*signed({"type": "post_call_audio", "data": {
            "conversation_id": conv, "full_audio": base64.b64encode(mp3).decode()}}))
        method, fields, file, _tok = TG_CALLS[-1]
        self.assertEqual(method, "sendAudio")
        self.assertEqual(fields["chat_id"], "-1001234567890")
        self.assertIn("📞 Akmal fermer bilan gaplashdim", fields["caption"])
        self.assertIn("⏱ 1:12", fields["caption"])
        self.assertIn("1 361 000 so‘m", fields["caption"])
        self.assertIn("Va’da", fields["caption"])
        self.assertIn("Hosil sotilgach", fields["caption"])
        self.assertEqual(file[2], mp3)
        n = len(TG_CALLS)
        mezon_voice.PROCESS_WEBHOOK(*signed({"type": "post_call_audio", "data": {
            "conversation_id": conv, "full_audio": base64.b64encode(mp3).decode()}}))
        self.assertEqual(len(TG_CALLS), n)  # not sent twice
        # listing + isolation
        listing = call("GET", "/api/v18/voice/calls", o)
        self.assertEqual(listing["calls"][0]["outcome_label"], "To‘lashga va’da berdi")
        self.assertEqual(call("GET", "/api/v18/voice/calls", self.o2)["calls"], [])
        self.assertEqual(self.code(call, "POST", "/api/v18/voice/calls", self.o2, mezon_voice.CallIn(customer_id=self.X)), 409)
        call("PUT", "/api/v18/voice/settings", self.o2, mezon_voice.VoiceSettingsIn(enabled=True))
        self.assertEqual(self.code(call, "POST", "/api/v18/voice/calls", self.o2, mezon_voice.CallIn(customer_id=self.X)), 404)

    def test_2_do_not_call_and_failure(self):
        o = self.o1
        res = call("POST", "/api/v18/voice/calls", o, mezon_voice.CallIn(customer_id=self.D))
        mezon_voice.PROCESS_WEBHOOK(*signed({"type": "post_call_transcription", "data": {
            "conversation_id": res["conversation_id"], "has_audio": False, "metadata": {"call_duration_secs": 20},
            "analysis": {"data_collection_results": {"outcome": {"value": "do_not_call"},
                                                     "customer_note": {"value": "Boshqa qo‘ng‘iroq qilmang dedi."}}}}}))
        self.assertEqual(TG_CALLS[-1][0], "sendMessage")  # no audio -> text report
        self.assertIn("Qo‘ng‘iroq qilmaslikni so‘radi", TG_CALLS[-1][1]["text"])
        with server.connection(write=True) as db:  # pretend a day passed
            db.execute("UPDATE mezon_voice_calls SET created_at=? WHERE customer_id=?",
                       ((datetime.now(timezone.utc) - timedelta(days=2)).isoformat(timespec="seconds"), self.D))
        self.assertEqual(self.code(call, "POST", "/api/v18/voice/calls", o, mezon_voice.CallIn(customer_id=self.D)), 409)
        self.assertEqual(len(call("GET", "/api/v18/voice/calls", o)["do_not_call"]), 1)
        # call that never connects
        res = call("POST", "/api/v18/voice/calls", o, mezon_voice.CallIn(customer_id=self.V))
        mezon_voice.PROCESS_WEBHOOK(*signed({"type": "call_initiation_failure", "data": {
            "conversation_id": res["conversation_id"], "failure_reason": "busy"}}))
        self.assertIn("javob bermadi", TG_CALLS[-1][1]["text"])
        calls = call("GET", "/api/v18/voice/calls", o)["calls"]
        self.assertEqual(next(c for c in calls if c["customer_id"] == self.V)["status"], "failed")

    def test_3_auto_mode(self):
        o = self.o1
        call("PUT", "/api/v18/voice/settings", o, mezon_voice.VoiceSettingsIn(
            enabled=True, telegram_chat_id="-1001234567890", auto_enabled=True, auto_min_days=30))
        with server.connection(write=True) as db:  # forget earlier calls to V (failed ones do not count anyway)
            db.execute("DELETE FROM mezon_voice_calls WHERE customer_id=?", (self.V,))
        before = len(HTTP_CALLS)
        out = mezon_voice.AUTO_RUN()
        self.assertGreaterEqual(out["placed"], 1)
        self.assertEqual(HTTP_CALLS[before][1]["to_number"], "+998901112255")  # 40-day-old debt picked
        self.assertEqual(self.code(ep("POST", "/api/voice/auto-run"), request=FakeRequest()), 401)

    def test_4_settings_page_credentials(self):
        o = self.o2  # a store with no env fallback needed: clear env first
        saved = {k: os.environ.pop(k) for k in ("ELEVENLABS_API_KEY", "ELEVENLABS_AGENT_ID", "ELEVENLABS_PHONE_NUMBER_ID",
                                                 "ELEVENLABS_WEBHOOK_SECRET") if k in os.environ}
        try:
            self.assertEqual(self.code(call, "PUT", "/api/v18/voice/settings", o, mezon_voice.VoiceSettingsIn(
                enabled=True, tg_bot_token="not-a-token")), 422)
            call("PUT", "/api/v18/voice/settings", o, mezon_voice.VoiceSettingsIn(
                enabled=True, telegram_chat_id="-1009876543210", el_api_key="sk_store_api_key_123456",
                el_agent_id="agent_store_1", el_phone_number_id="phnum_store_1", el_telephony="sip",
                el_webhook_secret="wsec_store_secret_99", tg_bot_token="123456789:AAH-store-bot-token-abcdefghij"))
            with server.connection() as db:
                row = server.onerow(db, "SELECT * FROM mezon_voice_settings WHERE store_id=?", (o["store_id"],))
            self.assertTrue(row["el_api_key_enc"].startswith("v1:"))
            self.assertNotIn("sk_store_api_key", json.dumps(row))          # encrypted at rest
            got = call("GET", "/api/v18/voice/settings", o)
            self.assertNotIn("sk_store_api_key_123456", json.dumps(got))     # never sent back
            self.assertEqual(got["config"]["hints"]["api_key"], "••••3456")
            self.assertEqual(got["config"]["source"]["api_key"], "store")
            # saving again without the key keeps it
            call("PUT", "/api/v18/voice/settings", o, mezon_voice.VoiceSettingsIn(enabled=True, telegram_chat_id="-1009876543210"))
            self.assertTrue(call("GET", "/api/v18/voice/settings", o)["config"]["api_key"])
            # store customer with debt, then a call uses the store's own credentials over SIP
            cust = call("POST", "/api/customers", o, server.CustomerIn(name="Do‘kon 2 mijozi", phone="901119999"))["id"]
            p2 = call("POST", "/api/products", o, server.ProductIn(name="Un", sku="U1", unit="qop", price=1, cost=1, stock=100))["id"]
            call("POST", "/api/shifts/open", o, server.ShiftOpen(opening_cash=0))
            call("POST", "/api/sales", o, server.SaleIn(client_id=uuid.uuid4().hex, customer_id=cust,
                 lines=[server.LineIn(product_id=p2, qty=1, unit_price=80000)]))
            res = call("POST", "/api/v18/voice/calls", o, mezon_voice.CallIn(customer_id=cust))
            url, payload, headers = HTTP_CALLS[-1]
            self.assertTrue(url.endswith("/v1/convai/sip-trunk/outbound-call"))
            self.assertEqual((headers["xi-api-key"], payload["agent_id"], payload["agent_phone_number_id"]),
                             ("sk_store_api_key_123456", "agent_store_1", "phnum_store_1"))
            # webhook signed with the STORE secret is accepted; the global one is not configured
            global SECRET
            old, SECRET = SECRET, "wsec_store_secret_99"
            try:
                mezon_voice.PROCESS_WEBHOOK(*signed({"type": "post_call_audio", "data": {
                    "conversation_id": res["conversation_id"], "full_audio": base64.b64encode(b"ID3").decode()}}))
            finally:
                SECRET = old
            self.assertEqual(TG_CALLS[-1][3], "123456789:AAH-store-bot-token-abcdefghij")
            self.assertEqual(TG_CALLS[-1][1]["chat_id"], "-1009876543210")
            # wrong secret rejected
            self.assertEqual(self.code(mezon_voice.PROCESS_WEBHOOK, *signed({"type": "post_call_audio", "data": {
                "conversation_id": res["conversation_id"], "full_audio": ""}})), 401)
            # test call to the owner's own phone
            t = call("POST", "/api/v18/voice/test-call", o, mezon_voice.TestCallIn(phone="+998 93 555 44 33"))
            self.assertEqual(HTTP_CALLS[-1][1]["to_number"], "+998935554433")
            self.assertEqual(HTTP_CALLS[-1][1]["conversation_initiation_client_data"]["dynamic_variables"]["debt_amount_words"], "yuz ming so‘m")
            listing = call("GET", "/api/v18/voice/calls", o)["calls"]
            self.assertTrue(any(c["is_test"] and c["id"] == t["id"] for c in listing))
            # clearing a credential
            call("PUT", "/api/v18/voice/settings", o, mezon_voice.VoiceSettingsIn(enabled=True, clear=["el_api_key"]))
            self.assertFalse(call("GET", "/api/v18/voice/settings", o)["config"]["api_key"])
        finally:
            os.environ.update(saved)

    def test_4b_auto_agent_and_numbers(self):
        o = self.o2
        saved = os.environ.pop("ELEVENLABS_AGENT_ID", None)
        self.addCleanup(lambda: saved and os.environ.__setitem__("ELEVENLABS_AGENT_ID", saved))
        call("PUT", "/api/v18/voice/settings", o, mezon_voice.VoiceSettingsIn(enabled=True, el_api_key="sk_auto_key_000111",
             clear=["el_agent_id"]))
        res = call("POST", "/api/v18/voice/setup-agent", o, mezon_voice.SetupAgentIn())
        self.assertEqual((res["agent_id"], res["created"]), ("agent_auto_123", True))
        url, payload, headers = HTTP_CALLS[-1]
        self.assertEqual(payload["conversation_config"]["agent"]["language"], "uz")
        self.assertEqual(payload["conversation_config"]["tts"]["model_id"], "eleven_v3_conversational")
        self.assertIn("promise_date", payload["platform_settings"]["data_collection"])
        self.assertEqual(headers["xi-api-key"], "sk_auto_key_000111")
        self.assertEqual(call("GET", "/api/v18/voice/settings", o)["config"]["hints"]["agent_id"], "agent_auto_123")
        again = call("POST", "/api/v18/voice/setup-agent", o, mezon_voice.SetupAgentIn(voice_id="abcdefghij12345"))
        self.assertFalse(again["created"])  # second time updates the same agent
        nums = call("GET", "/api/v18/voice/phone-numbers", o)["numbers"]
        self.assertEqual([(n["phone_number_id"], n["telephony"]) for n in nums], [("phnum_tw1", "twilio"), ("phnum_sip1", "sip")])
        self.assertEqual(self.code(call, "POST", "/api/v18/voice/setup-agent", self.seller, mezon_voice.SetupAgentIn()), 403)

    def test_5_encryption(self):
        blob = mezon_voice.encrypt("secret-value")
        self.assertEqual(mezon_voice.decrypt(blob), "secret-value")
        i = len(blob) // 2
        tampered = blob[:i] + ("A" if blob[i] != "A" else "B") + blob[i + 1:]
        self.assertEqual(mezon_voice.decrypt(tampered), "")
        self.assertNotEqual(mezon_voice.encrypt("x"), mezon_voice.encrypt("x"))

    def test_6_words_and_phone(self):
        self.assertEqual(mezon_voice.uz_words(2515000), "ikki million besh yuz o‘n besh ming")
        self.assertEqual(mezon_voice.uz_words(456000), "to‘rt yuz ellik olti ming")
        self.assertEqual(mezon_voice.normalize_phone("90 123 45 67"), "+998901234567")
        self.assertIsNone(mezon_voice.normalize_phone("123"))


if __name__ == "__main__":
    unittest.main()
