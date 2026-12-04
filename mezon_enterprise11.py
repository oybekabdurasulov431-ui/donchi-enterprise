"""MEZON Enterprise 11 staging extensions.

Read-only business intelligence and explicit, audited proposals.  All owner
queries are tenant scoped. No automatic purchases or database restores.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from math import isfinite
from typing import Literal
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, Field
from server import app, connection, get_user, store_from, allrows, onerow, audit, uid, now, role

FLAGS = ("ai_advisor","multi_branch","cashflow","auto_reorder","risk_monitor","disaster_recovery")
FLAG_DEFAULTS = {key: False for key in FLAGS}

def init():
    with connection(write=True) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS mezon11_feature_flags(
            store_id TEXT NOT NULL REFERENCES stores(id), flag TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 0, updated_at TEXT NOT NULL,
            PRIMARY KEY(store_id,flag))""")
        db.execute("""CREATE TABLE IF NOT EXISTS mezon11_reorder_proposals(
            id TEXT PRIMARY KEY, store_id TEXT NOT NULL REFERENCES stores(id),
            product_id TEXT NOT NULL REFERENCES products(id),
            quantity REAL NOT NULL, status TEXT NOT NULL DEFAULT 'draft',
            created_by TEXT NOT NULL, created_at TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS mezon11_branches(
            id TEXT PRIMARY KEY, store_id TEXT NOT NULL REFERENCES stores(id),
            name TEXT NOT NULL, address TEXT NOT NULL DEFAULT '',
            active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL)""")
        db.execute("CREATE INDEX IF NOT EXISTS idx_mezon11_proposals_store ON mezon11_reorder_proposals(store_id,status)")
        db.execute("CREATE INDEX IF NOT EXISTS idx_mezon11_branches_store ON mezon11_branches(store_id)")
init()

def owner_data(request, user, allowed=("owner","manager")):
    with connection() as db:
        store = store_from(request,user,db,allowed=allowed)
        sid=store['id']
        flags={k: False for k in FLAGS}
        for item in allrows(db,"SELECT flag,enabled FROM mezon11_feature_flags WHERE store_id=?",(sid,)):
            if item['flag'] in flags: flags[item['flag']]=bool(item['enabled'])
    return sid,flags

def must_flag(flags,key):
    if not flags.get(key): raise HTTPException(403,"Bu imkoniyat hali do‘koningiz uchun yoqilmagan")

@app.get("/api/enterprise11/overview")
def overview(request:Request,user=Depends(get_user)):
    sid,flags=owner_data(request,user)
    with connection() as db:
        sums=onerow(db,"SELECT COUNT(*) AS n, COALESCE(SUM(subtotal),0) AS turnover,COALESCE(SUM(cash_paid+card_paid),0) AS received,COALESCE(SUM(debt),0) AS credit FROM sales WHERE store_id=?",(sid,))
        expense=onerow(db,"SELECT COALESCE(SUM(amount),0) AS spent FROM expenses WHERE store_id=?",(sid,))
        payments=onerow(db,"SELECT COALESCE(SUM(amount),0) AS repaid FROM debt_payments WHERE store_id=?",(sid,))
        products=onerow(db,"SELECT COUNT(*) AS n, SUM(CASE WHEN active=1 AND stock<=min_stock THEN 1 ELSE 0 END) AS low FROM products WHERE store_id=?",(sid,))
        branch=onerow(db,"SELECT COUNT(*) AS n FROM mezon11_branches WHERE store_id=? AND active=1",(sid,))
    return {"store_id":sid,"enabled":flags,"sales":int(sums['n']),"turnover":round(float(sums['turnover']),2),
      "received":round(float(sums['received']),2),"open_credit_estimate":round(max(0,float(sums['credit'])-float(payments['repaid'])),2),
      "expenses":round(float(expense['spent']),2),"low_stock":int(products['low'] or 0),
      "product_count":int(products['n']),"branches":int(branch['n'])}

