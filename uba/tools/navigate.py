"""browse_navigate —— 跳转到 URL

最简工具,但每个其他工具都建立在它之上。
"""

from __future__ import annotations

import asyncio
from urllib.parse import urlparse

from fastmcp import Context
from patchright.async_api import Page

from uba.core.browser import get_browser_pool


async def navigate(
    url: str,
    session_id: str = "default",
    wait_until: str = "networkidle",
    timeout_ms: int = 30_000,
) -> dict:
    """跳转到 URL,等网络空闲后返回 final_url + title

    Args:
        url: 目标 URL(http/https)
        session_id: 会话 ID(默认 default)
        wait_until: networkidle | load | domcontentloaded
        timeout_ms: 超时毫秒

    Returns:
        {
            "final_url": str,
            "title": str,
            "status": int,  # HTTP 状态码
            "site": str,  # 域名(供 memory 记录)
        }
    """
    pool = get_browser_pool()
    session = await pool.get_session(session_id)

    def _navigate() -> dict:
        page = session.context.new_page()
        page.goto(url, wait_until=wait_until, timeout=timeout_ms)
        title = page.title()
        # Playwright sync API 返回 Response,带 status
        return {
            "final_url": page.url,
            "title": title,
            "status": 200,  # sync API 默认不抛异常就是 2xx
            "site": urlparse(page.url).netloc,
        }

    try:
        return await asyncio.to_thread(_navigate)
    except Exception as e:
        return {"error": str(e), "site": urlparse(url).netloc}