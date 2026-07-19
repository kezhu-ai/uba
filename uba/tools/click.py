"""browse_click —— 按 ref 点击

不用 selector,不用坐标,用 ref。
"""

from __future__ import annotations

import asyncio

from uba.core.browser import get_browser_pool
from uba.tools.snapshot import get_ref_registry


async def click(
    ref: str,
    session_id: str = "default",
    timeout_ms: int = 5_000,
) -> dict:
    """按 ref 点击元素

    Args:
        ref: 元素引用,格式 "e12"
        session_id: 会话 ID
        timeout_ms: 等待元素可见的超时

    Returns:
        {"clicked": True, "ref": str, "name": str, "url": str(after click)}
    """
    pool = get_browser_pool()
    session = await pool.get_session(session_id)
    registry = get_ref_registry(session_id)
    ref_info = registry.get(ref)
    if not ref_info:
        return {"error": f"ref {ref!r} not in registry. Call browse_snapshot first."}
    selector = ref_info.get("selector")
    if not selector:
        return {"error": f"ref {ref!r} has no selector"}

    def _click() -> dict:
        page = session.context.new_page()
        try:
            page.locator(selector).click(timeout=timeout_ms)
            return {
                "clicked": True,
                "ref": ref,
                "name": ref_info.get("name", ""),
                "url": page.url,
            }
        except Exception as e:
            return {"error": str(e), "ref": ref}

    return await asyncio.to_thread(_click)