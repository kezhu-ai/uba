# UBA 在 GitHub 与 X 上执行真实用户级操作的实现研究报告

## 执行摘要

这项能力**不是单一技术问题**，而是“官方 API 能力 + 本地真实身份浏览器接入 + 页面理解/记忆 + 风控/审计 + 合规边界”的组合工程。结论先给出：**GitHub 上的 star、fork、create repo、登录后读写等操作，最稳妥的主路径应当优先走官方 API 与 GitHub App/OAuth；真实浏览器自动化则作为补位层，用于页面类任务、非 API 能力、或需要复用真实会话的场景。X 上的发帖、点赞、转发同样优先走官方 X API 的用户上下文 OAuth；直接在 x.com 网页端做写操作虽然技术上可做，但因为 2FA、可疑登录、验证码、Automation Rules 与平台反滥用策略，**只能做本地、低频、用户明确授权、有人类接管的 fallback**，不适合作为大规模默认主路径。GitHub 的 PAT UI 自动化生成虽然“能点出来”，但官方推荐长期集成使用 GitHub App，且组织可对 PAT 施加审批、生命周期和禁用策略，因此**不应把 PAT 网页自动化当作产品主设计**。citeturn9view4turn9view5turn9view6turn9view9turn12view2turn12view4turn14search2turn32view2turn32view4turn35view0turn41view1

从架构上看，最可落地的 UBA 方案不是“云端无状态 agent + 新开无痕浏览器”，而是**本地优先、真实 profile 优先、官方 API 优先、浏览器自动化兜底、敏感写操作默认 Human-in-the-Loop**。浏览器接入层可分为四条：其一是 **MCP + 真实浏览器扩展**，代表如 BrowserMCP、Nanobrowser，优势是天然复用用户已登录会话；其二是 **Playwright / Chromium CDP attach**，适合连接用户手动启动的 Chromium 浏览器窗口；其三是 **launchPersistentContext 的专用 profile**，适合“专用自动化身份”而非默认日常 profile；其四是 **CloakBrowser / patchright / rebrowser 这种 stealth 或 patched 路线**，更适合研究、质检、反检测实验，不适合默认对外宣称“绕过平台检测”的商业主路线。Playwright 官方甚至明确提示：由于近期 Chrome 策略变化，**自动化默认 Chrome 主用户目录并不受支持**，若坚持这样做，可能导致页面不加载或浏览器退出；因此如果你要“像真人”，最佳实践恰恰不是黑盒 stealth，而是**用户显式打开自己的浏览器实例或专用 profile，由 agent 以 CDP/extension 接入**。citeturn22view1turn25view1turn26view1turn26view2turn37view1turn37view2turn31view0turn30view0

面向目标用户，建议分成四类。**开发者**需要的是 API-first、代码可控、可审计、可重放；**普通用户**需要的是本地扩展/桌面应用、最少配置、尽量不暴露 cookie 与密码；**企业**需要的是组织级 OAuth / GitHub App、审计日志、审批、数据驻留与风控开关；**Agent infra 团队**则需要模块化浏览器内核、记忆系统、动作回放、任务队列和策略控制。对于这四类用户，一个共同原则是：**不要把密码、cookies、2FA 秘钥交给远端云 agent**。本地化执行或至少本地持有身份材料，是这类产品从“能跑 Demo”走向“可长期使用”的关键。Chrome 扩展的 native messaging 与 debugger/CDP 机制，为“浏览器内身份 + 本地宿主策略引擎”的形态提供了官方可用基础；而 GitHub 与 X 官方 API 则为常见写操作提供了更合规、成功率更高、也更容易守住 rate limit 与审计的执行面。citeturn30view0turn31view0turn31view3turn12view5turn9view5turn9view4turn12view8turn9view7

如果你的目标是一个“越强越好、越像人越好、最强浏览理解”的 UBA，我的判断是：**MVP 不要追求“全自动绕过所有站点安全措施”**，那会把项目拖入高风险、低复用、难以开源的泥潭。MVP 应聚焦为：**GitHub 与 X 的用户授权接入、真实浏览器复用、动作记忆、失败重试、关键写操作确认、完整审计与回放、以及少量高价值成功用例**。也就是说，把“像人”理解为“像真实授权用户使用自己的浏览器和账号”，而不是“像黑产 bot 一样伪装成真人”。这在技术上更稳、在合规上更安全，在开源传播上也更容易获得信任。citeturn41view1turn32view2turn9view4turn28search15turn27search1turn28search4

## 结论与目标用户分层

从能力拆解看，GitHub 与 X 上你关心的操作可以分成三层。第一层是**官方可写接口层**：GitHub 的 star、fork、create repo 都有 REST API；X 的发帖、点赞、转发也有官方 API。第二层是**网页交互层**：例如登录后页面导航、打开 Settings、查看通知、处理页面弹窗、切换组织、浏览会话态页面。第三层才是**高摩擦安全层**：2FA、验证码、异常登录验证、组织审批、平台风控。产品设计的正确顺序，应当是先吃满第一层，再用第二层补全体验，第三层只做“用户介入 + 安全降级”而不是“强行绕过”。GitHub 官方文档明确给出 star、fork、创建仓库的 REST 能力与所需权限；X 官方文档则给出发帖、点赞、转发的 v2 端点与 OAuth2 用户令牌要求。citeturn13view1turn13view2turn13view0turn12view2turn12view4turn14search2

对四类目标用户，我建议的产品定位如下表。这里的关键不是功能多少，而是谁承担安全与运维复杂度。

| 目标用户 | 最优身份模式 | 最优执行面 | 最适合的定位 |
|---|---|---|---|
| 开发者 | GitHub App / OAuth；X OAuth2 PKCE | API 优先，Playwright/CDP 补位 | SDK + MCP server + CLI，强调代码可控和可重放。GitHub App 因细粒度权限与短期令牌，官方明确优于 OAuth App；X 的 PKCE 允许代表用户做细粒度授权。citeturn9view4turn32view0turn32view1 |
| 普通用户 | 本地浏览器 profile、扩展、短期用户令牌 | 扩展 + 本地守护进程 + 人类确认 | 更像 “Operator for your own browser”，少配环境，不上传密码/cookie。BrowserMCP 与 Nanobrowser 都强调本机、真实会话、本地执行。citeturn22view1turn25view1 |
| 企业 | 组织级 GitHub App、审计、审批、专用浏览器 profile | API、受控浏览器、审批流 | 强调审计、RBAC、数据驻留、policy engine；GitHub 组织可对 PAT 设置审批与寿命上限。citeturn9view0turn9view4turn41view0 |
| Agent infra | 多浏览器接入抽象、任务/记忆/日志管线 | MCP/extension/CDP/Playwright 混合 | 重视模块边界、Queue、Replay、Memory、Policy-as-Code。Playwright MCP、BrowserMCP、Stagehand 都提供了不同层次的接入思路。citeturn9view11turn22view1turn22view3 |

