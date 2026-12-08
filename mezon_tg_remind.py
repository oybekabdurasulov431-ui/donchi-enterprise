"""MEZON Telegram qarz eslatmasi (bepul).

Oqim:
  1. Egasi Sozlamalarda «Botni ulash»ni bosadi. MEZON do'kon botiga webhook o'rnatadi
     (bot AI qo'ng'iroq bo'limidagi bot tokeni bilan bir xil).
  2. Mijoz botga kiradi (do'kon havolasi / QR yoki shaxsiy havola) va telefon raqamini
     yuboradi. Raqam do'kon bazasidagi mijoz raqamiga mos kelsa, Telegram ulanadi.
  3. Egasi/menejer «📨 Eslatma» (bitta mijoz) yoki «Hammaga eslatma» bosadi, yoki
     avtomatik rejim cron orqali ishlaydi. Mijozga qarz summasi va tugmalar boradi:
     Bugun / Ertaga / 3 kundan keyin / 1 haftadan keyin / Menga qo'ng'iroq qiling.
  4. Mijoz tugmani bosadi: va'da «Qarz nazorati»ga yoziladi, do'kon Telegram guruhiga
     «💬 X Telegram orqali javob berdi: 10-dekabr to'laydi» xabari keladi.

Xavfsizlik: webhook yo'li do'konga xos, Telegram X-Telegram-Bot-Api-Secret-Token
sarlavhasi tekshiriladi; mijoz faqat o'z raqamini (contact.user_id == from.id) ulay oladi;
tugma bosilganda eslatma shu chatga tegishli ekanligi tekshiriladi.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import threading
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, Request
from pydantic import BaseModel, Field

import mezon_voice as mv

SCHEMA = """
CREATE TABLE IF NOT EXISTS mezon_tg_bot(
  store_id TEXT PRIMARY KEY REFERENCES stores(id),
  bot_username TEXT NOT NULL DEFAULT '',
  hook_secret TEXT NOT NULL DEFAULT '',
  auto_enabled INTEGER NOT NULL DEFAULT 0,
  auto_min_days INTEGER NOT NULL DEFAULT 15,
  auto_every_days INTEGER NOT NULL DEFAULT 3,
  connected_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS mezon_tg_links(
  store_id TEXT NOT NULL REFERENCES stores(id),
  customer_id TEXT NOT NULL REFERENCES customers(id),
  chat_id TEXT NOT NULL,
  tg_name TEXT NOT NULL DEFAULT '',
  linked_at TEXT NOT NULL,
  PRIMARY KEY(store_id,customer_id)
);
CREATE INDEX IF NOT EXISTS mezon_tg_links_chat ON mezon_tg_links(store_id,chat_id);
CREATE TABLE IF NOT EXISTS mezon_tg_reminders(
  id TEXT PRIMARY KEY,
  store_id TEXT NOT NULL REFERENCES stores(id),
  customer_id TEXT NOT NULL REFERENCES customers(id),
  chat_id TEXT NOT NULL,
  message_id TEXT,
  debt_amount REAL NOT NULL,
  trigger TEXT NOT NULL DEFAULT 'manual',
  sent_by TEXT REFERENCES users(id),
  created_at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'sent',
  answer TEXT,
  promise_date TEXT,
  answered_at TEXT,
  error TEXT
);
CREATE INDEX IF NOT EXISTS mezon_tg_reminders_store ON mezon_tg_reminders(store_id,created_at);
CREATE INDEX IF NOT EXISTS mezon_tg_reminders_customer ON mezon_tg_reminders(store_id,customer_id,created_at)
"""

ANSWERS = {'0': 'Bugun', '1': 'Ertaga', '3': '3 kundan keyin', '7': '1 haftadan keyin', 'c': 'Qo‘ng‘iroq qilishni so‘radi'}
KEYBOARD = {'inline_keyboard': [
    [{'text': '✅ Bugun', 'callback_data': 'r:{id}:0'}, {'text': '📅 Ertaga', 'callback_data': 'r:{id}:1'}],
    [{'text': '3 kundan keyin', 'callback_data': 'r:{id}:3'}, {'text': '1 haftadan keyin', 'callback_data': 'r:{id}:7'}],
    [{'text': '📞 Menga qo‘ng‘iroq qiling', 'callback_data': 'r:{id}:c'}],
]}
CONTACT_KB = {'keyboard': [[{'text': '📱 Telefon raqamimni yuborish', 'request_contact': True}]],
              'resize_keyboard': True, 'one_time_keyboard': True}


class TgSettingsIn(BaseModel):
    auto_enabled: bool = False
    auto_min_days: int = 15
    auto_every_days: int = 3


class RemindIn(BaseModel):
    customer_id: str = Field(min_length=1, max_length=80)


class BulkIn(BaseModel):
    min_days: int = 0
    overdue_only: bool = False


def link_sig(store_id: str, customer_id: str) -> str:
    from server import SECRET
    return hmac.new(SECRET, f'tg-link|{store_id}|{customer_id}'.encode(), hashlib.sha256).hexdigest()[:12]


def start_payload(store_id: str, customer_id: str) -> str:
    """Deep-link payload: 'c' + customer id without dashes + signature (<= 64 chars, [A-Za-z0-9])."""
    return 'c' + customer_id.replace('-', '') + link_sig(store_id, customer_id)


def kb_for(rid: str) -> dict:
    return json.loads(json.dumps(KEYBOARD).replace('{id}', rid))


def promise_for(choice: str, today):
    return today + timedelta(days=int(choice)) if choice in ('0', '1', '3', '7') else None


def run_async(fn):  # replaced in tests
    threading.Thread(target=fn, daemon=True).start()


def install(app):
    from server import connection, allrows, onerow, uid, now, http, audit, get_user, store_from, require_feature, LOCAL_TZ

    with connection() as db:
        db.executescript(SCHEMA)

    def bot_row(db, sid):
        return onerow(db, 'SELECT * FROM mezon_tg_bot WHERE store_id=?', (sid,))

    def voice_settings(db, sid):
        return onerow(db, 'SELECT * FROM mezon_voice_settings WHERE store_id=?', (sid,)) or {}

    def store_token(st):
        """Only a store's own bot token: a shared server bot cannot hold a webhook per store."""
        return mv.decrypt(st.get('tg_bot_token_enc', '') or '')

    def remaining(db, sid, customer_id):
        from mezon_debt_receipts import debt_statement
        return debt_statement(db, sid, customer_id)['remaining']

    def tg(token, method, fields):
        return mv.module_tg(method, fields, None, token)

    def notify_group(st, token, text):
        if st.get('telegram_chat_id'):
            try:
                tg(token, 'sendMessage', {'chat_id': st['telegram_chat_id'], 'text': text})
            except RuntimeError:
                pass

    def public_base(request) -> str:
        base = mv.env('MEZON_PUBLIC_URL')
        if base:
            return base.rstrip('/')
        host = request.headers.get('x-forwarded-host') or request.headers.get('host') or ''
        if not host:
            http(400, 'Sayt manzilini aniqlab bo‘lmadi (MEZON_PUBLIC_URL sozlang)')
        proto = 'http' if host.startswith(('localhost', '127.0.0.1')) else 'https'
        return f'{proto}://{host}'

    # ------------------------------------------------------------ sending

    def send_reminder(shop, customer_id, user, trigger, min_gap_hours=20):
        """Returns (ok, reason). All checks; never raises for expected refusals."""
        sid = shop['id']
        with connection() as db:
            bot = bot_row(db, sid)
            st = voice_settings(db, sid)
            link = onerow(db, 'SELECT chat_id FROM mezon_tg_links WHERE store_id=? AND customer_id=?', (sid, customer_id))
            cust = onerow(db, 'SELECT id,name FROM customers WHERE id=? AND store_id=?', (customer_id, sid))
            if not cust:
                return False, 'Mijoz topilmadi'
            if not bot or not bot['connected_at']:
                return False, 'Telegram bot ulanmagan (Sozlamalar → Telegram eslatma)'
            if not link:
                return False, 'Mijoz Telegram’ga ulanmagan'
            debt = remaining(db, sid, customer_id)
            if debt <= 0:
                return False, 'Mijozda qarz yo‘q'
            since = (datetime.now(timezone.utc) - timedelta(hours=min_gap_hours)).isoformat(timespec='seconds')
            if onerow(db, """SELECT id FROM mezon_tg_reminders WHERE store_id=? AND customer_id=? AND created_at>=?
                             AND status!='failed'""", (sid, customer_id, since)):
                return False, 'Bu mijozga yaqinda eslatma yuborilgan'
            promise = onerow(db, 'SELECT promise_date FROM mezon_debt_promises WHERE store_id=? AND customer_id=?', (sid, customer_id))
        h1, h2 = int(st.get('hour_start') or 9), int(st.get('hour_end') or 20)
        now_l = mv.module_clock()
        if not (h1 <= now_l.hour < h2):
            return False, f'Eslatma faqat {h1:02d}:00–{h2:02d}:00 oralig‘ida yuboriladi'
        token = store_token(st)
        if not token:
            return False, 'Do‘kon bot tokeni kiritilmagan'
        rid = uid()
        with connection(write=True) as db:
            db.execute("""INSERT INTO mezon_tg_reminders(id,store_id,customer_id,chat_id,debt_amount,trigger,sent_by,created_at)
                          VALUES(?,?,?,?,?,?,?,?)""", (rid, sid, customer_id, link['chat_id'], debt, trigger, user['id'] if user else None, now()))
        lines = [f'Assalomu alaykum, {cust["name"]}!', '', f'🏪 {shop["name"]} eslatmasi',
                 f'💰 Qarzingiz: {mv.group_digits(debt)} so‘m']
        if promise and promise['promise_date']:
            try:
                pd = datetime.fromisoformat(promise['promise_date']).date()
                lines.append(f'📅 Avvalgi va’dangiz: {mv.uz_date(pd)}')
            except ValueError:
                pass
        lines += ['', 'Qachon to‘lay olasiz? Pastdagi tugmani bosing 👇']
        if shop.get('phone'):
            lines.append(f'☎️ {shop["phone"]}')
        try:
            res = tg(token, 'sendMessage', {'chat_id': link['chat_id'], 'text': '\n'.join(lines), 'reply_markup': kb_for(rid)})
            mid = str(((res or {}).get('result') or {}).get('message_id') or '')
        except RuntimeError as exc:
            msg = str(exc)
            with connection(write=True) as db:
                db.execute("UPDATE mezon_tg_reminders SET status='failed',error=? WHERE id=?", (msg[:400], rid))
                if 'blocked' in msg.lower() or 'chat not found' in msg.lower() or 'deactivated' in msg.lower():
                    db.execute('DELETE FROM mezon_tg_links WHERE store_id=? AND customer_id=?', (sid, customer_id))
                    return False, 'Mijoz botni bloklagan — ulanish o‘chirildi'
            return False, 'Telegram yubormadi: ' + msg[:200]
        with connection(write=True) as db:
            db.execute('UPDATE mezon_tg_reminders SET message_id=? WHERE id=?', (mid, rid))
        return True, rid

    def bulk_candidates(sid, min_days, overdue_only):
        from mezon_pro import build_debt_aging
        with connection() as db:
            aging = build_debt_aging(db, allrows, sid, mv.module_clock().date(), LOCAL_TZ)
            linked = {r['customer_id'] for r in allrows(db, 'SELECT customer_id FROM mezon_tg_links WHERE store_id=?', (sid,))}
        out = []
        for r in aging['rows']:
            if r['customer_id'] not in linked:
                continue
            pr = r.get('promise')
            if overdue_only and not (pr and pr['overdue']):
                continue
            if pr and not pr['overdue']:
                continue  # has a promise that is not due yet — don't nag
            if r['oldest_days'] < min_days and not (pr and pr['overdue']):
                continue
            out.append(r['customer_id'])
        return out

    # ------------------------------------------------------------ routes (staff)

    @app.get('/api/v19/tg/status')
    def tg_status(request: Request, user=Depends(get_user)):
        with connection() as db:
            shop = store_from(request, user, db, ['owner', 'manager'])
            bot = bot_row(db, shop['id']) or {}
            st = voice_settings(db, shop['id'])
            links = allrows(db, 'SELECT customer_id,tg_name,linked_at FROM mezon_tg_links WHERE store_id=?', (shop['id'],))
            rem = allrows(db, """SELECT r.id,r.customer_id,c.name AS customer_name,r.debt_amount,r.trigger,r.created_at,r.status,
                                 r.answer,r.promise_date,r.answered_at,r.error FROM mezon_tg_reminders r
                                 JOIN customers c ON c.id=r.customer_id WHERE r.store_id=? ORDER BY r.created_at DESC LIMIT 200""", (shop['id'],))
        for r in rem:
            r['answer_label'] = ANSWERS.get(r['answer'] or '', '')
        uname = bot.get('bot_username') or ''
        return {'connected': bool(bot.get('connected_at')), 'bot_username': uname,
                'has_token': bool(st.get('tg_bot_token_enc')), 'group_set': bool(st.get('telegram_chat_id')),
                'store_link': f'https://t.me/{uname}?start=s' if uname else '',
                'auto_enabled': bool(bot.get('auto_enabled')), 'auto_min_days': bot.get('auto_min_days') or 15,
                'auto_every_days': bot.get('auto_every_days') or 3,
                'hours': [int(st.get('hour_start') or 9), int(st.get('hour_end') or 20)],
                'linked': links, 'reminders': rem}

    @app.post('/api/v19/tg/connect')
    def tg_connect(request: Request, user=Depends(get_user)):
        with connection() as db:
            shop = store_from(request, user, db, ['owner'])
            require_feature(db, shop, 'debts')
            st = voice_settings(db, shop['id'])
            prev = bot_row(db, shop['id'])
        token = store_token(st)
        if not token:
            http(409, 'Avval Sozlamalar → AI qo‘ng‘iroq bo‘limida do‘koningiz Telegram bot tokenini kiriting va Saqlang')
        hook_secret = (prev or {}).get('hook_secret') or secrets.token_urlsafe(32)
        url = f'{public_base(request)}/api/tg/hook/{shop["id"]}'
        try:
            me = tg(token, 'getMe', {})
            tg(token, 'setWebhook', {'url': url, 'secret_token': hook_secret,
                                     'allowed_updates': ['message', 'callback_query'], 'drop_pending_updates': True})
        except RuntimeError as exc:
            http(400, mv.explain_telegram_error(str(exc)))
        uname = str(((me or {}).get('result') or {}).get('username') or '')
        with connection(write=True) as db:
            db.execute("""INSERT INTO mezon_tg_bot(store_id,bot_username,hook_secret,connected_at,updated_at) VALUES(?,?,?,?,?)
                          ON CONFLICT(store_id) DO UPDATE SET bot_username=excluded.bot_username,hook_secret=excluded.hook_secret,
                          connected_at=excluded.connected_at,updated_at=excluded.updated_at""",
                       (shop['id'], uname, hook_secret, now(), now()))
            audit(db, shop['id'], user, 'TG_BOT_CONNECTED', {'bot': uname})
        return {'ok': True, 'bot_username': uname, 'store_link': f'https://t.me/{uname}?start=s' if uname else ''}

    @app.put('/api/v19/tg/settings')
    def tg_settings(payload: TgSettingsIn, request: Request, user=Depends(get_user)):
        if not 0 <= payload.auto_min_days <= 365:
            http(422, 'Qarz yoshi 0–365 kun bo‘lishi kerak')
        if not 1 <= payload.auto_every_days <= 30:
            http(422, 'Takrorlash oralig‘i 1–30 kun bo‘lishi kerak')
        with connection(write=True) as db:
            shop = store_from(request, user, db, ['owner'])
            if not bot_row(db, shop['id']):
                http(409, 'Avval «Botni ulash»ni bosing')
            db.execute('UPDATE mezon_tg_bot SET auto_enabled=?,auto_min_days=?,auto_every_days=?,updated_at=? WHERE store_id=?',
                       (int(payload.auto_enabled), payload.auto_min_days, payload.auto_every_days, now(), shop['id']))
            audit(db, shop['id'], user, 'TG_REMIND_SETTINGS', payload.model_dump() if hasattr(payload, 'model_dump') else payload.dict())
        return {'ok': True}

    @app.get('/api/v19/tg/link/{customer_id}')
    def tg_customer_link(customer_id: str, request: Request, user=Depends(get_user)):
        with connection() as db:
            shop = store_from(request, user, db, ['owner', 'manager', 'seller'])
            cust = onerow(db, 'SELECT id,name FROM customers WHERE id=? AND store_id=?', (customer_id, shop['id']))
            if not cust:
                http(404, 'Mijoz topilmadi')
            bot = bot_row(db, shop['id'])
        if not bot or not bot['bot_username']:
            http(409, 'Telegram bot ulanmagan')
        return {'url': f'https://t.me/{bot["bot_username"]}?start={start_payload(shop["id"], customer_id)}', 'name': cust['name']}

    @app.post('/api/v19/tg/remind')
    def tg_remind(payload: RemindIn, request: Request, user=Depends(get_user)):
        with connection() as db:
            shop = store_from(request, user, db, ['owner', 'manager'])
            require_feature(db, shop, 'debts')
        ok, info = send_reminder(shop, payload.customer_id, user, 'manual')
        if not ok:
            http(409, info)
        return {'ok': True, 'id': info}

    @app.post('/api/v19/tg/remind-bulk')
    def tg_remind_bulk(payload: BulkIn, request: Request, user=Depends(get_user)):
        if not 0 <= payload.min_days <= 365:
            http(422, 'Qarz yoshi 0–365 kun bo‘lishi kerak')
        with connection(write=True) as db:
            shop = store_from(request, user, db, ['owner', 'manager'])
            require_feature(db, shop, 'debts')
            bot = bot_row(db, shop['id'])
            if not bot or not bot['connected_at']:
                http(409, 'Telegram bot ulanmagan (Sozlamalar → Telegram eslatma)')
            audit(db, shop['id'], user, 'TG_REMIND_BULK', {'min_days': payload.min_days, 'overdue_only': payload.overdue_only})
        ids = bulk_candidates(shop['id'], payload.min_days, payload.overdue_only)

        def work():
            for cid in ids:
                try:
                    send_reminder(shop, cid, user, 'bulk')
                except Exception:  # keep going; failures are recorded per reminder
                    pass
        run_async(work)
        return {'ok': True, 'queued': len(ids)}

    # ------------------------------------------------------------ automatic mode (cron)

    def auto_run():
        sent = skipped = 0
        with connection() as db:
            stores = allrows(db, """SELECT s.* FROM stores s JOIN mezon_tg_bot b ON b.store_id=s.id
                                    WHERE s.status='active' AND b.auto_enabled=1 AND b.connected_at IS NOT NULL""")
        for shop in stores:
            with connection() as db:
                b = bot_row(db, shop['id'])
            for cid in bulk_candidates(shop['id'], int(b['auto_min_days'] or 0), False):
                ok, _ = send_reminder(shop, cid, None, 'auto', min_gap_hours=24 * int(b['auto_every_days'] or 3) - 2)
                sent += int(ok)
                skipped += int(not ok)
        return {'ok': True, 'sent': sent, 'skipped': skipped}

    global AUTO_RUN
    AUTO_RUN = auto_run

    # Built-in scheduler: no separate cron service needed. Runs every 30 minutes;
    # calling hours, per-customer gaps and "promise not due yet" rules keep it from spamming.
    def scheduler():
        import time as _t
        _t.sleep(120)
        while True:
            try:
                auto_run()
            except Exception as exc:  # never kill the loop
                print('tg auto-run failed:', str(exc)[:200], flush=True)
            _t.sleep(1800)
    if mv.env('MEZON_TG_SCHEDULER') != '0':
        threading.Thread(target=scheduler, daemon=True, name='mezon-tg-remind').start()

    @app.post('/api/tg/auto-run')
    def tg_auto(request: Request):
        token = mv.env('MEZON_CRON_TOKEN')
        if not token or not hmac.compare_digest(token, request.headers.get('x-cron-token', '')):
            http(401, 'Ruxsat yo‘q')
        return auto_run()

    # ------------------------------------------------------------ webhook (public)

    def handle_update(sid: str, upd: dict):
        with connection() as db:
            shop = onerow(db, 'SELECT * FROM stores WHERE id=?', (sid,))
            st = voice_settings(db, sid)
        token = store_token(st)
        if not shop or not token:
            return {'ok': True}

        def reply(chat_id, text, markup=None):
            fields = {'chat_id': chat_id, 'text': text}
            if markup is not None:
                fields['reply_markup'] = markup
            try:
                tg(token, 'sendMessage', fields)
            except RuntimeError:
                pass

        def debt_text(customer_ids):
            with connection() as db:
                parts = []
                for cid in customer_ids:
                    c = onerow(db, 'SELECT name FROM customers WHERE id=? AND store_id=?', (cid, sid))
                    if c:
                        parts.append(f'💰 {c["name"]}: {mv.group_digits(remaining(db, sid, cid))} so‘m')
            return '\n'.join(parts) or 'Qarz yo‘q'

        def link(chat_id, customer_ids, tg_name):
            with connection(write=True) as db:
                for cid in customer_ids:
                    db.execute("""INSERT INTO mezon_tg_links(store_id,customer_id,chat_id,tg_name,linked_at) VALUES(?,?,?,?,?)
                                  ON CONFLICT(store_id,customer_id) DO UPDATE SET chat_id=excluded.chat_id,tg_name=excluded.tg_name,
                                  linked_at=excluded.linked_at""", (sid, cid, chat_id, tg_name[:80], now()))
                audit(db, sid, None, 'TG_CUSTOMER_LINKED', {'customers': customer_ids})
            reply(chat_id, f'✅ Siz «{shop["name"]}» mijozi sifatida ulandingiz.\nQarz eslatmalari shu yerga keladi.\n\n'
                           + debt_text(customer_ids) + '\n\nQarzni ko‘rish: /qarz · Ulanishni o‘chirish: /stop',
                  {'remove_keyboard': True})

        cb = upd.get('callback_query')
        if cb:
            return handle_callback(sid, shop, st, token, cb)
        msg = upd.get('message') or {}
        chat = msg.get('chat') or {}
        frm = msg.get('from') or {}
        if chat.get('type') != 'private' or not chat.get('id'):
            return {'ok': True}
        chat_id = str(chat['id'])
        tg_name = ' '.join(x for x in (frm.get('first_name'), frm.get('last_name')) if x) or (frm.get('username') or '')
        text = (msg.get('text') or '').strip()
        contact = msg.get('contact')

        if contact:
            if str(contact.get('user_id') or '') != str(frm.get('id') or ''):
                reply(chat_id, 'Iltimos, faqat o‘zingizning raqamingizni «📱 Telefon raqamimni yuborish» tugmasi orqali yuboring.', CONTACT_KB)
                return {'ok': True}
            phone = mv.normalize_phone(contact.get('phone_number') or '')
            with connection() as db:
                rows = allrows(db, 'SELECT id,phone FROM customers WHERE store_id=?', (sid,))
            ids = [r['id'] for r in rows if phone and mv.normalize_phone(r['phone'] or '') == phone]
            if not ids:
                reply(chat_id, f'Bu raqam «{shop["name"]}» mijozlari ro‘yxatida topilmadi.'
                               + (f'\nDo‘kon bilan bog‘laning: {shop["phone"]}' if shop.get('phone') else ''), {'remove_keyboard': True})
                return {'ok': True}
            link(chat_id, ids, tg_name)
            return {'ok': True}

        if text.startswith('/start'):
            arg = text[6:].strip()
            m = re.fullmatch(r'c([0-9a-f]{32})([0-9a-f]{12})', arg)
            if m:
                with connection() as db:
                    c = onerow(db, "SELECT id FROM customers WHERE store_id=? AND REPLACE(id,'-','')=?", (sid, m.group(1)))
                if c and hmac.compare_digest(link_sig(sid, c['id']), m.group(2)):
                    link(chat_id, [c['id']], tg_name)
                    return {'ok': True}
            reply(chat_id, f'Assalomu alaykum! Bu «{shop["name"]}» boti.\n\nQarz eslatmalari va to‘lov sanasini belgilash uchun '
                           'pastdagi tugma orqali telefon raqamingizni yuboring 👇', CONTACT_KB)
            return {'ok': True}

        with connection() as db:
            mine = [r['customer_id'] for r in allrows(db, 'SELECT customer_id FROM mezon_tg_links WHERE store_id=? AND chat_id=?', (sid, chat_id))]
        if text.startswith('/stop'):
            with connection(write=True) as db:
                db.execute('DELETE FROM mezon_tg_links WHERE store_id=? AND chat_id=?', (sid, chat_id))
            reply(chat_id, 'Ulanish o‘chirildi. Qayta ulanish: /start')
            return {'ok': True}
        if not mine:
            reply(chat_id, 'Avval telefon raqamingizni yuboring 👇', CONTACT_KB)
            return {'ok': True}
        reply(chat_id, debt_text(mine) + (f'\n☎️ {shop["phone"]}' if shop.get('phone') else ''))
        return {'ok': True}

    def handle_callback(sid, shop, st, token, cb):
        data = str(cb.get('data') or '')
        chat_id = str(((cb.get('message') or {}).get('chat') or {}).get('id') or '')
        m = re.fullmatch(r'r:([0-9a-f-]{36}):([0137c])', data)

        def answer(text):
            try:
                tg(token, 'answerCallbackQuery', {'callback_query_id': cb.get('id'), 'text': text})
            except RuntimeError:
                pass
        if not m:
            answer('Noma’lum tugma')
            return {'ok': True}
        rid, choice = m.groups()
        today = mv.module_clock().date()
        with connection(write=True) as db:
            r = onerow(db, 'SELECT * FROM mezon_tg_reminders WHERE id=? AND store_id=?', (rid, sid))
            if not r or r['chat_id'] != chat_id:
                answer('Eslatma topilmadi')
                return {'ok': True}
            if r['answer']:
                answer('Javobingiz allaqachon qabul qilingan. Rahmat!')
                return {'ok': True}
            cust = onerow(db, 'SELECT id,name,phone FROM customers WHERE id=? AND store_id=?', (r['customer_id'], sid))
            pdate = promise_for(choice, today)
            db.execute("UPDATE mezon_tg_reminders SET answer=?,promise_date=?,answered_at=?,status='answered' WHERE id=?",
                       (choice, pdate.isoformat() if pdate else None, now(), rid))
            if pdate:
                db.execute("""INSERT INTO mezon_debt_promises(store_id,customer_id,promise_date,amount,note,updated_by,updated_at)
                              VALUES(?,?,?,?,?,?,?) ON CONFLICT(store_id,customer_id) DO UPDATE SET promise_date=excluded.promise_date,
                              amount=excluded.amount,note=excluded.note,updated_by=excluded.updated_by,updated_at=excluded.updated_at""",
                           (sid, r['customer_id'], pdate.isoformat(), r['debt_amount'], 'Telegram: mijoz o‘zi tanladi', None, now()))
            audit(db, sid, None, 'TG_REMIND_ANSWER', {'reminder': rid, 'answer': choice})
        if pdate:
            confirm = f'✅ Rahmat! To‘lov sanasi: {mv.uz_date(pdate)}'
            group = (f'💬 {cust["name"]} Telegram orqali javob berdi\n📅 To‘lov sanasi: {mv.uz_date(pdate)}\n'
                     f'💰 Qarz: {mv.group_digits(r["debt_amount"])} so‘m\n☎️ {cust["phone"] or "—"} · 🏪 {shop["name"]}')
        else:
            confirm = '✅ Rahmat! Tez orada sizga qo‘ng‘iroq qilamiz.'
            group = (f'📞 {cust["name"]} qo‘ng‘iroq qilishingizni so‘radi\n💰 Qarz: {mv.group_digits(r["debt_amount"])} so‘m\n'
                     f'☎️ {cust["phone"] or "—"} · 🏪 {shop["name"]}')
        answer(confirm)
        msg = cb.get('message') or {}
        try:
            tg(token, 'editMessageText', {'chat_id': chat_id, 'message_id': msg.get('message_id'),
                                          'text': (msg.get('text') or '').split('\n\nQachon')[0] + '\n\n' + confirm})
        except RuntimeError:
            pass
        notify_group(st, token, group)
        return {'ok': True}

    global HANDLE_UPDATE
    HANDLE_UPDATE = handle_update

    @app.post('/api/tg/hook/{store_id}')
    async def tg_hook(store_id: str, request: Request):
        given = request.headers.get('x-telegram-bot-api-secret-token', '')
        with connection() as db:
            bot = bot_row(db, store_id)
        if not bot or not bot['hook_secret'] or not hmac.compare_digest(bot['hook_secret'], given):
            http(401, 'Ruxsat yo‘q')
        try:
            upd = json.loads(await request.body())
        except ValueError:
            return {'ok': True}
        if isinstance(upd, dict):
            handle_update(store_id, upd)
        return {'ok': True}


AUTO_RUN = None
HANDLE_UPDATE = None
