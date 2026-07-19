# UBA (Ultimate Browser Agent) 项目背景包

> **目的**:本背景包让你发给 ChatGPT,让它基于你已有的全部成果,规划"最强浏览器自动化工具 + Claude 直接读整个页面"的完整实现路径。
>
> **使用方法**:复制本文件 + 下面 4 个附件 → 发给 ChatGPT,说 "帮我基于这些已有成果,规划 UBA 项目的完整实现,重点是 Claude 如何'直接读整个页面'"。

---

## 1. 你的终极目标(发给 ChatGPT 时优先说)

```
我要做一个开源的浏览器自动化工具(UBA,Ultimate Browser Agent),
目标:Claude Agent 能通过 MCP 直接读取浏览器整个页面,
并直接告诉 Claude 怎么操作,而 Claude 不需要知道 selector/CSS。

我希望它"世界最强",开源到 GitHub。
```

## 2. 当前已有成果(代码层)

### 2.1 本机已装的工具栈(零成本可复用)
- ✅ **Playwright 1.61**(底层浏览器自动化)
- ✅ **Patchright**(Playwright fork,修补 12+ 反检测点,**默认使用**)
- ✅ **CloakBrowser 0.4.11**(stealth Chromium 146,本机 `C:\Users\zk\.cloakbrowser\`)
- ✅ **browser-act 0.1.30**(商业产品,本机 MCP skill,有 captcha solve)
- ✅ **browser-use / browser-act-skill-forge / mcp-build**(Claude skill)
- ✅ **firecrawl-local MCP**(已用 cloakbrowser 当 Playwright 后端)
- ✅ **cookie-bypass MCP**(Chrome 真实 cookie 解密)
- ✅ **frida-tools 14.10.4 + frida-server 17.16.1**(真机 hook)
- ✅ **uv / hatchling / GitHub Actions / pyenv**

### 2.2 已写的代码文件(项目根:`D:\0000_agent\uba\`)

```
uba/
├── pyproject.toml                    # uv 管理,Python 3.11+,MIT,fastmcp/patchright/litellm/structlog 依赖
├── README.md / README_EN.md          # (待写)
├── LICENSE (MIT)
├── CHANGELOG.md
├── .github/workflows/{ci,release,benchmark}.yml  # (待写)
├── uba/
│   ├── __init__.py                   # __version__ = "0.1.0"
│   ├── server.py                     # (待写)FastMCP 入口,stdio + streamable-HTTP 双协议
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py                 # ✅ 已写,Pydantic Settings,env UBA_* + .env
│   │   ├── browser.py                # ✅ 已写,BrowserPool 多 session 管理,Patchright 封装
│   │   └── stealth.py                # ✅ 已写,反检测 launch args + UA 轮换
│   ├── agent/                        # (待写)LLM 决策层,从 browser-use fork 移植
│   ├── tools/                        # (待写)8 个 MCP 工具(navigate/snapshot/click/type/extract/screenshot/session/goal)
│   ├── recovery/                     # (待写)智能错误恢复(captcha/ratelimit/retry)
│   ├── integrations/                 # (待写)mediacrawl_cookies.py / mobile.py / i18n.py
│   └── tests/{unit,e2e,benchmark}/
├── examples/{hello_world.py, login_xiaohongshu.py, crawl_zhihu.py}
└── docs/{architecture.md, mcp_tools.md, benchmark.md, zh-CN/}
```

**关键文件直接给 ChatGPT 看**:
- `D:\0000_agent\uba\pyproject.toml`
- `D:\0000_agent\uba\uba\__init__.py`
- `D:\0000_agent\uba\uba\core\config.py`
- `D:\0000_agent\uba\uba\core\browser.py`
- `D:\0000_agent\uba\uba\core\stealth.py`

### 2.3 同会话内已有但跨项目可复用的能力
- **mediacrawl 仓库**(`D:\0000_agent\mediacrawl`,7 平台登录态已配齐)
  - xhs / dy / ks / bili / wb / tieba / zhihu 的 `cdp_*_user_data_dir`(Stealth Chromium 真实登录态)
  - 多账号调度器(`tools/multi_account.py`)
  - 断点续爬(`tools/checkpoint.py`)
  - 跨格式去重(`tools/dedupe.py`)
  - 签名服务接口(`tools/signature_service.py`)
- **intelligence-gather skill**(`C:\Users\zk\.claude\skills\intelligence-gather\`)
  - 已包装的套利工具(41 类目扫描)
  - 闲鱼纯 Python sign(`tools/xianyu_crawler.py`)
- **cloakbrowser / firecrawl-local MCP 整合模式**(已验证)

## 3. 关键 Deep-Research 报告结论摘要

### 3.1 GitHub Top 浏览器 Agent 项目(2026-07)
| 项目 | Stars | MCP | 反检测 | 推荐度 |
|---|---|---|---|---|
| **browser-use** | ~70k | 内置 | 弱(需叠加) | ★★★★★(fork 选这个) |
| Stagehand | ~18k | 部分 | 弱 | ★★★ |
| Skyvern | ~13.6k | 部分 | 中 | ★★★(企业 RPA) |
| microsoft/playwright-mcp | ~5.4k | **原生** | 无 | ★★★(参考 a11y 实现) |
| LaVague | ~2.6k | 无 | 无 | ✗ 社区转冷 |

**结论**:**fork browser-use**(70k 社区最大,Python,已内置 MCP server)。

### 3.2 反检测工具(2026 现状)
| 工具 | 维护 | 反检测 |
|---|---|---|
| Playwright | Microsoft,月发版 | 原生弱 |
| **Patchright** | 活跃 | **强**(修补 12+ 检测点,**默认使用**) |
| Camoufox (Firefox) | 活跃 | 强(指纹随机化) |
| CloakBrowser | 较新 | 强(C++ 编译期 patch) |
| nodriver | 活跃 | 强(CDP 直连) |

**Turnstile v2**(2025 H2):Playwright/Puppeteer 默认全挂;Patchright / Camoufox / nodriver 仍可过。
**DataDome**:Selenium 100% 挂;需 CDP + 真人鼠标。
**PerimeterX HUMAN**:ML 行为模型,所有无头高识别率;需真人 IP + 指纹库 + 鼠标模拟三件套。

### 3.3 LLM × 浏览器最强组合(2026)
- **第一梯队**:Claude Sonnet 4.5 / Opus 4.5 + browser-use(视觉推理 + 工具调用最稳)
- **第二梯队**:Gemini 3 Pro + Playwright MCP(100 万 context,长任务最便宜)
- **GPT-5.x**:OSWorld 78.7% / Terminal-Bench 82.7%,但 browser-use 实测弱于 Claude
- **开源 VLM**:Qwen2.5-VL-72B / InternVL3-78B 追到 Claude 3.5 水平

**建议**:默认 `Claude Sonnet 4.5 + browser-use`,长任务切 Gemini,离线用 Qwen2.5-VL。

### 3.4 "Claude 直接知道整个页面"—— 2026 主流路径(关键研究)

**三种路径对比**:

| 路径 | 实现复杂度 | Token | LLM 友好度 | 精度 |
|---|---|---|---|---|
| 截图 + VLM(visual) | 低 | 1图 ~1.5-3.5K tokens | 高 | 视觉准,文字/位置易错 |
| **a11y snapshot + ref**(Playwright MCP) | 中 | **<1K token/页** | 极高 | 元素引用零误,缺视觉 |
| DOM 序列化(整 HTML) | 低-中 | 极昂贵(10K-100K+) | 中 | 全字段,噪声大 |

**2026 最佳实践**:**a11y snapshot(ref) 为主,截图兜底**
- 小页面(<2K token 树):a11y tree + ref,不用截图
- 中页面:tree + 1 张 512×384 截图
- 大页面/canvas/SVG:缩略图 + a11y snapshot + 元素 hash diff(只送变化)

**Anthropic Computer Use 2026 最新**:纯截图 + 鼠标键盘(无 a11y 输入,beta header `computer-use-2025-11-24`)
**OpenAI Operator / CUA**:a11y + 截图双轨(默认按 ref 操作,缺信息才退视觉坐标)
**browser-use v0.x**:三通道(视觉 + DOM 结构化 clickable elements + 自定义 system prompt)
**Amazon AgentOccam(2024)**:在 Mind2Web/MiniWoB++ 上证明 "过滤后 AX tree >> raw HTML"
**WebVoyager**:15 个真实站平均 59.1% 成功率(GPT-4V);自动评估与人类 85.3% 一致

**核心代码模式**:
```ts
const snapshot = await page.accessibility.snapshot()
// 返回结构化树,带 [ref=eN] 标签
// [ref=e12] button "立即登录"
// [ref=e15] textbox "手机号" [required]
// LLM 看到 → 决策 → click(ref=e12) → 服务端查 ref 找到元素 → 执行
```

**这是 Playwright MCP 的官方实现**(`browser_snapshot` + `browser_click(ref=eN)`),我要做的是 Python 版本 + Patchright 反检测 + mediacrawl cookie 复用。

## 4. 4 周 MVP 路线图(已有 plan)

### Week 1 — 骨架 + a11y 核心
- D1-2: ✅ 项目骨架、pyproject.toml、core/{config,browser,stealth}.py 已写
- D3-4: server.py + 5 个核心工具(navigate/snapshot/click/type/screenshot)
- D5-7: Claude Code 端到端调通 + Patchright 验证反检测

### Week 2 — LLM 决策层 + 高级工具
- D1-2: 从 browser-use fork 移植 Planner/Executor
- D3: 多 LLM 适配(litellm)
- D4-5: extract/session/cookies 工具
- D6-7: browse_with_goal 端到端

### Week 3 — 反检测 + 智能恢复 + 中文场景
- D1-2: stealth 增强(webdriver 抹除/UA 轮换)
- D3-4: retry/ratelimit 自动恢复
- D5: captcha 模块(2captcha/browser-act 兜底)
- D6: mediacrawl_cookies 集成(复用 7 平台登录态)
- D7: Turnstile v2 行为模拟器

### Week 4 — 文档 + Release + Benchmark
- D1-3: README 中英 + docs/ + 演示 GIF
- D4-5: benchmark(WebVoyager 50 题 + 7 中文平台 70 任务)
- D6: GitHub Actions CI
- D7: 发 v0.1.0 到 PyPI + GitHub Release

## 5. 5 个关键决策点(请 ChatGPT 帮你拍板)

把这些问题发给 ChatGPT,让它帮你权衡:

### Q1. a11y tree vs 截图 vs 混合 —— 选哪种作为 UBA 默认?

- **A) a11y tree + ref 为主**(Playwright MCP 风格)
  - 优:token 省(<1K/页)、精确、LLM 友好
  - 缺:canvas/SVG 视觉信息缺失
- **B) 截图为主**(Anthropic Computer Use 风格)
  - 优:Claude 直接看图,任何元素都能识别
  - 缺:token 多(1.5-3.5K/图)、位置精度差
- **C) 混合**(a11y 为主 + 截图兜底)  ← **我的建议**

### Q2. fork 选型 —— 该 fork browser-use 还是 playwright-mcp?

- **A) fork browser-use**(70k★,已内置 MCP,Python + Playwright)
  - 优:生态最大、社区活跃、LLM 决策成熟
  - 缺:抽象重,MCP 不是核心
- **B) fork playwright-mcp**(5.4k★,MCP 原生,TypeScript)
  - 优:MCP 干净、a11y snapshot 实现权威
  - 缺:Python 改造工作量大,无 LLM 层
- **C) 二者结合:借鉴 playwright-mcp 的 a11y 实现,fork browser-use 做骨架**

### Q3. 中文 7 平台的差异化策略

- **A) mediacrawl cookie 库复用**(你已经配齐 7 平台登录态)
- **B) cookie-bypass MCP 集成**(Chrome 真实 cookie 解密)
- **C) 都做**

### Q4. GitHub 仓库名 + 包名

- 我建议:**uba-agent**(GitHub: `uba-agent/uba`,PyPI: `uba-agent`)。
- 你可以改。

### Q5. UBA v0.1.0 的"最少必须工具集"是哪些?

我列了 8 个:
- browse_navigate / browse_snapshot / browse_click / browse_type / browse_screenshot / browse_sessions / browse_solve_captcha / browse_with_goal

**请 ChatGPT 评估这个清单是否合理**,哪些可以砍,哪些必须加。

## 6. 验证 / 端到端

每周末验收:
- W1: `uv run python -m uba.server`,Claude Code 调 `browse_navigate example.com` 截图
- W2: 给一个 goal "登录知乎抓热榜前 10",LLM 自动跑通
- W3: xhs/zhihu/wb 上跑 10 条任务,成功率 ≥ 80%
- W4: 7 中文平台 benchmark 上 ≥ browser-use 20% 成功率提升

## 7. GitHub 安全操作指南(基于 deep-research 2026-07-18 验证)

### ⚠️ 你之前贴的 PAT 已经在对话历史里,**视为已泄漏**(具体值用 "ghp_..." 占位,GitHub push protection 拒收)

### 步骤 1:撤销旧 PAT
- 浏览器打开 https://github.com/settings/tokens
- 找到旧 token → Delete

### 步骤 2:申请新 PAT(**用 Fine-grained,更安全**)
```
Settings → Developer settings → Personal access tokens → Fine-grained tokens
→ Generate new token

Note: uba-agent-local-dev
Expiration: 30 days (定期换)
Repository access: Only select repositories → 选你要推的仓库(暂未建)
Permissions:
  ✓ Contents: read and write  (推送代码 + 创建 Release)
  ✓ Metadata: read-only       (自动)
  ✗ 不要 admin:org / delete_repo / workflow(除非以后用 GitHub Actions)
```

### 步骤 3:安全配置本机 gh(**token 不出现在对话/历史/屏幕**)

```bash
# read -s 隐藏输入,屏幕看不到 token
read -rsp 'New PAT: ' PAT; printf '\n'
printf '%s' "$PAT" | gh auth login --hostname github.com --with-token
unset PAT  # 用完从内存清掉
gh auth status  # 验证
```

### 步骤 4:创建 GitHub 仓库
```bash
gh repo create uba-agent/uba --public --description "Ultimate Browser Agent — Open-source MCP-first browser agent"
cd D:/0000_agent/uba
git init && git add . && git commit -m "v0.1.0: scaffold + Week 1 hello world"
git remote add origin https://github.com/uba-agent/uba.git
git push -u origin main
```

### 替代方案(可选)
- **SSH key**(push 用,加口令更安全)
- **GitHub App**(长期自动化,令牌短期)
- **Fine-grained PAT 比 classic 更安全**(已选)

---

## 8. 给 ChatGPT 的关键提问

```
基于以上背景,请帮我:

1. 评估 4 周 MVP 路线图是否合理,有无需要砍/加/换序的地方
2. 帮我把 5 个决策点的答案给出来(每个 200 字内,带权衡)
3. 设计 a11y snapshot + ref 的精确输出格式(JSON Schema)
4. 设计 browse_with_goal 工具的 system prompt(让 Claude 知道何时用 snapshot/click/type)
5. 给出 benchmark 设计:WebVoyager 50 题怎么挑?7 中文平台任务集怎么出?
6. README 中英双语怎么写才能"世界最强"既视感?
7. 4 周排期哪一周风险最大?怎么 mitigation?
```

---

**字数**:约 2800 字。
**配套附件(发 ChatGPT 时一并附)**:
1. `D:\0000_agent\uba\pyproject.toml`
2. `D:\0000_agent\uba\uba\__init__.py`
3. `D:\0000_agent\uba\uba\core\config.py`
4. `D:\0000_agent\uba\uba\core\browser.py`
5. `D:\0000_agent\uba\uba\core\stealth.py`

把这 5 个文件 + 本文档一次性发给 ChatGPT,它就有完整上下文。