如果把“可行性”进一步压缩成一句话，那么答案是：**GitHub 全面可行，X 部分可行但必须以官方 API 为主、网页写操作为辅**。原因在于 GitHub 的主流用户写操作与权限模型清晰，API 也较成熟；而 X 的写动作虽然也有 API，但开发者接入受开发者协议、自动化规则、付费/额度策略、风控与平台治理影响更大。X 当前采用按量付费信用制，且变更日志显示 Free 层已移除 like 与 follow 写端点；同时 Developer Policy 明确禁止垃圾信息与平台操纵，写动作必须遵守 Automation Rules。citeturn12view0turn12view1turn32view2turn32view4

对“像人”这件事，也必须重新定义。**最像人**的技术路径，不是把一个新开的 headless 浏览器做得像人，而是**使用用户自己的已登录浏览器环境或其显式授权的专用 profile**。BrowserMCP 的 README 直接写明它是“用 MCP server + Chrome extension 自动化用户自己的浏览器”，并指出这种方式能利用现有浏览器 profile 的登录态并减少常见 bot detection；Nanobrowser 也强调它运行在浏览器里、本地执行、用户自持 API key。与此同时，Playwright 官方提醒默认 Chrome 主 profile 自动化并不受支持，因此“接管真实浏览器”更适合走 CDP attach 或扩展桥接，而不是强占默认 userDataDir。citeturn22view1turn25view1turn37view1turn37view2

## 方案格局与开源项目对比

相关开源项目非常多，但真正适合 UBA 的，不是“会点网页”这么简单，而是要看五件事：**是否支持真实 profile、是否适合 agent 调用、是否方便本地优先、是否可与 API 混合编排、是否有可维护的风控/日志边界**。下面这张表聚焦与你的目标最相关的 10 个项目。为了可比性，我把“是否支持真实 profile”拆成“是 / 部分 / 否”，其中“部分”表示项目本身不是以真实 profile 为核心，但可通过 attach、专用 profile、或外围工具间接做到。表中星标数如果提及，均以 2026-07-19 抓取结果为准。citeturn40view0turn22view1turn9view11turn40view2turn40view3turn22view5turn22view6turn22view3turn25view1turn22view4

| 项目 / Repo | 核心能力 | 语言 | License | 优点 | 缺点 | 是否支持真实 profile |
|---|---|---:|---|---|---|---|
| `browser-use/browser-use` | 面向 LLM 的浏览器 agent；表单填写、提取、QA、MCP/skill 集成 | Python 99.2% | MIT | 社区热度极高，当前约 105k stars；强调 agent 工作流、文档完善、支持“connect it to my browser”安装路径，适合作为上层 agent 编排框架。citeturn39view0turn40view1 | 更偏上层 agent 体验，不是“真实浏览器身份最原生”的底座；其云能力还会延伸到 stealth/proxy/captcha，开源版与云能力存在边界。citeturn39view0 | 部分。核心能力可接浏览器，但真实 profile 不是其最原生卖点。citeturn39view0 |
| `BrowserMCP/mcp` | MCP server + Chrome extension，控制用户自己的浏览器 | TypeScript 89.2% | Apache-2.0 | 明确主打“用户现有浏览器 profile、已登录会话、本地执行、减少基础 bot detection”，非常接近 UBA 的真实用户模型。当前约 6.8k stars。citeturn22view1turn26view0 | 依赖扩展与本地环境，跨浏览器与企业管控需要更多工程；不天然覆盖官方 API。citeturn22view1 | 是。其 README 明确写到 uses your existing browser profile。citeturn22view1 |
| `microsoft/playwright-mcp` | Playwright 驱动的 MCP server，使用 accessibility snapshot 供 LLM 交互 | 未在页面显式给语言占比，但项目为 Playwright MCP | Apache-2.0 | 出自 Microsoft/Playwright 体系，结构清晰，直接为 LLM 提供结构化页面交互，不依赖视觉截图作为主输入。citeturn9view11 | 默认更像“新实例浏览器 + 可控自动化”，不是“真实 profile 优先”；对用户在浏览器里现有会话的复用不如 extension 路线自然。citeturn9view11turn22view1 | 部分。可配合 CDP/专用 profile，但项目本身不是以真实 profile 为核心。citeturn9view11turn37view2 |
| `microsoft/playwright` | 通用浏览器自动化与测试底座，支持 Chromium/Firefox/WebKit | TypeScript 91.3% | Apache-2.0 | 工程成熟、生态最大之一，支持 `connectOverCDP` 与 `launchPersistentContext`，适合作为 UBA 主执行引擎。当前约 93.1k stars。citeturn40view2turn37view0turn37view2 | 官方明确不支持自动化默认 Chrome 主 profile；如果强行走 CDP attach，保真度低于原生 Playwright 协议。citeturn37view1turn37view2 | 部分。支持专用 profile 与附着现有浏览器，但默认日常主 profile 不推荐。citeturn37view1turn37view2 |
| `puppeteer/puppeteer` | Chrome/Firefox 高层自动化 API，基于 DevTools Protocol / WebDriver BiDi | TypeScript 93.8% | Apache-2.0 | 经典、生态大、CDP 经验丰富，适合做轻量执行层。当前约 95.3k stars。citeturn39view2turn40view3 | 与 Playwright 相比，agent 场景下的结构化页面抽象与等待机制通常需要自己补更多；多浏览器与 AI agent 生态跟进略慢。citeturn39view2 | 部分。可连现有 Chromium，但不是“真实 profile 产品化方案”。citeturn39view2 |
| `Kaliiiiiiiiii-Vinyzu/patchright-python` | Playwright 的 patched / undetected 版本 | Python 96.7% | Apache-2.0 | 对于研究某些检测差异、兼容现有 Playwright 代码，有较低迁移成本。citeturn22view5turn26view3turn19search1 | 项目显式围绕 undetected 叙事；长期维护和平台策略适配风险高，不适合作为默认商业主线。citeturn22view5 | 部分。能用会话/上下文，但主卖点不是 profile 管理。citeturn22view5 |
| `rebrowser/rebrowser-patches` | 对 Puppeteer/Playwright 做 source patch 以减少自动化泄漏 | 未在页面显式给语言占比 | 未在抓取中清晰给出 repo license，使用前需二次核验 | 对理解“哪些自动化泄漏会暴露 bot”很有研究价值。citeturn22view6 | README 明确承认 patch 路线脆弱，随上游库变化易失效；不应作为默认合规产品路径。citeturn22view6 | 否/部分。它修的是自动化库，不是身份/profile 管理。citeturn22view6 |
| `browserbase/stagehand` | “代码 + 自然语言”混合式浏览器自动化框架 | TypeScript 83.7% | MIT | “act/extract/observe”抽象非常适合作为 UBA 的页面理解中间层；文档叙事清楚，当前约 23.5k stars。citeturn22view3turn26view1 | 偏框架与云生态协同，不天然解决真实 profile 与本地身份控制。citeturn22view3 | 部分。更像智能自动化框架，不是 profile-first。citeturn22view3 |
| `nanobrowser/nanobrowser` | 浏览器内运行的多 agent Chrome 扩展 | TypeScript 89.5% | Apache-2.0 | 运行在浏览器中、强调本地与隐私、用户自带模型密钥，当前约 13.5k stars，非常适合普通用户端形态。citeturn25view1turn25view3 | 仍偏消费端体验，企业级审计、API 混合编排、复杂权限治理需自己补。citeturn25view1 | 是。作为扩展运行在用户浏览器里，天然复用真实会话。citeturn25view1 |
| `CloakHQ/CloakBrowser` | source-level patched stealth Chromium，兼容 Playwright/Puppeteer | Python 40.4%、TS 28.9%、C# 28.1% | Wrapper MIT；二进制另有 Binary License | 如果你的研究重点是“真实浏览器指纹与检测测试”，这是当前最强势的开源/开放分发叙事之一；支持 Playwright/Puppeteer 替换。citeturn22view4turn21search1turn21search5turn26view2 | 其产品叙事直指“passes bot detection”；这对开源传播有吸引力，但对企业合规和平台关系是高风险信号。二进制也不是纯 MIT。citeturn22view4turn21search5 | 部分。支持会话与浏览器替换，但 profile 管理要靠外围。citeturn22view4 |

