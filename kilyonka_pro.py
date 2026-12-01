"""MEZON Kilyonka Sex Pro: tenant-isolated roll stock, cutting and quality journal.

The roll ledger is distinct from standard POS products. Manufacturing receipts
do not silently consume raw materials or create financial payments.
"""
import math
from fastapi import Request, Depends
from pydantic import BaseModel, Field


class RollIn(BaseModel):
    code: str = Field(min_length=1,max_length=90)
    batch: str = Field(default='',max_length=90)
    length_m: float = Field(gt=0,le=1e7)
    width_m: float = Field(gt=0,le=1e5)
    thickness_mm: float = Field(gt=0,le=100)
    weight_kg: float = Field(default=0,ge=0,le=1e7)
    color: str = Field(default='',max_length=80)
    cost_total: float = Field(default=0,ge=0,le=1e12)
    source: str = 'received'

class CutIn(BaseModel):
    roll_id: str
    length_m: float = Field(gt=0,le=1e7)
    note: str = Field(default='',max_length=240)
    client_id: str = Field(min_length=8,max_length=100)

class QualityIn(BaseModel):
    roll_id: str
    result: str
    note: str = Field(default='',max_length=300)


def install(app):
    from server import (connection,onerow,allrows,uid,now,audit,http,get_user,store_from,DB_ENGINE)
    from sector_profiles import sector_config

    with connection() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS kilyonka_rolls(
                id TEXT PRIMARY KEY,
                store_id TEXT NOT NULL REFERENCES stores(id),
                code TEXT NOT NULL,
                batch TEXT NOT NULL DEFAULT '',
                initial_m REAL NOT NULL,
                remaining_m REAL NOT NULL,
                width_m REAL NOT NULL,
                thickness_mm REAL NOT NULL,
                initial_weight_kg REAL NOT NULL DEFAULT 0,
                color TEXT NOT NULL DEFAULT '',
                cost_total REAL NOT NULL DEFAULT 0,
                source TEXT NOT NULL,
                created_by TEXT NOT NULL REFERENCES users(id),
                created_at TEXT NOT NULL,
                UNIQUE(store_id,code)
            );
            CREATE TABLE IF NOT EXISTS kilyonka_cuts(
                id TEXT PRIMARY KEY,
                store_id TEXT NOT NULL REFERENCES stores(id),
                roll_id TEXT NOT NULL REFERENCES kilyonka_rolls(id),
                client_id TEXT NOT NULL,
                length_m REAL NOT NULL,
                area_m2 REAL NOT NULL,
                estimated_cost REAL NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                created_by TEXT NOT NULL REFERENCES users(id),
                created_at TEXT NOT NULL,
                UNIQUE(store_id,client_id)
            );
            CREATE INDEX IF NOT EXISTS kilyonka_cuts_store_roll
                ON kilyonka_cuts(store_id,roll_id);
            CREATE TABLE IF NOT EXISTS kilyonka_quality(
                id TEXT PRIMARY KEY,
                store_id TEXT NOT NULL REFERENCES stores(id),
                roll_id TEXT NOT NULL REFERENCES kilyonka_rolls(id),
                result TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                created_by TEXT NOT NULL REFERENCES users(id),
                created_at TEXT NOT NULL
            );
        """)

    def require_kilyonka(db,request,user,allowed,feature=None):
        shop=store_from(request,user,db,allowed)
        cfg=sector_config(db,shop['id'])
        if cfg['store_type']!='kilyonka' or not cfg['supported']:
            http(403,'Bu funksiya faqat Kilyonka sexi uchun')
        if feature and not cfg['features'].get(feature):
            http(403,'Ushbu modul Super Admin tomonidan o‘chirilgan')
        return shop,cfg

    def valid_numbers(*values):
        if any(not math.isfinite(v) for v in values):
            http(422,'Sonlar cheklangan va to‘g‘ri bo‘lishi kerak')

    @app.get('/api/v12/kilyonka/rolls')
    def roll_list(request:Request,user=Depends(get_user)):
        with connection() as db:
            shop,_=require_kilyonka(db,request,user,['owner','manager','seller','warehouse'],'sector_rolls')
            items=allrows(db,'''SELECT * FROM kilyonka_rolls WHERE store_id=?
                 ORDER BY created_at DESC,id DESC LIMIT 500''',(shop['id'],))
            return {'items':items,'total_remaining_m':round(sum(x['remaining_m'] for x in items),3),
                    'total_remaining_m2':round(sum(x['remaining_m']*x['width_m'] for x in items),3)}

    @app.post('/api/v12/kilyonka/rolls')
    def add_roll(payload:RollIn,request:Request,user=Depends(get_user)):
        valid_numbers(payload.length_m,payload.width_m,payload.thickness_mm,
                      payload.weight_kg,payload.cost_total)
        if payload.source not in ('received','production'):
            http(422,'Rulon manbasi noto‘g‘ri')
        with connection(write=True) as db:
            shop,cfg=require_kilyonka(db,request,user,['owner','manager','warehouse'],
                'sector_production' if payload.source=='production' else 'sector_rolls')
            if payload.source=='production' and not cfg['features'].get('sector_rolls'):
                http(403,'Rulonlar moduli o‘chirilgan')
            if onerow(db,'SELECT id FROM kilyonka_rolls WHERE store_id=? AND code=?',
                      (shop['id'],payload.code.strip())):
                http(409,'Bunday rulon kodi mavjud')
            rid=uid()
            db.execute('''INSERT INTO kilyonka_rolls
                (id,store_id,code,batch,initial_m,remaining_m,width_m,thickness_mm,
                initial_weight_kg,color,cost_total,source,created_by,created_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                (rid,shop['id'],payload.code.strip(),payload.batch.strip(),
                 payload.length_m,payload.length_m,payload.width_m,payload.thickness_mm,
                 payload.weight_kg,payload.color.strip(),payload.cost_total,
                 payload.source,user['id'],now()))
            audit(db,shop['id'],user,'KILYONKA_ROLL_IN',{'roll_id':rid,'source':payload.source,
                         'length_m':payload.length_m,'cost_total':payload.cost_total})
            return {'ok':True,'id':rid}

    @app.post('/api/v12/kilyonka/cuts')
    def cut_roll(payload:CutIn,request:Request,user=Depends(get_user)):
        valid_numbers(payload.length_m)
        with connection(write=True) as db:
            shop,_=require_kilyonka(db,request,user,['owner','manager','warehouse'],'sector_cutting')
            if not sector_config(db,shop['id'])['features'].get('sector_rolls'):
                http(403,'Rulonlar moduli o‘chirilgan')
            previous=onerow(db,'SELECT * FROM kilyonka_cuts WHERE store_id=? AND client_id=?',
                             (shop['id'],payload.client_id))
            if previous:
                return {'ok':True,'id':previous['id'],'idempotent':True,
                        'area_m2':previous['area_m2']}
            sql='SELECT * FROM kilyonka_rolls WHERE id=? AND store_id=?'
            if DB_ENGINE=='postgres':sql+=' FOR UPDATE'
            roll=onerow(db,sql,(payload.roll_id,shop['id']))
            if not roll:http(404,'Rulon ushbu sexda topilmadi')
            if payload.length_m>roll['remaining_m']+1e-8:
                http(409,'Rulonda yetarli metr qolmagan')
            remaining=max(0,round(roll['remaining_m']-payload.length_m,6))
            area=round(payload.length_m*roll['width_m'],4)
            estimated_cost=round(payload.length_m/roll['initial_m']*roll['cost_total'],2)
            db.execute('UPDATE kilyonka_rolls SET remaining_m=? WHERE id=? AND store_id=?',
                       (remaining,roll['id'],shop['id']))
            cut_id=uid()
            db.execute('''INSERT INTO kilyonka_cuts
                (id,store_id,roll_id,client_id,length_m,area_m2,estimated_cost,note,created_by,created_at)
                VALUES(?,?,?,?,?,?,?,?,?,?)''',
                (cut_id,shop['id'],roll['id'],payload.client_id,payload.length_m,
                 area,estimated_cost,payload.note.strip(),user['id'],now()))
            audit(db,shop['id'],user,'KILYONKA_CUT',
                  {'roll_id':roll['id'],'cut_id':cut_id,'meters':payload.length_m,
                   'remaining_m':remaining})
            return {'ok':True,'id':cut_id,'area_m2':area,
                    'remaining_m':remaining,'estimated_cost':estimated_cost}

    @app.get('/api/v12/kilyonka/cuts')
    def cut_history(request:Request,user=Depends(get_user)):
        with connection() as db:
            shop,_=require_kilyonka(db,request,user,['owner','manager','warehouse'],'sector_cutting')
            return {'items':allrows(db,'''SELECT c.*,r.code AS roll_code FROM kilyonka_cuts c
                  JOIN kilyonka_rolls r ON r.id=c.roll_id AND r.store_id=c.store_id
                  WHERE c.store_id=? ORDER BY c.created_at DESC,c.id DESC LIMIT 300''',(shop['id'],))}

    @app.post('/api/v12/kilyonka/quality')
    def quality_check(payload:QualityIn,request:Request,user=Depends(get_user)):
        if payload.result not in ('pass','hold','reject'):
            http(422,'Sifat tekshiruvi holati noto‘g‘ri')
        with connection(write=True) as db:
            shop,_=require_kilyonka(db,request,user,['owner','manager','warehouse'],'sector_quality')
            if not onerow(db,'SELECT id FROM kilyonka_rolls WHERE id=? AND store_id=?',
                          (payload.roll_id,shop['id'])):http(404,'Rulon topilmadi')
            qid=uid()
            db.execute('''INSERT INTO kilyonka_quality
               (id,store_id,roll_id,result,note,created_by,created_at) VALUES(?,?,?,?,?,?,?)''',
               (qid,shop['id'],payload.roll_id,payload.result,payload.note.strip(),user['id'],now()))
            audit(db,shop['id'],user,'KILYONKA_QUALITY',
                  {'roll_id':payload.roll_id,'result':payload.result,'id':qid})
            return {'ok':True,'id':qid}

    @app.get('/api/v12/kilyonka/quality')
    def quality_history(request:Request,user=Depends(get_user)):
        with connection() as db:
            shop,_=require_kilyonka(db,request,user,['owner','manager','warehouse'],'sector_quality')
            return {'items':allrows(db,'''SELECT q.*,r.code AS roll_code FROM kilyonka_quality q
                  JOIN kilyonka_rolls r ON r.id=q.roll_id AND r.store_id=q.store_id
                  WHERE q.store_id=? ORDER BY q.created_at DESC,q.id DESC LIMIT 200''',
                  (shop['id'],))}
