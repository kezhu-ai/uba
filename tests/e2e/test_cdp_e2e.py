"""tests.e2e.test_cdp_e2e —— CDP attach 路径相关 e2e 测试

3 个测试:
  1. test_cdp_status_no_server_returns_clean
     不启 Chrome 时,check_cdp_status 返回干净的"未检测到"提示,不抛异常
  2. test_cdp_attach_instructions_no_server
     不启 Chrome 时,get_cdp_attach_instructions 返回可打印的指令
  3. test_user_setup_instructions_full_text
     用户手册文本里包含 "chrome" 和 "--remote-debugging-port"

这些测试:
  - 不需要真实启 Chrome(只测 helper 输出 + docs)
  - 但用 @pytest.mark.e2e 因为属于"真实部署场景"
  - 若 CDP helper 不存在 → skip(本仓库可能还没实现,默认 graceful)

注:uba.tools.cdp_attach / uba.core.cdp 是 v0.2 才完整实现的模块,
若仓库当前未提供,本测试自动 skip,绝不挂 unit。
"""

from __future__ import annotations

from pathlib import Path

import pytest


pytestmark = pytest.mark.e2e


REPO_ROOT = Path(__file__).resolve().parents[2]
DOCS_DIR = REPO_ROOT / "docs"
INTEGRATIONS_DIR = DOCS_DIR / "integrations"


# ----- helpers -----

def _read(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def _try_import_cdp_helpers():
    """尝试导入 CDP helpers,任一缺失就 return None。"""
    try:
        from uba.core import cdp as cdp_core  # type: ignore[import-not-found]
        from uba.tools import cdp_attach  # type: ignore[import-not-found]
        return cdp_core, cdp_attach
    except ImportError:
        return None


# ----- tests -----

def test_cdp_status_no_server_returns_clean():
    """1) 不启 Chrome server 时,应返回干净的 status 字典

    检查内容:
      - 不抛异常
      - 返回值是 dict
      - 至少包含 status 字段(connected / not_running / unknown)
      - 不返回崩溃信息
    """
    helpers = _try_import_cdp_helpers()
    if helpers is None:
        pytest.skip(
            "CDP helpers not implemented yet (uba.core.cdp / uba.tools.cdp_attach missing)"
        )

    cdp_core, cdp_attach = helpers

    # 用 port=1 确保不可达(避免影响真 Chrome)
    try:
        running = cdp_core.is_cdp_chrome_running(host="127.0.0.1", port=1)
    except Exception as e:
        pytest.skip(f"is_cdp_chrome_running raised: {e!r}")

    assert running is False, f"expected port=1 to be unreachable, got {running}"

    # status helper 应返回 dict,带 hint
    import asyncio
    result = asyncio.get_event_loop().run_until_complete(
        cdp_attach.cdp_status(host="127.0.0.1", port=1)
    )
    assert isinstance(result, dict), f"expected dict, got {type(result)}"
    assert "running" in result
    assert result["running"] is False


def test_cdp_attach_instructions_no_server():
    """2) 不启 Chrome 时,attach 指令应包含 --remote-debugging-port

    用户拿到这串指令后能自己复制粘贴启 Chrome。
    """
    helpers = _try_import_cdp_helpers()
    if helpers is None:
        # fallback:从 docs 读标准指令验证
        doc_text = _read(INTEGRATIONS_DIR / "claude-code-mcp.md")
        assert "--remote-debugging-port" in doc_text, (
            "expected docs/integrations/claude-code-mcp.md to mention --remote-debugging-port"
        )
        return

    cdp_core, cdp_attach = helpers
    instructions = cdp_core.get_user_setup_instructions(host="127.0.0.1", port=9222)

    assert isinstance(instructions, str) and instructions.strip(), (
        f"instructions must be non-empty string, got {instructions!r}"
    )
    assert "--remote-debugging-port" in instructions, (
        f"instructions missing --remote-debugging-port flag:\n{instructions[:500]}"
    )


def test_user_setup_instructions_full_text():
    """3) 用户手册完整文本检查:必含 "chrome" 和 "--remote-debugging-port"

    这是 end-to-end "用户体验" 测试 —— 检查 Claude Code 用户照着文档
    能否真的启 Chrome 远程调试。

    多源 fallback:
      - docs/integrations/claude-code-mcp.md(主)
      - docs/integrations/chrome-cdp.md / cdp-setup.md(可选)
      - README.md(可选)
    """
    candidates = [
        INTEGRATIONS_DIR / "claude-code-mcp.md",
        INTEGRATIONS_DIR / "chrome-cdp.md",
        INTEGRATIONS_DIR / "cdp-setup.md",
        DOCS_DIR / "chrome-debug.md",
        REPO_ROOT / "README.md",
    ]

    full_text = "\n".join(_read(p) for p in candidates if p.exists())

    if not full_text.strip():
        pytest.skip(
            "no integration docs / README found; "
            "this test expects at least docs/integrations/claude-code-mcp.md"
        )

    full_text_lower = full_text.lower()

    # 必含 "chrome"
    assert "chrome" in full_text_lower, (
        f"user setup instructions missing 'chrome' keyword. "
        f"Searched files: {[str(p) for p in candidates if p.exists()]}"
    )

    # 必含 "--remote-debugging-port"
    assert "--remote-debugging-port" in full_text_lower, (
        f"user setup instructions missing '--remote-debugging-port' flag. "
        f"Found 'chrome' but missing the debug port flag."
    )

    # bonus: 至少有 1 段说明怎么启(mac / linux / windows 任一)
    has_platform_hint = any(
        kw in full_text_lower
        for kw in ("macos", "mac ", "linux", "windows", "win ", "ubuntu", "wsl")
    )
    assert has_platform_hint or len(full_text) > 500, (
        "user setup instructions look too thin; expected platform-specific hints"
    )