"""MEZON sector-specific business profiles and production/service orders.

Additive tables; tenant isolation and Super Admin feature gates are enforced
on the server. Existing sales, stock and customer debt are never modified by
sector order tracking.
"""
import math
from pydantic import BaseModel, Field
from fastapi import Request, Depends

# The canonical profile definitions are registered with server.py separately.
SECTOR_DEFINITIONS = {
 'veterinary': {'label':'Veterinariya dorixonasi','units':['dona','quti','flakon','ml','litr','kg'],
  'kinds':['Mijoz xizmati','Yetkazib berish'], 'features':['sector_orders','sector_batches','sector_expiry']},
 'agroshop': {'label':'Urug‘, o‘g‘it va agrodo‘kon','units':['kg','qop','tonna','litr','dona'],
  'kinds':['Fermer buyurtmasi','Optom yetkazish'], 'features':['sector_orders','sector_batches','sector_delivery']},
 'plumbing': {'label':'Santexnika va elektrotexnika','units':['metr','dona','komplekt','rulon','litr'],
  'kinds':['Montaj buyurtmasi','Usta xizmati'], 'features':['sector_orders','sector_service','sector_warranty']},
 'furniture_workshop': {'label':'Mebel sexi va buyurtma markazi','units':['dona','komplekt','metr','m²','list'],
  'kinds':['Mebel yasash','Montaj'], 'features':['sector_orders','sector_production','sector_service']},
 'tyres': {'label':'Shina va akkumulyator','units':['dona','juft','komplekt'],
  'kinds':['Shina o‘rnatish','Kafolatli servis'], 'features':['sector_orders','sector_warranty','sector_service']},
 'appliances': {'label':'Maishiy texnika','units':['dona','komplekt','quti'],
  'kinds':['Yetkazib berish','O‘rnatish','Kafolatli servis'], 'features':['sector_orders','sector_warranty','sector_delivery','sector_service']},
 'flowers': {'label':'Gul do‘koni','units':['dona','bog‘','kompozitsiya','quti'],
  'kinds':['Gul kompozitsiyasi','Yetkazib berish'], 'features':['sector_orders','sector_delivery']},
 'confectionery': {'label':'Qandolat sexi (avvalgi profil)','units':['dona','kg','gramm','quti','porsiya','litr'],
  'kinds':['Tort buyurtmasi','Shirinlik ishlab chiqarish','Do‘konga yetkazish'], 'features':['sector_orders','sector_production','sector_expiry','sector_batches','sector_delivery']},
 'carpets': {'label':'Gilam do‘koni','units':['dona','m²','metr','rulon'],
  'kinds':['Gilam kesish','Gilam yetkazish'], 'features':['sector_orders','sector_cutting','sector_delivery']},
 'kilyonka': {'label':'Kilyonka sexi','units':['metr','rulon','m²','kg','dona','quti'],
  'kinds':['Kilyonka kesish','Rulon buyurtmasi','Kilyonka ishlab chiqarish'],
  'features':['sector_orders','sector_cutting','sector_production','sector_batches','sector_rolls','sector_quality','sector_delivery','sector_materials']}
}
SECTOR_FEATURES = {
 'sector_orders':'Buyurtmalar markazi',
 'sector_batches':'Partiyalar nazorati',
 'sector_expiry':'Yaroqlilik muddati',
 'sector_delivery':'Yetkazib berish',
 'sector_warranty':'Kafolat va servis',
 'sector_service':'Montaj va xizmatlar',
 'sector_production':'Ishlab chiqarish',
 'sector_cutting':'Smart kesim',
 'sector_rolls':'Rulonlar markazi',
 'sector_quality':'Sifat nazorati',
 'sector_materials':'Xomashyo hisoboti'
}

KIND_FEATURE = {
 'Mijoz xizmati':'sector_orders',
 'Yetkazib berish':'sector_delivery',
 'Fermer buyurtmasi':'sector_orders',
 'Optom yetkazish':'sector_delivery',
 'Montaj buyurtmasi':'sector_service',
 'Usta xizmati':'sector_service',
 'Mebel yasash':'sector_production',
 'Montaj':'sector_service',
 'Shina o‘rnatish':'sector_service',
 'Kafolatli servis':'sector_warranty',
 'O‘rnatish':'sector_service',
 'Gul kompozitsiyasi':'sector_orders',
 'Tort buyurtmasi':'sector_orders',
 'Shirinlik ishlab chiqarish':'sector_production',
 'Do‘konga yetkazish':'sector_delivery',
 'Gilam kesish':'sector_cutting',
 'Gilam yetkazish':'sector_delivery',
 'Kilyonka kesish':'sector_cutting',
 'Rulon buyurtmasi':'sector_batches',
 'Kilyonka ishlab chiqarish':'sector_production'
}

