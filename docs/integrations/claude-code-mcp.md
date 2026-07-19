# UBA × Claude Code 集成指南

5 分钟把 UBA 接到 Claude Code,让 Claude Agent 能用 MCP 工具看页面、点按钮、记经验。

## 1. 装 UBA

```bash
# 方式 A:从 GitHub 装(发布后)
uv tool install uba-agent

# 方式 B:从本机源码装(开发模式)
git clone https://github.com/uba-agent/uba.git D:/0000_agent/uba
cd D:/0000_agent/uba
uv sync
```

## 2. 验证 UBA 跑通

```bash
cd D:/0000_agent/uba
uv run uba-server --help
# 应该列出 --transport / --host / --port 选项
```

## 3. 配置 Claude Code MCP

编辑 `~/.claude/mcp.json`(没有就创建):

```json
{
  "mcpServers": {
    "uba": {
      "command": "uv",
      "args": [
        "--directory",
        "D:\\0000_agent\\uba",
        "run",
        "uba-server"
      ],
      "env": {
        "UBA_HEADLESS": "false",
        "UBA_STEALTH": "true",
        "UBA_PROFILE": "default"
      }
    }
  }
}
```

**注意**:
- `D:\\0000_agent\\uba` 路径要双反斜杠(Windows + JSON 转义)
- 如果 `uba-server` 已在 PATH(uv tool install 之后),可以省略 `--directory`

## 4. 重启 Claude Code,确认 UBA 工具加载

启动 Claude Code 后,问它:

```
"列出你有哪些 UBA 工具"
```

应该看到 13 个工具(browse_navigate / browse_snapshot / browse_click / browse_type / browse_screenshot / browse_extract / browse_sessions / browse_solve_captcha + uba_observe / uba_plan / uba_act / uba_reflect / uba_recall)。

## 5. 第一次试

在 Claude Code 里说:

```
"用 uba 打开知乎 https://www.zhihu.com,告诉我页面有哪几个核心元素"
```

Claude 会:
1. 调 `uba_observe` → 跳转到知乎 + 拿 page.json + 召回历史
2. 调 `uba_plan` → 推荐 primary_actions
3. 调 `browse_snapshot` → 返回 a11y tree 给 LLM 看

## 6. 完整工作流示例(一次"打开知乎查热榜"任务)

```
"用 uba 抓知乎热榜前 10 条标题"
```

Claude 会自动:
1. `browse_navigate("https://www.zhihu.com/hot")`
2. `browse_snapshot()` → 拿 page.json
3. `uba_plan()` → 看到 entities 列表(链接、文本、按钮)
4. `browse_extract(schema={...})` → 按 LLM 决策的结构化提取
5. `uba_reflect()` → 写 episodic memory
6. 下次访问知乎 → `uba_recall(site="zhihu.com")` → 拿到上次的记忆

## 7. 接 X/Twitter(可选)

X API 集成需要 4 个凭据。**所有凭据走环境变量,绝不放代码里**。

```bash
# 1) 申请 X Developer 账号:https://developer.twitter.com/
# 2) 创建 app + 拿 4 个 key
# 3) export(放到 ~/.bashrc 或 Windows 环境变量)
export X_API_KEY=xxx
export X_API_KEY_SECRET=xxx
export X_ACCESS_TOKEN=xxx
export X_ACCESS_TOKEN_SECRET=xxx
export X_BEARER_TOKEN=xxx   # 仅读可选
```

⚠️ **强烈建议**: Basic API $100/月起步,只读 Free 层有限。

集成后的 3 个新工具(只在你提供凭据后注册):
- `uba_twitter_search(query, max_results)`
- `uba_twitter_user_timeline(username, max_results)`
- `uba_twitter_post(text, confirm=False)` — 需显式 confirm

## 8. 故障排查

| 问题 | 解决方案 |
|---|---|
| 工具没显示 | 检查 `~/.claude/mcp.json` 路径,`uv run uba-server` 能跑 |
| Chromium 启动失败 | `uv run patchright install chromium` |
| Memory 写入失败 | 检查 `~/.uba/` 目录权限 |
| X 集成报"X API 凭据缺失" | export 4 个 env 变量 |
| Agent 拒绝执行高风险动作 | 默认 approval policy,需要 confirm |

## 9. 卸载

```bash
uv tool uninstall uba-agent
# 或:删除 ~/.claude/mcp.json 里的 uba 配置
```

## 10. 实战验证(verified 2026-07-19)

这一节是真实跑通的命令序列,不是文档占位。把 uba 装好之后,按下面顺序走一遍,确认整条链路活着。

### 10.1 跑 e2e 测试

```bash
# 进项目
cd D:/0000_agent/uba

# 默认:跑 unit(应该全绿,60+ passed)
uv run pytest tests/unit/

# 跑 e2e(需要 patchright chromium + 网络)
uv run pytest tests/e2e/ -v
# 或:uv run pytest -m e2e

# 跑全部(无 marker 过滤)
uv run pytest
```

