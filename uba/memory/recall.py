"""Recall —— 检索过去的 experience

v0.1: 简单按 site 拉历史 episode
v0.2: 加 embedding 语义搜索(查 site 的"上次怎么登录的")
v0.3: 加 website knowledge graph recall
"""

from __future__ import annotations

from typing import Optional

from .store import Episode, get_store


def recall_site(site: str, limit: int = 5) -> list[Episode]:
    """按 site 拉最近 N 条 episode

    用法:
        past = recall_site("zhihu.com")
        # Claude 看到 past,知道"上次是怎么登录的"
    """
    return get_store().list_by_site(site, limit=limit)


def recall_recent(limit: int = 20) -> list[Episode]:
    """最近 N 条 episode(跨 site)"""
    return get_store().recent(limit=limit)


def format_for_prompt(episodes: list[Episode]) -> str:
    """把 episodes 格式化成 LLM prompt 友好的文本"""
    if not episodes:
        return "(no prior memory)"
    lines = ["## Past experiences"]
    for ep in episodes:
        lines.append(f"- [{ep.started_at:.0f}] {ep.site} | goal: {ep.goal}")
        lines.append(f"  result: {ep.result} | steps: {len(ep.steps)}")
        # 取前 3 步作为 hint
        for s in ep.steps[:3]:
            lines.append(f"    - {s.get('action', '?')} {s.get('target', '')}")
    return "\n".join(lines)