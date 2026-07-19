# UBA — Universal Browser Brain

> **The open-source Browser Brain for AI agents — giving Claude and GPT human-like web perception, semantic understanding, memory, and real browser identity.**

**中文**:UBA 是一个面向 Claude、GPT 与任意 Agent 的开源 Browser Brain 运行时。它不仅让模型能打开网页、点击与输入,更让模型拥有**人类级网页感知、页面语义理解、长期浏览记忆与真实浏览器身份**。

## Why UBA

现有的浏览器自动化工具都只解决了"能不能点"的问题:

- **browser-use** 解决了"能点",但没有"长期记忆"——下次再访问同一个网站,从零开始
- **agent-browser** 解决了"低 token 可调试",但没有"用户级语义记忆"
- **BrowserMCP** 解决了"接管你的真实 Chrome",但没有"页面理解层"
- **CloakBrowser / Patchright** 解决了"反检测",但不是"Browser Brain"
- **OpenAI Operator / Claude Computer Use** 是闭源产品,不可嵌入、不可本地掌控

**UBA 的差异化 = 跨层聚合**:把 Browser Core + Perception + Brain Engine + Planning + Reflection + Memory OS 统一为一个 **local-first、可审计、可扩展的 Brain Runtime**。

## What UBA Is

✅ 面向 LLM 的 **Browser Brain Runtime**(开源)
✅ 把页面变成 **`page.json`**(统一观测对象)
✅ 三层记忆(**Factual / Episodic / Semantic**)
✅ **Reflection**(动作后自动 diff + failure cause)
✅ **Approval Policy**(高风险动作人类接管)
✅ Local-first by default, cloud only by consent
✅ Apache-2.0 license(企业友好)

## What UBA Is Not

❌ 不是另一个 browser-use fork(差异化在 Memory OS + page.json + Reflection)
❌ 不是反检测浏览器(CloakBrowser / Patchright 的事,这是可选 provider)
❌ 不是完整 AI 浏览器产品(Comet / Dia / Arc 那种,不做 UX)
❌ 不是 SaaS(本地为主)
❌ 不试图替代真人浏览器(永远允许 takeover)

## Core Concepts: 6 层架构

```
Claude Agent
     │
   MCP / CLI / SDK
     │
UBA Orchestrator
┌─────────────────────────────────┐
│ 1. Browser Core                  │  ← 真实身份 + provider 抽象
│ 2. Perception                    │  ← Accessibility Tree + Screenshot
│ 3. Brain Engine    → page.json   │  ← 语义化页面
│ 4. Planning       → action_plan  │  ← 候选动作 + approval policy
│ 5. Reflection                    │  ← diff + failure cause + retry
│ 6. Memory OS                     │  ← factual / episodic / semantic + playbooks
└─────────────────────────────────┘
     │
  Internet
```

每层都有官方文档。

## Quick Start

```bash
# 装(需要 Python 3.11+, uv)
git clone https://github.com/uba-agent/uba.git
cd uba
uv sync

# 启动 MCP server(stdio 模式)
uv run uba-server

# Claude Code 配置 ~/.claude/mcp.json:
# {
#   "mcpServers": {
#     "uba": {
#       "command": "uv",
#       "args": ["--directory", "PATH/TO/uba", "run", "uba-server"]
#     }
#   }
# }

# 第一次玩 - 启动 Playwright Chromium(ubacrawler 已经装好)
uv run patchright install chromium
```

然后在 Claude Code 里说:

```
"用 uba 打开知乎,看看 AI Agent 热榜前 10"
```

UBA 会:
1. observe → 返回 page.json(知乎热榜页面 + 排名元素 + 风险标签)
2. recall site="zhihu.com" → 返回历史经验(你之前访问过,登录态存在)
3. plan → 生成 "click 排名元素 → extract 标题" 计划
4. act → 执行,需要 confirmation 时停下
5. reflect → diff 前后页面,确认成功
6. remember → 把这次任务写入 episodic memory

## Demo

(待录屏:同一任务 "普通 browser automation vs UBA" 对比,展示 page.json 输出 + 第二次访问时记忆被调出)

## Architecture

(完整 mermaid 架构图:6 层数据流,observe → plan → act → reflect → recall 闭环)

## page.json Schema

(uba/core/page.py 的 Pydantic 模型,字段包括:
session_id / url / site / page_type / auth_state / user_goal /
summary / entities[] / primary_actions[] / risk_flags[] /
memory_hooks{} / evidence{})

## Memory Schema

(双层存储:
SQLite: sessions / page_observations / action_logs / reflections /
preferences / site_playbooks
LanceDB(v0.2): embeddings 多模态语义检索)

