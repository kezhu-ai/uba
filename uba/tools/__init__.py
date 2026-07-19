"""uba.tools —— MCP 工具集合(P0 修复后)

8 核心工具(每个都共享 active page + RefRegistry):
  - browse_navigate     - 跳 URL,bump generation
  - browse_snapshot     - 读 active page,生成 page.json + 注册 ref
  - browse_click(ref)   - 按 ref 点击(6 级 fallback + stale 检查)
  - browse_type(ref, text) - 按 ref 输入
  - browse_screenshot   - 截图(辅助视觉)
  - browse_extract      - 占位(需要 LLM)
  - browse_sessions     - session 管理
  - browse_request_takeover - human-in-the-loop 占位(captcha/2FA/可疑登录)
"""
from uba.tools import (
    navigate,
    snapshot,
    click,
    type as type_tool,
    screenshot,
    extract,
    session,
    takeover,
)

__all__ = [
    "navigate",
    "snapshot",
    "click",
    "type_tool",
    "screenshot",
    "extract",
    "session",
    "takeover",
]
