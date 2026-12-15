"""Standalone isolated browser smoke test."""
import os, subprocess, sys, tempfile, time
from pathlib import Path
from playwright.sync_api import sync_playwright
def main():
    with tempfile.TemporaryDirectory() as d:
        env=dict(os.environ,DATABASE_URL='sqlite:///'+str(Path(d)/'browser.db'),SUPERADMIN_EMAIL='ux-root@example.com',SUPERADMIN_PASSWORD='local-ux-test-password-123456')
        env.pop('RAILWAY_ENVIRONMENT_ID',None)
        proc=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8765'],env=env)
        try:
            from urllib.request import urlopen
            for _ in range(60):
                try:
                    with urlopen('http://127.0.0.1:8765/api/health',timeout=1) as r:
                        if r.status==200:break
                except Exception:time.sleep(.5)
            else:raise AssertionError('server not ready')
            with sync_playwright() as p:
                req=p.request.new_context(base_url='http://127.0.0.1:8765')
                assert req.post('/api/auth/login',data={'email':'ux-root@example.com','password':'local-ux-test-password-123456'}).ok
                assert req.post('/api/admin/tenants',data={'name':'UX Test','owner_email':'ux-owner@example.com','owner_name':'UX Owner','owner_password':'local-owner-password-123456'}).ok
                req.dispose()
                for engine in (p.chromium,p.webkit):
                    browser=engine.launch()
                    for width in (320,390,768,1440):
                        ctx=browser.new_context(viewport={'width':width,'height':900},reduced_motion='reduce')
                        page=ctx.new_page()
                        page.goto('http://127.0.0.1:8765/',wait_until='domcontentloaded')
                        page.locator('#loginForm').wait_for()
                        page.locator('#loginPassword').fill('local-owner-password-123456')
                        page.locator('#togglePassword').click()
                        assert page.locator('#loginPassword').get_attribute('type')=='text'
                        page.locator('#togglePassword').click()
                        page.locator('#loginForm input[name=email]').fill('ux-owner@example.com')
                        page.locator('#loginSubmit').click()
                        page.locator('.cake150-overview').wait_for()
                        assert page.locator('#mobileNav button').count()==8
                        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth+2')
                        page.locator('#themeToggle').click()
                        assert page.locator('html').get_attribute('data-theme')=='dark'
                        page.locator('#searchBtn').click()
                        page.locator('#pageSearch').fill('Mahsulot')
                        assert page.locator('#searchResults').is_visible()
                        page.locator('#closeSearch').click()
                        page.locator('#themeToggle').click()
                        page.locator('#mobileNav button').filter(has_text='Moliya').click()
                        page.locator('.qp-subnav button').filter(has_text='Tezkor savdo').click()
                        page.locator('#pos30-form').wait_for()
                        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth+2')
                        ctx.close()
                    browser.close()
        finally:
            proc.terminate()
            proc.wait(timeout=10)
if __name__=='__main__':main()