@app.get("/api/enterprise11/advisor")
def advisor(request:Request,user=Depends(get_user)):
    sid,flags=owner_data(request,user);must_flag(flags,'ai_advisor')
    data=overview(request,user);advice=[]
    if data["low_stock"]>0: advice.append({"kind":"stock","level":"attention","title":"Ombor qoldig‘i","detail":f"{data['low_stock']} ta mahsulot belgilangan minimal qoldiqqa yetgan.","action":"Auto Reorder ro‘yxatini tekshirish"})
    if data["open_credit_estimate"]>0: advice.append({"kind":"debt","level":"info","title":"Qarzdorlik nazorati","detail":"Jami savdo qarzi va qaytarilgan to‘lovlar asosida hisoblangan taxminiy qoldiq.","action":"Mijoz qarzlarini alohida tekshirish"})
    if data["expenses"]>data["received"] and data["sales"]>0:advice.append({"kind":"cash","level":"attention","title":"Pul oqimi","detail":"Jami xarajatlar qayd etilgan savdo tushumidan yuqori.","action":"Davrlar kesimida tahlil qilish"})
    if not advice:advice.append({"kind":"general","level":"ok","title":"Hozircha ogohlantirish yo‘q","detail":"Tekshirilgan oddiy ko‘rsatkichlar bo‘yicha keskin holat topilmadi.","action":"Hisobotlarni kuzatish"})
    return {"mode":"transparent_rule_based","ai_model_connected":False,"source":"Mavjud MEZON operatsion jadvallari","items":advice}

@app.get("/api/enterprise11/cashflow")
def cashflow(request:Request,user=Depends(get_user)):
    sid,flags=owner_data(request,user);must_flag(flags,'cashflow')
    with connection() as db:
        received=onerow(db,"SELECT COALESCE(SUM(cash_paid+card_paid),0) AS n FROM sales WHERE store_id=?",(sid,))['n']
        repayments=onerow(db,"SELECT COALESCE(SUM(amount),0) AS n FROM debt_payments WHERE store_id=?",(sid,))['n']
        spent=onerow(db,"SELECT COALESCE(SUM(amount),0) AS n FROM expenses WHERE store_id=?",(sid,))['n']
        sales=allrows(db,"SELECT substr(created_at,1,10) AS day,COUNT(*) AS n,COALESCE(SUM(cash_paid+card_paid),0) AS amount FROM sales WHERE store_id=? GROUP BY substr(created_at,1,10) ORDER BY day DESC LIMIT 30",(sid,))
    inflow=float(received)+float(repayments)
    return {"period":"All recorded history","currency":"UZS","recorded_inflow":round(inflow,2),
        "recorded_expenses":round(float(spent),2),"recorded_net":round(inflow-float(spent),2),
        "daily_sales":list(reversed(sales)),
        "note":"Bank, yetkazib beruvchi va inkassatsiya operatsiyalari kiritilmagan bo‘lishi mumkin; bu to‘liq bank balans emas."}

@app.get("/api/enterprise11/branches")
def branches(request:Request,user=Depends(get_user)):
    sid,flags=owner_data(request,user);must_flag(flags,'multi_branch')
    with connection() as db:
        items=allrows(db,"SELECT id,name,address,active,created_at FROM mezon11_branches WHERE store_id=? ORDER BY created_at DESC",(sid,))
    return {"items":items,"note":"Filiallar reyestri; alohida filial kassa/ombor ajratilishi keyingi bosqichda."}

class BranchIn(BaseModel):
    name:str=Field(min_length=2,max_length=90)
    address:str=Field(default="",max_length=160)

@app.post("/api/enterprise11/branches")
def add_branch(body:BranchIn,request:Request,user=Depends(get_user)):
    sid,flags=owner_data(request,user,("owner",));must_flag(flags,'multi_branch')
    with connection(write=True) as db:
        bid=uid()
        db.execute("INSERT INTO mezon11_branches(id,store_id,name,address,created_at) VALUES(?,?,?,?,?)",(bid,sid,body.name.strip(),body.address.strip(),now()))
        audit(db,sid,user,"MEZON11_BRANCH_CREATED",{"branch_id":bid})
    return {"id":bid,"created":True}

@app.get("/api/enterprise11/reorder")
def reorder(request:Request,user=Depends(get_user)):
    sid,flags=owner_data(request,user);must_flag(flags,'auto_reorder')
    with connection() as db:
        items=allrows(db,"SELECT id,name,sku,stock,min_stock,unit FROM products WHERE store_id=? AND active=1 AND stock<=min_stock ORDER BY (min_stock-stock) DESC LIMIT 100",(sid,))
        proposals=allrows(db,"SELECT id,product_id,quantity,status,created_at FROM mezon11_reorder_proposals WHERE store_id=? ORDER BY created_at DESC LIMIT 40",(sid,))
    for item in items:item["suggested_quantity"]=round(max(1.0,float(item["min_stock"])-float(item["stock"])),2)
    return {"items":items,"proposals":proposals,"automatic_orders_sent":False}

