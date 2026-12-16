"""Read-only, tenant-isolated Excel business reports. Not a database restore."""
from io import BytesIO
from fastapi import Request, Depends, HTTPException
from fastapi.responses import Response
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

TABLES = [
 ('products','Mahsulotlar'),('product_categories','Kategoriyalar'),('customers','Mijozlar'),
 ('branches','Filiallar'),('branch_stock','Ombor qoldiqlari'),('inventory_lots','Partiyalar'),
 ('sales','Savdolar'),('sale_items','Savdo tarkibi'),('debt_payments','Qarz tolovlari'),
 ('movements','Ombor harakati'),('expenses','Xarajatlar'),('supplier_companies','Taminotchilar'),
 ('supplier_bills','Korxona qarzlari'),('supplier_payments','Korxona tolovlari'),
 ('company_purchase_lines','Korxonadan xaridlar'),('company_purchase_returns','Xarid qaytarishlari'),
 ('cash_shifts','Kassa smenalari'),('mezon_cash_movements','Kassa harakati'),
 ('sale_returns','Savdo qaytarishlari'),('return_items','Qaytarish tarkibi'),
 ('branch_transfers','Filial otkazmalari'),('deliveries','Yetkazib berish'),
 ('users','Xodimlar'),('mezon4_attendance','Davomat'),('workforce_profiles','Ish tartibi'),
 ('workforce_contacts','Xodim aloqalari'),('workforce_ledger_entries','Oylik va avans'),
 ('workforce_exceptions','Davomat sabablari'),('feed_price_rules','Yem narxlari'),
 ('mezon_sale_voids','Bekor qilingan savdolar')]
LABELS={'id':'ID','store_id':'Dokon ID','name':'Nomi','sku':'Mahsulot kodi','category':'Kategoriya','unit':'Olchov birligi','price':'Sotuv narxi','cost':'Tannarx','stock':'Qoldiq','min_stock':'Minimal qoldiq','active':'Faol','created_at':'Yaratilgan sana va vaqt','phone':'Telefon','address':'Manzil','qty':'Miqdor','quantity':'Miqdor','amount':'Summa','subtotal':'Savdo summasi','cash_paid':'Naqd','card_paid':'Karta','debt':'Nasiya','method':'Tolov turi','supplier':'Taminotchi','paid':'Tolangan','due_on':'Tolov muddati','total':'Jami','username':'Login','full_name':'FISH','role':'Lavozim','work_date':'Ish sanasi','started_at':'Kelgan vaqt','ended_at':'Ketgan vaqt','salary_monthly':'Oylik','note':'Izoh','status':'Holat','product_id':'Mahsulot ID','customer_id':'Mijoz ID','branch_id':'Filial ID','sale_id':'Savdo ID','user_id':'Xodim ID','company_id':'Korxona ID','bill_id':'Hisob ID'}
def write_sheet(wb,title,rows):
    ws=wb.create_sheet(title)
    if not rows:
        ws.append(['Yozuvlar mavjud emas'])
    else:
        cols=list(rows[0])
        ws.append([LABELS.get(c,c.replace('_',' ')) for c in cols])
        for row in rows:
            ws.append([row.get(c) for c in cols])
            for cell in ws[ws.max_row]:
                if isinstance(cell.value,str):
                    cell.data_type='s'
                elif isinstance(cell.value,(float,int)) and not isinstance(cell.value,bool):
                    cell.number_format='#,##0.##'
        ws.auto_filter.ref=ws.dimensions
    ws.freeze_panes='A2'
    for cell in ws[1]:
        cell.fill=PatternFill('solid',fgColor='065F46')
        cell.font=Font(color='FFFFFF',bold=True)
        cell.alignment=Alignment(vertical='center',wrap_text=True)
    ws.row_dimensions[1].height=30
    for col in ws.columns:
        width=min(48,max(14,max(len(str(c.value or '')) for c in list(col)[:200])+2))
        ws.column_dimensions[get_column_letter(col[0].column)].width=width
    return ws

def install(app, connection, store_from, get_user, allrows, now):
    @app.get('/api/excel/export')
    def excel_export(request:Request, section:str='all', user=Depends(get_user)):
        with connection(write=True) as db:
            store=store_from(request,user,db,['owner'])
            sid=store['id']
            name=store['name']
            if 'qumqishloq' not in name.lower().replace(' ','').replace('-',''):
                raise HTTPException(403,'Excel moduli Qumqishloq Yem uchun')
            if section!='all' and section not in dict(TABLES):
                raise HTTPException(400,'Hisobot turi notogri')
            wb=Workbook()
            wb.remove(wb.active)
            stats=[]
            for table,title in TABLES:
                if section!='all' and section!=table: continue
                if table=='sale_items':
                    sql='SELECT t.* FROM sale_items t JOIN sales s ON s.id=t.sale_id WHERE s.store_id=?'
                elif table=='return_items':
                    sql='SELECT t.* FROM return_items t JOIN sale_returns s ON s.id=t.return_id WHERE s.store_id=?'
                elif table=='users':
                    sql='SELECT id,store_id,username,full_name,role,active,created_at FROM users WHERE store_id=?'
                else:
                    sql='SELECT * FROM '+table+' WHERE store_id=?'
                rows=allrows(db,sql,(sid,))
                write_sheet(wb,title,rows)
                stats.append({'section':title,'count':len(rows)})
            ws=write_sheet(wb,'Umumiy',stats)
            wb.move_sheet(ws,offset=-(len(wb.worksheets)-1))
            wb.active=0
            out=BytesIO()
            wb.save(out)
        return Response(out.getvalue(),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="QUMQISHLOQ-YEM-'+section+'.xlsx"','Cache-Control':'no-store'})
