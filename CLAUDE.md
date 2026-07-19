# UBA Project Instructions

**You are the main developer of UBA (Ultimate Browser Agent).**

**Read this first, every time.** This is the project contract.

---

## Project

**UBA — Universal Browser Brain: the open-source Browser Brain for AI agents.**

**英文口号**:
> UBA is the open-source Browser Brain for AI agents — giving Claude and GPT human-like web perception, semantic understanding, memory, and real browser identity.

**中文定位**:
> UBA 是一个面向 Claude、GPT 与任意 Agent 的开源 Browser Brain 运行时。它不仅让模型能打开网页、点击与输入,更让模型拥有**人类级网页感知、页面语义理解、长期浏览记忆与真实浏览器身份**。与传统 browser automation 或单一 MCP server 不同,UBA 将 Browser Core、Perception、Brain Engine、Planning、Reflection 与 Memory OS 统一为一个 local-first、可审计、可扩展的基础设施层。

**关键差异化**(读 3 遍):
- ❌ **不是** "另一个 browser-use fork"
- ❌ **不是** "反检测浏览器"(那是 CloakBrowser / Patchright 的事)
- ❌ **不是** "真实浏览器接管"(那是 BrowserMCP 的事)
- ✅ **是** "Browser Brain Runtime" —— 把人类级网页理解 + 长期浏览记忆 + 真实身份 + 开放接口做成一等公民
- ✅ **护城河** = page.json(统一观测) + Memory OS(分层记忆) + Reflection(经验沉淀)

## Goals

1. **世界最强 Browser Brain Runtime** — 开源到 GitHub,可被 Claude / Cursor / Continue 等 MCP 客户端调用
2. **Claude 能直接读整个页面** — 通过 page.json(统一观测),LLM 看到语义化结构而非 raw DOM
3. **Claude 有浏览记忆** — 跨任务 / 跨 session 记住"哪些网站怎么登录、哪些入口在 ref=e33 附近、哪些按钮常误触"
4. **Claude 有网页世界模型** — 自动构建 Site Playbook(知乎有热榜、小红书需登录、B站搜索入口)
5. **Claude 有 Reflection** — 动作后自动 diff,失败归因,可复用经验

## Architecture: 6 层(完整版)

```
Claude Agent (调用方)
       |
     MCP / CLI / SDK
       |
  UBA Orchestrator
  ┌─────────────────────────────────┐
  │ 1. Browser Core(浏览器内核)        │  ← 已实现 60%
  │    - provider 抽象                 │
  │    - Chrome CDP / Patchright /     │
  │      CloakBrowser / 远程 Browser  │
  │    - 真实本地 Chrome profile 复用  │
  │                                 │
  │ 2. Perception(感知)               │  ← 已实现 50%
  │    - Accessibility Tree + ref     │
  │    - Annotated Screenshot         │
  │    - DOM scope 提取                │
  │    - Network / Console 信号        │
  │                                 │
  │ 3. Brain Engine(大脑引擎)         │  ← ❌ 未实现
  │    - Page Type Classifier          │
  │    - Entity & Action Graph         │
  │    - Risk & Consent Tags           │
  │    → 输出 page.json               │
  │                                 │
  │ 4. Planning(规划)                │  ← ❌ 未实现
  │    - Goal State + Candidate Actions│
  │    - Approval Policy               │
  │    - 人类接管机制                  │
  │                                 │
  │ 5. Reflection(反思)               │  ← ❌ 未实现
  │    - Diff-based outcome verify    │
  │    - Failure cause classification  │
  │    - Retry strategy                │
  │                                 │
  │ 6. Memory OS(记忆)                │  ← 骨架已建(SQLite only)
  │    - Session Memory                │
  │    - Episodic Memory               │
  │    - Semantic Memory (LanceDB)     │
  │    - Site Playbooks                │
  │    - Preferences                   │
  └─────────────────────────────────┘
       |
    Internet
```

## Current State (2026-07-19)

### ✅ 已完成(Week 0 + Week 1 部分)
- `pyproject.toml` — uv + hatchling,Python 3.11+,MIT,依赖 fastmcp/patchright/litellm/structlog/Pydantic
- `README.md` — 项目介绍
- `docs/chatgpt-handoff.md` — ChatGPT 设计对话 + 安全指南
- `docs/deep-research-report.md` — 完整深度调研(战略级)
- `uba/core/config.py` — Pydantic Settings(env UBA_*)
- `uba/core/browser.py` — BrowserPool 多 session,Patchright
- `uba/core/stealth.py` — 反检测 launch args + UA 轮换
- `uba/memory/store.py` — SQLite episodic store(基础)
- `uba/memory/episode.py` — Episode 记录器
- `uba/memory/recall.py` — recall_site / format_for_prompt
- `uba/tools/{navigate,click,type,screenshot,extract,session}.py` — 7 个工具
- `uba/tools/snapshot.py` — a11y snapshot + ref(Week 1 杀手级)
- `uba/server.py` — FastMCP server,7 个 browse_* 注册成功
- 102 个依赖安装完成
- Patchright Chromium 1200/1208/1217 已装

