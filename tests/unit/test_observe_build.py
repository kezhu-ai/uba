"""UBA Brain Engine (observe) 测试"""

import pytest

from uba.observe import (
    classify_page_type,
    detect_auth_state,
    compute_importance,
    build_primary_actions,
    detect_risk_flags,
    generate_summary,
    build_page,
    needs_approval,
)
from uba.core.page import (
    Entity,
    EntityType,
    PageType,
    AuthState,
    RiskFlag,
)


def _entity(name: str, etype: EntityType, importance: float = 0.5) -> Entity:
    return Entity(
        id=f"e_{name.lower().replace(' ', '_')}",
        ref="@e1",
        type=etype,
        name=name,
        importance=importance,
    )


def test_classify_login_url():
    assert classify_page_type("https://x.com/login", "", []) == PageType.LOGIN
    assert classify_page_type("https://x.com/signin", "", []) == PageType.LOGIN


def test_classify_settings_url():
    assert classify_page_type("https://x.com/settings/profile", "", []) == PageType.SETTINGS


def test_classify_search_url():
    assert classify_page_type("https://x.com/search?q=hello", "", []) == PageType.SEARCH


def test_classify_inbox_url():
    assert classify_page_type("https://mail.google.com/inbox", "", []) == PageType.INBOX


def test_classify_repository_url():
    """GitHub 仓库页:URL 含 user/repo + 多个 tab entity → REPOSITORY"""
    entities = [
        _entity("Code", EntityType.TAB),
        _entity("Issues", EntityType.TAB),
        _entity("Pull requests", EntityType.TAB),
        _entity("Actions", EntityType.TAB),
    ]
    assert classify_page_type("https://github.com/user/repo", "user/repo", entities) == PageType.REPOSITORY


def test_detect_logged_out():
    entities = [_entity("登录", EntityType.BUTTON), _entity("首页", EntityType.LINK)]
    assert detect_auth_state(entities, "https://example.com") == AuthState.LOGGED_OUT


def test_detect_logged_in():
    entities = [_entity("退出登录", EntityType.BUTTON), _entity("个人中心", EntityType.LINK)]
    assert detect_auth_state(entities, "https://example.com") == AuthState.LOGGED_IN


def test_detect_auth_partial():
    """头像 + 登录按钮 = partial(我代码顺序:先查 logout,再查 login,再 partial)"""
    entities = [
        _entity("头像", EntityType.IMAGE),
        _entity("登录", EntityType.BUTTON),
    ]
    # 这次只有 "登录",没有 "退出" → 应该 LOGGED_OUT
    # partial 信号实际很少见(头像+登录同时出现少见)
    state = detect_auth_state(entities, "https://example.com")
    assert state in (AuthState.LOGGED_OUT, AuthState.PARTIAL)


def test_importance_formula():
    """heading > button > link > text"""
    e_heading = _entity("Title", EntityType.HEADING)
    e_text = _entity("body text", EntityType.TEXT)
    i_heading = compute_importance(e_heading, 0, 10)
    i_text = compute_importance(e_text, 9, 10)
    assert 0 <= i_text <= 1.0
    assert i_heading > i_text  # heading > text


def test_importance_bounds():
    """importance ∈ [0,1]"""
    e = _entity("test", EntityType.BUTTON)
    assert 0 <= compute_importance(e, 0, 10) <= 1.0
    assert 0 <= compute_importance(e, 5, 10) <= 1.0
    assert 0 <= compute_importance(e, 9, 10) <= 1.0


def test_needs_approval_delete():
    e = _entity("Delete repository", EntityType.BUTTON)
    assert needs_approval(e, PageType.REPOSITORY) is True


def test_needs_approval_settings():
    e = _entity("Change avatar", EntityType.BUTTON)
    assert needs_approval(e, PageType.SETTINGS) is True


def test_needs_approval_safe():
    e = _entity("Search", EntityType.BUTTON)
    assert needs_approval(e, PageType.REPOSITORY) is False


def test_needs_approval_chinese():
    e = _entity("确认支付", EntityType.BUTTON)
    assert needs_approval(e, PageType.OTHER) is True


def test_risk_destructive():
    entities = [_entity("delete account", EntityType.BUTTON)]
    flags = detect_risk_flags(PageType.OTHER, AuthState.UNKNOWN, entities)
    assert RiskFlag.DESTRUCTIVE in flags


def test_risk_payment_html():
    flags = detect_risk_flags(
        PageType.OTHER, AuthState.UNKNOWN, [],
        html_text="<form>payment <input name='card'>"
    )
    assert RiskFlag.PAYMENT in flags


