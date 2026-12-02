"""Static landing page regression checks; no server/database needed."""
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
HTML=(ROOT/'web/site/index.html').read_text(encoding='utf-8')
CSS=(ROOT/'web/site/style.css').read_text(encoding='utf-8')
JS=(ROOT/'web/site/site.js').read_text(encoding='utf-8')

class LandingPageTest(unittest.TestCase):
    def test_brand_consistency(self):
        self.assertIn('<title>MEZON',HTML)
        self.assertNotIn('DON<span',HTML)
        self.assertIn('ME<span class="gold">ZON',HTML)
    def test_accessible_navigation(self):
        for anchor in ('imkoniyatlar','jarayon','tariflar','savollar','demo'):
            self.assertIn(f'id="{anchor}"',HTML)
        self.assertNotIn('href="/app/"',HTML)
        self.assertNotIn('Super Admin',HTML)
        self.assertIn('href="#demo"',HTML)
        self.assertIn('name="consent"',HTML)
    def test_lead_submission_wired(self):
        self.assertIn('id="demo-form"',HTML)
        self.assertIn('/api/public/inquiries',JS)
        self.assertIn('result.textContent',JS)
    def test_mobile_styles(self):
        self.assertIn('@media(max-width:650px)',CSS)
        self.assertIn('.industry-grid',CSS)
        self.assertIn('.faq-list',CSS)
        self.assertIn('.showcase-grid',CSS)
        self.assertIn('class="mobile-demo-cta"',HTML)
        self.assertIn('Biznesingizni',HTML)
        self.assertNotIn('DONCHI',HTML)
        self.assertIn('IntersectionObserver',JS)
        self.assertIn('prefers-reduced-motion',JS)
        self.assertIn('reveal-on-scroll',CSS)
        self.assertIn('responsive-20261202-1',HTML)
        self.assertIn('class="page-progress"',HTML)
        self.assertIn("entry.target.classList.toggle('is-visible',entry.isIntersecting)",JS)
        self.assertIn('data-motion="slide-left"',CSS)
        self.assertIn('data-motion="slide-right"',CSS)
        self.assertIn('class="menu-toggle"',HTML)
        self.assertIn('aria-expanded="false"',HTML)
        self.assertIn('initMobileMenu',JS)
        self.assertIn("event.key==='Escape'",JS)
        self.assertIn('@media(max-width:370px)',CSS)
        self.assertIn('grid-template-columns:repeat(2,minmax(0,1fr))',CSS)

if __name__=='__main__': unittest.main()
