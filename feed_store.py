"""MEZON feed-store profile: tenant-scoped wholesale tiers and operational overview.

Uses the existing PostgreSQL/SQLite connection adapter. Never seeds products or
changes historic sales. Existing POS accepts manually entered sell prices.
"""
from fastapi import Depends, Request
from pydantic import BaseModel, Field


class WholesaleRule(BaseModel):
    min_qty: float = Field(gt=0, le=1000000)
    wholesale_price: float = Field(gt=0, le=1e12)


def install(app):
    from server import connection, onerow, allrows, store_from, get_user, http, audit, now

    # Additive schema: safe on existing PostgreSQL databases and during redeploy.
    with connection(write=True) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS mezon_feed_wholesale (
            store_id TEXT NOT NULL REFERENCES stores(id),
            product_id TEXT NOT NULL REFERENCES products(id),
            min_qty REAL NOT NULL,
            wholesale_price REAL NOT NULL,
            updated_at TEXT NOT NULL,
            PRIMARY KEY(store_id, product_id)
        )""")

    def feed_store(db, request, user, allowed):
        store = store_from(request, user, db, allowed)
        profile = onerow(db, 'SELECT store_type FROM store_unit_profiles WHERE store_id=?', (store['id'],))
        # Legacy stores without profile were historically feed stores.
        if profile and profile['store_type'] != 'feed':
            http(403, 'Yem moduli faqat Yem va ozuqa do‘konida ishlaydi')
        return store

    @app.get('/api/v9/feed/overview')
    def overview(request: Request, user=Depends(get_user)):
        with connection() as db:
            store = feed_store(db, request, user, ['owner', 'manager', 'seller', 'warehouse'])
            sid = store['id']
            prices = allrows(db, """SELECT w.product_id,w.min_qty,w.wholesale_price,w.updated_at,
                p.name,p.unit,p.stock,p.price FROM mezon_feed_wholesale w
                JOIN products p ON p.id=w.product_id AND p.store_id=w.store_id
                WHERE w.store_id=? AND p.active=1 ORDER BY p.name""", (sid,))
            products = allrows(db, """SELECT id,name,unit,stock,min_stock,price FROM products
                WHERE store_id=? AND active=1 ORDER BY name""", (sid,))
            lots = onerow(db, """SELECT COUNT(*) AS n FROM inventory_lots
                WHERE store_id=? AND quantity_remaining>0""", (sid,))
            shipments = onerow(db, """SELECT COUNT(*) AS n FROM deliveries
                WHERE store_id=? AND status IN ('new','assigned','transit')""", (sid,))
            return {
                'store_type': 'feed',
                'units': ['qop','kg','tonna','dona','litr'],
                'wholesale_rules': prices,
                'products': products,
                'active_lots': lots['n'],
                'pending_deliveries': shipments['n'],
                'low_stock': sum(float(p['stock'])<=float(p['min_stock']) for p in products),
            }

    @app.put('/api/v9/feed/wholesale/{product_id}')
    def set_wholesale(product_id: str, payload: WholesaleRule, request: Request,
                      user=Depends(get_user)):
        with connection(write=True) as db:
            store = feed_store(db, request, user, ['owner', 'manager'])
            product = onerow(db, """SELECT id FROM products
                WHERE id=? AND store_id=? AND active=1""", (product_id, store['id']))
            if not product:
                http(404, 'Mahsulot ushbu do‘konda topilmadi')
            db.execute("""INSERT INTO mezon_feed_wholesale
                (store_id,product_id,min_qty,wholesale_price,updated_at)
                VALUES(?,?,?,?,?)
                ON CONFLICT(store_id,product_id) DO UPDATE SET
                min_qty=excluded.min_qty,
                wholesale_price=excluded.wholesale_price,
                updated_at=excluded.updated_at""",
                (store['id'],product_id,payload.min_qty,payload.wholesale_price,now()))
            audit(db,store['id'],user,'FEED_WHOLESALE_UPDATED',
                  {'product_id':product_id,'min_qty':payload.min_qty})
        return {'ok': True}

    @app.delete('/api/v9/feed/wholesale/{product_id}')
    def remove_wholesale(product_id: str, request: Request,
                         user=Depends(get_user)):
        with connection(write=True) as db:
            store=feed_store(db,request,user,['owner','manager'])
            db.execute('DELETE FROM mezon_feed_wholesale WHERE store_id=? AND product_id=?',
                       (store['id'],product_id))
            audit(db,store['id'],user,'FEED_WHOLESALE_REMOVED',{'product_id':product_id})
        return {'ok':True}
