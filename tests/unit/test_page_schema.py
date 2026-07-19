"""UBA page.json Pydantic schema 测试"""

import pytest
from pydantic import ValidationError

from uba.core.page import (
    AuthState,
    Entity,
    EntityType,
    Interactable,
    PageObservation,
    PageState,
    PageType,
    PrimaryAction,
    Region,
    RiskFlag,
)


def _minimal_dict(**overrides):
    base = {
        "session_id": "sess_test_001",
        "url": "https://example.com",
        "site": "example.com",
        "page_type": "other",
        "auth_state": "unknown",
        "evidence": {
            "a11y_snapshot_id": "a1",
            "screenshot_id": "b1",
        },
    }
    base.update(overrides)
    return base


def test_parse_minimal():
    page = PageObservation(**_minimal_dict())
    assert page.schema_version == "0.1"
    assert page.page_type == PageType.OTHER
    assert page.entities == []
    assert page.primary_actions == []


def test_invalid_url():
    with pytest.raises(ValidationError):
        PageObservation(**_minimal_dict(url="ftp://example.com"))


def test_importance_bounds():
    with pytest.raises(ValidationError):
        Entity(id="e_x", ref="@e1", type=EntityType.BUTTON, name="x", importance=1.5)
    with pytest.raises(ValidationError):
        Entity(id="e_x", ref="@e1", type=EntityType.BUTTON, name="x", importance=-0.1)


def test_max_entities_limit():
    entities = [
        Entity(id=f"e_n{i}", ref=f"@e{i}", type=EntityType.LINK,
               name=f"n{i}", importance=0.5)
        for i in range(501)
    ]
    with pytest.raises(ValidationError):
        PageObservation(**_minimal_dict(entities=entities))


def test_max_actions_limit():
    actions = [
        PrimaryAction(action="click", target_ref=f"@e{i}", confidence=0.5)
        for i in range(21)
    ]
    with pytest.raises(ValidationError):
        PageObservation(**_minimal_dict(primary_actions=actions))


def test_ref_pattern():
    # 合法
    Entity(id="e_a", ref="@e1", type=EntityType.BUTTON, name="a", importance=0.5)
    # 不合法: ref 缺 @
    with pytest.raises(ValidationError):
        Entity(id="e_a", ref="e1", type=EntityType.BUTTON, name="a", importance=0.5)
    # 不合法: ref 太长
    with pytest.raises(ValidationError):
        Entity(id="e_a", ref="@e12345", type=EntityType.BUTTON, name="a", importance=0.5)


def test_brief_format():
    page = PageObservation(**_minimal_dict(
        summary="test summary",
        entities=[
            Entity(id="e_btn", ref="@e1", type=EntityType.BUTTON, name="Submit", importance=0.9),
        ],
    ))
    brief = page.brief()
    assert "PageObservation" in brief
    assert "Submit" in brief
    assert "button" in brief
    assert "0.9" in brief


def test_auth_state_enum():
    page = PageObservation(**_minimal_dict(auth_state="logged_in"))
    assert page.auth_state == AuthState.LOGGED_IN
    with pytest.raises(ValidationError):
        PageObservation(**_minimal_dict(auth_state="partially_in"))


def test_risk_flag_enum():
    page = PageObservation(**_minimal_dict(risk_flags=["login_state_present", "captcha_suspected"]))
    assert RiskFlag.LOGIN_PRESENT in page.risk_flags
    with pytest.raises(ValidationError):
        PageObservation(**_minimal_dict(risk_flags=["unknown_flag"]))


def test_to_json_roundtrip():
    page = PageObservation(**_minimal_dict(summary="x"))
    j = page.to_json()
    assert j["schema_version"] == "0.1"
    assert j["site"] == "example.com"


# ============ PUG 扩展字段测试 ============

def test_regions_field():
    """默认空列表;主动传入有效 Region 通过"""
    page = PageObservation(**_minimal_dict())
    assert page.regions == []
    page2 = PageObservation(**_minimal_dict(regions=[
        Region(id="r_main", name="main_content", bbox=[0, 80, 1280, 900])
    ]))
    assert len(page2.regions) == 1
    assert page2.regions[0].id == "r_main"
    assert page2.regions[0].bbox == [0, 80, 1280, 900]


def test_regions_id_pattern():
    """id 必须 r_ 开头,中英文都可"""
    Region(id="r_main", name="x")
    Region(id="r_中文区", name="x")
    with pytest.raises(ValidationError):
        Region(id="main", name="x")  # 缺 r_ 前缀


def test_interactables_field():
    """默认空;手动传入 Interactable 通过"""
    page = PageObservation(**_minimal_dict())
    assert page.interactables == []
    page2 = PageObservation(**_minimal_dict(interactables=[
        Interactable(
            stable_ref="i_btn_star",
            role="button",
            name="Star",
            selector_candidates=["button[aria-label*='Star']", "form[action*='/star'] button"],
            clickable=True,
            confidence=0.93,
        )
    ]))
    assert page2.interactables[0].stable_ref == "i_btn_star"
    assert page2.interactables[0].confidence == 0.93
    assert len(page2.interactables[0].selector_candidates) == 2


def test_interactable_confidence_bounds():
    """confidence 必须 ∈ [0,1]"""
    Interactable(stable_ref="i_x", role="button", name="x",
                 selector_candidates=[], clickable=True, confidence=0.5)
    with pytest.raises(ValidationError):
        Interactable(stable_ref="i_x", role="button", name="x",
                     selector_candidates=[], clickable=True, confidence=1.5)


def test_state_default():
    """state 默认是 PageState(),所有字段有合理 default"""
    page = PageObservation(**_minimal_dict())
    assert isinstance(page.state, PageState)
    assert page.state.logged_in is False
    assert page.state.org_context is None
    assert page.state.unsaved_form is False
    assert page.state.blocking_modal is None


def test_state_logged_in_override():
    """手工构造 logged_in=true 的 PageState 通过"""
    page = PageObservation(**_minimal_dict(state=PageState(
        logged_in=True, org_context="my-team", unsaved_form=True,
        blocking_modal="Confirm dialog"
    )))
    assert page.state.logged_in is True
    assert page.state.org_context == "my-team"
    assert page.state.unsaved_form is True
    assert page.state.blocking_modal == "Confirm dialog"


def test_to_pug_graph():
    """to_pug_graph() 返回完整 PUG 视图 dict"""
    page = PageObservation(**_minimal_dict(
        regions=[Region(id="r_main", name="main_content", bbox=[0, 80, 1280, 900])],
        interactables=[Interactable(
            stable_ref="i_btn_ok", role="button", name="OK",
            selector_candidates=["button.ok"], clickable=True, confidence=0.9,
        )],
        state=PageState(logged_in=True),
        site_facts=["fact 1"],
    ))
    pug = page.to_pug_graph()
    assert pug["schema"] == "pug/v0.1"
    assert pug["page"]["url"] == "https://example.com"
    assert pug["page"]["site"] == "example.com"
    assert len(pug["regions"]) == 1
    assert pug["regions"][0]["name"] == "main_content"
    assert len(pug["interactables"]) == 1
    assert pug["interactables"][0]["stable_ref"] == "i_btn_ok"
    assert pug["interactables"][0]["confidence"] == 0.9
    assert pug["state"]["logged_in"] is True
    assert pug["site_facts"] == ["fact 1"]