"""MEZON Business AI — authenticated, read-only, same-origin metrics.
No server-side AI keys, no customer PII, no cross-store access.
The browser's existing MEZON session is the authorization boundary.
"""
from datetime import datetime, timedelta, timezone
from fastapi import Request, Depends, HTTPException
from fastapi.responses import JSONResponse

def install(app):
    from server import LOCAL_TZ, connection, onerow, allrows, get_user, store_from, role

    def context(request: Request, user):
        role(user, ["owner", "manager"])
        return user

    def current_store(request, user, db):
        context(request,user)
        return store_from(request, user, db, ["owner", "manager"])

    def today_bounds():
        local = datetime.now(LOCAL_TZ)
        start_local=local.replace(hour=0,minute=0,second=0,microsecond=0)
        end_local=start_local + timedelta(days=1)
        return (start_local.date().isoformat(),
                start_local.astimezone(timezone.utc).isoformat(timespec="seconds"),
                end_local.astimezone(timezone.utc).isoformat(timespec="seconds"))

    def safe(payload):
        return JSONResponse(payload, headers={"Cache-Control":"no-store, private","X-Content-Type-Options":"nosniff"})

    @app.get("/api/ai/live/summary")
    def summary(request: Request, user=Depends(get_user)):
        with connection() as db:
            store=current_store(request,user,db)
            sid=store["id"]
            day,start,end=today_bounds()
            sold=onerow(db, """SELECT COUNT(*) AS count, COALESCE(SUM(subtotal),0) AS subtotal
                FROM sales WHERE store_id=? AND created_at>=? AND created_at<?
                AND NOT EXISTS (SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=sales.id)""",
                (sid,start,end))
            returned=onerow(db, """SELECT COALESCE(SUM(total),0) AS amount FROM sale_returns
                WHERE store_id=? AND created_at>=? AND created_at<?
                AND NOT EXISTS (SELECT 1 FROM mezon_sale_voids v WHERE v.sale_id=sale_returns.sale_id)""",
                (sid,start,end))
            stocks=onerow(db, """SELECT COUNT(*) AS products,
                COALESCE(SUM(CASE WHEN min_stock>0 AND stock<=min_stock THEN 1 ELSE 0 END),0) AS low
                FROM products WHERE store_id=? AND active=1""", (sid,))
        return safe({"ok":True,"store":{"name":store["name"]},"day":day,
            "currency":"UZS","today_sales_count":int(sold["count"] or 0),
            "today_net_sales":round(float(sold["subtotal"] or 0)-float(returned["amount"] or 0),2),
            "active_products":int(stocks["products"] or 0),
            "low_stock_count":int(stocks["low"] or 0),"read_only":True})

    @app.get("/api/ai/live/low-stock")
    def low_stock(request: Request, user=Depends(get_user)):
        with connection() as db:
            store=current_store(request,user,db)
            rows=allrows(db, """SELECT name,unit,stock,min_stock FROM products
                WHERE store_id=? AND active=1 AND min_stock>0 AND stock<=min_stock
                ORDER BY stock ASC,name ASC LIMIT 30""",(store["id"],))
        return safe({"ok":True,"read_only":True,"items":[{
            "name":str(r["name"]),"unit":str(r["unit"]),
            "stock":float(r["stock"]),"min_stock":float(r["min_stock"])}
            for r in rows]})

    @app.get("/api/ai/live/status")
    def live_status(request: Request, user=Depends(get_user)):
        with connection() as db:
            store=current_store(request,user,db)
        return safe({"ok":True,"read_only":True,
            "permissions":["view_today_sales","view_stock_shortages"],
            "store_name":store["name"],
            "voice":"browser_speech_optional",
            "external_ai":"not_connected"})