从这些项目可以看出两条很清楚的路线。第一条是 **Playwright 家族路线**：Playwright、Playwright MCP、Stagehand、browser-use。这条路线的优势是工程成熟、抽象完整、易于接 SDK/LLM。第二条是 **真实浏览器/扩展路线**：BrowserMCP、Nanobrowser。这条路线的优势是最接近“真实用户身份”，也最适合“像人”的体验。CloakBrowser、Patchright、rebrowser 则更接近“反检测研究工具链”，可以作为实验支线，但不应成为你仓库首页的核心卖点，否则会显著提高法律、平台关系与融资尽调风险。citeturn22view1turn25view1turn22view3turn9view11turn22view4turn22view5turn22view6

如果让我给一个**推荐组合**，我会这样选：**执行引擎用 Playwright；真实会话接入用 BrowserMCP 式扩展桥或 CDP attach；页面抽象参考 Playwright MCP / Stagehand；上层 agent 编排吸收 browser-use 的任务/记忆经验；X 与 GitHub 的写操作能走官方 API 的一律走 API。** 这比试图“直接基于 stealth browser 把所有平台都像真人一样点通”要稳得多。citeturn22view1turn9view11turn22view3turn39view0turn37view2turn13view1turn12view2

```mermaid
flowchart LR
    U[用户指令] --> P[Policy Engine]
    P --> A[官方 API 执行器]
    P --> B[Browser Executor]
    B --> E1[Extension Bridge]
    B --> E2[Playwright CDP Attach]
    B --> E3[Dedicated Profile]
    A --> G1[GitHub REST]
    A --> X1[X API v2]
    B --> PU[Page Understanding Graph]
    PU --> M1[Action Memory]
    PU --> M2[Vector DB]
    PU --> M3[SQLite State]
    A --> L[Action Log / Replay]
    B --> L
    L --> H[Human in the Loop]
```

这张图表达的是：**API 与 Browser 不是二选一，而是同一个策略引擎下的双执行面**。GitHub/X 上的 “star / fork / create repo / post / like / repost” 是 API 优先；复杂页面流程和非 API 场景走浏览器执行；所有动作都回流到统一日志、记忆与人工确认层。这个形态最符合官方平台能力，也最容易做审计与回放。citeturn13view1turn13view2turn13view0turn12view2turn12view4turn14search2turn31view0turn30view0

## 安全合规与身份策略

身份与权限设计是这类项目的生死线。GitHub 官方明确表示：**长期集成与代表组织/用户执行自动化时，GitHub App 通常优于 OAuth App**，原因是前者权限更细、令牌更短、用户控制更强；而 PAT 只适合“代表你自己”的访问，长期集成建议用 GitHub App。与此同时，组织可以对 PAT 访问、生命周期、审批做组织级限制，默认 fine-grained PAT 还可能需要管理员审批后才能访问组织资源。这意味着：**如果你的产品一上来就让用户用网页自动化去生成 PAT，并把它塞进系统里，未来一定会被企业用户和合规审查质问**。citeturn9view4turn9view6turn9view0

GitHub 的限流与反滥用也决定了“越强”不能理解成“越快越猛”。官方文档给出 REST API 的主限流：未认证通常 60 次/小时，认证用户通常 5,000 次/小时；GitHub App installation token 至少 5,000 次/小时，在 Enterprise Cloud 上可更高，并可随仓库数/用户数伸缩。另一方面，GitHub 还有二级限流：并发请求上限、单位时间对单端点的点数限制、以及内容创建速率。官方最佳实践明确建议为避免 secondary rate limit，应串行而不是并发，并对大量 `POST/PATCH/PUT/DELETE` 之间至少间隔 1 秒。更重要的是，GitHub Terms 与 Acceptable Use 明确禁止用 API 或平台机制做垃圾行为、虚假互动、自动化刷 star/follow 等 rank abuse。也就是说，**如果你的产品故事里包含“自动 star 增长、自动 follow、批量互动”作为增长黑客卖点，它会直接踩平台政策红线。**citeturn12view8turn10search1turn12view9turn41view0turn41view1

