"""Real API contract tests without accessing customers or production MEZON."""
import unittest
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from main import app

class BusinessConnectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client=TestClient(app)

    def test_public_status_no_credentials(self):
        r=self.client.get("/api/enterprise/business/connection")
        self.assertEqual(r.status_code,200)
        self.assertNotIn("token",r.text.lower())
        self.assertTrue(r.json()["read_only"])

    def test_report_requires_admin(self):
        r=self.client.get("/api/enterprise/business/summary")
        self.assertIn(r.status_code,(401,503))

    def test_client_cannot_select_arbitrary_report(self):
        import enterprise_core
        with patch.object(enterprise_core,"require_admin",return_value=None):
            r=self.client.get("/api/enterprise/business/private-dump")
        self.assertEqual(r.status_code,404)

    def test_upstream_host_allowlist(self):
        import business_connector
        with patch.dict("os.environ",{
            "MEZON_BUSINESS_BASE_URL":"https://evil.example/api",
            "MEZON_BUSINESS_READ_TOKEN":"longbutfake"+"x"*40
        }):
            with self.assertRaises(Exception) as ex:
                business_connector.configuration()
            self.assertEqual(ex.exception.status_code,503)

    def test_summary_with_mock_upstream(self):
        import business_connector,enterprise_core
        answer={
          "store_name":"Test store","local_date":"2026-12-06","currency":"UZS",
          "sales_count":3,"net_sales":120000,"active_products":30,
          "low_stock_products":2,"read_only":True,"private":"must-not-leak"
        }
        orig=httpx.AsyncClient
        def mock_client(*args,**kwargs):
            kwargs["transport"]=httpx.MockTransport(lambda request:httpx.Response(200,json=answer))
            return orig(*args,**kwargs)
        with patch.object(enterprise_core,"require_admin",return_value=None):
            with patch.object(business_connector,"configuration",return_value=("https://mezon-app.up.railway.app","fake")):
                with patch.object(business_connector.httpx,"AsyncClient",side_effect=mock_client):
                    r=self.client.get("/api/enterprise/business/summary")
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()["sales_count"],3)
        self.assertNotIn("private",r.json())

    def test_upstream_authorization_failure_is_not_leaked(self):
        import business_connector,enterprise_core
        orig=httpx.AsyncClient
        def mock_client(*args,**kwargs):
            kwargs["transport"]=httpx.MockTransport(lambda request:httpx.Response(403,json={"detail":"sensitive reason"}))
            return orig(*args,**kwargs)
        with patch.object(enterprise_core,"require_admin",return_value=None):
            with patch.object(business_connector,"configuration",return_value=("https://mezon-app.up.railway.app","fake")):
                with patch.object(business_connector.httpx,"AsyncClient",side_effect=mock_client):
                    r=self.client.get("/api/enterprise/business/summary")
        self.assertEqual(r.status_code,502)
        self.assertNotIn("sensitive reason",r.text)

if __name__=="__main__":
    unittest.main()
