from pathlib import Path
import re

def test_simple_navigation():
    js=(Path(__file__).resolve().parents[1]/'app/static/app.js').read_text()
    groups=js.split('const qpGroups=[',1)[1].split('function cakeGroups',1)[0]
    assert re.findall(r"^\s*\['([^']+)'",groups,re.M)==['Asosiy','Savdo','Ishlab chiqarish','Ombor','Do‘konlar','Moliya','Xodimlar','Sozlamalar']
    for page in ('telegram','cameras','insights','advances60','daily30','profit13'):
        assert "'"+page+"'" not in groups
    for page in ('sales111','orders','reports13','suppliers13','salaries'):
        assert "'"+page+"'" in groups
    dashboard=js.split("case 'dashboard':",1)[1].split("case 'purchase110':",1)[0]
    assert 'unumTrend(' not in dashboard and 'quickWorkspace(' not in dashboard
    assert 'cake150Advances()' in js.split("case 'salaries':",1)[1].split("case 'cameras':",1)[0]
