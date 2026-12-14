"""Tenant scoped internal Code 128 labels."""
import secrets
from html import escape
from fastapi import Depends, Query
from fastapi.responses import HTMLResponse, Response
from sqlalchemy import String,UniqueConstraint,select
from sqlalchemy.orm import Mapped,mapped_column,Session
from reportlab.graphics.barcode import createBarcodeDrawing
from .db import Base,get_db
from . import models as m

class ProductBarcode(Base):
    __tablename__="cake_product_barcodes"
    product_id:Mapped[str]=mapped_column(String(36),primary_key=True)
    tenant_id:Mapped[str]=mapped_column(String(36),index=True)
    code:Mapped[str]=mapped_column(String(24))
    __table_args__=(UniqueConstraint("tenant_id","code",name="uq_cake_barcode_tenant"),)

def svg_for(code):
    return createBarcodeDrawing("Code128",value=code,barWidth=.85,barHeight=36,quiet=True,humanReadable=False).asString("svg")

def install(app):
    from .main import tenant_user,allowed,own,save,fail,make_audit
    @app.post("/api/v162/barcodes/{pid}")
    def create(pid:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager")
        t=user.tenant_id
        db.scalar(select(m.Tenant).where(m.Tenant.id==t).with_for_update())
        own(db,m.Product,pid,t,True)
        row=db.get(ProductBarcode,pid)
        if row:
            if row.tenant_id!=t:fail(404,"Mahsulot topilmadi")
            return {"code":row.code}
        for _ in range(20):
            code="29"+str(secrets.randbelow(10**12)).zfill(12)
            if not db.scalar(select(ProductBarcode).where(ProductBarcode.tenant_id==t,ProductBarcode.code==code)):
                db.add(ProductBarcode(product_id=pid,tenant_id=t,code=code))
                make_audit(db,user,"PRODUCT_BARCODE",pid);save(db);return {"code":code}
        fail(503,"Kod yaratilmadi")
    @app.get("/api/v162/barcodes/{pid}/svg")
    def barcode_svg(pid:str,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","baker","warehouse","cashier","accountant")
        own(db,m.Product,pid,user.tenant_id)
        row=db.get(ProductBarcode,pid)
        if not row or row.tenant_id!=user.tenant_id:fail(404,"Shtrix-kod yaratilmagan")
        return Response(svg_for(row.code),media_type="image/svg+xml",headers={"Cache-Control":"no-store"})
    @app.get("/api/v162/barcodes/{pid}/label",response_class=HTMLResponse)
    def label(pid:str,copies:int=Query(1,ge=1,le=100),size:str=Query("50x30",pattern="^(50x30|58x40)$"),price:bool=False,user=Depends(tenant_user),db:Session=Depends(get_db)):
        allowed(user,"owner","manager","baker","warehouse","cashier","accountant")
        p=own(db,m.Product,pid,user.tenant_id);row=db.get(ProductBarcode,pid)
        if not row or row.tenant_id!=user.tenant_id:fail(404,"Shtrix-kod yaratilmagan")
        w,h=map(int,size.split("x"));tenant=db.get(m.Tenant,user.tenant_id)
        tag=f'<article class="label"><div class="brand">{escape(tenant.name)}</div><div class="name">{escape(p.name)}</div><img src="/api/v162/barcodes/{p.id}/svg" alt="Code 128"><div class="code">{escape(row.code)}</div>'+ (f'<strong>{p.price:,} so‘m</strong>' if price else '')+'</article>'
        css=f'@page{{size:{w}mm {h}mm;margin:0}}*{{box-sizing:border-box}}body{{font:12px system-ui,Arial,sans-serif;background:#f4f4f5;margin:0;color:#000}}.toolbar{{padding:16px;position:sticky;top:0;background:white;z-index:1}}button{{padding:10px 18px;cursor:pointer}}.label{{width:{w}mm;height:{h}mm;background:white;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:.5mm;padding:1mm 2mm;overflow:hidden;margin:12px auto;border:1px solid #ddd;text-align:center}}.brand{{font-size:11px;font-weight:800;max-width:100%;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}}.name{{font-size:10px;font-weight:600;max-width:100%;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}}.label img{{width:100%;height:12mm;object-fit:contain}}.code{{font:10px monospace;letter-spacing:.4px}}strong{{font-size:10px}}@media print{{body{{background:white}}.toolbar{{display:none}}.label{{margin:0;border:0;break-inside:avoid;break-after:page;page-break-after:always}}.label:last-child{{break-after:auto;page-break-after:auto}}}}'
        html='<!doctype html><html lang="uz"><meta charset="utf-8"><title>CAKE — Etiketka</title><style>'+css+'</style><div class="toolbar"><button onclick="window.print()">Chop etish</button> '+size+' mm · '+str(copies)+' ta · 100% masshtab</div>'+tag*copies+'</html>'
        return HTMLResponse(html,headers={"Cache-Control":"no-store"})
