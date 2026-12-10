"""QANDOLAT PRO 3: branch-scoped recipes, production plans and atomic stock posting."""
import json
import math
from datetime import date, datetime
from zoneinfo import ZoneInfo
from fastapi import Depends, Request
from pydantic import BaseModel, Field

TZ = ZoneInfo("Asia/Tashkent")

class Ingredient(BaseModel):
    product_id: str = Field(min_length=1, max_length=80)
    quantity: float = Field(gt=0, le=1000000, allow_inf_nan=False)

class Recipe(BaseModel):
    output_id: str = Field(min_length=1, max_length=80)
    yield_qty: float = Field(gt=0, le=1000000, allow_inf_nan=False)
    ingredients: list[Ingredient] = Field(min_length=1, max_length=100)

class Plan(BaseModel):
    output_id: str
    day: date
    quantity: float = Field(gt=0, le=1000000, allow_inf_nan=False)

class Complete(BaseModel):
    actual_qty: float = Field(gt=0, le=1000000, allow_inf_nan=False)
    labor: float = Field(default=0, ge=0, le=1e12, allow_inf_nan=False)
    electricity: float = Field(default=0, ge=0, le=1e12, allow_inf_nan=False)
    gas: float = Field(default=0, ge=0, le=1e12, allow_inf_nan=False)
    packaging: float = Field(default=0, ge=0, le=1e12, allow_inf_nan=False)
    other: float = Field(default=0, ge=0, le=1e12, allow_inf_nan=False)

def scaled_ingredients(recipe, quantity):
    factor = quantity / recipe["yield_qty"]
    return [{"product_id": x["product_id"], "quantity": round(x["quantity"] * factor, 8)} for x in recipe["ingredients"]]

def calculate_cost(materials, extras, actual):
    material = round(sum(x["quantity"] * x["unit_cost"] for x in materials), 2)
    extra = round(sum(extras), 2)
    total = round(material + extra, 2)
    return {"material_cost": material, "extra_cost": extra, "total_cost": total,
            "unit_cost": round(total / actual, 6)}

