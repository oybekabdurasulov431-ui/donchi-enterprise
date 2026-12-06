"""MEZON AI Employee: isolated read-only product tool service.

Run separately from MEZON production:
  uvicorn mezon_ai_employee:app --host 0.0.0.0 --port 8001
Environment: DATABASE_URL, MEZON_AI_TOOL_TOKEN, optional MEZON_AI_STORE_ID (required for multiple stores).
Use a PostgreSQL read-only user in production; queries are read-only.
No outgoing calls, financial writes, or desktop automation are enabled here.
"""
from __future__ import annotations

import hmac
import os
from contextlib import contextmanager
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, Field

app = FastAPI(title="MEZON AI Employee API", docs_url=None, redoc_url=None)


class ProductQuery(BaseModel):
    query: str = Field(min_length=2, max_length=100)


@contextmanager
def read_connection():
    import psycopg
    from psycopg.rows import dict_row
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise HTTPException(status_code=503, detail="Database not configured")
    with psycopg.connect(url, connect_timeout=5, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute("SET TRANSACTION READ ONLY")
        yield conn


def authenticate(token: str | None) -> None:
    expected = os.environ.get("MEZON_AI_TOOL_TOKEN", "")
    if len(expected) < 32:
        raise HTTPException(status_code=503, detail="Tool not configured")
    value = (token or "").removeprefix("Bearer ").strip()
    if not hmac.compare_digest(value.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Unauthorized")
    return None


def resolve_store_id(conn):
    """Never choose among multiple tenant stores implicitly."""
    configured = os.environ.get("MEZON_AI_STORE_ID", "").strip()
    with conn.cursor() as cur:
        if configured:
            cur.execute("SELECT id FROM stores WHERE id = %s AND status = 'active' LIMIT 1", (configured,))
            if cur.fetchone() is None:
                raise HTTPException(status_code=503, detail="Configured store unavailable")
            return configured
        cur.execute("SELECT id FROM stores WHERE status = 'active' ORDER BY id LIMIT 2")
        found = cur.fetchall()
        if len(found) != 1:
            raise HTTPException(status_code=503, detail="Explicit store selection required")
        return found[0]["id"]


@app.get("/health")
def health():
    return {"service": "mezon-ai-employee", "status": "ready", "live_calls": False}


@app.post("/tools/search_products")
def search_products(payload: ProductQuery, authorization: str | None = Header(default=None)):
    """Scoped to exactly one tenant; return only public sales details."""
    authenticate(authorization)
    term = payload.query.strip()
    if len(term) < 2:
        raise HTTPException(status_code=422, detail="Query too short")
    try:
        with read_connection() as conn:
            store_id = resolve_store_id(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, name, sku, unit, price, stock
                    FROM products
                    WHERE store_id = %s AND active = 1 AND name ILIKE %s ESCAPE '\\'
                    ORDER BY name LIMIT 10
                    """,
                    (store_id, "%" + term.replace("%", r"\\%").replace("_", r"\\_") + "%"),
                )
                items = [dict(row) for row in cur.fetchall()]
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=503, detail="Inventory temporarily unavailable")
    return {
        "items": items,
        "currency": "UZS",
        "note": "Data is live from MEZON; no reservation or price guarantee.",
    }

# Register the separate, read-only web control center.
import mezon_ai_dashboard  # noqa: E402,F401
