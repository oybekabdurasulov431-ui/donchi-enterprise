"""MEZON 5.0 kilyonka production accounting, schedules, alerts and recovery export.

All mutations are tenant scoped, atomic and separately audited. This module does not
touch generic products, POS, cash shifts or other business profiles.
"""
import io
import json
import math
from datetime import date, timedelta
from fastapi import Request, Depends, Response
from pydantic import BaseModel, Field

class MaterialIn(BaseModel):
    sku:str=Field(min_length=1,max_length=80)
    name:str=Field(min_length=2,max_length=120)
    unit:str
    qty:float=Field(ge=0,le=1e9)
    unit_cost:float=Field(ge=0,le=1e12)

class ConsumeIn(BaseModel):
    material_id:str
    qty:float=Field(gt=0,le=1e9)

class ManufactureIn(BaseModel):
    client_id:str=Field(min_length=8,max_length=100)
    roll_code:str=Field(min_length=1,max_length=90)
    batch:str=Field(default='',max_length=90)
    length_m:float=Field(gt=0,le=1e7)
    width_m:float=Field(gt=0,le=1e5)
    thickness_mm:float=Field(gt=0,le=100)
    weight_kg:float=Field(default=0,ge=0,le=1e7)
    color:str=Field(default='',max_length=80)
    materials:list[ConsumeIn]=Field(min_length=1,max_length=60)
    labor_cost:float=Field(default=0,ge=0,le=1e12)
    electricity_cost:float=Field(default=0,ge=0,le=1e12)
    packaging_cost:float=Field(default=0,ge=0,le=1e12)
    other_cost:float=Field(default=0,ge=0,le=1e12)
    waste_kg:float=Field(default=0,ge=0,le=1e7)
    waste_reason:str=Field(default='',max_length=200)

class ScheduleIn(BaseModel):
    order_id:str
    due_on:date
    assigned_to:str|None=None
    note:str=Field(default='',max_length=240)

class DefectIn(BaseModel):
    roll_id:str
    qty_m:float=Field(gt=0,le=1e7)
    reason:str=Field(min_length=3,max_length=240)
    client_id:str=Field(min_length=8,max_length=100)

