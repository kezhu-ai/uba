"""browse_request_takeover —— P0.9 改名

原来 browse_solve_captcha 暗示"自动解决验证码",违反 ToS 也不安全。
改为 human-in-the-loop 语义:Claude 检测到验证码/2FA/可疑登录时,
主动让用户接管,完成后再继续。
"""
from __future__ import annotations

from typing import Any


async def request_takeover(
    reason: str = "captcha_detected",
    message: str = "需要人类接管",
    session_id: str = "default",
) -> dict:
    """请求人类接管(captcha/2FA/可疑登录时调)

    返回一个明确信号给上层 agent,agent 应停下,等用户接管。
    Claude 看到 needs_human_takeover=true 必须停下,绝不能自动绕过。

    Args:
        reason: "captcha_detected" | "2fa_required" | "suspicious_login" | "manual_review"
        message: 给用户的提示信息
        session_id: 当前 session
    """
    return {
        "needs_human_takeover": True,
        "reason": reason,
        "message": message,
        "session_id": session_id,
        "instruction": (
            "STOP automated actions. Wait for the human user to complete "
            "the verification step in the browser, then call browse_snapshot "
            "again to refresh the page state."
        ),
    }
