"""Independent receipt/ledger/cancel smoke test. Uses only a temporary DB."""
import os, tempfile, sys
from pathlib import Path
T=tempfile.TemporaryDirectory(prefix='qandolat-receipts-')
os.environ['DATABASE_URL']='sqlite:///'+str(Path(T.name)/'temporary.sqlite')
os.environ['SUPERADMIN_EMAIL']='check-admin@example.com'
os.environ['SUPERADMIN_PASSWORD']='Strong-Staging-Only-Admin-2026'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from app.main import app

def request(c, method, uri, payload=None, expected=200):
    r=getattr(c,method)(uri,**({'json':payload} if payload is not None else {}))
    assert r.status_code==expected,(method,uri,r.status_code,r.text)
    return r.json()

with TestClient(app) as c:
    request(c,'post','/api/auth/login',{'email':'check-admin@example.com','password':'Strong-Staging-Only-Admin-2026'})
    request(c,'post','/api/admin/tenants',{'name':'Sex-1','owner_email':'owner-1@example.com','owner_name':'Sex Owner 1','owner_password':'Temporary-Password-1-Long'})
    request(c,'post','/api/admin/tenants',{'name':'Sex-2','owner_email':'owner-2@example.com','owner_name':'Sex Owner 2','owner_password':'Temporary-Password-2-Long'})
    request(c,'post','/api/auth/login',{'email':'owner-1@example.com','password':'Temporary-Password-1-Long'})
    camera=request(c,'post','/api/cameras',{'name':'Sex kamerasi','brand':'Dahua','model':'TEST-1','location':'Sex','protocol':'onvif'})
    assert request(c,'get','/api/cameras')[0]['stream_status']=='not_connected'
    product=request(c,'post','/api/products',{'name':'Pishiriq','sku':'P-1','price':10000,'shelf_life_days':3})
    customer=request(c,'post','/api/customers',{'name':'Kafe-1','customer_type':'shop'})
    order=request(c,'post','/api/orders',{'product_id':product['id'],'customer_id':customer['id'],'qty':3})
    payment=request(c,'post',f"/api/orders/{order['id']}/payments",{'amount':10000,'method':'cash'})
    rc=request(c,'get',f"/api/orders/{order['id']}/receipt")
    assert rc['document_type']=='INTERNAL_RECEIPT_NOT_FISCAL' and rc['summary']['remaining']==20000
    pr=request(c,'get',f"/api/orders/{order['id']}/payments/{payment['id']}/receipt")
    assert pr['payment_receipt']['amount']==10000
    request(c,'post',f"/api/orders/{order['id']}/cancel",{'reason':'Tizim test'},409)
    delivery=request(c,'post','/api/deliveries',{'order_id':order['id'],'driver_name':'Kuryer','address':'Test manzil'})
    # No finished goods stock yet -> cannot deliver; cancel also remains blocked
    request(c,'post',f"/api/orders/{order['id']}/cancel",{'reason':'Test bekor'},409)
    order2=request(c,'post','/api/orders',{'product_id':product['id'],'customer_id':customer['id'],'qty':1})
    request(c,'post',f"/api/orders/{order2['id']}/cancel",{'reason':'Mijoz voz kechdi'})
    request(c,'post',f"/api/orders/{order2['id']}/cancel",{'reason':'Yana bekor'},409)
    request(c,'post',f"/api/orders/{order2['id']}/payments",{'amount':500,'method':'cash'},409)
    ingredient=request(c,'post','/api/ingredients',{'name':'Un','unit':'kg','min_stock':0,'cost_per_unit':5000})
    request(c,'post',f"/api/ingredients/{ingredient['id']}/restock",{'amount':5})
    request(c,'post',f"/api/products/{product['id']}/recipe",{'ingredient_id':ingredient['id'],'qty_per_product':0.1})
    batch=request(c,'post','/api/batches',{'product_id':product['id'],'qty':3,'lot_code':'RECEIPT-CHECK-LOT'})
    request(c,'post',f"/api/batches/{batch['id']}/complete",{})
    request(c,'post',f"/api/deliveries/{delivery['id']}/complete",{})
    ret=request(c,'post',f"/api/orders/{order['id']}/returns",{'qty':3,'reason':'Mahsulot qaytdi'})
    receipt=request(c,'get',f"/api/orders/{order['id']}/returns/{ret['id']}/receipt")
    assert receipt['return_receipt']['amount']==30000
    request(c,'post',f"/api/orders/{order['id']}/refunds",{'amount':11000,'method':'cash','reason':'Mijozga qaytarildi'},422)
    refund=request(c,'post',f"/api/orders/{order['id']}/refunds",{'amount':10000,'method':'cash','reason':'Mijozga qaytarildi'})
    request(c,'post',f"/api/orders/{order['id']}/refunds",{'amount':100,'method':'cash','reason':'Yana qaytarish'},422)
    refund_receipt=request(c,'get',f"/api/orders/{order['id']}/refunds/{refund['id']}/receipt")
    assert refund_receipt['refund_receipt']['amount']==10000
    assert request(c,'get',f"/api/orders/{order['id']}/receipt")['summary']['remaining']==0
    ledger=request(c,'get',f"/api/customers/{customer['id']}/debt-ledger")
    assert ledger['totals']['remaining']==0 and ledger['totals']['refunded']==10000 and len(ledger['orders'])==2
    request(c,'post','/api/auth/login',{'email':'owner-2@example.com','password':'Temporary-Password-2-Long'})
    assert request(c,'get','/api/cameras') == []
    request(c,'get',f"/api/orders/{order['id']}/receipt",expected=404)
    request(c,'get',f"/api/customers/{customer['id']}/debt-ledger",expected=404)
    request(c,'get',f"/api/orders/{order['id']}/payments/{payment['id']}/receipt",expected=404)
print('PASS receipts, cancellation, audit restrictions and tenant separation')
