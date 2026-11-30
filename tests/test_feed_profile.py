"""MEZON feed business profile regression tests; isolated SQLite only.

Run: python -m unittest tests.test_feed_profile
"""
import os
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


class FeedProfileTests(unittest.TestCase):
    def test_store_isolation_and_pricing(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            env=dict(os.environ)
            env.update(DONCHI_DB_ENGINE='sqlite', DONCHI_DATA_DIR=directory,
                       DONCHI_ALLOW_EPHEMERAL_SQLITE='1')
            script=textwrap.dedent(r'''
                from server import app, connection, uid, now, store_units
                from fastapi import HTTPException
                from starlette.requests import Request

                def route(path,method):
                    return next(r.endpoint for r in app.routes
                                if getattr(r,'path',None)==path and method in getattr(r,'methods',set()))
                def request():
                    return Request({'type':'http','method':'GET','path':'/','headers':[]})
                feed_id, metal_id, product_id=uid(),uid(),uid()
                with connection(write=True) as db:
                    for sid,name,kind in [(feed_id,'Yem', 'feed'),(metal_id,'Temir', 'metal')]:
                        db.execute('INSERT INTO stores(id,name,status,created_at) VALUES(?,?,?,?)',
                                   (sid,name,'active',now()))
                        db.execute('INSERT INTO store_unit_profiles VALUES(?,?)',(sid,kind))
                    db.execute('INSERT INTO products(id,store_id,name,sku,unit,price,cost,stock,created_at) VALUES(?,?,?,?,?,?,?,?,?)',
                               (product_id,feed_id,'Arpa un','A001','qop',180000,150000,50,now()))
                with connection() as db:
                    assert 'qop' in store_units(db,feed_id)
                    assert 'metr' in store_units(db,metal_id)
                owner={'id':'owner1','role':'owner','store_id':feed_id,'username':'test'}
                stranger={'id':'owner2','role':'owner','store_id':metal_id,'username':'test2'}
                catalog=route('/api/feed/catalog','GET')(request(),owner)
                assert len(catalog['items'])==1,catalog
                from feed_profile import FeedPriceIn, FeedQuoteIn
                update=route('/api/feed/products/{product_id}/pricing','PUT')
                update(product_id,FeedPriceIn(retail_price=180000,wholesale_price=165000,wholesale_min_qty=20),request(),owner)
                quote=route('/api/feed/quote','POST')
                retail=quote(FeedQuoteIn(product_id=product_id,quantity=5),request(),owner)
                wholesale=quote(FeedQuoteIn(product_id=product_id,quantity=25),request(),owner)
                assert retail['total']==900000,retail
                assert wholesale['total']==4125000,wholesale
                assert wholesale['mode']=='wholesale'
                try:
                    quote(FeedQuoteIn(product_id=product_id,quantity=25),request(),stranger)
                    assert False,'metal store must not access feed pricing'
                except HTTPException as exc: assert exc.status_code==403,exc
                with connection() as db:
                    assert db.execute('SELECT COUNT(*) FROM sales').fetchone()[0]==0
            ''')
            result=subprocess.run([sys.executable,'-c',script],cwd=ROOT,env=env,
                                  capture_output=True,text=True,timeout=45)
            self.assertEqual(result.returncode,0,result.stdout+'\n'+result.stderr)


if __name__=='__main__':
    unittest.main()