X 的边界更敏感。X 官方文档说明：发帖、点赞、转发都可以走 API，但需要用户上下文授权；OAuth 2.0 Authorization Code Flow with PKCE 适合代表用户发起细粒度授权，请求特定 scope，并且 access token 默认有效期通常只有两小时，带 `offline.access` 才会获得 refresh token。与此同时，X 当前采用按量付费 credit 模式；其变更日志还显示，自 2025-08-06 起，Free tier 已移除 like 和 follow 写端点。Developer Policy 又明确禁止用 X API 做 spam 或 platform manipulation，要求一切写动作遵守 Automation Rules，且不得绕过 rate limits 或其他限制。结论很直接：**X 上的 UBA 必须把“发帖/点赞/转发”设计为明确的用户授权写动作，而不能把大规模自动互动作为核心卖点。**citeturn32view0turn32view1turn12view0turn12view1turn32view2turn9view7

2FA 与验证码方面，两家平台都给了很明确信号：这是**账户保护机制**，不是你需要“技术突破”的障碍。GitHub 的 2FA 支持 TOTP、短信、passkey、安全密钥与 GitHub Mobile，并明确推荐 TOTP 与安全密钥，不推荐把 SMS 当首选；开启短信 2FA 时还会出现 CAPTCHA。X 帮助文档明确说明 2FA 是额外安全层，且新设备或可疑登录会产生额外提醒；X 还提供“temporary password”作为某些设备/应用登录的权宜方式，但这并不构成一个适合自动化产品长期依赖的方案。**正确的产品做法**是：遇到 2FA 或验证码，进入 Human-in-the-Loop；用户完成后，agent 继续。**不应该**尝试绕过 2FA、自动解验证码或诱导用户提供密钥种子。citeturn35view0turn12view6turn12view7

关于本地化 versus 云端，我的建议很硬：**身份材料只在本地保管，云只拿最小可用令牌和已脱敏动作上下文**。Chrome 扩展可通过 native messaging 把浏览器内事件、安全确认与本地守护进程连接起来；`chrome.debugger` 则允许扩展以受限的 CDP 域附着到标签页，做 DOM、Network、Input、Runtime 等操作，但这些能力本身仍应被产品策略层约束。这样的设计让你可以做到：cookie 不出机、密码不出机、2FA 人工完成、云端只接任务与已授权短期令牌。对于普通用户，这是隐私体验；对于企业，这是部署前提。citeturn30view0turn31view0turn31view1

最后说一句最现实的话：**把“stealth / anti-detect”写进产品核心承诺，会把故事带歪。** 你可以研究 fingerprint 泄漏与浏览器一致性，也可以在低层减少明显自动化痕迹；但对外应该讲的是“真实用户本地浏览器协作、低干扰、最小权限、合规写操作、完整审计”，而不是“绕过检测”。尤其在 GitHub 这类明确禁止 automated inauthentic activity 与 rank abuse 的平台上，这个表述差异会决定项目能否长期公开运行。citeturn41view1turn22view4turn22view6

## 参考架构与关键实现

技术路线我建议分成五个模块：**Auth Broker、Execution Router、Browser Adapter、Page Understanding Graph、Memory & Audit Store**。Auth Broker 负责 GitHub App/OAuth 与 X PKCE 的授权与刷新；Execution Router 根据任务类型决定走 API 还是 Browser；Browser Adapter 统一 MCP/Extension/CDP/Playwright；Page Understanding Graph 负责把 DOM、可访问性树、截图锚点、会话状态转成 agent 可消费的页面图；Memory & Audit Store 则保存动作、选择器、回放工件与长期反思。Playwright MCP 已经证明了“无需只依赖截图，而是基于 structured accessibility snapshots 与浏览器工具接口”是一条成立路径；Stagehand 进一步说明自然语言 + 代码混合接口适合生产自动化；而 BrowserMCP/Nanobrowser 说明“直接接管用户浏览器”是普通用户体验上的正确方向。citeturn9view11turn22view3turn22view1turn25view1

在页面理解上，我建议不要把 agent 只绑在截图或纯 DOM 上，而是构建一个 **Page Understanding Graph**。最小输入包括：当前 URL、标题、OpenGraph、accessibility tree、DOMSnapshot 关键节点、可交互元素列表、可见文本块、主区域/侧栏/弹窗分区、表单字段语义、最近三步动作、与任务目标相关的实体锚点。这样做的原因在研究界也很清楚：WebArena 和 VisualWebArena 反复表明，真实网页任务的困难来自长程目标理解、视觉/文本混合感知、复杂页面状态、以及错误恢复；仅靠单次截图或平铺 DOM，表现会快速退化。OSWorld 与后续效率研究则进一步提示，失败任务往往伴随更长且重复的轨迹，因此你必须把“结构化状态、动作记忆、反思压缩”作为一等公民。citeturn27search1turn27search2turn28search4turn28search15turn28search1

下面是一个**推荐的数据存储分层**：SQLite 作为权威事务库，存 task、page snapshot 元数据、action、artifact、auth session、approval；Vector DB 仅保存可检索的“反思、页面摘要、成功/失败模式、selector 锚点语义嵌入”。这样做的好处是：SQLite 易审计、易导出、易本地部署；向量库负责跨任务召回，但不是事实来源。

