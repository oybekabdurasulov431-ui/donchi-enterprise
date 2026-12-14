"""Standalone QANDOLAT attendance: additive schema, audited records and payroll preview."""
from calendar import monthrange
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import String, Integer, UniqueConstraint, select
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as m

TZ=ZoneInfo("Asia/Tashkent")
class ShiftLog(Base):
    __tablename__="qp_workday_logs"
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    user_id:Mapped[str]=mapped_column(String(36))
    work_date:Mapped[str]=mapped_column(String(10))
    status:Mapped[str]=mapped_column(String(24),default="present")
    entered:Mapped[str]=mapped_column(String(40),default="")
    exited:Mapped[str]=mapped_column(String(40),default="")
    note:Mapped[str]=mapped_column(String(500),default="")
    __table_args__=(UniqueConstraint("tenant_id","user_id","work_date"),)
class WorkProfile(Base):
    __tablename__="qp_work_profiles"
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    user_id:Mapped[str]=mapped_column(String(36))
    duties:Mapped[str]=mapped_column(String(500),default="")
    start:Mapped[str]=mapped_column(String(5),default="08:00")
    end:Mapped[str]=mapped_column(String(5),default="18:00")
    weekdays:Mapped[str]=mapped_column(String(20),default="1,2,3,4,5,6")
    late_rate:Mapped[int]=mapped_column(Integer,default=10000)
    __table_args__=(UniqueConstraint("tenant_id","user_id"),)
class StaffContact(Base):
    __tablename__="cake_staff_contacts"
    user_id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    phone:Mapped[str]=mapped_column(String(40),default="")
    address:Mapped[str]=mapped_column(String(300),default="")

class MarkIn(BaseModel):
    user_id:str
    work_date:date
    action:str=Field(pattern="^(in|out|excused|absent|paid_leave)$")
    note:str=Field(default="",max_length=500)
class ProfileIn(BaseModel):
    duties:str=Field(default="",max_length=500)
    start:str=Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")
    end:str=Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")
    weekdays:list[int]=Field(min_length=1,max_length=7)
    late_rate:int=Field(default=10000,ge=0,le=1000000)

