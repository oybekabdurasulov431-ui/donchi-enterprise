"""Ensure MEZON sidebar hides only the redundant feed center shortcut."""
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class HideFeedCenterMenuTests(unittest.TestCase):
    def test_no_feed_center_navigation(self):
        code=(ROOT/"web"/"app.js").read_text(encoding="utf-8")
        self.assertNotIn("['feed-panel','Yem do‘koni markazi'",code)
    def test_existing_feed_functionality_preserved(self):
        code=(ROOT/"web"/"app.js").read_text(encoding="utf-8")
        self.assertIn("'feed-panel':feedPanel",code)
        self.assertIn("['pos','Sotuvchi / POS'",code)
        self.assertIn("['products','Mahsulotlar'",code)
        self.assertIn("['inventory','Ombor & Kirim'",code)
if __name__ == "__main__":
    unittest.main()
