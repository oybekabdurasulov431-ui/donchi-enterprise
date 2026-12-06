"""MEZON AI Employee web control center. UI exposes no database credentials."""
from fastapi.responses import HTMLResponse
from mezon_ai_employee import app

@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def dashboard():
    return HTMLResponse("""<!doctype html>
<html lang="uz"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MEZON AI · Control Center</title>
<style>
:root{font-family:Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;color:#eaf0fa;background:#080f1c;color-scheme:dark}
*{box-sizing:border-box}body{margin:0;min-height:100vh;background:radial-gradient(ellipse at 85% 0%,#1d3560 0%,transparent 45%),#080f1c}
main{max-width:1080px;margin:auto;padding:32px 22px 90px}
nav{display:flex;align-items:center;justify-content:space-between;margin-bottom:56px;gap:20px}
.brand{font-weight:850;letter-spacing:2px;font-size:21px}.brand b{color:#72aeff}
.pill{border:1px solid #37506d;border-radius:99px;padding:8px 13px;color:#b3c7e8;font-size:12px}
h1{font-size:clamp(33px,5vw,58px);line-height:1.12;margin:0 0 18px;letter-spacing:-2px}
p{color:#9eb1cd;line-height:1.7}.hero{max-width:820px;margin-bottom:35px}
.over{color:#78abff;font-weight:750;letter-spacing:2px;font-size:12px;margin-bottom:20px}
.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
.card{background:#101c2e;border:1px solid #263c58;border-radius:21px;padding:24px;min-height:176px;box-shadow:0 8px 24px #0002}
.card h3{margin:12px 0 6px;font-size:19px}.card p{margin:0;font-size:14px}
.symbol{font-size:25px}.tag{display:inline-block;color:#b5c2d8;border-radius:8px;background:#23334b;padding:6px 10px;font-size:12px;margin-top:17px}
.ok{color:#69e0ae;background:#123c37}.blue{color:#94baff;background:#182e52}
.section{margin:42px 0 15px;font-size:23px;font-weight:750}
.panel{background:#101c2e;border:1px solid #263c58;border-radius:21px;padding:27px}
.status{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
a.button{display:inline-block;background:#3478ed;color:white;padding:13px 21px;border-radius:12px;text-decoration:none;font-weight:700;margin-top:16px}
.small{font-size:13px}.bottom{margin-top:40px;color:#7186a5;font-size:12px}
@media(max-width:700px){.grid{grid-template-columns:1fr}nav{margin-bottom:35px}main{padding:23px 16px 60px}.card{min-height:0}}
</style>
</head><body><main>
<nav><div class="brand">MEZON <b>AI</b></div><div class="pill">ENTERPRISE · 1.0</div></nav>
<section class="hero"><div class="over">AI EMPLOYEE CONTROL CENTER</div>
<h1>Biznesingiz uchun <span style="color:#79adff">aqlli ovozli xodim.</span></h1>
<p>O‘zbekcha AI yordamchi, ombor qoldiqlari uchun xavfsiz API va telefon avtomatizatsiyasiga tayyor mustaqil xizmat. Hozir sinov rejimida.</p></section>
<div class="grid">
<div class="card"><div class="symbol">🎙️</div><h3>Ovozli yordamchi</h3><p>ElevenLabs agent bilan brauzerda suhbatlashish mumkin.</p><span class="tag ok">Sinov agenti mavjud</span></div>
<div class="card"><div class="symbol">📦</div><h3>Ombor & narx</h3><p>MEZON mahsulotlari uchun filialga cheklangan API. Baza ulanishi va ruxsatlar sozlanishi kerak.</p><span class="tag blue">API tayyor · ma’lumot ulanmagan</span></div>
<div class="card"><div class="symbol">📞</div><h3>Qo‘ng‘iroqlar</h3><p>SIP telefon raqami ulanmagan. Avtomatik qarz qo‘ng‘iroqlari yoqilmagan.</p><span class="tag">O‘chirilgan</span></div>
</div>
<div class="section">Xizmat holati</div>
<div class="panel status"><div><strong id="state">Tekshirilmoqda...</strong><p class="small" id="message">Health endpoint javobini kutyapmiz.</p></div><a class="button" href="/health" target="_blank" rel="noopener">API health tekshiruvi</a></div>
<div class="section">Ovozli sinov</div><div class="panel"><strong>MEZON AI Xodim — o‘zbekcha suhbat</strong>
<p>Mikrofonga ruxsat berib, agent bilan gaplashing. Jonli qarz va ombor ma’lumotlari hali ulanmagan: agent taxminiy raqamlarni aytmasligi kerak.</p>
<elevenlabs-convai agent-id="agent_6901m95v1j0bf2f9tts4jdc7rg91"></elevenlabs-convai>
<p class="small">Suhbat oynasi ochilmasa, ElevenLabs agentining widget va domain ruxsatlarini tekshirish talab etiladi.</p></div>
<div class="bottom">MEZON AI Employee · Alohida xizmat · Moliyaviy yozish amallari o‘chirilgan</div>
</main><script>
fetch('/health',{cache:'no-store'}).then(async r=>{if(!r.ok)throw Error('HTTP '+r.status);return r.json()})
.then(d=>{document.getElementById('state').textContent='● API server ishlayapti';document.getElementById('state').style.color='#69e0ae';
document.getElementById('message').textContent='Xizmat: '+d.service+' · Telefon qo‘ng‘iroqlari: o‘chirilgan';})
.catch(()=>{document.getElementById('state').textContent='API bilan aloqa yo‘q';document.getElementById('message').textContent='Server health tekshiruvini qayta ko‘ring.'});
</script><script src="https://unpkg.com/@elevenlabs/convai-widget-embed" async></script>
</body></html>""")