class ProposalIn(BaseModel):
    product_id:str=Field(min_length=1,max_length=80)
    quantity:float=Field(gt=0,le=1e8)

@app.post("/api/enterprise11/reorder/proposals")
def propose(body:ProposalIn,request:Request,user=Depends(get_user)):
    sid,flags=owner_data(request,user,("owner","manager"));must_flag(flags,'auto_reorder')
    if not isfinite(body.quantity):raise HTTPException(422,"Miqdor noto‘g‘ri")
    with connection(write=True) as db:
        p=onerow(db,"SELECT id FROM products WHERE id=? AND store_id=? AND active=1",(body.product_id,sid))
        if not p:raise HTTPException(404,"Mahsulot topilmadi")
        identifier=uid()
        db.execute("INSERT INTO mezon11_reorder_proposals(id,store_id,product_id,quantity,created_by,created_at) VALUES(?,?,?,?,?,?)",(identifier,sid,body.product_id,body.quantity,user["id"],now()))
        audit(db,sid,user,"MEZON11_REORDER_PROPOSED",{"proposal_id":identifier,"product_id":body.product_id})
    return {"id":identifier,"status":"draft","sent_to_supplier":False}

@app.get("/api/enterprise11/risk")
def risks(request:Request,user=Depends(get_user)):
    sid,flags=owner_data(request,user);must_flag(flags,"risk_monitor")
    with connection() as db:
        shifts=allrows(db,"SELECT id,variance,closed_at FROM cash_shifts WHERE store_id=? AND status='closed' AND variance IS NOT NULL AND ABS(variance)>0 ORDER BY closed_at DESC LIMIT 25",(sid,))
        returns=onerow(db,"SELECT COUNT(*) AS n FROM sale_returns WHERE store_id=?",(sid,))
        moved=onerow(db,"SELECT COUNT(*) AS n FROM movements WHERE store_id=? AND delta<0",(sid,))
    findings=[{"level":"review","type":"shift_variance","id":x["id"],"variance":x["variance"]} for x in shifts]
    return {"findings":findings,"return_count":int(returns["n"]),"negative_stock_movements":int(moved["n"]),
      "notice":"Indikatorlar xodim aybini yoki firibgarlikni isbotlamaydi; odam tomonidan tekshirish talab etiladi."}

@app.get("/api/enterprise11/flags")
def flags_view(user=Depends(get_user)):
    role(user,("superadmin",))
    with connection() as db:
        rows=allrows(db,"SELECT f.store_id,s.name AS store_name,f.flag,f.enabled,f.updated_at FROM mezon11_feature_flags f JOIN stores s ON s.id=f.store_id ORDER BY f.store_id,f.flag LIMIT 1000")
    return {"available":list(FLAGS),"default_enabled":False,"items":rows}

class FlagIn(BaseModel):
    enabled:bool

@app.put("/api/enterprise11/flags/{store_id}/{flag}")
def update_flag(store_id:str,flag:str,body:FlagIn,user=Depends(get_user)):
    role(user,("superadmin",))
    if flag not in FLAGS:raise HTTPException(422,"Modul tanlanmagan")
    with connection(write=True) as db:
        if not onerow(db,"SELECT id FROM stores WHERE id=?",(store_id,)):raise HTTPException(404,"Do‘kon topilmadi")
        db.execute("""INSERT INTO mezon11_feature_flags(store_id,flag,enabled,updated_at) VALUES(?,?,?,?)
          ON CONFLICT(store_id,flag) DO UPDATE SET enabled=excluded.enabled,updated_at=excluded.updated_at""",
          (store_id,flag,int(body.enabled),now()))
        audit(db,None,user,"MEZON11_FLAG_CHANGED",{"store_id":store_id,"flag":flag,"enabled":body.enabled})
    return {"ok":True,"flag":flag,"enabled":body.enabled}

@app.get("/api/enterprise11/recovery")
def recovery(user=Depends(get_user)):
    role(user,("superadmin",))
    with connection() as db:
        db.execute("SELECT 1").fetchone()
        stores=onerow(db,"SELECT COUNT(*) AS n FROM stores",())
    return {"database":"connected","stores":int(stores["n"]),
      "backup_status":"not_verified","last_restore_test":"not_verified",
      "restore_enabled":False,"automatic_backup_config":"verify_in_Railway_dashboard",
      "safety":"No database restore or delete action exposed by this API."}
