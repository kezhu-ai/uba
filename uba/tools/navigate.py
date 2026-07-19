"""browse_navigate —— 全 async 走 active Page

P0.2 + P0.3 + P0.5 重做:
  - 全 async(不再 to_thread)
  - 共享 session.page(每个 session 1 个长期 page)
  - navigate 后自动 bump generation(避免旧 ref 错点)
"""
from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from uba.core.browser import get_browser_pool, normalize_session_id
from uba.tools import refs as refs_mod


async def navigate(
    url: str,
    session_id: str = "default",
    wait_until: str = "networkidle",
) -> dict:
    pool = get_browser_pool()
    sid = normalize_session_id(session_id)
    session = await pool.get_session(sid)
    page = await pool.get_page(sid)
    try:
        async with session.page_lock:
            await page.goto(url, wait_until=wait_until, timeout=30_000)
    except Exception as e:
        return {"error": f"navigate failed: {e}", "site": urlparse(url).netloc}

    # 页面变了 → ref 全部 stale
    session.page_generation += 1
    return {
        "final_url": page.url,
        "title": await page.title(),
        "site": urlparse(page.url).netloc,
        "session_id": sid,
        "generation": session.page_generation,
    }
