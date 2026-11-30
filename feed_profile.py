"""MEZON Feed Store profile: additive PostgreSQL/SQLite-safe pricing and catalog API.

The profile does not change existing receipts or customer financial records.
All queries are limited to the authenticated store. Wholesale prices are
suggestions, not an automatic permission to override payment totals.
"""
import math
from pydantic import BaseModel, Field
from fastapi import Request, Depends


class FeedPriceIn(BaseModel):
    retail_price: float = Field(ge=0, le=1e12)
    wholesale_price: float = Field(ge=0, le=1e12)
    wholesale_min_qty: float = Field(gt=0, le=1e7)


class FeedQuoteIn(BaseModel):
    product_id: str
    quantity: float = Field(gt=0, le=1e7)
    mode: str = "auto"


def install(app):
    from server import connection, onerow, allrows, store_from, get_user, http, now, audit

    with connection() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS feed_price_rules(
                store_id TEXT NOT NULL REFERENCES stores(id),
                product_id TEXT NOT NULL REFERENCES products(id),
                retail_price REAL NOT NULL,
                wholesale_price REAL NOT NULL,
                wholesale_min_qty REAL NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY(store_id,product_id)
            );
            CREATE INDEX IF NOT EXISTS feed_price_rules_store ON feed_price_rules(store_id);
        """)

    def feed_store(db, request, user, allowed):
        shop=store_from(request,user,db,allowed)
        profile=onerow(db,'SELECT store_type FROM store_unit_profiles WHERE store_id=?',(shop['id'],))
        if not profile or profile['store_type']!='feed':
            http(403,'Bu amal faqat Yem va ozuqa do‘koni uchun')
        return shop

    @app.get('/api/feed/catalog')
    def feed_catalog(request:Request,user=Depends(get_user)):
        with connection() as db:
            shop=feed_store(db,request,user,['owner','manager','seller','warehouse'])
            items=allrows(db,'''SELECT p.id,p.name,p.sku,p.unit,p.category,p.stock,p.price,
                r.retail_price,r.wholesale_price,r.wholesale_min_qty
                FROM products p LEFT JOIN feed_price_rules r
                ON r.product_id=p.id AND r.store_id=p.store_id
                WHERE p.store_id=? AND p.active=1 ORDER BY p.name''',(shop['id'],))
            for p in items:
                if p['retail_price'] is None: p['retail_price']=p['price']
                if p['wholesale_price'] is None: p['wholesale_price']=p['price']
                if p['wholesale_min_qty'] is None: p['wholesale_min_qty']=10
            return {'items':items,'store_id':shop['id'],'store_type':'feed'}

    @app.put('/api/feed/products/{product_id}/pricing')
    def set_feed_prices(product_id:str,payload:FeedPriceIn,request:Request,user=Depends(get_user)):
        for value in (payload.retail_price,payload.wholesale_price,payload.wholesale_min_qty):
            if not math.isfinite(value):http(422,'Narx yoki miqdor noto‘g‘ri')
        with connection(write=True) as db:
            shop=feed_store(db,request,user,['owner','manager'])
            product=onerow(db,'SELECT id FROM products WHERE id=? AND store_id=? AND active=1',
                           (product_id,shop['id']))
            if not product:http(404,'Mahsulot topilmadi')
            db.execute('''INSERT INTO feed_price_rules
              (store_id,product_id,retail_price,wholesale_price,wholesale_min_qty,updated_at)
              VALUES(?,?,?,?,?,?)
              ON CONFLICT(store_id,product_id) DO UPDATE SET
              retail_price=excluded.retail_price,
              wholesale_price=excluded.wholesale_price,
              wholesale_min_qty=excluded.wholesale_min_qty,
              updated_at=excluded.updated_at''',
              (shop['id'],product_id,payload.retail_price,payload.wholesale_price,
               payload.wholesale_min_qty,now()))
            audit(db,shop['id'],user,'FEED_PRICE_UPDATED',
                  {'product_id':product_id,'retail':payload.retail_price,
                   'wholesale':payload.wholesale_price,'min_qty':payload.wholesale_min_qty})
        return {'ok':True,'product_id':product_id}

    @app.post('/api/feed/quote')
    def feed_quote(payload:FeedQuoteIn,request:Request,user=Depends(get_user)):
        if not math.isfinite(payload.quantity):http(422,'Miqdor noto‘g‘ri')
        if payload.mode not in ('auto','retail','wholesale'):
            http(422,'Narx rejimi noto‘g‘ri')
        with connection() as db:
            shop=feed_store(db,request,user,['owner','manager','seller'])
            p=onerow(db,'''SELECT p.id,p.name,p.unit,p.stock,p.price,
                r.retail_price,r.wholesale_price,r.wholesale_min_qty
                FROM products p LEFT JOIN feed_price_rules r
                  ON r.store_id=p.store_id AND r.product_id=p.id
                WHERE p.store_id=? AND p.id=? AND p.active=1''',(shop['id'],payload.product_id))
            if not p:http(404,'Mahsulot topilmadi')
            retail=float(p['retail_price'] if p['retail_price'] is not None else p['price'])
            wholesale=float(p['wholesale_price'] if p['wholesale_price'] is not None else retail)
            minimum=float(p['wholesale_min_qty'] if p['wholesale_min_qty'] is not None else 10)
            qualified=payload.quantity>=minimum
            if payload.mode=='wholesale' and not qualified:
                http(422,'Optom uchun minimal miqdor yetarli emas')
            selected='wholesale' if (payload.mode=='wholesale' or
                         (payload.mode=='auto' and qualified)) else 'retail'
            price=wholesale if selected=='wholesale' else retail
            return {'product_id':p['id'],'product_name':p['name'],'unit':p['unit'],
                    'quantity':payload.quantity,'mode':selected,'unit_price':price,
                    'total':round(price*payload.quantity,2),'wholesale_min_qty':minimum,
                    'stock':p['stock']}
