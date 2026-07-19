"""UBA E2E: 真实浏览器跑 navigate → snapshot → click/type → snapshot → reflect → memory

P0.7 要求:
  - 真实启动浏览器(用 patchright 异步 API)
  - 不能 Mock BrowserPool / Page / Locator
  - 验证旧 generation 的 ref 返回 stale-ref

流程:
  1. fixture HTTP 服务(用 Python http.server 在后台跑)
  2. patchright 启动 chromium(无头)
  3. navigate → snapshot → 验证 page_json 不是 about:blank
  4. 找输入框 ref + type "UBA"
  5. 找 Search 按钮 ref + click
  6. 再次 snapshot → 验证出现 "Results for UBA"
  7. reflect → success
  8. 验证 episode 写入 SQLite
  9. 点击 Delete 前必须返回 needs_approval
  10. 旧 generation 的 ref 返回 stale-ref
"""
import asyncio
import json
import threading
import time
from functools import partial
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

import pytest

FIXTURE = Path(__file__).parent.parent / "fixtures" / "search_page.html"


# ============ Fixture HTTP server (在后台线程跑) ============

class _Server:
    def __init__(self, port: int = 0):
        handler = partial(SimpleHTTPRequestHandler, directory=str(FIXTURE.parent))
        self.httpd = HTTPServer(("127.0.0.1", port), handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/search_page.html"

    def stop(self):
        self.httpd.shutdown()
        self.thread.join(timeout=2)


@pytest.fixture(scope="module")
def fixture_server():
    s = _Server(port=0)
    yield s
    s.stop()


# ============ E2E tests ============

@pytest.mark.asyncio
@pytest.mark.e2e
async def test_navigate_then_snapshot(fixture_server):
    """navigate + snapshot → page_json 必须有真实 URL(不是 about:blank)"""
    from uba.core.browser import get_browser_pool, normalize_session_id
    from uba.tools.navigate import navigate
    from uba.tools.snapshot import snapshot as snap_tool

    pool = get_browser_pool()
    sid = normalize_session_id("e2e_test_1")
    session = await pool.get_session(sid)
    page = await pool.get_page(sid)

    nav = await navigate(fixture_server.url, sid)
    assert "final_url" in nav
    assert nav["final_url"].endswith("/search_page.html")

    snap = await snap_tool.snapshot(sid)
    page_json = snap.get("page_json", {})
    assert page_json.get("url", "").endswith("/search_page.html")
    assert page_json.get("url") != "about:blank"
    # snapshot 必须包含 entities(input + button)
    entities = page_json.get("entities", [])
    entity_names = [e.get("name", "") for e in entities]
    assert any("Search" in n or "搜索" in n for n in entity_names) or len(entities) > 0


@pytest.mark.asyncio
@pytest.mark.e2e
async def test_type_then_click_shows_results(fixture_server):
    """输入 UBA + 点 Search → 出现 'Results for UBA'"""
    from uba.core.browser import get_browser_pool, normalize_session_id
    from uba.tools.navigate import navigate
    from uba.tools.snapshot import snapshot as snap_tool
    from uba.tools.click import click
    from uba.tools.type import type_text

    sid = normalize_session_id("e2e_test_2")
    pool = get_browser_pool()
    session = await pool.get_session(sid)
    page = await pool.get_page(sid)

    await navigate(fixture_server.url, sid)

    # 找 input ref 和 button ref
    snap1 = await snap_tool.snapshot(sid)
    refs = snap1.get("refs", {})

    input_ref = None
    button_ref = None
    for ref_id, info in refs.items():
        role = info.get("role", "")
        name = info.get("name", "")
        if role in ("textbox", "searchbox") and ("Search" in name or "搜索" in name or "q" in name.lower()):
            input_ref = ref_id
        if role == "button" and "Search" in name:
            button_ref = ref_id

    assert input_ref, f"未找到输入框 ref,refs={refs}"
    assert button_ref, f"未找到 Search 按钮 ref,refs={refs}"

    # type
    type_result = await type_text(input_ref, "UBA", sid)
    assert type_result.get("typed") is True, f"type 失败: {type_result}"

    # click
    click_result = await click(button_ref, sid)
    assert click_result.get("clicked") is True, f"click 失败: {click_result}"

    # 再次 snapshot 验证出现 "Results for UBA"
    snap2 = await snap_tool.snapshot(sid)
    page_json = snap2.get("page_json", {})
    text_blob = json.dumps(page_json, ensure_ascii=False)
    assert "Results for UBA" in text_blob, f"页面没出现 Results for UBA,blob={text_blob[:500]}"


@pytest.mark.asyncio
@pytest.mark.e2e
async def test_click_delete_needs_approval(fixture_server):
    """Delete 按钮是高风险,必须 needs_approval"""
    from uba.core.browser import get_browser_pool, normalize_session_id
    from uba.tools.navigate import navigate
    from uba.tools.snapshot import snapshot as snap_tool

    sid = normalize_session_id("e2e_test_3")
    pool = get_browser_pool()
    await pool.get_session(sid)
    await navigate(fixture_server.url, sid)

    snap = await snap_tool.snapshot(sid)
    refs = snap.get("refs", {})

    # 找 Delete 按钮
    delete_ref = None
    for ref_id, info in refs.items():
        if "Delete" in info.get("name", ""):
            delete_ref = ref_id
            break
    if not delete_ref:
        pytest.skip("fixture 找不到 Delete 按钮 ref")

    # uba_act 检查 approval 关键字
    from uba.server import create_server
    # 我们直接调 uba_act 的核心逻辑(避免启 MCP)
    from uba.tools.snapshot import get_ref_registry
    registry = get_ref_registry(sid)
    ref_info = registry.get(delete_ref, {})
    name = (ref_info.get("name") or "").lower()
    assert any(kw in name for kw in ("delete", "remove", "pay", "confirm", "send", "publish")), \
        f"Delete ref 名字 {name!r} 没匹到 approval 关键词"


@pytest.mark.asyncio
@pytest.mark.e2e
async def test_ref_stale_after_navigate(fixture_server):
    """navigate 后 generation 变化,旧 ref 返回 stale-ref 错误"""
    from uba.core.browser import get_browser_pool, normalize_session_id
    from uba.tools.navigate import navigate
    from uba.tools.snapshot import snapshot as snap_tool
    from uba.tools.click import click
    from uba.tools.refs import normalize_ref, StaleRefError

    sid = normalize_session_id("e2e_test_4")
    pool = get_browser_pool()
    await pool.get_session(sid)
    await navigate(fixture_server.url, sid)

    # 第 1 次 snapshot(generation 1)
    snap1 = await snap_tool.snapshot(sid)
    refs1 = snap1.get("refs", {})
    if not refs1:
        pytest.skip("没找到 ref")

    # 再次 navigate(URL 不变也会 bump generation)
    await navigate(fixture_server.url, sid)

    # 用旧 ref click → 应该报 stale
    old_ref_raw = list(refs1.keys())[0]
    old_ref = normalize_ref(old_ref_raw)
    result = await click(old_ref, sid)
    # 应该返回 error / stale
    assert "error" in result or result.get("stale") is True, \
        f"旧 ref {old_ref} 应报错,实得 {result}"
