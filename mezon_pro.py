"""MEZON Pro: professional boshqaruv funksiyalari.

1. Hisobot markazi   — tanlangan davr bo'yicha foyda-zarar (P&L), kunlik dinamika,
                        kassirlar, to'lov usullari, soatlar, ABC tahlil, xarajatlar
                        va oldingi davr bilan solishtirish.
2. Qarz nazorati     — qarzlarning yoshi (0-30 / 31-60 / 61-90 / 90+ kun, FIFO),
                        mijoz va'da qilgan to'lov sanasi va muddati o'tganlar.
3. Aqlli buyurtma    — sotuv tezligi bo'yicha necha kunga yetishi, buyurtma
                        miqdori, harakatsiz (o'lik) tovarlar.
4. Kassa kirim-chiqim — smena ichida inkassatsiya / naqd chiqim va kirim;
                        smena yopilganda kutilgan kassa avtomatik hisoblanadi.

Barcha hisoblar serverda, faqat ruxsat berilgan do'kon ichida bajariladi.
Bekor qilingan (void) cheklar hisobotlarga kirmaydi. SQL faqat SQLite va
PostgreSQL uchun umumiy sintaksisda yozilgan; sanaga oid guruhlash Python'da,
do'kon vaqt zonasida bajariladi.
"""
from __future__ import annotations

import math
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, Request
from pydantic import BaseModel, Field

MAX_REPORT_DAYS = 366
PROMISE_MAX_DAYS = 730

NOT_VOIDED_SALE = 'NOT EXISTS (SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=s.id)'
NOT_VOIDED_RETURN = 'NOT EXISTS (SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=r.sale_id)'

SCHEMA = """
CREATE TABLE IF NOT EXISTS mezon_cash_movements(
  id TEXT PRIMARY KEY,
  store_id TEXT NOT NULL REFERENCES stores(id),
  shift_id TEXT NOT NULL REFERENCES cash_shifts(id),
  kind TEXT NOT NULL,
  amount REAL NOT NULL,
  reason TEXT NOT NULL,
  user_id TEXT NOT NULL REFERENCES users(id),
  client_id TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE(store_id,client_id)
);
CREATE INDEX IF NOT EXISTS mezon_cash_movements_shift ON mezon_cash_movements(shift_id);
CREATE INDEX IF NOT EXISTS mezon_cash_movements_store_date ON mezon_cash_movements(store_id,created_at);
CREATE TABLE IF NOT EXISTS mezon_debt_promises(
  store_id TEXT NOT NULL REFERENCES stores(id),
  customer_id TEXT NOT NULL REFERENCES customers(id),
  promise_date TEXT NOT NULL,
  amount REAL NOT NULL DEFAULT 0,
  note TEXT NOT NULL DEFAULT '',
  updated_by TEXT REFERENCES users(id),
  updated_at TEXT NOT NULL,
  PRIMARY KEY(store_id,customer_id)
)
"""


class CashMovementIn(BaseModel):
    client_id: str = Field(min_length=6, max_length=100)
    kind: str
    amount: float
    reason: str = Field(min_length=3, max_length=200)


class PromiseIn(BaseModel):
    promise_date: date
    amount: float = 0
    note: str = Field(default='', max_length=300)


# ---------------------------------------------------------------- helpers

def _bounds(start: date, end: date, tz):
    """Inclusive local dates -> [utc_start, utc_end) ISO strings matching now()."""
    a = datetime.combine(start, datetime.min.time(), tz).astimezone(timezone.utc)
    b = datetime.combine(end + timedelta(days=1), datetime.min.time(), tz).astimezone(timezone.utc)
    return a.isoformat(timespec='seconds'), b.isoformat(timespec='seconds')


def _local(iso: str, tz) -> datetime:
    d = datetime.fromisoformat(iso)
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(tz)


def _r(x) -> float:
    return round(float(x or 0), 2)


def _pct(cur, prev) -> Optional[float]:
    if not prev:
        return None
    return round((cur - prev) / abs(prev) * 100, 1)


def parse_period(start: Optional[str], end: Optional[str], today: date, http):
    try:
        e = date.fromisoformat(end) if end else today
        s = date.fromisoformat(start) if start else e - timedelta(days=29)
    except ValueError:
        http(422, 'Sana formati YYYY-MM-DD bo‘lishi kerak')
    if s > e:
        http(422, 'Boshlanish sanasi tugash sanasidan keyin bo‘lishi mumkin emas')
    if (e - s).days + 1 > MAX_REPORT_DAYS:
        http(422, f'Hisobot davri {MAX_REPORT_DAYS} kundan oshmasligi kerak')
    return s, e


