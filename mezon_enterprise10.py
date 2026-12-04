"""MEZON Enterprise 10.0 — staging Super Admin CRM extension.

Stores operator assignment, follow-up, notes and audit in the platform database.
Telegram bot demo applications remain owned by the separate bot database.
No automatic store creation and no automatic customer outreach.
"""
from __future__ import annotations

import csv
import io
import json
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from fastapi import Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from server import app, connection, allrows, onerow, audit, get_user, role, now, uid
from platform_admin import _bot_request_proxy

ALLOWED = {'new','contacted','demo','won','closed'}
SOURCES = {'telegram','instagram','landing','referral','other'}
MAX_PAGE = 1000

def require_admin(user):
    role(user, ('superadmin',))

def init():
    with connection(write=True) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS mezon10_operators (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS mezon10_lead_meta (
            lead_id INTEGER PRIMARY KEY, assigned_operator TEXT,
            followup_at TEXT, note TEXT NOT NULL DEFAULT '',
            source TEXT NOT NULL DEFAULT 'telegram',
            updated_at TEXT NOT NULL,
            FOREIGN KEY(assigned_operator) REFERENCES mezon10_operators(id))""")
        db.execute("""CREATE TABLE IF NOT EXISTS mezon10_lead_events (
            id TEXT PRIMARY KEY, lead_id INTEGER NOT NULL, event_type TEXT NOT NULL,
            details TEXT NOT NULL DEFAULT '{}',
            user_name TEXT NOT NULL, created_at TEXT NOT NULL)""")
        db.execute('CREATE INDEX IF NOT EXISTS idx_mezon10_followup ON mezon10_lead_meta(followup_at)')
        db.execute('CREATE INDEX IF NOT EXISTS idx_mezon10_event_lead ON mezon10_lead_events(lead_id,created_at)')

init()

def remote_page(status='all', q='', page=1):
    if status not in ALLOWED | {'all'} or not 1 <= page <= MAX_PAGE:
        raise HTTPException(422, 'Filtr yoki sahifa noto‘g‘ri')
    query = urllib.parse.urlencode({'status': status, 'q': q[:100], 'page':page})
    return _bot_request_proxy('/internal/superadmin/requests?' + query)

def get_lead(lead_id):
    if lead_id < 1:
        raise HTTPException(422, 'Ariza raqami noto‘g‘ri')
    # Remote search by ID is not yet supported: use paginated lookup with a strict cap.
    for page in range(1, 51):
        data = remote_page(page=page)
        for item in data.get('items', []):
            if int(item['id']) == lead_id:
                return item
        if len(data.get('items', [])) < 20:
            break
    raise HTTPException(404, 'Ariza topilmadi')

def add_event(db, user, lead_id, event_type, payload):
    db.execute('INSERT INTO mezon10_lead_events(id,lead_id,event_type,details,user_name,created_at) VALUES(?,?,?,?,?,?)',
       (uid(),lead_id,event_type,json.dumps(payload,ensure_ascii=False)[:1500],user['username'],now()))
    audit(db,None,user,'MEZON10_'+event_type.upper(),{'lead_id':lead_id,'event':event_type})

def metadata_for(db, ids):
    if not ids:
        return {}
    if len(ids)>100: ids=ids[:100]
    marks=','.join(['?']*len(ids))
    rows=allrows(db,'SELECT m.*, o.name AS operator_name FROM mezon10_lead_meta m LEFT JOIN mezon10_operators o ON o.id=m.assigned_operator WHERE lead_id IN ('+marks+')',tuple(ids))
    return {int(r['lead_id']):r for r in rows}

def iso_or_none(value):
    if not value: return None
    if len(value)>40: raise HTTPException(422,'Sana noto‘g‘ri')
    try:
        d=datetime.fromisoformat(value.replace('Z','+00:00'))
        if d.tzinfo is None: raise ValueError('offset required')
        return d.astimezone(timezone.utc).isoformat(timespec='seconds')
    except ValueError:
        raise HTTPException(422,'Sana uchun vaqt zonasi kerak') from None

class OperatorIn(BaseModel):
    name:str=Field(min_length=2,max_length=90)
class LeadMetaIn(BaseModel):
    operator_id:str|None=None
    followup_at:str|None=None
    note:str=Field(default='',max_length=1200)
    source:str='telegram'
class LeadStatusIn(BaseModel):
    status:str

@app.get('/api/enterprise10/overview')
def enterprise10_overview(status:str='all',q:str='',page:int=1,user=Depends(get_user)):
    require_admin(user)
    data=remote_page(status,q,page)
    items=data.get('items',[])
    with connection() as db:
        details=metadata_for(db,[int(x['id']) for x in items])
        overdue=allrows(db,'SELECT COUNT(*) AS n FROM mezon10_lead_meta WHERE followup_at IS NOT NULL AND followup_at < ?',
            (datetime.now(timezone.utc).isoformat(timespec='seconds'),))[0]['n']
        ops=allrows(db,'SELECT id,name,active FROM mezon10_operators ORDER BY name')
    for x in items:
        x['crm']=details.get(int(x['id']),{'source':'telegram','note':'','followup_at':None,'assigned_operator':None})
    stats=data.get('stats',{})
    return {'items':items,'stats':stats,'total':data.get('total',0),'page':page,'limit':data.get('limit',20),
      'operators':ops,'alerts':{'new':int(stats.get('new',0)),'followup_overdue':int(overdue)},
      'funnel':{'new':int(stats.get('new',0)),'contacted':int(stats.get('contacted',0)),
        'demo':int(stats.get('demo',0)),'won':int(stats.get('won',0)),'closed':int(stats.get('closed',0))}}

@app.get('/api/enterprise10/operators')
def enterprise10_operators(user=Depends(get_user)):
    require_admin(user)
    with connection() as db:
        return {'items':allrows(db,'SELECT id,name,active,created_at FROM mezon10_operators ORDER BY active DESC,name')}

@app.post('/api/enterprise10/operators')
def enterprise10_new_operator(body:OperatorIn,user=Depends(get_user)):
    require_admin(user)
    name=body.name.strip()
    if len(name)<2: raise HTTPException(422,'Operator ismini kiriting')
    with connection(write=True) as db:
        identifier=uid()
        db.execute('INSERT INTO mezon10_operators(id,name,created_at) VALUES(?,?,?)',(identifier,name,now()))
        audit(db,None,user,'MEZON10_OPERATOR_CREATED',{'operator_id':identifier})
    return {'ok':True,'id':identifier,'name':name}

@app.put('/api/enterprise10/leads/{lead_id}/meta')
def enterprise10_set_meta(lead_id:int,body:LeadMetaIn,user=Depends(get_user)):
    require_admin(user)
    get_lead(lead_id)
    if body.source not in SOURCES: raise HTTPException(422,'Manba noto‘g‘ri')
    due=iso_or_none(body.followup_at)
    name=(body.note or '').strip()
    with connection(write=True) as db:
        if body.operator_id and not onerow(db,'SELECT id FROM mezon10_operators WHERE id=? AND active=1',(body.operator_id,)):
            raise HTTPException(422,'Operator topilmadi')
        db.execute("""INSERT INTO mezon10_lead_meta(lead_id,assigned_operator,followup_at,note,source,updated_at)
          VALUES(?,?,?,?,?,?) ON CONFLICT(lead_id) DO UPDATE SET
          assigned_operator=excluded.assigned_operator,followup_at=excluded.followup_at,
          note=excluded.note,source=excluded.source,updated_at=excluded.updated_at""",
          (lead_id,body.operator_id,due,name,body.source,now()))
        add_event(db,user,lead_id,'lead_meta',{'operator_id':body.operator_id,'followup_at':due,'source':body.source})
    return {'ok':True}

@app.post('/api/enterprise10/leads/{lead_id}/status')
def enterprise10_set_status(lead_id:int,body:LeadStatusIn,user=Depends(get_user)):
    require_admin(user)
    if lead_id<1 or body.status not in ALLOWED: raise HTTPException(422,'Noto‘g‘ri holat')
    result=_bot_request_proxy('/internal/superadmin/requests/'+str(lead_id)+'/status','POST',{'status':body.status})
    with connection(write=True) as db:
        add_event(db,user,lead_id,'status',{'status':body.status})
    return result

@app.get('/api/enterprise10/leads/{lead_id}/timeline')
def enterprise10_timeline(lead_id:int,user=Depends(get_user)):
    require_admin(user)
    with connection() as db:
        return {'items':allrows(db,'SELECT event_type,details,user_name,created_at FROM mezon10_lead_events WHERE lead_id=? ORDER BY created_at DESC LIMIT 80',(lead_id,))}

@app.get('/api/enterprise10/duplicates')
def enterprise10_duplicates(phone:str,user=Depends(get_user)):
    require_admin(user)
    digits=re.sub(r'\D','',phone or '')
    if len(digits)<9: raise HTTPException(422,'Telefon raqami yetarli emas')
    data=remote_page(q=digits[-9:])
    matches=[x for x in data.get('items',[]) if re.sub(r'\D','',str(x.get('phone',''))).endswith(digits[-9:])]
    return {'items':matches,'count':len(matches),'has_more':len(data.get('items',[]))==20}


class ConversationNoteIn(BaseModel):
    text:str=Field(min_length=1,max_length=1500)

@app.post('/api/enterprise10/leads/{lead_id}/notes')
def enterprise10_add_note(lead_id:int,body:ConversationNoteIn,user=Depends(get_user)):
    require_admin(user)
    get_lead(lead_id)
    if not body.text.strip(): raise HTTPException(422,'Izoh kiriting')
    with connection(write=True) as db:
        # Operator notes, NOT messages sent to Telegram users.
        add_event(db,user,lead_id,'operator_note',{'note':body.text.strip()[:1500]})
    return {'ok':True,'delivered_to_telegram':False}

@app.get('/api/enterprise10/marketing')
def enterprise10_marketing(user=Depends(get_user)):
    require_admin(user)
    with connection() as db:
        rows=allrows(db,'SELECT source,COUNT(*) AS n FROM mezon10_lead_meta GROUP BY source ORDER BY n DESC')
    return {'tagged_sources':[{'source':r['source'],'count':int(r['n'])} for r in rows],
       'caveat':'Faqat manbasi operator tomonidan belgilangan CRM arizalari hisoblandi.'}

@app.get('/api/enterprise10/followups')
def enterprise10_followups(user=Depends(get_user)):
    require_admin(user)
    with connection() as db:
        rows=allrows(db,'''SELECT m.lead_id,m.followup_at,m.note,o.name AS operator_name
          FROM mezon10_lead_meta m LEFT JOIN mezon10_operators o ON o.id=m.assigned_operator
          WHERE m.followup_at IS NOT NULL ORDER BY m.followup_at ASC LIMIT 100''')
    return {'items':rows}

@app.get('/api/enterprise10/health')
def enterprise10_health(user=Depends(get_user)):
    require_admin(user)
    try:
        data=remote_page(page=1)
        remote={'connected':True,'total':data.get('total',0)}
    except Exception:
        remote={'connected':False}
    with connection() as db:
        db.execute('SELECT 1').fetchone()
    return {'ok':True,'database':'connected','bot':remote,'feature':'staging','automatic_replies':False}

def csv_safe(value):
    text=str(value or '')
    if text.lstrip()[:1] in ('=','+','-','@'): return "'"+text
    return text

@app.get('/api/enterprise10/export.csv')
def enterprise10_export(user=Depends(get_user)):
    require_admin(user)
    rows=[]
    for page in range(1,51):
        batch=remote_page(page=page).get('items',[])
        rows.extend(batch)
        if len(batch)<20:break
    with connection() as db:
        details=metadata_for(db,[int(x['id']) for x in rows[:100]])
    out=io.StringIO()
    writer=csv.writer(out)
    writer.writerow(['ID','Sana','Ism','Do‘kon','Yo‘nalish','Telefon','Manzil','Holat','Operator','Follow-up','Manba'])
    for x in rows:
        info=details.get(int(x['id']),{})
        writer.writerow([csv_safe(x.get('id')),csv_safe(x.get('created_at')),csv_safe(x.get('full_name')),
          csv_safe(x.get('shop_name')),csv_safe(x.get('shop_type')),csv_safe(x.get('phone')),
          csv_safe(x.get('location')),csv_safe(x.get('status')),csv_safe(info.get('operator_name')),
          csv_safe(info.get('followup_at')),csv_safe(info.get('source') or 'telegram')])
    with connection(write=True) as db:
        audit(db,None,user,'MEZON10_CSV_EXPORTED',{'records':len(rows)})
    return Response('\ufeff'+out.getvalue(),media_type='text/csv; charset=utf-8',
      headers={'Content-Disposition':'attachment; filename="mezon-bot-sorovlar.csv"','Cache-Control':'no-store'})