def install(app):
    from server import (connection, allrows, onerow, uid, now, audit, get_user,
                        store_from, http, branch_for, consume_lots, adjust_branch)
    from sector_profiles import sector_config
    with connection(write=True) as db:
        # Explicit statements, compatible with both PostgreSQL and SQLite.
        db.execute("""CREATE TABLE IF NOT EXISTS qp3_recipes(
            store_id TEXT NOT NULL REFERENCES stores(id), output_id TEXT NOT NULL REFERENCES products(id),
            recipe_json TEXT NOT NULL, updated_at TEXT NOT NULL, PRIMARY KEY(store_id,output_id))""")
        db.execute("""CREATE TABLE IF NOT EXISTS qp3_plans(
            id TEXT PRIMARY KEY, store_id TEXT NOT NULL REFERENCES stores(id),
            branch_id TEXT NOT NULL REFERENCES branches(id), output_id TEXT NOT NULL REFERENCES products(id),
            work_date TEXT NOT NULL, planned_qty REAL NOT NULL, recipe_json TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'planned', actual_qty REAL, material_cost REAL,
            extra_cost REAL, total_cost REAL, unit_cost REAL, detail_json TEXT,
            created_at TEXT NOT NULL, completed_at TEXT, created_by TEXT NOT NULL REFERENCES users(id))""")
        db.execute("CREATE INDEX IF NOT EXISTS qp3_plans_scope ON qp3_plans(store_id,branch_id,work_date)")

    def scope(db, request, user):
        shop = store_from(request,user,db,["owner","manager"])
        cfg = sector_config(db,shop["id"])
        if cfg["store_type"] != "confectionery" or not cfg["features"].get("sector_production"):
            http(403,"QANDOLAT ishlab chiqarish moduli faol emas")
        return shop["id"], branch_for(db,shop["id"],request)["id"]

    def product(db, sid, pid, lock=False):
        suffix = " FOR UPDATE" if lock and hasattr(db,"conn") else ""
        p = onerow(db,"SELECT * FROM products WHERE id=? AND store_id=? AND active=1"+suffix,(pid,sid))
        if not p: http(404,"Mahsulot topilmadi")
        return p

    def recipe_get(db,sid,pid):
        row = onerow(db,"SELECT recipe_json FROM qp3_recipes WHERE store_id=? AND output_id=?",(sid,pid))
        if not row: http(409,"Avval retseptni saqlang")
        return json.loads(row["recipe_json"])

    @app.get("/api/v31/qandolat")
    def overview(request:Request, day:date|None=None, user=Depends(get_user)):
        day = day or datetime.now(TZ).date()
        with connection() as db:
            sid,bid=scope(db,request,user)
            items=allrows(db,"""SELECT p.id,p.name,p.unit,p.cost,COALESCE(b.qty,0) AS stock
              FROM products p LEFT JOIN branch_stock b ON b.product_id=p.id AND b.store_id=p.store_id AND b.branch_id=?
              WHERE p.store_id=? AND p.active=1 ORDER BY p.name""",(bid,sid))
            lookup={p["id"]:p for p in items}
            recipes=[]
            for row in allrows(db,"SELECT * FROM qp3_recipes WHERE store_id=? ORDER BY updated_at DESC",(sid,)):
                r=json.loads(row["recipe_json"])
                valid=r["output_id"] in lookup and all(x["product_id"] in lookup for x in r["ingredients"])
                preview=None
                if valid:
                    preview=calculate_cost([dict(x,unit_cost=lookup[x["product_id"]]["cost"]) for x in r["ingredients"]],[],r["yield_qty"])
                recipes.append(dict(r,valid=valid,preview=preview))
            plans=allrows(db,"""SELECT q.*,p.name AS output_name FROM qp3_plans q JOIN products p ON p.id=q.output_id
              WHERE q.store_id=? AND q.branch_id=? AND q.work_date=? ORDER BY q.created_at DESC""",(sid,bid,day.isoformat()))
            for p in plans:
                p.pop("recipe_json",None)
                p.pop("detail_json",None)
            return {"day":day.isoformat(),"products":items,"recipes":recipes,"plans":plans}

    @app.put("/api/v31/qandolat/recipe")
    def save_recipe(payload:Recipe,request:Request,user=Depends(get_user)):
        with connection(write=True) as db:
            sid,bid=scope(db,request,user)
            product(db,sid,payload.output_id)
            ids=[x.product_id for x in payload.ingredients]
            if payload.output_id in ids or len(ids)!=len(set(ids)):
                http(422,"Tayyor mahsulot yoki takroriy xomashyo retseptga kiritilmaydi")
            for pid in ids: product(db,sid,pid)
            body=payload.model_dump()
            db.execute("""INSERT INTO qp3_recipes(store_id,output_id,recipe_json,updated_at) VALUES(?,?,?,?)
              ON CONFLICT(store_id,output_id) DO UPDATE SET recipe_json=excluded.recipe_json,updated_at=excluded.updated_at""",
              (sid,payload.output_id,json.dumps(body,ensure_ascii=False),now()))
            audit(db,sid,user,"QP3_RECIPE_SAVED",{"output_id":payload.output_id})
        return {"ok":True}

    @app.post("/api/v31/qandolat/plan")
    def create_plan(payload:Plan,request:Request,user=Depends(get_user)):
        with connection(write=True) as db:
            sid,bid=scope(db,request,user)
            product(db,sid,payload.output_id)
            r=recipe_get(db,sid,payload.output_id)
            for line in scaled_ingredients(r,payload.quantity):
                product(db,sid,line["product_id"])
                if line["quantity"]<=0 or line["quantity"]>1e12: http(422,"Xomashyo miqdori noto‘g‘ri")
            pid=uid()
            db.execute("""INSERT INTO qp3_plans(id,store_id,branch_id,output_id,work_date,planned_qty,recipe_json,created_at,created_by)
              VALUES(?,?,?,?,?,?,?,?,?)""",(pid,sid,bid,payload.output_id,payload.day.isoformat(),payload.quantity,json.dumps(r),now(),user["id"]))
            audit(db,sid,user,"QP3_PLAN_CREATED",{"id":pid})
        return {"ok":True,"id":pid}

    @app.post("/api/v31/qandolat/plan/{pid}/complete")
    def complete_plan(pid:str,payload:Complete,request:Request,user=Depends(get_user)):
        with connection(write=True) as db:
            sid,bid=scope(db,request,user)
            plan=onerow(db,"SELECT * FROM qp3_plans WHERE id=? AND store_id=? AND branch_id=?",(pid,sid,bid))
            if not plan: http(404,"Ishlab chiqarish rejasi topilmadi")
            if plan["status"]=="completed": return {"ok":True,"duplicate":True,"id":pid}
            claimed=db.execute("UPDATE qp3_plans SET status='posting' WHERE id=? AND store_id=? AND branch_id=? AND status='planned'",(pid,sid,bid))
            if claimed.rowcount!=1: http(409,"Reja allaqachon bajarilgan yoki band")
            r=json.loads(plan["recipe_json"])
            lines=scaled_ingredients(r,plan["planned_qty"])
            locked={key:product(db,sid,key,True) for key in sorted({plan["output_id"],*(x["product_id"] for x in lines)})}
            materials=[]
            for x in lines:
                q=x["quantity"]; key=x["product_id"]; p=locked[key]
                if not math.isfinite(q) or q<=0: http(422,"Xomashyo miqdori noto‘g‘ri")
                if not math.isfinite(p["cost"]) or p["cost"]<0: http(409,"Xomashyo tannarxini tekshiring")
                # Atomic conditional decrement; transaction rolls back all prior lines on failure.
                c=db.execute("UPDATE branch_stock SET qty=qty-? WHERE store_id=? AND branch_id=? AND product_id=? AND qty>=?",(q,sid,bid,key,q))
                if c.rowcount!=1: http(409,p["name"]+": filialda xomashyo yetarli emas")
                c=db.execute("UPDATE products SET stock=stock-? WHERE store_id=? AND id=? AND stock>=?",(q,sid,key,q))
                if c.rowcount!=1: http(409,p["name"]+": umumiy qoldiq yetarli emas")
                consume_lots(db,sid,bid,key,q)
                db.execute("INSERT INTO movements(id,store_id,product_id,delta,reason,note,created_at,user_id,branch_id) VALUES(?,?,?,?,?,?,?,?,?)",
                           (uid(),sid,key,-q,"qp3_material",pid,now(),user["id"],bid))
                materials.append(dict(x,unit_cost=p["cost"],unit=p["unit"],name=p["name"]))
            costs=calculate_cost(materials,[payload.labor,payload.electricity,payload.gas,payload.packaging,payload.other],payload.actual_qty)
            out=locked[plan["output_id"]]
            if not math.isfinite(out["cost"]) or out["cost"]<0 or out["stock"]<0: http(409,"Tayyor mahsulot tannarxi yoki qoldig‘i noto‘g‘ri")
            avg=round((out["stock"]*out["cost"]+costs["total_cost"])/(out["stock"]+payload.actual_qty),6)
            adjust_branch(db,sid,bid,out["id"],payload.actual_qty)
            db.execute("UPDATE products SET stock=stock+?,cost=? WHERE id=? AND store_id=?",(payload.actual_qty,avg,out["id"],sid))
            db.execute("INSERT INTO movements(id,store_id,product_id,delta,reason,note,created_at,user_id,branch_id) VALUES(?,?,?,?,?,?,?,?,?)",
                       (uid(),sid,out["id"],payload.actual_qty,"qp3_output",pid,now(),user["id"],bid))
            db.execute("""UPDATE qp3_plans SET status='completed',actual_qty=?,material_cost=?,extra_cost=?,total_cost=?,unit_cost=?,detail_json=?,completed_at=?
              WHERE id=? AND store_id=? AND branch_id=?""",
              (payload.actual_qty,costs["material_cost"],costs["extra_cost"],costs["total_cost"],costs["unit_cost"],
               json.dumps({"materials":materials,"expenses":payload.model_dump()},ensure_ascii=False),now(),pid,sid,bid))
            audit(db,sid,user,"QP3_PRODUCTION_COMPLETED",{"id":pid,"total_cost":costs["total_cost"]})
        return {"ok":True,"id":pid,**costs}


    @app.get("/api/v31/qandolat/reports")
    def reports(request:Request, day:date|None=None,user=Depends(get_user)):
        from datetime import timedelta, timezone
        from server import features_for
        day=day or datetime.now(TZ).date()
        start=datetime.combine(day,datetime.min.time(),TZ).astimezone(timezone.utc).isoformat()
        end=datetime.combine(day+timedelta(days=1),datetime.min.time(),TZ).astimezone(timezone.utc).isoformat()
        with connection() as db:
            sid,bid=scope(db,request,user)
            flags=features_for(db,sid)
            cfg=sector_config(db,sid)
            result={"day":day.isoformat(),"scope":"store","shops":[],"returns":[],"deliveries":[],"profit":None}
            if flags.get("debts") and flags.get("crm"):
                result["shops"]=allrows(db,"""SELECT c.id,c.name,c.phone,c.address,
                    COALESCE((SELECT SUM(s.debt) FROM sales s WHERE s.store_id=c.store_id AND s.customer_id=c.id AND NOT EXISTS(SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=s.id)),0) AS issued,
                    COALESCE((SELECT SUM(p.amount) FROM debt_payments p WHERE p.store_id=c.store_id AND p.customer_id=c.id),0) AS paid,
                    COALESCE((SELECT SUM(r.credit_reduction) FROM sale_returns r WHERE r.store_id=c.store_id AND r.customer_id=c.id AND NOT EXISTS(SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=r.sale_id)),0) AS returned
                    FROM customers c WHERE c.store_id=? AND c.customer_type='shop' AND c.active=1 ORDER BY c.name,c.id LIMIT 200""",(sid,))
                for c in result["shops"]: c["remaining"]=round(c["issued"]-c["paid"]-c["returned"],2)
            if flags.get("returns"):
                result["returns"]=allrows(db,"""SELECT r.id,r.created_at,c.name AS customer_name,si.name AS product_name,
                    ri.qty,ri.price,ri.cost,ri.qty*ri.price AS returned_value,ri.qty*ri.cost AS returned_cost
                    FROM return_items ri JOIN sale_returns r ON r.id=ri.return_id
                    JOIN sale_items si ON si.id=ri.sale_item_id JOIN sales s ON s.id=r.sale_id
                    LEFT JOIN customers c ON c.id=r.customer_id AND c.store_id=r.store_id
                    WHERE r.store_id=? AND s.store_id=? AND r.created_at>=? AND r.created_at<?
                    AND NOT EXISTS(SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=r.sale_id)
                    ORDER BY r.created_at DESC LIMIT 300""",(sid,sid,start,end))
            if flags.get("delivery") and cfg["features"].get("sector_delivery"):
                result["deliveries"]=allrows(db,"""SELECT d.id,d.destination,d.driver,d.status,d.sale_id,d.fee,d.created_at,
                    c.name AS customer_name FROM deliveries d LEFT JOIN customers c ON c.id=d.customer_id AND c.store_id=d.store_id
                    WHERE d.store_id=? AND d.created_at>=? AND d.created_at<? ORDER BY d.created_at DESC LIMIT 200""",(sid,start,end))
            if flags.get("finance") and flags.get("analytics"):
                def amount(sql): return round(float(onerow(db,sql,(sid,start,end))["amount"] or 0),2)
                sales=amount("""SELECT COALESCE(SUM(s.subtotal),0) AS amount FROM sales s
                    WHERE s.store_id=? AND s.created_at>=? AND s.created_at<? AND NOT EXISTS(SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=s.id)""")
                returned=amount("""SELECT COALESCE(SUM(r.total),0) AS amount FROM sale_returns r
                    WHERE r.store_id=? AND r.created_at>=? AND r.created_at<? AND NOT EXISTS(SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=r.sale_id)""")
                sold_cost=amount("""SELECT COALESCE(SUM(si.qty*si.cost),0) AS amount FROM sale_items si JOIN sales s ON s.id=si.sale_id
                    WHERE s.store_id=? AND s.created_at>=? AND s.created_at<? AND NOT EXISTS(SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=s.id)""")
                returned_cost=amount("""SELECT COALESCE(SUM(ri.qty*ri.cost),0) AS amount FROM return_items ri JOIN sale_returns r ON r.id=ri.return_id
                    WHERE r.store_id=? AND r.created_at>=? AND r.created_at<? AND NOT EXISTS(SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=r.sale_id)""")
                expenses=amount("SELECT COALESCE(SUM(amount),0) AS amount FROM expenses WHERE store_id=? AND created_at>=? AND created_at<?")
                result["profit"]={"sales":sales,"returns":returned,"net_sales":round(sales-returned,2),
                    "net_cost":round(sold_cost-returned_cost,2),"expenses":expenses,
                    "net_profit":round(sales-returned-sold_cost+returned_cost-expenses,2),
                    "note":"Tayyor mahsulot tannarxidagi ishlab chiqarish xarajatlarini umumiy xarajatlarda takrorlamang. Qaytgan tovar qayta omborga kiradi; yaroqsiz tovar chiqimi alohida rasmiylashtiriladi."}
            return result
