"""Isolated 1.1 tests for expenses, access control, staff tasks and salary accounting."""
import os
import tempfile
from pathlib import Path
TMP=tempfile.TemporaryDirectory(prefix='qandolat-1-1-tests-')
os.environ['DATABASE_URL']='sqlite:///'+str(Path(TMP.name)/'v11.sqlite3')
os.environ['SUPERADMIN_EMAIL']='admin-v11@example.com'
os.environ['SUPERADMIN_PASSWORD']='test-super-admin-pass-12345678'
os.environ.pop('RAILWAY_ENVIRONMENT_ID',None)

from fastapi.testclient import TestClient
from app.main import app


def login(client,email,password):
    r=client.post('/api/auth/login',json={'email':email,'password':password})
    assert r.status_code==200,r.text


def create(client,path,data,expected=200):
    r=client.post(path,json=data)
    assert r.status_code==expected,(path,r.text)
    return r.json()


def test_expenses_staff_salary_tenant_separation():
    with TestClient(app) as c:
        login(c,'admin-v11@example.com','test-super-admin-pass-12345678')
        a=create(c,'/api/admin/tenants',{'name':'Pishiriq sex A','owner_email':'a-owner-v11@example.com','owner_name':'Egasi A','owner_password':'owner-password-12345'})
        b=create(c,'/api/admin/tenants',{'name':'Pishiriq sex B','owner_email':'b-owner-v11@example.com','owner_name':'Egasi B','owner_password':'owner-password-23456'})
        assert a['id']!=b['id']
        assert c.get('/api/expenses').status_code==403

        login(c,'a-owner-v11@example.com','owner-password-12345')
        staff=create(c,'/api/staff',{'email':'baker-v11@example.com','full_name':'Qandolatchi A','password':'baker-password-12345','role':'baker'})
        expense=create(c,'/api/expenses',{'category':'utilities','amount':120000,'method':'transfer','spent_on':'2026-12-07','note':'Elektr uchun'})
        assert expense['amount']==120000
        assert create(c,'/api/expenses',{'category':'salary','amount':50000,'method':'cash','spent_on':'2026-12-07'},422)
        create(c,'/api/staff/tasks',{'assignee_id':staff['id'],'title':'100 dona tort tayyorlash','due_on':'2026-12-09'})
        create(c,'/api/attendance',{'user_id':staff['id'],'work_date':'2026-12-07','status':'present'})
        r=c.put('/api/staff/'+staff['id']+'/salary',json={'monthly_amount':3000000})
        assert r.status_code==200,r.text
        create(c,'/api/staff/'+staff['id']+'/salary-payments',{'period':'2026-12','amount':900000,'method':'cash'})
        ss=c.get('/api/expenses/summary?month=2026-12')
        assert ss.status_code==200,ss.text
        assert ss.json()['expenses']==120000
        assert ss.json()['salary_payments']==900000
        assert ss.json()['cash_out']==1020000
        assert c.get('/api/staff/overview').json()['open_tasks']==1
        assert c.get('/api/staff/overview').json()['present_days']==1
        assert c.get('/api/staff/salaries').json()['settings'][0]['monthly_amount']==3000000
        assert len(c.get('/api/staff/tasks').json())==1

        login(c,'baker-v11@example.com','baker-password-12345')
        assert c.get('/api/expenses').status_code==403
        assert c.get('/api/staff/salaries').status_code==403
        own_tasks=c.get('/api/staff/tasks').json()
        assert len(own_tasks)==1
        taskid=own_tasks[0]['id']
        assert c.patch('/api/staff/tasks/'+taskid,json={'status':'done'}).status_code==200
        assert c.patch('/api/staff/tasks/'+taskid,json={'status':'cancelled'}).status_code==403
        assert c.post('/api/expenses',json={'category':'rent','amount':2,'method':'cash','spent_on':'2026-12-07'}).status_code==403

        login(c,'b-owner-v11@example.com','owner-password-23456')
        assert c.get('/api/expenses').json()==[]
        assert c.get('/api/staff/tasks').json()==[]
        assert c.get('/api/staff/overview').json()['total']==1
        assert c.get('/api/staff/salaries').json()['payments']==[]
        assert c.patch('/api/staff/'+staff['id']+'/status',json={'active':False}).status_code==404
        assert c.post('/api/staff/tasks',json={'assignee_id':staff['id'],'title':'Begona xodim topshirig‘i'}).status_code==404

        login(c,'a-owner-v11@example.com','owner-password-12345')
        assert c.patch('/api/staff/'+staff['id']+'/status',json={'active':False}).status_code==200
        login_response=c.post('/api/auth/login',json={'email':'baker-v11@example.com','password':'baker-password-12345'})
        assert login_response.status_code==401
        assert c.get('/api/staff/tasks').json()[0]['status']=='done'
