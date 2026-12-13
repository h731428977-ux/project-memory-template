# 会话历史记录格式

支持两种记录粒度（同一项目建议固定使用一种）：

- **按天日志（推荐高频开发、多智能体交接）**：`memory/history/YYYY-MM-DD.md`
- **按月日志（适合低频维护项目）**：`memory/history/YYYY-MM.md`

按以下格式在文件末尾仅追加（append-only）。工作记录 ID 必须填写；原生会话 ID 只能记录工具直接提供的值，无法获取时写“未提供”。

```md
## YYYY-MM-DD｜任务名称

- 工作记录 ID：YYYYMMDD-HHmmss-智能体名称
- 原生会话 ID：未提供
- 使用智能体：CodeBuddy / Codex / Claude Code / Gemini / Antigravity / 其他
- 完成内容：
- 验证方式及结果：
- 关键文件或路径：
- 形成的决定或事实：无 / 对应条目
- 遗留事项：无 / 具体内容
```

同一次会话写入 `current.md`、`decisions.md` 或 `facts.md` 时，使用完全相同的工作记录 ID，以便全文搜索、离线看板聚合和跨文件溯源。
