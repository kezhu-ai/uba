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