e2e 测试会自动 skip 的情况:
- patchright 没装 → skip + 提示 `uv add patchright`
- chromium 没装 → skip + 提示 `uv run patchright install chromium`
- 断网 → skip + 提示 `network unreachable`
- 目标站触发 captcha / 反爬 → skip(不崩 unit)

### 10.2 完整 `~/.claude/mcp.json`(Windows)

```json
{
  "$schema": "https://json.schemastore.org/claude-code-mcp.json",
  "mcpServers": {
    "uba": {
      "command": "uv",
      "args": [
        "--directory",
        "D:\\0000_agent\\uba",
        "run",
        "uba-server"
      ],
      "env": {
        "UBA_HEADLESS": "false",
        "UBA_STEALTH": "true",
        "UBA_PROFILE": "default",
        "UBA_LOG_LEVEL": "INFO"
      }
    }
  }
}
```

Mac / Linux 把 `D:\\0000_agent\\uba` 改成 `/Users/you/code/uba`(注意 JSON 转义 —— Linux 也用 `/`)。

### 10.3 启 Chrome 远程调试(CDP attach)

uba v0.2 默认走 patchright 自启 headless chromium,如果你想 attach 到**自己已有的 Chrome**(比如想用现成的登录态、装好的插件):

**Windows(命令提示符 / PowerShell)**:
```cmd
"C:\Program Files\Google\Chrome\Application\chrome.exe" ^
  --remote-debugging-port=9222 ^
  --remote-debugging-address=0.0.0.0 ^
  --user-data-dir="%LOCALAPPDATA%\uba-chrome-profile"
```

**macOS**:
```bash
/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome \
  --remote-debugging-port=9222 \
  --user-data-dir="$HOME/Library/Application Support/uba-chrome-profile"
```

**Linux**:
```bash
google-chrome \
  --remote-debugging-port=9222 \
  --user-data-dir="$HOME/.config/uba-chrome-profile"
```

启动后访问 `http://127.0.0.1:9222/json/version` 应返回 JSON,看到 `webSocketDebuggerUrl` 字段。

### 10.4 第一次 `uba_observe`(拿真实 page.json)

重启 Claude Code,然后说一句:

```
"用 uba_observe 打开 https://example.com,把 page.json 的 brief 贴给我看"
```

Claude 会调 `uba_observe(session_id='default', url='https://example.com')`,你应该看到类似输出:

```text
## PageObservation example.com (other)
URL: https://example.com/
Auth: unknown
Summary: example.com other 页(共 N 个交互元素,link×1,heading×1)

## Top entities
  @e1 link "More information..." (imp=0.62)
  @e2 heading "Example Domain" (imp=0.95)

## Primary actions
  click @e1 (conf=0.45)

## Risks: (none)
```

如果看到 `error: ...` —— 检查 patchright 装没装、chromium 装没装(`uv run patchright install chromium`)。

### 10.5 跑 `browse_with_goal` 完整任务

`browse_with_goal` 是高阶工具,LLM 自主跑 navigate → snapshot → click 闭环。

```
"用 browse_with_goal 帮我去 https://example.com 抓页面上所有 link 的文字"
```

Claude 会自动:
1. 调 `browse_with_goal(goal='抓页面上所有 link 的文字', url='https://example.com')`
2. 内部 navigate → snapshot → 把 page_json 给 LLM → LLM 决定 click 哪些
3. 调 `browse_extract(schema={...})` 结构化提取
4. 调 `uba_reflect` 写 episodic memory
5. 下次访问同一站 → `uba_recall(site='example.com')` 拿到上次的经验

完整 stdin/stdout 调试(不用 Claude Code):

```bash
# stdio 模式直接跑(打印每个 tool call)
cd D:/0000_agent/uba
uv run uba-server --transport stdio

# HTTP 模式(远程 / 多客户端)
uv run uba-server --transport http --port 8765
# 然后:curl -X POST http://127.0.0.1:8765/mcp -H "Content-Type: application/json" -d '{...}'
```

### 10.6 常见踩坑速查

| 现象 | 原因 | 解决 |
|---|---|---|
| 启动报 `ImportError: patchright` | 没装 | `uv add patchright && uv run patchright install chromium` |
| `error: chromium launch failed` | chromium 没下 | `uv run patchright install chromium` |
| example.com snapshot 返回 0 entity | page 还没渲染完 | 把 `wait_until` 改成 `networkidle`(默认) |
| zhihu.com 跳 captcha | 反爬 | 切 stealth + 关 headless(`UBA_HEADLESS=false`) |
| X/Twitter 报 `X_BEARER_TOKEN missing` | 没 export | `export X_BEARER_TOKEN=xxx` 后重启 server |
| agent 拒绝点 "确认支付" 按钮 | approval gate | 显式说"确认执行"或"skip" |
| `pytest` 找不到 asyncio_mode | 旧 pytest | `uv add 'pytest>=8'` 重 sync |