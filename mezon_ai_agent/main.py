"""Independent MEZON AI Agent bot: no dependency on the existing MEZON bot token or webhook.
All voice and phone-provider integrations are disabled until configured and verified.
"""
import os, hmac, logging, asyncio
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse
import httpx

app=FastAPI(title="MEZON AI Agent (separate bot)")
TOKEN=os.getenv("AI_AGENT_BOT_TOKEN","").strip()
SECRET=os.getenv("AI_AGENT_WEBHOOK_SECRET","").strip()
BASE=os.getenv("AI_AGENT_PUBLIC_URL","").rstrip("/")
VOICE_NAME=os.getenv("AI_AGENT_VOICE_NAME","MEZON AI — Uzbek Male Professional")
ELEVEN_AGENT_ID=os.getenv("ELEVENLABS_AGENT_ID","").strip()
VOICE_PAGE=BASE+"/voice" if BASE.startswith("https://") else ""
LOG=logging.getLogger("mezon_ai_agent")
HELP="🤖 <b>MEZON AI Agent</b>\n\nMen MEZON uchun alohida AI yordamchi botiman.\n\n/start — bosh sahifa\n/help — yordam\n/voice_mode — ovoz holati\n/text_mode — matnli rejim\n/call — qo‘ng‘iroq xizmatining holati\n\n🔐 Qarz summasini yoki shaxsiy hisob ma’lumotlarini bot orqali tasdiqlashsiz oshkor qilmaymiz."
WELCOME="🎙 <b>MEZON AI Agent</b>\n\nBu MEZON'ning asosiy savdo botidan mustaqil yordamchi. O‘zbekcha erkak ovozi va telefon integratsiyasi tayyorlanmoqda.\n\nHozir quyidagi tugmalardan foydalanishingiz mumkin."
MENU={"inline_keyboard":[[{"text":"🎙 AI bilan jonli suhbat","url":VOICE_PAGE}] if VOICE_PAGE and ELEVEN_AGENT_ID else [{"text":"🎤 Ovoz holati","callback_data":"voice"}],[{"text":"💬 Matn rejimi","callback_data":"text"},{"text":"📞 Telefon holati","callback_data":"call"}],[{"text":"❓ Yordam","callback_data":"help"}]]}
async def telegram(method,data):
    if not TOKEN: raise RuntimeError("AI_AGENT_BOT_TOKEN not configured")
    async with httpx.AsyncClient(timeout=12) as c:
        res=await c.post(f"https://api.telegram.org/bot{TOKEN}/{method}",json=data)
        res.raise_for_status()
        body=res.json()
        if not body.get("ok"):raise RuntimeError("Telegram API request rejected")
        return body.get("result")
async def send(chat,text,markup=None):
    x={"chat_id":chat,"text":text,"parse_mode":"HTML"}
    if markup:x["reply_markup"]=markup
    return await telegram("sendMessage",x)
async def edit(chat,message,text,markup=MENU):
    try:return await telegram("editMessageText",{"chat_id":chat,"message_id":message,"text":text,"parse_mode":"HTML","reply_markup":markup})
    except Exception: return await send(chat,text,markup)
def message_for(kind):
    if kind=="voice":return "🎤 <b>MEZON AI Voice</b>\n\nTanlangan ovoz: "+VOICE_NAME+"\n\n"+("✅ Jonli ovozli suhbat uchun pastdagi tugmani bosing. Mikrofon ruxsati so‘raladi." if VOICE_PAGE and ELEVEN_AGENT_ID else "Ovozli suhbat hali sozlanmagan.")
    if kind=="text":return "💬 <b>Matnli rejim</b>\n\nElevenLabs agent bilan jonli matnli suhbat uchun «AI bilan jonli suhbat» tugmasini oching. Telegram chatida erkin AI matnli javob hozircha ulanmagan."
    if kind=="call":return "📞 <b>Qo‘ng‘iroqlar</b>\n\nTelefon provayderi ulanmagan. Bot avtomatik telefon qilmaydi. Qo‘ng‘iroqlar faqat oldindan rozilik va do‘kon tasdig‘i bilan yoqiladi."
    if kind=="help":return HELP
    return WELCOME
