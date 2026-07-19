"""browse_type —— 按 ref 在输入框输入(P0.2 + P0.4 + P0.6)"""
from __future__ import annotations

import asyncio

from uba.core.browser import get_browser_pool, normalize_session_id
from uba.tools.refs import resolve, normalize_ref, StaleRefError, RefNotFoundError


async def type_text(
    ref: str,
    text: str,
    session_id: str = "default",
    delay_ms: int | None = None,
) -> dict:
    sid = normalize_session_id(session_id)
    pool = get_browser_pool()
    session = await pool.get_session(sid)
    page = await pool.get_page(sid)
    registry = session.ref_registry
    if delay_ms is None:
        from uba.core.config import get_settings
        delay_ms = get_settings().humanize_delay_ms

    try:
        ref_norm = normalize_ref(ref)
    except ValueError as e:
        return {"error": str(e)}

    try:
        loc = await resolve(ref_norm, page, registry)
    except StaleRefError as e:
        return {"error": str(e), "stale": True}
    except RefNotFoundError as e:
        return {"error": str(e)}

    try:
        async with session.page_lock:
            await loc.fill("", timeout=5_000)  # 清空
            await loc.type(text, delay=delay_ms, timeout=5_000)
    except Exception as e:
        return {"error": f"type failed: {e}", "ref": ref_norm}

    return {"typed": True, "ref": ref_norm, "text_len": len(text), "url": page.url}
