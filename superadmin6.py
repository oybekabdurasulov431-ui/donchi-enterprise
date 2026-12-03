"""MEZON Super Admin 6.0 — isolated SaaS control-plane endpoints.

Billing records are manual receipts (not payment gateway charges).
Support Mode is audited, time-limited read-only inspection, not impersonation.
Never returns credential hashes, customer PII or cross-tenant order rows.
"""
from datetime import datetime, timezone
import os
from fastapi import Request, Depends
from pydantic import BaseModel, Field

class ReceiptIn(BaseModel):
    store_id:str
    amount:float=Field(gt=0,le=1e12)
    method:str
    reference:str=Field(min_length=3,max_length=100)
    note:str=Field(default='',max_length=240)
    paid_on:str=Field(min_length=10,max_length=10)

class SupportIn(BaseModel):
    store_id:str
    subject:str=Field(min_length=3,max_length=150)
    description:str=Field(min_length=3,max_length=1000)

class TicketUpdate(BaseModel):
    status:str
    note:str=Field(default='',max_length=400)

class SupportAccess(BaseModel):
    store_id:str
    reason:str=Field(min_length=12,max_length=250)
    minutes:int=Field(default=15,ge=1,le=30)

def install(app):
    from server import connection,allrows,onerow,uid,now,role,get_user,store_from,audit,http,DB_ENGINE
    from sector_profiles import SECTOR_DEFINITIONS,SECTOR_FEATURES,sector_config
    with connection() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS sa6_billing_receipts(
          id TEXT PRIMARY KEY,store_id TEXT NOT NULL REFERENCES stores(id),
          amount REAL NOT NULL,method TEXT NOT NULL,reference TEXT NOT NULL,
          paid_on TEXT NOT NULL,note TEXT NOT NULL DEFAULT '',
          created_by TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL,
          UNIQUE(store_id,reference)
        );
        CREATE TABLE IF NOT EXISTS sa6_support_tickets(
          id TEXT PRIMARY KEY,store_id TEXT NOT NULL REFERENCES stores(id),
          subject TEXT NOT NULL,description TEXT NOT NULL,
          status TEXT NOT NULL DEFAULT 'open',resolution TEXT NOT NULL DEFAULT '',
          opened_by TEXT NOT NULL REFERENCES users(id),
          created_at TEXT NOT NULL,updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS sa6_support_store ON sa6_support_tickets(store_id,status);
        CREATE TABLE IF NOT EXISTS sa6_notification_reads(
          user_id TEXT NOT NULL REFERENCES users(id),
          kind TEXT NOT NULL,
          ref_id TEXT NOT NULL,
          read_at TEXT NOT NULL,
          PRIMARY KEY(user_id,kind,ref_id)
        );
        CREATE INDEX IF NOT EXISTS sa6_notification_reads_user ON sa6_notification_reads(user_id);
        CREATE TABLE IF NOT EXISTS sa6_support_access(
          id TEXT PRIMARY KEY,store_id TEXT NOT NULL REFERENCES stores(id),
          admin_user_id TEXT NOT NULL REFERENCES users(id),
          reason TEXT NOT NULL,issued_at TEXT NOT NULL,
          expires_at TEXT NOT NULL
        );
        """)
    def admin(user):role(user,['superadmin'])
    def store_lookup(db,sid):
        store=onerow(db,'SELECT id,name,plan,status,created_at FROM stores WHERE id=?',(sid,))
        if not store:http(404,'Do‘kon topilmadi')
        return store

    # Real inbox sources: new demo applications and open support tickets.
    # Read state is durable and scoped to each superadmin user.
    def notification_source():
        return """FROM (
          SELECT 'demo' AS kind,id,name AS title,created_at
            FROM demo_inquiries WHERE status='new'
          UNION ALL
          SELECT 'support' AS kind,id,subject AS title,created_at
            FROM sa6_support_tickets WHERE status='open'
        ) n LEFT JOIN sa6_notification_reads r
          ON r.kind=n.kind AND r.ref_id=n.id AND r.user_id=?"""

    @app.get('/api/v14/superadmin/notifications')
    def admin_notifications(user=Depends(get_user)):
        admin(user)
        with connection() as db:
            source=notification_source()
            items=allrows(db,
              'SELECT n.kind,n.id,n.title,n.created_at,r.read_at '+source+
              ' ORDER BY n.created_at DESC,n.id DESC LIMIT 100',(user['id'],))
            row=onerow(db,'SELECT COUNT(*) AS n '+source+' WHERE r.read_at IS NULL',(user['id'],))
            return {'items':items,'unread':row['n'],'total_returned':len(items)}

    @app.post('/api/v14/superadmin/notifications/{kind}/{ref_id}/read')
    def read_admin_notification(kind:str,ref_id:str,user=Depends(get_user)):
        admin(user)
        tables={'demo':'demo_inquiries','support':'sa6_support_tickets'}
        if kind not in tables:http(404,'Xabarnoma turi topilmadi')
        with connection(write=True) as db:
            row=onerow(db,'SELECT id FROM '+tables[kind]+' WHERE id=?',(ref_id,))
            if not row:http(404,'Xabarnoma topilmadi')
            db.execute("""INSERT INTO sa6_notification_reads(user_id,kind,ref_id,read_at)
              VALUES(?,?,?,?) ON CONFLICT(user_id,kind,ref_id)
              DO UPDATE SET read_at=excluded.read_at""",
              (user['id'],kind,ref_id,now()))
            return {'ok':True}

    @app.post('/api/v14/superadmin/notifications/read-all')
    def read_all_admin_notifications(user=Depends(get_user)):
        admin(user)
        with connection(write=True) as db:
            source=notification_source()
            unread=allrows(db,'SELECT n.kind,n.id '+source+' WHERE r.read_at IS NULL',(user['id'],))
            marked_at=now()
            for notice in unread:
                db.execute("""INSERT INTO sa6_notification_reads(user_id,kind,ref_id,read_at)
                  VALUES(?,?,?,?) ON CONFLICT(user_id,kind,ref_id)
                  DO UPDATE SET read_at=excluded.read_at""",
                  (user['id'],notice['kind'],notice['id'],marked_at))
            return {'ok':True,'marked':len(unread)}

    @app.get('/api/v14/superadmin/activity')
    def admin_activity(user=Depends(get_user)):
        admin(user)
        with connection() as db:
            # Avoid returning sensitive or unbounded audit details across tenants.
            return {'items':allrows(db,
                'SELECT username,action,created_at FROM audit '
                'ORDER BY created_at DESC LIMIT 30')}

    @app.get('/api/v14/superadmin/overview')
    def overview(user=Depends(get_user)):
        admin(user)
        with connection() as db:
            stores=allrows(db,'''SELECT s.id,s.name,s.plan,s.status,s.created_at,
             (SELECT COUNT(*) FROM users u WHERE u.store_id=s.id) AS staff,
             (SELECT COUNT(*) FROM sales t WHERE t.store_id=s.id) AS sales,
             (SELECT COALESCE(SUM(t.subtotal),0) FROM sales t WHERE t.store_id=s.id) AS gross_sales
             FROM stores s ORDER BY s.created_at DESC LIMIT 1000''')
            # Dashboard totals must cover every tenant, even when the preview list is capped.
            summary=onerow(db,'''SELECT COUNT(*) AS stores,
                 COALESCE(SUM(CASE WHEN status='active' THEN 1 ELSE 0 END),0) AS active
                 FROM stores''')
            staff=onerow(db,'SELECT COUNT(*) AS users FROM users WHERE store_id IS NOT NULL')
            sales_total=onerow(db,'SELECT COALESCE(SUM(subtotal),0) AS total_sales FROM sales')
            totals={'stores':summary['stores'],'active':summary['active'],
                    'users':staff['users'],'total_sales':sales_total['total_sales']}
            receipts=onerow(db,'SELECT COUNT(*) AS count,COALESCE(SUM(amount),0) AS total FROM sa6_billing_receipts')
            tickets=onerow(db,"SELECT COUNT(*) AS count FROM sa6_support_tickets WHERE status!='closed'")
            plans=allrows(db,'SELECT name,price,days,max_users,max_branches FROM platform_plan_catalog ORDER BY price')
            return {'totals':totals,'stores':stores,'receipts':receipts,'open_support':tickets['count'],
                    'plans':plans,'currency':'UZS','billing_integrated':False,
                    'listed_stores':len(stores),'stores_truncated':totals['stores']>len(stores)}

    @app.get('/api/v14/superadmin/stores/{store_id}')
    def store_360(store_id:str,user=Depends(get_user)):
        admin(user)
        with connection() as db:
            shop=store_lookup(db,store_id)
            people=allrows(db,'SELECT id,username,full_name,role,active FROM users WHERE store_id=? ORDER BY role,username',(store_id,))
            parts=allrows(db,'SELECT module,enabled FROM store_modules WHERE store_id=?',(store_id,))
            audit_recent=allrows(db,'SELECT action,username,created_at FROM audit WHERE store_id=? ORDER BY created_at DESC LIMIT 40',(store_id,))
            sums=onerow(db,'''SELECT COUNT(*) AS sales,COALESCE(SUM(subtotal),0) AS gross_sales
               FROM sales WHERE store_id=?''',(store_id,))
            type_row=onerow(db,'SELECT store_type FROM store_unit_profiles WHERE store_id=?',(store_id,))
            sector=sector_config(db,store_id)
            bills=allrows(db,'''SELECT id,amount,method,reference,paid_on,note,created_at
                FROM sa6_billing_receipts WHERE store_id=? ORDER BY paid_on DESC LIMIT 100''',(store_id,))
            return {'store':shop,'type':type_row['store_type'] if type_row else 'feed',
                    'sector':sector,'users':people,'modules':parts,'audit':audit_recent,
                    'metrics':sums,'receipts':bills}

    @app.get('/api/v14/superadmin/profiles')
    def business_profiles(user=Depends(get_user)):
        admin(user)
        from server import STORE_UNIT_PROFILES
        return {'profiles':{k:{'label':v['label'],'units':v['units'],
                   'sector_features':SECTOR_DEFINITIONS.get(k,{}).get('features',[])}
                   for k,v in STORE_UNIT_PROFILES.items()},
                'feature_labels':SECTOR_FEATURES}

    @app.post('/api/v14/superadmin/billing')
    def record_receipt(p:ReceiptIn,user=Depends(get_user)):
        admin(user)
        if p.method not in ('cash','card','bank','other'):http(422,'To‘lov usuli xato')
        try:datetime.strptime(p.paid_on,'%Y-%m-%d')
        except ValueError:http(422,'To‘lov sanasi noto‘g‘ri')
        with connection(write=True) as db:
            store_lookup(db,p.store_id)
            if onerow(db,'SELECT id FROM sa6_billing_receipts WHERE store_id=? AND reference=?',(p.store_id,p.reference)):
                http(409,'Bunday kvitansiya raqami mavjud')
            receipt=uid()
            db.execute('''INSERT INTO sa6_billing_receipts
              (id,store_id,amount,method,reference,paid_on,note,created_by,created_at)
              VALUES(?,?,?,?,?,?,?,?,?)''',(receipt,p.store_id,p.amount,p.method,p.reference,
                                            p.paid_on,p.note,user['id'],now()))
            audit(db,p.store_id,user,'SA6_MANUAL_BILLING_RECEIPT',
                  {'receipt_id':receipt,'amount':p.amount,'reference':p.reference})
            return {'ok':True,'id':receipt,'subscription_extended':False}

    @app.post('/api/v14/support/tickets')
    def open_ticket(p:SupportIn,request:Request,user=Depends(get_user)):
        with connection(write=True) as db:
            if user['role']=='superadmin':
                store_lookup(db,p.store_id)
            else:
                shop=store_from(request,user,db,['owner','manager'])
                if shop['id']!=p.store_id:http(403,'Boshqa do‘kon uchun murojaat ochib bo‘lmaydi')
            tid=uid()
            db.execute('''INSERT INTO sa6_support_tickets VALUES(?,?,?,?,?,?,?,?,?)''',
                  (tid,p.store_id,p.subject.strip(),p.description.strip(),'open','',user['id'],now(),now()))
            audit(db,p.store_id,user,'SA6_SUPPORT_OPENED',{'ticket_id':tid})
            return {'ok':True,'id':tid}

    @app.get('/api/v14/superadmin/tickets')
    def ticket_list(user=Depends(get_user)):
        admin(user)
        with connection() as db:
            return {'items':allrows(db,'''SELECT t.id,t.store_id,s.name AS store_name,t.subject,t.description,
                t.status,t.resolution,t.created_at,t.updated_at FROM sa6_support_tickets t
                JOIN stores s ON s.id=t.store_id ORDER BY t.created_at DESC LIMIT 400''')}

    @app.put('/api/v14/superadmin/tickets/{ticket_id}')
    def ticket_status(ticket_id:str,p:TicketUpdate,user=Depends(get_user)):
        admin(user)
        if p.status not in ('open','in_progress','closed'):http(422,'Status noto‘g‘ri')
        with connection(write=True) as db:
            ticket=onerow(db,'SELECT id,store_id FROM sa6_support_tickets WHERE id=?',(ticket_id,))
            if not ticket:http(404,'Murojaat topilmadi')
            db.execute('UPDATE sa6_support_tickets SET status=?,resolution=?,updated_at=? WHERE id=?',
                       (p.status,p.note.strip(),now(),ticket_id))
            audit(db,ticket['store_id'],user,'SA6_SUPPORT_UPDATED',{'ticket_id':ticket_id,'status':p.status})
            return {'ok':True}

    @app.post('/api/v14/superadmin/support-access')
    def support_access(p:SupportAccess,user=Depends(get_user)):
        admin(user)
        with connection(write=True) as db:
            store_lookup(db,p.store_id)
            issued=datetime.now(timezone.utc)
            from datetime import timedelta
            expiry=(issued+timedelta(minutes=p.minutes)).isoformat(timespec='seconds')
            aid=uid()
            db.execute('INSERT INTO sa6_support_access VALUES(?,?,?,?,?,?)',
                       (aid,p.store_id,user['id'],p.reason.strip(),now(),expiry))
            audit(db,p.store_id,user,'SA6_SUPPORT_READONLY_SESSION',{'id':aid,'reason':p.reason,'minutes':p.minutes})
            return {'ok':True,'id':aid,'expires_at':expiry,'impersonation':False}

    @app.get('/api/v14/superadmin/health')
    def system_health(user=Depends(get_user)):
        admin(user)
        with connection() as db:
            db.execute('SELECT 1 FROM stores LIMIT 1').fetchone()
            counts={key:db.execute('SELECT COUNT(*) FROM '+key).fetchone()[0]
                    for key in ('stores','users','audit','sa6_support_tickets','sa6_billing_receipts')}
        return {'database_engine':DB_ENGINE,'database_reachable':True,
                'counts':counts,'backup_schedule_verified':False,
                'restore_drill_verified':False,
                'payment_gateway_connected':False,
                'server_time':now()}
