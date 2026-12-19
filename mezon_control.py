"""Tenant-scoped audit, actionable alerts and daily recoverable catalog snapshots."""
import hashlib
import json
import logging
import threading
import time
import zlib
import base64
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from fastapi import Depends, Request, Query, Body
from fastapi.responses import Response

TZ = ZoneInfo('Asia/Tashkent')
LOG = logging.getLogger(__name__)
# Exclude passwords, credentials, tokens and cross-tenant/platform data.
TABLES = ('products','customers','sales','debt_payments','movements','expenses',
          'cash_shifts','sale_returns','branches','branch_stock','inventory_lots',
          'deliveries','supplier_companies','supplier_bills','supplier_payments',
          'company_purchase_lines','branch_transfers','mezon_sale_voids','audit',
          'mezon4_attendance','feed_price_rules','store_unit_profiles','product_categories',
          'company_purchase_returns','mezon_cash_movements','workforce_profiles','workforce_contacts','workforce_ledger_entries','workforce_exceptions')
RESTORE = {'products': ('name','category','min_stock'),
           'customers': ('name','phone','address')}
MAX_BYTES = 25 * 1024 * 1024

def install(app):
    from server import connection, allrows, onerow, now, uid, get_user, store_from, http, audit, DB_ENGINE

    with connection() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS mezon_control_backups(
          id TEXT PRIMARY KEY, store_id TEXT NOT NULL REFERENCES stores(id),
          day TEXT NOT NULL, kind TEXT NOT NULL, created_at TEXT NOT NULL,
          digest TEXT NOT NULL, size_bytes INTEGER NOT NULL, payload TEXT NOT NULL,
          UNIQUE(store_id,day,kind));
        CREATE INDEX IF NOT EXISTS mezon_control_backup_order ON mezon_control_backups(store_id,created_at);
        CREATE INDEX IF NOT EXISTS mezon_control_audit_order ON audit(store_id,created_at);
        """)

    @app.get('/api/control/audit')
    def audit_history(request: Request, q: str=Query('',max_length=100),
                      limit: int=Query(50,ge=1,le=100), offset: int=Query(0,ge=0),
                      user=Depends(get_user)):
        with connection() as db:
            sid=store_from(request,user,db,['owner'])['id']
            where='a.store_id=?'
            params=[sid]
            if q.strip():
                pattern='%'+q.strip().lower().replace('!','!!').replace('%','!%').replace('_','!_')+'%'
                where+=" AND (LOWER(a.username) LIKE ? ESCAPE '!' OR LOWER(a.action) LIKE ? ESCAPE '!' OR LOWER(a.details) LIKE ? ESCAPE '!' OR LOWER(COALESCE(u.full_name,'')) LIKE ? ESCAPE '!')"
                params.extend([pattern]*4)
            source=' FROM audit a LEFT JOIN users u ON u.id=a.user_id AND u.store_id=a.store_id WHERE '+where
            total=onerow(db,'SELECT COUNT(*) AS n'+source,tuple(params))['n']
            items=allrows(db,'SELECT a.id,a.username,a.action,a.details,a.created_at,u.full_name'+source+' ORDER BY a.created_at DESC,a.id DESC LIMIT ? OFFSET ?',tuple(params+[limit,offset]))
            return {'items':items,'total':total,'offset':offset,'limit':limit}

    @app.get('/api/control/alerts')
    def alerts(request: Request,user=Depends(get_user)):
        with connection() as db:
            sid=store_from(request,user,db,['owner','manager'])['id']
            day=datetime.now(TZ).date()
            rows=allrows(db,"SELECT id,name,stock,min_stock,unit FROM products WHERE store_id=? AND active=1 AND stock<=min_stock ORDER BY stock-min_stock,name LIMIT 40",(sid,))
            supplier=allrows(db,"SELECT id,supplier,due_on,amount-paid AS balance FROM supplier_bills WHERE store_id=? AND due_on IS NOT NULL AND due_on<>'' AND due_on<? AND amount-paid>0.01 ORDER BY due_on LIMIT 40",(sid,day.isoformat()))
            cutoff=(datetime.now(timezone.utc)-timedelta(days=7)).isoformat(timespec='seconds')
            shifts=allrows(db,"SELECT sh.id,sh.variance,sh.closed_at,u.full_name FROM cash_shifts sh JOIN users u ON u.id=sh.cashier_id WHERE sh.store_id=? AND sh.status='closed' AND ABS(sh.variance)>=0.01 AND sh.closed_at>=? ORDER BY sh.closed_at DESC LIMIT 40",(sid,cutoff))
            # FIFO-style aging: all repayments and return credits offset older debt first.
            aged_cut=(datetime.now(timezone.utc)-timedelta(days=30)).isoformat(timespec='seconds')
            aged=allrows(db,"""SELECT c.id,c.name,
              COALESCE((SELECT SUM(s.debt) FROM sales s WHERE s.store_id=c.store_id AND s.customer_id=c.id AND s.created_at<? AND NOT EXISTS (SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=s.id)),0)
              -COALESCE((SELECT SUM(p.amount) FROM debt_payments p WHERE p.store_id=c.store_id AND p.customer_id=c.id),0)
              -COALESCE((SELECT SUM(r.credit_reduction) FROM sale_returns r WHERE r.store_id=c.store_id AND r.customer_id=c.id AND NOT EXISTS (SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=r.sale_id)),0) AS balance
              FROM customers c WHERE c.store_id=? ORDER BY balance DESC LIMIT 40""",(aged_cut,sid))
            aged=[r for r in aged if r['balance']>0.01]
            return {'stock':rows,'supplier':supplier,'cash':shifts,'aged':aged,'as_of':now()}

    def snapshot(db,sid):
        data={'version':1,'store_id':sid,'created_at':now(),'tables':{}}
        for table in TABLES:
            data['tables'][table]=allrows(db,'SELECT * FROM '+table+' WHERE store_id=?',(sid,))
        data['tables']['sale_items']=allrows(db,'SELECT i.* FROM sale_items i JOIN sales s ON s.id=i.sale_id WHERE s.store_id=?',(sid,))
        data['tables']['return_items']=allrows(db,'SELECT i.* FROM return_items i JOIN sale_returns r ON r.id=i.return_id WHERE r.store_id=?',(sid,))
        data['tables']['users']=allrows(db,'SELECT id,store_id,username,full_name,role,active,created_at FROM users WHERE store_id=?',(sid,))
        data['tables']['stores']=allrows(db,'SELECT id,name,phone,address,plan,status,created_at FROM stores WHERE id=?',(sid,))
        raw=json.dumps(data,ensure_ascii=False,separators=(',',':'),default=str).encode()
        if len(raw)>MAX_BYTES: http(413,'Zaxira hajmi 25 MB dan oshdi. Tashqi zaxira kerak.')
        return raw

    def save(db,sid,kind):
        day=datetime.now(TZ).date().isoformat()
        if kind=='daily' and onerow(db,"SELECT id FROM mezon_control_backups WHERE store_id=? AND day=? AND kind='daily'",(sid,day)):
            return
        raw=snapshot(db,sid)
        key=uid()
        # Manual snapshots get distinct day keys; only one scheduled copy per day.
        db.execute('INSERT INTO mezon_control_backups(id,store_id,day,kind,created_at,digest,size_bytes,payload) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(store_id,day,kind) DO NOTHING',
                   (key,sid,day if kind=='daily' else day+'-'+key,kind,now(),hashlib.sha256(raw).hexdigest(),len(raw),base64.b64encode(zlib.compress(raw,6)).decode()))
        # Keep the latest seven daily copies and five manual/pre-restore copies.
        for k,n in [('daily',7),('manual',5),('before_restore',5)]:
            db.execute('DELETE FROM mezon_control_backups WHERE store_id=? AND kind=? AND id NOT IN (SELECT id FROM mezon_control_backups WHERE store_id=? AND kind=? ORDER BY created_at DESC,id DESC LIMIT ?)',(sid,k,sid,k,n))
        return key

    def read_copy(db,sid,bid):
        row=onerow(db,'SELECT * FROM mezon_control_backups WHERE store_id=? AND id=?',(sid,bid))
        if not row:http(404,'Zaxira topilmadi')
        try:
            raw=zlib.decompress(base64.b64decode(row['payload']))
            if len(raw)!=row['size_bytes'] or hashlib.sha256(raw).hexdigest()!=row['digest']:raise ValueError()
            doc=json.loads(raw)
            if doc['store_id']!=sid or doc['version']!=1:raise ValueError()
        except (ValueError,KeyError,zlib.error):http(409,'Zaxira nazorat summasi noto‘g‘ri')
        return raw,doc

    @app.get('/api/control/backups')
    def backups(request:Request,user=Depends(get_user)):
        with connection() as db:
            sid=store_from(request,user,db,['owner'])['id']
            return {'items':allrows(db,'SELECT id,kind,created_at,digest,size_bytes FROM mezon_control_backups WHERE store_id=? ORDER BY created_at DESC,id DESC',(sid,)),
                    'daily_retention':7,'storage':'same_database','restore_scope':list(RESTORE)}

    @app.post('/api/control/backups')
    def create(request:Request,user=Depends(get_user)):
        with connection(write=True) as db:
            if DB_ENGINE=='postgres':db.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
            sid=store_from(request,user,db,['owner'])['id']
            bid=save(db,sid,'manual')
            audit(db,sid,user,'BACKUP_CREATED',{'id':bid})
            return {'id':bid}

    @app.get('/api/control/backups/{bid}/download')
    def download(bid:str,request:Request,user=Depends(get_user)):
        with connection() as db:
            sid=store_from(request,user,db,['owner'])['id']
            raw,_=read_copy(db,sid,bid)
            return Response(raw,media_type='application/json',headers={'Cache-Control':'no-store','Content-Disposition':'attachment; filename="MEZON-'+bid+'.json"'})

    def changes(db,sid,doc):
        result=[]
        for table,fields in RESTORE.items():
            for old in sorted(doc['tables'][table],key=lambda x:x['id']):
                current=onerow(db,'SELECT '+','.join(fields)+' FROM '+table+' WHERE store_id=? AND id=?',(sid,old['id']))
                if not current:continue
                delta={k:old[k] for k in fields if old[k]!=current[k]}
                if delta:result.append((table,old['id'],delta,current))
        return result

    @app.get('/api/control/backups/{bid}/preview')
    def preview(bid:str,request:Request,user=Depends(get_user)):
        with connection() as db:
            sid=store_from(request,user,db,['owner'])['id']
            _,doc=read_copy(db,sid,bid)
            diff=changes(db,sid,doc)
            return {'products':sum(x[0]=='products' for x in diff),'customers':sum(x[0]=='customers' for x in diff),
                    'version':hashlib.sha256(json.dumps(diff,sort_keys=True,default=str).encode()).hexdigest()}

    @app.post('/api/control/backups/{bid}/restore')
    def restore(bid:str,request:Request,payload:dict=Body(...),user=Depends(get_user)):
        if payload.get('confirm')!='TIKLASH':http(422,'Tasdiq kerak')
        with connection(write=True) as db:
            if DB_ENGINE=='postgres':db.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
            sid=store_from(request,user,db,['owner'])['id']
            _,doc=read_copy(db,sid,bid)
            diff=changes(db,sid,doc)
            if payload.get('version')!=hashlib.sha256(json.dumps(diff,sort_keys=True,default=str).encode()).hexdigest():http(409,'Ma’lumot o‘zgardi. Qayta tekshiring.')
            if not diff:return {'updated':0}
            save(db,sid,'before_restore')
            for table,key,delta,_ in diff:
                db.execute('UPDATE '+table+' SET '+','.join(k+'=?' for k in delta)+' WHERE store_id=? AND id=?',tuple(delta.values())+(sid,key))
            audit(db,sid,user,'BACKUP_CATALOG_RESTORE',{'backup_id':bid,'updated':len(diff)})
            return {'updated':len(diff)}

    def tick():
        while True:
            try:
                with connection() as db:
                    stores=allrows(db,"SELECT id FROM stores WHERE status='active'")
                for store in stores:
                    try:
                        with connection(write=True) as db:
                            if DB_ENGINE=='postgres':db.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
                            save(db,store['id'],'daily')
                    except Exception:LOG.exception('Tenant backup failed')
            except Exception:LOG.exception('Backup scheduler failed')
            time.sleep(1800)

    threading.Thread(target=tick,name='mezon-control-backup',daemon=True).start()
