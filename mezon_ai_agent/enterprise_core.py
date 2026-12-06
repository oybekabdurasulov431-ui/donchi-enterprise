"""MEZON AI Enterprise 2.0: guarded modular control plane.
Sensitive writes require an admin token and a persistent Postgres database.
This is an orchestration foundation, not an automatic computer controller or dialer.
"""
import os, hmac, json, logging
from datetime import datetime, timezone
from uuid import uuid4
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel, Field
from typing import Literal

router = APIRouter()
LOG = logging.getLogger("mezon_ai_enterprise")
MODULES = [
 ("voice","AI Voice Studio Pro","ElevenLabs, audio diagnostics, transcript"),
 ("windows","Windows Smart Control","Local companion and explicit confirmations"),
 ("business","MEZON Business AI 360°","Read-only, permission-scoped business API"),
 ("calls","AI Call Center Pro","Consent-based outbound and inbound telephony"),
 ("workflow","Smart Workflow Builder","Reviewed workflow drafts and approvals"),
 ("memory","AI Memory Center","Explicitly stored notes with retention controls"),
 ("permission","Smart Permission Center","Scopes, least privilege and audit"),
 ("takeover","Human Takeover","Human escalation request queue"),
 ("quality","AI Quality Center","System and conversation diagnostics"),
 ("notify","Notification Center","Opt-in internal notifications"),
 ("cost","AI Cost Control","Usage budget settings and provider reporting"),
 ("security","Smart Security & Audit","Protected change history and privacy controls"),
]
EXTERNAL = {
 "voice": "configured" if os.getenv("ELEVENLABS_AGENT_ID") else "needs_configuration",
 "windows": "local_install_required",
 "business": "needs_mezon_readonly_api",
 "calls": "needs_phone_provider_and_verified_number",
 "notify": "needs_notification_provider",
 "cost": "needs_provider_usage_integration",
}
DATABASE_URL = os.getenv("MEZON_AI_DATABASE_URL", "").strip()
ADMIN_TOKEN = os.getenv("MEZON_AI_ADMIN_TOKEN", "").strip()

def require_admin(authorization: str | None):
    if not ADMIN_TOKEN:
        raise HTTPException(503, "Admin access is not configured")
    expected = "Bearer " + ADMIN_TOKEN
    if not hmac.compare_digest(authorization or "", expected):
        raise HTTPException(401, "Admin bearer token required")

def db():
    if not DATABASE_URL:
        raise HTTPException(503, "Persistent database is not configured")
    try:
        import psycopg
        con = psycopg.connect(DATABASE_URL, connect_timeout=5)
        con.execute("""CREATE TABLE IF NOT EXISTS mezon_ai2_records (
          id TEXT PRIMARY KEY, type TEXT NOT NULL, payload JSONB NOT NULL,
          status TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )""")
        con.commit()
        return con
    except Exception:
        LOG.exception("AI2 persistent database unavailable")
        raise HTTPException(503, "Persistent database unavailable")

class Draft(BaseModel):
    kind: Literal["workflow","approval","memory","takeover","notification","call_request","business_query","cost_budget"]
    title: str = Field(min_length=3,max_length=140)
    description: str = Field(min_length=1,max_length=1800)
    recipient_consent: bool = False
    metadata: dict = Field(default_factory=dict)

@router.get("/api/enterprise/modules")
def modules():
    data=[]
    for key,label,desc in MODULES:
        status = EXTERNAL.get(key, "foundation_ready")
        if key in {"workflow","memory","permission","takeover","security"} and not (DATABASE_URL and ADMIN_TOKEN):
            status = "requires_persistent_admin_setup"
        data.append({"key":key,"name":label,"description":desc,"status":status})
    return {"version":"2.0-staging","modules":data,"module_count":len(data)}