def install(app):
    from server import connection,onerow,allrows,uid,now,audit,http,get_user,store_from,DB_ENGINE
    from sector_profiles import sector_config
    with connection() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS k5_materials(
          id TEXT PRIMARY KEY, store_id TEXT NOT NULL REFERENCES stores(id),
          sku TEXT NOT NULL,name TEXT NOT NULL,unit TEXT NOT NULL,
          remaining REAL NOT NULL,unit_cost REAL NOT NULL,
          created_at TEXT NOT NULL,UNIQUE(store_id,sku)
        );
        CREATE TABLE IF NOT EXISTS k5_batches(
          id TEXT PRIMARY KEY,store_id TEXT NOT NULL REFERENCES stores(id),
          client_id TEXT NOT NULL, roll_id TEXT NOT NULL REFERENCES kilyonka_rolls(id),
          raw_cost REAL NOT NULL,labor_cost REAL NOT NULL,
          electricity_cost REAL NOT NULL,packaging_cost REAL NOT NULL,
          other_cost REAL NOT NULL,total_cost REAL NOT NULL,
          waste_kg REAL NOT NULL,waste_reason TEXT NOT NULL,
          created_at TEXT NOT NULL,UNIQUE(store_id,client_id),UNIQUE(store_id,roll_id)
        );
        CREATE TABLE IF NOT EXISTS k5_consumption(
          id TEXT PRIMARY KEY,store_id TEXT NOT NULL REFERENCES stores(id),
          batch_id TEXT NOT NULL REFERENCES k5_batches(id),
          material_id TEXT NOT NULL REFERENCES k5_materials(id),
          quantity REAL NOT NULL,unit_cost REAL NOT NULL,total REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS k5_schedules(
          store_id TEXT NOT NULL REFERENCES stores(id),
          order_id TEXT NOT NULL REFERENCES sector_orders(id),
          due_on TEXT NOT NULL, assigned_to TEXT REFERENCES users(id),
          note TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL,
          PRIMARY KEY(store_id,order_id)
        );
        CREATE TABLE IF NOT EXISTS k5_defects(
          id TEXT PRIMARY KEY,store_id TEXT NOT NULL REFERENCES stores(id),
          roll_id TEXT NOT NULL REFERENCES kilyonka_rolls(id),
          client_id TEXT NOT NULL, quantity_m REAL NOT NULL,
          estimated_loss REAL NOT NULL,reason TEXT NOT NULL,
          created_at TEXT NOT NULL,created_by TEXT NOT NULL REFERENCES users(id),
          UNIQUE(store_id,client_id)
        );
        CREATE INDEX IF NOT EXISTS k5_defects_store_date ON k5_defects(store_id,created_at);
        CREATE INDEX IF NOT EXISTS k5_schedule_due ON k5_schedules(store_id,due_on);
        """)

    def check(db,request,user,roles,flag=None):
        shop=store_from(request,user,db,roles)
        cfg=sector_config(db,shop['id'])
        if cfg['store_type']!='kilyonka':http(403,'Faqat Kilyonka sexi uchun')
        if flag and not cfg['features'].get(flag):http(403,'Modul o‘chirilgan')
        return shop

    def finite(*vals):
        if any(not math.isfinite(v) for v in vals):http(422,'Son noto‘g‘ri')

    @app.post('/api/v13/kilyonka/materials')
    def material_in(p:MaterialIn,request:Request,user=Depends(get_user)):
        if p.unit not in ('kg','metr','rulon','dona','litr','qop'):http(422,'Birlik noto‘g‘ri')
        finite(p.qty,p.unit_cost)
        with connection(write=True) as db:
            shop=check(db,request,user,['owner','manager','warehouse'],'sector_materials')
            existing=onerow(db,'SELECT * FROM k5_materials WHERE store_id=? AND sku=?',(shop['id'],p.sku.strip()))
            if existing:
                # A receipt is booked at the explicitly supplied new weighted average cost.
                new_qty=round(existing['remaining']+p.qty,6)
                avg=(existing['remaining']*existing['unit_cost']+p.qty*p.unit_cost)/new_qty if new_qty else p.unit_cost
                db.execute('UPDATE k5_materials SET remaining=?,unit_cost=? WHERE id=? AND store_id=?',
                           (new_qty,round(avg,6),existing['id'],shop['id']))
                mid=existing['id']
            else:
                mid=uid()
                db.execute('INSERT INTO k5_materials VALUES(?,?,?,?,?,?,?,?)',
                   (mid,shop['id'],p.sku.strip(),p.name.strip(),p.unit,p.qty,p.unit_cost,now()))
            audit(db,shop['id'],user,'K5_MATERIAL_RECEIVED',
                  {'sku':p.sku,'qty':p.qty,'unit_cost':p.unit_cost})
            return {'ok':True,'id':mid}

    @app.get('/api/v13/kilyonka/materials')
    def material_list(request:Request,user=Depends(get_user)):
        with connection() as db:
            shop=check(db,request,user,['owner','manager','warehouse'],'sector_materials')
            return {'items':allrows(db,'SELECT * FROM k5_materials WHERE store_id=? ORDER BY name LIMIT 500',(shop['id'],))}

    @app.post('/api/v13/kilyonka/manufacture')
    def manufacture(p:ManufactureIn,request:Request,user=Depends(get_user)):
        if len({x.material_id for x in p.materials})!=len(p.materials):
            http(422,'Bir material ikki marta tanlangan')
        finite(p.length_m,p.width_m,p.thickness_mm,p.weight_kg,p.labor_cost,
               p.electricity_cost,p.packaging_cost,p.other_cost,p.waste_kg)
        with connection(write=True) as db:
            shop=check(db,request,user,['owner','manager'],'sector_production')
            check(db,request,user,['owner','manager'],'sector_materials')
            sid=shop['id']
            previous=onerow(db,'SELECT * FROM k5_batches WHERE store_id=? AND client_id=?',(sid,p.client_id))
            if previous:return {'ok':True,'id':previous['id'],'roll_id':previous['roll_id'],'total_cost':previous['total_cost'],'idempotent':True}
            if onerow(db,'SELECT id FROM kilyonka_rolls WHERE store_id=? AND code=?',(sid,p.roll_code.strip())):
                http(409,'Bu rulon kodi mavjud')
            source=[]
            total_raw=0.0
            for component in p.materials:
                sql='SELECT * FROM k5_materials WHERE id=? AND store_id=?'
                if DB_ENGINE=='postgres':sql+=' FOR UPDATE'
                material=onerow(db,sql,(component.material_id,sid))
                if not material:http(404,'Xomashyo topilmadi')
                if material['remaining']+1e-8<component.qty:http(409,'Xomashyo qoldig‘i yetarli emas')
                cost=round(component.qty*material['unit_cost'],2)
                total_raw+=cost
                source.append((material,component.qty,cost))
            total=round(total_raw+p.labor_cost+p.electricity_cost+p.packaging_cost+p.other_cost,2)
            if total>1e12:http(422,'Tannarx limitdan oshdi')
            roll_id=uid();batch_id=uid()
            db.execute('''INSERT INTO kilyonka_rolls
              (id,store_id,code,batch,initial_m,remaining_m,width_m,thickness_mm,
               initial_weight_kg,color,cost_total,source,created_by,created_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
               (roll_id,sid,p.roll_code.strip(),p.batch.strip(),p.length_m,p.length_m,
                p.width_m,p.thickness_mm,p.weight_kg,p.color.strip(),total,'production',user['id'],now()))
            db.execute('''INSERT INTO k5_batches VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                       (batch_id,sid,p.client_id,roll_id,round(total_raw,2),
                        p.labor_cost,p.electricity_cost,p.packaging_cost,p.other_cost,
                        total,p.waste_kg,p.waste_reason.strip(),now()))
            for material,qty,cost in source:
                db.execute('UPDATE k5_materials SET remaining=remaining-? WHERE id=? AND store_id=?',
                           (qty,material['id'],sid))
                db.execute('INSERT INTO k5_consumption VALUES(?,?,?,?,?,?,?)',
                           (uid(),sid,batch_id,material['id'],qty,material['unit_cost'],cost))
            audit(db,sid,user,'K5_BATCH_COMPLETED',{'batch_id':batch_id,'roll_id':roll_id,
                 'raw_cost':round(total_raw,2),'total_cost':total,'waste_kg':p.waste_kg})
            return {'ok':True,'id':batch_id,'roll_id':roll_id,'total_cost':total,
                    'per_meter':round(total/p.length_m,4),'per_m2':round(total/(p.length_m*p.width_m),4)}

    @app.get('/api/v13/kilyonka/batches')
    def batches(request:Request,user=Depends(get_user)):
        with connection() as db:
            shop=check(db,request,user,['owner','manager','warehouse'],'sector_production')
            return {'items':allrows(db,'''SELECT b.*,r.code AS roll_code,r.initial_m,r.width_m
                 FROM k5_batches b JOIN kilyonka_rolls r ON r.id=b.roll_id
                 WHERE b.store_id=? ORDER BY b.created_at DESC LIMIT 200''',(shop['id'],))}

    @app.put('/api/v13/kilyonka/schedule')
    def schedule(p:ScheduleIn,request:Request,user=Depends(get_user)):
        with connection(write=True) as db:
            shop=check(db,request,user,['owner','manager'],'sector_orders')
            sid=shop['id']
            if not onerow(db,'SELECT id FROM sector_orders WHERE id=? AND store_id=?',(p.order_id,sid)):
                http(404,'Buyurtma topilmadi')
            if p.assigned_to and not onerow(db,'SELECT id FROM users WHERE id=? AND store_id=? AND active=1',(p.assigned_to,sid)):
                http(422,'Xodim ushbu do‘konda yo‘q')
            db.execute('''INSERT INTO k5_schedules VALUES(?,?,?,?,?,?)
                ON CONFLICT(store_id,order_id) DO UPDATE SET due_on=excluded.due_on,
                assigned_to=excluded.assigned_to,note=excluded.note,updated_at=excluded.updated_at''',
                (sid,p.order_id,p.due_on.isoformat(),p.assigned_to,p.note.strip(),now()))
            audit(db,sid,user,'K5_ORDER_SCHEDULED',{'order_id':p.order_id,'due_on':p.due_on.isoformat()})
            return {'ok':True}

    @app.get('/api/v13/kilyonka/schedules')
    def schedules(request:Request,user=Depends(get_user)):
        with connection() as db:
            shop=check(db,request,user,['owner','manager','warehouse'],'sector_orders')
            return {'items':allrows(db,'''SELECT o.id,o.kind,o.customer_name,o.status,
                s.due_on,s.assigned_to,s.note FROM sector_orders o
                LEFT JOIN k5_schedules s ON s.order_id=o.id AND s.store_id=o.store_id
                WHERE o.store_id=? ORDER BY s.due_on ASC,o.created_at DESC LIMIT 300''',(shop['id'],))}

    @app.post('/api/v13/kilyonka/defects')
    def defect(p:DefectIn,request:Request,user=Depends(get_user)):
        finite(p.qty_m)
        with connection(write=True) as db:
            shop=check(db,request,user,['owner','manager','warehouse'],'sector_quality')
            sid=shop['id']
            prev=onerow(db,'SELECT * FROM k5_defects WHERE store_id=? AND client_id=?',(sid,p.client_id))
            if prev:return {'ok':True,'id':prev['id'],'idempotent':True}
            sql='SELECT * FROM kilyonka_rolls WHERE id=? AND store_id=?'
            if DB_ENGINE=='postgres':sql+=' FOR UPDATE'
            roll=onerow(db,sql,(p.roll_id,sid))
            if not roll:http(404,'Rulon topilmadi')
            if roll['remaining_m']+1e-8<p.qty_m:http(409,'Brak miqdori mavjud qoldiqdan oshmasin')
            loss=round(p.qty_m/roll['initial_m']*roll['cost_total'],2)
            db.execute('UPDATE kilyonka_rolls SET remaining_m=? WHERE id=? AND store_id=?',
                       (max(0,round(roll['remaining_m']-p.qty_m,6)),roll['id'],sid))
            did=uid()
            db.execute('INSERT INTO k5_defects VALUES(?,?,?,?,?,?,?,?,?)',
                       (did,sid,roll['id'],p.client_id,p.qty_m,loss,p.reason.strip(),now(),user['id']))
            audit(db,sid,user,'K5_DEFECT',{'roll_id':roll['id'],'meters':p.qty_m,'estimated_loss':loss})
            return {'ok':True,'id':did,'estimated_loss':loss}

    @app.get('/api/v13/kilyonka/defects')
    def defects(request:Request,user=Depends(get_user)):
        with connection() as db:
            shop=check(db,request,user,['owner','manager','warehouse'],'sector_quality')
            return {'items':allrows(db,'''SELECT d.*,r.code AS roll_code FROM k5_defects d
              JOIN kilyonka_rolls r ON r.id=d.roll_id WHERE d.store_id=?
              ORDER BY d.created_at DESC LIMIT 200''',(shop['id'],))}

    @app.get('/api/v13/kilyonka/alerts')
    def alerts(request:Request,user=Depends(get_user)):
        with connection() as db:
            shop=check(db,request,user,['owner','manager'],'sector_rolls')
            sid=shop['id'];items=[]
            rolls=allrows(db,'SELECT code,initial_m,remaining_m FROM kilyonka_rolls WHERE store_id=?',(sid,))
            for r in rolls:
                if r['remaining_m']<=0.1*r['initial_m']:
                    items.append({'kind':'low_roll','label':r['code'],'value':r['remaining_m']})
            materials=allrows(db,'SELECT name,remaining FROM k5_materials WHERE store_id=?',(sid,))
            for m in materials:
                if m['remaining']<=5:
                    items.append({'kind':'low_material','label':m['name'],'value':m['remaining']})
            today=date.today().isoformat()
            past=allrows(db,'''SELECT o.customer_name,s.due_on FROM k5_schedules s
                JOIN sector_orders o ON o.id=s.order_id AND o.store_id=s.store_id
                WHERE s.store_id=? AND s.due_on<? AND o.status NOT IN ('completed','cancelled')''',
                (sid,today))
            for x in past:items.append({'kind':'overdue','label':x['customer_name'],'date':x['due_on']})
            return {'items':items,'total':len(items)}

    EXPORT_TABLES=('kilyonka_rolls','kilyonka_cuts','kilyonka_quality',
                  'k5_materials','k5_batches','k5_consumption','k5_schedules','k5_defects','sector_orders')


    @app.get('/api/v13/kilyonka/rolls/{roll_id}/qr')
    def roll_qr(roll_id:str,request:Request,user=Depends(get_user)):
        import qrcode
        import qrcode.image.svg
        with connection() as db:
            shop=check(db,request,user,['owner','manager','warehouse','seller'],'sector_rolls')
            roll=onerow(db,'SELECT id,code FROM kilyonka_rolls WHERE id=? AND store_id=?',
                         (roll_id,shop['id']))
            if not roll:http(404,'Rulon topilmadi')
        # Encode a public, NON-secret roll locator; the real roll details still
        # require an authenticated session with proper store permissions.
        url=str(request.base_url).rstrip('/')+'/app/?kilyonka_roll='+roll['id']
        picture=qrcode.make(url,image_factory=qrcode.image.svg.SvgPathImage,
                            box_size=7,border=3)
        svg=picture.to_string()
        return Response(content=svg,media_type='image/svg+xml',
                        headers={'Cache-Control':'private, no-store',
                                 'Content-Disposition':'inline; filename="mezon-roll-qr.svg"'})

    @app.get('/api/v13/kilyonka/rolls/{roll_id}/identify')
    def identify_roll(roll_id:str,request:Request,user=Depends(get_user)):
        with connection() as db:
            shop=check(db,request,user,['owner','manager','warehouse','seller'],'sector_rolls')
            record=onerow(db,'SELECT * FROM kilyonka_rolls WHERE id=? AND store_id=?',
                           (roll_id,shop['id']))
            if not record:http(404,'Rulon topilmadi')
            return {'roll':record}

    @app.get('/api/v13/kilyonka/backup/export')
    def backup_export(request:Request,user=Depends(get_user)):
        with connection() as db:
            shop=check(db,request,user,['owner'],'sector_rolls')
            snapshot={name:allrows(db,'SELECT * FROM '+name+' WHERE store_id=?',(shop['id'],))
                      for name in EXPORT_TABLES}
            return {'format':'MEZON-KILYONKA-5','version':1,'store_id':shop['id'],
                    'exported_at':now(),'tables':snapshot,
                    'restore_verified':False,
                    'note':'Restore is intentionally disabled in production. Verify separately in staging.'}

    @app.post('/api/v13/kilyonka/backup/validate')
    def validate_backup(payload:dict,request:Request,user=Depends(get_user)):
        with connection() as db:
            shop=check(db,request,user,['owner'],'sector_rolls')
            if payload.get('format')!='MEZON-KILYONKA-5' or payload.get('version')!=1:
                http(422,'Zaxira formati mos emas')
            if payload.get('store_id')!=shop['id']:http(403,'Boshqa do‘kon zaxirasini tekshirish mumkin emas')
            tables=payload.get('tables')
            if not isinstance(tables,dict) or set(tables)!=set(EXPORT_TABLES):
                http(422,'Jadvallar to‘liq emas')
            for key in EXPORT_TABLES:
                if not isinstance(tables[key],list) or len(tables[key])>100000:
                    http(422,'Zaxira satrlari noto‘g‘ri')
                for item in tables[key]:
                    if not isinstance(item,dict) or item.get('store_id')!=shop['id']:
                        http(422,'Zaxiradagi do‘kon identifikatori noto‘g‘ri')
            return {'ok':True,'restore_performed':False,
                    'rows':{k:len(v) for k,v in tables.items()}}
