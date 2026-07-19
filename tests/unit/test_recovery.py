"""UBA Recovery (Reflection) 测试"""

import pytest

from uba.recovery import reflect
from uba.core.page import RiskFlag


def _page_dict(url="https://x.com/y", title="T", site="x.com", page_type="other",
               auth="unknown", summary="", risks=None):
    return {
        "url": url,
        "title": title,
        "site": site,
        "page_type": page_type,
        "auth_state": auth,
        "summary": summary,
        "risk_flags": risks or [],
        "primary_actions": [],
    }


def test_reflect_success_url_change():
    before = _page_dict(url="https://x.com/a")
    after = _page_dict(url="https://x.com/b")
    r = reflect(before, after, action="click", target_ref="@e1")
    assert r.status == "success"
    assert r.failure_cause is None
    assert "URL" in r.diff_summary


def test_reflect_failed_no_change():
    before = _page_dict(url="https://x.com/a", summary="same")
    after = _page_dict(url="https://x.com/a", summary="same")
    r = reflect(before, after, action="click", target_ref="@e1")
    assert r.status == "partial"
    assert r.failure_cause == "no_page_change"


def test_reflect_captcha_detected():
    before = _page_dict(url="https://x.com/a")
    after = _page_dict(url="https://x.com/a", summary="please verify captcha",
                      risks=["captcha_suspected"])
    r = reflect(before, after, action="click", target_ref="@e1")
    assert r.failure_cause == "captcha_detected"
    assert r.retry_hint is not None
    assert "stealth" in r.retry_hint.lower() or "接管" in r.retry_hint


def test_reflect_login_required():
    before = _page_dict(url="https://x.com/a")
    after = _page_dict(url="https://x.com/login", summary="需要登录")
    r = reflect(before, after, action="click", target_ref="@e5")
    assert r.status == "success"  # URL changed → success
    # 但 URL 含 /login → auth_required
    assert r.failure_cause == "auth_required"


def test_reflect_retry_hint_present():
    before = _page_dict()
    after = _page_dict(summary="rate limit exceeded 429",
                      risks=[RiskFlag.LOGIN_PRESENT.value])
    r = reflect(before, after, action="click", target_ref="@e3")
    assert r.retry_hint is not None
    assert "限流" in r.retry_hint or "rate" in r.retry_hint.lower()


def test_reflect_diff_summary_format():
    before = _page_dict(url="https://a.com", risks=["login_state_present"])
    after = _page_dict(url="https://b.com", risks=["login_state_present", "destructive_action"])
    r = reflect(before, after, action="click", target_ref="@e1")
    assert "URL" in r.diff_summary
    assert "Risks" in r.diff_summary


def test_reflect_to_dict_keys():
    before = _page_dict()
    after = _page_dict(url="https://b.com")
    r = reflect(before, after, action="click", target_ref="@e1")
    d = r.to_dict()
    assert "status" in d
    assert "failure_cause" in d
    assert "retry_hint" in d
    assert "diff_summary" in d
    assert "confidence" in d