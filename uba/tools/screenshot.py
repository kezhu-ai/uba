"""browse_screenshot —— 全 async 截图"""
from __future__ import annotations

import asyncio
import base64

from uba.core.browser import get_browser_pool, normalize_session_id


async def screenshot(
    session_id: str = "default",
    full_page: bool = False,
    selector: str | None = None,
) -> dict:
    sid = normalize_session_id(session_id)
    pool = get_browser_pool()
    session = await pool.get_session(sid)
    page = await pool.get_page(sid)

    try:
        async with session.page_lock:
            if selector:
                png_bytes = await page.locator(selector).screenshot()
            else:
                png_bytes = await page.screenshot(full_page=full_page)
    except Exception as e:
        return {"error": f"screenshot failed: {e}"}

    size = page.viewport_size or {}
    return {
        "image_b64": base64.b64encode(png_bytes).decode("ascii"),
        "size": {"width": size.get("width", 0), "height": size.get("height", 0)},
        "format": "png",
        "size_bytes": len(png_bytes),
    }