# ---------------------------------------------------------------- 1. report

def _period_core(db, allrows, sid, start, end, tz):
    lo, hi = _bounds(start, end, tz)
    sales = allrows(db, f"""SELECT s.id,s.subtotal,s.cash_paid,s.card_paid,s.debt,s.cashier_id,
            s.created_at,u.full_name AS cashier_name
        FROM sales s LEFT JOIN users u ON u.id=s.cashier_id
        WHERE s.store_id=? AND s.created_at>=? AND s.created_at<? AND {NOT_VOIDED_SALE}""",
        (sid, lo, hi))
    items = allrows(db, f"""SELECT si.sale_id,si.product_id,si.name,si.unit,si.qty,si.price,si.cost
        FROM sale_items si JOIN sales s ON s.id=si.sale_id
        WHERE s.store_id=? AND s.created_at>=? AND s.created_at<? AND {NOT_VOIDED_SALE}""",
        (sid, lo, hi))
    returns = allrows(db, f"""SELECT r.id,r.total,r.refund_cash,r.refund_card,r.credit_reduction,r.created_at
        FROM sale_returns r WHERE r.store_id=? AND r.created_at>=? AND r.created_at<? AND {NOT_VOIDED_RETURN}""",
        (sid, lo, hi))
    ritems = allrows(db, f"""SELECT si.product_id,si.name,ri.qty,ri.price,ri.cost,r.created_at
        FROM return_items ri JOIN sale_returns r ON r.id=ri.return_id
        JOIN sale_items si ON si.id=ri.sale_item_id
        WHERE r.store_id=? AND r.created_at>=? AND r.created_at<? AND {NOT_VOIDED_RETURN}""",
        (sid, lo, hi))
    expenses = allrows(db, """SELECT category,amount,created_at FROM expenses
        WHERE store_id=? AND created_at>=? AND created_at<?""", (sid, lo, hi))
    payments = allrows(db, """SELECT amount,method,created_at FROM debt_payments
        WHERE store_id=? AND created_at>=? AND created_at<?""", (sid, lo, hi))
    return sales, items, returns, ritems, expenses, payments


def _totals(sales, items, returns, ritems, expenses, payments):
    gross = sum(s['subtotal'] for s in sales)
    ret = sum(r['total'] for r in returns)
    cogs = sum(i['qty'] * i['cost'] for i in items) - sum(i['qty'] * i['cost'] for i in ritems)
    gp = sum(i['qty'] * (i['price'] - i['cost']) for i in items) - sum(i['qty'] * (i['price'] - i['cost']) for i in ritems)
    exp = sum(e['amount'] for e in expenses)
    net_rev = gross - ret
    n = len(sales)
    return {
        'gross_sales': _r(gross), 'returns': _r(ret), 'net_revenue': _r(net_rev),
        'cogs': _r(cogs), 'gross_profit': _r(gp), 'expenses': _r(exp),
        'net_profit': _r(gp - exp), 'sale_count': n,
        'avg_check': round(gross / n) if n else 0,
        'gross_margin_pct': round(gp / net_rev * 100, 1) if net_rev > 0 else None,
        'cash_in_sales': _r(sum(s['cash_paid'] for s in sales)),
        'card_in_sales': _r(sum(s['card_paid'] for s in sales)),
        'new_debt': _r(sum(s['debt'] for s in sales)),
        'debt_collected': _r(sum(p['amount'] for p in payments)),
        'refund_cash': _r(sum(r['refund_cash'] for r in returns)),
        'refund_card': _r(sum(r['refund_card'] for r in returns)),
    }


