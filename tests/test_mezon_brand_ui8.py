"""MEZON 8.0 visible branding, PWA and safe UI regression checks."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"

class BrandEightTest(unittest.TestCase):
    def test_user_facing_brand(self):
        for path in (
            "index.html", "platform/index.html", "site/index.html",
            "platform/settings.html", "icon.svg", "mezon-logo.svg",
        ):
            text = (WEB / path).read_text(encoding="utf-8")
            self.assertIn("MEZON", text, path)
            self.assertNotIn("DONCHI", text, path)
        self.assertIn("MEZON yangiliklari", (WEB/"v5.js").read_text(encoding="utf-8"))
    def test_pwa_brand_and_identity(self):
        manifest = json.loads((WEB / "manifest.webmanifest").read_text(encoding="utf-8"))
        self.assertEqual(manifest["short_name"], "MEZON")
        self.assertEqual(manifest["id"], "/app/?mezon=20261129")
        self.assertTrue(any(i["src"].startswith("/icon.svg") for i in manifest["icons"]))
        self.assertNotIn("donchi", json.dumps(manifest).lower())
        sw = (WEB / "sw.js").read_text(encoding="utf-8")
        self.assertIn("mezon-enterprise-ui8-brand-20261203", sw)
        self.assertIn("donchi-enterprise-", sw)  # Deliberately remove legacy caches.
    def test_enterprise_8_links_and_data_safety(self):
        for path in ("index.html", "platform/index.html"):
            html = (WEB / path).read_text(encoding="utf-8")
            self.assertIn("/ui8.js?v=8.0", html)
            self.assertIn("/ui8.css?v=8.0", html)
        api = (ROOT / "mezon_ui8_api.py").read_text(encoding="utf-8")
        self.assertIn("store_from(request, user, db", api)
        self.assertIn("@app.get('/api/v16/activity')", api)
        app = (WEB / "app.js").read_text(encoding="utf-8")
        self.assertIn("UI8.afterRender()", app)
        self.assertIn("donchi-offline-clean-1.1", app)  # Keep offline outbox.

if __name__ == "__main__":
    unittest.main()
