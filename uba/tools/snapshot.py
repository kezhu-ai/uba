"""browse_snapshot —— 取 active page 的 page.json(P0.5 重做)

要点:
  - 读 session.page(共享的长期 page)
  - 不 new_page()
  - ref 注册到 session 的 RefRegistry(generation + URL 都记录)
  - 输出 PUG 字段(regions/interactables/state/site_facts 由 observe.build_page 派生)
"""
from __future__ import annotations

from uba.core.browser import get_browser_pool, normalize_session_id
from uba.core.page import PageObservation
from uba.observe.build import build_page
from urllib.parse import urlparse
from uba.tools.refs import RefRegistry, LocatorSpec, normalize_ref


# 每个 session 一个 RefRegistry 实例
_ref_registries: dict[str, RefRegistry] = {}


def get_ref_registry(session_id: str) -> RefRegistry:
    """全局 per-session ref registry(由 snapshot 填充,act 时查询)"""
    sid = normalize_session_id(session_id)
    if sid not in _ref_registries:
        _ref_registries[sid] = RefRegistry()
    return _ref_registries[sid]


def reset_ref_registry(session_id: str) -> None:
    sid = normalize_session_id(session_id)
    _ref_registries.pop(sid, None)


async def snapshot(
    session_id: str = "default",
    user_goal: str | None = None,
    include_tree: bool = False,
) -> dict:
    """取 active page 的 page.json"""
    pool = get_browser_pool()
    sid = normalize_session_id(session_id)
    session = await pool.get_session(sid)
    page = await pool.get_page(sid)
    registry = get_ref_registry(sid)

    # 1) 抓取 active page 元数据
    try:
        async with session.page_lock:
            url = page.url
            title = await page.title()
            a11y = await page.accessibility.snapshot()
            try:
                html_text = await page.content()
            except Exception:
                html_text = ""
    except Exception as e:
        return {"error": f"snapshot failed: {e}"}

    # 2) 重置 ref registry(新页面 → 旧 ref 全部 stale)
    registry.clear()
    registry.set_url(url)

    # 3) 扁平化 a11y → refs
    refs = _flatten_a11y(a11y, registry)
    registry.bump_generation(url)

    # 4) 喂给 Brain Engine 生成 page.json
    snapshot_dict = {
        "refs": {k: v for k, v in refs.items()},
        "a11y_snapshot_id": f"obs_{sid}_{url[-40:]}",
    }
    page_obj = build_page(
        snapshot_raw=snapshot_dict,
        session_id=sid,
        url=url,
        site=urlparse(url).netloc,
        title=title,
        user_goal=user_goal,
        html_text=html_text,
    )
    # 把 page.json 自己的 generation 写到 evidence
    page_obj.evidence.a11y_snapshot_id = f"{snapshot_dict['a11y_snapshot_id']}@gen{session.page_generation}"

    return {
        "page_json": page_obj.to_json(),
        "brief": page_obj.brief(),
        "refs": {k: {"role": v["role"], "name": v["name"], "value": v.get("value", "")}
                  for k, v in refs.items()},
        "ref_count": len(refs),
        "session_id": sid,
        "generation": session.page_generation,
    }


_INTERACTIVE_ROLES = {
    "button", "link", "textbox", "searchbox", "combobox",
    "checkbox", "radio", "menuitem", "menuitemcheckbox", "menuitemradio",
    "option", "slider", "spinbutton", "switch", "tab", "treeitem",
}


def _is_interactive(node: dict) -> bool:
    role = node.get("role", "")
    return role in _INTERACTIVE_ROLES or node.get("name") or node.get("value")


def _flatten_a11y(root: dict, registry: RefRegistry) -> dict[str, dict]:
    """扁平化 ARIA tree,生成 ref → {role, name, value, selector} 映射

    P0.4 重做:selector 改为 candidates 列表(多级 fallback)
    """
    refs: dict[str, dict] = {}
    counter = [0]
    current_url = registry._url

    def _walk(node: dict) -> None:
        role = node.get("role", "")
        name = (node.get("name") or "").strip()
        value = node.get("value") or ""

        if _is_interactive(node):
            counter[0] += 1
            ref = f"@{e_str(counter[0])}"
            selector = node.get("selector")  # Playwright 内部 selector(可能不可靠)
            # 多级 fallback:candidates
            selector_candidates = []
            if selector:
                selector_candidates.append(selector)
            if role and name:
                # 启发式:aria-label 匹配
                aria_sel = f'[aria-label*="{name}"]'
                selector_candidates.append(aria_sel)
                if role == "link":
                    selector_candidates.append(f'a:has-text("{name}")')
                elif role == "button":
                    selector_candidates.append(f'button:has-text("{name}")')
                elif role in ("textbox", "searchbox"):
                    selector_candidates.append(f'input[placeholder*="{name}" i]')

            spec = LocatorSpec(
                ref=ref,
                role=role,
                name=name,
                nth=0,  # 简化:同 name 多元素时 nth 0
                selector_candidates=selector_candidates,
                fallback_selector=selector or "",
                element_fingerprint="",  # v0.3 再做
                captured_url=current_url,
                captured_generation=registry.generation,
            )
            registry.add(spec)
            refs[e_str(counter[0])] = {
                "ref": ref,
                "role": role,
                "name": name,
                "value": value,
                "selector_candidates": selector_candidates,
            }

        for child in node.get("children", []) or []:
            _walk(child)

    _walk(root)
    return refs


def e_str(n: int) -> str:
    """1 → '1', 12 → '12'(ref 不带 @ 前缀,统一在 normalize_ref 加)"""
    return str(n)
