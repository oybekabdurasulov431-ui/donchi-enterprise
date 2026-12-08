"""Removed debt automation features are unavailable, regular finance remains."""
import os,subprocess,sys,tempfile,textwrap,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class CleanupTests(unittest.TestCase):
 def test_routes_and_health(self):
  with tempfile.TemporaryDirectory(prefix='mezon-clean-') as td:
   env={k:v for k,v in os.environ.items() if not k.startswith('RAILWAY_')}
   env.update(DONCHI_DATA_DIR=td,DONCHI_DB_ENGINE='sqlite')
   env.pop('DATABASE_URL',None)
   script=textwrap.dedent("""
    import server
    from fastapi.testclient import TestClient
    routes={getattr(x,'path','') for x in server.app.routes}
    for path in ['/api/v17/debts/aging','/api/v17/inventory/reorder','/api/v17/debts/{customer_id}/promise','/api/v18/voice/settings','/api/v18/voice/calls','/api/voice/elevenlabs/webhook','/api/v19/tg/remind','/api/v19/tg/status','/api/v20/sms/settings','/api/v20/sms/send']:
      assert path not in routes,path
    for path in ['/api/v17/reports/summary','/api/v17/shifts/cash','/api/products','/api/sales','/api/debts/pay','/api/health']:
      assert path in routes,path
    client=TestClient(server.app)
    assert client.get('/api/health').status_code==200
    assert client.get('/api/v18/voice/calls').status_code==404
   """)
   p=subprocess.run([sys.executable,'-c',script],cwd=ROOT,env=env,capture_output=True,text=True,timeout=120)
   self.assertEqual(p.returncode,0,p.stdout+'\n'+p.stderr)
 def test_frontend(self):
  app=(ROOT/'web/app.js').read_text()
  pro=(ROOT/'web/mezon-pro.js').read_text()
  for token in ("['ai-calls',","['reorder',","['debt-aging',"):
   self.assertNotIn(token,app)
  for token in ("proVoicePage(","proAgingPage(","proReorderPage(","proSmsSettingsPanel(","proTgSettingsPanel(","proVoiceSettingsPanel("):
   self.assertNotIn(token,pro)
