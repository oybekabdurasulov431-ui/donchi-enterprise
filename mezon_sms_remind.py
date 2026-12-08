"""MEZON SMS qarz eslatmasi (Eskiz.uz) + mijoz javob sahifasi.

Oqim:
  1. Egasi Sozlamalarda Eskiz.uz email/parolini, jo'natuvchi nomini va SMS matnini kiritadi.
     Matn Eskiz'da shablon sifatida moderatsiyadan o'tgan bo'lishi kerak.
  2. «✉️ SMS» (bitta mijoz), «Hammaga SMS» yoki avtomatik rejim mijozga SMS yuboradi:
       «Hurmatli Akmal! Donchi: qarzingiz 1 500 000 so'm. To'lov kunini tanlang: https://…/q/Ab3dE9xK2p»
  3. Mijoz havolani ochadi — telefonida oddiy sahifa: qarz summasi va
     «Bugun / Ertaga / 3 kundan keyin / 1 haftadan keyin / Boshqa kun / Menga qo'ng'iroq qiling».
     Hech narsa o'rnatish yoki ro'yxatdan o'tish kerak emas.
  4. Javob «Qarz nazorati»ga va'da bo'lib yoziladi, Telegram guruhga xabar boradi.

Havola tasodifiy 10 belgili kod (taxmin qilib bo'lmaydi), 14 kun amal qiladi, bir marta javob beriladi.
"""
from __future__ import annotations

import html
import json
import re
import secrets
import string
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

import mezon_voice as mv

ESKIZ_API = 'https://notify.eskiz.uz/api'
LINK_DAYS = 14
DEFAULT_TEMPLATE = "Hurmatli {ism}! {dokon}: qarzingiz {summa} so'm. To'lov kunini tanlang: {havola}"
PLACEHOLDERS = ('{ism}', '{dokon}', '{summa}', '{havola}')
ANSWERS = {'0': 'Bugun', '1': 'Ertaga', '3': '3 kundan keyin', '7': '1 haftadan keyin', 'd': 'Sana tanladi',
           'c': 'Qo‘ng‘iroq qilishni so‘radi'}

SCHEMA = """
CREATE TABLE IF NOT EXISTS mezon_sms_settings(
  store_id TEXT PRIMARY KEY REFERENCES stores(id),
  enabled INTEGER NOT NULL DEFAULT 0,
  eskiz_email TEXT NOT NULL DEFAULT '',
  eskiz_password_enc TEXT NOT NULL DEFAULT '',
  sender TEXT NOT NULL DEFAULT '4546',
  template TEXT NOT NULL DEFAULT '',
  auto_enabled INTEGER NOT NULL DEFAULT 0,
  auto_min_days INTEGER NOT NULL DEFAULT 15,
  auto_every_days INTEGER NOT NULL DEFAULT 5,
  base_url TEXT NOT NULL DEFAULT '',
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS mezon_sms_reminders(
  id TEXT PRIMARY KEY,
  code TEXT NOT NULL,
  store_id TEXT NOT NULL REFERENCES stores(id),
  customer_id TEXT REFERENCES customers(id),
  phone TEXT NOT NULL,
  debt_amount REAL NOT NULL,
  is_test INTEGER NOT NULL DEFAULT 0,
  trigger TEXT NOT NULL DEFAULT 'manual',
  sent_by TEXT REFERENCES users(id),
  created_at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'queued',
  provider_id TEXT,
  opened_at TEXT,
  answer TEXT,
  promise_date TEXT,
  answered_at TEXT,
  error TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS mezon_sms_reminders_code ON mezon_sms_reminders(code);
CREATE INDEX IF NOT EXISTS mezon_sms_reminders_store ON mezon_sms_reminders(store_id,created_at);
CREATE INDEX IF NOT EXISTS mezon_sms_reminders_customer ON mezon_sms_reminders(store_id,customer_id,created_at)
"""


