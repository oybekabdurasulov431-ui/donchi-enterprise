"""Store-isolated workforce profiles, schedules, attendance exceptions and payroll previews.

Payroll previews are informational, not automatic wage payments or deductions.
"""
from calendar import monthrange
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from fastapi import Depends, Request
from pydantic import BaseModel, Field

TZ = ZoneInfo("Asia/Tashkent")
DAYS = {"1","2","3","4","5","6","7"}

class EmployeeProfile(BaseModel):
    duties: str = Field(default="", max_length=2000)
    phone: str = Field(default="", max_length=40)
    address: str = Field(default="", max_length=300)
    salary_monthly: int = Field(default=0, ge=0, le=1000000000)
    start_time: str = "09:00"
    end_time: str = "18:00"
    days: list[int] = Field(default_factory=lambda:[1,2,3,4,5])
    late_rate_per_hour: int = Field(default=10000, ge=0, le=1000000)

class LedgerEntry(BaseModel):
    client_id: str = Field(min_length=8,max_length=80)
    kind: str = Field(pattern="^(advance|loan|advance_repayment|loan_repayment|salary_payment)$")
    amount: int = Field(gt=0,le=1000000000,strict=True)
    day: date
    note: str = Field(min_length=1,max_length=500)

def ledger_totals(rows):
    totals={k:0 for k in ("advance","loan","advance_repayment","loan_repayment","salary_payment")}
    for row in rows:totals[row["kind"]]+=row["amount"]
    return {**totals,"advance_balance":totals["advance"]-totals["advance_repayment"],"loan_balance":totals["loan"]-totals["loan_repayment"]}

def worked_minutes(entry):
    if not entry or not entry.get("started_at") or not entry.get("ended_at"):return 0
    try:
        a,z=[datetime.fromisoformat(entry[k].replace("Z","+00:00")) for k in ("started_at","ended_at")]
        if not a.tzinfo:a=a.replace(tzinfo=TZ)
        if not z.tzinfo:z=z.replace(tzinfo=TZ)
        return max(0,int((z-a).total_seconds()/60))
    except (ValueError,TypeError):return 0

class AttendanceException(BaseModel):
    day: str
    kind: str
    note: str = Field(default="", max_length=500)

def minutes(hhmm):
    try:
        a,b=map(int,hhmm.split(":"))
        if 0<=a<24 and 0<=b<60 and len(hhmm)==5:return a*60+b
    except (ValueError,AttributeError):
        pass
    raise ValueError("HH:MM")

