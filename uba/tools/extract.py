"""browse_extract —— 按 JSON Schema 提取页面内容

LLM 在 snapshot 后,可调用 extract(schema=...) 按结构化 schema 抽内容。
v0.1 用 LLM 提取(v0.2 可加 CSS selector / XPath 模式)。
"""

from __future__ import annotations

import asyncio
import json

import litellm

from uba.core.config import get_settings


async def extract(
    schema: dict,
    use_llm: bool = True,
    llm_model: str | None = None,
) -> dict:
    """按 JSON Schema 提取最近一次 snapshot

    Args:
        schema: JSON Schema,例 {"type": "object", "properties": {"title": {"type": "string"}, "price": {"type": "number"}}}
        use_llm: True=用 LLM 抽取(False=纯正则/v0.2)

    Returns:
        {"data": dict, "raw": str}
    """
    # 简化:LLM 拿最近 snapshot 文本 + schema,返回结构化 JSON
    # 注:实际生产需要把 snapshot 缓存到 context,这里占位简化
    return {
        "error": "extract 需要先调 browse_snapshot,把当前 snapshot 文本传过来。v0.1 占位。",
        "schema": schema,
    }