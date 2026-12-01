"""MEZON 4.0 enterprise controls: safe whole-receipt reversal and read-only controls.

No existing table is dropped or re-written during module initialization.
A void is one atomic, auditable full sale return. Existing partial returns and
already-settled customer debt require manual reconciliation instead of guessing.
"""
import os
from pydantic import BaseModel, Field
from fastapi import Request, Depends


class VoidRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=240)


def install(app):
    from server import (connection, allrows, onerow, uid, now, http, audit,
                        get_user, store_from, open_shift_for, shift_money,
                        adjust_branch, branch_for, require_feature)

    with connection(write=True) as db:
        db.executescript("""
          CREATE TABLE IF NOT EXISTS mezon_sale_voids (
            sale_id TEXT PRIMARY KEY REFERENCES sales(id),
            store_id TEXT NOT NULL REFERENCES stores(id),
            return_id TEXT NOT NULL UNIQUE REFERENCES sale_returns(id),
            reason TEXT NOT NULL,
            user_id TEXT NOT NULL REFERENCES users(id),
            created_at TEXT NOT NULL
          );
          CREATE INDEX IF NOT EXISTS mezon_sale_voids_store_date
            ON mezon_sale_voids(store_id,created_at);
        """)

    @app.post('/api/v10/sales/{sale_id}/void')
    def void_receipt(sale_id: str, payload: VoidRequest,
                     request: Request, user=Depends(get_user)):
        reason=payload.reason.strip()
        if len(reason)<5:http(422,'Bekor qilish sababini kamida 5 belgi bilan yozing')
        with connection(write=True) as db:
            shop=store_from(request,user,db,['owner','manager'])
            require_feature(db,shop,'returns')
            sid=shop['id']
            sale=onerow(db,'SELECT * FROM sales WHERE id=? AND store_id=?',(sale_id,sid))
            if not sale:http(404,'Chek ushbu do‘konda topilmadi')
            if onerow(db,'SELECT sale_id FROM mezon_sale_voids WHERE sale_id=? AND store_id=?',(sale_id,sid)):
                http(409,'Bu chek oldin bekor qilingan')
            if onerow(db,'SELECT id FROM sale_returns WHERE sale_id=? AND store_id=? LIMIT 1',(sale_id,sid)):
                http(409,'Qisman qaytarilgan chekni avtomatik bekor qilib bo‘lmaydi')
            if sale['customer_id'] and sale['debt']>0:
                # Legacy debt payments are customer-level, not tied to individual
                # receipts. Never silently reverse money already paid toward debt.
                payments=onerow(db,'SELECT COUNT(*) AS n FROM debt_payments WHERE store_id=? AND customer_id=?',
                                (sid,sale['customer_id']))
                if payments['n']:
                    http(409,'Bu mijozda qarz to‘lovlari bor. Hisobni qo‘lda solishtirib bekor qiling')
            shift=open_shift_for(db,sid,user['id'])
            if not shift:http(409,'Avval o‘z kassa smenangizni oching')
            # Cash refund uses the current shift and original cash tender. Card
            # refund is recorded, but the actual bank refund requires processing.
            cash=float(sale['cash_paid'] or 0)
            card=float(sale['card_paid'] or 0)
            debt=float(sale['debt'] or 0)
            if cash>shift_money(db,shift)['expected_live']+.01:
                http(409,'Kassada chek pulini qaytarish uchun yetarli naqd yo‘q')
            lines=allrows(db,'SELECT * FROM sale_items WHERE sale_id=?',(sale_id,))
            if not lines:http(409,'Chekning mahsulotlari topilmadi')
            total=round(cash+card+debt,2)
            if abs(total-float(sale['subtotal']))>.02:
                http(409,'Chek to‘lovlari jami bilan mos emas. Qo‘lda tekshiring')
            rid=uid()
            db.execute("""INSERT INTO sale_returns
                (id,store_id,sale_id,customer_id,client_id,credit_reduction,
                 refund_cash,refund_card,total,shift_id,processed_by,created_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (rid,sid,sale_id,sale['customer_id'],'mezon-void-'+sale_id,
                 debt,cash,card,total,shift['id'],user['id'],now()))
            branch_id=sale['branch_id'] or branch_for(db,sid,request)['id']
            for line in lines:
                qty=float(line['qty'])
                adjust_branch(db,sid,branch_id,line['product_id'],qty)
                db.execute('UPDATE products SET stock=stock+? WHERE id=? AND store_id=?',
                           (qty,line['product_id'],sid))
                db.execute('INSERT INTO return_items VALUES(?,?,?,?,?,?)',
                           (uid(),rid,line['id'],qty,line['price'],line['cost']))
                db.execute("""INSERT INTO movements
                   (id,store_id,product_id,delta,reason,note,created_at,user_id,branch_id)
                   VALUES(?,?,?,?,?,?,?,?,?)""",
                   (uid(),sid,line['product_id'],qty,'bekor_qilingan_chek',
                    'Chek #'+sale_id[:8],now(),user['id'],branch_id))
            db.execute("""INSERT INTO mezon_sale_voids
                (sale_id,store_id,return_id,reason,user_id,created_at)
                VALUES(?,?,?,?,?,?)""",(sale_id,sid,rid,reason,user['id'],now()))
            audit(db,sid,user,'SALE_VOID',{'sale_id':sale_id,'return_id':rid,
                  'reason':reason,'cash_refund':cash,'card_refund':card,'debt_reversed':debt})
            return {'ok':True,'sale_id':sale_id,'return_id':rid,
                    'refund_cash':cash,'refund_card':card,'debt_reversed':debt,
                    'card_refund_requires_bank_action':card>0}

    @app.get('/api/v10/audit')
    def audit_center(request: Request, user=Depends(get_user),
                     limit:int=100,offset:int=0):
        if limit<1 or limit>200 or offset<0:http(422,'Sahifalash noto‘g‘ri')
        with connection() as db:
            shop=store_from(request,user,db,['owner','manager'])
            rows=allrows(db,'''SELECT id,username,action,details,created_at
                FROM audit WHERE store_id=? ORDER BY created_at DESC,id DESC
                LIMIT ? OFFSET ?''',(shop['id'],limit,offset))
            count=onerow(db,'SELECT COUNT(*) AS n FROM audit WHERE store_id=?',(shop['id'],))['n']
            return {'items':rows,'total':count,'limit':limit,'offset':offset}

    @app.get('/api/v10/products/{product_id}/overview')
    def product_overview(product_id:str,request:Request,user=Depends(get_user)):
        with connection() as db:
            shop=store_from(request,user,db,['owner','manager','warehouse'])
            p=onerow(db,'SELECT * FROM products WHERE id=? AND store_id=?',(product_id,shop['id']))
            if not p:http(404,'Mahsulot topilmadi')
            rows=allrows(db,'''SELECT s.id AS sale_id,s.created_at,si.qty,si.price
                FROM sale_items si JOIN sales s ON s.id=si.sale_id
                WHERE s.store_id=? AND si.product_id=?
                AND NOT EXISTS(SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=s.id)
                ORDER BY s.created_at DESC LIMIT 50''',(shop['id'],product_id))
            stock=allrows(db,'''SELECT b.name,bs.qty FROM branch_stock bs JOIN branches b ON b.id=bs.branch_id
                WHERE bs.store_id=? AND bs.product_id=? ORDER BY b.name''',(shop['id'],product_id))
            return {'product':p,'sales':rows,'branches':stock}

    @app.get('/api/v10/ai/summary')
    def grounded_assistant(request:Request,user=Depends(get_user)):
        # Deterministic answer cards, not an external LLM; no prompts or secrets stored.
        from server import summarize
        with connection() as db:
            shop=store_from(request,user,db,['owner','manager'])
            data=summarize(db,shop)
            low=[p['name'] for p in data['products'] if p['stock']<=p['min_stock']]
            debt=sorted((x for x in data['balances'] if x['balance']>0),
                        key=lambda r:r['balance'],reverse=True)
            answers={
              'today':{'title':'Bugungi savdo','amount':data['stats']['today']},
              'customer_debt':{'title':'Jami nasiya','amount':data['stats']['debt']},
              'stock_alerts':{'title':'Kam qolgan mahsulotlar','count':len(low),'examples':low[:8]},
              'largest_debt':{'title':'Eng katta qarzdor',
                              'name':debt[0]['name'] if debt else None,
                              'amount':debt[0]['balance'] if debt else 0},
            }
            return {'mode':'verified_db_summary','store_id':shop['id'],'answers':answers}

    @app.get('/api/v10/backup/health')
    def backup_health(request:Request,user=Depends(get_user)):
        with connection() as db:
            shop=store_from(request,user,db,['owner'])
            tables={}
            for name in ('stores','products','customers','sales','audit','mezon_sale_voids'):
                if name=='stores':
                    count=onerow(db,'SELECT COUNT(*) AS n FROM stores WHERE id=?',(shop['id'],))['n']
                else:
                    count=onerow(db,'SELECT COUNT(*) AS n FROM '+name+' WHERE store_id=?',(shop['id'],))['n']
                tables[name]=count
            return {'database_engine':os.environ.get('DONCHI_DB_ENGINE','sqlite'),
                    'store_id':shop['id'],'record_counts':tables,
                    'backup_verified':False,
                    'message':'Bu tekshiruv zaxira nusxasi yaratilganini yoki tiklanishini tasdiqlamaydi'}
