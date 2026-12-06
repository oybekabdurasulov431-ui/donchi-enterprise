from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()

@router.get("/api/integrations")
def integrations():
    return {
        "service": "MEZON AI Agent",
        "version": "desktop-hub-1.1",
        "windows_remote_control": False,
        "desktop_companion": "local_install_required",
        "mezon_business_api": "not_connected",
        "outbound_phone_calls": "not_connected",
    }

@router.get("/desktop", response_class=HTMLResponse)
def desktop():
    return """<!doctype html>
<html lang="uz"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#0b1526"><title>MEZON AI — Desktop Control Center</title>
<style>
:root{color-scheme:dark;--line:#304360;--muted:#a6b8d0}*{box-sizing:border-box}
body{margin:0;min-height:100vh;color:#eff6ff;font:15px/1.6 Inter,system-ui,Segoe UI,sans-serif;background:radial-gradient(ellipse at 15% -10%,#1e4372,#0c172b 55%,#080f1e)}
main{max-width:1060px;margin:auto;padding:28px 24px 64px}
nav{display:flex;justify-content:space-between;align-items:center;gap:14px;margin-bottom:68px}
.logo{font-size:21px;font-weight:900;letter-spacing:-.7px}nav small{display:block;color:var(--muted);font-size:12px;font-weight:400}
a{color:inherit;text-decoration:none}.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;padding:12px 18px;border-radius:12px;background:#2563eb;font-weight:750;border:1px solid #3b82f6}
.btn.secondary{background:#192d49;border-color:#3b506e}.btn:hover{filter:brightness(1.14)}
.hero{display:grid;grid-template-columns:1.3fr .7fr;gap:25px;align-items:center}.label{color:#93c5fd;letter-spacing:2px;font-size:12px;font-weight:800;text-transform:uppercase}
h1{font-size:clamp(32px,5.5vw,56px);line-height:1.13;letter-spacing:-2px;margin:16px 0}p{color:var(--muted);margin:0 0 22px}
.actions{display:flex;flex-wrap:wrap;gap:10px}.art{min-height:220px;border-radius:28px;border:1px solid #345581;background:radial-gradient(circle,#65c5ff 0%,#2872e7 17%,#152f66 31%,transparent 65%),#142744;box-shadow:0 15px 65px #0005;display:grid;place-items:end center;padding:22px;color:#cbdfff;font-weight:800;letter-spacing:3px}
.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:15px;margin-top:55px}.card{background:#14243a;border:1px solid var(--line);border-radius:18px;padding:23px}.card h2{font-size:18px;margin:11px 0}.card p{font-size:13px;line-height:1.7;margin:0}
.state{display:inline-block;margin-top:16px;font-size:12px;padding:5px 10px;border:1px solid #665d30;color:#fce68b;border-radius:999px}.state.ok{border-color:#236b4b;color:#86efac}
.setup{margin-top:46px}.setup h2{font-size:25px}ol{padding-left:26px}li{padding:10px 0;color:#c9d8ed}code{background:#1b3659;padding:4px 8px;border-radius:7px;color:#bfdbfe}
footer{border-top:1px solid var(--line);padding-top:22px;margin-top:50px;font-size:13px;color:var(--muted)}
@media(max-width:750px){.hero,.grid{grid-template-columns:1fr}nav{margin-bottom:42px}.art{min-height:130px}main{padding:20px 16px 40px}}
</style></head><body><main>
<nav><div class="logo">◈ MEZON AI <small>Desktop Control Center 1.1</small></div><a class="btn secondary" href="/voice">🎙 Ovozli agent</a></nav>
<div class="hero"><div><div class="label">Windows • MEZON • AI Voice</div><h1>Noutbukingiz uchun aqlli yordamchi</h1><p>MEZON AI bilan o‘zbekcha suhbatlashing va kompyuteringizdagi ruxsat etilgan amallarni boshqaring. Buning uchun Windows’da mahalliy Desktop Companion ishga tushgan bo‘lishi kerak.</p><div class="actions"><a class="btn" href="/voice">🎤 Ovozli suhbatni ochish</a><a class="btn secondary" href="http://127.0.0.1:8765" target="_blank" rel="noopener noreferrer">💻 Mahalliy yordamchini ochish</a></div></div><div class="art" aria-hidden="true">MEZON AI</div></div>
<div class="grid">
<div class="card"><div style="font-size:28px">🎧</div><h2>AI Voice Live</h2><p>Ovozli suhbat sahifasi Railway’da mavjud. Mikrofon va karnayga haqiqiy ulanishni brauzerda tekshirish kerak.</p><span class="state ok">Sahifa faol</span></div>
<div class="card"><div style="font-size:28px">💻</div><h2>Windows Companion</h2><p>Bloknot, Kalkulyator, Yuklamalar va MEZON saytini ochish kabi xavfsiz buyruqlar mahalliy dasturda tasdiq bilan ishlaydi.</p><span class="state">Mahalliy o‘rnatish kerak</span></div>
<div class="card"><div style="font-size:28px">📞</div><h2>MEZON va qo‘ng‘iroq</h2><p>MEZON biznes API hamda Twilio/SIP telefon provayderi hali ulanmagan. Haqiqiy qo‘ng‘iroqlar yoqilmagan.</p><span class="state">Integratsiya kutilmoqda</span></div>
</div>
<section class="setup"><h2>Qanday ishga tushiriladi?</h2><ol><li>Windows uchun MEZON Desktop Companion paketini kompyuteringizda arxivdan chiqaring.</li><li><code>START.bat</code> faylini ishga tushiring.</li><li><code>http://127.0.0.1:8765</code> mahalliy sahifasini oching va mikrofonga ruxsat bering.</li><li>Ovozli buyruq bering va kompyuterdagi tasdiq oynasida amalni tasdiqlang.</li></ol></section>
<footer>Railway serveri Windows kompyuteringizni yashirincha yoki avtomatik boshqarmaydi. Faqat mahalliy dastur va foydalanuvchi ruxsati bilan ruxsat etilgan amallar bajariladi.</footer>
</main></body></html>"""