def build_report(db, allrows, sid, start: date, end: date, tz):
    core = _period_core(db, allrows, sid, start, end, tz)
    sales, items, returns, ritems, expenses, payments = core
    totals = _totals(*core)

    days = (end - start).days + 1
    prev_end = start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=days - 1)
    prev = _totals(*_period_core(db, allrows, sid, prev_start, prev_end, tz))
    compare = {
        'start': prev_start.isoformat(), 'end': prev_end.isoformat(),
        'net_revenue': prev['net_revenue'], 'net_profit': prev['net_profit'], 'sale_count': prev['sale_count'],
        'net_revenue_change_pct': _pct(totals['net_revenue'], prev['net_revenue']),
        'net_profit_change_pct': _pct(totals['net_profit'], prev['net_profit']),
        'sale_count_change_pct': _pct(totals['sale_count'], prev['sale_count']),
    }

    # Daily series (every day of the period, zeros included).
    daily = {(start + timedelta(days=i)).isoformat(): {'revenue': 0.0, 'profit': 0.0, 'count': 0, 'expenses': 0.0}
             for i in range(days)}
    sale_day = {}
    for s in sales:
        k = _local(s['created_at'], tz).date().isoformat()
        sale_day[s['id']] = k
        if k in daily:
            daily[k]['revenue'] += s['subtotal']; daily[k]['count'] += 1
    for i in items:
        k = sale_day.get(i['sale_id'])
        if k in daily:
            daily[k]['profit'] += i['qty'] * (i['price'] - i['cost'])
    for r in returns:
        k = _local(r['created_at'], tz).date().isoformat()
        if k in daily:
            daily[k]['revenue'] -= r['total']
    for i in ritems:
        k = _local(i['created_at'], tz).date().isoformat()
        if k in daily:
            daily[k]['profit'] -= i['qty'] * (i['price'] - i['cost'])
    for e in expenses:
        k = _local(e['created_at'], tz).date().isoformat()
        if k in daily:
            daily[k]['expenses'] += e['amount']
    series = [{'date': k, 'revenue': _r(v['revenue']), 'gross_profit': _r(v['profit']),
               'expenses': _r(v['expenses']), 'net_profit': _r(v['profit'] - v['expenses']), 'count': v['count']}
              for k, v in daily.items()]

    # Products: net of returns, ABC by net revenue.
    prod = defaultdict(lambda: {'name': '', 'unit': '', 'qty': 0.0, 'revenue': 0.0, 'profit': 0.0})
    for i in items:
        p = prod[i['product_id']]
        p['name'] = i['name']; p['unit'] = i['unit']
        p['qty'] += i['qty']; p['revenue'] += i['qty'] * i['price']; p['profit'] += i['qty'] * (i['price'] - i['cost'])
    for i in ritems:
        p = prod[i['product_id']]
        p['name'] = p['name'] or i['name']
        p['qty'] -= i['qty']; p['revenue'] -= i['qty'] * i['price']; p['profit'] -= i['qty'] * (i['price'] - i['cost'])
    plist = sorted(({'product_id': k, **v} for k, v in prod.items()), key=lambda x: -x['revenue'])
    total_rev = sum(max(0, p['revenue']) for p in plist) or 0
    cum = 0.0
    for p in plist:
        cum += max(0, p['revenue'])
        share = cum / total_rev if total_rev else 1
        p['abc'] = 'A' if share <= 0.80 + 1e-9 else 'B' if share <= 0.95 + 1e-9 else 'C'
        p['share_pct'] = round(max(0, p['revenue']) / total_rev * 100, 1) if total_rev else 0
        p['margin_pct'] = round(p['profit'] / p['revenue'] * 100, 1) if p['revenue'] > 0 else None
        for k in ('qty', 'revenue', 'profit'):
            p[k] = _r(p[k])
    # The first product always belongs to A, even if it alone exceeds 80%.
    if plist and plist[0]['abc'] != 'A':
        plist[0]['abc'] = 'A'
    abc = {c: {'count': sum(1 for p in plist if p['abc'] == c),
               'revenue': _r(sum(p['revenue'] for p in plist if p['abc'] == c))} for c in 'ABC'}

    cashiers = defaultdict(lambda: {'name': '', 'count': 0, 'revenue': 0.0, 'cash': 0.0, 'card': 0.0, 'debt': 0.0})
    for s in sales:
        c = cashiers[s['cashier_id']]
        c['name'] = s['cashier_name'] or '—'
        c['count'] += 1; c['revenue'] += s['subtotal']
        c['cash'] += s['cash_paid']; c['card'] += s['card_paid']; c['debt'] += s['debt']
    clist = sorted(({'user_id': k, **{kk: (_r(vv) if isinstance(vv, float) else vv) for kk, vv in v.items()},
                     'avg_check': round(v['revenue'] / v['count']) if v['count'] else 0}
                    for k, v in cashiers.items()), key=lambda x: -x['revenue'])

    hours = [{'hour': h, 'count': 0, 'revenue': 0.0} for h in range(24)]
    weekdays = [{'weekday': w, 'count': 0, 'revenue': 0.0} for w in range(7)]
    for s in sales:
        t = _local(s['created_at'], tz)
        hours[t.hour]['count'] += 1; hours[t.hour]['revenue'] += s['subtotal']
        weekdays[t.weekday()]['count'] += 1; weekdays[t.weekday()]['revenue'] += s['subtotal']
    for h in hours: h['revenue'] = _r(h['revenue'])
    for w in weekdays: w['revenue'] = _r(w['revenue'])

    exp_cat = defaultdict(float)
    for e in expenses:
        exp_cat[e['category'] or 'Boshqa'] += e['amount']
    exp_list = sorted(({'category': k, 'amount': _r(v)} for k, v in exp_cat.items()), key=lambda x: -x['amount'])

    best_day = max(series, key=lambda x: x['revenue']) if sales else None
    return {
        'period': {'start': start.isoformat(), 'end': end.isoformat(), 'days': days},
        'totals': totals, 'compare': compare, 'daily': series,
        'products': plist[:200], 'product_count': len(plist), 'abc': abc,
        'cashiers': clist, 'hours': hours, 'weekdays': weekdays,
        'expenses_by_category': exp_list,
        'best_day': best_day,
        'notes': ['Bekor qilingan cheklar hisobga olinmaydi.',
                  'Qaytarishlar qaytarilgan kuni hisobdan ayriladi.',
                  'Yalpi foyda = (sotuv narxi − tannarx) × miqdor; sof foyda = yalpi foyda − xarajatlar.'],
    }


