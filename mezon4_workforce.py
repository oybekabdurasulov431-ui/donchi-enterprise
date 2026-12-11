"""MEZON 4 workforce attendance — per-store daily clock in/out with audit.

Additive schema only. No payroll computation or biometric tracking.
"""
from datetime import datetime, date
from zoneinfo import ZoneInfo
from fastapi import Request, Depends
from pydantic import BaseModel

TZ=ZoneInfo('Asia/Tashkent')

def install(app):
    from server import connection,allrows,onerow,uid,now,audit,get_user,store_from,http

    with connection() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS mezon4_attendance(
          id TEXT PRIMARY KEY,
          store_id TEXT NOT NULL REFERENCES stores(id),
          user_id TEXT NOT NULL REFERENCES users(id),
          work_date TEXT NOT NULL,
          started_at TEXT NOT NULL,
          ended_at TEXT,
          UNIQUE(store_id,user_id,work_date)
        );
        CREATE INDEX IF NOT EXISTS mezon4_attendance_store_day
          ON mezon4_attendance(store_id,work_date);
        """)

    def today():return datetime.now(TZ).date().isoformat()

    def selected_employee(db, shop, target):
        if not isinstance(target,str) or not target.strip():
            http(422,'Xodimni tanlang')
        employee=onerow(db,'SELECT id,active FROM users WHERE id=? AND store_id=?',
                        (target,shop['id']))
        if not employee or not employee['active']:
            http(404,'Faol xodim topilmadi')
        return employee

    @app.post('/api/v10/attendance/check-in')
    def check_in(payload:dict,request:Request,user=Depends(get_user)):
        # Only the boss or an authorized manager may mark another employee's attendance.
        with connection(write=True) as db:
            shop=store_from(request,user,db,['owner','manager'])
            target=payload.get('user_id')
            selected_employee(db,shop,target)
            if onerow(db,'SELECT id FROM mezon4_attendance WHERE store_id=? AND user_id=? AND work_date=?',
                      (shop['id'],target,today())):
                http(409,'Bu xodimning bugungi kelishi allaqachon belgilangan')
            entry=uid()
            db.execute('INSERT INTO mezon4_attendance(id,store_id,user_id,work_date,started_at) VALUES(?,?,?,?,?)',
                       (entry,shop['id'],target,today(),now()))
            audit(db,shop['id'],user,'ATTENDANCE_MANAGER_CHECK_IN',
                  {'id':entry,'employee_id':target,'work_date':today()})
            return {'ok':True,'id':entry,'employee_id':target,'work_date':today()}

    @app.post('/api/v10/attendance/check-out')
    def check_out(payload:dict,request:Request,user=Depends(get_user)):
        with connection(write=True) as db:
            shop=store_from(request,user,db,['owner','manager'])
            target=payload.get('user_id')
            selected_employee(db,shop,target)
            entry=onerow(db,'''SELECT id FROM mezon4_attendance
                   WHERE store_id=? AND user_id=? AND work_date=? AND ended_at IS NULL''',
                   (shop['id'],target,today()))
            if not entry:http(409,'Bu xodimda bugungi ochiq davomat topilmadi')
            db.execute('UPDATE mezon4_attendance SET ended_at=? WHERE id=? AND store_id=?',
                       (now(),entry['id'],shop['id']))
            audit(db,shop['id'],user,'ATTENDANCE_MANAGER_CHECK_OUT',
                  {'id':entry['id'],'employee_id':target,'work_date':today()})
            return {'ok':True,'id':entry['id'],'employee_id':target}

    @app.get('/api/v10/attendance')
    def attendance(request:Request,user=Depends(get_user),day:str|None=None):
        selected=day or today()
        try:
            if date.fromisoformat(selected).isoformat()!=selected:raise ValueError()
        except ValueError:http(422,'Sana YYYY-MM-DD shaklida bo‘lishi kerak')
        with connection() as db:
            shop=store_from(request,user,db,['owner','manager'])
            rows=allrows(db,'''SELECT u.id AS user_id,u.full_name,u.role,a.id AS attendance_id,
                  a.started_at,a.ended_at
                FROM users u LEFT JOIN mezon4_attendance a
                  ON a.user_id=u.id AND a.store_id=u.store_id AND a.work_date=?
                WHERE u.store_id=? AND u.active=1
                ORDER BY u.full_name''',(selected,shop['id']))
            for row in rows:
                row['status']=('absent' if not row['attendance_id'] else
                    ('completed' if row['ended_at'] else 'working'))
            return {'date':selected,'items':rows}