@app.get("/health")
def health():
    return {"status":"ready","service":"MEZON AI Agent (independent)","bot_configured":bool(TOKEN),"webhook_configured":bool(SECRET and BASE),"elevenlabs_widget_configured":bool(ELEVEN_AGENT_ID),"telegram_audio_transcription":False,"phone_calls_enabled":False,"windows_remote_control_enabled":False}
@app.get("/voice",response_class=HTMLResponse)
def voice_page():
    if not ELEVEN_AGENT_ID:
        raise HTTPException(503,"ElevenLabs agent is not configured")
    # The public widget is only a conversational assistant; it has no Windows or customer-data tools.
    from html import escape
    agent=escape(ELEVEN_AGENT_ID,quote=True)
    return f"""<!doctype html><html lang="uz"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#0b172a"><title>MEZON AI — Ovozli yordamchi</title><style>
    *{{box-sizing:border-box}}body{{margin:0;background:radial-gradient(ellipse at 10% 0%,#17355e,#091427 50%,#07101c);color:#e9f2ff;font-family:system-ui,-apple-system,Segoe UI,Arial,sans-serif;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:20px}}main{{width:min(600px,100%);border:1px solid #314762;border-radius:24px;padding:36px 28px;background:rgba(15,31,54,.9);box-shadow:0 16px 60px #0005;text-align:center}}.mark{{display:inline-grid;place-items:center;width:76px;height:76px;border-radius:22px;background:linear-gradient(135deg,#1d4ed8,#38bdf8);font-size:38px;margin-bottom:12px}}h1{{font-size:clamp(25px,5vw,36px);letter-spacing:-1px;margin:12px 0}}p{{color:#b3c6df;line-height:1.6}}.caps{{display:flex;justify-content:center;gap:9px;flex-wrap:wrap;margin:22px 0}}.caps span{{border:1px solid #395071;padding:7px 12px;border-radius:100px;color:#c9dcf8;font-size:13px}}.agent{{margin-top:30px;background:#f7faff;border-radius:18px;padding:15px;min-height:86px;display:flex;justify-content:center;align-items:center}}.note{{font-size:12px;margin-top:24px}}.tag{{color:#93c5fd;font-size:12px;font-weight:700;letter-spacing:1.4px}}</style></head><body><main><div class="mark">🎙</div><div class="tag">MEZON ENTERPRISE • AI VOICE</div><h1>Ovozli AI yordamchi</h1><p>O‘zbek tilida tabiiy ovozli suhbat. Mikrofoningizga ruxsat berib, MEZON AI bilan gaplashing.</p><div class="caps"><span>🇺🇿 O‘zbekcha</span><span>🎧 Tabiiy ovoz</span><span>🔐 Tasdiqli amallar</span></div><div class="agent" id="voice-widget"><elevenlabs-convai agent-id="{agent}"></elevenlabs-convai></div><p id="voice-status" role="status" aria-live="polite" style="font-size:13px;min-height:20px;color:#bbf7d0"></p><button id="mic-test" type="button" style="background:#2563eb;color:#fff;border:0;border-radius:12px;padding:12px 18px;font-weight:600;cursor:pointer">🎤 Mikrofonni tekshirish</button><p class="note">Bu yordamchi kompyuteringizni avtomatik boshqarmaydi. Maxfiy parol va shaxsiy moliyaviy ma’lumotlarni aytmang. Ovozli suhbatlar ElevenLabs xizmati orqali qayta ishlanishi mumkin.</p></main><script>(function(){{
  const status = document.getElementById('voice-status');
  const micButton = document.getElementById('mic-test');
  const show = (message, error=false) => {{
    status.textContent = message;
    status.style.color = error ? '#fecaca' : '#bbf7d0';
  }};
  if (!window.isSecureContext || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {{
    show('Mikrofon uchun HTTPS va zamonaviy brauzer kerak.', true);
    micButton.disabled = true;
  }}
  micButton.addEventListener('click', async () => {{
    try {{
      show('Mikrofon tekshirilmoqda...');
      const stream = await navigator.mediaDevices.getUserMedia({{audio:true}});
      stream.getTracks().forEach(track => track.stop());
      show('Mikrofon ishlayapti. Endi AI oynasida ovozli suhbatni boshlang.');
    }} catch (error) {{
      const code = error && error.name;
      const message = code === 'NotAllowedError' ? 'Mikrofonga ruxsat berilmagan. Brauzer manzil satrida ruxsat bering.' :
        code === 'NotFoundError' ? 'Mikrofon topilmadi. Windows ovoz sozlamalarini tekshiring.' :
        'Mikrofon ochilmadi. Brauzer va qurilma ruxsatlarini tekshiring.';
      show(message, true);
    }}
  }});
  const sources = [
    'https://unpkg.com/@elevenlabs/convai-widget-embed',
    'https://cdn.jsdelivr.net/npm/@elevenlabs/convai-widget-embed'
  ];
  let nextSource = 0;
  let finished = false;
  function loadNext() {{
    if (finished) return;
    if (nextSource >= sources.length) {{
      show('AI oynasi yuklanmadi. Internet ulanishi yoki brauzer kengaytmalarini tekshiring.', true);
      return;
    }}
    const script = document.createElement('script');
    script.src = sources[nextSource++];
    script.async = true;
    let settled = false;
    const timeout = window.setTimeout(() => {{
      if (settled || finished) return;
      settled = true;
      script.remove();
      loadNext();
    }}, 7000);
    script.onload = () => {{
      window.setTimeout(() => {{
        if (settled || finished) return;
        settled = true;
        window.clearTimeout(timeout);
        if (window.customElements && customElements.get('elevenlabs-convai')) {{
          finished = true;
          show('AI ovoz oynasi tayyor. Suhbatni boshlash tugmasini bosing.');
        }} else {{
          loadNext();
        }}
      }}, 500);
    }};
    script.onerror = () => {{
      if (settled || finished) return;
      settled = true;
      window.clearTimeout(timeout);
      loadNext();
    }};
    document.body.appendChild(script);
  }}
  show('AI ovoz oynasi yuklanmoqda...');
  loadNext();
}})();</script></body></html>"""
@app.post("/telegram-hook")
async def webhook(request:Request):
    if not SECRET or not hmac.compare_digest(request.headers.get("X-Telegram-Bot-Api-Secret-Token",""),SECRET):
        raise HTTPException(401,"Unauthorized")
    update=await request.json()
    msg=update.get("message")
    cb=update.get("callback_query")
    if msg and msg.get("chat",{}).get("type")=="private":
        who=msg.get("chat",{}).get("id")
        if msg.get("voice") or msg.get("audio"):
            await send(who,"🎧 Ovozli xabar keldi. Hozir nutqni tanish funksiyasi ulanmagan, shuning uchun suhbat hisoboti tuzilmadi.",MENU)
        else:
            text=(msg.get("text") or "").strip()
            kind={"/start":"home","/help":"help","/voice_mode":"voice","/text_mode":"text","/call":"call","/voice":"voice"}.get(text,"help")
            await send(who,message_for(kind),MENU)
    elif cb:
        try:await telegram("answerCallbackQuery",{"callback_query_id":cb["id"]})
        except Exception:pass
        if cb.get("message",{}).get("chat",{}).get("type")=="private":
            kind=cb.get("data","home")
            if kind not in ("voice","text","call","help"):kind="home"
            await edit(cb["message"]["chat"]["id"],cb["message"]["message_id"],message_for(kind))
    return {"ok":True}
@app.on_event("startup")
async def setup_webhook():
    if not TOKEN or not SECRET or not BASE.startswith("https://"):
        LOG.warning("AI Agent unconfigured: set independent BOT token, webhook secret, and public URL")
        return
    try:
        await telegram("setWebhook",{"url":BASE+"/telegram-hook","secret_token":SECRET,"allowed_updates":["message","callback_query"],"drop_pending_updates":False})
        await telegram("setMyCommands",{"commands":[{"command":"start","description":"MEZON AI bosh sahifasi"},{"command":"help","description":"Yordam"},{"command":"voice_mode","description":"Jonli ovozli suhbat"},{"command":"voice","description":"MEZON AI ovozli agent"},{"command":"text_mode","description":"Matn rejimi"},{"command":"call","description":"Qo‘ng‘iroq holati"}]})
    except Exception:
        LOG.exception("AI Agent webhook setup failed")
