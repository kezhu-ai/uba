"""browse_sessions —— 多 session 管理"""

from __future__ import annotations

from uba.core.browser import get_browser_pool
from uba.tools.snapshot import get_ref_registry, reset_ref_registry


async def list_sessions() -> dict:
    """列出所有活跃 session"""
    pool = get_browser_pool()
    sessions = []
    for sid in pool._sessions.keys():  # noqa: SLF001 (internal but needed)
        sessions.append({
            "session_id": sid,
            "user_data_dir": str(pool._sessions[sid].user_data_dir),
        })
    return {"sessions": sessions, "count": len(sessions)}


async def close_session(session_id: str) -> dict:
    pool = get_browser_pool()
    await pool.close_session(session_id)
    reset_ref_registry(session_id)
    return {"closed": session_id}