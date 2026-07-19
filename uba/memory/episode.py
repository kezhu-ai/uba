"""Episode —— 单次任务执行的记录器

用法:
    ep = Episode.new(site="zhihu.com", goal="搜索 AI Agent 热榜")
    ep.add_step({"action": "click", "target": "ref=e33", "result": "ok"})
    ep.add_step({"action": "type", "target": "ref=e12", "value": "AI Agent", "result": "ok"})
    ep.finish(result="success")
    MemoryStore.save(ep)
"""

from __future__ import annotations

import uuid
from .store import Episode


def new_episode(site: str, goal: str, metadata: dict | None = None) -> Episode:
    """新建一个 episode,自动生成 UUID"""
    return Episode(
        id=str(uuid.uuid4()),
        site=site,
        goal=goal,
        metadata=metadata or {},
    )