# ---------------------------------------------------------------- 2. debt aging

BUCKETS = (('0_30', 0, 30), ('31_60', 31, 60), ('61_90', 61, 90), ('90_plus', 91, 10 ** 9))


def build_debt_aging(db, allrows, sid, today: date, tz):
    customers = allrows(db, 'SELECT id,name,phone,credit_limit FROM customers WHERE store_id=?', (sid,))
    debts = allrows(db, f"""SELECT s.id,s.customer_id,s.debt,s.created_at FROM sales s
        WHERE s.store_id=? AND s.debt>0 AND s.customer_id IS NOT NULL AND {NOT_VOIDED_SALE}
        ORDER BY s.created_at,s.id""", (sid,))
    pays = allrows(db, 'SELECT customer_id,amount,created_at FROM debt_payments WHERE store_id=?', (sid,))
    reds = allrows(db, f"""SELECT r.customer_id,r.credit_reduction AS amount FROM sale_returns r
        WHERE r.store_id=? AND r.credit_reduction>0 AND r.customer_id IS NOT NULL AND {NOT_VOIDED_RETURN}""", (sid,))
    promises = {p['customer_id']: p for p in allrows(db, """SELECT customer_id,promise_date,amount,note,updated_at
        FROM mezon_debt_promises WHERE store_id=?""", (sid,))}

    credit = defaultdict(float)
    last_pay = {}
    for p in pays:
        credit[p['customer_id']] += p['amount']
        if p['created_at'] > last_pay.get(p['customer_id'], ''):
            last_pay[p['customer_id']] = p['created_at']
    for r in reds:
        credit[r['customer_id']] += r['amount']
    by_customer = defaultdict(list)
    for d in debts:
        by_customer[d['customer_id']].append(d)

    rows = []
    summary = {b[0]: 0.0 for b in BUCKETS}
    for c in customers:
        left = credit[c['id']]
        buckets = {b[0]: 0.0 for b in BUCKETS}
        oldest = None
        open_receipts = 0
        balance = 0.0
        for d in by_customer.get(c['id'], []):  # FIFO: oldest debt is repaid first
            used = min(left, d['debt'])
            left -= used
            rest = d['debt'] - used
            if rest <= 0.005:
                continue
            age = (today - _local(d['created_at'], tz).date()).days
            oldest = age if oldest is None else max(oldest, age)
            open_receipts += 1
            balance += rest
            for key, lo, hi in BUCKETS:
                if lo <= age <= hi:
                    buckets[key] += rest
                    break
        if balance <= 0.005:
            continue
        pr = promises.get(c['id'])
        promise = None
        if pr:
            pd = date.fromisoformat(pr['promise_date'])
            promise = {'date': pr['promise_date'], 'amount': _r(pr['amount']), 'note': pr['note'],
                       'overdue': pd < today, 'days_left': (pd - today).days}
        limit = float(c.get('credit_limit') or 0)
        risk = ('yuqori' if (oldest or 0) > 90 or (promise and promise['overdue'])
                else 'o‘rta' if (oldest or 0) > 30 or (limit > 0 and balance > limit) else 'past')
        for k in buckets:
            summary[k] += buckets[k]
        rows.append({'customer_id': c['id'], 'name': c['name'], 'phone': c['phone'] or '',
                     'balance': _r(balance), 'oldest_days': oldest or 0, 'open_receipts': open_receipts,
                     'buckets': {k: _r(v) for k, v in buckets.items()},
                     'credit_limit': _r(limit), 'over_limit': limit > 0 and balance > limit + 0.01,
                     'last_payment_at': last_pay.get(c['id']), 'promise': promise, 'risk': risk})
    rows.sort(key=lambda x: (-x['oldest_days'], -x['balance']))
    total = sum(r['balance'] for r in rows)
    return {
        'as_of': today.isoformat(), 'total': _r(total), 'customers': len(rows),
        'buckets': {k: _r(v) for k, v in summary.items()},
        'overdue_promises': sum(1 for r in rows if r['promise'] and r['promise']['overdue']),
        'due_today': sum(1 for r in rows if r['promise'] and r['promise']['days_left'] == 0),
        'high_risk': sum(1 for r in rows if r['risk'] == 'yuqori'),
        'rows': rows,
        'method': 'To‘lovlar va qaytarishlar eng eski nasiyadan boshlab yopiladi (FIFO).',
    }


