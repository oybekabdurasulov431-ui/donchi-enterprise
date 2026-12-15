from pathlib import Path
import re

def test_simple_navigation():
    js=(Path(__file__).resolve().parents[1]/'app/static/app.js').read_text()
    groups=js.split('const qpGroups=[',1)[1].split('function cakeGroups',1)[0]
    assert re.findall(r"^\s*\['([^']+)'",groups,re.M)==['Asosiy','Savdo','Xodimlar','Do‘konlar','Moliya','Xarajatlar','Tarqatish','Tayyor','Buyurtmalar']
    for page in ('telegram','cameras','insights','advances60','daily30','profit13','routes130','terminal102','repeat90','driver90','shop50'):
        assert "'"+page+"'" not in groups
    for page in ('sales111','orders','reports13','suppliers13','salaries'):
        assert "'"+page+"'" in groups
    dashboard=js.split("case 'dashboard':",1)[1].split("case 'purchase110':",1)[0]
    assert 'unumTrend(' not in dashboard and 'quickWorkspace(' not in dashboard
    assert 'cake150Advances()' in js.split("case 'salaries':",1)[1].split("case 'cameras':",1)[0]

def test_customer_types_localized():
    js=(Path(__file__).resolve().parents[1]/'app/static/app.js').read_text()
    assert "person:'Jismoniy shaxs',shop:'Do‘kon',restaurant:'Restoran / kafe'" in js
    assert "key==='customer_type'?({value:v,label:customerTypeLabel(v)})" in js
    assert "esc(customerTypeLabel(x.customer_type))" in js
    assert "['person','shop','restaurant']" in js