@router.get("/api/enterprise/status")
def status():
    return {"version":"2.0-staging","environment":"staging",
      "voice_configured":bool(os.getenv("ELEVENLABS_AGENT_ID")),
      "voice_conversation_tested_on_device":False,
      "desktop_companion":"local_install_required",
      "mezon_api_connected":False,"phone_calling_enabled":False,
      "persistent_storage_configured":bool(DATABASE_URL),
      "admin_auth_configured":bool(ADMIN_TOKEN),
      "database_reachable":"not_tested",
      "warning":"Configured is not proof of a successful end-to-end operation"}

@router.get("/api/enterprise/permissions")
def permissions():
    return {"principle":"deny_by_default","desktop_actions":["open_mezon","open_voice","open_calculator","open_notepad","open_downloads","show_time"],
      "automatic_shell":False,"automatic_payments":False,"automatic_dialing":False,
      "business_write_access":False,"sensitive_actions_require_local_confirmation":True}

@router.get("/api/enterprise/diagnostics")
def diagnostics():
    return {"checks":["site_https","microphone_permission","input_audio_level","speaker_test","websocket_connection","client_tools_handler","provider_session"],
      "agent_id_present":bool(os.getenv("ELEVENLABS_AGENT_ID")),
      "end_to_end_browser_audio":"must_test_on_device"}

@router.get("/api/enterprise/health")
def health():
    return {"status":"ready","version":"2.0-staging","api":True,"modules":len(MODULES)}

@router.get("/api/enterprise/records")
def records(kind: str | None = None, authorization: str | None = Header(default=None)):
    require_admin(authorization)
    if kind and kind not in {"workflow","approval","memory","takeover","notification","call_request","business_query","cost_budget"}:
        raise HTTPException(400,"Unknown record type")
    with db() as con:
        if kind:
            rows=con.execute("SELECT id,type,payload,status,created_at FROM mezon_ai2_records WHERE type=%s ORDER BY created_at DESC LIMIT 100",(kind,)).fetchall()
        else:
            rows=con.execute("SELECT id,type,payload,status,created_at FROM mezon_ai2_records ORDER BY created_at DESC LIMIT 100").fetchall()
    return {"items":[{"id":r[0],"kind":r[1],"payload":r[2],"status":r[3],"created_at":r[4].isoformat()} for r in rows]}

@router.post("/api/enterprise/drafts",status_code=201)
def create_draft(draft: Draft, authorization: str | None = Header(default=None)):
    require_admin(authorization)
    if draft.kind == "call_request" and not draft.recipient_consent:
        raise HTTPException(400,"Consent is required before recording a call request")
    if draft.kind == "memory" and any(k in draft.metadata for k in ("password","token","api_key","secret")):
        raise HTTPException(400,"Do not store credentials in AI memory")
    record_id = uuid4().hex
    payload=draft.model_dump()
    payload["note"]="Proposal only. No external action was executed."
    with db() as con:
        con.execute("INSERT INTO mezon_ai2_records(id,type,payload,status) VALUES(%s,%s,%s::jsonb,%s)",
                    (record_id,draft.kind,json.dumps(payload,ensure_ascii=False),"pending_review"))
        con.commit()
    LOG.info("AI2 proposal saved: type=%s id=%s",draft.kind,record_id)
    return {"id":record_id,"status":"pending_review","executed":False}

