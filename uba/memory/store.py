"""Memory store —— SQLite-backed local storage

存储 episodic memory(任务 + 步骤 + 结果)。
v0.1 只本地 SQLite,v0.2 升级到 Qdrant 向量索引。

不存 cookie / 不存 token(那是 browser session 的事,不是 memory 的事)。
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterator


@dataclass
class Episode:
    """一段经历(一次任务执行)"""

    id: str
    site: str                       # 域名,如 zhihu.com
    goal: str                       # 用户目标
    steps: list[dict] = field(default_factory=list)  # [{action, target, result, ts}]
    result: str = "unknown"        # success | partial | failed | unknown
    started_at: float = field(default_factory=time.time)
    finished_at: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class MemoryStore:
    """线程安全的 SQLite store,默认位置 ~/.uba/memory.db"""

    def __init__(self, db_path: Path | None = None) -> None:
        self._db_path = db_path or (Path.home() / ".uba" / "memory.db")
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _init_db(self) -> None:
        with self._conn() as c:
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS episodes (
                    id TEXT PRIMARY KEY,
                    site TEXT NOT NULL,
                    goal TEXT NOT NULL,
                    steps TEXT NOT NULL,
                    result TEXT NOT NULL,
                    started_at REAL NOT NULL,
                    finished_at REAL,
                    metadata TEXT
                )
                """
            )
            c.execute("CREATE INDEX IF NOT EXISTS idx_site ON episodes(site)")
            c.execute("CREATE INDEX IF NOT EXISTS idx_started ON episodes(started_at DESC)")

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

    def save(self, ep: Episode) -> None:
        with self._conn() as c:
            c.execute(
                """INSERT OR REPLACE INTO episodes
                (id, site, goal, steps, result, started_at, finished_at, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    ep.id,
                    ep.site,
                    ep.goal,
                    json.dumps(ep.steps, ensure_ascii=False),
                    ep.result,
                    ep.started_at,
                    ep.finished_at,
                    json.dumps(ep.metadata, ensure_ascii=False),
                ),
            )

    def get(self, ep_id: str) -> Episode | None:
        with self._conn() as c:
            row = c.execute("SELECT * FROM episodes WHERE id = ?", (ep_id,)).fetchone()
            if row is None:
                return None
            return self._row_to_episode(row)

    def list_by_site(self, site: str, limit: int = 50) -> list[Episode]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM episodes WHERE site = ? ORDER BY started_at DESC LIMIT ?",
                (site, limit),
            ).fetchall()
            return [self._row_to_episode(r) for r in rows]

    def recent(self, limit: int = 50) -> list[Episode]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM episodes ORDER BY started_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [self._row_to_episode(r) for r in rows]

    @staticmethod
    def _row_to_episode(row: sqlite3.Row) -> Episode:
        return Episode(
            id=row["id"],
            site=row["site"],
            goal=row["goal"],
            steps=json.loads(row["steps"]),
            result=row["result"],
            started_at=row["started_at"],
            finished_at=row["finished_at"],
            metadata=json.loads(row["metadata"]) if row["metadata"] else {},
        )


# 全局单例
_store: MemoryStore | None = None


def get_store() -> MemoryStore:
    global _store
    if _store is None:
        _store = MemoryStore()
    return _store