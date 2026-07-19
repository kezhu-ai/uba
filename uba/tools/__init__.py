"""uba.tools —— MCP 工具集合

8 个 v0.1 工具:
  - browse_navigate
  - browse_snapshot  ← 核心:a11y + ref
  - browse_click (ref=eN)
  - browse_type (ref=eN)
  - browse_screenshot
  - browse_extract
  - browse_sessions
  - browse_with_goal  ← v0.2 才完整实现
"""

from uba.tools import (
    navigate,
    snapshot,
    click,
    type as type_tool,
    screenshot,
    extract,
    session,
)

__all__ = ["navigate", "snapshot", "click", "type_tool", "screenshot", "extract", "session"]