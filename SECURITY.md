# Security Policy

> **UBA(Universal Browser Brain)安全策略**
>
> 本文件说明如何报告 UBA 的安全漏洞、我们承诺的响应 SLA,以及**不允许的用途**。如果你打算把 UBA 用在 production 或对外服务,请先读完整文件。

---

## Table of Contents

- [Supported Versions](#supported-versions)
- [Reporting a Vulnerability](#reporting-a-vulnerability)
- [Response Time SLA](#response-time-sla)
- [Prohibited Uses](#prohibited-uses)
- [Approval Policy Defaults](#approval-policy-defaults)
- [Privacy & Data Handling](#privacy--data-handling)
- [Disclosure Policy](#disclosure-policy)
- [Recognition](#recognition)

---

## Supported Versions

UBA 处于 **0.1.x Beta** 阶段,我们对以下版本提供安全更新:

| Version | Supported | Notes |
|---|---|---|
| **0.1.x**(latest minor) | ✅ Active | 主分支 + 最新 release |
| **0.1.0** | ⚠️ Critical-only | 同 0.1.x 系列内仅给 critical CVE |
| **< 0.1.0** | ❌ End-of-life | 无 backport |

> ⚠️ **Beta 警告**:UBA 0.1.x 是早期版本,**核心架构稳定前不推荐用于 production**。生产部署请用 GitHub Release 的最新 tag,并订阅 [GitHub Security Advisories](https://github.com/uba-agent/uba/security/advisories)。

### 版本支持策略

- 跟随 [Semantic Versioning 2.0](https://semver.org/)。当前 `0.1.x`:`0.1.y` z-stream 给 security/critical bug。
- **进入 1.0 前**:`x.0.0` 之间可能有不兼容变更(走 RFC 流程,详见 [CONTRIBUTING.md](CONTRIBUTING.md) § RFC 流程)。
- **进入 1.0 后**:LTS 概念会被引入,届时此表更新。

---

## Reporting a Vulnerability

### 🚨 紧急渠道

**请勿** 在 GitHub public issue / discussion / PR 中报告安全漏洞。

我们提供两条私密渠道,按优先级使用:

### 渠道 1:加密邮件(推荐)

```
To:      security@uba-agent.dev
Subject: [SECURITY] <简短描述>
PGP Key: 0xDEADBEEF  (见下方密钥指纹)
```

我们会在 **48 小时内** 用 PGP 加密回复确认收到,即使无技术细节。

#### GPG Public Key

```
Key ID:      0xDEADBEEF12345678  ← 占位,实际密钥见 ./keys/security-pub.asc
Fingerprint: XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX XXXX  ← 占位
Algorithm:   Ed25519
Created:     2026-07-19
Expires:     2028-07-19

# 验证方式 1:GitHub commit 签名
git log --show-signature

# 验证方式 2:keys.openpgp.org
gpg --auto-key-locate nodefault,wkd --locate-keys security@uba-agent.dev

# 验证方式 3:keyserver.ubuntu.com
gpg --keyserver keyserver.ubuntu.com --recv-keys 0xDEADBEEF12345678
```

> ⚠️ **占位说明**:上述 `0xDEADBEEF` / `XXXX XXXX` 是占位。**首次正式发布前** 会替换为真实 key,密钥会同步上传到:
> - `keys.openpgp.org`
> - `keyserver.ubuntu.com`
> - GitHub `security-pgp-public-key`(GitHub Security Advisories 集成)
> - 本仓库 `keys/security-pub.asc`

### 渠道 2:GitHub Security Advisories(最推荐)

直接开 [private security advisory](https://github.com/uba-agent/uba/security/advisories/new):

1. 点 "New draft security advisory"
2. 填 Title / Description / 复现步骤 / 影响范围
3. **提交后只对 maintainer 可见**,直到我们公开
4. 如果 PGP 不可用,这是首选

### 必须包含的信息

请尽量提供以下:

- **漏洞类型**(XSS / RCE / 信息泄露 / bypass approval / 认证问题 / 其它)
- **影响范围**(哪个版本 / 哪个组件 / 触发条件)
- **复现步骤**(PoC 代码 / 命令)
- **影响评估**(机密性 / 完整性 / 可用性 影响级别)
- **是否已公开披露**(Coordinated Disclosure 状态)
- **是否希望致谢**(详见 [Recognition](#recognition))

### 我们**不会**做什么

- ❌ 不会因为负责任的报告而对你采取法律行动
- ❌ 不会把漏洞"延期"超过披露窗口(90 天)
- ❌ 不会在修复前公开你的报告内容
- ❌ 不会泄露 reporter 身份(除非你明确同意致谢)

参考:我们遵循 [Coordinated Vulnerability Disclosure 3.0](https://www.first.org/cvss/) 与 [CVE Numbering Authority](https://cveform.mitre.org/) 流程。

---

## Response Time SLA

我们承诺以下响应时间(工作日 = 周一至周五,UTC+8):

| 阶段 | 时间 | 触发动作 |
|---|---|---|
| **Acknowledgment** | ≤ 48 小时 | 邮件回执 + 创建 GitHub Security Advisory |
| **Initial Triage** | ≤ 5 工作日 | 严重程度评级(CRITICAL/HIGH/MEDIUM/LOW)+ 复现确认 |
| **Status Update** | 每 7 天 | 进度通报(直到修复完成) |
| **Fix & Disclosure** | 见下表 | 协调披露 |

### 严重程度与修复 SLA

基于 [CVSS v3.1](https://www.first.org/cvss/calculator/3.1) 评分:

| Severity | CVSS Score | 公开披露窗口 | 修复目标 |
|---|---|---|---|
| **CRITICAL** | 9.0 - 10.0 | ≤ 24 小时 | ≤ 7 天 |
| **HIGH** | 7.0 - 8.9 | ≤ 7 天 | ≤ 30 天 |
| **MEDIUM** | 4.0 - 6.9 | ≤ 30 天 | ≤ 90 天 |
| **LOW** | 0.1 - 3.9 | ≤ 90 天 | 下一个 release |

> 📌 **"公开披露窗口"= 我们承诺的最晚披露时间**;若 reporter 同意,可提前协调。

### 紧急豁免(Out-of-band)

周末 / 节假日发生的 CRITICAL 漏洞,会触发 on-call 流程,不影响 ≤ 24 小时 SLA。

---

## Prohibited Uses

> 🚨 **以下用途被明确禁止,违反将导致责任自负并可能被法律追究。**

### 1. Credential Stuffing(撞库)

- 用 UBA + 已知泄露账密批量登录第三方站点 ❌
- 用 UBA 自动化尝试密码组合 ❌

### 2. 批量账户创建 / Fake Account

- 自动化注册大量虚假账户(社交平台 / 电商 / 论坛)❌
- 养号 / 刷关注 / 刷收藏 / 刷粉丝 ❌

### 3. 未授权金融操作

- 用 UBA 绕过银行 / 支付平台的反欺诈风控 ❌
- 自动转账 / 自动开卡 / 自动借贷(非平台官方 API)❌
- 套现 / 洗钱链路的一环 ❌

### 4. 绕过 ToS / 反爬

- 故意规避网站的 robots.txt / rate limit / 验证码 ❌
- 批量抓取网站内容到转售层(crawling-as-a-service)❌
- 绕过 Cloudflare / DataDome / Akamai 等正常部署的反爬 ❌

> 💡 **注意**:UBA 的 stealth provider 是为了**让真人风格的 agent 流畅访问**,不是为了规避网站合法反爬。具体平台 ToS 是用户责任,详见 [Privacy § 平台 ToS 责任](privacy--data-handling)。

### 5. 骚扰 / DoS

- 自动发私信 / 评论骚扰特定用户 ❌
- 自动下单占库存(黄牛) ❌
- DoS / DDoS 协同 ❌

### 6. 隐私 / 监控违规

- 未经同意抓取个人隐私数据 ❌
- 跨境数据搬运到无 GDPR 等保护司法区 ❌
- 任何违反 [GDPR](https://gdpr-info.eu/) / [CCPA](https://oag.ca.gov/privacy/ccpa) / [PIPL](https://www.reuters.com/world/china/what-chinas-new-personal-data-protection-law-2021-11-01/) 的行为 ❌

### 7. 违法 / 不道德

- 任何违反你所在司法区法律的用途 ❌
- 用 UBA 配合欺诈 / 钓鱼 / 社会工程 ❌

> **维护者保留**:对违反上述条款的 fork / 部署,**拒绝** 提供安全更新(尽管代码是 Apache-2.0,但合理拒绝服务是常见的合规实践)。

---

## Approval Policy Defaults

UBA 的核心安全承诺之一是 **Approval Policy**:**高风险动作默认需要人类确认**。

### 默认 require-approval 的动作清单

| 类别 | 例 | 默认 |
|---|---|---|
| **认证 / 凭证** | 登录 / 改密码 / 2FA | ✅ Always require |
| **支付 / 金融** | 下单 / 转账 / 充值 | ✅ Always require |
| **通信外发** | 发邮件 / 发私信 / 发评论 | ✅ Always require |
| **表单提交** | 注册 / 订阅 / 评价 | ⚠️ Per-domain 设置 |
| **数据删除** | delete_storage / clear_memory | ✅ Always require |
| **memory recall 跨域** | 跨站点读历史数据 | ⚠️ 用户首启时审批 |
| **普通浏览动作** | click / type / scroll | ❌ Default allow |

### 如何配置(用户级)

```python
# uba/core/policy.py(架构示意)
class ApprovalPolicy:
    RISKY_DOMAINS = [
        "*.gov.cn",      # 政府
        "*.bank*",       # 银行
        "*.medical*",    # 医疗
        "*.payment*",    # 支付
    ]
    # ...
```

用户在第一次启动 UBA 时:

1. 会看到 **approval policy bootstrap wizard**
2. 可以选 3 个 preset:`strict` / `balanced` / `lenient`
3. 可以加 domain-specific 规则(白/黑名单)
4. 任何被改的默认值都**写日志**到 `~/.uba/policy.log`

### Domain Allowlist / Denylist 默认

| 类别 | 默认 | 可改 |
|---|---|---|
| 政府 `.gov.*` | ❌ Deny | 仅 admin 改 |
| 银行 `.bank*` | ❌ Deny | 仅 admin 改 |
| 医疗 `.medical*` | ❌ Deny | 仅 admin 改 |
| 金融交易平台 | ❌ Deny | 用户改 |
| 其它 | ✅ Allow | 用户改 |

> 💡 **设计原则**:默认尽量严,但**允许用户主动打开**(避免变成"用户必须绕开安全"才有用)。

### Approval Loop

```text
用户 goal → Brain Engine 生成 action_plan
  ↓
对每个 action:
  ↓ 是高风险
    ↓
  ┌────────────────┐
  │ require approval│
  └───────┬────────┘
          ↓
  用户 confirm / deny / takeover
          ↓
  act → reflect → remember
```

---

## Privacy & Data Handling

### Local-First by Default

UBA 默认**不上传任何数据**:

- ✅ 所有 memory 默认存 `~/.uba/memory.db`(SQLite)+ `~/.uba/embeddings/`(LanceDB,可选)
- ✅ 浏览器 profile 存 `~/.uba/profiles/<session>/`(如开本地 profile 复用)
- ✅ **不上传 telemetry / crash report**(除非用户主动启用)
- ❌ 不给官方 / 任何第三方"打电话"
- ⚠️ **唯一例外**:你配的 LLM API 调用(OpenAI / Anthropic / 自部署)— **这是用户主动配的**

### 浏览器 Profile 只读快照

> 🛡️ **关键安全设计**:UBA 用**只读快照**而非直接复用你的本地 Chrome profile。

具体行为:

- 当用户开启 "use existing Chrome profile":
  1. UBA 在 `~/.uba/profiles/<session>/` 创建一个**只读快照**
  2. 不会直接写用户原始 profile
  3. 写入(sync)只发生在用户明确触发"sync back"操作时
  4. 任何会话期 cookie 写入只到 snapshot,不影响主 profile

```
~/.uba/profiles/<session-id>/
├── Cookies              # 副本
├── Login Data           # 副本
├── History              # 副本
└── ...                  # 完整快照,但默认只读
```

### 敏感字段不进 Memory Retrieval

设计原则:

- **凭证字段**(password / token / api_key)**不写入** memory table
- **cookie / session token** 在 recall 时被过滤(policy 在 `uba/memory/recall.py`)
- **敏感表单输入**(如密码框的值)在 extract 时**自动 mask**
- 用户可以一键清空某站点记忆:`uba forget --site zhihu.com`

### 数据删除

| 操作 | 命令 | 验证 |
|---|---|---|
| 删某站点记忆 | `uba forget --site <domain>` | 写 `policy.log` |
| 删整 session | `uba sessions rm <session-id>` | 写 `policy.log` |
| 删全库 | `uba forget --all` | 弹 confirmation |
| 浏览器 profile | `uba profile rm <session-id>` | 弹 confirmation + 是否同步回 |

### 用户责任

- 平台 ToS 是**用户责任**。UBA 是中立 tool,你用它做什么由你负责。
- 中国 PIPL / 欧盟 GDPR / 加州 CCPA 等数据法规,用户在数据收集 / 跨境传输前需自评。

---

## Disclosure Policy

### 协调披露(Coordinated Disclosure)

我们遵循 **90 天默认披露窗口**(从我们确认报告起算):

1. **Day 0**:Reporter 报告
2. **Day 7**:Maintainer 确认 + 复现 + 评估严重度
3. **Day 14**:修复 commit 进 main(若可能)
4. **Day 30-90**:与 reporter 协调发布日期
5. **Day ≤ 90**:发布 GitHub Security Advisory + CVE 申请
6. **Day + 1**:CHANGELOG / release notes 同步公开

### 致谢(Recognition)

如果 reporter 同意被致谢,我们会在以下位置公开致谢:

- GitHub Security Advisory 致谢段
- `SECURITY_ACKNOWLEDGEMENTS.md`(可选,本仓库内)
- 项目官网 / 博客(如适用)

致谢内容仅含 name / handle,不泄漏具体漏洞技术细节。

### 拒绝披露

如果 reporter 选择**不披露**且漏洞被修复,我们尊重选择,不强制公开。

---

## Out of Scope

以下**不在**本 SECURITY.md 范围(请用其它渠道):

- 平台 ToS 争议(用平台官方客服)
- UBA 自身**没有**包含的服务(如:我们不发布 GUI 客户端,你装的是开源版)
- 报告版本早已 EOL 的 bug

---

## 安全更新订阅

- 📧 **邮件列表**:`uba-security-announce@uba-agent.dev`(低流量,只发 critical)
- 🐙 **GitHub Watch**:点 Watch → Custom → Releases / Security advisories
- 🔔 **RSS**:[Security Advisories Feed](https://github.com/uba-agent/uba/security/advisories.atom)

---

## 中文版摘要

> 安全 = 双向承诺。
>
> 我们承诺 48 小时回执、90 天披露窗口、CRITICAL 7 天修复。
>
> 你承诺:不用于撞库、不批量注册、不绕过 ToS、不用于违法 / 欺诈 / 骚扰。
>
> 隐私 = 本地优先。Memory / Profile 默认本地,浏览器 profile 只读快照,敏感字段不出 recall。
>
> Approval = 高风险动作默认停下,等人类点头。

---

## 参考

- 📖 [README](README.md) — 项目定位
- 🤝 [CONTRIBUTING.md](CONTRIBUTING.md) — 贡献流程
- 🤝 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) — 社区准则
- 📋 [Issue Tracker](https://github.com/uba-agent/uba/issues) — 非安全问题
- 🔐 [Security Advisories](https://github.com/uba-agent/uba/security/advisories) — 已公开漏洞
- 📧 **安全邮箱**:`security@uba-agent.dev`
- 🔑 **GPG Key**:`keys/security-pub.asc`(占位)

---

**最后更新**:2026-07-19,基于 UBA v0.1.x Beta 阶段制定。