# ---------------------------------------------------------------- 3. reorder

def build_reorder(db, allrows, sid, days: int, cover: int, now_utc: datetime):
    since = (now_utc - timedelta(days=days)).isoformat(timespec='seconds')
    products = allrows(db, """SELECT id,name,sku,category,unit,cost,price,stock,min_stock FROM products
        WHERE store_id=? AND active=1 ORDER BY name""", (sid,))
    sold = defaultdict(float)
    last_sale = {}
    for r in allrows(db, f"""SELECT si.product_id,si.qty,s.created_at FROM sale_items si JOIN sales s ON s.id=si.sale_id
            WHERE s.store_id=? AND s.created_at>=? AND {NOT_VOIDED_SALE}""", (sid, since)):
        sold[r['product_id']] += r['qty']
        if r['created_at'] > last_sale.get(r['product_id'], ''):
            last_sale[r['product_id']] = r['created_at']
    for r in allrows(db, f"""SELECT si.product_id,ri.qty FROM return_items ri JOIN sale_returns r ON r.id=ri.return_id
            JOIN sale_items si ON si.id=ri.sale_item_id
            WHERE r.store_id=? AND r.created_at>=? AND {NOT_VOIDED_RETURN}""", (sid, since)):
        sold[r['product_id']] -= r['qty']

    rows = []
    for p in products:
        net = max(0.0, sold[p['id']])
        per_day = net / days
        stock = float(p['stock'] or 0)
        days_left = round(stock / per_day, 1) if per_day > 0 else None
        target = per_day * cover + float(p['min_stock'] or 0)
        need = max(0.0, target - stock)
        suggest = math.ceil(need - 1e-9) if need > 0 else 0
        if stock <= 0 and net > 0:
            status = 'tugagan'
        elif net <= 0 and stock > 0:
            status = 'harakatsiz'
        elif stock <= float(p['min_stock'] or 0) or (days_left is not None and days_left < 7):
            status = 'shoshilinch'
        elif days_left is not None and days_left < cover:
            status = 'rejalashtiring'
        elif stock <= 0:
            status = 'tugagan'
        else:
            status = 'yetarli'
        if status == 'yetarli' and suggest > 0:  # below cover + minimum stock target
            status = 'rejalashtiring'
        rows.append({'product_id': p['id'], 'name': p['name'], 'sku': p['sku'], 'category': p['category'] or '',
                     'unit': p['unit'], 'stock': _r(stock), 'min_stock': _r(p['min_stock']),
                     'sold': _r(net), 'per_day': round(per_day, 3), 'days_left': days_left,
                     'suggest_qty': suggest, 'unit_cost': _r(p['cost']), 'suggest_cost': _r(suggest * float(p['cost'] or 0)),
                     'stock_value': _r(stock * float(p['cost'] or 0)), 'last_sale_at': last_sale.get(p['id']),
                     'status': status})
    order = {'tugagan': 0, 'shoshilinch': 1, 'rejalashtiring': 2, 'yetarli': 3, 'harakatsiz': 4}
    rows.sort(key=lambda x: (order[x['status']], x['days_left'] if x['days_left'] is not None else 1e9, x['name']))
    to_buy = [r for r in rows if r['suggest_qty'] > 0]
    dead = [r for r in rows if r['status'] == 'harakatsiz']
    return {
        'days': days, 'cover_days': cover, 'rows': rows,
        'summary': {'to_buy': len(to_buy), 'to_buy_cost': _r(sum(r['suggest_cost'] for r in to_buy)),
                    'out_of_stock': sum(1 for r in rows if r['status'] == 'tugagan'),
                    'urgent': sum(1 for r in rows if r['status'] == 'shoshilinch'),
                    'dead_count': len(dead), 'dead_value': _r(sum(r['stock_value'] for r in dead)),
                    'stock_value': _r(sum(r['stock_value'] for r in rows))},
        'method': f'Oxirgi {days} kunlik sof sotuv (qaytarishlarsiz) asosida {cover} kunlik zaxira + minimal qoldiq.',
    }