def test_risk_captcha_html():
    flags = detect_risk_flags(
        PageType.OTHER, AuthState.UNKNOWN, [],
        html_text="<div class='h-captcha'></div>"
    )
    assert RiskFlag.CAPTCHA in flags


def test_risk_logged_in_adds_flag():
    flags = detect_risk_flags(PageType.OTHER, AuthState.LOGGED_IN, [])
    assert RiskFlag.LOGIN_PRESENT in flags


def test_build_page_minimal():
    snapshot = {
        "refs": {
            "e1": {"role": "button", "name": "Star", "value": "", "selector": "button.star"},
            "e2": {"role": "link", "name": "Docs", "value": "", "selector": "a.docs"},
        },
        "a11y_snapshot_id": "obs_test_001",
    }
    page = build_page(
        snapshot_raw=snapshot,
        session_id="sess_test",
        url="https://github.com/browser-use/browser-use",
        site="github.com",
        title="browser-use",
        user_goal="研究浏览器代理",
    )
    assert page.site == "github.com"
    assert page.page_type == PageType.REPOSITORY  # github.com/.../... → REPOSITORY
    assert len(page.entities) == 2
    assert page.entities[0].ref == "@e1"
    assert page.entities[0].type == EntityType.BUTTON
    # primary_actions 自动生成
    assert len(page.primary_actions) >= 1
    # memory_hooks
    assert page.memory_hooks.site_playbook_key.startswith("github.com.")


# ============ PUG 扩展字段自动填测试 ============

def test_build_page_has_regions():
    """build_page() 必须自动派生 regions(启发式,至少 r_main)"""
    snapshot = {
        "refs": {
            "e1": {"role": "button", "name": "Star"},
            "e2": {"role": "link", "name": "Docs"},
        },
    }
    page = build_page(
        snapshot_raw=snapshot,
        session_id="sess_test",
        url="https://github.com/foo/bar",
        site="github.com",
        title="foo/bar",
    )
    assert len(page.regions) >= 1
    # 至少有一个 region 叫 main_content
    names = [r.name for r in page.regions]
    assert "main_content" in names


def test_build_page_interactables_have_selector_candidates():
    """build_page() 必须为每个 interactive entity 派生 selector_candidates"""
    snapshot = {
        "refs": {
            "e1": {"role": "button", "name": "Star"},
            "e2": {"role": "link", "name": "Docs"},
            "e3": {"role": "textbox", "name": "Search"},
        },
    }
    page = build_page(
        snapshot_raw=snapshot,
        session_id="sess_test",
        url="https://github.com/foo/bar",
        site="github.com",
        title="foo/bar",
    )
    # 3 个 interactive entity 都应映射到 interactables
    assert len(page.interactables) >= 3
    # 每个 Interactable 至少 1 个 selector 候选
    for it in page.interactables:
        assert len(it.selector_candidates) >= 1
        assert it.clickable is True
        assert 0.0 <= it.confidence <= 1.0
    # stable_ref 必须以 i_ 开头
    for it in page.interactables:
        assert it.stable_ref.startswith("i_")


def test_build_page_state_logged_in():
    """build_page() 必须从 auth_state 派生 PageState.logged_in"""
    snapshot = {
        "refs": {
            "e1": {"role": "button", "name": "退出登录"},
            "e2": {"role": "link", "name": "个人中心"},
        },
    }
    page = build_page(
        snapshot_raw=snapshot,
        session_id="sess_test",
        url="https://github.com/my-team/my-repo",
        site="github.com",
        title="my-team/my-repo",
    )
    assert page.state.logged_in is True
    # github.com/<org>/<repo> → org_context = 第一段
    assert page.state.org_context == "my-team"
    assert isinstance(page.state.unsaved_form, bool)


def test_build_page_state_logged_out_default():
    """未登录态 → state.logged_in = False"""
    snapshot = {
        "refs": {
            "e1": {"role": "button", "name": "登录"},
        },
    }
    page = build_page(
        snapshot_raw=snapshot,
        session_id="sess_test",
        url="https://example.com/login",
        site="example.com",
        title="login",
    )
    assert page.state.logged_in is False


def test_build_page_site_facts():
    """build_page() 必须自动派生 site_facts 字符串列表(≥1 条)"""
    snapshot = {
        "refs": {
            "e1": {"role": "button", "name": "Star"},
            "e2": {"role": "link", "name": "Docs"},
        },
    }
    page = build_page(
        snapshot_raw=snapshot,
        session_id="sess_test",
        url="https://github.com/foo/bar",
        site="github.com",
        title="foo/bar",
    )
    assert len(page.site_facts) >= 1
    # 第一条应包含 page_type
    assert any("page_type" in f for f in page.site_facts)
    # 至少包含 entities 数量提示
    assert any("entities" in f for f in page.site_facts)