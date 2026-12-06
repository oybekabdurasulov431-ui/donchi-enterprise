"""MEZON AI -> MEZON business read-only integration.
No user-provided URLs, no business writes, no bearer token in frontend.
Activation requires scoped server credentials on both services.
"""
import os
import logging
from urllib.parse import urlsplit
from fastapi import APIRouter, HTTPException, Header, Response
import httpx

router = APIRouter()
LOG=logging.getLogger("mezon_ai.business")

# Always pin permitted hosts, independent of environment-provided URL.
APPROVED_HOSTS = frozenset({
    "mezon-app.up.railway.app",
    "mezon-business-staging.up.railway.app",
    "mezon.mexriddin.online",
})
PATHS = {
    "summary": "/api/ai/v1/summary",
    "low-stock": "/api/ai/v1/low-stock",
}

def configuration():
    base=os.getenv("MEZON_BUSINESS_BASE_URL","").strip().rstrip("/")
    key=os.getenv("MEZON_BUSINESS_READ_TOKEN","").strip()
    try:
        target=urlsplit(base)
        valid=(target.scheme=="https" and target.hostname in APPROVED_HOSTS
               and target.port is None and not target.username and not target.password
               and not target.path and not target.query and not target.fragment)
    except ValueError:
        valid=False
    if not valid or len(key)<32:
        raise HTTPException(503,"MEZON read-only business API is not connected")
    return base, key

@router.get("/api/enterprise/business/connection")
def connection_status():
    # Never send credentials or full internal URLs to browsers.
    try:
        configuration()
        configured=True
    except HTTPException:
        configured=False
    return {"configured":configured, "read_only":True,
            "production_data_tested":False,
            "scope":"single store, fixed endpoints",
            "note":"Configured does not prove upstream is reachable or authorized"}

@router.get("/api/enterprise/business/{report}")
async def business_report(report:str, response:Response,
                    authorization:str | None=Header(default=None)):
    from enterprise_core import require_admin
    require_admin(authorization)
    if report not in PATHS:
        raise HTTPException(404,"Unknown read-only report")
    base,key=configuration()
    response.headers["Cache-Control"]="no-store, private"
    response.headers["X-Content-Type-Options"]="nosniff"
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(6.0),
            follow_redirects=False, trust_env=False) as client:
            upstream=await client.get(base+PATHS[report],headers={
                "Authorization":"Bearer "+key, "Accept":"application/json"})
    except httpx.RequestError:
        LOG.warning("Business API transport error",exc_info=False)
        raise HTTPException(502,"MEZON business API connection unavailable")
    if upstream.status_code in (401,403):
        raise HTTPException(502,"MEZON business API authorization failed")
    if upstream.status_code!=200:
        raise HTTPException(502,"MEZON business API returned an error")
    if len(upstream.content)>32768:
        raise HTTPException(502,"MEZON business response exceeds limit")
    try:
        body=upstream.json()
    except ValueError:
        raise HTTPException(502,"MEZON business response is invalid")
    if not isinstance(body,dict) or body.get("read_only") is not True:
        raise HTTPException(502,"Untrusted MEZON business response")
    if report=="summary":
        required={"store_name","local_date","currency","sales_count","net_sales","active_products","low_stock_products"}
        if not required.issubset(body) or not isinstance(body["sales_count"],int):
            raise HTTPException(502,"Invalid MEZON summary")
        return {key:body[key] for key in required} | {"read_only":True}
    if not isinstance(body.get("items"),list) or len(body["items"])>25:
        raise HTTPException(502,"Invalid MEZON inventory data")
    items=[]
    for record in body["items"]:
        if not isinstance(record,dict) or not {"name","unit","stock","min_stock"}.issubset(record):
            raise HTTPException(502,"Invalid stock item")
        items.append({k:record[k] for k in ("name","unit","stock","min_stock")})
    return {"items":items,"read_only":True}
