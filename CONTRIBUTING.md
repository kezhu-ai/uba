# Contributing to UBA — Universal Browser Brain

> **欢迎贡献 UBA!** UBA 是一个开源的 Browser Brain Runtime,目标是让 Claude、GPT 与任何 Agent 拥有**人类级网页感知、语义理解、长期浏览记忆与真实浏览器身份**。每一份贡献都在让这件事更接近。
>
> 本文件面向贡献者。请先读 [README.md](README.md) 理解项目定位,再读 [CLAUDE.md](CLAUDE.md) 了解架构约定。本项目遵循 [Contributor Covenant v2.1](CODE_OF_CONDUCT.md)。

---

## Table of Contents

- [三层贡献入口](#三层贡献入口)
- [开发设置](#开发设置)
- [测试要求](#测试要求)
- [PR 流程](#pr-流程)
- [Conventional Commits](#conventional-commits)
- [RFC 流程](#rfc-流程)
- [Code of Conduct](#code-of-conduct)
- [License](#license)

---

## 三层贡献入口

UBA 是按 **6 层架构** 设计的 Browser Brain Runtime:`Browser Core / Perception / Brain Engine / Planning / Reflection / Memory OS`。无论你从哪层入手,都能找到清晰的入口。

### 1. Provider / Plugin(浏览器后端 + LLM 适配)

适合:愿意加新浏览器后端、新 stealth plugin、或新 LLM 适配的人。

- **新增 Provider**:在 `uba/core/browser/providers/` 下新建文件,继承 `BaseProvider` Protocol。示例:Chrome CDP / Patchright / CloakBrowser / Camoufox / 远程 Browser(Browserless / Kernel / Browserbase)。
- **新增 Stealth Plugin**:在 `uba/core/stealth/` 下加 launch args、UA 轮换策略、指纹伪装模块。
- **新增 LLM Adapter**:`litellm` 已抽象,只在 Brain Engine 需要新 prompt template 时改 `uba/core/brain/prompts/`。

💡 **起步任务**:搜索 [`good first issue` 标签](https://github.com/uba-agent/uba/issues?q=is%3Aopen+label%3A%22good+first+issue%22)。

### 2. Site Playbook(站点结构经验贡献)

适合:对某个网站运营过 LLM agent、知道"哪些入口怎么登录、哪些 ref 怎么定位、哪些按钮常常误点"的人。

- 在 `uba/memory/playbooks/` 下加 YAML/Markdown 文件,文件名用 site domain(如 `zhihu.com.yaml`、`xiaohongshu.com.yaml`)。
- Playbook 字段:`site / login_strategy / primary_actions[] / risk_flags[] / common_pitfalls[] / agent_tips[]`。
- PR 时附 1 段 5 分钟录屏更好(证明这个 playbook 真的能跑)。

💡 **起步任务**:挑一个你常去的网站,贡献一份 Playbook v0.1。

### 3. Memory + Eval(基准 + 召回 + 反思逻辑)

适合:做过 IR / search / eval / agent benchmark 的人。

- **新增基准任务**:`benchmarks/tasks/` 下加 `task-NNN-short-name.yaml`,定义 goal / start_url / expected_outputs / pass_criteria。
- **改进 Recall**:`uba/memory/recall.py`(v0.1)或未来的 LanceDB 召回。
- **改进 Reflection**:`uba/core/reflection/`(v0.2)— diff 算法、failure cause 分类、retry 策略。

💡 **起步任务**:在 `benchmarks/` 下新加 1 个端到端任务 + golden answer。

---

## 开发设置

### 前置依赖

- **Python ≥ 3.11**(检查:`python --version`)
- **uv**(包管理器,必装):[安装指南](https://docs.astral.sh/uv/getting-started/installation/)

> 💡 项目用 [uv](https://docs.astral.sh/uv/) 而非 pip/poetry/conda。详见 [CLAUDE.md § 默认运行时](CLAUDE.md)。

### 克隆与安装

```bash
git clone https://github.com/uba-agent/uba.git
cd uba

# 同步所有依赖(生产 + dev + benchmark)
uv sync --all-extras

# 安装 Playwright/Patchright Chromium(UBA 用 Patchright 作为默认底层)
uv run patchright install chromium
```

> ⚠️ Windows 用户请用 `uv run ...`,不要激活 venv 后用裸 `python`。Linux/macOS 同理。

### 运行 MCP Server(本地自检)

```bash
# stdio 模式启动 MCP server
uv run uba-server

# CLI 模式
uv run uba open https://example.com
uv run uba snapshot
uv run uba click @e12
```

### 运行测试

```bash
# 全套测试
uv run pytest

# 跑单个文件
uv run pytest tests/test_snapshot.py -v

# 跑带 marker 的子集
uv run pytest -m "not slow"

# 看覆盖率
uv run pytest --cov=uba --cov-report=term-missing
```

### 代码风格

- **Linter**:`uv run ruff check .`
- **Formatter**:`uv run ruff format .`
- **Type check**:`uv run mypy uba/`
- **Pre-commit hook**(强烈推荐):

```bash
uv run pre-commit install
```

提交时会自动跑 `ruff check --fix` + `ruff format`。

---

## 测试要求

> 🚨 **新功能必须带测试。不接受"功能 PR + 后续再补测试"。**

### 测试层级

| 层级 | 工具 | 覆盖范围 | 速度 |
|---|---|---|---|
| **Unit** | pytest | Pydantic schema、Pure function、Provider 协议 mock | < 1s |
| **Integration** | pytest + pytest-playwright | Snapshot 生成、ref 解析、Memory 读写 | < 30s |
| **E2E** | pytest + 真实 Chromium | 端到端 browse 流程(需网络) | < 5min(可选) |

### 最低要求

- **新功能 PR 必须包含至少 1 个 unit test** + 1 个 integration test(若涉及 IO)。
- **Bug fix PR 必须包含至少 1 个 regression test**(先写失败用例,再 fix)。
- 公共 API 覆盖率 > 80%(用 `pytest --cov` 验证)。
- 测试文件命名:`tests/<module>_test.py` 或 `tests/test_<module>.py`。

### Page.json Schema 的特殊要求

`uba/core/page.py` 是项目核心 schema,任何字段变更必须:

1. **同时更新 schema 测试**(`tests/core/test_page_schema.py`)
2. **同时更新 golden snapshot**(`tests/fixtures/page_golden/`)
3. **注明 breaking vs additive**(commit 用 `feat!:` 或 `feat:` 区分)

---

## PR 流程

### 提交前 Checklist

照着下面这条清单逐项确认:

- [ ] `uv sync` 干净通过(无新冲突)
- [ ] `uv run pytest` 全绿
- [ ] `uv run ruff check .` 无错
- [ ] `uv run ruff format --check .` 无 diff
- [ ] `uv run mypy uba/` 无新 error
- [ ] 新功能有对应测试(至少 1 个 unit + 视情况 1 个 integration)
- [ ] README / CLAUDE.md / docs/ 如有变更已同步更新
- [ ] Conventional Commits 格式(见下)
- [ ] PR description 写清"做什么 / 为什么 / 怎么测"

### PR 模板(自动填)

PR 会自动套用 [`.github/PULL_REQUEST_TEMPLATE.md`](.github/PULL_REQUEST_TEMPLATE.md),包含 5 段:

1. **What**(改了啥,1-3 句)
2. **Why**(为什么改,引用 issue/link)
3. **How to test**(复现步骤,或 `pytest xxx` 路径)
4. **Breaking changes**(是/否 + 描述)
5. **Checklist**(把上面的复选清单再勾一遍)

### Review 要求

- **至少 1 个 reviewer 通过** 才能 merge。
- **涉及核心架构(页面/Brain/Memory/Planning/Reflection 5 层中任意一层)**,需要 **2 个 reviewer**。
- Reviewer 在 5 个工作日内会回应;超时可以 `@` 提醒。
- 改动 `page.json` schema 或 Memory 存储结构 → **必须** 通知 `@uba-agent-core`。

### Merge 策略

- **Squash and merge**(默认,用于 feature 分支)
- **Rebase and merge**(用于多 commit 历史清晰的)
- **禁止 force-push 到 main**

### CI 必须绿

PR 触发 CI(`.github/workflows/ci.yml`),跑:

- `uv sync`
- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run mypy uba/`
- `uv run pytest -m "not slow"`

CI 全绿 → 自动可 merge。

---

## Conventional Commits

本项目强约束使用 [Conventional Commits 1.0](https://www.conventionalcommits.org/zh-hans/)。

### 格式

```
<type>(<scope>): <subject>

<body>

<footer>
```

### Type 清单

| Type | 用途 | 示例 |
|---|---|---|
| `feat` | 新功能 | `feat(memory): add LanceDB semantic recall` |
| `fix` | Bug 修复 | `fix(snapshot): ref 解析超时导致 page 截断` |
| `docs` | 文档变更 | `docs(readme): 补 v0.2 LanceDB 集成步骤` |
| `test` | 仅测试变更 | `test(page): 加 page_type=form 的 golden` |
| `refactor` | 既不修 bug 也不加功能 | `refactor(brain): 拆 entity ranker 为 3 步` |
| `perf` | 性能优化 | `perf(snapshot): a11y tree 解析从 O(n²) → O(n)` |
| `chore` | 构建/CI/依赖杂项 | `chore(deps): bump fastmcp to 0.4.2` |
| `style` | 仅格式变更(空格/分号等) | `style: ruff format pass` |
| `revert` | 回滚 commit | `revert: feat(memory) LanceDB integration` |

### Scope 建议

对应 6 层架构:`browser / perception / brain / planning / reflection / memory`,加 `server / cli / docs / infra`。

### Breaking Change

破坏性变更用 `!` 或 footer `BREAKING CHANGE:`:

```
feat(page)!: page.json schema 加 memory_hooks[] 必填字段

BREAKING CHANGE: 所有 page.json 生成器必须填 memory_hooks,
否则下游 recall 报错。需配套 bumpsubject → uba/0.2.0
```

### Subject 写法

- 中文/英文均可,但项目以 **简体中文为主**(commit message 用中文,body 解释清楚)
- **不超过 50 个字符**(英文) / 25 个汉字(中文)
- 动词开头,不加句号
- 不用"优化 / 修复 / 重构"等空洞词;具体写"加什么 / 改哪里 / 解什么问题"
- 禁用咒词(每词连续出现 ≤ 2 次):"修复 bug" → 写具体内容

---

## RFC 流程

**大改动**(架构变化、breaking schema、新依赖、新 storage backend) → 必须先走 RFC。

### 流程

1. **创建 RFC**:在 `rfcs/` 下新建 `NNNN-short-title.md`(NNN 是序号,看下个可用号)
2. **用 [RFC 模板](rfcs/TEMPLATE.md)** 填写:背景 / 提案 / 设计 / 替代方案 / 兼容性 / 安全 / 开放问题
3. **开 Draft PR**:`docs(rfc): 提案 X`
4. **社区评审期**:≥ 7 天,至少 1 个 core maintainer 评论
5. **决议**:`accepted` / `rejected` / `withdrawn` / `postponed`,写进 RFC 头部状态
6. **实现**:合并后开 feature 分支实现,reference RFC 编号

### 何时需要 RFC

✅ **需要 RFC**:
- 新增 storage backend(如 SQLite → Postgres)
- page.json schema breaking change
- 新增 6 层架构顶层模块
- 引入新的重依赖(> 1MB wheel 或 OS-level)
- 改变 Approval Policy 默认值

❌ **不需要 RFC**:
- Bug fix
- 小功能增强(不破坏兼容性)
- 文档 / 测试
- 性能优化(无 API 变更)
- Provider 新增(只要实现 `BaseProvider` 协议)

---

## Code of Conduct

本项目遵循 [Contributor Covenant v2.1](CODE_OF_CONDUCT.md)。

简而言之:

- 用欢迎、包容的语言参与讨论
- 尊重不同经验水平、文化背景、身份认同
- 接受建设性批评,优雅地不同意
- 关注社区的最大利益
- 不容忍骚扰,任何违规将被项目维护者处理

违规请私下举报:`conduct@uba-agent.dev`。

---

## License

贡献到 UBA 即同意按 [Apache-2.0](LICENSE) 授权你的贡献。

⚠️ **关于 stealth 插件**:CloakBrowser / Camoufox 等 stealth provider 因其上游 license,放在 **独立插件仓库**(`uba-stealth-plugins`)。核心仓库保持 Apache-2.0 干净。这一切都在你贡献前需要知道。

---

## 中文版社区摘要

> UBA 是中文 + 英文双语社区。对话可以用中文,issue / PR 用中文或英文皆可。
>
> 贡献不分大小:错别字修正也是贡献。核心维护者看每个 PR。
>
> 入会路径:贡献 1 个 good first issue → 熟悉 6 层架构 → 升级为 reviewer → 未来可能进 core maintainer。

## 7 件透明承诺

1. **PR 7 天内必有回应**(工作日)
2. **Issue 3 天内必有分类**(bug/feature/question/needs-RFC)
3. **RFC 决议公开透明**,GitHub Discussions 留痕
4. **依赖升级有 deprecation notice**(至少 minor 版本)
5. **CI 跑在你 PR 上** 之前必须本地跑绿
6. **Breaking change 必须** 走 RFC
7. **安全漏洞走 SECURITY.md**,不公开 issue

---

## 参考链接

- 📖 [README](README.md) — 项目定位
- 🏗️ [CLAUDE.md](CLAUDE.md) — 架构 + 当前状态
- 🔒 [SECURITY.md](SECURITY.md) — 安全漏洞报告流程
- 🤝 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) — 行为准则
- 💬 [GitHub Discussions](https://github.com/uba-agent/uba/discussions) — 提问 / RFC 讨论
- 📋 [Issue Tracker](https://github.com/uba-agent/uba/issues) — bug 报告 / feature request

---

**感谢你愿意为 UBA 贡献。Made with care by the UBA community.**
