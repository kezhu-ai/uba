"""uba browser —— Patchright ASYNC API 封装(全异步,不再用 to_thread)

设计:
  - 全部用 patchright.async_api(不再 sync_api,不再 asyncio.to_thread 跨线程)
  - 一个 event loop 内统一管理 Browser / Context / Page
  - 每个 Session 持有 1 个长期 Page(避免每次工具 new_page())
  - 多 session 隔离:每个 session 一个 BrowserContext(独立 cookies/缓存)

参考:
  - https://github.com/microsoft/playwright/issues/22831  # sync_playwright 跨线程问题
  - https://playwright.dev/python/docs/api/class-playwright  # async_playwright
"""
from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from .config import get_settings
from .stealth import build_context_kwargs, STEALTH_LAUNCH_ARGS


def _ensure_patchright_async() -> Any:
    """延迟 import:首次调用时才检查 patchright async API 是否可用"""
    try:
        from patchright.async_api import async_playwright
    except ImportError as e:
        raise ImportError(
            "patchright 未装。运行: uv add patchright && uv run patchright install chromium"
        ) from e
    return async_playwright


# ============ Session ID 归一化(P0.1) ============

_VALID_SESSION_RE = re.compile(r"[^A-Za-z0-9_]")


def normalize_session_id(session_id: str) -> str:
    """统一 session_id 格式。

    default → sess_default
    abc      → sess_abc
    sess_abc → sess_abc(已合规)
    abc-123  → sess_abc_123(清理非法字符)
    """
    s = (session_id or "").strip()
    if not s:
        s = "default"
    if s.startswith("sess_"):
        body = s[len("sess_"):]
    else:
        body = s
    body = _VALID_SESSION_RE.sub("_", body).strip("_") or "default"
    return f"sess_{body}"


@dataclass
class SessionInfo:
    """会话状态(每个 session 持有 1 个长期 Page)

    P0.2 要求:
      - session_id / context / page
      - page_lock(序列化 page 上的写操作)
      - created_at / last_active_at
    """
    session_id: str
    context: Any  # BrowserContext(async)
    page: Any    # Page(async),第一次 create_session 时创建
    page_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    user_data_dir: Path = field(default_factory=lambda: Path())
    created_at: float = field(default_factory=time.time)
    last_active_at: float = field(default_factory=time.time)
    # 防止 active page 被 ref 旧值污染的 generation 计数
    page_generation: int = 0

    def touch(self) -> None:
        self.last_active_at = time.time()


class BrowserPool:
    """全局 Browser 实例池 + 多 session 管理(全 async)"""

    def __init__(self) -> None:
        self._pw: Any = None  # async_playwright instance
        self._browser: Any = None
        self._sessions: dict[str, SessionInfo] = {}
        self._lock = asyncio.Lock()

    async def _ensure_browser(self) -> None:
        async with self._lock:
            if self._browser is not None:
                return
            settings = get_settings()
            async_playwright = _ensure_patchright_async()
            self._pw = await async_playwright().start()
            kwargs: dict[str, Any] = {
                "headless": settings.headless,
                "args": STEALTH_LAUNCH_ARGS if settings.stealth else [],
                "chromium_sandbox": False,
            }
            self._browser = await self._pw.chromium.launch(**kwargs)

    async def create_session(
        self,
        session_id: str = "default",
        *,
        user_data_dir: Optional[Path] = None,
        stealth: bool = True,
    ) -> SessionInfo:
        """新建一个 BrowserContext + 长期 Page"""
        await self._ensure_browser()
        sid = normalize_session_id(session_id)
        settings = get_settings()

        async with self._lock:
            if sid in self._sessions:
                return self._sessions[sid]
            udd = user_data_dir or (Path(settings.user_data_dir) / sid)
            udd.mkdir(parents=True, exist_ok=True)
            kwargs = build_context_kwargs(stealth=stealth)
            context = await self._browser.new_context(**kwargs)
            # P0.2: 一次创建,长期持有 1 个 page
            page = await context.new_page()
            self._sessions[sid] = SessionInfo(
                session_id=sid,
                context=context,
                page=page,
                user_data_dir=udd,
            )
            return self._sessions[sid]

    async def get_session(self, session_id: str = "default") -> SessionInfo:
        sid = normalize_session_id(session_id)
        if sid in self._sessions:
            return self._sessions[sid]
        return await self.create_session(sid)

    async def get_page(self, session_id: str = "default") -> Any:
        """取该 session 的 active page(不存在则懒建)"""
        session = await self.get_session(session_id)
        session.touch()
        if session.page is None or session.page.is_closed():
            # page 被关闭(popup 切换 / 浏览器异常),新开一个并增加 generation
            session.page = await session.context.new_page()
            session.page_generation += 1
        return session.page

    async def reset_page(self, session_id: str = "default") -> Any:
        """强制重置 active page(大幅页面变化后用)"""
        session = await self.get_session(session_id)
        if session.page and not session.page.is_closed():
            try:
                await session.page.close()
            except Exception:
                pass
        session.page = await session.context.new_page()
        session.page_generation += 1
        return session.page

    async def close_session(self, session_id: str) -> None:
        sid = normalize_session_id(session_id)
        session = self._sessions.pop(sid, None)
        if session is None:
            return
        try:
            if session.page and not session.page.is_closed():
                await session.page.close()
        except Exception:
            pass
        try:
            await session.context.close()
        except Exception:
            pass

    async def close_all(self) -> None:
        for sid in list(self._sessions.keys()):
            await self.close_session(sid)
        try:
            if self._browser is not None:
                await self._browser.close()
        except Exception:
            pass
        try:
            if self._pw is not None:
                await self._pw.stop()
        except Exception:
            pass
        self._browser = None
        self._pw = None


_pool: BrowserPool | None = None


def get_browser_pool() -> BrowserPool:
    global _pool
    if _pool is None:
        _pool = BrowserPool()
    return _pool


def reset_browser_pool() -> None:
    """测试时用"""
    global _pool
    _pool = None
