"""MEZON AI qo'ng'iroq agenti (ElevenLabs Agents + Telegram).

Oqim:
  1. Egasi/menejer «AI qo'ng'iroq» bosadi (yoki avtomatik rejim cron orqali ishga tushadi).
  2. Server cheklovlarni tekshiradi (soat, haftalik limit, «qo'ng'iroq qilmang» ro'yxati,
     qarz > 0, telefon raqami to'g'ri) va ElevenLabs orqali chiquvchi qo'ng'iroq qiladi.
     Agentga mijoz ismi, qarz summasi (raqam va so'z bilan), do'kon nomi va bugungi sana beriladi.
  3. Qo'ng'iroqdan keyin ElevenLabs ikki webhook yuboradi:
       post_call_transcription — xulosa, va'da sanasi/summasi, natija;
       post_call_audio         — butun suhbatning MP3 yozuvi.
     Imzo (HMAC) tekshiriladi. Va'da avtomatik «Qarz nazorati»ga yoziladi.
  4. Telegram guruhga audio yuboriladi, ostida: «📞 <Mijoz> bilan gaplashdim · 1:12 · va'da …».

Maxfiy kalitlar faqat muhit o'zgaruvchilarida saqlanadi (bazaga yozilmaydi, API qaytarmaydi):
  ELEVENLABS_API_KEY, ELEVENLABS_AGENT_ID, ELEVENLABS_PHONE_NUMBER_ID,
  ELEVENLABS_TELEPHONY (twilio | sip, standart: twilio), ELEVENLABS_WEBHOOK_SECRET,
  DONCHI_TELEGRAM_BOT_TOKEN, MEZON_CRON_TOKEN (avtomatik rejim uchun).
Audio bazada saqlanmaydi — faqat Telegram guruhga yuboriladi.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import time
import urllib.error
import urllib.request
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, Request
from pydantic import BaseModel, Field

ELEVEN_API = os.environ.get('ELEVENLABS_API_BASE', 'https://api.elevenlabs.io').rstrip('/')
WEBHOOK_TOLERANCE = 30 * 60
OUTCOMES = {
    'promised': 'To‘lashga va’da berdi', 'partial_promise': 'Qisman to‘lashga va’da berdi',
    'refused': 'To‘lashdan bosh tortdi', 'disputed': 'Qarzga e’tiroz bildirdi',
    'wrong_person': 'Boshqa odam javob berdi', 'callback': 'Keyinroq qo‘ng‘iroq qilishni so‘radi',
    'do_not_call': 'Qo‘ng‘iroq qilmaslikni so‘radi', 'no_answer': 'Javob bo‘lmadi', 'unclear': 'Natija aniq emas',
}
STATUS = ('queued', 'calling', 'completed', 'failed')

SCHEMA = """
CREATE TABLE IF NOT EXISTS mezon_voice_settings(
  store_id TEXT PRIMARY KEY REFERENCES stores(id),
  enabled INTEGER NOT NULL DEFAULT 0,
  telegram_chat_id TEXT NOT NULL DEFAULT '',
  hour_start INTEGER NOT NULL DEFAULT 9,
  hour_end INTEGER NOT NULL DEFAULT 20,
  weekly_limit INTEGER NOT NULL DEFAULT 2,
  auto_enabled INTEGER NOT NULL DEFAULT 0,
  auto_min_days INTEGER NOT NULL DEFAULT 30,
  el_api_key_enc TEXT NOT NULL DEFAULT '',
  el_agent_id TEXT NOT NULL DEFAULT '',
  el_phone_number_id TEXT NOT NULL DEFAULT '',
  el_telephony TEXT NOT NULL DEFAULT '',
  el_webhook_secret_enc TEXT NOT NULL DEFAULT '',
  tg_bot_token_enc TEXT NOT NULL DEFAULT '',
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS mezon_voice_calls(
  id TEXT PRIMARY KEY,
  store_id TEXT NOT NULL REFERENCES stores(id),
  customer_id TEXT REFERENCES customers(id),
  customer_name TEXT NOT NULL DEFAULT '',
  is_test INTEGER NOT NULL DEFAULT 0,
  phone TEXT NOT NULL,
  debt_amount REAL NOT NULL,
  status TEXT NOT NULL,
  trigger TEXT NOT NULL DEFAULT 'manual',
  conversation_id TEXT,
  requested_by TEXT REFERENCES users(id),
  created_at TEXT NOT NULL,
  ended_at TEXT,
  duration_secs INTEGER,
  outcome TEXT,
  promise_date TEXT,
  promise_amount REAL,
  summary TEXT,
  transcript TEXT,
  telegram_sent INTEGER NOT NULL DEFAULT 0,
  error TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS mezon_voice_calls_conv ON mezon_voice_calls(conversation_id);
CREATE INDEX IF NOT EXISTS mezon_voice_calls_store ON mezon_voice_calls(store_id,created_at);
CREATE INDEX IF NOT EXISTS mezon_voice_calls_customer ON mezon_voice_calls(store_id,customer_id,created_at);
CREATE TABLE IF NOT EXISTS mezon_voice_dnc(
  store_id TEXT NOT NULL REFERENCES stores(id),
  customer_id TEXT NOT NULL REFERENCES customers(id),
  reason TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  PRIMARY KEY(store_id,customer_id)
)
"""


class VoiceSettingsIn(BaseModel):
    enabled: bool = False
    telegram_chat_id: str = Field(default='', max_length=30)
    hour_start: int = 9
    hour_end: int = 20
    weekly_limit: int = 2
    auto_enabled: bool = False
    auto_min_days: int = 30
    # Credentials: None or '' = keep the saved value; names in clear[] = delete it.
    el_api_key: Optional[str] = Field(default=None, max_length=300)
    el_agent_id: Optional[str] = Field(default=None, max_length=120)
    el_phone_number_id: Optional[str] = Field(default=None, max_length=120)
    el_telephony: Optional[str] = Field(default=None, max_length=10)
    el_webhook_secret: Optional[str] = Field(default=None, max_length=300)
    tg_bot_token: Optional[str] = Field(default=None, max_length=200)
    clear: list[str] = Field(default_factory=list)


class SetupAgentIn(BaseModel):
    voice_id: str = Field(default='', max_length=60)


class TestCallIn(BaseModel):
    phone: str = Field(min_length=7, max_length=30)


class CallIn(BaseModel):
    customer_id: str = Field(min_length=1, max_length=80)


# ------------------------------------------------------------------ helpers

def env(name: str) -> str:
    return (os.environ.get(name) or '').strip()


def _key() -> bytes:
    from server import SECRET
    return hmac.new(SECRET, b'mezon-voice-credentials-v1', hashlib.sha256).digest()


def _stream(key: bytes, nonce: bytes, n: int) -> bytes:
    out, i = bytearray(), 0
    while len(out) < n:
        out += hmac.new(key, nonce + i.to_bytes(4, 'big'), hashlib.sha256).digest()
        i += 1
    return bytes(out[:n])


def encrypt(text: str) -> str:
    """Authenticated encryption (HMAC-SHA256 keystream + tag) keyed by the server session secret."""
    if not text:
        return ''
    key, nonce = _key(), os.urandom(16)
    data = text.encode()
    ct = bytes(a ^ b for a, b in zip(data, _stream(key, nonce, len(data))))
    tag = hmac.new(key, b'tag' + nonce + ct, hashlib.sha256).digest()[:16]
    return 'v1:' + base64.urlsafe_b64encode(nonce + tag + ct).decode()


def decrypt(blob: str) -> str:
    if not blob or not blob.startswith('v1:'):
        return ''
    try:
        raw = base64.urlsafe_b64decode(blob[3:].encode())
    except (ValueError, TypeError):
        return ''
    nonce, tag, ct = raw[:16], raw[16:32], raw[32:]
    key = _key()
    if not hmac.compare_digest(tag, hmac.new(key, b'tag' + nonce + ct, hashlib.sha256).digest()[:16]):
        return ''
    return bytes(a ^ b for a, b in zip(ct, _stream(key, nonce, len(ct)))).decode('utf-8', 'replace')


def creds(st: Optional[dict]) -> dict:
    """Store values first (entered in Sozlamalar), server environment variables as fallback."""
    st = st or {}
    def pick(store_val, env_name):
        return (store_val or '').strip() or env(env_name)
    return {
        'api_key': pick(decrypt(st.get('el_api_key_enc', '')), 'ELEVENLABS_API_KEY'),
        'agent_id': pick(st.get('el_agent_id'), 'ELEVENLABS_AGENT_ID'),
        'phone_number_id': pick(st.get('el_phone_number_id'), 'ELEVENLABS_PHONE_NUMBER_ID'),
        'telephony': (pick(st.get('el_telephony'), 'ELEVENLABS_TELEPHONY') or 'twilio').lower(),
        'webhook_secret': pick(decrypt(st.get('el_webhook_secret_enc', '')), 'ELEVENLABS_WEBHOOK_SECRET'),
        'tg_token': pick(decrypt(st.get('tg_bot_token_enc', '')), 'DONCHI_TELEGRAM_BOT_TOKEN') or env('YEMPRO_TELEGRAM_BOT_TOKEN'),
    }


def _mask(v: str) -> str:
    return ('••••' + v[-4:]) if len(v) > 8 else ('••••' if v else '')


def config_status(st: Optional[dict] = None) -> dict:
    c = creds(st)
    st = st or {}
    src = lambda store_val: 'store' if store_val else 'env'
    return {
        'api_key': bool(c['api_key']), 'agent_id': bool(c['agent_id']), 'phone_number_id': bool(c['phone_number_id']),
        'webhook_secret': bool(c['webhook_secret']), 'telegram_bot': bool(c['tg_token']),
        'cron_token': bool(env('MEZON_CRON_TOKEN')), 'telephony': c['telephony'],
        'hints': {'api_key': _mask(c['api_key']), 'agent_id': c['agent_id'], 'phone_number_id': c['phone_number_id'],
                  'webhook_secret': _mask(c['webhook_secret']), 'telegram_bot': _mask(c['tg_token'])},
        'source': {'api_key': src(st.get('el_api_key_enc')), 'agent_id': src(st.get('el_agent_id')),
                   'phone_number_id': src(st.get('el_phone_number_id')), 'webhook_secret': src(st.get('el_webhook_secret_enc')),
                   'telegram_bot': src(st.get('tg_bot_token_enc'))},
    }


def normalize_phone(raw: str) -> Optional[str]:
    """Uzbek numbers -> E.164 (+998XXXXXXXXX). Other international numbers starting with + are kept."""
    s = (raw or '').strip()
    digits = re.sub(r'\D', '', s)
    if len(digits) == 9:
        return '+998' + digits
    if len(digits) == 12 and digits.startswith('998'):
        return '+' + digits
    if s.startswith('+') and 8 <= len(digits) <= 15 and not digits.startswith('998'):
        return '+' + digits
    return None


_ONES = ['', 'bir', 'ikki', 'uch', 'to‘rt', 'besh', 'olti', 'yetti', 'sakkiz', 'to‘qqiz']
_TENS = ['', 'o‘n', 'yigirma', 'o‘ttiz', 'qirq', 'ellik', 'oltmish', 'yetmish', 'sakson', 'to‘qson']


def _under_thousand(n: int) -> str:
    h, r = divmod(n, 100)
    t, o = divmod(r, 10)
    parts = []
    if h:
        parts.append('yuz' if h == 1 else _ONES[h] + ' yuz')
    if t:
        parts.append(_TENS[t])
    if o:
        parts.append(_ONES[o])
    return ' '.join(parts)


def uz_words(n: float) -> str:
    """1361000 -> 'bir million uch yuz oltmish bir ming'. Integer part only."""
    n = int(round(n))
    if n == 0:
        return 'nol'
    out = []
    for value, word in ((10 ** 9, 'milliard'), (10 ** 6, 'million'), (1000, 'ming')):
        q, n = divmod(n, value)
        if q:
            out.append(('' if (q == 1 and word == 'ming') else _under_thousand(q) + ' ') + word)
    if n:
        out.append(_under_thousand(n))
    return ' '.join(out).strip()


def group_digits(n: float) -> str:
    return f'{int(round(n)):,}'.replace(',', ' ')


WEEKDAYS = ['dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba', 'yakshanba']
MONTHS = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']


def uz_date(d: date) -> str:
    return f'{d.day}-{MONTHS[d.month - 1]}, {WEEKDAYS[d.weekday()]}'


def verify_signature(raw: bytes, header: str, secret: str, now_ts: Optional[int] = None) -> bool:
    """ElevenLabs-Signature: t=<ts>,v0=<hex hmac_sha256(secret, f'{ts}.{body}')>; 30-min window."""
    if not header or not secret:
        return False
    parts = [p.strip() for p in header.split(',')]
    ts = next((p[2:] for p in parts if p.startswith('t=')), '')
    sigs = [p[3:] for p in parts if p.startswith('v0=')]
    if not ts.isdigit() or not sigs:
        return False
    if abs((now_ts or int(time.time())) - int(ts)) > WEBHOOK_TOLERANCE:
        return False
    expected = hmac.new(secret.encode(), ts.encode() + b'.' + raw, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, s) for s in sigs)


def fmt_duration(secs) -> str:
    s = int(secs or 0)
    return f'{s // 60}:{s % 60:02d}'


# ---- outbound HTTP (patched in tests) ----

def http_json(url: str, payload: Optional[dict], headers: dict, timeout: int = 20, method: str = 'POST') -> dict:
    req = urllib.request.Request(url, data=None if payload is None else json.dumps(payload).encode(), method=method,
                                 headers={'Content-Type': 'application/json', **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read(200000) or b'{}')
    except urllib.error.HTTPError as exc:
        detail = exc.read(2000).decode('utf-8', 'replace')
        raise RuntimeError(f'HTTP {exc.code}: {detail[:300]}') from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise RuntimeError(str(exc)[:300]) from exc


def telegram_send(method: str, fields: dict, file_field: Optional[tuple] = None, token: str = '') -> dict:
    """Telegram Bot API call. file_field = (name, filename, bytes, mime)."""
    token = token or env('DONCHI_TELEGRAM_BOT_TOKEN') or env('YEMPRO_TELEGRAM_BOT_TOKEN')
    if not token:
        raise RuntimeError('Telegram bot token sozlanmagan')
    url = f'https://api.telegram.org/bot{token}/{method}'
    if file_field:
        boundary = 'mezon' + uuid.uuid4().hex
        body = bytearray()
        for k, v in fields.items():
            body += f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
        name, filename, data, mime = file_field
        body += (f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
                 f'Content-Type: {mime}\r\n\r\n').encode() + data + b'\r\n'
        body += f'--{boundary}--\r\n'.encode()
        req = urllib.request.Request(url, data=bytes(body), method='POST',
                                     headers={'Content-Type': f'multipart/form-data; boundary={boundary}'})
    else:
        req = urllib.request.Request(url, data=json.dumps(fields).encode(), method='POST',
                                     headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            ans = json.loads(resp.read(20000) or b'{}')
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f'Telegram HTTP {exc.code}: {exc.read(800).decode("utf-8", "replace")}') from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise RuntimeError(f'Telegram: {exc}') from exc
    if not ans.get('ok'):
        raise RuntimeError('Telegram rad etdi: ' + str(ans.get('description', ''))[:200])
    return ans


def explain_telegram_error(msg: str) -> str:
    m = (msg or '').lower()
    if 'unauthorized' in m or 'http 401' in m or 'http 404' in m and 'bot' in m:
        return 'Telegram bot tokeni noto‘g‘ri. @BotFather bergan tokenni qayta nusxalab kiriting.'
    if 'upgraded to a supergroup' in m or 'migrate_to_chat_id' in m:
        new_id = re.search(r'-100\d+', msg or '')
        return 'Guruh supergroup’ga aylangan — yangi guruh ID: ' + (new_id.group(0) if new_id else '-100… bilan boshlanadigan ID') + '. Shuni kiriting.'
    if 'chat not found' in m:
        return 'Guruh topilmadi: guruh ID noto‘g‘ri yoki bot guruhga qo‘shilmagan. Botni guruhga qo‘shing va ID ni (-100… bilan) tekshiring.'
    if 'not a member' in m or 'kicked' in m or 'forbidden' in m:
        return 'Bot guruhda emas yoki yozishga ruxsati yo‘q. Botni guruhga qo‘shib, admin qiling.'
    if 'not enough rights' in m:
        return 'Botda guruhga xabar yozish huquqi yo‘q. Botni admin qiling.'
    return 'Telegram xabarni qabul qilmadi: ' + (msg or '')[:200]


def build_caption(call: dict, customer_name: str, store_name: str) -> str:
    lines = [f'📞 {customer_name} bilan gaplashdim']
    meta = []
    if call.get('duration_secs') is not None:
        meta.append(f'⏱ {fmt_duration(call["duration_secs"])}')
    meta.append(f'💰 Qarz: {group_digits(call["debt_amount"])} so‘m')
    lines.append(' · '.join(meta))
    outcome = OUTCOMES.get(call.get('outcome') or '', None)
    if outcome:
        lines.append(f'📌 {outcome}')
    if call.get('promise_date'):
        try:
            pd = date.fromisoformat(call['promise_date'])
            p = f'📅 Va’da: {pd.strftime("%d.%m.%Y")}'
        except ValueError:
            p = f'📅 Va’da: {call["promise_date"]}'
        if call.get('promise_amount'):
            p += f' — {group_digits(call["promise_amount"])} so‘m'
        lines.append(p)
    if call.get('summary'):
        lines.append(f'📝 {call["summary"]}')
    lines.append(f'☎️ {call["phone"]} · 🏪 {store_name}')
    text = '\n'.join(lines)
    return text if len(text) <= 1000 else text[:997] + '…'


# ------------------------------------------------------------------ install

def install(app):
    from server import (connection, allrows, onerow, uid, now, http, audit, get_user,
                        store_from, require_feature, LOCAL_TZ)

    with connection() as db:
        db.executescript(SCHEMA)

    def settings_for(db, sid):
        row = onerow(db, 'SELECT * FROM mezon_voice_settings WHERE store_id=?', (sid,))
        return row or {'store_id': sid, 'enabled': 0, 'telegram_chat_id': '', 'hour_start': 9, 'hour_end': 20,
                       'weekly_limit': 2, 'auto_enabled': 0, 'auto_min_days': 30, 'el_api_key_enc': '', 'el_agent_id': '',
                       'el_phone_number_id': '', 'el_telephony': '', 'el_webhook_secret_enc': '', 'tg_bot_token_enc': '',
                       'updated_at': None}

    def balance_for(db, sid, customer_id):
        from mezon_debt_receipts import debt_statement
        return debt_statement(db, sid, customer_id)

    def check_and_create(db, shop, user, customer_id, trigger):
        """All safety checks. Returns (call_row, dynamic_variables)."""
        sid = shop['id']
        st = settings_for(db, sid)
        if not st['enabled']:
            http(409, 'AI qo‘ng‘iroq o‘chirilgan. Sozlamalarda yoqing')
        cfg = config_status(st)
        missing = [k for k in ('api_key', 'agent_id', 'phone_number_id') if not cfg[k]]
        if missing:
            http(409, 'ElevenLabs sozlanmagan (Sozlamalar → AI qo‘ng‘iroq): ' + ', '.join(missing))
        now_l = module_clock()
        if not (st['hour_start'] <= now_l.hour < st['hour_end']):
            http(409, f'Qo‘ng‘iroq faqat {st["hour_start"]:02d}:00–{st["hour_end"]:02d}:00 oralig‘ida mumkin')
        cust = onerow(db, 'SELECT id,name,phone FROM customers WHERE id=? AND store_id=?', (customer_id, sid))
        if not cust:
            http(404, 'Mijoz topilmadi')
        if onerow(db, 'SELECT customer_id FROM mezon_voice_dnc WHERE store_id=? AND customer_id=?', (sid, customer_id)):
            http(409, 'Bu mijoz qo‘ng‘iroq qilmaslikni so‘ragan')
        phone = normalize_phone(cust['phone'])
        if not phone:
            http(422, 'Mijozning telefon raqami noto‘g‘ri yoki yo‘q')
        bal = balance_for(db, sid, customer_id)
        if bal['remaining'] <= 0:
            http(409, 'Mijozda qarz yo‘q')
        day_ago = (datetime.now(timezone.utc) - timedelta(hours=20)).isoformat(timespec='seconds')
        if onerow(db, """SELECT id FROM mezon_voice_calls WHERE store_id=? AND customer_id=? AND created_at>=?
                         AND status!='failed'""", (sid, customer_id, day_ago)):
            http(409, 'Bu mijozga bugun allaqachon qo‘ng‘iroq qilingan')
        week_ago = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(timespec='seconds')
        n = onerow(db, """SELECT COUNT(*) AS n FROM mezon_voice_calls WHERE store_id=? AND customer_id=? AND created_at>=?
                          AND status!='failed'""", (sid, customer_id, week_ago))['n']
        if n >= st['weekly_limit']:
            http(409, f'Haftalik limit: bu mijozga 7 kunda {st["weekly_limit"]} martadan ko‘p qo‘ng‘iroq qilinmaydi')
        cid = uid()
        db.execute("""INSERT INTO mezon_voice_calls(id,store_id,customer_id,customer_name,phone,debt_amount,status,trigger,requested_by,created_at)
                      VALUES(?,?,?,?,?,?,?,?,?,?)""",
                   (cid, sid, customer_id, cust['name'], phone, bal['remaining'], 'queued', trigger, user['id'] if user else None, now()))
        today = now_l.date()
        dyn = {
            'customer_name': cust['name'],
            'debt_amount': f'{group_digits(bal["remaining"])} so‘m',
            'debt_amount_words': uz_words(bal['remaining']) + ' so‘m',
            'store_name': shop['name'],
            'store_phone': shop.get('phone') or '',
            'today': today.isoformat(),
            'today_text': uz_date(today),
            'mezon_call_id': cid,
        }
        return {'id': cid, 'phone': phone, 'customer_name': cust['name'], 'creds': creds(st)}, dyn

    def place_call(call, dyn):
        c = call['creds']
        path = '/v1/convai/sip-trunk/outbound-call' if c['telephony'] == 'sip' else '/v1/convai/twilio/outbound-call'
        payload = {'agent_id': c['agent_id'], 'agent_phone_number_id': c['phone_number_id'],
                   'to_number': call['phone'], 'conversation_initiation_client_data': {'dynamic_variables': dyn}}
        try:
            res = module_http(ELEVEN_API + path, payload, {'xi-api-key': c['api_key']})
        except RuntimeError as exc:
            res = {'success': False, 'message': str(exc)}
        with connection(write=True) as db:
            if res.get('success') is False or not res.get('conversation_id'):
                db.execute("UPDATE mezon_voice_calls SET status='failed',error=?,ended_at=? WHERE id=?",
                           (str(res.get('message') or 'Qo‘ng‘iroq boshlanmadi')[:500], now(), call['id']))
                return False, str(res.get('message') or 'Qo‘ng‘iroq boshlanmadi')
            db.execute("UPDATE mezon_voice_calls SET status='calling',conversation_id=? WHERE id=?",
                       (res['conversation_id'], call['id']))
        return True, res['conversation_id']

    # -------------------------------------------------------------- routes

    @app.get('/api/v18/voice/settings')
    def voice_settings(request: Request, user=Depends(get_user)):
        with connection() as db:
            shop = store_from(request, user, db, ['owner', 'manager'])
            st = settings_for(db, shop['id'])
            return {'settings': {k: st[k] for k in ('enabled', 'telegram_chat_id', 'hour_start', 'hour_end',
                                                     'weekly_limit', 'auto_enabled', 'auto_min_days')},
                    'config': config_status(st), 'webhook_path': '/api/voice/elevenlabs/webhook'}

    @app.put('/api/v18/voice/settings')
    def voice_settings_save(payload: VoiceSettingsIn, request: Request, user=Depends(get_user)):
        chat = payload.telegram_chat_id.strip()
        if chat and not re.fullmatch(r'-?\d{5,22}', chat):
            http(422, 'Telegram guruh ID raqam bo‘lishi kerak (masalan -1001234567890)')
        if not (6 <= payload.hour_start < payload.hour_end <= 22):
            http(422, 'Qo‘ng‘iroq soatlari 06:00–22:00 oralig‘ida bo‘lishi kerak')
        if not 1 <= payload.weekly_limit <= 3:
            http(422, 'Haftalik limit 1–3 bo‘lishi kerak')
        if not 7 <= payload.auto_min_days <= 365:
            http(422, 'Avtomatik rejim uchun qarz yoshi 7–365 kun bo‘lishi kerak')
        if payload.el_telephony not in (None, '', 'twilio', 'sip'):
            http(422, 'Telefon ulanishi: twilio yoki sip')
        for name in ('el_agent_id', 'el_phone_number_id'):
            v = (getattr(payload, name) or '').strip()
            if v and not re.fullmatch(r'[A-Za-z0-9_-]{4,120}', v):
                http(422, 'ID faqat harf, raqam, _ va - dan iborat bo‘lishi kerak')
        tok = (payload.tg_bot_token or '').strip()
        if tok and not re.fullmatch(r'\d{5,15}:[A-Za-z0-9_-]{20,80}', tok):
            http(422, 'Telegram bot tokeni noto‘g‘ri (masalan 123456:ABC...)')
        with connection(write=True) as db:
            shop = store_from(request, user, db, ['owner'])
            require_feature(db, shop, 'debts')
            prev = settings_for(db, shop['id'])
            secret_cols = {'el_api_key': 'el_api_key_enc', 'el_webhook_secret': 'el_webhook_secret_enc', 'tg_bot_token': 'tg_bot_token_enc'}
            plain_cols = {'el_agent_id': 'el_agent_id', 'el_phone_number_id': 'el_phone_number_id', 'el_telephony': 'el_telephony'}
            vals = {}
            for f, col in {**secret_cols, **plain_cols}.items():
                new = (getattr(payload, f) or '').strip()
                if f in payload.clear:
                    vals[col] = ''
                elif new:
                    vals[col] = encrypt(new) if f in secret_cols else new
                else:
                    vals[col] = prev.get(col) or ''
            db.execute("""INSERT INTO mezon_voice_settings(store_id,enabled,telegram_chat_id,hour_start,hour_end,weekly_limit,
                          auto_enabled,auto_min_days,el_api_key_enc,el_agent_id,el_phone_number_id,el_telephony,el_webhook_secret_enc,
                          tg_bot_token_enc,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                          ON CONFLICT(store_id) DO UPDATE SET enabled=excluded.enabled,telegram_chat_id=excluded.telegram_chat_id,
                          hour_start=excluded.hour_start,hour_end=excluded.hour_end,weekly_limit=excluded.weekly_limit,
                          auto_enabled=excluded.auto_enabled,auto_min_days=excluded.auto_min_days,el_api_key_enc=excluded.el_api_key_enc,
                          el_agent_id=excluded.el_agent_id,el_phone_number_id=excluded.el_phone_number_id,el_telephony=excluded.el_telephony,
                          el_webhook_secret_enc=excluded.el_webhook_secret_enc,tg_bot_token_enc=excluded.tg_bot_token_enc,
                          updated_at=excluded.updated_at""",
                       (shop['id'], int(payload.enabled), chat, payload.hour_start, payload.hour_end, payload.weekly_limit,
                        int(payload.auto_enabled), payload.auto_min_days, vals['el_api_key_enc'], vals['el_agent_id'],
                        vals['el_phone_number_id'], vals['el_telephony'], vals['el_webhook_secret_enc'], vals['tg_bot_token_enc'], now()))
            changed = sorted(f for f in (*secret_cols, *plain_cols) if f in payload.clear or (getattr(payload, f) or '').strip())
            audit(db, shop['id'], user, 'VOICE_SETTINGS', {'enabled': payload.enabled, 'auto': payload.auto_enabled, 'credentials_changed': changed})
        return {'ok': True}

    @app.post('/api/v18/voice/telegram-test')
    def voice_tg_test(request: Request, user=Depends(get_user)):
        with connection() as db:
            shop = store_from(request, user, db, ['owner'])
            st = settings_for(db, shop['id'])
        if not st['telegram_chat_id']:
            http(409, 'Telegram guruh ID kiritilmagan')
        try:
            module_tg('sendMessage', {'chat_id': st['telegram_chat_id'],
                                      'text': f'✅ MEZON AI qo‘ng‘iroq agenti ulandi\n🏪 {shop["name"]}'}, None, creds(st)['tg_token'])
        except RuntimeError as exc:
            http(400, explain_telegram_error(str(exc)))
        return {'ok': True}

    @app.post('/api/v18/voice/calls')
    def voice_call(payload: CallIn, request: Request, user=Depends(get_user)):
        with connection(write=True) as db:
            shop = store_from(request, user, db, ['owner', 'manager'])
            require_feature(db, shop, 'debts')
            call, dyn = check_and_create(db, shop, user, payload.customer_id, 'manual')
            audit(db, shop['id'], user, 'VOICE_CALL_REQUESTED', {'call': call['id'], 'customer': payload.customer_id})
        ok, info = place_call(call, dyn)
        if not ok:
            http(400, 'Qo‘ng‘iroq boshlanmadi: ' + info)
        return {'ok': True, 'id': call['id'], 'conversation_id': info}

    @app.post('/api/v18/voice/setup-agent')
    def voice_setup_agent(payload: SetupAgentIn, request: Request, user=Depends(get_user)):
        """Create (or update) the Uzbek debt-reminder agent in the owner's ElevenLabs account."""
        voice = payload.voice_id.strip()
        if voice and not re.fullmatch(r'[A-Za-z0-9]{10,40}', voice):
            http(422, 'Voice ID noto‘g‘ri')
        with connection() as db:
            shop = store_from(request, user, db, ['owner'])
            st = settings_for(db, shop['id'])
        c = creds(st)
        if not c['api_key']:
            http(409, 'Avval ElevenLabs API kalitini kiriting va Saqlang')
        cfg = agent_config(voice)
        headers = {'xi-api-key': c['api_key']}
        try:
            if c['agent_id']:
                module_http(f'{ELEVEN_API}/v1/convai/agents/{c["agent_id"]}', cfg, headers, method='PATCH')
                agent_id, created = c['agent_id'], False
            else:
                res = module_http(f'{ELEVEN_API}/v1/convai/agents/create', cfg, headers)
                agent_id, created = res.get('agent_id'), True
        except RuntimeError as exc:
            msg = str(exc)
            detail = ''
            try:
                body = json.loads(msg.split(':', 1)[1]) if ':' in msg else {}
                d = body.get('detail') if isinstance(body, dict) else None
                detail = (d.get('message') or d.get('status') or '') if isinstance(d, dict) else str(d or '')
            except (ValueError, IndexError, AttributeError):
                detail = msg[:200]
            if 'missing_permission' in msg or 'permission' in detail.lower():
                http(400, 'ElevenLabs kalitida ruxsat yetishmayapti: ' + detail[:200] +
                     ' — kalitni «Cheklash»siz qayta yarating yoki ElevenAgents → Write ruxsatini bering.')
            if '401' in msg or 'invalid_api_key' in msg:
                http(400, 'ElevenLabs API kaliti qabul qilinmadi' + (': ' + detail[:200] if detail else '') +
                     '. Kalitni «Cheklash»siz qayta yarating va to‘liq nusxalab qo‘ying.')
            http(400, 'ElevenLabs agentni yaratmadi: ' + (detail or msg)[:300])
        if not agent_id:
            http(400, 'ElevenLabs agent ID qaytarmadi')
        with connection(write=True) as db:
            db.execute('UPDATE mezon_voice_settings SET el_agent_id=?,updated_at=? WHERE store_id=?', (agent_id, now(), shop['id']))
            audit(db, shop['id'], user, 'VOICE_AGENT_CREATED' if created else 'VOICE_AGENT_UPDATED', {'agent_id': agent_id})
        return {'ok': True, 'agent_id': agent_id, 'created': created}

    @app.get('/api/v18/voice/phone-numbers')
    def voice_phone_numbers(request: Request, user=Depends(get_user)):
        """Phone numbers imported into the owner's ElevenLabs account."""
        with connection() as db:
            shop = store_from(request, user, db, ['owner'])
            st = settings_for(db, shop['id'])
        c = creds(st)
        if not c['api_key']:
            http(409, 'Avval ElevenLabs API kalitini kiriting va Saqlang')
        try:
            res = module_http(f'{ELEVEN_API}/v1/convai/phone-numbers', None, {'xi-api-key': c['api_key']}, method='GET')
        except RuntimeError as exc:
            http(400, 'ElevenLabs raqamlar ro‘yxatini bermadi: ' + str(exc)[:300])
        items = res if isinstance(res, list) else (res.get('phone_numbers') or res.get('items') or [])
        out = []
        for it in items:
            prov = str(it.get('provider') or '').lower()
            out.append({'phone_number_id': it.get('phone_number_id') or it.get('id'), 'phone_number': it.get('phone_number') or '',
                        'label': it.get('label') or '', 'telephony': 'sip' if 'sip' in prov else 'twilio', 'provider': prov})
        return {'numbers': [o for o in out if o['phone_number_id']], 'selected': c['phone_number_id']}

    @app.post('/api/v18/voice/test-call')
    def voice_test_call(payload: TestCallIn, request: Request, user=Depends(get_user)):
        """Owner calls their own phone with a sample 100 000 so'm debt to hear the agent."""
        phone = normalize_phone(payload.phone)
        if not phone:
            http(422, 'Telefon raqami noto‘g‘ri')
        with connection(write=True) as db:
            shop = store_from(request, user, db, ['owner'])
            st = settings_for(db, shop['id'])
            cfg = config_status(st)
            missing = [k for k in ('api_key', 'agent_id', 'phone_number_id') if not cfg[k]]
            if missing:
                http(409, 'Avval ulanish ma’lumotlarini kiriting: ' + ', '.join(missing))
            cid = uid()
            name = user.get('full_name') or 'Sinov'
            db.execute("""INSERT INTO mezon_voice_calls(id,store_id,customer_id,customer_name,is_test,phone,debt_amount,status,trigger,
                          requested_by,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                       (cid, shop['id'], None, name + ' (sinov)', 1, phone, 100000, 'queued', 'test', user['id'], now()))
            audit(db, shop['id'], user, 'VOICE_TEST_CALL', {'call': cid})
            today = module_clock().date()
        dyn = {'customer_name': name, 'debt_amount': '100 000 so‘m', 'debt_amount_words': 'yuz ming so‘m',
               'store_name': shop['name'], 'store_phone': shop.get('phone') or '', 'today': today.isoformat(),
               'today_text': uz_date(today), 'mezon_call_id': cid}
        ok, info = place_call({'id': cid, 'phone': phone, 'creds': creds(st)}, dyn)
        if not ok:
            http(400, 'Qo‘ng‘iroq boshlanmadi: ' + info)
        return {'ok': True, 'id': cid, 'conversation_id': info}

    @app.get('/api/v18/voice/calls')
    def voice_calls(request: Request, customer_id: Optional[str] = None, user=Depends(get_user)):
        with connection() as db:
            shop = store_from(request, user, db, ['owner', 'manager'])
            q = """SELECT v.id,v.customer_id,COALESCE(c.name,v.customer_name) AS customer_name,v.is_test,v.phone,v.debt_amount,v.status,v.trigger,v.created_at,
                   v.ended_at,v.duration_secs,v.outcome,v.promise_date,v.promise_amount,v.summary,v.telegram_sent,v.error,
                   u.full_name AS requested_by_name
                   FROM mezon_voice_calls v LEFT JOIN customers c ON c.id=v.customer_id LEFT JOIN users u ON u.id=v.requested_by
                   WHERE v.store_id=?"""
            args = [shop['id']]
            if customer_id:
                q += ' AND v.customer_id=?'
                args.append(customer_id)
            rows = allrows(db, q + ' ORDER BY v.created_at DESC LIMIT 200', tuple(args))
            for r in rows:
                r['outcome_label'] = OUTCOMES.get(r['outcome'] or '', '')
            dnc = allrows(db, """SELECT d.customer_id,c.name,d.reason,d.created_at FROM mezon_voice_dnc d
                                 JOIN customers c ON c.id=d.customer_id WHERE d.store_id=?""", (shop['id'],))
            return {'calls': rows, 'do_not_call': dnc}

    @app.delete('/api/v18/voice/dnc/{customer_id}')
    def voice_dnc_remove(customer_id: str, request: Request, user=Depends(get_user)):
        with connection(write=True) as db:
            shop = store_from(request, user, db, ['owner'])
            db.execute('DELETE FROM mezon_voice_dnc WHERE store_id=? AND customer_id=?', (shop['id'], customer_id))
            audit(db, shop['id'], user, 'VOICE_DNC_REMOVED', {'customer': customer_id})
        return {'ok': True}

    # ---- webhook (public; HMAC protected) ----

    def process_webhook(raw: bytes, signature: str) -> dict:
        # The body is parsed only to find which store's secret to use; nothing is
        # read from it or changed until the signature has been verified.
        try:
            event = json.loads(raw)
        except ValueError:
            http(400, 'JSON noto‘g‘ri')
        if not isinstance(event, dict):
            http(400, 'JSON noto‘g‘ri')
        d0 = event.get('data') or {}
        c0 = d0.get('conversation_id')
        m0 = (((d0.get('conversation_initiation_client_data') or {}).get('dynamic_variables')) or {}).get('mezon_call_id')
        candidates = []
        with connection() as db:
            row = (onerow(db, 'SELECT store_id FROM mezon_voice_calls WHERE conversation_id=?', (c0,)) if c0 else None) or \
                  (onerow(db, 'SELECT store_id FROM mezon_voice_calls WHERE id=?', (str(m0),)) if m0 else None)
            if row:
                candidates.append(creds(settings_for(db, row['store_id']))['webhook_secret'])
        candidates.append(env('ELEVENLABS_WEBHOOK_SECRET'))
        candidates = [c for c in candidates if c]
        if not candidates:
            http(503, 'Webhook secret sozlanmagan')
        if not any(verify_signature(raw, signature, c) for c in candidates):
            http(401, 'Imzo noto‘g‘ri')
        kind = event.get('type')
        data = event.get('data') or {}
        conv = data.get('conversation_id')
        dyn = ((data.get('conversation_initiation_client_data') or {}).get('dynamic_variables') or {})
        with connection(write=True) as db:
            call = None
            if conv:
                call = onerow(db, 'SELECT * FROM mezon_voice_calls WHERE conversation_id=?', (conv,))
            if not call and dyn.get('mezon_call_id'):
                call = onerow(db, 'SELECT * FROM mezon_voice_calls WHERE id=?', (dyn['mezon_call_id'],))
                if call and conv and not call['conversation_id']:
                    db.execute('UPDATE mezon_voice_calls SET conversation_id=? WHERE id=?', (conv, call['id']))
            if not call:
                return {'ok': True, 'ignored': 'unknown conversation'}
            shop = onerow(db, 'SELECT id,name FROM stores WHERE id=?', (call['store_id'],))
            cust = (onerow(db, 'SELECT name FROM customers WHERE id=?', (call['customer_id'],)) if call['customer_id'] else None) \
                or {'name': call['customer_name'] or 'Mijoz'}
            st = settings_for(db, call['store_id'])
            tg_token = creds(st)['tg_token']

            if kind == 'post_call_transcription':
                analysis = data.get('analysis') or {}
                dc = analysis.get('data_collection_results') or {}
                val = lambda k: (dc.get(k) or {}).get('value') if isinstance(dc.get(k), dict) else dc.get(k)
                outcome = str(val('outcome') or '').strip().lower() or None
                if outcome and outcome not in OUTCOMES:
                    outcome = 'unclear'
                pdate = None
                raw_date = str(val('promise_date') or '').strip()[:10]
                try:
                    d = date.fromisoformat(raw_date)
                    today = module_clock().date()
                    if today <= d <= today + timedelta(days=365):
                        pdate = d.isoformat()
                except ValueError:
                    pass
                try:
                    pamount = round(float(val('promise_amount') or 0), 2)
                    pamount = pamount if 0 < pamount <= call['debt_amount'] * 1.01 else None
                except (TypeError, ValueError):
                    pamount = None
                summary = str(val('customer_note') or analysis.get('transcript_summary') or '').strip()[:600]
                meta = data.get('metadata') or {}
                duration = meta.get('call_duration_secs')
                turns = [f"{'Agent' if t.get('role') == 'agent' else 'Mijoz'}: {t.get('message') or ''}"
                         for t in (data.get('transcript') or []) if t.get('message')]
                db.execute("""UPDATE mezon_voice_calls SET status='completed',ended_at=?,duration_secs=?,outcome=?,promise_date=?,
                              promise_amount=?,summary=?,transcript=? WHERE id=?""",
                           (now(), int(duration) if isinstance(duration, (int, float)) else None, outcome, pdate, pamount,
                            summary, '\n'.join(turns)[:20000], call['id']))
                if pdate and call['customer_id']:
                    db.execute("""INSERT INTO mezon_debt_promises(store_id,customer_id,promise_date,amount,note,updated_by,updated_at)
                                  VALUES(?,?,?,?,?,?,?) ON CONFLICT(store_id,customer_id) DO UPDATE SET promise_date=excluded.promise_date,
                                  amount=excluded.amount,note=excluded.note,updated_by=excluded.updated_by,updated_at=excluded.updated_at""",
                               (call['store_id'], call['customer_id'], pdate, pamount or 0, ('AI qo‘ng‘iroq: ' + summary)[:300],
                                call['requested_by'], now()))
                if outcome == 'do_not_call' and call['customer_id']:
                    db.execute("""INSERT INTO mezon_voice_dnc(store_id,customer_id,reason,created_at) VALUES(?,?,?,?)
                                  ON CONFLICT(store_id,customer_id) DO NOTHING""",
                               (call['store_id'], call['customer_id'], 'Mijoz qo‘ng‘iroq qilmaslikni so‘radi', now()))
                audit(db, call['store_id'], None, 'VOICE_CALL_COMPLETED',
                      {'call': call['id'], 'outcome': outcome, 'promise_date': pdate})
                call = onerow(db, 'SELECT * FROM mezon_voice_calls WHERE id=?', (call['id'],))
                send_text = not data.get('has_audio', True) and st['telegram_chat_id'] and not call['telegram_sent']
                if send_text:
                    try:
                        module_tg('sendMessage', {'chat_id': st['telegram_chat_id'],
                                                  'text': build_caption(call, cust['name'], shop['name'])}, None, tg_token)
                        db.execute('UPDATE mezon_voice_calls SET telegram_sent=1 WHERE id=?', (call['id'],))
                    except RuntimeError as exc:
                        db.execute('UPDATE mezon_voice_calls SET error=? WHERE id=?', (explain_telegram_error(str(exc))[:500], call['id']))
                return {'ok': True}

            if kind == 'post_call_audio':
                audio_b64 = data.get('full_audio') or ''
                if not audio_b64 or not st['telegram_chat_id'] or call['telegram_sent']:
                    return {'ok': True, 'skipped': True}
                try:
                    audio = base64.b64decode(audio_b64, validate=False)
                except (ValueError, TypeError):
                    http(400, 'Audio noto‘g‘ri')
                if call['status'] != 'completed':
                    # Audio arrived before the analysis: send with the basic caption.
                    db.execute("UPDATE mezon_voice_calls SET status='completed',ended_at=COALESCE(ended_at,?) WHERE id=?",
                               (now(), call['id']))
                    call = onerow(db, 'SELECT * FROM mezon_voice_calls WHERE id=?', (call['id'],))
                fields = {'chat_id': st['telegram_chat_id'], 'caption': build_caption(call, cust['name'], shop['name']),
                          'title': f'{cust["name"]} — qo‘ng‘iroq', 'performer': 'MEZON AI'}
                if call['duration_secs']:
                    fields['duration'] = str(call['duration_secs'])
                safe = re.sub(r'[^A-Za-z0-9_-]+', '_', cust['name'])[:40] or 'mijoz'
                try:
                    module_tg('sendAudio', fields, ('audio', f'mezon_{safe}_{call["created_at"][:10]}.mp3', audio, 'audio/mpeg'), tg_token)
                    db.execute('UPDATE mezon_voice_calls SET telegram_sent=1 WHERE id=?', (call['id'],))
                except RuntimeError as exc:
                    db.execute('UPDATE mezon_voice_calls SET error=? WHERE id=?', (explain_telegram_error(str(exc))[:500], call['id']))
                return {'ok': True}

            if kind == 'call_initiation_failure':
                reason = str(data.get('failure_reason') or 'unknown')[:200]
                db.execute("UPDATE mezon_voice_calls SET status='failed',outcome='no_answer',error=?,ended_at=? WHERE id=?",
                           (reason, now(), call['id']))
                if st['telegram_chat_id']:
                    try:
                        module_tg('sendMessage', {'chat_id': st['telegram_chat_id'],
                                                  'text': f'☎️ {cust["name"]} ({call["phone"]}) javob bermadi — qo‘ng‘iroq o‘tmadi ({reason}).'}, None, tg_token)
                    except RuntimeError:
                        pass
                return {'ok': True}
        return {'ok': True, 'ignored': kind}

    global PROCESS_WEBHOOK
    PROCESS_WEBHOOK = process_webhook  # used by tests

    @app.post('/api/voice/elevenlabs/webhook')
    async def voice_webhook(request: Request):
        raw = await request.body()
        return process_webhook(raw, request.headers.get('elevenlabs-signature', ''))

    # ---- automatic mode (Railway cron → POST with X-Cron-Token) ----

    def auto_run(limit_per_store: int = 15) -> dict:
        from mezon_pro import build_debt_aging
        placed, skipped = 0, 0
        with connection() as db:
            stores = allrows(db, """SELECT s.* FROM stores s JOIN mezon_voice_settings v ON v.store_id=s.id
                                    WHERE s.status='active' AND v.enabled=1 AND v.auto_enabled=1""")
        for shop in stores:
            with connection() as db:
                st = settings_for(db, shop['id'])
                aging = build_debt_aging(db, allrows, shop['id'], module_clock().date(), LOCAL_TZ)
            picks = []
            for r in aging['rows']:
                pr = r.get('promise')
                if (pr and pr['overdue']) or (not pr and r['oldest_days'] >= st['auto_min_days']):
                    picks.append(r)
            for r in picks[:limit_per_store]:
                try:
                    with connection(write=True) as db:
                        call, dyn = check_and_create(db, shop, None, r['customer_id'], 'auto')
                except Exception:  # limits, DNC, bad phone, outside hours
                    skipped += 1
                    continue
                ok, _ = place_call(call, dyn)
                placed += int(ok)
        return {'ok': True, 'placed': placed, 'skipped': skipped}

    global AUTO_RUN
    AUTO_RUN = auto_run

    @app.post('/api/voice/auto-run')
    def voice_auto(request: Request):
        token = env('MEZON_CRON_TOKEN')
        given = request.headers.get('x-cron-token', '')
        if not token or not hmac.compare_digest(token, given):
            http(401, 'Ruxsat yo‘q')
        return auto_run()


PROCESS_WEBHOOK = None
AUTO_RUN = None


# Hooks replaced by tests (no real network in CI).
def module_clock():
    from server import LOCAL_TZ
    return datetime.now(LOCAL_TZ)


def module_http(url, payload, headers, method='POST'):
    return http_json(url, payload, headers, method=method)


DEFAULT_VOICE_ID = 'cjVigY5qzO86Huf0OWal'  # ElevenLabs default agent voice (multilingual)


def agent_config(voice_id: str) -> dict:
    """Same agent definition as tools/elevenlabs_setup_agent.py (Uzbek prompt + data collection)."""
    import importlib.util
    from pathlib import Path
    path = Path(__file__).resolve().parent / 'tools' / 'elevenlabs_setup_agent.py'
    spec = importlib.util.spec_from_file_location('mezon_agent_setup', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.config(voice_id or DEFAULT_VOICE_ID)


def module_tg(method, fields, file_field=None, token=''):
    return telegram_send(method, fields, file_field, token)
