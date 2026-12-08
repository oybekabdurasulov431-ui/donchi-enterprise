"""MEZON qandolat sexi addon: old POS/stock/debts remain fully operational.
All entries are tenant scoped and audited. No sale or money is silently posted by this journal.
"""
from fastapi import Depends, Request
from pydantic import BaseModel, Field
from typing import Literal

class BakeryEntry(BaseModel):
    kind:Literal['production','delivery','return','tray_out','tray_in','work_pay']
    product_id:str|None=None
    customer_id:str|None=None
    quantity:float=Field(gt=0,le=10000000)
    unit:str=Field(default='dona',max_length=20)
    note:str=Field(default='',max_length=240)
    amount:float=Field(default=0,ge=0,le=1000000000000)

def install(app):
    from server import connection,onerow,allrows,get_user,store_from,http,uid,now,audit
    with connection() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS mezon_bakery_journal(
          id TEXT PRIMARY KEY,
          store_id TEXT NOT NULL REFERENCES stores(id),
          kind TEXT NOT NULL,
          product_id TEXT REFERENCES products(id),
          customer_id TEXT REFERENCES customers(id),
          quantity REAL NOT NULL,
          unit TEXT NOT NULL,
          amount REAL NOT NULL DEFAULT 0,
          note TEXT NOT NULL DEFAULT '',
          created_by TEXT NOT NULL REFERENCES users(id),
          created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS mezon_bakery_journal_store
          ON mezon_bakery_journal(store_id,created_at);
        """)
    def bakery_shop(request,user,db,roles):
        shop=store_from(request,user,db,roles)
        typ=onerow(db,'SELECT store_type FROM store_unit_profiles WHERE store_id=?',(shop['id'],))
        if not typ or typ['store_type']!='confectionery':
            http(403,'Qandolat bo‘limi faqat pishiriq sexi uchun')
        return shop
    @app.get('/api/v16/bakery/summary')
    def summary(request:Request,user=Depends(get_user)):
        with connection() as db:
            sid=bakery_shop(request,user,db,['owner','manager','seller','warehouse'])['id']
            entries=allrows(db,"""SELECT j.id,j.kind,j.quantity,j.unit,j.amount,j.note,j.created_at,
                  p.name AS product_name,c.name AS customer_name,u.full_name AS user_name
                  FROM mezon_bakery_journal j
                  LEFT JOIN products p ON p.id=j.product_id
                  LEFT JOIN customers c ON c.id=j.customer_id
                  LEFT JOIN users u ON u.id=j.created_by
                  WHERE j.store_id=? ORDER BY j.created_at DESC,j.id DESC LIMIT 100""",(sid,))
            products=allrows(db,"SELECT id,name,unit,stock,price FROM products WHERE store_id=? AND active=1 ORDER BY name",(sid,))
            customers=allrows(db,"SELECT id,name FROM customers WHERE store_id=? ORDER BY name",(sid,))
            totals={k:round(sum(e['quantity'] for e in entries if e['kind']==k),3) for k in
                ('production','delivery','return','tray_out','tray_in','work_pay')}
            # Journal totals are not inventory/sales/financial balances.
            return {'items':entries,'products':products,'customers':customers,'recent_entry_totals':totals,
               'tray_net_recent':round(totals['tray_out']-totals['tray_in'],3),
               'note':'Bu qayd daftari POS, kassa, ombor va qarz balansini o‘zgartirmaydi. Rasmiy savdo va kirimni asosiy bo‘limlarda bajaring.'}

    @app.post('/api/v16/bakery/journal',status_code=201)
    def add_entry(payload:BakeryEntry,request:Request,user=Depends(get_user)):
        import math
        if not math.isfinite(payload.quantity) or not math.isfinite(payload.amount):
            http(422,'Miqdor yoki summa noto‘g‘ri')
        if not payload.unit.strip():http(422,'O‘lchov birligi shart')
        with connection(write=True) as db:
            sid=bakery_shop(request,user,db,['owner','manager','seller','warehouse'])['id']
            if payload.product_id and not onerow(db,'SELECT id FROM products WHERE id=? AND store_id=?',(payload.product_id,sid)):
                http(404,'Mahsulot topilmadi')
            if payload.customer_id and not onerow(db,'SELECT id FROM customers WHERE id=? AND store_id=?',(payload.customer_id,sid)):
                http(404,'Do‘kon/mijoz topilmadi')
            if payload.kind in ('delivery','return','tray_out','tray_in') and not payload.customer_id:
                http(422,'Do‘kon yoki mijozni tanlang')
            eid=uid()
            db.execute("""INSERT INTO mezon_bakery_journal
                  (id,store_id,kind,product_id,customer_id,quantity,unit,amount,note,created_by,created_at)
                  VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                  (eid,sid,payload.kind,payload.product_id,payload.customer_id,payload.quantity,
                   payload.unit.strip(),payload.amount,payload.note.strip(),user['id'],now()))
            audit(db,sid,user,'BAKERY_JOURNAL_ADDED',{'entry_id':eid,'kind':payload.kind,'quantity':payload.quantity})
            return {'ok':True,'id':eid}
