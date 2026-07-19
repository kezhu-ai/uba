"""browse_click —— 按 ref 点击(P0.2 + P0.4 + P0.6)

全 async + 共享 active page + RefRegistry 6 级 fallback + stale 检测。
"""
from __future__ import annotations

import asyncio

from uba.core.browser import get_browser_pool, normalize_session_id
from uba.tools.refs import resolve, normalize_ref, StaleRefError, RefNotFoundError


async def click(ref: str, session_id: str = "default") -> dict:
    sid = normalize_session_id(session_id)
    pool = get_browser_pool()
    session = await pool.get_session(sid)
    page = await pool.get_page(sid)
    registry = session.ref_registry  # 每个 session 自带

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
            await loc.click(timeout=5_000)
    except Exception as e:
        return {"error": f"click failed: {e}", "ref": ref_norm}
    return {
        "clicked": True,
        "ref": ref_norm,
        "name": ref_info_name(registry, ref_norm),
        "url": page.url,
    }


def ref_info_name(registry, ref: str) -> str:
    try:
        return registry.get(ref).name
    except Exception:
        return ""
