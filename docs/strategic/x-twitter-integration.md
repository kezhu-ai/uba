# UBA × X(Twitter)集成分析

**日期**: 2026-07-19(基于 X API v2 当前状态)
**作者**: UBA 团队

---

## TL;DR

| 选项 | 成本/月 | 可发推? | 适合 UBA? |
|---|---|---|---|
| **A. X API Free** | $0 | ❌ | ❌ 只能读 |
| **B. X API Basic** | $100 | ✅ 50 writes/24h | ⚠️ 个人号勉强够 |
| **C. X API Pro** | $5000 | ✅ | ❌ 太贵 |
| **D. 第三方 SaaS**(Buffer / Hootsuite) | $10-50/月 | ✅ | ✅ 间接 |
| **E. 不集成** | $0 | ❌ | ✅ **推荐 v0.1** |

**v0.1 推荐**: 只做 **选项 A(只读)** —— 搜索 + 查 timeline + 查推文详情。**不集成发推**。
**v0.2+**: 用户自己决定要不要花 $100 升级到 Basic。

---

## X API v2 详细成本(2026-07)

来源: https://developer.twitter.com/en/portal/products

| 套餐 | 月费 | Read(POST /2/tweets/search/recent) | Write(POST /2/tweets) | Likes | Search Full-archive |
|---|---|---|---|---|---|
| **Free** | $0 | 1500 tweets/月 | ❌ 不支持 | ❌ | ❌ |
| **Basic** | $100 | 3000 tweets/月 | 50 writes/24h | 50 24h | ❌ |
| **Pro** | $5000 | 1,000,000 tweets/月 | 100,000 writes/24h | 1000 24h | ✅ |
| **Enterprise** | 协商 | 协商 | 协商 | 协商 | ✅ |

**X 2023 起涨价**: Free tier 不发推,要发推最低 Basic $100/月。
**X 2024 起对 personal automation 收紧**: 违反 ToS = 永久封号,无申诉。

---

## ToS 风险

X ToS 明确禁止:
- 自动化发大量相同/相似推文
- 跨账号管理(养号)
- 自动 DM / 骚扰
- 绕过 rate limit
- 用假账号发推

**违反** = 永久封号 + 关联账号全封 + API key 失效。

---

## UBA 的真实情况

UBA 走 **Brave/Claude/任何 AI agent** 的角度,跟 X 的 personal automation 规则有冲突。X **明确**反对:
- 自动化 "X-like-with-X-using-AI" 行为
- 用 bot 大量发推
- 跨多个 agent 同步操作

**底线**: X 不喜欢 "AI agent 用我的账号发推" 这种模式。

---

## 我们 UBA 怎么做(技术能力)

uba/integrations/twitter.py 已经写好了 3 个工具:
- `uba_twitter_search(query, max_results)` — Free API 即可
- `uba_twitter_user_timeline(username, max_results)` — Free API 即可
- `uba_twitter_post(text, confirm=False)` — **需要 Basic $100/月**

**关键设计**: `post_tweet(confirm=False)` 默认只 **预览**,**不真发**。Claude Agent 必须显式 `confirm=True` 才发。

这是 **Approval Policy** 的具体应用:
- 高风险动作 → 默认不执行
- 需要用户显式 confirm

---

## 给你(项目维护者)的 3 个选择

### 选项 1:什么都不集成(强烈推荐 v0.1)

- 跳过 X 集成
- 用户用 Claude Code + UBA 读 X(自由层)
- 不发推
- 0 成本
- 0 风险

**适合**:大多数用户,包括 v0.1 启动

### 选项 2:只读集成(Free API,v0.1 可选)

- 实现 `uba_twitter_search` / `uba_twitter_user_timeline` / `uba_twitter_get_tweet`
- 凭据只用 Bearer Token(用户自己申请 Free)
- Claude Agent 能搜推文、查 timeline、查 user 信息
- 不能发推

**适合**:做调研、市场分析、用户研究

**实施**:
- 用户去 https://developer.twitter.com/ 申请 Free app
- export `X_BEARER_TOKEN=...`
- UBA 自动读 env,工具激活
- 0 成本

### 选项 3:完整集成(Basic API,v0.3+)

- 选项 2 + 加 `uba_twitter_post`
- 用户花 $100/月
- Claude Agent 能发推,但默认 `confirm=False`
- 高风险动作明确提示

**适合**:确实要 AI agent 发推的少数用户

---

## 我们现在的实际选择

uba/integrations/twitter.py 已写好,**默认不注册**到 MCP server。要激活需要:

1. 用户自己 export `X_BEARER_TOKEN`(只读)
2. 用户改 server.py 加 3 个 `@mcp.tool()` 装饰器
3. 重启

**这给了用户**:
- v0.1 默认无 X 集成(干净)
- v0.1+ 用户自己 enable(无需新发布)

---

## 给 UBA 用户的实操建议

1. **99% 用户不需要 X 发推**,用 Free 层的 search/timeline 足够
2. **如果你真要发推**,花 $100/月 Basic,**显式 confirm**,**单账号低频**(每天 < 10 条)
3. **绝对不要**:
   - 跨账号用 UBA 批量发
   - 写 bot 用 UBA 跨平台同步
   - 用 X 推文做 UBA 的训练数据(违反 X ToS)
   - 用 UBA 模拟真人活动(养号)

---

## 来源

- X API 文档: https://developer.twitter.com/en/docs/twitter-api
- X API 价格: https://developer.twitter.com/en/portal/products
- X ToS: https://twitter.com/en/tos
- tweepy Python SDK: https://github.com/tweepy/tweepy