"""browse_type —— 按 ref 在输入框里输入文本

支持真人逐字延迟(humanize_delay_ms,默认 80ms/字符)。
"""

from __future__ import annotations

import asyncio

from uba.core.browser import get_browser_pool
from uba.core.config import get_settings
from uba.tools.snapshot import get_ref_registry


async def type_text(
    ref: str,
    text: str,
    session_id: str = "default",
    delay_ms: int | None = None,
    timeout_ms: int = 5_000,
) -> dict:
    """按 ref 输入文本

    Args:
        ref: 元素引用(textbox/searchbox 之类)
        text: 要输入的文本
        session_id: 会话 ID
        delay_ms: 字符间延迟(模拟真人);None 用 config 默认
        timeout_ms: 等待元素超时

    Returns:
        {"typed": True, "ref": str, "text_len": int}
    """
    settings = get_settings()
    delay = delay_ms if delay_ms is not None else settings.humanize_delay_ms

    pool = get_browser_pool()
    session = await pool.get_session(session_id)
    registry = get_ref_registry(session_id)
    ref_info = registry.get(ref)
    if not ref_info:
        return {"error": f"ref {ref!r} not in registry. Call browse_snapshot first."}
    selector = ref_info.get("selector")
    if not selector:
        return {"error": f"ref {ref!r} has no selector"}

    def _type() -> dict:
        page = session.context.new_page()
        try:
            loc = page.locator(selector)
            loc.fill("")  # 先清空
            loc.type(text, delay=delay, timeout=timeout_ms)
            return {"typed": True, "ref": ref, "text_len": len(text)}
        except Exception as e:
            return {"error": str(e), "ref": ref}

    return await asyncio.to_thread(_type)