# ---------------------------------------------------------------- 4. cash movements

def cash_movement_totals(db, shift_id):
    row = db.execute("""SELECT COALESCE(SUM(CASE WHEN kind='in' THEN amount ELSE 0 END),0) AS cash_in,
        COALESCE(SUM(CASE WHEN kind='out' THEN amount ELSE 0 END),0) AS cash_out
        FROM mezon_cash_movements WHERE shift_id=?""", (shift_id,)).fetchone()
    return round(float(row['cash_in'] or 0), 2), round(float(row['cash_out'] or 0), 2)


# ---------------------------------------------------------------- routes

def install(app):
    from server import (connection, allrows, onerow, uid, now, http, audit, get_user,
                        store_from, require_feature, open_shift_for, shift_money, money, LOCAL_TZ)

    with connection() as db:
        db.executescript(SCHEMA)

    def today():
        return datetime.now(LOCAL_TZ).date()

    @app.get('/api/v17/reports/summary')
    def pro_report(request: Request, start: Optional[str] = None, end: Optional[str] = None,
                   user=Depends(get_user)):
        s, e = parse_period(start, end, today(), http)
        with connection() as db:
            shop = store_from(request, user, db, ['owner', 'manager'])
            require_feature(db, shop, 'analytics')
            out = build_report(db, allrows, shop['id'], s, e, LOCAL_TZ)
            out['store_name'] = shop['name']
            return out

    @app.get('/api/v17/debts/aging')
    def pro_debt_aging(request: Request, user=Depends(get_user)):
        with connection() as db:
            shop = store_from(request, user, db, ['owner', 'manager', 'seller'])
            require_feature(db, shop, 'debts')
            return build_debt_aging(db, allrows, shop['id'], today(), LOCAL_TZ)

    @app.put('/api/v17/debts/{customer_id}/promise')
    def pro_set_promise(customer_id: str, payload: PromiseIn, request: Request, user=Depends(get_user)):
        t = today()
        if payload.promise_date < t:
            http(422, 'Va’da sanasi bugundan oldin bo‘lishi mumkin emas')
        if (payload.promise_date - t).days > PROMISE_MAX_DAYS:
            http(422, 'Va’da sanasi juda uzoq')
        amount = money(payload.amount)
        with connection(write=True) as db:
            shop = store_from(request, user, db, ['owner', 'manager', 'seller'])
            require_feature(db, shop, 'debts')
            if not onerow(db, 'SELECT id FROM customers WHERE id=? AND store_id=?', (customer_id, shop['id'])):
                http(404, 'Mijoz topilmadi')
            db.execute("""INSERT INTO mezon_debt_promises(store_id,customer_id,promise_date,amount,note,updated_by,updated_at)
                VALUES(?,?,?,?,?,?,?) ON CONFLICT(store_id,customer_id) DO UPDATE SET
                promise_date=excluded.promise_date,amount=excluded.amount,note=excluded.note,
                updated_by=excluded.updated_by,updated_at=excluded.updated_at""",
                (shop['id'], customer_id, payload.promise_date.isoformat(), amount,
                 payload.note.strip()[:300], user['id'], now()))
            audit(db, shop['id'], user, 'DEBT_PROMISE_SET',
                  {'customer': customer_id, 'date': payload.promise_date.isoformat(), 'amount': amount})
        return {'ok': True}

    @app.delete('/api/v17/debts/{customer_id}/promise')
    def pro_clear_promise(customer_id: str, request: Request, user=Depends(get_user)):
        with connection(write=True) as db:
            shop = store_from(request, user, db, ['owner', 'manager', 'seller'])
            require_feature(db, shop, 'debts')
            db.execute('DELETE FROM mezon_debt_promises WHERE store_id=? AND customer_id=?', (shop['id'], customer_id))
            audit(db, shop['id'], user, 'DEBT_PROMISE_CLEARED', {'customer': customer_id})
        return {'ok': True}

    @app.get('/api/v17/inventory/reorder')
    def pro_reorder(request: Request, days: int = 30, cover: int = 14, user=Depends(get_user)):
        if not 7 <= days <= 180:
            http(422, 'Tahlil davri 7–180 kun bo‘lishi kerak')
        if not 1 <= cover <= 120:
            http(422, 'Zaxira muddati 1–120 kun bo‘lishi kerak')
        with connection() as db:
            shop = store_from(request, user, db, ['owner', 'manager', 'warehouse'])
            return build_reorder(db, allrows, shop['id'], days, cover, datetime.now(timezone.utc))

    @app.get('/api/v17/shifts/cash')
    def pro_shift_cash(request: Request, user=Depends(get_user)):
        with connection() as db:
            shop = store_from(request, user, db, ['owner', 'manager', 'seller'])
            shift = open_shift_for(db, shop['id'], user['id'])
            recent = allrows(db, """SELECT m.id,m.kind,m.amount,m.reason,m.created_at,m.shift_id,u.full_name AS user_name
                FROM mezon_cash_movements m LEFT JOIN users u ON u.id=m.user_id
                WHERE m.store_id=? ORDER BY m.created_at DESC LIMIT 100""", (shop['id'],))
            if user['role'] == 'seller':
                recent = [r for r in recent if shift and r['shift_id'] == shift['id']]
            return {'shift': ({'id': shift['id'], 'opened_at': shift['opened_at'],
                               'opening_cash': shift['opening_cash'], **shift_money(db, shift)} if shift else None),
                    'movements': recent}

    @app.post('/api/v17/shifts/cash')
    def pro_cash_move(payload: CashMovementIn, request: Request, user=Depends(get_user)):
        if payload.kind not in ('in', 'out'):
            http(422, 'Turi: kirim yoki chiqim bo‘lishi kerak')
        amount = money(payload.amount)
        if amount <= 0:
            http(422, 'Summa musbat bo‘lishi kerak')
        reason = payload.reason.strip()
        if len(reason) < 3:
            http(422, 'Sababni yozing')
        with connection(write=True) as db:
            shop = store_from(request, user, db, ['owner', 'manager', 'seller'])
            dup = onerow(db, 'SELECT id FROM mezon_cash_movements WHERE store_id=? AND client_id=?',
                         (shop['id'], payload.client_id))
            if dup:
                return {'ok': True, 'id': dup['id'], 'duplicate': True}
            shift = open_shift_for(db, shop['id'], user['id'])
            if not shift:
                http(409, 'Avval kassa smenasini oching')
            if payload.kind == 'out' and amount > shift_money(db, shift)['expected_live'] + 0.01:
                http(409, 'Kassada buncha naqd pul yo‘q')
            mid = uid()
            db.execute("""INSERT INTO mezon_cash_movements(id,store_id,shift_id,kind,amount,reason,user_id,client_id,created_at)
                VALUES(?,?,?,?,?,?,?,?,?)""",
                (mid, shop['id'], shift['id'], payload.kind, amount, reason[:200], user['id'], payload.client_id, now()))
            audit(db, shop['id'], user, 'CASH_IN' if payload.kind == 'in' else 'CASH_OUT',
                  {'id': mid, 'amount': amount, 'reason': reason[:120], 'shift': shift['id']})
            expected = shift_money(db, shift)['expected_live']
        return {'ok': True, 'id': mid, 'expected_cash': expected}