def install(app):
    from server import connection,allrows,onerow,uid,now,audit,get_user,store_from,http
    with connection() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS workforce_profiles(
           store_id TEXT NOT NULL, user_id TEXT NOT NULL,
           duties TEXT NOT NULL DEFAULT '', salary_monthly INTEGER NOT NULL DEFAULT 0,
           start_time TEXT NOT NULL DEFAULT '09:00',
           end_time TEXT NOT NULL DEFAULT '18:00',
           days TEXT NOT NULL DEFAULT '1,2,3,4,5',
           late_rate_per_hour INTEGER NOT NULL DEFAULT 10000,
           PRIMARY KEY(store_id,user_id));
        CREATE TABLE IF NOT EXISTS workforce_contacts(
          store_id TEXT NOT NULL, user_id TEXT NOT NULL,
          phone TEXT NOT NULL DEFAULT '', address TEXT NOT NULL DEFAULT '',
          PRIMARY KEY(store_id,user_id));
        CREATE TABLE IF NOT EXISTS workforce_ledger_entries(
          id TEXT PRIMARY KEY,store_id TEXT NOT NULL,user_id TEXT NOT NULL,client_id TEXT NOT NULL,
          kind TEXT NOT NULL,amount INTEGER NOT NULL,work_date TEXT NOT NULL,note TEXT NOT NULL,
          actor_id TEXT NOT NULL,created_at TEXT NOT NULL,UNIQUE(store_id,client_id));
        CREATE INDEX IF NOT EXISTS workforce_ledger_person ON workforce_ledger_entries(store_id,user_id);
        CREATE TABLE IF NOT EXISTS workforce_exceptions(
           store_id TEXT NOT NULL,user_id TEXT NOT NULL,work_date TEXT NOT NULL,
           kind TEXT NOT NULL,note TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL,
           PRIMARY KEY(store_id,user_id,work_date));
        """)

    def employee(db,store_id,user_id):
        result=onerow(db,"SELECT id,full_name,role,active FROM users WHERE id=? AND store_id=?",
                      (user_id,store_id))
        if not result:http(404,"Xodim topilmadi")
        return result

    def profile(db,store_id,user_id):
        return onerow(db,"SELECT * FROM workforce_profiles WHERE store_id=? AND user_id=?",
                      (store_id,user_id))

    @app.get("/api/v21/workforce")
    def workforce(request:Request,user=Depends(get_user)):
        with connection() as db:
            shop=store_from(request,user,db,["owner","manager"])
            rows=allrows(db,"""SELECT u.id,u.full_name,u.role,u.active,p.duties,p.salary_monthly,
             p.start_time,p.end_time,p.days,p.late_rate_per_hour,c.phone,c.address FROM users u
             LEFT JOIN workforce_profiles p ON p.store_id=u.store_id AND p.user_id=u.id
             LEFT JOIN workforce_contacts c ON c.store_id=u.store_id AND c.user_id=u.id
             WHERE u.store_id=? ORDER BY u.full_name""",(shop["id"],))
            for row in rows:
                row["days"]=[int(x) for x in (row["days"] or "1,2,3,4,5").split(",")]
                row["phone"]=row["phone"] or ""
                row["address"]=row["address"] or ""
                row["salary_monthly"]=row["salary_monthly"] or 0
                row["start_time"]=row["start_time"] or "09:00"
                row["end_time"]=row["end_time"] or "18:00"
                row["late_rate_per_hour"]=row["late_rate_per_hour"] if row["late_rate_per_hour"] is not None else 10000
            return {"items":rows}

    @app.put("/api/v21/workforce/{user_id}/profile")
    def update_profile(user_id:str,data:EmployeeProfile,request:Request,user=Depends(get_user)):
        with connection(write=True) as db:
            shop=store_from(request,user,db,["owner"])
            employee(db,shop["id"],user_id)
            try:
                start,end=minutes(data.start_time),minutes(data.end_time)
            except ValueError:http(422,"Vaqt HH:MM formatida bo‘lsin")
            if end<=start:http(422,"Hozircha faqat bir kun ichidagi ish smenasi qo‘llanadi")
            if not data.days or len(set(data.days))!=len(data.days) or any(str(d) not in DAYS for d in data.days):
                http(422,"Ish kunlarini dushanbadan yakshanbagacha tanlang")
            db.execute("""INSERT INTO workforce_profiles
             (store_id,user_id,duties,salary_monthly,start_time,end_time,days,late_rate_per_hour)
             VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(store_id,user_id) DO UPDATE SET
             duties=excluded.duties,salary_monthly=excluded.salary_monthly,
             start_time=excluded.start_time,end_time=excluded.end_time,
             days=excluded.days,late_rate_per_hour=excluded.late_rate_per_hour""",
             (shop["id"],user_id,data.duties,data.salary_monthly,data.start_time,
              data.end_time,",".join(map(str,sorted(data.days))),data.late_rate_per_hour))
            db.execute("""INSERT INTO workforce_contacts(store_id,user_id,phone,address)
                VALUES(?,?,?,?) ON CONFLICT(store_id,user_id) DO UPDATE SET
                phone=excluded.phone,address=excluded.address""",
                (shop["id"],user_id,data.phone.strip(),data.address.strip()))
            audit(db,shop["id"],user,"WORKFORCE_PROFILE",{"user_id":user_id})
            return {"ok":True}

    @app.get("/api/v21/workforce/me")
    def workforce_me(request:Request,user=Depends(get_user)):
        with connection() as db:
            shop=store_from(request,user,db)
            p=profile(db,shop["id"],user["id"])
            contact=onerow(db,"SELECT phone,address FROM workforce_contacts WHERE store_id=? AND user_id=?",
                           (shop["id"],user["id"]))
            return {"id":user["id"],"full_name":user["full_name"],"role":user["role"],
                "duties":p["duties"] if p else "",
                "salary_monthly":int(p["salary_monthly"]) if p else 0,
                "start_time":p["start_time"] if p else "09:00",
                "end_time":p["end_time"] if p else "18:00",
                "days":[int(x) for x in p["days"].split(",")] if p else [],
                "phone":contact["phone"] if contact else "",
                "address":contact["address"] if contact else ""}

    @app.put("/api/v21/workforce/{user_id}/details")
    def workforce_details(user_id:str,data:dict,request:Request,user=Depends(get_user)):
        with connection(write=True) as db:
            shop=store_from(request,user,db,["owner"])
            target=employee(db,shop["id"],user_id)
            name=data.get("full_name")
            duties=data.get("duties")
            if not isinstance(name,str) or not 2<=len(name.strip())<=120:
                http(422,"Xodim ismi noto‘g‘ri")
            if not isinstance(duties,str) or len(duties)>2000:
                http(422,"Vazifa noto‘g‘ri")
            if user_id==user["id"]:
                http(403,"O‘z rolingizni bu yerda o‘zgartira olmaysiz")
            role_value=data.get("role")
            if role_value not in ("manager","seller","warehouse"):
                http(422,"Xodim rolini tanlang")
            db.execute("UPDATE users SET full_name=?,role=?,session_version=session_version+1 WHERE id=? AND store_id=?",
                (name.strip(),role_value,user_id,shop["id"]))
            db.execute("""INSERT INTO workforce_profiles(store_id,user_id,duties) VALUES(?,?,?)
                ON CONFLICT(store_id,user_id) DO UPDATE SET duties=excluded.duties""",
                (shop["id"],user_id,duties.strip()))
            audit(db,shop["id"],user,"WORKFORCE_DETAILS",{"user_id":user_id,"role":role_value})
            return {"ok":True}

    @app.put("/api/v21/workforce/{user_id}/password")
    def workforce_password(user_id:str,data:dict,request:Request,user=Depends(get_user)):
        with connection(write=True) as db:
            shop=store_from(request,user,db,["owner"])
            employee(db,shop["id"],user_id)
            password=data.get("password")
            if not isinstance(password,str) or len(password)<10 or len(password)>128:
                http(422,"Parol kamida 10 belgi bo‘lishi kerak")
            from server import pwdhash
            db.execute("UPDATE users SET password_hash=?,session_version=session_version+1 WHERE id=? AND store_id=?",
                (pwdhash(password),user_id,shop["id"]))
            audit(db,shop["id"],user,"WORKFORCE_PASSWORD_RESET",{"user_id":user_id})
            return {"ok":True}

    @app.put("/api/v21/workforce/{user_id}/day")
    def set_day(user_id:str,data:AttendanceException,request:Request,user=Depends(get_user)):
        if data.kind not in ("unpaid_excused","paid_leave","unexcused","clear"):
            http(422,"Davomat sababi noto‘g‘ri")
        try:
            selected=date.fromisoformat(data.day)
            if selected.isoformat()!=data.day:raise ValueError()
        except ValueError:http(422,"Sana YYYY-MM-DD bo‘lishi kerak")
        with connection(write=True) as db:
            shop=store_from(request,user,db,["owner","manager"])
            employee(db,shop["id"],user_id)
            if data.kind=="clear":
                db.execute("DELETE FROM workforce_exceptions WHERE store_id=? AND user_id=? AND work_date=?",
                           (shop["id"],user_id,data.day))
            else:
                db.execute("""INSERT INTO workforce_exceptions
                 (store_id,user_id,work_date,kind,note,created_at) VALUES(?,?,?,?,?,?)
                 ON CONFLICT(store_id,user_id,work_date) DO UPDATE SET
                 kind=excluded.kind,note=excluded.note,created_at=excluded.created_at""",
                 (shop["id"],user_id,data.day,data.kind,data.note,now()))
            audit(db,shop["id"],user,"WORKFORCE_DAY",{"employee":user_id,"date":data.day,"kind":data.kind})
            return {"ok":True}

    @app.get("/api/v21/workforce/{user_id}/ledger")
    def ledger(user_id:str,request:Request,user=Depends(get_user)):
        with connection() as db:
            shop=store_from(request,user,db)
            if user["role"]!="owner" and user["id"]!=user_id:http(403,"Hisob-kitob uchun ruxsat yo‘q")
            employee(db,shop["id"],user_id)
            rows=allrows(db,"SELECT id,kind,amount,work_date,note,created_at FROM workforce_ledger_entries WHERE store_id=? AND user_id=? ORDER BY work_date DESC,created_at DESC,id",(shop["id"],user_id))
            return {"items":rows,"totals":ledger_totals(rows)}

    @app.post("/api/v21/workforce/{user_id}/ledger")
    def add_ledger(user_id:str,data:LedgerEntry,request:Request,user=Depends(get_user)):
        with connection(write=True) as db:
            shop=store_from(request,user,db,["owner"])
            employee(db,shop["id"],user_id)
            if data.day>datetime.now(TZ).date() or not data.note.strip():http(422,"Sana va izohni tekshiring")
            db.execute("UPDATE users SET active=active WHERE store_id=? AND id=?",(shop["id"],user_id))
            prior=onerow(db,"SELECT id,user_id,kind,amount,work_date,note FROM workforce_ledger_entries WHERE store_id=? AND client_id=?",(shop["id"],data.client_id))
            if prior:
                if (prior["user_id"],prior["kind"],prior["amount"],prior["work_date"],prior["note"])!=(user_id,data.kind,data.amount,data.day.isoformat(),data.note.strip()):http(409,"Qayd identifikatori takrorlangan")
                return {"ok":True,"id":prior["id"]}
            totals=ledger_totals(allrows(db,"SELECT kind,amount FROM workforce_ledger_entries WHERE store_id=? AND user_id=?",(shop["id"],user_id)))
            if data.kind in ("advance_repayment","loan_repayment") and data.amount>totals[data.kind.replace("_repayment","_balance")]:http(422,"Qoldiqdan ortiq to‘lov yozib bo‘lmaydi")
            entry=uid()
            db.execute("INSERT INTO workforce_ledger_entries(id,store_id,user_id,client_id,kind,amount,work_date,note,actor_id,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",(entry,shop["id"],user_id,data.client_id,data.kind,data.amount,data.day.isoformat(),data.note.strip(),user["id"],now()))
            audit(db,shop["id"],user,"WORKFORCE_LEDGER",{"id":entry,"employee":user_id,"kind":data.kind,"amount":data.amount})
            return {"ok":True,"id":entry}

    @app.get("/api/v21/workforce/{user_id}/payroll")
    def payroll(user_id:str,request:Request,month:str|None=None,user=Depends(get_user)):
        period=month or datetime.now(TZ).strftime("%Y-%m")
        try:
            year,mon=map(int,period.split("-"))
            if not 2000<=year<=2100 or not 1<=mon<=12 or period!=f"{year:04d}-{mon:02d}":raise ValueError()
        except ValueError:http(422,"Oy YYYY-MM formatida bo‘lsin")
        with connection() as db:
            shop=store_from(request,user,db)
            if user["role"] not in ("owner","manager") and user["id"]!=user_id:
                http(403,"Faqat o‘z oyligingizni ko‘rishingiz mumkin")
            emp=employee(db,shop["id"],user_id)
            p=profile(db,shop["id"],user_id)
            if not p:http(404,"Avval xodim ish jadvalini saqlang")
            days={int(x) for x in p["days"].split(",")}
            start=minutes(p["start_time"])
            month_start=date(year,mon,1)
            last=monthrange(year,mon)[1]
            records=allrows(db,"""SELECT work_date,started_at,ended_at FROM mezon4_attendance
                WHERE store_id=? AND user_id=? AND work_date>=? AND work_date<=?""",
                (shop["id"],user_id,month_start.isoformat(),date(year,mon,last).isoformat()))
            attendance={r["work_date"]:r for r in records}
            exceptions=allrows(db,"""SELECT work_date,kind,note FROM workforce_exceptions
               WHERE store_id=? AND user_id=? AND work_date>=? AND work_date<=?""",
               (shop["id"],user_id,month_start.isoformat(),date(year,mon,last).isoformat()))
            reasons={r["work_date"]:r for r in exceptions}
            scheduled=[date(year,mon,d) for d in range(1,last+1)
                       if date(year,mon,d).isoweekday() in days]
            scheduled_count=len(scheduled)
            salary=int(p["salary_monthly"])
            daily=salary/scheduled_count if scheduled_count else 0
            today=datetime.now(TZ).date()
            summary=[]
            unpaid=0
            unexcused=0
            unrecorded=0
            late_suggested=0
            worked=0
            for day in [date(year,mon,d) for d in range(1,last+1)]:
                key=day.isoformat()
                entry=attendance.get(key)
                exc=reasons.get(key)
                is_scheduled=day in scheduled
                kind=exc["kind"] if exc else ("present" if entry else ("rest" if not is_scheduled else ("pending" if day>=today else "unrecorded")))
                if not is_scheduled and not entry:kind="rest"
                if kind=="unpaid_excused":unpaid+=1
                if kind=="unexcused":unexcused+=1
                if kind=="unrecorded":unrecorded+=1
                delay=0
                if is_scheduled and entry and entry["started_at"] and not exc:
                    try:
                        arrived=datetime.fromisoformat(entry["started_at"].replace("Z","+00:00"))
                        if arrived.tzinfo is None:arrived=arrived.replace(tzinfo=TZ)
                        local=arrived.astimezone(TZ)
                        if local.date()==day:delay=max(0,local.hour*60+local.minute-start)
                    except (ValueError,TypeError):pass
                if is_scheduled and entry and kind=="present":worked+=1
                # Full 60-minute periods; no wage deduction without a lawful approval process.
                suggested=(delay//60)*int(p["late_rate_per_hour"])
                late_suggested+=suggested
                summary.append({"day":key,"status":kind,"check_in":entry["started_at"] if entry else None,
                  "check_out":entry["ended_at"] if entry else None,"late_minutes":delay,
                  "suggested_penalty":suggested,"worked_minutes":worked_minutes(entry),"note":exc["note"] if exc else ""})
            unpaid_total=unpaid+unexcused
            gross=max(0,round(salary-unpaid_total*daily))
            return {"employee":emp["full_name"],"month":period,"salary_monthly":salary,
              "working_days":scheduled_count,"recorded_days":worked,
              "unpaid_excused_days":unpaid,"unpaid_excused_amount":round(unpaid*daily),
              "unexcused_days":unexcused,"unrecorded_days":unrecorded,
              "unpaid_total_days":unpaid_total,"unpaid_total_amount":round(unpaid_total*daily),
              "daily_rate":round(daily),"gross_preview":gross,
              "late_suggested_total":late_suggested,
              "net_preview":gross,"net_after_suggested_penalty":max(0,gross-late_suggested),
              "note":"Tasdiqlangan to‘lanmaydigan va sababsiz kunlar oylik hisobidan chiqariladi. Qayd yo‘q kunlarni rahbar tekshiradi. Kechikish summasi faqat taxminiy; ish haqidan avtomatik ushlanmaydi. Pullik ta’til saqlanadi.",
              "worked_minutes":sum(d["worked_minutes"] for d in summary),"days":summary}