@router.get("/enterprise")
def enterprise():
    from fastapi.responses import HTMLResponse
    tiles="".join(
      '<article class="tile"><span class="icon">'+str(i+1).zfill(2)+'</span><h3>'+name+'</h3><p>'+desc+'</p><small data-module="'+key+'">Tekshirilmoqda...</small></article>'
      for i,(key,name,desc) in enumerate(MODULES)
    )
    html = """<!doctype html><html lang="uz"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MEZON AI Enterprise 2.0</title>
<style>*{box-sizing:border-box}body{background:radial-gradient(ellipse at 15% 0%,#1e4174,#0b1629 48%,#070e1a);color:#edf6ff;font:14px/1.5 Inter,system-ui,sans-serif;margin:0;min-height:100vh}
main{max-width:1280px;margin:auto;padding:25px 22px 65px}header{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:45px}header strong{font-size:22px;letter-spacing:-.5px}a{color:inherit;text-decoration:none}.btn{border:1px solid #517bb8;background:#215ac2;padding:12px 16px;border-radius:11px;font-weight:700;display:inline-block}.btn.alt{background:#1a3150}h1{font-size:clamp(32px,4.5vw,52px);line-height:1.12;letter-spacing:-2px;margin:12px 0}.lead{color:#b6c9df;font-size:16px;max-width:750px}.eyebrow{font-size:11px;color:#93c5fd;letter-spacing:2px;font-weight:800}.nav{display:flex;gap:10px;flex-wrap:wrap;margin:24px 0 36px}
.cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:13px}.tile{border:1px solid #304866;background:#10233a;padding:24px;border-radius:18px;min-height:190px}.tile h3{font-size:17px;margin:13px 0 6px}.tile p{color:#9fb6d0;font-size:13px;min-height:42px}.tile .icon{color:#7dd3fc;font-size:13px;letter-spacing:2px;font-weight:900}.tile small{color:#e7d38d;font-size:11px}
.stat{border:1px solid #375577;background:#11253c;padding:17px;border-radius:14px;margin-bottom:20px}.stat b{color:#93c5fd}.notice{font-size:13px;color:#b1c6de;margin-top:28px;border-top:1px solid #304563;padding:22px 0}.row{display:flex;gap:10px;flex-wrap:wrap}@media(max-width:840px){.cards{grid-template-columns:repeat(2,1fr)}}@media(max-width:570px){.cards{grid-template-columns:1fr}header{margin-bottom:25px}main{padding:22px 15px}}</style></head><body>
<main><header><strong>◈ MEZON AI <span style="color:#60a5fa">Enterprise 2.0</span></strong><a href="/desktop" class="btn alt">Desktop Center</a></header><div class="eyebrow">AI OPERATIONS PLATFORM · STAGING</div><h1>12 modul. Bitta nazorat markazi.</h1><p class="lead">Ovozli AI, Windows, CRM, qo‘ng‘iroq, avtomatlashtirish, xavfsizlik va nazorat funksiyalari uchun modulli arxitektura. Tashqi provayder ulanmagan imkoniyatlar avtomatik ishlaydi deb ko‘rsatilmaydi.</p><div class="nav"><a class="btn" href="/voice2">🎤 Voice Studio Pro</a><a class="btn alt" href="/api/enterprise/status">Tizim holati</a><a class="btn alt" href="/api/enterprise/diagnostics">Diagnostika</a><a class="btn alt" href="/api/enterprise/permissions">Ruxsatlar</a></div><div class="stat"><b id="health">Server tekshirilmoqda...</b> · <span id="state">Tashqi integratsiyalar holati yuklanmoqda</span></div>
<section class="cards">TILES_HERE</section><p class="notice">Eslatma: telefon raqami, MEZON API autentifikatsiyasi, mahalliy Windows dasturi va provider limitlari ulanmaguncha tegishli modullar faqat boshqaruv tayyorlamalari sifatida ishlaydi. Hech bir qo‘ng‘iroq yoki moliyaviy o‘zgarish avtomatik bajarilmaydi.</p></main>
<script>fetch('/api/enterprise/health').then(r=>r.json()).then(d=>document.getElementById('health').textContent=d.status==='ready'?'● Server ishlayapti':'Server tekshirish kerak').catch(()=>document.getElementById('health').textContent='● Server holati noma’lum');
fetch('/api/enterprise/modules').then(r=>r.json()).then(d=>{for(const m of d.modules){const el=document.querySelector('[data-module="'+m.key+'"]');if(el)el.textContent=m.status.replaceAll('_',' ');}document.getElementById('state').textContent=d.module_count+' ta modul katalogi yuklandi';}).catch(()=>document.getElementById('state').textContent='Modullar yuklanmadi');</script></body></html>"""
    return HTMLResponse(html.replace("TILES_HERE", tiles))
