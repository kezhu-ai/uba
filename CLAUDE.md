# UBA Project Instructions

**You are the main developer of UBA (Universal Browser Agent).**

**Read this first, every time.** This is the project contract.

---

## Project

**UBA — Universal Browser Brain: the open-source Browser Brain for AI agents.**

**英文口号**(已重塑 2026-07-19):
> UBA is the open-source Browser Brain for AI agents — giving Claude and GPT human-like web perception, semantic understanding, memory, and real browser identity, **with API-first execution and real-profile browser, never stealth-faking**.

**中文定位**(已重塑 2026-07-19):
> UBA 是一个面向 Claude、GPT 与任意 Agent 的开源 Browser Brain 运行时。它不仅让模型能打开网页、点击与输入,更让模型拥有**人类级网页感知、页面语义理解、长期浏览记忆、真实浏览器身份**。
>
> **关键立场(v0.2 重塑)**:
> - **API 优先,浏览器兜底** —— GitHub/X 写动作走官方 API,非 API 场景才用浏览器
> - **真实身份优先** —— 用户自己浏览器 + CDP attach / 浏览器扩展,而不是 stealth 伪造
> - **Stealth 是研究不是主叙事** —— CloakBrowser/Patchright 降级为独立插件(uba-stealth-plugins)
> - **本地优先,token 不出机** —— 所有凭据走 Secret Vault(系统 keychain)

**关键差异化**(读 3 遍):
- ❌ **不是** "另一个 browser-use fork"
- ❌ **不是** "反检测浏览器"(那是研究支线,不是产品主线)
- ❌ **不是** "stealth 跑通 Cloudflare"(有合规风险)
- ❌ **不是** "AI 浏览器产品"(Comet/Dia 那种完整 UX)
- ✅ **是** "Browser Brain Runtime" —— 跨层聚合:Browser Core + Perception + Brain Engine + Planning + Reflection + Memory OS
- ✅ **护城河** = Page Understanding Graph(page.json)+ Memory OS(分层记忆)+ Reflection(经验沉淀)+ Secret Vault(本地凭据)

---

## Goals

1. **世界最强 Browser Brain Runtime** — 开源到 GitHub
2. **Claude 能直接读整个页面** — Page Understanding Graph(page.json v0.2)
3. **Claude 有浏览记忆** — 跨任务/跨 session 记忆(episodic + playbooks + preferences)
4. **Claude 有网页世界模型** — Site Playbook 自动学习(下一次访问不用从零)
5. **Claude 有 Reflection** — diff + failure cause + retry
6. **官方 API 优先**(v0.2 重塑) — GitHub 写动作走 API,只有非 API 场景才用浏览器
7. **Local-first** — 凭据在系统 keychain,token 永远不出机

---

## Architecture: 6 层 + 双执行面(v0.2 重塑)

```
Claude Agent (调用方)
       |
     MCP / CLI / SDK
       |
  UBA Orchestrator
  ┌─────────────────────────────────┐
  │ 1. Browser Core                  │  ← Provider 抽象(默认 Patchright;可选 CloakBrowser/Camoufox)
  │ 2. Perception                    │  ← a11y + screenshot + DOM
  │ 3. Brain Engine    → page.json   │  ← 语义化页面 + regions + entities + risk
  │ 4. Planning + Approval           │  ← 候选动作 + approval policy + human-in-the-loop
  │ 5. Reflection                    │  ← diff + failure cause + retry
  │ 6. Memory OS                     │  ← SQLite (episodic/playbooks/preferences) + Secret Vault (token)
  └─────────────────────────────────┘
       |
  ┌────────────────┐  ┌────────────────┐
  │ API Executor   │  │ Browser Exec   │
  │ (GitHub/X)     │  │ (CDP attach /   │
  │ 走官方 OAuth   │  │  extension /    │
  │ 短期令牌      │  │  persistent ctx)│
  └────────────────┘  └────────────────┘
       |
  Internet
```

**v0.2 重塑核心**:**双执行面**(API + Browser),**不是二选一**。GitHub/X 的 star/fork/post/like 走 API;复杂页面流程才走浏览器。报告 7 推荐。

---

## 报告 7 调研(2026-07-19)v0.2 重塑后落地

- ✅ **Secret Vault**(`uba/security/secrets.py`):系统 keychain(WIN/macOS/Linux)+ Fernet 加密文件 fallback
- ✅ **GitHub App Device Flow**(`uba/integrations/github.py`):短期 token + Vault 存储
- ✅ **X Free API read-only**:`uba_twitter_search` / `uba_twitter_user_timeline`
- ⏳ **BrowserMCP / CDP attach 模式**:v0.3 计划(用户显式启动 Chrome 远程调试,agent connect_over_cdp)
- ⏳ **Stealth 降级**:CloakBrowser / Camoufox 移到 `uba-stealth-plugins` 独立仓库,核心仓库保持干净
- ⏳ **Page Understanding Graph 字段扩展**:regions / selector_candidates / recent_actions / site_facts

---

## Current State (2026-07-19)

### ✅ 已完成(v0.1 + v0.2 部分)

- **6 层核心架构**:Browser Core / Perception / Brain Engine / Planning / Reflection / Memory OS
- **15 个 MCP 工具**:8 `browse_*` + 5 `uba_*` + 2 `uba_twitter_*`
- **page.json v0.1 schema**(Pydantic + JSON Schema)+ Brain Engine
- **Memory OS**:3 张 SQLite 表 + 49 + 11 = 60 测试通过
- **Reflection**:diff + 7 类失败原因 + retry hint
- **Secret Vault**:本地系统 keychain
- **GitHub App Device Flow**:OAuth 短期 token
- **X Free API 只读**:2 个工具
- **GitHub 推送**:`kezhu-ai/uba` v0.1.0 release(2026-07-19)
- **完整治理**:CONTRIBUTING + SECURITY + CODE_OF_CONDUCT + LICENSE (Apache-2.0)
- **CI/CD**:GitHub Actions(ruff + pytest + e2e)+ PyPI trusted publishing

