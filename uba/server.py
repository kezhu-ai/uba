"""UBA MCP Server

FastMCP 双协议入口(stdio + streamable-HTTP)。
P0 修复后工具数:8 核心 + 5 高阶 + 2 Twitter = 15(不含 browse_with_goal / uba_cdp_attach,这两个是 background agent 写的"新功能",P0 修复范围之外)
"""
from __future__ import annotations

import argparse
import logging
import sys

from fastmcp import FastMCP

from uba.tools import (
    navigate, snapshot, click, type as type_tool, screenshot, extract, session, takeover,

)
from uba.tools import snapshot as snapshot_tool
from uba.core.browser import get_browser_pool, normalize_session_id
from uba.memory.store import get_store as get_episode_store
from uba.memory.episode import new_episode
from uba.memory.recall import recall_site, format_for_prompt
from uba.memory.playbooks import get_playbook_store
from uba.memory.preferences import get_preference_store
from uba.recovery.reflect import reflect as do_reflect

logger = logging.getLogger("uba")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s - %(message)s",
)


def create_server() -> FastMCP:
    mcp = FastMCP(
        "uba",
        instructions=(
            "UBA — Universal Browser Brain. MCP-first browser agent with page.json observation. "
            "Use browse_snapshot to get the page tree with [ref=eN] markers. "
            "Then use browse_click(ref=eN) or browse_type(ref=eN, text) to interact. "
            "uba_observe / uba_plan / uba_act / uba_reflect / uba_recall form the 5-action cognitive loop."
        ),
    )

    # ============ 8 个基础工具(P0 修复后) ============

    @mcp.tool()
    async def browse_navigate(url: str, session_id: str = "default",
                              wait_until: str = "networkidle") -> dict:
        """跳转到 URL(用 active page,bump generation 让旧 ref 失效)"""
        return await navigate.navigate(url, session_id, wait_until)

    @mcp.tool()
    async def browse_snapshot(session_id: str = "default",
                              user_goal: str | None = None) -> dict:
        """取 active page 的 page.json(共享 page + RefRegistry 6 级 fallback)

        返回 page_json + brief + refs + ref_count + generation
        """
        return await snapshot_tool.snapshot(session_id, user_goal, include_tree=False)

    @mcp.tool()
    async def browse_click(ref: str, session_id: str = "default") -> dict:
        """按 ref 点击(支持 e12 / @e12;stale ref 报明确错误)"""
        return await click.click(ref, session_id)

    @mcp.tool()
    async def browse_type(ref: str, text: str, session_id: str = "default",
                          delay_ms: int | None = None) -> dict:
        """按 ref 在输入框输入文本"""
        return await type_tool.type_text(ref, text, session_id, delay_ms)

    @mcp.tool()
    async def browse_screenshot(session_id: str = "default",
                               full_page: bool = False,
                               selector: str | None = None) -> dict:
        """截图(active page,辅助视觉验证)"""
        return await screenshot.screenshot(session_id, full_page, selector)

    @mcp.tool()
    async def browse_extract(schema: dict, session_id: str = "default") -> dict:
        """按 JSON Schema 结构化提取最近一次 snapshot 内容(占位,需要 LLM)"""
        return await extract.extract(schema, session_id=session_id)

    @mcp.tool()
    async def browse_sessions(action: str = "list",
                               session_id: str | None = None) -> dict:
        """多 session 管理"""
        if action == "list":
            return await session.list_sessions()
        elif action == "close" and session_id:
            return await session.close_session(session_id)
        return {"error": f"unknown action {action!r} or missing session_id"}

    @mcp.tool()
    async def browse_request_takeover(
        reason: str = "captcha_detected",
        message: str = "需要人类接管",
        session_id: str = "default",
    ) -> dict:
        """请求人类接管(P0.9:由原 browse_solve_captcha 改名 + 改语义)

        Claude 检测到 captcha / 2FA / 可疑登录时调这个,agent 必须停下,等用户接管。
        **绝不**自动绕过验证码或接管用户账号。
        """
        return await takeover.request_takeover(reason, message, session_id)

    # ============ 5 个高阶工具(报告 7 推荐的 6 动作核心) ============

    @mcp.tool()
    async def uba_observe(session_id: str = "default",
                          url: str | None = None,
                          user_goal: str | None = None) -> dict:
        """统一观测入口: navigate + snapshot + recall + brain engine"""
        if url:
            await navigate.navigate(url, session_id)
        snap = await snapshot_tool.snapshot(session_id, user_goal, include_tree=False)
        page_json = snap.get("page_json", {})
        site = page_json.get("site", "")
        playbooks = get_playbook_store().list_by_site(site, limit=5)
        episodes = recall_site(site, limit=3)
        prefs = get_preference_store().all_dict()
        return {
            "page_json": page_json,
            "brief": snap.get("brief", ""),
            "memory": {
                "playbooks": [pb.to_dict() for pb in playbooks],
                "recent_episodes": [ep.to_dict() for ep in episodes],
                "format_for_prompt": format_for_prompt(episodes),
            },
            "preferences": prefs,
        }

    @mcp.tool()
    async def uba_plan(session_id: str = "default",
                       goal: str = "",
                       page_json: dict | None = None) -> dict:
        """基于 page.json + memory 生成候选动作序列"""
        if page_json is None:
            return {"error": "missing page_json. Call uba_observe first."}
        primary = page_json.get("primary_actions", [])
        pb_key = page_json.get("memory_hooks", {}).get("site_playbook_key", "")
        playbook = get_playbook_store().get(pb_key) if pb_key else None
        return {
            "goal": goal,
            "candidate_actions": primary[:5],
            "needs_approval_count": sum(1 for a in primary if a.get("needs_approval")),
            "playbook_recommendations": (
                playbook.recommended_refs if playbook else {}
            ),
            "risk_flags": page_json.get("risk_flags", []),
            "instruction": (
                "execute candidate_actions in order; stop at needs_approval; "
                "use playbook_recommendations to validate ref semantics"
            ),
        }

    @mcp.tool()
    async def uba_act(session_id: str = "default",
                      action: str = "click",
                      target_ref: str = "",
                      text: str | None = None) -> dict:
        """执行动作(click/fill),带 approval gate + episode record"""
        # approval gate 简易版(借用 snapshot 的 ref registry)
        from uba.tools.snapshot import get_ref_registry
        if action in {"click", "submit"} and target_ref:
            registry = get_ref_registry(session_id)
            ref_info = registry.get(target_ref, {})
            name = (ref_info.get("name") or "").lower()
            if any(kw in name for kw in ("delete", "remove", "pay", "confirm", "send", "publish")):
                return {
                    "executed": False,
                    "needs_approval": True,
                    "reason": f"动作 {action} @{target_ref} (\"{ref_info.get('name','')}\") 是高风险,需要人类确认",
                    "instruction": "请用户在 Claude Code 里说 '确认执行' 或 'skip'",
                }
        if action == "click":
            result = await click.click(target_ref, session_id)
        elif action == "fill":
            result = await type_tool.type_text(target_ref, text or "", session_id)
        else:
            return {"error": f"unsupported action {action!r}, use click/fill"}
        return {"executed": True, "action": action, "target_ref": target_ref, "result": result}

    @mcp.tool()
    async def uba_reflect(session_id: str = "default",
                          page_before: dict | None = None,
                          page_after: dict | None = None,
                          action: str = "",
                          target_ref: str = "") -> dict:
        """动作后反思: diff + failure cause + retry hint + 写 episode"""
        if not page_before or not page_after:
            return {"error": "missing page_before/page_after"}
        r = do_reflect(
            page_before=page_before, page_after=page_after,
            action=action, target_ref=target_ref,
        )
        ep = new_episode(
            site=page_after.get("site", "unknown"),
            goal=action + "@" + target_ref,
            metadata={"reflection": r.to_dict()},
        )
        ep.result = r.status
        get_episode_store().save(ep)
        return r.to_dict()

    @mcp.tool()
    async def uba_recall(scope: str = "site",
                          query: str = "",
                          site: str | None = None,
                          limit: int = 5) -> dict:
        """Memory OS recall"""
        if scope == "site" and site:
            playbooks = [pb.to_dict() for pb in get_playbook_store().list_by_site(site, limit)]
            episodes = [ep.to_dict() for ep in recall_site(site, limit=limit)]
            return {"scope": "site", "site": site, "playbooks": playbooks, "episodes": episodes}
        elif scope == "preferences":
            return {"scope": "preferences", "items": get_preference_store().all_dict()}
        elif scope == "episode":
            from uba.memory.recall import recall_recent
            return {"scope": "episode", "episodes": [ep.to_dict() for ep in recall_recent(limit)]}
        return {"error": f"unknown scope {scope!r}"}

    # ============ X/Twitter 集成(只读,Free API) ============

    @mcp.tool()
    async def uba_twitter_search(query: str, max_results: int = 10) -> dict:
        """搜索推文(Free API,需 X_BEARER_TOKEN)"""
        try:
            from uba.integrations import twitter
            return twitter.search_tweets(query, max_results)
        except (ValueError, Exception) as e:
            return {"error": str(e), "hint": "export X_BEARER_TOKEN=... 或在 https://developer.twitter.com/ 申请 Free app"}

    @mcp.tool()
    async def uba_twitter_user_timeline(username: str, max_results: int = 10) -> dict:
        """查用户推文(需 X_BEARER_TOKEN)"""
        try:
            from uba.integrations import twitter
            return twitter.get_user_timeline(username, max_results)
        except (ValueError, Exception) as e:
            return {"error": str(e), "hint": "export X_BEARER_TOKEN=..."}
    return mcp


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="UBA MCP Server")
    parser.add_argument(
        "--transport", choices=["stdio", "http"], default="stdio",
        help="传输协议",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)

    mcp = create_server()
    logger.info(f"uba mcp server starting, transport={args.transport}")
    if args.transport == "stdio":
        mcp.run()
    else:
        mcp.run(transport="http", host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