```sql
-- SQLite: 核心任务与页面状态
CREATE TABLE tasks (
  task_id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  platform TEXT NOT NULL,              -- github | x | web
  goal TEXT NOT NULL,
  risk_level TEXT NOT NULL,            -- low | medium | high
  status TEXT NOT NULL,                -- queued | running | waiting_human | done | failed
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE auth_sessions (
  auth_id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  platform TEXT NOT NULL,
  auth_type TEXT NOT NULL,             -- github_app_user, github_oauth, x_oauth2_pkce, local_profile
  token_ref TEXT,                      -- 指向本地 secret vault，不存明文
  expires_at TEXT,
  scope_json TEXT,
  profile_ref TEXT,                    -- chrome-profile://xxx 或 local profile alias
  created_at TEXT NOT NULL
);

CREATE TABLE pages (
  page_id TEXT PRIMARY KEY,
  task_id TEXT NOT NULL,
  platform TEXT NOT NULL,
  url TEXT NOT NULL,
  title TEXT,
  dom_hash TEXT,
  a11y_hash TEXT,
  screenshot_path TEXT,
  visible_text TEXT,
  page_json_path TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE page_nodes (
  node_id TEXT PRIMARY KEY,
  page_id TEXT NOT NULL,
  role TEXT,
  name TEXT,
  text_excerpt TEXT,
  css_selector TEXT,
  xpath TEXT,
  bbox_json TEXT,
  clickable INTEGER NOT NULL DEFAULT 0,
  form_field INTEGER NOT NULL DEFAULT 0,
  stable_ref TEXT                       -- 供 agent 使用的稳定引用
);

CREATE TABLE actions (
  action_id TEXT PRIMARY KEY,
  task_id TEXT NOT NULL,
  page_id TEXT,
  platform TEXT NOT NULL,
  action_type TEXT NOT NULL,           -- click | type | api_call | human_approval | wait | navigate
  target_ref TEXT,
  selector TEXT,
  input_json TEXT,
  result_json TEXT,
  success INTEGER NOT NULL,
  error_code TEXT,
  latency_ms INTEGER,
  requires_human INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);

CREATE TABLE memories (
  memory_id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  platform TEXT NOT NULL,
  memory_type TEXT NOT NULL,           -- selector_hint | reflection | workflow_pattern | site_fact
  source_task_id TEXT,
  summary TEXT NOT NULL,
  evidence_json TEXT,
  vector_ref TEXT,                     -- 外部 vector db id
  created_at TEXT NOT NULL
);

CREATE TABLE artifacts (
  artifact_id TEXT PRIMARY KEY,
  task_id TEXT NOT NULL,
  kind TEXT NOT NULL,                  -- screenshot | trace | har | replay | diff
  path TEXT NOT NULL,
  sha256 TEXT,
  created_at TEXT NOT NULL
);
```

上面的 schema 有两个设计重点。第一，**认证信息只保存引用，不保存明文 token/cookie**。第二，**记忆表里只存可解释摘要，向量库只存可召回索引**。这让你在企业环境下更容易做数据分级与最小化持久化。这个设计也与 GitHub/X 的权限与隐私边界相适配。citeturn9view4turn9view6turn32view2turn32view4

下面给一个 `page.json` 的推荐输出格式。它的目标不是“还原整个 DOM”，而是给 agent 一个**任务相关、可解释、可重放**的页面视图。

```json
{
  "page_id": "pg_01JXYZ",
  "platform": "github",
  "url": "https://github.com/OWNER/REPO",
  "title": "OWNER/REPO",
  "timestamp": "2026-07-19T11:22:33Z",
  "main_goal": "star_and_fork_repo",
  "regions": [
    {"id": "r_main", "name": "main_content", "bbox": [0, 80, 1280, 900]},
    {"id": "r_header", "name": "global_header", "bbox": [0, 0, 1280, 80]},
    {"id": "r_modal", "name": "active_modal", "bbox": null}
  ],
  "entities": [
    {"type": "repo", "name": "OWNER/REPO", "owner": "OWNER"},
    {"type": "action_button", "name": "Star", "stable_ref": "btn_star"},
    {"type": "action_button", "name": "Fork", "stable_ref": "btn_fork"}
  ],
  "interactables": [
    {
      "stable_ref": "btn_star",
      "role": "button",
      "name": "Star",
      "selector_candidates": [
        "button[aria-label*='Star']",
        "form[action*='/star'] button"
      ],
      "clickable": true,
      "confidence": 0.93
    },
    {
      "stable_ref": "btn_fork",
      "role": "button",
      "name": "Fork",
      "selector_candidates": [
        "a[href$='/fork']",
        "button[aria-label*='Fork']"
      ],
      "clickable": true,
      "confidence": 0.91
    }
  ],
  "state": {
    "logged_in": true,
    "org_context": null,
    "unsaved_form": false,
    "blocking_modal": null
  },
  "recent_actions": [
    {"action": "navigate", "url": "https://github.com/OWNER/REPO"},
    {"action": "wait_load", "network_idle": true}
  ],
  "site_facts": [
    "repo page loaded",
    "star button visible",
    "fork button visible"
  ]
}
```

关键实现代码方面，我建议分三类给你：**GitHub 令牌获取、GitHub 真实浏览器执行、X 写操作与 2FA/captcha 处理**。注意：这些代码都应理解为**产品级骨架**，不是“复制即投产”；尤其是涉及写动作时，必须接入审批、日志与速率控制。

首先是 **GitHub token**。对于 CLI、桌面应用、headless agent，GitHub 官方建议 GitHub App 的 device flow；对浏览器应用则建议 web application flow。下面给一个设备流骨架，核心思想是让用户在 GitHub 官方授权页完成授权，agent 轮询换取短期用户令牌，而不是模拟点击 PAT 页面。citeturn9view5turn9view4turn9view6

```python
# 伪代码：GitHub App Device Flow（推荐给桌面应用 / 本地 agent）
import time
import requests

CLIENT_ID = os.environ["GITHUB_APP_CLIENT_ID"]

# 1) 申请 device_code
r = requests.post(
    "https://github.com/login/device/code",
    headers={"Accept": "application/json"},
    data={"client_id": CLIENT_ID, "scope": "repo read:user"}
)
payload = r.json()
print("请在浏览器打开 verification_uri，并输入 user_code：")
print(payload["verification_uri"], payload["user_code"])

# 2) 轮询换用户 access token
while True:
    time.sleep(payload.get("interval", 5))
    t = requests.post(
        "https://github.com/login/oauth/access_token",
        headers={"Accept": "application/json"},
        data={
            "client_id": CLIENT_ID,
            "device_code": payload["device_code"],
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code"
        }
    ).json()

    if "access_token" in t:
        print("拿到 GitHub 用户 access token")
        access_token = t["access_token"]
        break
    if t.get("error") in ("authorization_pending", "slow_down"):
        continue
    raise RuntimeError(t)
```

其次是 **GitHub 在真实 profile 下执行 star / fork / create repo**。这里我不建议你用 `launchPersistentContext` 直接抢占用户默认 Chrome 主 profile，因为 Playwright 官方明确警告这条路不受支持。更稳妥的方式是：**用户显式启动一个 Chromium/Chrome 窗口，打开远程调试端口；agent 用 `connectOverCDP` 附着到现有浏览器上下文**。如果要长期稳定运行，就让这个窗口对应一个**专用 automation profile**，而不是默认日常 profile。citeturn37view1turn37view2turn31view0

