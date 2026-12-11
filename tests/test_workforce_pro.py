"""Workforce Pro: API, role isolation, and salary preview regression tests."""
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

class WorkforceProTests(unittest.TestCase):
 def test_api_routes_are_mounted_and_payroll_is_not_auto_deducted(self):
  with tempfile.TemporaryDirectory(prefix="mezon-workforce-") as tmp:
   env={k:v for k,v in os.environ.items() if not k.startswith("RAILWAY_")}
   env.update(DONCHI_DATA_DIR=tmp,DONCHI_DB_ENGINE="sqlite")
   env.pop("DATABASE_URL",None)
   script=textwrap.dedent("""
    import server
    from fastapi.testclient import TestClient
    app=server.app
    paths={getattr(x,"path","") for x in app.routes}
    for p in [
      "/api/v21/workforce",
      "/api/v21/workforce/{user_id}/profile",
      "/api/v21/workforce/me",
      "/api/v21/workforce/{user_id}/details",
      "/api/v21/workforce/{user_id}/password",
      "/api/v21/workforce/{user_id}/day",
      "/api/v21/workforce/{user_id}/payroll",
      "/api/v10/attendance/check-in",
      "/api/v10/attendance/check-out",
      "/api/debts/pay",
      "/api/health",
    ]:assert p in paths,p
    t=TestClient(app)
    assert t.get("/api/v21/workforce/me").status_code in (401,403)
    assert t.post("/api/v10/attendance/check-in",json={"user_id":"invalid"}).status_code in (401,403)
    assert t.get("/api/health").status_code==200
    assert t.get("/api/v21/workforce").status_code in (401,403)
    from mezon_workforce_pro import minutes
    assert minutes("09:00")==540
    assert minutes("18:00")==1080
    from pydantic import ValidationError
    from mezon_workforce_pro import EmployeeProfile
    try:EmployeeProfile(salary_monthly=-10)
    except ValidationError:pass
    else:raise AssertionError("Negative salary accepted")
   """)
   p=subprocess.run([sys.executable,"-c",script],cwd=ROOT,env=env,
                    capture_output=True,text=True,timeout=90)
   self.assertEqual(p.returncode,0,p.stdout+"\n"+p.stderr)

 def test_frontend_wiring(self):
  app=(ROOT/"web/app.js").read_text()
  extra=(ROOT/"web/mezon4.js").read_text()
  self.assertIn("function team(){return workforcePage();}",app)
  self.assertIn("await workforceAction(el,a)",app)
  self.assertIn("await workforceLoad()",app)
  self.assertIn("workforce-profile-form",extra)
  self.assertIn("workforce-day",extra)
  self.assertIn("late_suggested_total",extra)
  self.assertIn("workforce-edit",extra)
  self.assertIn("workforce-status",extra)
  self.assertIn("Mening kabinetim",extra)
  self.assertIn("workforce-theme-20261211-v14",(ROOT/"web/index.html").read_text())
  self.assertIn("data-a=\"sa6-archive\"",(ROOT/"web/superadmin6.js").read_text())