def calculate_preview(salary,scheduled,unpaid,late_minutes,rate):
    daily=salary/scheduled if scheduled else 0
    gross=max(0,round(salary-unpaid*daily))
    return {"daily_rate":round(daily),"salary":salary,"scheduled_days":scheduled,"unpaid_amount":salary-gross,
            "unpaid_days":unpaid,"gross_preview":gross,"late_suggested":sum(x//60*rate for x in late_minutes)}

def delay_minutes(stamp,start):
    if not stamp:return 0
    t=datetime.fromisoformat(stamp).astimezone(TZ)
    h,minute=map(int,start.split(":"))
    return max(0,t.hour*60+t.minute-h*60-minute)

def install(app):
    from .main import tenant_user, allowed, own, uid, make_audit, save, asdict, fail
    def get_log(db,t,e,d):
        return db.scalar(select(ShiftLog).where(ShiftLog.tenant_id==t,ShiftLog.user_id==e,ShiftLog.work_date==d))
    def get_profile(db,t,e):
        return db.scalar(select(WorkProfile).where(WorkProfile.tenant_id==t,WorkProfile.user_id==e))
    @app.post("/api/workday")
    def mark(p:MarkIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        t=user.tenant_id
        allowed(user,"owner","manager")
        employee=own(db,m.User,p.user_id,t,lock=True)
        if employee.id==user.id or employee.role in ('owner','shop_viewer'):fail(403,"O‘ziga yoki korxona egasiga davomat yozilmaydi")
        if not employee.active:fail(409,"Xodim faol emas")
        now=datetime.now(TZ)
        if p.work_date>now.date():fail(422,"Kelajak kunini belgilab bo‘lmaydi")
        if p.action in ("in","out") and p.work_date!=now.date():fail(422,"Keldi-ketdi faqat bugungi sana uchun")
        if p.action=="excused" and not p.note.strip():fail(422,"Sababini yozing")
        d=p.work_date.isoformat(); row=get_log(db,t,p.user_id,d)
        if row is None:
            if p.action=="out":fail(409,"Avval kelish vaqtini belgilang")
            row=ShiftLog(id=uid(),tenant_id=t,user_id=p.user_id,work_date=d,status="present",entered="",exited="",note="")
            db.add(row)
        if p.action=="in":
            if row.entered:fail(409,"Kelish vaqti allaqachon belgilangan")
            if row.status in ("excused","absent","paid_leave"):fail(409,"Bu kun uchun boshqa holat belgilangan")
            row.entered=now.isoformat();row.status="present"
        elif p.action=="out":
            if not row.entered or row.exited:fail(409,"Ochiq davomat yo‘q")
            row.exited=now.isoformat()
        else:
            if row.entered:fail(409,"Ishga kelgan kunni kelmagan deb belgilash mumkin emas")
            row.status=p.action
        row.note=p.note
        make_audit(db,user,"WORKDAY_"+p.action.upper(),p.user_id+":"+d)
        save(db);return asdict(row)
    @app.put("/api/workday/profile/{employee_id}")
    def profile(employee_id:str,p:ProfileIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager");employee=own(db,m.User,employee_id,user.tenant_id,lock=True)
        if employee.id==user.id or employee.role in ("owner","shop_viewer"):fail(403,"O‘ziga ish jadvali belgilanmaydi")
        if p.start>=p.end or len(set(p.weekdays))!=len(p.weekdays) or any(x not in range(1,8) for x in p.weekdays):fail(422,"Ish jadvalini tekshiring")
        r=get_profile(db,user.tenant_id,employee_id)
        if not r:r=WorkProfile(id=uid(),tenant_id=user.tenant_id,user_id=employee_id);db.add(r)
        r.duties=p.duties;r.start=p.start;r.end=p.end;r.weekdays=",".join(map(str,sorted(p.weekdays)));r.late_rate=p.late_rate
        make_audit(db,user,"WORK_PROFILE",employee_id);save(db);return asdict(r)
    @app.get("/api/workday")
    def listing(month:str|None=None,mine:bool=False,user=Depends(tenant_user),db:Session=Depends(get_db)):
        if not mine:allowed(user,"owner","manager","accountant")
        t=user.tenant_id;today=datetime.now(TZ).date();month=month or today.strftime("%Y-%m")
        try:
            first=date.fromisoformat(month+"-01")
            if first.strftime("%Y-%m")!=month:raise ValueError()
        except ValueError:fail(422,"Oy YYYY-MM formatida bo‘lsin")
        employees=list(db.scalars(select(m.User).where(m.User.tenant_id==t,m.User.active==True,m.User.role.notin_(['owner','shop_viewer']), *([m.User.id==user.id] if mine else [m.User.id!=user.id]))))
        rows=list(db.scalars(select(ShiftLog).where(ShiftLog.tenant_id==t,ShiftLog.work_date.like(month+"%"))))
        profiles={x.user_id:x for x in db.scalars(select(WorkProfile).where(WorkProfile.tenant_id==t))}
        salaries={x.user_id:x.monthly_amount for x in db.scalars(select(m.SalarySetting).where(m.SalarySetting.tenant_id==t))}
        legacy=list(db.scalars(select(m.Attendance).where(m.Attendance.tenant_id==t,m.Attendance.work_date.like(month+"%"))))
        eligible_ids={e.id for e in employees}
        rows=[x for x in rows if x.user_id in eligible_ids]
        result=[]
        for e in employees:
            p=profiles.get(e.id)
            er=[x for x in rows if x.user_id==e.id]
            lookup={x.work_date:x for x in er}
            previous={x.work_date:x.status for x in legacy if x.user_id==e.id and x.work_date not in lookup}
            weekdays=set(map(int,p.weekdays.split(","))) if p else {1,2,3,4,5,6}
            dates=[date(first.year,first.month,i) for i in range(1,monthrange(first.year,first.month)[1]+1)]
            scheduled=[d for d in dates if d.isoweekday() in weekdays]
            past=[d for d in scheduled if d<=today]
            unpaid=sum((lookup[d.isoformat()].status in ("excused","absent") if d.isoformat() in lookup else previous.get(d.isoformat())=="absent") for d in past)
            pending=sum(d<today and d.isoformat() not in lookup and d.isoformat() not in previous for d in past)
            late=[delay_minutes(x.entered,p.start if p else "08:00") for x in er if x.work_date in {d.isoformat() for d in scheduled} and x.entered]
            paid=sum(x.amount for x in db.scalars(select(m.SalaryPayment).where(m.SalaryPayment.tenant_id==t,m.SalaryPayment.user_id==e.id,m.SalaryPayment.period==month)))
            preview=calculate_preview(salaries.get(e.id,0),len(scheduled),unpaid,late,p.late_rate if p else 10000)
            preview["worked_minutes"]=sum(max(0,int((datetime.fromisoformat(x.exited)-datetime.fromisoformat(x.entered)).total_seconds()/60)) for x in er if x.entered and x.exited)
            worked=sum(1 for d in past if (bool(lookup[d.isoformat()].entered) if d.isoformat() in lookup else previous.get(d.isoformat())=="present"))
            preview["earned_preview"]=round(worked*salaries.get(e.id,0)/len(scheduled)) if scheduled else 0
            preview["net_after_suggested"]=max(0,preview["gross_preview"]-preview["late_suggested"])
            preview["remaining_salary"]=max(0,preview["gross_preview"]-paid)
            preview["overpayment"]=max(0,paid-preview["gross_preview"])
            result.append({"id":e.id,"name":e.full_name,"role":e.role,"profile":asdict(p) if p else None,"preview":preview if mine or user.role in ("owner","accountant") else None,"paid":paid if mine or user.role in ("owner","accountant") else None,"unrecorded":pending,"today":asdict(lookup[today.isoformat()]) if today.isoformat() in lookup else None})
        by_id={x["id"]:x for x in result}
        logs=[]
        for x in rows:
            row=asdict(x); e=by_id.get(x.user_id); p=profiles.get(x.user_id)
            row["worked_minutes"]=max(0,int((datetime.fromisoformat(x.exited)-datetime.fromisoformat(x.entered)).total_seconds()/60)) if x.entered and x.exited else 0
            days=set(map(int,p.weekdays.split(","))) if p else {1,2,3,4,5,6}
            scheduled_day=date.fromisoformat(x.work_date).isoweekday() in days
            row["late_minutes"]=delay_minutes(x.entered,p.start if p else "08:00") if scheduled_day else 0
            row["late_suggested"]=row["late_minutes"]//60*(p.late_rate if p else 10000) if mine or user.role in ("owner","accountant") else None
            row["unpaid_amount"]=e["preview"]["daily_rate"] if scheduled_day and x.status in ("excused","absent") and e and e["preview"] else None
            logs.append(row)
        return {"month":month,"today":today.isoformat(),"employees":result,"logs":logs,"note":"Tasdiqlangan to‘lanmaydigan kunlar hisoblanadi. Qaydi yo‘q kunlarni rahbar tekshiradi. Kechikish summasi avtomatik ushlanmaydi."}
