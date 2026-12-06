"""Regression/safety tests for MEZON AI Enterprise 2.0 staging."""
import os
import unittest
from fastapi.testclient import TestClient
from main import app

class EnterpriseSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client=TestClient(app)

    def test_server_health(self):
        response=self.client.get("/health")
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()["status"],"ready")

    def test_enterprise_health(self):
        response=self.client.get("/api/enterprise/health")
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()["modules"],12)

    def test_all_twelve_modules_present(self):
        response=self.client.get("/api/enterprise/modules")
        self.assertEqual(response.status_code,200)
        payload=response.json()
        self.assertEqual(payload["module_count"],12)
        self.assertEqual(len(set(x["key"] for x in payload["modules"])),12)

    def test_permission_denies_sensitive_automation(self):
        response=self.client.get("/api/enterprise/permissions")
        self.assertEqual(response.status_code,200)
        flags=response.json()
        self.assertIs(flags["automatic_shell"],False)
        self.assertIs(flags["automatic_payments"],False)
        self.assertIs(flags["automatic_dialing"],False)
        self.assertIs(flags["business_write_access"],False)

    def test_status_never_claims_telephony(self):
        response=self.client.get("/api/enterprise/status")
        self.assertEqual(response.status_code,200)
        self.assertIs(response.json()["phone_calling_enabled"],False)

    def test_admin_list_not_public(self):
        response=self.client.get("/api/enterprise/records")
        self.assertIn(response.status_code,(401,503))

    def test_admin_draft_not_public(self):
        response=self.client.post("/api/enterprise/drafts",json={
          "kind":"workflow","title":"Test workflow","description":"Request approval"
        })
        self.assertIn(response.status_code,(401,503))

    def test_voice_page_missing_configuration_refuses(self):
        from main import ELEVEN_AGENT_ID
        response=self.client.get("/voice2")
        if ELEVEN_AGENT_ID:
            self.assertEqual(response.status_code,200)
            self.assertIn("MEZON AI",response.text)
            self.assertNotIn("AGENT_ID_PLACEHOLDER",response.text)
        else:
            self.assertEqual(response.status_code,503)

    def test_enterprise_page(self):
        response=self.client.get("/enterprise")
        self.assertEqual(response.status_code,200)
        self.assertIn("Enterprise 2.0",response.text)

    def test_integration_status_is_explicit(self):
        response=self.client.get("/api/integrations")
        self.assertEqual(response.status_code,200)
        self.assertIs(response.json()["outbound_phone_calls"]=="not_connected",True)

    def test_voice_fallback_elements(self):
        import main
        original = main.ELEVEN_AGENT_ID
        try:
            main.ELEVEN_AGENT_ID = "agent_test_public"
            response = self.client.get("/voice2")
            self.assertEqual(response.status_code,200)
            self.assertIn('id="fallback-start"',response.text)
            self.assertIn('id="text-command"',response.text)
            self.assertIn("SpeechSynthesisUtterance",response.text)
        finally:
            main.ELEVEN_AGENT_ID = original

    def test_voice_client_tool_handler_defined(self):
        import main
        original = main.ELEVEN_AGENT_ID
        try:
            main.ELEVEN_AGENT_ID = "agent_test_public"
            response = self.client.get("/voice2")
            self.assertEqual(response.status_code,200)
            self.assertIn("laptop_action:async",response.text)
            self.assertIn("local_companion_required",response.text)
        finally:
            main.ELEVEN_AGENT_ID = original

if __name__=="__main__":
    unittest.main()
