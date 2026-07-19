"""tests.e2e conftest —— pytest fixtures for end-to-end browser tests

设计要点:
  - patchright_browser 是 session 级,所有 e2e 测试共享 1 个 headless browser 实例
    (避免每个 test 都 launch,慢)
  - temp_profile 每个 test 一个独立 user-data-dir(隔离 cookies/缓存)
  - snapshot_url 用 stable URL,避免 404 / 网络抖动导致 skip 误判
  - 所有 e2e 测试用 @pytest.mark.e2e,可用 -m e2e 选择性跑
  - 失败 / 不可用 patchright 自动 skip,绝不让 unit 测试挂
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

import pytest

# e2e marker 注册
def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "e2e: end-to-end tests that require a real browser + network. "
        "May be skipped if patchright/chromium is not installed or the host is offline.",
    )


# ----- patchright 是否可用预检 -----

def _patchright_available() -> bool:
    """检查 patchright + chromium 是否可用"""
    try:
        from patchright.sync_api import sync_playwright  # noqa: F401
        return True
    except Exception:
        return False


PATCHRIGHT_AVAILABLE = _patchright_available()


# ----- fixtures -----

@pytest.fixture(scope="session")
def patchright_browser():
    """Session 级 patchright headless browser(所有 e2e 测试共享)。

    Skip 条件:
      - patchright import 失败
      - chromium launch 失败(没装)
    """
    if not PATCHRIGHT_AVAILABLE:
        pytest.skip("patchright not installed, run `uv add patchright`")

    from patchright.sync_api import sync_playwright

    pw = sync_playwright().start()
    try:
        browser = pw.chromium.launch(headless=True, args=["--no-sandbox"])
    except Exception as e:
        pw.stop()
        pytest.skip(f"chromium launch failed ({e!r}); run `uv run patchright install chromium`")

    yield browser

    # teardown
    try:
        browser.close()
    finally:
        try:
            pw.stop()
        except Exception:
            pass


@pytest.fixture
def temp_profile() -> Path:
    """每次 test 一个独立的 user-data-dir(隔离 cookies/cache),自动清理。

    返回 Path,可在 navigate.click 等工具里传给 user_data_dir。
    """
    d = Path(tempfile.mkdtemp(prefix="uba_e2e_profile_"))
    try:
        yield d
    finally:
        shutil.rmtree(d, ignore_errors=True)


@pytest.fixture
def snapshot_url() -> str:
    """返回 1 个稳定 + 小巧的 URL,适合做 snapshot 验证。

    选 example.com:
      - IANA 维护,极稳定
      - 内容极简(<10 个交互元素),方便 assert
      - 不需要登录 / 验证码
    """
    return "https://example.com"


# ----- 网络可达性预检 -----

@pytest.fixture(autouse=True)
def _network_probe():
    """每个 e2e 测试前先 ping example.com,断网时 skip。

    autouse=True 自动对所有 e2e 测试生效;但 unit 测试不在 e2e/ 目录,
    所以不会污染。
    """
    import socket
    try:
        socket.create_connection(("example.com", 443), timeout=3).close()
    except Exception as e:
        pytest.skip(f"network unreachable ({e!r}); e2e requires internet")


# ----- 隔离 BrowserPool fixture -----

@pytest.fixture
async def isolated_browser_pool(temp_profile, monkeypatch):
    """每次 test 隔离 1 个 BrowserPool,user_data_dir 走 temp_profile。

    重置 uba.core.browser 的全局 _pool,让 navigate/snapshot/click
    走我们的隔离 instance 而不是污染 ~/.uba/default。
    """
    from uba.core import browser as browser_mod
    from uba.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "user_data_dir", str(temp_profile), raising=False)

    # 重置 global pool(上 test 留下的不能要)
    browser_mod._pool = None
    pool = browser_mod.get_browser_pool()

    yield pool

    # teardown: 关闭所有 session + browser
    try:
        await pool.close_all()
    except Exception:
        pass
    browser_mod._pool = None
    # 重置 ref registries(避免下一个 test 看到 stale refs)
    try:
        from uba.tools import snapshot as snap_mod
        snap_mod._ref_registries.clear()
    except Exception:
        pass