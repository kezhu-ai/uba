"""uba.integrations.twitter — X / Twitter 集成

⚠️ 重要:本模块设计为**用户本地**运行,Claude 不替你发推,只帮你:
  - **读**:搜索推文、查 user timeline、查推文详情(Free API 即可)
  - **写**:发推/回推/点赞(需 Basic API $100/月 + 你的显式确认)

X API v2 (2026-07) 限制:
  - Free: 仅 1500 tweets/月 read,**不能 write**
  - Basic ($100/月): 3000 tweets/月 read + 50 writes/24h + 50 点赞/24h
  - Pro ($5000/月): 100万 read + 全文 search
  - Personal automation 2024 后收紧,违反 ToS = 永久封号

凭据(X 开发者后台 https://developer.twitter.com/):
  - API Key (Consumer Key)
  - API Key Secret (Consumer Secret)
  - Access Token
  - Access Token Secret
  - Bearer Token (仅 read)
  → 走环境变量,绝不放代码里/对话里

使用:
  export X_API_KEY=...
  export X_API_KEY_SECRET=...
  export X_ACCESS_TOKEN=...
  export X_ACCESS_TOKEN_SECRET=...
  uv run uba-server
  → 调 twitter_search / twitter_post 工具
"""
from __future__ import annotations

import logging
import os
from typing import Any, Optional

logger = logging.getLogger("uba.twitter")


def _get_creds() -> dict[str, str]:
    """从环境变量读 X API 凭据。任何一个缺失 → 报错(不降级到假数据)。"""
    required = ["X_API_KEY", "X_API_KEY_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_TOKEN_SECRET"]
    creds = {}
    missing = []
    for k in required:
        v = os.environ.get(k, "").strip()
        if not v:
            missing.append(k)
        else:
            creds[k] = v
    if missing:
        raise ValueError(
            f"X API 凭据缺失: {missing}. 请在 https://developer.twitter.com/ 创建 app 并 export 4 个环境变量。"
        )
    creds["X_BEARER_TOKEN"] = os.environ.get("X_BEARER_TOKEN", "")  # 可选(只读)
    return creds


def _get_oauth_client():
    """构造 tweepy.Client(标准 X API v2 SDK)"""
    try:
        import tweepy  # type: ignore
    except ImportError as e:
        raise ImportError("tweepy 未装。运行: uv add tweepy") from e
    creds = _get_creds()
    return tweepy.Client(
        consumer_key=creds["X_API_KEY"],
        consumer_secret=creds["X_API_KEY_SECRET"],
        access_token=creds["X_ACCESS_TOKEN"],
        access_token_secret=creds["X_ACCESS_TOKEN_SECRET"],
        bearer_token=creds.get("X_BEARER_TOKEN") or None,
        wait_on_rate_limit=True,
    )


# ============== READ 工具(Free API 可用) ==============

def search_tweets(query: str, max_results: int = 10) -> dict:
    """搜索推文(需要 Bearer Token)

    Args:
        query: 搜索关键词(支持 X 搜索语法,如 "python lang:en")
        max_results: 返回条数(默认 10,Free API 限 100)

    Returns:
        {"count": int, "tweets": [{"id", "text", "author_id", "created_at", ...}, ...]}
    """
    client = _get_oauth_client()
    response = client.search_recent_tweets(
        query=query,
        max_results=max(10, min(max_results, 100)),
        tweet_fields=["id", "text", "author_id", "created_at", "public_metrics", "lang"],
    )
    if not response.data:
        return {"count": 0, "tweets": []}
    tweets = [
        {
            "id": str(t.id),
            "text": t.text,
            "author_id": str(t.author_id) if t.author_id else None,
            "created_at": str(t.created_at) if t.created_at else None,
            "lang": t.lang,
            "metrics": t.public_metrics if hasattr(t, "public_metrics") else {},
        }
        for t in response.data
    ]
    return {"count": len(tweets), "tweets": tweets, "query": query}


def get_user_timeline(username: str, max_results: int = 10) -> dict:
    """获取用户最近推文(需要 Bearer Token 或 User context)"""
    client = _get_oauth_client()
    user = client.get_user(username=username)
    if not user.data:
        return {"error": f"user @{username} not found"}
    user_id = user.data.id
    response = client.get_users_tweets(
        id=user_id,
        max_results=max(5, min(max_results, 100)),
        tweet_fields=["id", "text", "created_at", "public_metrics"],
    )
    if not response.data:
        return {"user": username, "count": 0, "tweets": []}
    tweets = [
        {
            "id": str(t.id),
            "text": t.text,
            "created_at": str(t.created_at) if t.created_at else None,
            "metrics": t.public_metrics if hasattr(t, "public_metrics") else {},
        }
        for t in response.data
    ]
    return {"user": username, "count": len(tweets), "tweets": tweets}


# ============== WRITE 工具(Basic API $100/月) ==============

def post_tweet(text: str, confirm: bool = False) -> dict:
    """发推(需要 Basic API 或以上)

    ⚠️ 真实发推前必须 confirm=True(MCP 工具会强制)。
    建议:Claude Code 调用时,先让用户确认。

    Args:
        text: 推文内容(最多 280 字符)
        confirm: True 才发,False 仅预览

    Returns:
        {"posted": bool, "id": str, "text": str, "preview": str}
    """
    if not text or len(text) > 280:
        return {"error": f"text 长度 {len(text)} 超过 280 字符限制"}

    if not confirm:
        return {
            "posted": False,
            "preview": text,
            "note": "需要 confirm=True 才发。Basic API 限制 50 writes/24h。",
        }

    client = _get_oauth_client()
    try:
        response = client.create_tweet(text=text)
    except Exception as e:
        return {"error": f"发推失败: {e}", "text": text}

    if response.data:
        return {
            "posted": True,
            "id": str(response.data["id"]),
            "text": response.data["text"],
            "url": f"https://x.com/i/status/{response.data['id']}",
        }
    return {"error": "发推失败: 无响应数据", "text": text}


# ============== MCP 工具集成(在 server.py 注册) ==============

# 3 个 MCP 工具:
#   - uba_twitter_search(query, max_results)
#   - uba_twitter_user_timeline(username, max_results)
#   - uba_twitter_post(text, confirm)
#
# 配置示例(MCP client 调用时):
#   export X_BEARER_TOKEN=...   # 只需 read
#   export X_API_KEY=...        # write 需要
#   export X_API_KEY_SECRET=...
#   export X_ACCESS_TOKEN=...
#   export X_ACCESS_TOKEN_SECRET=...