"""Account settings: globally unique optional login name and password rotation."""
import re
import os
import hashlib
from fastapi import Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import String, ForeignKey, select, update
from sqlalchemy.orm import Mapped, mapped_column, Session
from .db import Base, get_db
from . import models as m

class AccountLogin(Base):
    __tablename__="unum_account_logins"
    user_id:Mapped[str]=mapped_column(String(36),ForeignKey("users.id"),primary_key=True)
    username:Mapped[str]=mapped_column(String(64),unique=True,index=True)

def normalize_username(value):
    value=value.strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{2,63}",value):
        raise ValueError("Login 3–64 ta lotin harfi, raqam, nuqta, pastki chiziq yoki chiziqdan iborat bo‘lsin")
    return value

def find_user(db,login):
    login=login.strip().lower()
    if "@" in login:return db.scalar(select(m.User).where(m.User.email==login))
    alias=db.scalar(select(AccountLogin).where(AccountLogin.username==login))
    return db.get(m.User,alias.user_id) if alias else None

class AdminReset(Base):
    __tablename__='unum_admin_reset'
    fingerprint:Mapped[str]=mapped_column(String(64),primary_key=True)

def bootstrap_alias(db,email,username):
    if not email or not username:return
    admin=db.scalar(select(m.User).where(m.User.email==email,m.User.role=="superadmin",m.User.active==True).with_for_update())
    if not admin:return
    name=normalize_username(username)
    existing=db.scalar(select(AccountLogin).where(AccountLogin.username==name))
    if existing and existing.user_id!=admin.id:return
    row=db.get(AccountLogin,admin.id)
    reset=os.getenv("UNUM_ADMIN_RESET_HASH","")
    marker=hashlib.sha256(reset.encode()).hexdigest()
    if reset and re.fullmatch(r"pbkdf2_sha256\$450000\$[0-9a-f]{32}\$[0-9a-f]{64}",reset) and not db.get(AdminReset,marker):
        if row:row.username=name
        else:db.add(AccountLogin(user_id=admin.id,username=name))
        admin.password_hash=reset
        db.execute(update(m.LoginSession).where(m.LoginSession.user_id==admin.id).values(revoked=True))
        db.add(AdminReset(fingerprint=marker))
        db.commit()
    elif not row:
        db.add(AccountLogin(user_id=admin.id,username=name));db.commit()

class SettingsIn(BaseModel):
    username:str=Field(min_length=3,max_length=64)
    current_password:str=Field(min_length=1,max_length=128)
    new_password:str|None=Field(None,min_length=12,max_length=128)

def install(app):
    from .main import required_user,check_password,password_hash,make_audit,save,fail,COOKIE
    @app.get("/api/account/settings")
    def settings(user=Depends(required_user),db:Session=Depends(get_db)):
        row=db.get(AccountLogin,user.id)
        return {"username":row.username if row else "", "email":user.email,"full_name":user.full_name,"role":user.role}

    @app.post("/api/account/settings")
    def change(p:SettingsIn,response:Response,user=Depends(required_user),db:Session=Depends(get_db)):
        account=db.scalar(select(m.User).where(m.User.id==user.id).with_for_update())
        if not account or not check_password(p.current_password,account.password_hash):
            fail(403,"Joriy parol noto‘g‘ri")
        try:name=normalize_username(p.username)
        except ValueError as exc:fail(422,str(exc))
        existing=db.scalar(select(AccountLogin).where(AccountLogin.username==name))
        if existing and existing.user_id!=account.id:fail(409,"Login band")
        alias=db.get(AccountLogin,account.id)
        if alias:alias.username=name
        else:db.add(AccountLogin(user_id=account.id,username=name))
        if p.new_password:
            if p.new_password.casefold()==name.casefold() or name.casefold() in p.new_password.casefold():
                fail(422,"Yangi parolda loginni ishlatmang")
            account.password_hash=password_hash(p.new_password)
        db.execute(update(m.LoginSession).where(m.LoginSession.user_id==account.id).values(revoked=True))
        make_audit(db,account,"ACCOUNT_CREDENTIALS_CHANGED","Login yoki parol yangilandi")
        save(db);response.delete_cookie(COOKIE,path="/")
        return {"ok":True}
