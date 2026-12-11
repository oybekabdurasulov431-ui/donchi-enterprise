"""Regression checks for safe store lifecycle controls."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class StoreLifecycleTests(unittest.TestCase):
    def test_backend_auth_and_soft_delete(self):
        server = (ROOT / "server.py").read_text(encoding="utf-8")
        self.assertIn("@app.post('/api/stores/{store_id}/status')", server)
        self.assertIn("@app.post('/api/stores/{store_id}/archive')", server)
        self.assertIn("role(user,['superadmin'])", server)
        start = server.index("@app.post('/api/stores/{store_id}/archive')")
        end = server.index("@app.post('/api/stores/{store_id}/plan')", start)
        block = server[start:end]
        self.assertIn("confirm_name", block)
        self.assertIn("status='deleted'", block)
        self.assertIn("STORE_ARCHIVED", block)
        self.assertNotIn("DELETE FROM stores", block)
        self.assertIn("session_version=session_version+1", block)

    def test_superadmin_actions_are_wired(self):
        js = (ROOT / "web/superadmin6.js").read_text(encoding="utf-8")
        self.assertIn("data-a=\"sa6-status\"", js)
        self.assertIn("data-a=\"sa6-archive\"", js)
        self.assertIn("if(a==='sa6-status')", js)
        self.assertIn("if(a==='sa6-archive')", js)
        self.assertIn("confirm_name:confirmed.trim()", js)
