"""UBA MCP Server

FastMCP 双协议入口(stdio + streamable-HTTP)。
13 个工具(v0.2): 8 基础 + 5 高阶。

启动:
  stdio(本地 Claude Code):
    uv run uba-server
  HTTP(远程):
    uv run uba-server --transport http --port 8765
"""

from __future__ import annotations

import argparse
import logging
import sys

from fastmcp import FastMCP

from uba.tools import (
    navigate, snapshot, click, type_tool, screenshot, extract, session,
)
from uba.tools import snapshot as snapshot_tool
from uba.core.browser import get_browser_pool
from uba.memory.store import get_store as get_episode_store
from uba.memory.episode import new_episode
from uba.memory.recall import recall_site, format_for_prompt
from uba.memory.playbooks import get_playbook_store, SitePlaybook
from uba.memory.preferences import get_preference_store, Preference
from uba.recovery.reflect import reflect as do_reflect
from uba.tools.snapshot import get_ref_registry

logger = logging.getLogger("uba")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s - %(message)s",
)


def create_server() -> FastMCP:
    """构造 + 注册所有工具"""
    mcp = FastMCP(
        "uba",
        instructions=(
            "UBA — Universal Browser Brain. MCP-first browser agent with page.json observation. "
            "Use uba_observe to get a structured PageObservation (page.json v0.1) with entities, "
            "primary_actions, risk_flags. Then use uba_act(action, target_ref) to execute. "
            "uba_reflect analyzes before/after diff. uba_recall queries Memory OS."
        ),
    )

    # ============ 8 个基础工具(v0.1) ============

    @mcp.tool()
    async def browse_navigate(url: str, session_id: str = "default",
                              wait_until: str = "networkidle") -> dict:
        """跳转到 URL。返回 final_url/title/site。"""
        return await navigate.navigate(url, session_id, wait_until)

    @mcp.tool()
    async def browse_snapshot(session_id: str = "default",
                              user_goal: str | None = None,
                              include_tree: bool = False) -> dict:
        """取当前页面的 page.json(Brain Engine 输出)。

        返回 page_json + brief + refs。
        LLM 用 brief + page_json 决策,不用 raw DOM。
        """
        return await snapshot_tool.snapshot(session_id, user_goal, include_tree)

    @mcp.tool()
    async def browse_click(ref: str, session_id: str = "default") -> dict:
        """按 ref 点击(ref 来自 browse_snapshot 返回的 refs)。"""
        return await click.click(ref, session_id)

    @mcp.tool()
    async def browse_type(ref: str, text: str, session_id: str = "default",
                          delay_ms: int | None = None) -> dict:
        """按 ref 在输入框里输入文本。"""
        return await type_tool.type_text(ref, text, session_id, delay_ms)

    @mcp.tool()
    async def browse_screenshot(session_id: str = "default",
                               full_page: bool = False,
                               selector: str | None = None) -> dict:
        """截图(辅助视觉验证)。"""
        return await screenshot.screenshot(session_id, full_page, selector)

    @mcp.tool()
    async def browse_extract(schema: dict, session_id: str = "default") -> dict:
        """按 JSON Schema 结构化提取(占位,需要先调 browse_snapshot)。"""
        return await extract.extract(schema, session_id=session_id)

    @mcp.tool()
    async def browse_sessions(action: str = "list",
                               session_id: str | None = None) -> dict:
        """多 session 管理。"""
        if action == "list":
            return await session.list_sessions()
        elif action == "close" and session_id:
            return await session.close_session(session_id)
        return {"error": f"unknown action {action!r} or missing session_id"}

    @mcp.tool()
    async def browse_solve_captcha(site_key: str | None = None,
                                   session_id: str = "default") -> dict:
        """验证码求解占位。"""
        return {"solved": False, "note": "v0.1 占位,集成 2captcha/browser-act 待 v0.2"}

    # ============ 5 个高阶工具(v0.2 - 报告核心) ============

    @mcp.tool()
    async def uba_observe(session_id: str = "default",
                          url: str | None = None,
                          user_goal: str | None = None) -> dict:
        """统一观测入口: 自动 navigate + snapshot + recall + brain engine。

        返回完整 page.json(含 entities/primary_actions/risk_flags/memory_hooks)
        + recall 结果(历史经验)+ user preferences。
        """
        if url:
            await navigate.navigate(url, session_id)
        snap = await snapshot_tool.snapshot(session_id, user_goal, include_tree=False)
        page_json = snap.get("page_json", {})
        # recall: 找 site 相关的 playbook + 历史 episode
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
        """基于 page.json + memory 生成候选动作序列 + approval policy。

        v0.1: 用 page.json 里的 primary_actions(已含 confidence + needs_approval)
        + playbook 推荐(若有)。
        v0.2: LLM 生成新候选 + 反向校验。
        """
        if page_json is None:
            return {"error": "missing page_json. Call uba_observe first."}
        primary = page_json.get("primary_actions", [])
        # 从 playbook 提取推荐(若有)
        pb_key = page_json.get("memory_hooks", {}).get("site_playbook_key", "")
        playbook = get_playbook_store().get(pb_key) if pb_key else None
        plan = {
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
        return plan

    @mcp.tool()
    async def uba_act(session_id: str = "default",
                      action: str = "click",
                      target_ref: str = "",
                      text: str | None = None) -> dict:
        """执行一个动作(click/fill/scroll),带 approval gate。

        返回: 动作执行结果 + approval 状态 + episode 记录 step。
        """
        # approval gate
        if action in {"click", "submit"} and target_ref:
            registry = get_ref_registry(session_id)
            ref_info = registry.get(target_ref, {})
            name = (ref_info.get("name") or "").lower()
            approval_kw = ("delete", "remove", "pay", "confirm", "send", "publish")
            if any(kw in name for kw in approval_kw):
                return {
                    "executed": False,
                    "needs_approval": True,
                    "reason": f"动作 {action} @{target_ref} (\"{ref_info.get('name','')}\") 是高风险,需要人类确认",
                    "instruction": "请用户在 Claude Code 里说 '确认执行' 或 'skip'",
                }

        # 实际执行
        if action == "click":
            result = await click.click(target_ref, session_id)
        elif action == "fill":
            result = await type_tool.type_text(target_ref, text or "", session_id)
        else:
            result = {"error": f"unsupported action {action!r}, use click/fill"}

        # 写 episode(简易 record)
        return {"executed": True, "action": action, "target_ref": target_ref, "result": result}

    @mcp.tool()
    async def uba_reflect(session_id: str = "default",
                          page_before: dict | None = None,
                          page_after: dict | None = None,
                          action: str = "",
                          target_ref: str = "") -> dict:
        """动作后反思: 基于 before/after page.json 的 diff + failure classification。

        返回 status(success/partial/failed)+ failure_cause + retry_hint。
        """
        if not page_before or not page_after:
            return {"error": "missing page_before/page_after"}
        r = do_reflect(
            page_before=page_before,
            page_after=page_after,
            action=action,
            target_ref=target_ref,
        )
        # 写 episodic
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
        """Memory OS recall 接口。

        scope:
          - site: 查 site_playbooks + 最近的 site episodes
          - preferences: 查用户偏好
          - episode: 查所有最近 episodes
        """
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

    # ============ X/Twitter 集成(只读,Free API 可用) ============
    # 不注册 post_tweet — 发推需要 Basic API $100/月 + 用户显式 confirm
    # v0.1 默认只读,符合 99% 调研场景;v0.3+ 视用户需求再补 write 工具

    @mcp.tool()
    async def uba_twitter_search(query: str, max_results: int = 10) -> dict:
        """搜索推文(Free API 即可,需要 X_BEARER_TOKEN)

        走 Free X API v2,1500 tweets/月。
        用 env X_BEARER_TOKEN 鉴权,绝不在代码里。
        """
        try:
            from uba.integrations import twitter
            return twitter.search_tweets(query, max_results)
        except ValueError as e:
            return {"error": str(e), "hint": "export X_BEARER_TOKEN=... 或在 https://developer.twitter.com/ 申请 Free app"}
        except Exception as e:
            return {"error": f"X API 调用失败: {e}"}

    @mcp.tool()
    async def uba_twitter_user_timeline(username: str, max_results: int = 10) -> dict:
        """查用户最近推文(需 X_BEARER_TOKEN)"""
        try:
            from uba.integrations import twitter
            return twitter.get_user_timeline(username, max_results)
        except ValueError as e:
            return {"error": str(e), "hint": "export X_BEARER_TOKEN=..."}
        except Exception as e:
            return {"error": f"X API 调用失败: {e}"}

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