```bash
# 由用户手工启动（macOS / Linux 示例）
google-chrome \
  --remote-debugging-port=9222 \
  --user-data-dir="$HOME/.config/uba-github-profile"
```

```python
# Playwright Python：附着到现有 Chromium 会话，并在已登录上下文做 GitHub 操作
from playwright.sync_api import sync_playwright

def run():
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        context = browser.contexts[0]
        page = context.pages[0] if context.pages else context.new_page()

        # Star
        page.goto("https://github.com/OWNER/REPO")
        page.get_by_role("button", name=lambda s: "Star" in s).click()

        # Fork
        page.goto("https://github.com/OWNER/REPO")
        page.get_by_role("button", name=lambda s: "Fork" in s or "Create a fork" in s).click()

        # Create Repo
        page.goto("https://github.com/new")
        page.get_by_label("Repository name").fill("uba-demo-repo")
        page.get_by_role("button", name=lambda s: "Create repository" in s).click()

if __name__ == "__main__":
    run()
```

如果是 GitHub，**能走 API 就走 API**，比如 star、fork、创建仓库都已经有官方端点和权限要求。浏览器自动化更适合“用户会话驱动 + UI 兜底”，而不是 API 的替代品。citeturn13view1turn13view2turn13view0

```bash
# GitHub REST：star
curl -L -X PUT \
  -H "Accept: application/vnd.github+json" \
  -H "Authorization: Bearer $GITHUB_TOKEN" \
  -H "X-GitHub-Api-Version: 2026-03-10" \
  https://api.github.com/user/starred/OWNER/REPO
```

最后是 **X**。如果你要做发帖/点赞/转发，主路径应该是 X API，不是网页端点击。官方文档已经给出对应 v2 写端点与 OAuth2 用户令牌要求，且 PKCE 是推荐的用户授权方式。下面给一个最小 Python 写动作骨架。citeturn12view2turn12view4turn14search2turn32view0turn32view1

```python
import requests

X_TOKEN = os.environ["X_USER_ACCESS_TOKEN"]
USER_ID = os.environ["X_USER_ID"]

# 发帖
requests.post(
    "https://api.x.com/2/tweets",
    headers={"Authorization": f"Bearer {X_TOKEN}", "Content-Type": "application/json"},
    json={"text": "Hello from UBA MVP"}
).raise_for_status()

# 点赞
requests.post(
    f"https://api.x.com/2/users/{USER_ID}/likes",
    headers={"Authorization": f"Bearer {X_TOKEN}", "Content-Type": "application/json"},
    json={"tweet_id": "1346889436626259968"}
).raise_for_status()

# 转发
requests.post(
    f"https://api.x.com/2/users/{USER_ID}/retweets",
    headers={"Authorization": f"Bearer {X_TOKEN}", "Content-Type": "application/json"},
    json={"tweet_id": "1346889436626259968"}
).raise_for_status()
```

如果用户 insist 一定要在 **x.com 网页端** 由 agent 代操作，那么 2FA/captcha 的处理策略必须写死成下面这样：**检测到安全挑战 → 立即暂停 → 请求人工接管 → challenge 通过后继续**。X 官方帮助页已经说明 2FA、临时密码、新设备/可疑登录提醒这些机制存在；Developer Policy 与 Automation Rules 又要求写动作遵守平台治理，因此不应设计任何“自动解 2FA / 自动过验证码”的路径。citeturn12view6turn12view7turn32view2

```python
# 伪代码：网页端 fallback，只做人机协同，不做安全绕过
page.goto("https://x.com/compose/post")

if page.locator("text=Enter your verification code").is_visible() or \
   page.locator("iframe[title*='captcha']").count() > 0:
    log_event("waiting_human_for_security_challenge")
    notify_user("检测到 2FA / captcha，请在本机完成验证后点击继续")
    wait_for_user_resume()

page.locator("div[role='textbox']").fill("由 UBA 在本机真实会话中发送")
page.get_by_role("button", name="Post").click()
```

## 可靠性、反思与风控

一个 UBA 真正的护城河，不是“第一次跑通”，而是**失败后能不能快速定位、下次能不能更稳、出事时能不能解释**。研究界对 web/computer-use agent 的结论已经非常一致：真实任务失败的主要来源不是模型不会说话，而是**长轨迹退化、重复动作、状态误判、弹窗干扰、页面变化和缺乏记忆**。Reflection-Based Memory For Web Navigation Agents 显示，利用成功与失败经验的自我反思可以显著提升未见任务表现；OSWorld 相关效率研究则指出，计划与反思调用本身会成为高延迟来源，因此你不能把“多想一步”无上限堆下去，而要把反思压缩成可复用的、结构化的小记忆，而不是完整长轨迹。citeturn28search15turn28search1turn28search23

因此我建议你的失败与反思机制至少包含四件事。第一是 **action logs**：每一步动作、目标节点、输入、结果、耗时、截图/trace 链接、API request id 都要可追溯。第二是 **replay**：对于 Browser 执行，保存 Playwright trace/HAR/关键截图；对于 API 执行，保存 request/response 摘要与 rate-limit header。第三是 **reflection memory**：把失败原因压缩成人类可读且 agent 可召回的条目，例如“GitHub Star 按钮在未登录时显示为 link 而不是 button”“X compose 页面在新会话下可能先出现 suspicious login check”。第四是 **human-in-loop checkpoint**：任何涉及发帖、创建仓库、写入组织资源、处理 2FA/captcha、或跨账户/跨组织写操作的任务，都应插入确认节点。citeturn12view9turn10search5turn28search15turn35view0turn12view6

“攻击面与防检测”这一块，我建议你用**风险视角**而不是“绕过视角”来设计。高风险触发因素通常包括：浏览器指纹与系统环境不一致、IP/地理/时区/语言不一致、写操作频率异常、连续重复模式输入、会话突然跨地区跳变、以及频繁命中登录/验证流程。技术上能看到这些问题的项目很多，但产品上不该把它们包装成“躲过反作弊”的教程。对 UBA 更合适的表达是：**减少误伤与误报**。具体到工程原则，就是保持 locale/timezone/IP 与用户环境一致、避免云端共享 cookie、变更写动作节奏、所有 mutating 操作走队列、敏感写动作强制审批、遇到 captcha 立刻停机请人、以及遵循平台 rate limits。GitHub 的 best practices 已要求串行与 mutative request 间隔；X 的 Developer Policy 又明确禁止规避限制与平台操纵。citeturn12view9turn41view0turn32view2

