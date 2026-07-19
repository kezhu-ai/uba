"""uba.memory.playbooks — Site Playbook 存储

报告核心要求:每个站点都有"playbook"(结构经验),比如:
  - github.repository: Star 在右上,Docs 在 nav
  - gmail.inbox: Search 在顶,Compose 在左上
  - zhihu.hot: 30 条按热度,顶部有登录提示

下次访问同一站点,plan engine 直接调 playbook 推荐 primary_actions,
不再从零探索。
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterator, Optional


@dataclass
class SitePlaybook:
    """一个站点类型(例 github.repository)的结构经验"""
    key: str                       # 主键,如 github.repository
    site: str                      # 注册域
    page_type: str                 # 页面类型
    pattern: str = ""              # 该类页面的"结构特征"描述
    recommended_refs: dict[str, str] = field(default_factory=dict)  # ref → name 映射(类似 {"e12": "Star"})
    risk_notes: list[str] = field(default_factory=list)
    success_count: int = 0
    failure_count: int = 0
    last_used_at: float | None = None
    created_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class PlaybookStore:
    """Site Playbook 存储(SQLite,跟 episodic 同 db)"""

    def __init__(self, db_path: Path | None = None) -> None:
        self._db_path = db_path or (Path.home() / ".uba" / "memory.db")
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _init_db(self) -> None:
        with self._conn() as c:
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS site_playbooks (
                    key TEXT PRIMARY KEY,
                    site TEXT NOT NULL,
                    page_type TEXT NOT NULL,
                    pattern TEXT,
                    recommended_refs TEXT,
                    risk_notes TEXT,
                    success_count INTEGER DEFAULT 0,
                    failure_count INTEGER DEFAULT 0,
                    last_used_at REAL,
                    created_at REAL NOT NULL
                )
                """
            )
            c.execute("CREATE INDEX IF NOT EXISTS idx_pb_site ON site_playbooks(site)")

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            conn = sqlite3.connect(str(self._db_path))
            conn.row_factory = sqlite3.Row
            try:
                yield conn
                conn.commit()
            finally:
                conn.close()

    def upsert(self, pb: SitePlaybook) -> None:
        with self._conn() as c:
            c.execute(
                """INSERT OR REPLACE INTO site_playbooks
                (key, site, page_type, pattern, recommended_refs, risk_notes,
                 success_count, failure_count, last_used_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    pb.key,
                    pb.site,
                    pb.page_type,
                    pb.pattern,
                    json.dumps(pb.recommended_refs, ensure_ascii=False),
                    json.dumps(pb.risk_notes, ensure_ascii=False),
                    pb.success_count,
                    pb.failure_count,
                    pb.last_used_at,
                    pb.created_at,
                ),
            )

    def get(self, key: str) -> SitePlaybook | None:
        with self._conn() as c:
            row = c.execute("SELECT * FROM site_playbooks WHERE key = ?", (key,)).fetchone()
            return self._row_to_pb(row) if row else None

    def list_by_site(self, site: str, limit: int = 20) -> list[SitePlaybook]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM site_playbooks WHERE site = ? ORDER BY last_used_at DESC LIMIT ?",
                (site, limit),
            ).fetchall()
            return [self._row_to_pb(r) for r in rows]

    def record_outcome(self, key: str, success: bool) -> None:
        """记录一次使用结果(成功/失败),更新统计"""
        with self._conn() as c:
            if success:
                c.execute(
                    "UPDATE site_playbooks SET success_count = success_count + 1, last_used_at = ? WHERE key = ?",
                    (time.time(), key),
                )
            else:
                c.execute(
                    "UPDATE site_playbooks SET failure_count = failure_count + 1, last_used_at = ? WHERE key = ?",
                    (time.time(), key),
                )

    @staticmethod
    def _row_to_pb(row: sqlite3.Row) -> SitePlaybook:
        return SitePlaybook(
            key=row["key"],
            site=row["site"],
            page_type=row["page_type"],
            pattern=row["pattern"] or "",
            recommended_refs=json.loads(row["recommended_refs"]) if row["recommended_refs"] else {},
            risk_notes=json.loads(row["risk_notes"]) if row["risk_notes"] else [],
            success_count=row["success_count"] or 0,
            failure_count=row["failure_count"] or 0,
            last_used_at=row["last_used_at"],
            created_at=row["created_at"],
        )


_playbook_store: PlaybookStore | None = None


def get_playbook_store() -> PlaybookStore:
    global _playbook_store
    if _playbook_store is None:
        _playbook_store = PlaybookStore()
    return _playbook_store