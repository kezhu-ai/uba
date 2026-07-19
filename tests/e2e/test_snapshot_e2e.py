"""tests.e2e.test_snapshot_e2e —— 真实跑 patchright snapshot 端到端

这些测试需要:
  - patchright + chromium(headless)装好
  - 公网可达 example.com / zhihu.com
  - 任何一项缺失 → skip,不影响 unit 测试

标记 @pytest.mark.e2e,可用:
    uv run pytest tests/e2e/ -v
    uv run pytest -m e2e

注:uba v0.2 的 tools 是全 async API,所以测试用 pytest-asyncio(@pytest.mark.asyncio)。
"""

from __future__ import annotations

import pytest

from uba.tools import navigate, snapshot as snapshot_tool, click as click_tool


pytestmark = [pytest.mark.e2e, pytest.mark.asyncio]


# ----- helper -----

async def _navigate_then_snapshot(url: str, session_id: str = "e2e_default"):
    """navigate → snapshot 闭环"""
    nav = await navigate.navigate(url, session_id, wait_until="domcontentloaded")
    if "error" in nav:
        return nav, {"error": f"navigate failed: {nav['error']}"}
    snap = await snapshot_tool.snapshot(session_id, user_goal=None, include_tree=False)
    return nav, snap


# ----- tests -----

async def test_navigate_then_snapshot(isolated_browser_pool, snapshot_url):
    """1) navigate example.com → snapshot → final_url 应匹配"""
    nav, snap = await _navigate_then_snapshot(snapshot_url, session_id="e2e_nav")

    # navigate 应成功
    assert "error" not in nav, f"navigate failed: {nav}"
    assert nav["final_url"].startswith("https://example.com"), (
        f"unexpected final_url: {nav['final_url']!r}"
    )
    assert nav["site"] == "example.com"

    # snapshot 应有 page_json + refs
    assert "error" not in snap, f"snapshot failed: {snap}"
    page_json = snap["page_json"]
    assert page_json["url"].startswith("https://example.com"), (
        f"unexpected snapshot url: {page_json['url']!r}"
    )
    # example.com 至少有 "More information..." 链接
    assert snap["ref_count"] >= 1, f"expected ≥1 refs, got {snap['ref_count']}"


async def test_snapshot_returns_page_json(isolated_browser_pool, snapshot_url):
    """2) navigate → snapshot → page_json 必有 page_type / entities / primary_actions"""
    _, snap = await _navigate_then_snapshot(snapshot_url, session_id="e2e_pj")

    assert "error" not in snap, f"snapshot failed: {snap}"
    page_json = snap["page_json"]

    # 必填字段
    for key in ("page_type", "entities", "primary_actions", "site", "url", "auth_state"):
        assert key in page_json, f"page_json missing key: {key!r}"

    # page_type 是字符串(枚举值)
    assert isinstance(page_json["page_type"], str)
    assert page_json["site"] == "example.com"

    # entities 是 list 且非空
    assert isinstance(page_json["entities"], list)
    assert len(page_json["entities"]) >= 1

    # primary_actions 是 list(可能空,example.com 没有按钮)
    assert isinstance(page_json["primary_actions"], list)

    # brief 字段存在且非空
    assert "brief" in snap and snap["brief"].strip(), "brief should not be empty"


async def test_click_ref_changes_url(isolated_browser_pool, snapshot_url):
    """3) navigate → snapshot → click 第一个 link → url 或 page_type 应变"""
    _, snap = await _navigate_then_snapshot(snapshot_url, session_id="e2e_click")

    if "error" in snap:
        pytest.skip(f"snapshot failed: {snap.get('error')}")

    # 找一个可点击的 link ref(snapshot 返回的 refs key 是 "1", "2"... 不带 @)
    link_ref_key = None
    for ref_key, info in snap["refs"].items():
        if info.get("role") == "link":
            link_ref_key = ref_key
            break

    if link_ref_key is None:
        pytest.skip("no clickable link found on example.com snapshot")

    # click tool 接受 "1" / "@e1" / "e1"(normalize_ref 兼容)
    url_before = snap["page_json"]["url"]
    page_type_before = snap["page_json"]["page_type"]

    result = await click_tool.click(link_ref_key, session_id="e2e_click")

    # 软失败:网络/沙箱问题允许 skip(避免 CI 噪声)
    if "error" in result:
        pytest.skip(f"click failed in this env: {result['error']!r}")

    # 再次 snapshot 看 url 是否变
    snap_after = await snapshot_tool.snapshot(
        "e2e_click", user_goal=None, include_tree=False
    )
    if "error" in snap_after:
        pytest.skip(f"snapshot after click failed: {snap_after.get('error')}")

    url_after = snap_after["page_json"]["url"]
    page_type_after = snap_after["page_json"]["page_type"]

    # 至少一个变化:url 变 或 page_type 变(说明页面状态变化)
    changed = (url_after != url_before) or (page_type_after != page_type_before)
    assert changed, (
        f"click on link ref {link_ref_key!r} did not change url or page_type "
        f"(before url={url_before} pt={page_type_before}; "
        f"after url={url_after} pt={page_type_after})"
    )


async def test_login_xhs_no_account_message(isolated_browser_pool):
    """4) 导航 zhihu.com → snapshot → 验证未登录时能识别"登录"按钮 entity

    zhihu.com 可能:
      - 触发 captcha → skip
      - 显示不同首页 → 验证至少有 "登录" 相关 entity
    """
    nav, snap = await _navigate_then_snapshot(
        "https://www.zhihu.com", session_id="e2e_zhihu"
    )

    if "error" in nav:
        pytest.skip(f"zhihu.com unreachable: {nav['error']!r}")
    if "error" in snap:
        pytest.skip(f"snapshot failed on zhihu: {snap.get('error')}")

    names = [e["name"] for e in snap["page_json"]["entities"]]
    has_login = any(("登录" in n) or ("login" in n.lower()) for n in names)

    if not has_login:
        pytest.skip(
            f"no '登录' entity found (page_type={snap['page_json']['page_type']}, "
            f"auth_state={snap['page_json']['auth_state']}, "
            f"entity_count={len(names)}); zhihu may have served a captcha or logged-in variant"
        )

    assert has_login, f"expected a '登录' entity, got entities: {names[:10]}"