真正需要防的攻击面反而常常来自**你自己的系统**。例如，扩展与本地守护进程之间的 native messaging 通道若没有 origin 绑定与本地授权，就可能被恶意网页或恶意本地进程滥用；本地 secret vault 若和动作日志混存，就可能让明文 token 意外进入导出包；过度持久化页面文本则可能把私密内容写入向量库；一次错误的 selector 泛化也可能把“点赞”误点成“转发”或“删帖”。所以 UBA 的风控，不是只防平台，也要防自己：**最小权限、最小持久化、强审计、可撤销、默认只读、写前确认、异常任务自动熔断**。Chrome 的 native messaging 机制要求原生宿主显式注册并声明 allowed_origins；这正是你做本地安全边界的好抓手。citeturn30view0turn31view0

下面给一份可直接放进仓库的**风险缓解清单**。它不追求花哨，而是你上线前必须一项一项勾掉的东西。

| 风险 | 典型场景 | 缓解建议 |
|---|---|---|
| 令牌滥用 | PAT 或 X token 泄露 | 只存 token_ref，不存明文；优先短期令牌；密钥轮换；撤销入口显眼。GitHub App/PKCE 优先。citeturn9view4turn9view6turn32view1 |
| 平台封禁 | 高频写动作、批量 star/like/follow | 队列串行、每次写动作间隔、速率限流、本地审批；禁止 rank abuse 场景。citeturn12view9turn41view1turn32view2 |
| 账号锁定 | 新设备/新地区登录触发安全挑战 | 真实本地浏览器优先；避免跨区云会话；2FA/captcha 一律人工接管。citeturn12view6turn12view7 |
| 组织资源越权 | GitHub org repo 创建/修改 | GitHub App 权限最小化；组织审批；高风险写操作双确认。citeturn9view0turn13view0 |
| 隐私泄露 | 私密页面文本被嵌入向量库 | 页面脱敏、PII redaction、可配 retention、向量库存摘要不存原文。citeturn32view2turn41view1 |
| 误操作 | 点错按钮、重复发帖 | 幂等键、dry-run 预览、关键写动作确认、回放与撤销入口。citeturn28search15turn28search1 |
| 扩展宿主被滥用 | Native messaging 被未授权调用 | allowed_origins 白名单、本地守护进程鉴权、每次 attach 显示用户可见提示。citeturn30view0 |

## MVP 路线图与开源发布策略

这类项目的 8 周 MVP，最怕的是“功能大而全，什么都点一点”。正确做法是把第一个里程碑压到**一个漂亮、可靠、可演示的闭环**：用户授权接入 GitHub 与 X，能够在本地真实浏览器里读取状态，在 GitHub 上完成 star/fork/create repo，在 X 上通过 API 完成发帖/点赞/转发，并且所有写动作都可审计、可确认、可回放。只要这条链跑稳，你后面再扩展 Notion、Slack、Gmail、复杂表单、跨站 workflow，都会顺很多。GitHub 与 X 官方 API 已覆盖你的核心写动作；Playwright/CDP/扩展桥接则能把剩余网页能力补上。citeturn13view1turn13view2turn13view0turn12view2turn12view4turn14search2turn37view2turn30view0

下面是一个可执行的 8 周计划。

| 周次 | 目标 | 交付物 | 里程碑 | 测试用例 |
|---|---|---|---|---|
| 第 1 周 | 明确边界与骨架 | monorepo、模块边界、SQLite schema、统一 action log | **M0：项目骨架跑通** | 单元测试：task/action/page CRUD；日志落库。 |
| 第 2 周 | GitHub Auth Broker | GitHub App/OAuth device flow、本地 secret vault、scope 校验 | **M1：GitHub 授权可用** | 授权、刷新、撤销、组织禁止 PAT/审批场景模拟。citeturn9view5turn9view0 |
| 第 3 周 | GitHub 执行动作 | API 执行器：star、fork、create repo；幂等与重试 | **M2：GitHub API 写动作稳定** | star 重复点击幂等、fork 异步可见性、create repo 权限报错。citeturn13view1turn13view2turn13view0 |
| 第 4 周 | 浏览器接入 | Playwright CDP attach + 可选扩展桥接；page.json 输出 | **M3：真实浏览器接入** | 已登录 GitHub 页面读取；modal 检测；基本节点抽取。citeturn37view2turn31view0turn30view0 |
| 第 5 周 | X Auth 与 API | PKCE、refresh token、发帖/点赞/转发执行器 | **M4：X API 写动作闭环** | post/like/repost；token 过期刷新；Free tier/付费能力提示。citeturn32view1turn12view1turn12view2turn12view4turn14search2 |
| 第 6 周 | 记忆与反思 | selector_hint、workflow_pattern、reflection memory、vector recall | **M5：失败后能改进** | GitHub/X 页面小变更后，次次任务成功率提升。citeturn28search15 |
| 第 7 周 | Human-in-the-Loop 与审计 | 审批 UI、trace/replay、HAR/截图、异常熔断 | **M6：可审计可回放** | 2FA/captcha 暂停、用户恢复继续、审计报告可导出。citeturn35view0turn12view6 |
| 第 8 周 | 开源发布与增长 | README、案例、视频、Benchmark、Issue/Discussion 模板 | **M7：公开发布** | 安装 10 分钟内完成；三条 demo 成功；readme copy-paste 可运行。 |

```mermaid
timeline
    title UBA 8 周 MVP 时间线
    第 1 周 : 项目骨架 : SQLite / action log / package layout
    第 2 周 : GitHub 授权 : GitHub App / OAuth device flow
    第 3 周 : GitHub 写动作 : star / fork / create repo
    第 4 周 : 真实浏览器接入 : CDP attach / extension bridge / page.json
    第 5 周 : X API : PKCE / post / like / repost
    第 6 周 : Memory : selector hints / reflection / vector recall
    第 7 周 : 审计与人工接管 : replay / approval / kill switch
    第 8 周 : 开源发布 : README / demo / benchmark / launch on X
```

