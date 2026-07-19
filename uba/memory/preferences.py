"""uba.memory.preferences — User Preferences 存储

报告核心要求:用户级偏好记忆,如:
  - 默认语言 zh-CN
  - 不看 18+ 内容
  - 优先价格低的排序
  - 一律 confirm 支付动作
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
class Preference:
    """单条用户偏好"""
    namespace: str           # 命名空间,如 default / user_zh
    key: str                 # 偏好名,如 "language"
    value: str               # 值(JSON-encoded for complex)
    confidence: float = 1.0  # 置信度 [0,1]
    source: str = "user"     # user / inferred / imported
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class PreferenceStore:
    def __init__(self, db_path: Path | None = None) -> None:
        self._db_path = db_path or (Path.home() / ".uba" / "memory.db")
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _init_db(self) -> None:
        with self._conn() as c:
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS preferences (
                    namespace TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    confidence REAL DEFAULT 1.0,
                    source TEXT DEFAULT 'user',
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    PRIMARY KEY (namespace, key)
                )
                """
            )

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

    def set(self, pref: Preference) -> None:
        pref.updated_at = time.time()
        with self._conn() as c:
            c.execute(
                """INSERT OR REPLACE INTO preferences
                (namespace, key, value, confidence, source, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    pref.namespace,
                    pref.key,
                    pref.value,
                    pref.confidence,
                    pref.source,
                    pref.created_at,
                    pref.updated_at,
                ),
            )

    def get(self, namespace: str, key: str) -> Preference | None:
        with self._conn() as c:
            row = c.execute(
                "SELECT * FROM preferences WHERE namespace = ? AND key = ?",
                (namespace, key),
            ).fetchone()
            return self._row_to_pref(row) if row else None

    def list_namespace(self, namespace: str = "default") -> list[Preference]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM preferences WHERE namespace = ? ORDER BY key",
                (namespace,),
            ).fetchall()
            return [self._row_to_pref(r) for r in rows]

    def all_dict(self, namespace: str = "default") -> dict[str, str]:
        """返回 {key: value} 字典(LLM 友好)"""
        return {p.key: p.value for p in self.list_namespace(namespace)}

    @staticmethod
    def _row_to_pref(row: sqlite3.Row) -> Preference:
        return Preference(
            namespace=row["namespace"],
            key=row["key"],
            value=row["value"],
            confidence=row["confidence"] or 1.0,
            source=row["source"] or "user",
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )


_pref_store: PreferenceStore | None = None


def get_preference_store() -> PreferenceStore:
    global _pref_store
    if _pref_store is None:
        _pref_store = PreferenceStore()
    return _pref_store