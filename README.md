# 项目级通用记忆模板

这套模板不依赖后台服务、MCP 或 Hook。记忆以 Markdown 文件保存在项目目录中，跟随项目一起复制、备份和交接。

## 兼容哪些智能体

原则上，只要智能体支持项目级 Markdown 指令文件，并且能够读取和写入项目目录中的文件，就可以使用这套记忆模板。

项目指令文件叫什么并不重要，例如 `AGENTS.md`、`CODEBUDDY.md`、`CLAUDE.md`、`GEMINI.md`，或者其他智能体使用的项目规则 Markdown。只需在它会自动读取的项目指令文件中加入对 `MEMORY_RULES.md` 的引用即可。

因此，本模板不绑定某个智能体，也不要求安装专用插件；CodeBuddy、Codex、Claude Code、Gemini、Antigravity、Orca、pi，以及其他具备上述能力的智能体都可以共用同一套项目记忆。

## 使用方法

1. 将本目录中的 `MEMORY_RULES.md` 和 `memory/` 复制到目标项目根目录（如需离线看板，一并复制 `打开记忆页面.cmd`、`scripts/` 和 `viewer/`）。
2. 打开 `ENTRY_SNIPPETS.md`，把对应片段追加到项目已有的 `AGENTS.md`、`CODEBUDDY.md`、`CLAUDE.md`、`GEMINI.md` 中。
3. 保留各入口文件原有内容；不需要用模板覆盖它们。
4. （可选）将 `skills/memory-handoff/` 和 `skills/memory-consolidate/` 复制到智能体识别的 Skill 目录（如 `.codebuddy/skills/`、`.claude/skills/`、`.agents/skills/`），收工或切换智能体前直接触发“**执行记忆交接**”，每周触发“**提炼记忆**”防止上下文膨胀。
5. 以后若要调整记忆规则，只修改项目根目录的 `MEMORY_RULES.md`。

每次新会话会使用一个统一的“工作记录 ID”关联当前状态、决定、事实和历史日志。智能体能够获取软件原生会话 ID 时也会记录，便于进一步追溯。

## 记忆查看页面

Windows 用户双击 `打开记忆页面.cmd`，程序会读取当前项目最新的 `memory/`，生成 `memory-viewer.html` 并自动打开。生成过程不启动后台服务，页面打开后可以断网使用。

页面提供：

- 当前目标、决定数量、事实数量和最近会话总览。
- 当前状态、重要决定、已验证事实和历史时间线（同时兼容按天 `YYYY-MM-DD.md` 与按月 `YYYY-MM.md` 日志）。
- 全文搜索，可搜索普通文字、文件路径、工作记录 ID 和原生会话 ID。
- 点击工作记录 ID，集中查看同一次会话在不同记忆文件中的相关记录。

页面只读，不会修改或删除记忆文件。每次双击都会重新生成，因此显示的是启动时最新的记忆内容。`memory-viewer.html` 是本机生成文件，不会提交到 Git。

如果页面生成失败，启动窗口会保留并显示错误。请确认项目中同时存在 `memory/`、`scripts/build-memory-viewer.ps1` 和 `viewer/template.html`。

## 复制后的结构

```text
项目根目录/
├─ AGENTS.md              # 由你维护，只添加记忆入口片段
├─ CODEBUDDY.md           # 由你维护，只添加记忆入口片段
├─ CLAUDE.md              # 由你维护，只添加记忆入口片段
├─ GEMINI.md              # 由你维护，只添加记忆入口片段
├─ MEMORY_RULES.md        # 所有智能体共用的记忆规则
├─ 打开记忆页面.cmd       # Windows 一键生成并打开页面
├─ scripts/
│  └─ build-memory-viewer.ps1
├─ viewer/
│  └─ template.html
├─ skills/                # 可选：复制到各智能体的 skills 目录
│  ├─ memory-handoff/SKILL.md
│  └─ memory-consolidate/SKILL.md
├─ memory-viewer.html     # 自动生成，不提交到 Git
└─ memory/
   ├─ README.md
   ├─ current.md          # 实时交接板（含交接状态与当前分支）
   ├─ decisions.md
   ├─ facts.md
   ├─ history/
   │  ├─ README.md
   │  └─ YYYY-MM-DD.md    # 按天日志（或 YYYY-MM.md 按月日志）
   └─ archive/            # 定期归档目录，默认不自动加载
      └─ README.md
```
