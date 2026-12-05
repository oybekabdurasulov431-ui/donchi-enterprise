"""MEZON bot /start user list security tests with an isolated DB and mocked bot API."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

TMP=tempfile.TemporaryDirectory(prefix="mezon-bot-users-")
os.environ["DONCHI_DATA_DIR"]=TMP.name
os.environ["DONCHI_DB_ENGINE"]="sqlite"
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from fastapi.testclient import TestClient
import platform_admin

PASSWORD="OnlyTests-StrongPassword-2026!"
class BotUsersStagingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with server.connection(write=True) as db:
            db.execute("INSERT INTO users(id,username,full_name,password_hash,role,store_id,active,created_at) VALUES(?,?,?,?,?,?,?,?)",
                (server.uid(),"bot_admin_test","Bot Super Admin",server.pwdhash(PASSWORD),"superadmin",None,1,server.now()))
        cls.admin=TestClient(server.app)
        assert cls.admin.post("/api/login",json={"username":"bot_admin_test","password":PASSWORD}).status_code==200

    def test_anonymous_user_cannot_view_identifiers_or_phones(self):
        anonymous=TestClient(server.app)
        r=anonymous.get("/api/platform-admin/bot-users")
        self.assertEqual(r.status_code,401,r.text)

    def test_only_super_admin_can_see_bot_profile_data(self):
        with patch.object(platform_admin,"_bot_request_proxy",return_value={
            "items":[{"telegram_user_id":1111111,"username":"testuser",
                "first_name":"Test","last_name":"Person","phone":None,
                "start_count":2,"first_started_at":"2026-12-05T00:00:00Z",
                "last_started_at":"2026-12-05T01:00:00Z"}],
            "stats":{"unique_users":1,"total_starts":2,"phones":0},
            "page":1,"limit":20,
        }) as proxy:
            resp=self.admin.get("/api/platform-admin/bot-users?q=Test&page=1")
            self.assertEqual(resp.status_code,200,resp.text)
            self.assertEqual(resp.json()["stats"]["total_starts"],2)
            self.assertIsNone(resp.json()["items"][0]["phone"])
            proxy.assert_called_once_with("/internal/superadmin/users?q=Test&page=1")
    def test_validation_and_no_proxy_call_on_invalid_page(self):
        with patch.object(platform_admin,"_bot_request_proxy") as proxy:
            self.assertEqual(self.admin.get("/api/platform-admin/bot-users?page=0").status_code,422)
            self.assertEqual(self.admin.get("/api/platform-admin/bot-users?q="+("x"*110)).status_code,422)
            proxy.assert_not_called()
if __name__=="__main__":
    unittest.main(verbosity=2)