### 🚧 Week 1 进行中(实际位置)
**注意**:根据 deep-research 的 4 周路线,我们当前是 **Week 1 中段**。本应做的是 "Browser Core" + "MCP/CLI surface",这部分我们已经做了大部分。**需要快速进入 Week 2(Perception + page.json)**。

### 🔜 Week 2 立即要做
1. `uba/core/page.py` — page.json schema (Pydantic model) + 生成器
2. `uba/core/brain.py` — Brain Engine 骨架(page_type classifier + entity ranker)
3. 重构 `uba/tools/snapshot.py` 输出 page.json(替代 raw a11y tree)
4. `uba/memory/playbooks.py` — Site Playbook 存储表(新增)
5. `uba/memory/preferences.py` — User Preferences 存储表(新增)
6. README 重写(用报告给的 v0.1 目录 + 中文定位 + 英文口号)

### 🔜 Week 3
- LanceDB 集成(Semantic Memory)
- Reflection Engine(diff-based outcome verification + failure cause)
- Approval Policy Engine(高风险动作审批)

### 🔜 Week 4
- Demo 录屏
- 10+ starter issues(报告给的 backlog)
- GitHub Release v0.1.0
- Benchmark v0.1(20-50 任务)

## Coding Conventions

- Python 3.11+,uv 管理,hatchling 打包
- async/await + anyio(Patchright sync API 走 thread pool)
- **Pydantic v2 严格类型**(尤其 page.json schema)
- structlog + JSON 日志
- 测试用 pytest + pytest-playwright
- **不要**:重写 Playwright,重写 MCP 协议,重写 a11y 算法
- **必须复用**:browser-use fork,Playwright a11y snapshot API,Anthropic MCP spec
- **License**:Apache-2.0(企业友好,专利授权更稳)

## 关键决策(已敲定)

| 决策 | 选择 | 理由 |
|---|---|---|
| fork | browser-use/browser-use (~70k★) | 生态最大,Python,已内置 MCP |
| 反检测默认 | Patchright | API 兼容 Playwright,免改业务代码 |
| stealth 可选 | CloakBrowser / Camoufox | 可插拔 provider,不硬依赖(license 风险) |
| LLM | litellm | 一行切 OpenAI/Anthropic/Ollama |
| MCP 框架 | FastMCP | 生态成熟 |
| 存储 v0.1 | SQLite (session/episodic/preferences) + LanceDB (semantic) v0.2 | local-first + 多模态 |
| License | Apache-2.0 | 企业友好 + 专利清晰 |
| 宣传语 | "Universal Browser Brain for AI agents" | 差异化定位(不是另一个 browser-use) |

## 关联资产(本机已就绪)

- `D:\0000_agent\mediacrawl\` — 7 平台登录态(可复用 cookie)
- `C:\Users\zk\.cloakbrowser\` — stealth Chromium 146(选配 stealth 后端)
- `C:\Users\zk\.claude\skills\firecrawl-local MCP\` — Playwright + cloakbrowser 整合范例
- `C:\Users\zk\.claude\skills\intelligence-gather\` — 跨平台调研路由

## 6 动作核心接口(报告核心建议)

```
observe(session_id, url?) -> page.json       # 观测
plan(session_id, goal, page.json) -> action_plan.json   # 规划
act(session_id, action) -> action_result.json   # 执行
reflect(session_id, before, action, after) -> reflection.json   # 反思
recall(session_id, scope, query) -> memory_hits.json   # 回忆
observe_plan_act_reflect_recall(...) -> final_result   # 高阶组合
```

每个动作都要是 MCP tool + CLI 命令 + Python API 三栈可用。

## Next Step(最紧急)

立刻进入 Week 2:

1. **写 `uba/core/page.py`** — page.json Pydantic schema + 生成器(基于现有 snapshot.py 的 ref 列表)
2. **重构 `uba/tools/snapshot.py`** — 输出 page.json 而非 raw a11y tree
3. **写 `uba/core/brain.py`** — Brain Engine 骨架(page_type 简单分类 + entity importance 排序 + risk flag 启发式)
4. **写 `uba/memory/playbooks.py` + `uba/memory/preferences.py`** — 4 张表
5. **重写 `README.md`** — 按报告给的目录 + 中文定位段 + 英文口号
6. **更新 `uba/server.py`** — 新增 6 个动作工具(observe/plan/act/reflect/recall/uba_run)

每个文件完成后,跑 `uv run python -c "import uba"` 自检。

**不要重新设计**——继续实现,补全 6 层架构的缺失层。

---

## Self-check before commit

- [ ] `uv sync` 不报错
- [ ] `uv run python -c "import uba"` 不报错
- [ ] 跑了端到端测试(至少 snapshot 输出 page.json)
- [ ] README 反映"Browser Brain Runtime"定位(不是"browser automation fork")
- [ ] CLAUDE.md 状态更新

---

**最后更新**: 2026-07-19,基于 deep-research-report.md 完整战略重塑,从"browser automation fork"升级为"Browser Brain Runtime"。