class SmsSettingsIn(BaseModel):
    enabled: bool = False
    eskiz_email: str = Field(default='', max_length=120)
    eskiz_password: Optional[str] = Field(default=None, max_length=200)
    sender: str = Field(default='4546', max_length=20)
    template: str = Field(default='', max_length=400)
    auto_enabled: bool = False
    auto_min_days: int = 15
    auto_every_days: int = 5


class SmsOneIn(BaseModel):
    customer_id: str = Field(min_length=1, max_length=80)


class SmsBulkIn(BaseModel):
    min_days: int = 0


class SmsTestIn(BaseModel):
    phone: str = Field(min_length=7, max_length=30)


class AnswerIn(BaseModel):
    choice: str = Field(min_length=1, max_length=1)
    date: str = Field(default='', max_length=10)


def new_code() -> str:
    abc = string.ascii_letters + string.digits
    return ''.join(secrets.choice(abc) for _ in range(10))


def render_text(template: str, name: str, store: str, amount: float, link: str) -> str:
    t = (template or DEFAULT_TEMPLATE)
    return (t.replace('{ism}', name).replace('{dokon}', store)
             .replace('{summa}', mv.group_digits(amount)).replace('{havola}', link))


def sms_segments(text: str) -> int:
    """GSM-7 latin: 160 / 153 per part; anything else (Cyrillic, ‘ ’): 70 / 67."""
    gsm = all(ord(ch) < 128 for ch in text)
    single, multi = (160, 153) if gsm else (70, 67)
    n = len(text)
    return 1 if n <= single else -(-n // multi)


# ---- Eskiz client (replaced in tests) ----

_TOKENS: dict = {}
_LOCK = threading.Lock()


def _post_form(url, fields, token=None, timeout=20):
    data = urllib.parse.urlencode(fields).encode()
    headers = {'Content-Type': 'application/x-www-form-urlencoded', 'Accept': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    req = urllib.request.Request(url, data=data, method='POST', headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read(50000) or b'{}')
    except urllib.error.HTTPError as exc:
        body = exc.read(3000).decode('utf-8', 'replace')
        try:
            return exc.code, json.loads(body)
        except ValueError:
            return exc.code, {'message': body[:300]}
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise RuntimeError('Eskiz bilan aloqa yo‘q: ' + str(exc)[:200]) from exc


def _eskiz_msg(body) -> str:
    if not isinstance(body, dict):
        return str(body)[:300]
    m = body.get('message') or body.get('error') or body.get('status') or ''
    if isinstance(m, dict):
        m = '; '.join(f'{k}: {v}' for k, v in m.items())
    return str(m)[:300] or json.dumps(body)[:300]


def eskiz_send(email: str, password: str, sender: str, phone_digits: str, text: str) -> str:
    """Returns Eskiz message id. Logs in on demand and once more when the token has expired."""
    def login():
        code, body = _post_form(ESKIZ_API + '/auth/login', {'email': email, 'password': password})
        tok = ((body or {}).get('data') or {}).get('token') if isinstance(body, dict) else None
        if code >= 400 or not tok:
            raise RuntimeError('Eskiz login rad etildi: email yoki parol noto‘g‘ri (' + _eskiz_msg(body) + ')')
        with _LOCK:
            _TOKENS[email] = tok
        return tok
    tok = _TOKENS.get(email) or login()
    fields = {'mobile_phone': phone_digits, 'message': text, 'from': sender or '4546'}
    code, body = _post_form(ESKIZ_API + '/message/sms/send', fields, tok)
    if code == 401:
        code, body = _post_form(ESKIZ_API + '/message/sms/send', fields, login())
    if code >= 400:
        msg = _eskiz_msg(body)
        low = msg.lower()
        if 'модерац' in low or 'moderat' in low or 'шаблон' in low or 'template' in low:
            raise RuntimeError('SMS matni Eskiz’da shablon sifatida tasdiqlanmagan. Eskiz kabinetida «Shablonlar» bo‘limiga '
                               'aynan shu matnni yuboring va tasdiqlanishini kuting. (' + msg + ')')
        if 'баланс' in low or 'balance' in low or 'limit' in low:
            raise RuntimeError('Eskiz balansida mablag‘ yetarli emas: ' + msg)
        raise RuntimeError('Eskiz SMS’ni qabul qilmadi: ' + msg)
    return str((body or {}).get('id') or '')


def module_sms(email, password, sender, phone_digits, text):
    return eskiz_send(email, password, sender, phone_digits, text)


def run_async(fn):  # replaced in tests
    threading.Thread(target=fn, daemon=True).start()


# ---- customer page ----

PAGE_CSS = """*{box-sizing:border-box}body{margin:0;font-family:-apple-system,Segoe UI,Roboto,Arial,sans-serif;background:#f3f6f4;color:#14231b}
.w{max-width:440px;margin:0 auto;padding:22px 16px 40px}.card{background:#fff;border-radius:18px;padding:22px;box-shadow:0 6px 24px rgba(0,40,20,.08)}
.logo{font-weight:800;color:#0f7a4d;font-size:15px;letter-spacing:.3px;margin-bottom:14px}h1{font-size:20px;margin:0 0 6px}p{margin:0 0 6px;color:#4b5c53;font-size:14px}
.sum{font-size:30px;font-weight:800;color:#b42318;margin:14px 0 4px}.note{font-size:12.5px;color:#6b7a72}.q{font-weight:700;margin:20px 0 10px;font-size:15px}
.g{display:grid;grid-template-columns:1fr 1fr;gap:10px}button{font:inherit;border:0;border-radius:12px;padding:15px 10px;font-weight:700;font-size:15px;cursor:pointer;background:#e7f4ed;color:#0f5d3b}
button.p{background:#0f7a4d;color:#fff}button.w2{grid-column:1/3}button.o{background:#fff;border:1.5px solid #d0dcd5;color:#14231b}
input[type=date]{width:100%;font:inherit;padding:13px;border-radius:12px;border:1.5px solid #d0dcd5;margin-top:10px}
.ok{text-align:center;padding:10px 0}.ok b{display:block;font-size:44px;margin-bottom:6px}.ft{text-align:center;font-size:12px;color:#8a978f;margin-top:16px}"""


def page(title: str, body: str) -> HTMLResponse:
    return HTMLResponse(f"""<!doctype html><html lang="uz"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>{html.escape(title)}</title><style>{PAGE_CSS}</style></head><body><div class="w">{body}
<div class="ft">MEZON · xavfsiz sahifa</div></div></body></html>""", headers={'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer'})


def install(app):
    from server import connection, allrows, onerow, uid, now, http, audit, get_user, store_from, require_feature, LOCAL_TZ

    with connection() as db:
        db.executescript(SCHEMA)

    def settings_for(db, sid):
        row = onerow(db, 'SELECT * FROM mezon_sms_settings WHERE store_id=?', (sid,))
        return row or {'store_id': sid, 'enabled': 0, 'eskiz_email': '', 'eskiz_password_enc': '', 'sender': '4546', 'template': '',
                       'auto_enabled': 0, 'auto_min_days': 15, 'auto_every_days': 5, 'base_url': ''}

    def voice_st(db, sid):
        return onerow(db, 'SELECT * FROM mezon_voice_settings WHERE store_id=?', (sid,)) or {}

    def remaining(db, sid, cid):
        from mezon_debt_receipts import debt_statement
        return debt_statement(db, sid, cid)['remaining']

    def public_base(request) -> str:
        base = mv.env('MEZON_PUBLIC_URL')
        if base:
            return base.rstrip('/')
        host = request.headers.get('x-forwarded-host') or request.headers.get('host') or '' if request else ''
        if not host:
            return ''
        return ('http' if host.startswith(('localhost', '127.0.0.1')) else 'https') + '://' + host

    BASE = {'url': mv.env('MEZON_PUBLIC_URL').rstrip('/')}

    def remember_base(request):
        b = public_base(request)
        if b:
            BASE['url'] = b

    def base_for(st):
        return BASE['url'] or (st.get('base_url') or '').rstrip('/')

    def deliver(shop, st, rid, code, phone, name, amount):
        link = f'{base_for(st)}/q/{code}'
        text = render_text(st['template'], name, shop['name'], amount, link)
        try:
            pid = module_sms(st['eskiz_email'], mv.decrypt(st['eskiz_password_enc']), st['sender'], phone.lstrip('+'), text)
        except RuntimeError as exc:
            with connection(write=True) as db:
                db.execute("UPDATE mezon_sms_reminders SET status='failed',error=? WHERE id=?", (str(exc)[:500], rid))
            return False, str(exc)
        with connection(write=True) as db:
            db.execute("UPDATE mezon_sms_reminders SET status='sent',provider_id=? WHERE id=?", (pid, rid))
        return True, rid

    def send_one(shop, customer_id, user, trigger, min_gap_hours=20):
        sid = shop['id']
        with connection() as db:
            st = settings_for(db, sid)
            if not base_for(st):
                return False, 'Sayt manzili aniqlanmadi — Sozlamalarni bir marta Saqlang'
            vs = voice_st(db, sid)
            cust = onerow(db, 'SELECT id,name,phone FROM customers WHERE id=? AND store_id=?', (customer_id, sid))
            if not cust:
                return False, 'Mijoz topilmadi'
            if not st['enabled']:
                return False, 'SMS eslatma o‘chirilgan (Sozlamalar → SMS eslatma)'
            if not st['eskiz_email'] or not st['eskiz_password_enc']:
                return False, 'Eskiz.uz login/paroli kiritilmagan'
            phone = mv.normalize_phone(cust['phone'] or '')
            if not phone or not phone.startswith('+998'):
                return False, 'Mijozning O‘zbekiston telefon raqami yo‘q yoki noto‘g‘ri'
            debt = remaining(db, sid, customer_id)
            if debt <= 0:
                return False, 'Mijozda qarz yo‘q'
            since = (datetime.now(timezone.utc) - timedelta(hours=min_gap_hours)).isoformat(timespec='seconds')
            if onerow(db, """SELECT id FROM mezon_sms_reminders WHERE store_id=? AND customer_id=? AND created_at>=?
                             AND status!='failed'""", (sid, customer_id, since)):
                return False, 'Bu mijozga yaqinda SMS yuborilgan'
        h1, h2 = int(vs.get('hour_start') or 9), int(vs.get('hour_end') or 20)
        if not (h1 <= mv.module_clock().hour < h2):
            return False, f'SMS faqat {h1:02d}:00–{h2:02d}:00 oralig‘ida yuboriladi'
        rid, code = uid(), new_code()
        with connection(write=True) as db:
            db.execute("""INSERT INTO mezon_sms_reminders(id,code,store_id,customer_id,phone,debt_amount,trigger,sent_by,created_at)
                          VALUES(?,?,?,?,?,?,?,?,?)""", (rid, code, sid, customer_id, phone, debt, trigger, user['id'] if user else None, now()))
        return deliver(shop, st, rid, code, phone, cust['name'], debt)

    def candidates(sid, min_days):
        from mezon_pro import build_debt_aging
        with connection() as db:
            aging = build_debt_aging(db, allrows, sid, mv.module_clock().date(), LOCAL_TZ)
        out = []
        for r in aging['rows']:
            pr = r.get('promise')
            if pr and not pr['overdue']:
                continue  # promise not due yet
            if r['oldest_days'] < min_days and not (pr and pr['overdue']):
                continue
            if mv.normalize_phone(r['phone'] or '') is None:
                continue
            out.append(r['customer_id'])
        return out

    # ------------------------------------------------------------ staff routes

    @app.get('/api/v20/sms/settings')
    def sms_settings(request: Request, user=Depends(get_user)):
        remember_base(request)
        with connection() as db:
            shop = store_from(request, user, db, ['owner', 'manager'])
            st = settings_for(db, shop['id'])
            rem = allrows(db, """SELECT r.id,r.customer_id,COALESCE(c.name,'Sinov') AS customer_name,r.phone,r.debt_amount,r.is_test,r.trigger,
                                 r.created_at,r.status,r.opened_at,r.answer,r.promise_date,r.answered_at,r.error
                                 FROM mezon_sms_reminders r LEFT JOIN customers c ON c.id=r.customer_id
                                 WHERE r.store_id=? ORDER BY r.created_at DESC LIMIT 200""", (shop['id'],))
        for r in rem:
            r['answer_label'] = ANSWERS.get(r['answer'] or '', '')
        tpl = st['template'] or DEFAULT_TEMPLATE
        sample = render_text(tpl, 'Akmal', shop['name'], 1500000, f'{BASE["url"] or "https://mezon.uz"}/q/Ab3dE9xK2p')
        return {'settings': {'enabled': bool(st['enabled']), 'eskiz_email': st['eskiz_email'], 'has_password': bool(st['eskiz_password_enc']),
                             'sender': st['sender'] or '4546', 'template': tpl, 'auto_enabled': bool(st['auto_enabled']),
                             'auto_min_days': st['auto_min_days'], 'auto_every_days': st['auto_every_days']},
                'default_template': DEFAULT_TEMPLATE, 'sample': sample, 'sample_parts': sms_segments(sample),
                'reminders': rem}

    @app.put('/api/v20/sms/settings')
    def sms_settings_save(payload: SmsSettingsIn, request: Request, user=Depends(get_user)):
        tpl = (payload.template or '').strip() or DEFAULT_TEMPLATE
        if '{havola}' not in tpl:
            http(422, 'SMS matnida {havola} bo‘lishi shart — mijoz shu orqali to‘lov kunini tanlaydi')
        if '{summa}' not in tpl:
            http(422, 'SMS matnida {summa} bo‘lishi kerak')
        email = payload.eskiz_email.strip()
        if email and not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
            http(422, 'Eskiz email noto‘g‘ri')
        sender = payload.sender.strip() or '4546'
        if not re.fullmatch(r'[A-Za-z0-9 ._-]{3,20}', sender):
            http(422, 'Jo‘natuvchi nomi 3–20 lotin harf/raqam')
        if not 0 <= payload.auto_min_days <= 365 or not 1 <= payload.auto_every_days <= 30:
            http(422, 'Avtomatik rejim: qarz yoshi 0–365, oraliq 1–30 kun')
        remember_base(request)
        with connection(write=True) as db:
            shop = store_from(request, user, db, ['owner'])
            require_feature(db, shop, 'debts')
            prev = settings_for(db, shop['id'])
            pw = (payload.eskiz_password or '').strip()
            pw_enc = mv.encrypt(pw) if pw else prev['eskiz_password_enc']
            if email != prev['eskiz_email'] and not pw:
                pw_enc = '' if not email else pw_enc
            db.execute("""INSERT INTO mezon_sms_settings(store_id,enabled,eskiz_email,eskiz_password_enc,sender,template,auto_enabled,
                          auto_min_days,auto_every_days,base_url,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)
                          ON CONFLICT(store_id) DO UPDATE SET enabled=excluded.enabled,eskiz_email=excluded.eskiz_email,
                          eskiz_password_enc=excluded.eskiz_password_enc,sender=excluded.sender,template=excluded.template,
                          auto_enabled=excluded.auto_enabled,auto_min_days=excluded.auto_min_days,auto_every_days=excluded.auto_every_days,
                          base_url=excluded.base_url,updated_at=excluded.updated_at""",
                       (shop['id'], int(payload.enabled), email, pw_enc, sender, tpl, int(payload.auto_enabled),
                        payload.auto_min_days, payload.auto_every_days, BASE['url'] or prev.get('base_url') or '', now()))
            audit(db, shop['id'], user, 'SMS_SETTINGS', {'enabled': payload.enabled, 'auto': payload.auto_enabled, 'password_changed': bool(pw)})
            _TOKENS.pop(prev['eskiz_email'], None)
        return {'ok': True}

    @app.post('/api/v20/sms/test')
    def sms_test(payload: SmsTestIn, request: Request, user=Depends(get_user)):
        phone = mv.normalize_phone(payload.phone)
        if not phone or not phone.startswith('+998'):
            http(422, 'O‘zbekiston telefon raqamini kiriting')
        remember_base(request)
        with connection(write=True) as db:
            shop = store_from(request, user, db, ['owner'])
            st = settings_for(db, shop['id'])
            if not st['eskiz_email'] or not st['eskiz_password_enc']:
                http(409, 'Avval Eskiz email va parolini kiriting va Saqlang')
            rid, code = uid(), new_code()
            db.execute("""INSERT INTO mezon_sms_reminders(id,code,store_id,customer_id,phone,debt_amount,is_test,trigger,sent_by,created_at)
                          VALUES(?,?,?,?,?,?,?,?,?,?)""", (rid, code, shop['id'], None, phone, 100000, 1, 'test', user['id'], now()))
        ok, info = deliver(shop, st, rid, code, phone, user.get('full_name') or 'Sinov', 100000)
        if not ok:
            http(400, info)
        return {'ok': True, 'link': f'{base_for(st)}/q/{code}'}

    @app.post('/api/v20/sms/send')
    def sms_send(payload: SmsOneIn, request: Request, user=Depends(get_user)):
        remember_base(request)
        with connection() as db:
            shop = store_from(request, user, db, ['owner', 'manager'])
            require_feature(db, shop, 'debts')
        ok, info = send_one(shop, payload.customer_id, user, 'manual')
        if not ok:
            http(409 if not info.startswith('Eskiz') and 'SMS matni' not in info else 400, info)
        return {'ok': True, 'id': info}

    @app.post('/api/v20/sms/send-bulk')
    def sms_bulk(payload: SmsBulkIn, request: Request, user=Depends(get_user)):
        if not 0 <= payload.min_days <= 365:
            http(422, 'Qarz yoshi 0–365 kun')
        remember_base(request)
        with connection(write=True) as db:
            shop = store_from(request, user, db, ['owner', 'manager'])
            require_feature(db, shop, 'debts')
            st = settings_for(db, shop['id'])
            if not st['enabled'] or not st['eskiz_password_enc']:
                http(409, 'SMS eslatma sozlanmagan yoki o‘chirilgan (Sozlamalar → SMS eslatma)')
            audit(db, shop['id'], user, 'SMS_BULK', {'min_days': payload.min_days})
        ids = candidates(shop['id'], payload.min_days)

        def work():
            for cid in ids:
                try:
                    send_one(shop, cid, user, 'bulk')
                except Exception:
                    pass
        run_async(work)
        return {'ok': True, 'queued': len(ids)}

    def auto_run():
        sent = skipped = 0
        with connection() as db:
            stores = allrows(db, """SELECT s.* FROM stores s JOIN mezon_sms_settings m ON m.store_id=s.id
                                    WHERE s.status='active' AND m.enabled=1 AND m.auto_enabled=1""")
        for shop in stores:
            with connection() as db:
                st = settings_for(db, shop['id'])
            for cid in candidates(shop['id'], int(st['auto_min_days'] or 0)):
                ok, _ = send_one(shop, cid, None, 'auto', min_gap_hours=24 * int(st['auto_every_days'] or 5) - 2)
                sent += int(ok)
                skipped += int(not ok)
        return {'ok': True, 'sent': sent, 'skipped': skipped}

    global AUTO_RUN
    AUTO_RUN = auto_run

    def scheduler():
        import time as _t
        _t.sleep(180)
        while True:
            try:
                auto_run()
            except Exception as exc:
                print('sms auto-run failed:', str(exc)[:200], flush=True)
            _t.sleep(1800)
    if mv.env('MEZON_TG_SCHEDULER') != '0':
        threading.Thread(target=scheduler, daemon=True, name='mezon-sms-remind').start()

    # ------------------------------------------------------------ public customer page

    def load_code(code):
        if not re.fullmatch(r'[A-Za-z0-9]{10}', code or ''):
            return None, None, None
        with connection() as db:
            r = onerow(db, 'SELECT * FROM mezon_sms_reminders WHERE code=?', (code,))
            if not r:
                return None, None, None
            shop = onerow(db, 'SELECT id,name,phone FROM stores WHERE id=?', (r['store_id'],))
            cust = onerow(db, 'SELECT name,phone FROM customers WHERE id=?', (r['customer_id'],)) if r['customer_id'] else {'name': 'Sinov', 'phone': r['phone']}
        return r, shop, cust

    def expired(r):
        try:
            return datetime.fromisoformat(r['created_at']) < datetime.now(timezone.utc) - timedelta(days=LINK_DAYS)
        except ValueError:
            return True

    def done_html(shop, text):
        tel = f'<p class="note" style="margin-top:12px">Savollar bo‘lsa: <a href="tel:{html.escape(shop["phone"])}">{html.escape(shop["phone"])}</a></p>' if shop.get('phone') else ''
        return f'<div class="card"><div class="logo">{html.escape(shop["name"])}</div><div class="ok"><b>✅</b><h1>Rahmat!</h1><p>{html.escape(text)}</p>{tel}</div></div>'

    @app.get('/q/{code}')
    def answer_page(code: str):
        r, shop, cust = load_code(code)
        if not r or not shop:
            return page('Havola topilmadi', '<div class="card"><h1>Havola topilmadi</h1><p>Havola noto‘g‘ri yoki eskirgan.</p></div>')
        if r['answer']:
            pd = r['promise_date']
            txt = (f'Javobingiz qabul qilingan: {mv.uz_date(date.fromisoformat(pd))}.' if pd else 'Javobingiz qabul qilingan. Tez orada qo‘ng‘iroq qilamiz.')
            return page('Rahmat', done_html(shop, txt))
        if expired(r):
            return page('Havola eskirgan', f'<div class="card"><div class="logo">{html.escape(shop["name"])}</div><h1>Havola muddati tugagan</h1><p>Do‘kon bilan bog‘laning{": " + html.escape(shop["phone"]) if shop.get("phone") else ""}.</p></div>')
        if not r['opened_at']:
            with connection(write=True) as db:
                db.execute('UPDATE mezon_sms_reminders SET opened_at=? WHERE id=?', (now(), r['id']))
        today = mv.module_clock().date()
        name = html.escape(cust['name'] if cust else '')
        body = f"""<div class="card"><div class="logo">🏪 {html.escape(shop['name'])}</div>
<h1>Assalomu alaykum, {name}!</h1><p>Do‘konimizdagi qarzingiz:</p>
<div class="sum">{mv.group_digits(r['debt_amount'])} so‘m</div><p class="note">{html.escape(mv.uz_date(today))} holatiga</p>
<div class="q">Qachon to‘lay olasiz?</div>
<form id="f" method="post" action="/q/{code}"><input type="hidden" name="choice" id="c"><div class="g">
<button class="p" type="button" data-c="0">Bugun</button><button type="button" data-c="1">Ertaga</button>
<button type="button" data-c="3">3 kundan keyin</button><button type="button" data-c="7">1 haftadan keyin</button>
<button class="o w2" type="button" id="other">📅 Boshqa kun tanlash</button></div>
<div id="dp" style="display:none"><input type="date" name="date" id="d" min="{today.isoformat()}" max="{(today + timedelta(days=90)).isoformat()}">
<button class="p w2" style="width:100%;margin-top:10px" type="button" data-c="d">Shu kunni tasdiqlash</button></div>
<button class="o" style="width:100%;margin-top:10px" type="button" data-c="c">📞 Menga qo‘ng‘iroq qiling</button></form></div>
<script>document.querySelectorAll('[data-c]').forEach(b=>b.onclick=()=>{{const c=b.dataset.c;if(c==='d'&&!document.getElementById('d').value){{alert('Sanani tanlang');return}}document.getElementById('c').value=c;document.querySelectorAll('button').forEach(x=>x.disabled=true);document.getElementById('f').submit()}});
document.getElementById('other').onclick=()=>{{document.getElementById('dp').style.display='block'}};</script>"""
        return page(f'{shop["name"]} — qarz eslatmasi', body)

    def save_answer(code, choice, raw_date):
        r, shop, cust = load_code(code)
        if not r or not shop or expired(r):
            return None, None, 'Havola topilmadi yoki eskirgan'
        if choice not in ANSWERS:
            return r, shop, 'Noto‘g‘ri tanlov'
        today = mv.module_clock().date()
        pdate = None
        if choice in ('0', '1', '3', '7'):
            pdate = today + timedelta(days=int(choice))
        elif choice == 'd':
            try:
                pdate = date.fromisoformat(raw_date[:10])
            except ValueError:
                return r, shop, 'Sana noto‘g‘ri'
            if not today <= pdate <= today + timedelta(days=90):
                return r, shop, 'Sana bugundan 90 kungacha bo‘lishi kerak'
        with connection(write=True) as db:
            cur = onerow(db, 'SELECT answer FROM mezon_sms_reminders WHERE id=?', (r['id'],))
            if cur['answer']:
                return r, shop, None
            db.execute("UPDATE mezon_sms_reminders SET answer=?,promise_date=?,answered_at=?,status='answered' WHERE id=?",
                       (choice, pdate.isoformat() if pdate else None, now(), r['id']))
            if pdate and r['customer_id']:
                db.execute("""INSERT INTO mezon_debt_promises(store_id,customer_id,promise_date,amount,note,updated_by,updated_at)
                              VALUES(?,?,?,?,?,?,?) ON CONFLICT(store_id,customer_id) DO UPDATE SET promise_date=excluded.promise_date,
                              amount=excluded.amount,note=excluded.note,updated_by=excluded.updated_by,updated_at=excluded.updated_at""",
                           (r['store_id'], r['customer_id'], pdate.isoformat(), r['debt_amount'], 'SMS: mijoz o‘zi tanladi', None, now()))
            audit(db, r['store_id'], None, 'SMS_REMIND_ANSWER', {'reminder': r['id'], 'answer': choice})
            vs = voice_st(db, r['store_id'])
        label = (f'📅 To‘lov sanasi: {mv.uz_date(pdate)}' if pdate else '📞 Qo‘ng‘iroq qilishingizni so‘radi')
        test = ' (sinov)' if r['is_test'] else ''
        text = (f'✉️ {cust["name"]}{test} SMS orqali javob berdi\n{label}\n💰 Qarz: {mv.group_digits(r["debt_amount"])} so‘m\n'
                f'☎️ {r["phone"]} · 🏪 {shop["name"]}')
        token = mv.creds(vs)['tg_token'] if vs else ''
        if vs.get('telegram_chat_id') and token:
            try:
                mv.module_tg('sendMessage', {'chat_id': vs['telegram_chat_id'], 'text': text}, None, token)
            except RuntimeError:
                pass
        return r, shop, None

    global SAVE_ANSWER
    SAVE_ANSWER = save_answer

    @app.post('/q/{code}')
    async def answer_post(code: str, request: Request):
        raw = (await request.body())[:2000].decode('utf-8', 'replace')
        form = urllib.parse.parse_qs(raw)
        choice = (form.get('choice') or [''])[0][:1]
        r, shop, err = save_answer(code, choice, (form.get('date') or [''])[0])
        if err or not r:
            return page('Xatolik', f'<div class="card"><h1>Xatolik</h1><p>{html.escape(err or "Havola topilmadi")}</p>'
                                   f'<p><a href="/q/{html.escape(code)}">Orqaga</a></p></div>')
        return answer_page(code)


AUTO_RUN = None
SAVE_ANSWER = None
