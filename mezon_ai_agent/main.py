"""Independent MEZON AI Agent bot: no dependency on the existing MEZON bot token or webhook.
All voice and phone-provider integrations are disabled until configured and verified.
"""
import os, hmac, logging, asyncio
from fastapi import FastAPI, Request, HTTPException
import httpx

app=FastAPI(title="MEZON AI Agent (separate bot)")
TOKEN=os.getenv("AI_AGENT_BOT_TOKEN","").strip()
SECRET=os.getenv("AI_AGENT_WEBHOOK_SECRET","").strip()
BASE=os.getenv("AI_AGENT_PUBLIC_URL","").rstrip("/")
VOICE_NAME=os.getenv("AI_AGENT_VOICE_NAME","MEZON AI — Uzbek Male Professional")
LOG=logging.getLogger("mezon_ai_agent")
HELP="🤖 <b>MEZON AI Agent</b>\n\nMen MEZON uchun alohida AI yordamchi botiman.\n\n/start — bosh sahifa\n/help — yordam\n/voice_mode — ovoz holati\n/text_mode — matnli rejim\n/call — qo‘ng‘iroq xizmatining holati\n\n🔐 Qarz summasini yoki shaxsiy hisob ma’lumotlarini bot orqali tasdiqlashsiz oshkor qilmaymiz."
WELCOME="🎙 <b>MEZON AI Agent</b>\n\nBu MEZON'ning asosiy savdo botidan mustaqil yordamchi. O‘zbekcha erkak ovozi va telefon integratsiyasi tayyorlanmoqda.\n\nHozir quyidagi tugmalardan foydalanishingiz mumkin."
MENU={"inline_keyboard":[[{"text":"🎤 Ovoz rejimi","callback_data":"voice"},{"text":"💬 Matn rejimi","callback_data":"text"}],[{"text":"📞 Qo‘ng‘iroq holati","callback_data":"call"},{"text":"❓ Yordam","callback_data":"help"}]]}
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
    if kind=="voice":return "🎤 <b>MEZON AI Voice</b>\n\nTanlangan ovoz: "+VOICE_NAME+"\n\nElevenLabs TTS va nutqni aniqlash hali ulanmagan. Ovoz yuborsangiz, bot uni matnga aylantirmaydi."
    if kind=="text":return "💬 <b>Matnli rejim</b>\n\nHozir /help orqali mavjud buyruqlarni ko‘rishingiz mumkin. Jonli AI javob modeli hali ulanmagan."
    if kind=="call":return "📞 <b>Qo‘ng‘iroqlar</b>\n\nTelefon provayderi ulanmagan. Bot avtomatik telefon qilmaydi. Qo‘ng‘iroqlar faqat oldindan rozilik va do‘kon tasdig‘i bilan yoqiladi."
    if kind=="help":return HELP
    return WELCOME
@app.get("/health")
def health():
    return {"status":"ready","service":"MEZON AI Agent (independent)","bot_configured":bool(TOKEN),"webhook_configured":bool(SECRET and BASE),"elevenlabs_connected":False,"phone_calls_enabled":False}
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
            kind={"/start":"home","/help":"help","/voice_mode":"voice","/text_mode":"text","/call":"call"}.get(text,"help")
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
        await telegram("setMyCommands",{"commands":[{"command":"start","description":"MEZON AI bosh sahifasi"},{"command":"help","description":"Yordam"},{"command":"voice_mode","description":"Ovoz imkoniyatlari"},{"command":"text_mode","description":"Matn rejimi"},{"command":"call","description":"Qo‘ng‘iroq holati"}]})
    except Exception:
        LOG.exception("AI Agent webhook setup failed")
