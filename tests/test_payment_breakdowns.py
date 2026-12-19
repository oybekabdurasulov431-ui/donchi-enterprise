"""Payment breakdowns preserve legacy unknown supplier methods and accounting totals."""
import os
import subprocess
import sys
from pathlib import Path

def test_payment_breakdowns(tmp_path):
    env={**os.environ,'DONCHI_DB_ENGINE':'sqlite',
         'DONCHI_DATA_DIR':str(tmp_path)}
    script=r'''
from fastapi.testclient import TestClient
from server import app,connection,onerow,shift_money
from server import uid,now,pwdhash,create_store,StoreCreate
create_store(StoreCreate(name='Payment Test',username='testowner',owner_name='Test Owner',password='Strong-Local-Test-Password!!',plan='Enterprise'),user={'role':'superadmin','id':None,'username':'test-admin'})
c=TestClient(app,base_url='https://testserver')
def post(path,body):
    r=c.post(path,json=body,headers={'Origin':'https://testserver'})
    assert r.status_code in (200,201),r.text
    return r.json()
post('/api/login',{'username':'testowner','password':'Strong-Local-Test-Password!!'})
pid=post('/api/products',{'name':'Yem','sku':'Y-01','unit':'qop','price':200,'cost':100,'stock':10})['id']
cid=post('/api/v6/companies',{'name':'Test supplier'})['id']
def purchase(ref,paid,**kwargs):
    return post('/api/v6/purchases',{'company_id':cid,'reference':ref,'lines':[{'product_id':pid,'qty':1,'unit_cost':100}],'paid':paid,**kwargs})
purchase('OLD',20)
purchase('NEW',10,cash_paid=6,card_paid=4)
assert c.post('/api/v6/companies/'+cid+'/pay',headers={'Origin':'https://testserver'},json={'amount':90,'cash_paid':60,'card_paid':20}).status_code==422
post('/api/v6/companies/'+cid+'/pay',{'amount':100,'cash_paid':60,'card_paid':40})
supplier=c.get('/api/v6/companies').json()['companies'][0]
assert (supplier['paid'],supplier['cash_paid'],supplier['card_paid'],supplier['unknown_paid'],supplier['debt'])==(130,66,44,20,70),supplier
mixed=next(e for e in supplier['payment_events'] if e['amount']==100)
assert (mixed['cash_paid'],mixed['card_paid'])==(60,40),mixed
assert len(mixed['references'])==2,mixed
bill=next(b for b in supplier['bills'] if b['amount']>b['paid'])
post('/api/v5/bills/'+bill['id']+'/pay',{'amount':10,'cash_paid':0,'card_paid':10})
supplier=c.get('/api/v6/companies').json()['companies'][0]
assert supplier['card_paid']==54 and supplier['debt']==60,supplier
customer=post('/api/customers',{'name':'Test customer','phone':'','address':''})['id']
post('/api/shifts/open',{'opening_cash':1000})
post('/api/sales',{'client_id':'test-sale','customer_id':customer,'lines':[{'product_id':pid,'qty':1,'unit_price':200}],'cash_paid':0,'card_paid':0})
payment={'client_id':'test-mixed','customer_id':customer,'amount':90,'cash_paid':50,'card_paid':40,'method':'mixed'}
post('/api/debts/pay',payment)
assert post('/api/debts/pay',payment)['duplicate']
ledger=c.get('/api/v6/customers/'+customer+'/ledger').json()
assert ledger['balance']==110,ledger
p=next(e for e in ledger['entries'] if e['kind']=='payment')
assert (p['method'],p['cash_paid'],p['card_paid'])==('mixed',50,40),p
receipt=c.get('/api/debts/payments/'+p['id']+'/receipt').json()['payment']
assert (receipt['cash_paid'],receipt['card_paid'])==(50,40),receipt
events=c.get('/api/customer360/'+customer).json()['events']
assert any(e['kind']=='payment' and e['cash_paid']==50 and e['card_paid']==40 for e in events),events
with connection() as db:
    shift=onerow(db,"SELECT * FROM cash_shifts WHERE status='open'")
    assert shift_money(db,shift)['expected_live']==1050
'''
    p=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).resolve().parents[1],env=env,capture_output=True,text=True,timeout=60)
    assert p.returncode==0,p.stdout+'\n'+p.stderr
