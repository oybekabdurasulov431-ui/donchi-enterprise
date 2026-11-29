"""DONCHI SaaS subscription limits. Additive, tenant-scoped; legacy stores are grandfathered."""
from datetime import datetime, timedelta, timezone
from fastapi import Depends, Body
from pydantic import BaseModel, Field

PLANS = {
    "START": {"monthly_uzs": 149000, "products": 1000, "users": 2, "branches": 1, "warehouses": 1,
              "modules": ["debts", "returns", "analytics", "finance", "crm"]},
    "PLUS": {"monthly_uzs": 299000, "products": 10000, "users": 7, "branches": 3, "warehouses": 3,
             "modules": ["debts", "returns", "analytics", "finance", "crm", "branches", "telegram", "delivery"]},
    "PRO": {"monthly_uzs": 599000, "products": None, "users": 25, "branches": 10, "warehouses": 10,
            "modules": ["debts", "returns", "analytics", "finance", "crm", "branches", "telegram", "delivery", "insights"]},
}
GRACE_DAYS = 3

def utcnow():
    return datetime.now(timezone.utc)

def expires_value(days):
    return (utcnow() + timedelta(days=days)).isoformat(timespec="seconds")

def subscription(db, store_id, onerow):
    return onerow(db, "SELECT * FROM saas_subscriptions WHERE store_id=?", (store_id,))

def entitlements(db, store_id, onerow):
    row = subscription(db, store_id, onerow)
    if not row:
        return {"plan": "LEGACY", "limits": None, "status": "grandfathered", "expires_at": None,
                "grace_days": GRACE_DAYS}
    plan = row["plan"]
    expiry = datetime.fromisoformat(row["expires_at"])
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    diff = (utcnow() - expiry).total_seconds()
    status = "active" if diff <= 0 else ("grace" if diff <= GRACE_DAYS * 86400 else "expired")
    return {"plan": plan, "limits": PLANS[plan], "status": status, "expires_at": row["expires_at"],
            "grace_days": GRACE_DAYS}

def require_active(db, store_id, onerow, http):
    info = entitlements(db, store_id, onerow)
    if info["status"] == "expired":
        http(402, "Obuna muddati tugagan. Ma'lumotlar saqlangan; savdoni davom ettirish uchun tarifni yangilang.")
    return info

def require_limit(db, store_id, kind, onerow, http):
    info = require_active(db, store_id, onerow, http)
    limits = info["limits"]
    if limits is None:
        return
    limit = limits[kind]
    if limit is None:
        return
    sql = {
        "products": "SELECT COUNT(*) AS n FROM products WHERE store_id=? AND active=1",
        "users": "SELECT COUNT(*) AS n FROM users WHERE store_id=? AND active=1",
        "branches": "SELECT COUNT(*) AS n FROM branches WHERE store_id=?",
    }[kind]
    used = int(onerow(db, sql, (store_id,))["n"])
    if used >= limit:
        http(409, f"{info['plan']} tarifi uchun {kind} limiti ({limit}) tugagan. Ma'lumotlar o'chirilmaydi.")

def require_module(db, store_id, module, onerow, http):
    info = require_active(db, store_id, onerow, http)
    if info["limits"] and module not in info["limits"]["modules"]:
        http(403, f"{module} funksiyasi {info['plan']} tarifida mavjud emas")

def add_subscription(db, store_id, plan, days, actor_id, uid, now):
    if plan not in PLANS:
        raise ValueError("Unknown plan")
    if not isinstance(days, int) or not 1 <= days <= 366:
        raise ValueError("Invalid subscription duration")
    current = db.execute("SELECT store_id FROM saas_subscriptions WHERE store_id=?", (store_id,)).fetchone()
    issued = now()
    expires = expires_value(days)
    if current:
        db.execute("UPDATE saas_subscriptions SET plan=?,expires_at=?,updated_at=? WHERE store_id=?",
                   (plan, expires, issued, store_id))
    else:
        db.execute("INSERT INTO saas_subscriptions(store_id,plan,expires_at,updated_at) VALUES(?,?,?,?)",
                   (store_id,plan,expires,issued))
    db.execute("UPDATE stores SET plan=? WHERE id=?", (plan,store_id))
    db.execute("INSERT INTO saas_subscription_events(id,store_id,plan,amount_uzs,days,actor_id,created_at) VALUES(?,?,?,?,?,?,?)",
               (uid(),store_id,plan,PLANS[plan]["monthly_uzs"],days,actor_id,issued))
    return expires

def install(app, connection, get_user, role, onerow, allrows, audit, uid, now, http):
    # Additive tables, never drop business data or force old stores onto new plans.
    with connection(write=True) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS saas_subscriptions(
          store_id TEXT PRIMARY KEY REFERENCES stores(id),plan TEXT NOT NULL,
          expires_at TEXT NOT NULL,updated_at TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS saas_subscription_events(
          id TEXT PRIMARY KEY,store_id TEXT NOT NULL REFERENCES stores(id),plan TEXT NOT NULL,
          amount_uzs INTEGER NOT NULL,days INTEGER NOT NULL,
          actor_id TEXT,created_at TEXT NOT NULL)""")

    class AssignPlan(BaseModel):
        plan: str
        days: int = Field(default=30,ge=1,le=366)

    @app.get("/api/saas/plans")
    def plans():
        return {"currency": "UZS", "plans": PLANS, "grace_days": GRACE_DAYS,
                "payments_connected": False, "note": "Manual activation by Super Admin"}

    @app.get("/api/saas/my-subscription")
    def my_subscription(user=Depends(get_user)):
        if user["role"] == "superadmin":
            http(403, "Do'kon hisobiga kiring")
        with connection() as db:
            info = entitlements(db, user["store_id"], onerow)
            usage = {}
            for kind, table, extra in (
                ("products", "products", " AND active=1"),
                ("users", "users", " AND active=1"),
                ("branches", "branches", "")):
                usage[kind] = onerow(db, f"SELECT COUNT(*) AS n FROM {table} WHERE store_id=?{extra}",
                                     (user["store_id"],))["n"]
            return {"subscription": info, "usage": usage}

    @app.get("/api/saas/admin/subscriptions")
    def all_subscriptions(user=Depends(get_user)):
        role(user, ["superadmin"])
        with connection() as db:
            stores = allrows(db, "SELECT id,name,plan,status FROM stores ORDER BY name")
            events = allrows(db, "SELECT * FROM saas_subscription_events ORDER BY created_at DESC LIMIT 200")
            for store in stores:
                store["subscription"] = entitlements(db, store["id"], onerow)
        return {"stores": stores, "events": events, "plans": PLANS, "payments_connected": False}

    @app.post("/api/saas/admin/subscriptions/{store_id}")
    def assign(store_id: str, payload: AssignPlan, user=Depends(get_user)):
        role(user, ["superadmin"])
        plan = payload.plan.strip().upper()
        if plan not in PLANS:
            http(422, "Tarif START, PLUS yoki PRO bo'lishi kerak")
        with connection(write=True) as db:
            if not onerow(db, "SELECT id FROM stores WHERE id=?", (store_id,)):
                http(404, "Do'kon topilmadi")
            expires = add_subscription(db, store_id, plan, payload.days, user["id"], uid, now)
            audit(db, store_id, user, "SUBSCRIPTION_ASSIGNED",
                  {"plan": plan, "days": payload.days, "expires_at": expires,
                   "payment_verified": False})
        return {"ok": True, "plan": plan, "expires_at": expires,
                "note": "Manual activation; no payment charged"}