GitHub 发布策略方面，我建议你不要做一个“巨大白皮书式 README”，而是做一个**三屏内打动人**的 README。观察头部仓库就能发现共性：Browser Use 首页非常强调“能做什么”、给出任务式示例和一键安装提示，并把 Docs、演示、社区入口放得很前；Playwright 把不同用户路径按“Test / CLI / MCP / Library”直接分流；Nanobrowser 和 BrowserMCP 则把“在你自己的浏览器里、本地运行、真实会话”说得非常清楚。X 上传播时，BrowserMCP 相关帖子强调“24 小时 28k 访问、2.4k 扩展安装、550 stars”；Browser Use 官方账号则公开展示过通过自动化流程抓取 GitHub 新 star 用户并进行后续运营的玩法。这说明**最能拉 stars 的不是抽象架构，而是“可复制的强 demo + 极短上手路径 + 清晰主张 + 社区扩散”**。citeturn39view0turn40view2turn25view1turn22view1turn15search6turn15search1

一个面向 10k stars 的 README 样板，可以长这样：

```md
# UBA
Use your real browser and approved API tokens to let agents safely perform user-level tasks on GitHub and X.

## Why UBA
- Real browser, real sessions, local-first
- GitHub/X write actions via official APIs when possible
- Human-in-the-loop for 2FA, captcha, and sensitive mutations
- Full action logs, replay, and memory

## Demo
- Star / fork / create repo on GitHub
- Post / like / repost on X
- Resume after 2FA challenge
- Export replay trace

## Quickstart
```bash
git clone ...
pnpm install
pnpm dev
```

## Architecture
- Auth Broker
- Execution Router
- Browser Adapter
- Page Understanding Graph
- Memory & Audit Store

## Safety
UBA is designed for user-authorized automation only.
No bypass of 2FA/captcha.
No bulk ranking abuse or inauthentic activity.

## Roadmap
- [ ] Browser extension
- [ ] GitHub App auth
- [ ] X PKCE auth
- [ ] Replay viewer
- [ ] Enterprise policy engine
```

License 上，我建议**代码用 Apache-2.0 或 MIT，文档与示例宽松开源；如果你以后真要提供特殊浏览器二进制或托管服务，再把二进制分发协议和云服务条款单独隔离。** CloakBrowser 已经演示了 wrapper MIT、binary 另有许可证的做法；但对于你的项目，除非你真的需要分发特殊二进制，否则越简单越好。商业化埋点方面，最自然的是：开源本地版 + 企业策略版 + 托管审计版，而不是“免费 stealth 绕过平台风控”。citeturn21search1turn21search5turn22view4

如果目标真的是“吸引 10k stars”，那我会把最核心的四件事排在一切功能之前：**一个 60 秒视频 demo、一个可复制 quickstart、一个真实而克制的安全主张、一个公开 benchmark/失败案例集**。Web agent 社区已经被各种“看起来很强、实际上不可复现”的项目轰炸过了。你要赢，不是靠更夸张，而是靠**更可信**。citeturn39view0turn22view3turn22view1turn27search1turn28search15

## 优先阅读来源

下面这 15 个来源，按“官方文档优先、与你的实现最直接相关优先、再到 repo/论文/X 帖”的顺序排列。由于你要求“中文优先”，我优先选了可切换中文或中文友好的官方文档入口；但与 GitHub/X 自动化最核心的权威资料仍主要是英文官方文档与源码 README。

1. GitHub Docs：**Differences between GitHub Apps and OAuth apps** —— 设计权限模型时的第一参考。citeturn9view4  
2. GitHub Docs：**Generating a user access token for a GitHub App** —— GitHub 用户令牌主路径。citeturn9view5  
3. GitHub Docs：**Managing your personal access tokens** —— 为什么 PAT 不是长期集成主路径。citeturn9view6  
4. GitHub Docs：**Rate limits for the REST API** —— GitHub 限流与预算。citeturn12view8  
5. GitHub Docs：**Best practices for using the REST API** —— mutating 请求节流与串行建议。citeturn12view9  
6. GitHub Docs：**REST API endpoints for starring / forks / repositories** —— star、fork、create repo 的官方端点。citeturn13view1turn13view2turn13view0  
7. GitHub Docs：**Configuring two-factor authentication** —— GitHub 2FA 设计边界。citeturn35view0  
8. GitHub Site Policy：**Terms of Service / Acceptable Use Policies** —— API abuse、rank abuse、inauthentic activity 红线。citeturn41view0turn41view1  
9. X Docs：**OAuth 2.0 Authorization Code Flow with PKCE** —— X 用户授权与 refresh token。citeturn32view1  
10. X Docs：**Create or Edit Post / Like Post / Repost Post** —— X 的三条关键写端点。citeturn12view2turn12view4turn14search2  
11. X Docs：**X Developer Policy / Developer Agreement / Restricted Uses** —— 写动作合规底线。citeturn32view2turn32view4turn32view3  
12. Playwright Docs：**BrowserType.connectOverCDP / launchPersistentContext** —— 真实浏览器接入与 profile 边界。citeturn37view1turn37view2  
13. Chrome for Developers：**Native messaging / chrome.debugger** —— 扩展桥接本地宿主与受限 CDP。citeturn30view0turn31view0  
14. GitHub Repo：**BrowserMCP/mcp、microsoft/playwright-mcp、browserbase/stagehand、browser-use/browser-use** —— 你最应该借鉴的开源实现样本。citeturn22view1turn9view11turn22view3turn39view0  
15. 学术论文：**WebArena / VisualWebArena / OSWorld / Reflection-Based Memory For Web Navigation Agents** —— 页面理解、长轨迹、反思记忆的研究基础。citeturn27search1turn27search2turn28search4turn28search15

综合判断，**最值得你现在就开始做的版本**是：本地优先的 UBA，GitHub 用 GitHub App/OAuth + API 主驱动，X 用 PKCE + API 主驱动，BrowserMCP/Playwright CDP 作为真实浏览器补位层，Page Understanding Graph + Action Memory 作为稳定性核心，2FA/captcha 一律人工接管，所有敏感写动作默认审批。这个版本既足够强，也足够像人，而且最有机会开源后获得真正的开发者信任。citeturn9view4turn9view5turn13view1turn12view2turn22view1turn37view2turn28search15turn41view1