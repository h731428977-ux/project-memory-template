# 已验证事实

## Windows 启动方式

- 事实：PowerShell 5.1 可以按 UTF-8 读取中文 Markdown。
- 来源工作记录 ID：20260810-101500-codex
- 验证方式或来源：本机运行结果。
- 验证日期：2026-08-10
- 状态：已确认

## 浏览器安全样本

- 事实：下方内容必须作为文字展示，不得执行。
- 来源工作记录 ID：20260810-101500-codex
- 验证方式或来源：浏览器自动化验证。
- 验证日期：2026-08-10
- 状态：待确认

<script>window.__memoryViewerXss = true</script>

```powershell
Get-Content -Raw -Encoding UTF8 memory\facts.md
```
