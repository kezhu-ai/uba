"""UBA page.json Pydantic schema 测试"""

import pytest
from pydantic import ValidationError

from uba.core.page import (
    AuthState,
    Entity,
    EntityType,
    PageObservation,
    PageType,
    PrimaryAction,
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