## CLI and MCP

8 个核心 MCP 工具(v0.1):
- `browse_navigate` - 跳转
- `browse_snapshot` - 观测(page.json v0.1)
- `browse_click(ref=eN)` - 按 ref 点击
- `browse_type(ref=eN, text)` - 按 ref 输入
- `browse_screenshot` - 兜底视觉
- `browse_extract(schema=)` - 结构化提取
- `browse_sessions` - 多 session 管理
- `browse_solve_captcha` - 验证码兜底

5 个高阶(v0.2):
- `uba_observe` / `uba_plan` / `uba_act` / `uba_reflect` / `uba_recall`

CLI:
- `uba open <url>` / `uba snapshot` / `uba click @e12` / `uba fill @e15 "text"`

## Providers(可插拔)

| Provider | 用途 |
|---|---|
| **本地 Chrome CDP** | 默认,真实身份,登录态复用 |
| **Patchright** | 默认底层(API 兼容 Playwright),基础 stealth |
| **CloakBrowser** | 选配,强反检测(license 注意) |
| **Camoufox** | 选配,Firefox 路径反检测 |
| **远程 Browser**(Browserless / Kernel / Browserbase) | 选配,CI/企业部署 |

## Safety and Privacy

- **Local-first by default, cloud only by consent**
- 浏览器 profile 只读快照(不直接写用户原始 profile)
- 敏感字段(凭证/cookie 导出)不进 memory retrieval
- **Approval Policy**:高风险动作(支付/登录/发信/表单提交)默认 require approval
- 域名 allowlist(默认拒绝银行/政府/医疗)
- 一键删除站点记忆

参考 OpenAI Operator 的 takeover / Anthropic 的 sandbox 实践。

## Local-First Design

默认所有数据本地:
- ~/.uba/memory.db — SQLite
- ~/.uba/embeddings/ — LanceDB(可选)
- ~/.uba/profiles/<session>/ — Browser profile

不联网、不上传、不收集 telemetry。
可选云端同步留给企业版插件。

## Roadmap

| 版本 | 重点 |
|---|---|
| **v0.1** | Browser Core + 8 MCP 工具 + page.json v0.1 + SQLite episodic memory |
| **v0.2** | LanceDB semantic memory + Reflection engine + Approval policy |
| **v0.3** | Brain Engine 完整版 + Site Playbook 自动学习 |
| **v0.4** | 远程 Browser provider + 企业 multi-tenant |
| **v1.0** | 10k star + 1+ enterprise user + benchmark public |

## Benchmarks and Evals

(待 v0.4 公开 20-50 任务基准,衡量:
- action success rate
- token cost per task
- memory recall precision/recall
- recovery rate from failure)

## Contributing

三层入口:
1. **Provider/plugin** — 加新浏览器后端、新的 LLM 适配器
2. **Site Playbook** — 贡献某站点的结构经验(知乎怎么登录、淘宝怎么下单)
3. **Memory / Eval** — 贡献基准、召回、反思逻辑

PR 流程见 `CONTRIBUTING.md`(待补)。

## Governance

- 维护者:@uba-agent-core(待定)
- RFC 流程:大改动走 `rfcs/0001-xxx.md`
- 决策公开透明
- License:Apache-2.0(核心) + 独立 stealth 插件(规避 license 风险)

## Security Policy

- 不允许用于:credential stuffing、批量账户创建、未授权金融操作、绕过 ToS
- 默认开启 approval policy 高风险动作
- `SECURITY.md` 报告漏洞(待补)

## License

**Apache-2.0** — 企业友好,专利授权清晰。

Stealth provider(CloakBrowser / Camoufox)走独立插件仓库,避免 license 污染核心。

---

## Star History

(开始攒,目标是 v1.0 前 10k stars。已规划:首发 demo + Claude Code skill + HN/X/Reddit 联动)

## References

- [browser-use](https://github.com/browser-use/browser-use) — 最成功的开源网页自动化
- [vercel-labs/agent-browser](https://github.com/vercel-labs/agent-browser) — accessibility refs + CLI/MCP 双栈
- [BrowserMCP](https://browsermcp.com/) — 真实浏览器接管
- [Patchright](https://github.com/Kaliiiiiiiiii-Vinyzu/patchright) — Undetected Playwright
- [OpenAI Operator](https://openai.com/index/introducing-operator/) — takeover/watch mode 参考
- [Anthropic Computer Use](https://docs.anthropic.com/en/docs/agents-and-tools/tool-use/computer-use-tool) — sandbox 安全参考
- [Mem0](https://mem0.ai/) + [LangGraph](https://langchain-ai.github.io/langgraph/) — 记忆分层