"""browse_screenshot —— 截图(辅助视觉验证)

LLM 默认靠 a11y snapshot 读页面。截图作为兜底(canvas/SVG/视觉对比)。
返回 base64 PNG。
"""

from __future__ import annotations

import asyncio
import base64

from uba.core.browser import get_browser_pool


async def screenshot(
    session_id: str = "default",
    full_page: bool = False,
    selector: str | None = None,
) -> dict:
    """截图当前页面

    Args:
        session_id: 会话 ID
        full_page: 是否截整页(默认 False,只 viewport)
        selector: 可选 CSS selector,只截指定元素

    Returns:
        {
            "image_b64": str,  # base64 PNG
            "size": tuple,  # (width, height)
            "format": "png",
        }
    """
    pool = get_browser_pool()
    session = await pool.get_session(session_id)

    def _shoot() -> dict:
        page = session.context.new_page()
        try:
            if selector:
                png_bytes = page.locator(selector).screenshot()
            else:
                png_bytes = page.screenshot(full_page=full_page)
            img_b64 = base64.b64encode(png_bytes).decode("ascii")
            size = page.viewport_size or {}
            return {
                "image_b64": img_b64,
                "size": {"width": size.get("width", 0), "height": size.get("height", 0)},
                "format": "png",
                "size_bytes": len(png_bytes),
            }
        except Exception as e:
            return {"error": str(e)}

    return await asyncio.to_thread(_shoot)