def definitions():return SECTOR_DEFINITIONS

def sector_config(db,sid):
 from server import onerow,allrows
 r=onerow(db,'SELECT store_type FROM store_unit_profiles WHERE store_id=?',(sid,))
 kind=r['store_type'] if r else 'feed'
 definition=SECTOR_DEFINITIONS.get(kind)
 if not definition:return {'store_type':kind,'supported':False,'features':{},'kinds':[]}
 enabled={f:False for f in SECTOR_FEATURES}
 for f in definition['features']:enabled[f]=True
 overrides=allrows(db,'SELECT feature,enabled FROM sector_feature_flags WHERE store_id=?',(sid,))
 for row in overrides:
  if row['feature'] in enabled and row['feature'] in definition['features']:
   enabled[row['feature']]=bool(row['enabled'])
 return {'store_type':kind,'label':definition['label'],'supported':True,
         'units':definition['units'],'kinds':[k for k in definition['kinds'] if enabled.get(KIND_FEATURE.get(k,'sector_orders'),False)],
         'available_features':definition['features'],'features':enabled}


def install(app):
 from server import (connection,onerow,allrows,get_user,store_from,role,
                     http,audit,uid,now)
 with connection() as db:
  db.executescript("""
    CREATE TABLE IF NOT EXISTS sector_feature_flags(
      store_id TEXT NOT NULL REFERENCES stores(id),
      feature TEXT NOT NULL,
      enabled INTEGER NOT NULL DEFAULT 1,
      PRIMARY KEY(store_id,feature)
    );
    CREATE TABLE IF NOT EXISTS sector_orders(
      id TEXT PRIMARY KEY,
      store_id TEXT NOT NULL REFERENCES stores(id),
      store_type TEXT NOT NULL,
      kind TEXT NOT NULL,
      customer_name TEXT NOT NULL,
      description TEXT NOT NULL DEFAULT '',
      quantity REAL NOT NULL,
      unit TEXT NOT NULL,
      length_m REAL,
      width_m REAL,
      thickness_mm REAL,
      roll_code TEXT NOT NULL DEFAULT '',
      total REAL NOT NULL,
      advance REAL NOT NULL DEFAULT 0,
      status TEXT NOT NULL DEFAULT 'new',
      created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL,
      created_by TEXT NOT NULL REFERENCES users(id)
    );
    CREATE INDEX IF NOT EXISTS sector_orders_store_status
      ON sector_orders(store_id,status,created_at);
  """)

 config=sector_config

 def check_work(db,sid):
  settings=config(db,sid)
  if not settings['supported'] or not settings['features'].get('sector_orders'):
   http(403,'Ushbu do‘kon uchun soha buyurtmalari faol emas')
  return settings

 @app.get('/api/v11/sector/config')
 def get_sector_config(request:Request,user=Depends(get_user)):
  with connection() as db:
   shop=store_from(request,user,db,['owner','manager','seller','warehouse'])
   return config(db,shop['id'])

 @app.get('/api/v11/platform/sectors')
 def admin_sectors(user=Depends(get_user)):
  role(user,['superadmin'])
  return {'profiles':SECTOR_DEFINITIONS,'feature_labels':SECTOR_FEATURES}

 class_flags=SECTOR_FEATURES

 @app.put('/api/v11/platform/stores/{store_id}/sectors')
 def set_sector_flags(store_id:str,payload:dict, user=Depends(get_user)):
  role(user,['superadmin'])
  flags=payload.get('features')
  if not isinstance(flags,dict):http(422,'Modullar ro‘yxati noto‘g‘ri')
  with connection(write=True) as db:
   store=onerow(db,'SELECT id FROM stores WHERE id=?',(store_id,))
   if not store:http(404,'Do‘kon topilmadi')
   settings=config(db,store_id)
   if not settings['supported']:http(422,'Bu do‘kon uchun maxsus modullar yo‘q')
   if set(flags)!=set(settings['available_features']) or any(type(v) is not bool for v in flags.values()):
    http(422,'Do‘konning barcha maxsus modullari true/false bilan yuborilishi kerak')
   for feature,value in flags.items():
    db.execute('''INSERT INTO sector_feature_flags(store_id,feature,enabled)
      VALUES(?,?,?) ON CONFLICT(store_id,feature)
      DO UPDATE SET enabled=excluded.enabled''',(store_id,feature,int(value)))
   audit(db,store_id,user,'SECTOR_MODULES_UPDATED',{'features':flags})
   return {'ok':True,'config':config(db,store_id)}

 class OrderIn(BaseModel):
  kind:str=Field(min_length=2,max_length=80)
  customer_name:str=Field(min_length=2,max_length=120)
  description:str=Field(default='',max_length=500)
  quantity:float=Field(gt=0,le=1e7)
  unit:str
  length_m:float|None=None
  width_m:float|None=None
  thickness_mm:float|None=None
  roll_code:str=Field(default='',max_length=100)
  total:float=Field(ge=0,le=1e12)
  advance:float=Field(default=0,ge=0,le=1e12)

 @app.post('/api/v11/sector/orders')
 def create_order(payload:OrderIn,request:Request,user=Depends(get_user)):
  with connection(write=True) as db:
   shop=store_from(request,user,db,['owner','manager','seller'])
   settings=check_work(db,shop['id'])
   if payload.kind not in SECTOR_DEFINITIONS[settings['store_type']]['kinds']:
    http(422,'Bu soha uchun buyurtma turi noto‘g‘ri')
   if payload.unit not in settings['units']:http(422,'Bu soha uchun o‘lchov noto‘g‘ri')
   values=(payload.quantity,payload.total,payload.advance,payload.length_m,payload.width_m,payload.thickness_mm)
   if any(v is not None and not math.isfinite(v) for v in values):http(422,'Son noto‘g‘ri')
   if payload.advance>payload.total:http(422,'Avans buyurtma summasidan oshmasin')
   if any(v is not None and v<=0 for v in (payload.length_m,payload.width_m,payload.thickness_mm)):
    http(422,'O‘lchamlar musbat bo‘lishi kerak')
   required=KIND_FEATURE.get(payload.kind,'sector_orders')
   if not settings['features'].get(required):
    http(403,'Bu buyurtma moduli Super Admin tomonidan o‘chirilgan')
   if settings['store_type']=='kilyonka' and payload.kind=='Kilyonka kesish':
    if not payload.length_m or not payload.width_m:
     http(422,'Kilyonka kesimi uchun uzunlik va eni kerak')
   order_id=uid()
   db.execute('''INSERT INTO sector_orders(id,store_id,store_type,kind,customer_name,
       description,quantity,unit,length_m,width_m,thickness_mm,roll_code,total,
       advance,status,created_at,updated_at,created_by)
       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
       (order_id,shop['id'],settings['store_type'],payload.kind,payload.customer_name.strip(),
       payload.description.strip(),payload.quantity,payload.unit,payload.length_m,
       payload.width_m,payload.thickness_mm,payload.roll_code.strip(),payload.total,
       payload.advance,'new',now(),now(),user['id']))
   audit(db,shop['id'],user,'SECTOR_ORDER_CREATED',{'id':order_id,'kind':payload.kind})
   return {'ok':True,'id':order_id}

 @app.get('/api/v11/sector/orders')
 def list_orders(request:Request,user=Depends(get_user),limit:int=100):
  if limit<1 or limit>300:http(422,'Limit noto‘g‘ri')
  with connection() as db:
   shop=store_from(request,user,db,['owner','manager','seller','warehouse'])
   settings=check_work(db,shop['id'])
   orders=allrows(db,'SELECT * FROM sector_orders WHERE store_id=? ORDER BY created_at DESC,id DESC LIMIT ?',
                  (shop['id'],limit))
   return {'items':orders,'config':settings}

 class StatusIn(BaseModel):
  status:str

 @app.put('/api/v11/sector/orders/{order_id}/status')
 def update_order_status(order_id:str,payload:StatusIn,request:Request,user=Depends(get_user)):
  if payload.status not in ('new','in_progress','ready','completed','cancelled'):
   http(422,'Buyurtma holati noto‘g‘ri')
  with connection(write=True) as db:
   shop=store_from(request,user,db,['owner','manager'])
   check_work(db,shop['id'])
   record=onerow(db,'SELECT id,status FROM sector_orders WHERE id=? AND store_id=?',(order_id,shop['id']))
   if not record:http(404,'Buyurtma topilmadi')
   if record['status'] in ('completed','cancelled') and record['status']!=payload.status:
    http(409,'Yakunlangan buyurtmani qayta ochib bo‘lmaydi')
   db.execute('UPDATE sector_orders SET status=?,updated_at=? WHERE id=? AND store_id=?',
              (payload.status,now(),order_id,shop['id']))
   audit(db,shop['id'],user,'SECTOR_ORDER_STATUS',
         {'id':order_id,'from':record['status'],'to':payload.status})
   return {'ok':True,'status':payload.status}
