"""CAKE attendance bridge. Only explicit in/out timestamps, never biometric data."""
import hashlib,secrets
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from fastapi import Depends,Header
from pydantic import BaseModel,Field,ConfigDict
from sqlalchemy import String,Boolean,DateTime,UniqueConstraint,select
from sqlalchemy.orm import Mapped,mapped_column,Session
from sqlalchemy.exc import IntegrityError
from .db import Base,get_db
from . import models as m
from .workday import ShiftLog
TZ=ZoneInfo("Asia/Tashkent")
class Terminal(Base):
    __tablename__="cake_terminals"
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    name:Mapped[str]=mapped_column(String(100))
    model:Mapped[str]=mapped_column(String(100))
    token_hash:Mapped[str]=mapped_column(String(64))
    active:Mapped[bool]=mapped_column(Boolean,default=True)
    last_seen:Mapped[datetime|None]=mapped_column(DateTime(timezone=True),nullable=True)
class TerminalMember(Base):
    __tablename__="cake_terminal_members"
    terminal_id:Mapped[str]=mapped_column(String(36),primary_key=True)
    code:Mapped[str]=mapped_column(String(64),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    user_id:Mapped[str]=mapped_column(String(36))
class TerminalEvent(Base):
    __tablename__="cake_terminal_events"
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    terminal_id:Mapped[str]=mapped_column(String(36))
    external_id:Mapped[str]=mapped_column(String(96))
    user_id:Mapped[str]=mapped_column(String(36))
    direction:Mapped[str]=mapped_column(String(3))
    stamp:Mapped[datetime]=mapped_column(DateTime(timezone=True))
    status:Mapped[str]=mapped_column(String(16),default="pending")
    __table_args__=(UniqueConstraint("terminal_id","external_id"),)
class DeviceIn(BaseModel):
    name:str=Field(min_length=2,max_length=100)
    model:str=Field(min_length=2,max_length=100)
class LinkIn(BaseModel):
    user_id:str
    code:str=Field(min_length=1,max_length=64)
class EventIn(BaseModel):
    model_config=ConfigDict(extra="forbid")
    event_id:str=Field(min_length=1,max_length=96)
    employee_code:str=Field(min_length=1,max_length=64)
    direction:str=Field(pattern="^(in|out)$")
    timestamp:datetime
class ReviewIn(BaseModel):
    decision:str=Field(pattern="^(approve|reject)$")
class ActiveIn(BaseModel):
    active:bool
def normalized_stamp(stamp,now):
    if stamp.tzinfo is None:raise ValueError("Vaqt mintaqasi kerak")
    stamp=stamp.astimezone(timezone.utc)
    if stamp>now+timedelta(minutes=2) or stamp<now-timedelta(days=7):raise ValueError("Vaqt ruxsat etilgan oraliqdan tashqarida")
    return stamp
def digest(token):return hashlib.sha256(token.encode()).hexdigest()
def install(app):
    from .main import tenant_user,allowed,own,uid,save,make_audit,fail
    @app.get("/api/cake/terminals")
    def listing(user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager")
        t=user.tenant_id
        devices=list(db.scalars(select(Terminal).where(Terminal.tenant_id==t)))
        staff={x.id:x.full_name for x in db.scalars(select(m.User).where(m.User.tenant_id==t,m.User.role!="shop_viewer"))}
        ev=list(db.scalars(select(TerminalEvent).where(TerminalEvent.tenant_id==t).order_by(TerminalEvent.stamp.desc()).limit(300)))
        links=list(db.scalars(select(TerminalMember).where(TerminalMember.tenant_id==t)))
        return {"devices":[{"id":d.id,"name":d.name,"model":d.model,"active":d.active,"last_seen":d.last_seen} for d in devices],"links":[{"terminal_id":x.terminal_id,"code":x.code,"name":staff.get(x.user_id,"—")} for x in links],"events":[{"id":x.id,"device":next((d.name for d in devices if d.id==x.terminal_id),"—"),"name":staff.get(x.user_id,"—"),"direction":x.direction,"stamp":x.stamp,"status":x.status} for x in ev]}
    @app.post("/api/cake/terminals")
    def create(p:DeviceIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager")
        token=secrets.token_urlsafe(32)
        d=Terminal(id=uid(),tenant_id=user.tenant_id,name=p.name,model=p.model,token_hash=digest(token),active=True)
        db.add(d);make_audit(db,user,"TERMINAL_CREATED",d.id);save(db)
        return {"id":d.id,"token":token}
    @app.post("/api/cake/terminals/{did}/rotate")
    def rotate(did:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager")
        d=own(db,Terminal,did,user.tenant_id,True);token=secrets.token_urlsafe(32);d.token_hash=digest(token)
        make_audit(db,user,"TERMINAL_KEY_ROTATED",did);save(db);return {"id":did,"token":token}
    @app.post("/api/cake/terminals/{did}/state")
    def state(did:str,p:ActiveIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager");d=own(db,Terminal,did,user.tenant_id,True);d.active=p.active
        make_audit(db,user,"TERMINAL_STATE",did);save(db);return {"ok":True}
    @app.post("/api/cake/terminals/{did}/link")
    def link(did:str,p:LinkIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager");d=own(db,Terminal,did,user.tenant_id,True)
        u=own(db,m.User,p.user_id,user.tenant_id)
        if not u.active or u.id==user.id or u.role in ("owner","shop_viewer"):fail(422,"Boshqa faol xodim tanlang")
        if db.get(TerminalMember,(did,p.code)):fail(409,"Kod allaqachon biriktirilgan")
        db.add(TerminalMember(terminal_id=did,code=p.code,tenant_id=user.tenant_id,user_id=u.id))
        make_audit(db,user,"TERMINAL_MEMBER_LINK",did);save(db);return {"ok":True}
    @app.post("/api/cake/terminal-event/{did}")
    def event(did:str,p:EventIn,authorization:str=Header(default=""),db:Session=Depends(get_db)):
        d=db.scalar(select(Terminal).where(Terminal.id==did).with_for_update())
        token=authorization[7:] if authorization.startswith("Bearer ") else ""
        if not d or not d.active or not token or not secrets.compare_digest(d.token_hash,digest(token)):fail(401,"Qurilma kaliti noto‘g‘ri")
        tenant=db.get(m.Tenant,d.tenant_id)
        if not tenant or not tenant.active:fail(403,"Sex faol emas")
        prior=db.scalar(select(TerminalEvent).where(TerminalEvent.terminal_id==did,TerminalEvent.external_id==p.event_id))
        if prior:return {"ok":True,"duplicate":True}
        link=db.get(TerminalMember,(did,p.employee_code))
        if not link or link.tenant_id!=d.tenant_id:fail(422,"Xodim kodi biriktirilmagan")
        u=own(db,m.User,link.user_id,d.tenant_id)
        if not u.active or u.role in ("owner","shop_viewer"):fail(403,"Xodim faol emas yoki davomatga kirmaydi")
        now=datetime.now(timezone.utc)
        try:stamp=normalized_stamp(p.timestamp,now)
        except ValueError as e:fail(422,str(e))
        db.add(TerminalEvent(id=uid(),tenant_id=d.tenant_id,terminal_id=did,external_id=p.event_id,user_id=u.id,direction=p.direction,stamp=stamp,status="pending"))
        d.last_seen=now
        try:db.commit()
        except IntegrityError:db.rollback();fail(409,"Qayd takrorlangan")
        return {"ok":True,"status":"pending"}
    @app.post("/api/cake/terminal-events/{eid}/review")
    def review(eid:str,p:ReviewIn,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager")
        e=own(db,TerminalEvent,eid,user.tenant_id,True)
        if e.status!="pending":fail(409,"Qayd allaqachon tekshirilgan")
        if p.decision=="reject":e.status="rejected"
        else:
            employee=own(db,m.User,e.user_id,user.tenant_id,True)
            if employee.id==user.id or employee.role in ("owner","shop_viewer"):fail(403,"O‘ziga yoki korxona egasiga davomat yozilmaydi")
            if not employee.active:fail(409,"Xodim faol emas")
            stamp=(e.stamp if e.stamp.tzinfo else e.stamp.replace(tzinfo=timezone.utc)).astimezone(TZ)
            day=stamp.date().isoformat()
            row=db.scalar(select(ShiftLog).where(ShiftLog.tenant_id==user.tenant_id,ShiftLog.user_id==e.user_id,ShiftLog.work_date==day).with_for_update())
            if e.direction=="in":
                if row and (row.entered or row.status in ("excused","absent","paid_leave")):fail(409,"Mavjud davomatni almashtirish mumkin emas")
                if not row:row=ShiftLog(id=uid(),tenant_id=user.tenant_id,user_id=e.user_id,work_date=day,status="present",entered="",exited="",note="");db.add(row)
                row.entered=stamp.isoformat()
            else:
                if not row or not row.entered or row.exited or datetime.fromisoformat(row.entered)>stamp:fail(409,"Avval to‘g‘ri kelish qaydini tasdiqlang")
                row.exited=stamp.isoformat()
            e.status="approved"
        make_audit(db,user,"TERMINAL_EVENT_"+e.status.upper(),eid);save(db);return {"ok":True}
