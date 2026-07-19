"""uba browser —— Patchright 同步 API 封装,线程池跑 async

设计:
  - Patchright 是 Playwright 的 fork,修补 12+ 检测点(API 完全兼容)
  - sync API 简单直接,我们包到 thread pool 里给 async 工具用
  - 多 session 隔离:每个 session 一个 BrowserContext(独立 cookies/缓存)
"""

from __future__ import annotations

import asyncio
import os
import shutil
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from .config import get_settings
from .stealth import build_context_kwargs


def _ensure_patchright() -> Any:
    """延迟 import:首次调用时才检查 patchright 是否已装"""
    try:
        from patchright.sync_api import sync_playwright
    except ImportError as e:
        raise ImportError(
            "patchright 未装。运行: uv add patchright && uv run patchright install chromium"
        ) from e
    return sync_playwright


@dataclass
class SessionInfo:
    """会话元信息"""
    session_id: str
    context: Any  # BrowserContext
    user_data_dir: Path
    created_at: float = field(default_factory=lambda: __import__("time").time())


class BrowserPool:
    """全局 Browser 实例池 + 多 session 管理"""

    def __init__(self) -> None:
        self._pw: Any = None  # playwright instance
        self._browser: Any = None
        self._sessions: dict[str, SessionInfo] = {}
        self._lock = asyncio.Lock()

    async def _ensure_browser(self) -> None:
        """懒启动 Playwright + Chromium(单例)"""
        async with self._lock:
            if self._browser is not None:
                return
            settings = get_settings()

            def _launch() -> Any:
                sync_playwright = _ensure_patchright()
                pw = sync_playwright().start()
                kwargs: dict[str, Any] = {
                    "headless": settings.headless,
                    "args": build_context_kwargs(stealth=settings.stealth)["args"],
                    "chromium_sandbox": False,
                }
                # 透传 channel(可选:用 Chrome 而不是 chromium)
                browser = pw.chromium.launch(**kwargs)
                return pw, browser

            pw, browser = await asyncio.to_thread(_launch)
            self._pw, self._browser = pw, browser

    async def create_session(
        self,
        session_id: str = "default",
        *,
        user_data_dir: Optional[Path] = None,
        stealth: bool = True,
    ) -> SessionInfo:
        """新建一个 BrowserContext(独立 cookies/storage)"""
        await self._ensure_browser()
        settings = get_settings()

        def _new_context() -> SessionInfo:
            udd = user_data_dir or (
                Path(settings.user_data_dir) / session_id
            )
            udd.mkdir(parents=True, exist_ok=True)
            kwargs = build_context_kwargs(stealth=stealth)
            context = self._browser.new_context(**kwargs)
            return SessionInfo(
                session_id=session_id,
                context=context,
                user_data_dir=udd,
            )

        async with self._lock:
            if session_id in self._sessions:
                return self._sessions[session_id]
            session = await asyncio.to_thread(_new_context)
            self._sessions[session_id] = session
            return session

    async def get_session(self, session_id: str = "default") -> SessionInfo:
        if session_id in self._sessions:
            return self._sessions[session_id]
        return await self.create_session(session_id)

    async def close_session(self, session_id: str) -> None:
        session = self._sessions.pop(session_id, None)
        if session is None:
            return

        def _close() -> None:
            try:
                session.context.close()
            except Exception:
                pass

        await asyncio.to_thread(_close)

    async def close_all(self) -> None:
        """关闭所有会话和浏览器"""
        for sid in list(self._sessions.keys()):
            await self.close_session(sid)

        def _cleanup() -> None:
            try:
                if self._browser is not None:
                    self._browser.close()
            except Exception:
                pass
            try:
                if self._pw is not None:
                    self._pw.stop()
            except Exception:
                pass

        await asyncio.to_thread(_cleanup)
        self._browser = None
        self._pw = None


# 全局单例
_pool: BrowserPool | None = None


def get_browser_pool() -> BrowserPool:
    """全局 BrowserPool 单例"""
    global _pool
    if _pool is None:
        _pool = BrowserPool()
    return _pool