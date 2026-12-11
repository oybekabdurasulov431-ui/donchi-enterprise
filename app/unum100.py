"""UNUM 10: read-only seven-day dashboard, using the existing daily ledger."""
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from fastapi import Depends
from sqlalchemy.orm import Session
from .db import get_db
TZ=ZoneInfo("Asia/Tashkent")
def install(app):
    from .main import tenant_user,allowed
    @app.get("/api/v100/dashboard")
    def dashboard(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","accountant")
        today=datetime.now(TZ).date()
        days=[app.state.unum_daily(today-timedelta(days=6-i),user.tenant_id,db) for i in range(7)]
        return {"days":[{"day":d["day"],"sales":d["net_sales"],"receipts":d["cash"]+d["card"]+d["transfer"]+d["dispatch_paid"],"produced":d["produced"],"expenses":d["expenses"]} for d in days]}