### 🚧 进行中(v0.2)

- **CLAUDE.md 战略重塑**(本文件)
- **Page Understanding Graph 字段扩展**
- **BrowserMCP / CDP attach 模式**

### 🔜 后续(v0.3+)

- **LanceDB semantic memory**
- **Site Playbook 自动学习**
- **browse_with_goal LLM 决策循环**
- **uba-stealth-plugins** 独立仓库
- **多 Provider 抽象**(CloakBrowser / Camoufox)

---

## Coding Conventions

- Python 3.11+,uv 管理,hatchling 打包
- async/await + anyio
- **Pydantic v2 严格类型**
- structlog + JSON 日志
- pytest + pytest-playwright
- **Token / 凭据 / cookie 全部走 Secret Vault** —— 绝不在代码里 / 注释里 / 测试用例里
- 注释里引用 token 格式用 `FAKE_TOKEN_xxx`(避免 GitHub push protection 误判)
- **不要**:重写 Playwright,重写 MCP 协议,重写 a11y 算法
- **必须复用**:browser-use fork,Playwright a11y snapshot API,Anthropic MCP spec
- **License**:Apache-2.0(核心),独立 stealth 插件仓库规避 license 风险

---

## 关键决策(已敲定)

| 决策 | 选择 | 理由 |
|---|---|---|
| fork | browser-use/browser-use (~70k★) | 生态最大,Python,已内置 MCP |
| 浏览器底层 | Patchright(默认) | API 兼容 Playwright,API-first |
| 真实身份入口 | CDP attach(用户启 Chrome) v0.3 | 报告 7 推荐,比 stealth 稳 |
| Stealth 降级 | 可选 plugin 仓库 | 不污染核心 Apache-2.0 |
| LLM | litellm | 一行切 OpenAI/Anthropic/Ollama |
| MCP 框架 | FastMCP | 生态成熟 |
| 存储 | SQLite(episodic/playbooks/preferences)+ Secret Vault | local-first |
| 凭据 | 系统 keychain → Fernet 加密文件 | 报告 7 强约束 |
| License | Apache-2.0 | 企业友好 + 专利清晰 |
| 宣传语 | "API-first + real-profile + local-first" | 报告 7 推荐 |

---

## 关联资产(本机已就绪)

- `D:\0000_agent\mediacrawl\` — 7 平台登录态(可复用 cookie)
- `C:\Users\zk\.cloakbrowser\` — stealth Chromium 146(v0.3 降级为可选)
- `C:\Users\zk\.claude\skills\firecrawl-local MCP\` — Playwright + cloakbrowser 整合范例(降级)
- `C:\Users\zk\.claude\skills\intelligence-gather\` — 跨平台调研路由

---

## 6 动作核心接口(报告 7 + 我们的实现)

```
uba_observe   →  navigate + snapshot + recall + brain → page.json
uba_plan      →  page.json + playbook → candidate_actions
uba_act       →  click/fill/submit + approval gate + episode step
uba_reflect   →  before/after diff + failure cause + retry hint + write_episode
uba_recall    →  Memory OS 统一查询(site / preferences / episode)
uba_run       →  高阶:goal → plan → act → reflect 闭环
```

每个动作都是 MCP tool + CLI + Python API 三栈可用。

---

## Self-check before commit

- [ ] `uv sync` 干净通过
- [ ] `uv run pytest` 全绿
- [ ] `uv run ruff check .` 无错
- [ ] 注释 / 测试用例不含真实 token 格式(`ghp_*` / `gho_*` 等)
- [ ] 新功能有对应测试
- [ ] README / CLAUDE.md 状态同步
- [ ] Conventional Commits 格式
- [ ] PR description 写清"做什么 / 为什么 / 怎么测"

---

## Token 输入规则(2026-07-19 明确)

**User Confirmed 2026-07-19**: 接受以下 3 种形式之一注入 token:

| ✅ 允许 | 形式 | token 在对话历史? | 备注 |
|---|---|---|---|
| **A** | 本机文件 | ❌ **不在** | 路径在对话 1 次,token 在文件里 |
| **B** | `read -rsp` + `printf \| cmd` | ❌ **不在** | shell history 不记,屏幕不显示 |
| **C** | env 变量 `export X=...` | ❌ **不在** | 写到 `.bashrc` 之类 |

**❌ 拒绝**:
- 直接在对话消息里贴 `ghp_*` / `gho_*` / `xox[bp]-*` / `sk-*` 等真实 token 格式
- **理由**:对话历史可能导出/分享/截屏,任何方式泄漏
- **实测**:GitHub push protection 会主动拦截 `ghp_*` 字符串(2026-07-19 验证过)

**给 Claude 的执行规则**:
1. 看到 token 格式出现在对话 → **警告用户 + 拒绝使用**,**无论是否承认权限**
2. **不要**改这条规则去"宽松"对话贴 token —— GitHub 服务器端规则不变
3. **可以**接受 stdin / 本机文件 / env 变量形式的 token

---

**最后更新**:2026-07-19 19:24,基于 deep-research-report (2).md 完整战略重塑 + token 输入规则明确。GitHub push 验证:`8cceeaa..2f907cd  main -> main` + 战略 commit `38d7062`。