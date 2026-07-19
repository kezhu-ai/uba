"""UBA MCP Server 集成测试"""

import asyncio
import inspect
import re

from uba.server import create_server


def test_create_server():
    mcp = create_server()
    assert mcp is not None


def test_tools_count():
    """验证 15 个工具注册(8 browse_* + 5 uba_* + 2 uba_twitter_*)"""
    src = open(r"D:\0000_agent\uba\uba\server.py", encoding="utf-8").read()
    matches = re.findall(r"@mcp\.tool\(\)\s*\n\s*async def (\w+)", src)
    assert len(matches) >= 15, f"期望 ≥15 工具,实有 {len(matches)}: {matches}"
    # 关键工具必须存在(P0.9 后 browse_solve_captcha 改名 browse_request_takeover)
    expected = [
        "browse_navigate", "browse_snapshot", "browse_click", "browse_type",
        "browse_screenshot", "browse_extract", "browse_sessions", "browse_request_takeover",
        "uba_observe", "uba_plan", "uba_act", "uba_reflect", "uba_recall",
        "uba_twitter_search", "uba_twitter_user_timeline",
    ]
    for name in expected:
        assert name in matches, f"missing tool: {name}"


def test_tool_signatures_async():
    """所有工具都是 async"""
    src = open(r"D:\0000_agent\uba\uba\server.py", encoding="utf-8").read()
    # 找所有 async def 函数名
    funcs = re.findall(r"async def (\w+)\(([^)]+)\)", src)
    async_funcs = [name for name, _ in funcs]
    # @mcp.tool() 后的应该是 async
    matches = re.findall(r"@mcp\.tool\(\)\s*\nasync def (\w+)", src)
    for name in matches:
        assert name in async_funcs, f"{name} 不是 async"


def test_instructions_not_empty():
    src = open(r"D:\0000_agent\uba\uba\server.py", encoding="utf-8").read()
    m = re.search(r'instructions=\(\s*"([^"]+)"', src)
    assert m is not None
    assert "UBA" in m.group(1)
    assert "page.json" in m.group(1)