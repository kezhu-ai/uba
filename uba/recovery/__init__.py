"""uba.recovery — Reflection 骨架

报告核心要求:
  - diff-based outcome verification(动作后比较前后页面)
  - failure cause classification
  - retry strategy

v0.1: 启发式 diff + 简单 retry hint
v0.2: 接 LLM 做深度归因
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, Optional


_FAILURE_KEYWORDS = {
    "captcha": "captcha_detected",
    "verify you are human": "captcha_detected",
    "robot": "captcha_detected",
    "rate limit": "rate_limited",
    "429": "rate_limited",
    "forbidden": "blocked",
    "403": "blocked",
    "登录": "auth_required",
    "login": "auth_required",
    "sign in": "auth_required",
    "not found": "page_not_found",
    "404": "page_not_found",
    "captcha_suspected": "captcha_detected",
    "external_navigation_high": "navigated_away",
    "external_navigation_low": "navigated_away",
}


@dataclass
class Reflection:
    """动作后的反思结果"""
    status: str                          # success | partial | failed
    failure_cause: str | None = None     # 失败原因分类
    retry_hint: str | None = None        # 重试建议
    diff_summary: str = ""               # 前后 diff 描述
    confidence: float = 1.0              # 反思可信度

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "failure_cause": self.failure_cause,
            "retry_hint": self.retry_hint,
            "diff_summary": self.diff_summary,
            "confidence": self.confidence,
        }


def _hash_page_signature(page_dict: dict) -> str:
    """页面签名 hash(用于 diff)"""
    # 取关键字段做 hash
    keys = ["url", "title"]
    blob = "|".join(f"{k}={page_dict.get(k, '')}" for k in keys)
    if "primary_actions" in page_dict:
        blob += "|acts=" + ",".join(
            f"{a.get('action')}@{a.get('target_ref')}" for a in page_dict["primary_actions"][:5]
        )
    return hashlib.md5(blob.encode("utf-8")).hexdigest()[:12]


def reflect(
    page_before: dict,
    page_after: dict,
    action: str = "",
    target_ref: str = "",
    expected_outcome: str | None = None,
) -> Reflection:
    """动作后反思

    Args:
        page_before: 动作前 page.json
        page_after: 动作后 page.json
        action: 执行的动作(click/fill/...)
        target_ref: 操作的 ref
        expected_outcome: 期望的页面变化描述

    Returns:
        Reflection 对象
    """
    sig_before = _hash_page_signature(page_before)
    sig_after = _hash_page_signature(page_after)

    # 1. URL 变了 = 跳转成功
    url_before = page_before.get("url", "")
    url_after = page_after.get("url", "")

    # 2. 风险标记变了 = 触发新状态
    risks_before = set(page_before.get("risk_flags", []))
    risks_after = set(page_after.get("risk_flags", []))

    # 3. 失败标记检测
    failure_cause = None
    summary_after = (page_after.get("summary") or "").lower()
    for kw, cause in _FAILURE_KEYWORDS.items():
        if kw in summary_after:
            failure_cause = cause
            break
    if failure_cause is None and "captcha_suspected" in risks_after:
        failure_cause = "captcha_detected"

    # 4. 判断 status
    if sig_before == sig_after:
        # 页面没变 → 大概率失败
        if failure_cause:
            status = "failed"
        else:
            # 没变但也没标记失败,可能是动作没生效或 expected 还没发生
            status = "partial"
            failure_cause = "no_page_change"
    elif url_before != url_after:
        status = "success"  # URL 变 = 跳转
    else:
        # 同 URL 内容变
        if failure_cause:
            status = "partial"
        else:
            status = "success"

    # 5. retry hint
    retry_hint = _build_retry_hint(failure_cause, action, target_ref)

    # 6. diff summary
    diff_parts = []
    if url_before != url_after:
        diff_parts.append(f"URL: {url_before[:60]} → {url_after[:60]}")
    if risks_before != risks_after:
        diff_parts.append(f"Risks: {risks_before} → {risks_after}")
    if failure_cause:
        diff_parts.append(f"Failure: {failure_cause}")
    diff_summary = "; ".join(diff_parts) or "no_change"

    return Reflection(
        status=status,
        failure_cause=failure_cause,
        retry_hint=retry_hint,
        diff_summary=diff_summary,
        confidence=0.7 if failure_cause else 0.9,
    )


def _build_retry_hint(failure_cause: str | None, action: str, target_ref: str) -> str | None:
    if not failure_cause:
        return None
    hints = {
        "captcha_detected": f"检测到验证码(ref={target_ref}),换 stealth provider(cloakbrowser)或请求人类接管",
        "rate_limited": f"触发限流(ref={target_ref}),sleep 60s + 换 IP/UA",
        "blocked": f"被拦截(ref={target_ref}),检查 approval_policy / 换 stealth / 人类接管",
        "auth_required": f"页面要求登录(ref={target_ref}),先走 uba_login 或人类接管",
        "page_not_found": f"页面 404,检查 URL 或刷新(ref={target_ref})",
        "navigated_away": f"页面跳转(ref={target_ref}),确认是否要回到原页",
        "no_page_change": f"动作未生效(ref={target_ref}),等 1-2s 重试或换 selector",
    }
    return hints.get(failure_cause)