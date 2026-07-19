"""browse_snapshot —— a11y snapshot + page.json 输出

v0.2 重构: 不再只输出 raw a11y tree,而是输出 page.json(走 Brain Engine)。

LLM 看到的是 PageObservation.brief() 紧凑摘要 + 完整 entities/primary_actions 列表,
不是 1000 行的 ARIA tree。
"""

from __future__ import annotations

import asyncio
import json
import threading
from typing import Any

from uba.core.browser import get_browser_pool
from uba.core.page import PageObservation
from uba.observe.build import build_page
from urllib.parse import urlparse


# 全局 ref registry(session_id → {ref: selector})
_ref_registry: dict[str, dict[str, dict]] = {}
_registry_lock = threading.Lock()


def get_ref_registry(session_id: str) -> dict[str, dict]:
    with _registry_lock:
        return _ref_registry.setdefault(session_id, {})


def reset_ref_registry(session_id: str) -> None:
    with _registry_lock:
        _ref_registry.pop(session_id, None)


_INTERACTIVE_ROLES = {
    "button", "link", "textbox", "searchbox", "combobox",
    "checkbox", "radio", "menuitem", "menuitemcheckbox", "menuitemradio",
    "option", "slider", "spinbutton", "switch", "tab", "treeitem",
}


def _is_interactive(node: dict) -> bool:
    role = node.get("role", "")
    return role in _INTERACTIVE_ROLES or node.get("name") or node.get("value")


def _flatten_snapshot(snapshot_root: dict, session_id: str) -> tuple[str, dict[str, dict]]:
    """扁平化 ARIA tree,生成 ref 化的文本 + ref→selector 映射

    Returns:
        (formatted_text, ref_map)
    """
    refs: dict[str, dict] = {}
    counter = [0]

    def _walk(node: dict, depth: int = 0) -> list[str]:
        lines: list[str] = []
        role = node.get("role", "")
        name = node.get("name", "") or ""
        value = node.get("value", "") or ""
        disabled = node.get("disabled", False)
        required = node.get("required", False)
        focused = node.get("focused", False)

        # 交互元素打 ref
        if _is_interactive(node):
            counter[0] += 1
            ref = f"e{counter[0]}"
            ref_info = {
                "ref": ref,
                "role": role,
                "name": name,
                "value": value,
                "selector": node.get("selector"),
            }
            refs[ref] = ref_info
            meta_parts = []
            if required:
                meta_parts.append("required")
            if disabled:
                meta_parts.append("disabled")
            if focused:
                meta_parts.append("focused")
            meta_str = (" [" + ",".join(meta_parts) + "]") if meta_parts else ""
            value_str = f' = "{value}"' if value else ""
            lines.append(f"[ref={ref}] {role} \"{name}\"{value_str}{meta_str}")
        elif name and role in {"heading", "cell", "columnheader", "rowheader", "listitem"}:
            depth_str = "  " * depth
            lines.append(f"{depth_str}{role}: \"{name}\"")

        for child in node.get("children", []) or []:
            lines.extend(_walk(child, depth + 1))
        return lines

    text_lines = _walk(snapshot_root)
    formatted = "\n".join(text_lines)
    return formatted, refs


async def snapshot(
    session_id: str = "default",
    user_goal: str | None = None,
    include_tree: bool = False,
    a11y_snapshot_id: str | None = None,
) -> dict:
    """取当前页面的 page.json(Brain Engine 输出)

    Args:
        session_id: 会话 ID
        user_goal: 用户目标(用于 primary_actions 排序 + risk 检测)
        include_tree: 是否额外返回扁平化 a11y tree(默认 False,LLM 拿 page.json 就够)
        a11y_snapshot_id: 可选,传入则写到 evidence

    Returns:
        {
            "page_json": dict,    # 完整 PageObservation
            "brief": str,         # 紧凑文本(LLM 友好)
            "refs": dict,         # ref → {role, name, selector}
            "tree": str (可选),   # 扁平化 a11y tree
        }
    """
    pool = get_browser_pool()
    session = await pool.get_session(session_id)

    def _capture() -> tuple[dict, str, dict]:
        page = session.context.new_page()
        try:
            raw_a11y = page.accessibility.snapshot()
            html_text = page.content()  # 完整 HTML,供 risk 检测
            title = page.title()
            url = page.url
            return raw_a11y, html_text, {"url": url, "title": title}
        finally:
            page.close()

    raw_a11y, html_text, meta = await asyncio.to_thread(_capture)
    if raw_a11y is None:
        return {"error": "accessibility snapshot returned null"}

    # 1. 扁平化 + ref registry
    formatted, refs = _flatten_snapshot(raw_a11y, session_id)
    registry = get_ref_registry(session_id)
    registry.clear()
    registry.update(refs)

    # 2. 喂给 Brain Engine 生成 page.json
    snapshot_dict = {
        "refs": refs,
        "a11y_snapshot_id": a11y_snapshot_id or f"obs_{session_id}_{meta['url'][-50:]}",
    }
    page_obj = build_page(
        snapshot_raw=snapshot_dict,
        session_id=session_id,
        url=meta["url"],
        site=urlparse(meta["url"]).netloc,
        title=meta["title"],
        user_goal=user_goal,
        html_text=html_text,
    )

    # 3. 输出
    result = {
        "page_json": page_obj.to_json(),
        "brief": page_obj.brief(),
        "refs": refs,
        "ref_count": len(refs),
    }
    if include_tree:
        result["tree"] = formatted
    return result