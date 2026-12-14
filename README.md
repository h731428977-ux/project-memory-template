# 项目级通用记忆模板

这套模板不依赖后台服务、MCP 或 Hook。记忆以纯 Markdown 文件保存在项目目录中，跟随项目一起复制、备份、提交和多智能体交接。

## 兼容哪些智能体

原则上，只要智能体支持项目级 Markdown 指令文件，并且能够读写项目目录中的文件，就可以共用这套记忆模板。

入口文件名叫什么不重要（`AGENTS.md`、`CODEBUDDY.md`、`CLAUDE.md`、`GEMINI.md` 或其他工具自动读取的规则文件），只需在里面追加对 `MEMORY_RULES.md` 的引用即可。CodeBuddy、Codex、Claude Code、Gemini、Antigravity、Orca、pi 等工具均可直接接入并跨工具交接。

每次新会话使用统一的**工作记录 ID**（`YYYYMMDD-HHmmss-智能体名称`）关联当前状态、决定、事实和历史日志；工具可直接提供原生会话 ID 时一并记录，方便回溯。

---

## 新项目怎么用

### 方式 A：手动复制接入

1. **复制核心文件**：将本仓库中的 `MEMORY_RULES.md` 和 `memory/` 复制到新项目根目录。
   - 如需 Windows 双击离线看板，一并复制 `打开记忆页面.cmd`、`scripts/`、`viewer/`。
2. **添加入口片段**：打开 `ENTRY_SNIPPETS.md`，将对应片段追加到项目根目录的 `AGENTS.md`、`CODEBUDDY.md`、`CLAUDE.md`、`GEMINI.md`（若无则新建，已有则保留原内容直接追加）。
3. **配置 `.gitignore`**：将离线看板生成的本地文件加入忽略列表：
   ```gitignore
   memory-viewer.html
   memory-viewer.tmp.html
   memory-viewer.html.bak
   ```
4. **（可选）安装快捷 Skills**：将 `skills/memory-handoff/` 和 `skills/memory-consolidate/` 复制到你所用智能体的项目 Skill 目录（例如 `.codebuddy/skills/`、`.claude/skills/`、`.agents/skills/`）。
5. **后续调整规则**：只需修改项目根目录的 `MEMORY_RULES.md`，所有智能体同步生效。

### 方式 B：让 AI Agent 直接初始化

在新项目里打开任意智能体，直接发送：

```text
请参考 https://github.com/h731428977-ux/project-memory-template 的最新 main 分支，帮当前项目初始化项目记忆体系：
1. 复制 MEMORY_RULES.md、memory/、打开记忆页面.cmd、scripts/、viewer/、skills/ 到项目根目录。
2. 按 ENTRY_SNIPPETS.md 在项目入口文件（AGENTS.md / CODEBUDDY.md / CLAUDE.md / GEMINI.md，按需创建或追加）中加入记忆协议引用，保留原有内容。
3. 在 .gitignore 中忽略 memory-viewer.html、memory-viewer.tmp.html、memory-viewer.html.bak。
4. 将 skills/ 下的 memory-handoff 和 memory-consolidate 复制到当前智能体识别的 skills 目录。
5. 根据项目当前代码库现状，初始化写入第一版 memory/current.md（只写已确认的事实，不要编造）。
```

---

## 老项目怎么无损更新

新版完全兼容老版本的按月日志（`memory/history/YYYY-MM.md`）、`decisions.md` 和 `facts.md`。升级核心原则：**只覆盖规则与工具文件，绝对不要把整个 `memory/` 文件夹覆盖过去**。

### 升级文件对照表

| 处理方式 | 涉及文件 / 目录 | 说明 |
| :--- | :--- | :--- |
| **直接覆盖 / 新增** | `MEMORY_RULES.md`、`memory/README.md`、`memory/history/README.md`、`memory/archive/`、`打开记忆页面.cmd`、`scripts/`、`viewer/`、`skills/` | 纯规则、说明与只读工具，覆盖无风险 |
| **保留不动** | `memory/decisions.md`、`memory/facts.md`、`memory/history/YYYY-MM.md` | 已有数据完全保留；后续新日志可继续按月或改用按天 `YYYY-MM-DD.md` |
| **增量补充** | `memory/current.md`、`.gitignore`、`CODEBUDDY.md` | `current.md` 补充 `## 交接状态` 与 `## 当前分支`；`.gitignore` 忽略生成的 HTML |

### 方式 A：PowerShell 安全更新脚本（Windows）

先拉取本模板最新代码到本地，修改下方两行路径后在 PowerShell 运行（自动跳过已有数据文件）：

```powershell
$Template = "D:\templates\project-memory-template"
$Target   = "D:\你的老项目路径"

# 1. 更新规则与索引说明（不动 current / decisions / facts / 历史日志）
Copy-Item "$Template\MEMORY_RULES.md" "$Target\MEMORY_RULES.md" -Force
Copy-Item "$Template\memory\README.md" "$Target\memory\README.md" -Force
Copy-Item "$Template\memory\history\README.md" "$Target\memory\history\README.md" -Force

# 2. 补充归档目录、离线看板与通用 Skills
Copy-Item "$Template\memory\archive" "$Target\memory\archive" -Recurse -Force
Copy-Item "$Template\打开记忆页面.cmd" "$Target\" -Force
Copy-Item "$Template\scripts" "$Target\scripts" -Recurse -Force
Copy-Item "$Template\viewer" "$Target\viewer" -Recurse -Force
Copy-Item "$Template\skills" "$Target\skills" -Recurse -Force

# 3. 补充 .gitignore
$ignoreFile = "$Target\.gitignore"
$entries = @("memory-viewer.html", "memory-viewer.tmp.html", "memory-viewer.html.bak")
$existing = if (Test-Path $ignoreFile) { Get-Content $ignoreFile } else { @() }
foreach ($line in $entries) {
    if ($existing -notcontains $line) { Add-Content -Path $ignoreFile -Value $line }
}
```

运行后手动在 `memory/current.md` 的 `## 使用智能体` 下方补上 `## 交接状态` 与 `## 当前分支`，然后双击 `打开记忆页面.cmd` 验证原有历史数据正常显示即可。

### 方式 B：让 AI Agent 自动无损升级

在老项目里打开任意智能体，直接发送：

```text
请帮我把当前项目的记忆体系升级到 https://github.com/h731428977-ux/project-memory-template 的最新 main 版本，严格遵守以下要求：
1. 用最新版更新 MEMORY_RULES.md、memory/README.md、memory/history/README.md，并补充 memory/archive/、打开记忆页面.cmd、scripts/、viewer/ 和 skills/。
2. 严禁清空或重写现有的 memory/decisions.md、memory/facts.md 和 memory/history/ 下的已有日志。
3. 保留 memory/current.md 的现有内容，仅在“使用智能体”下方补充 `## 交接状态` 和 `## 当前分支` 两个字段并填入当前真实状态。
4. 在 .gitignore 中补充忽略 memory-viewer.html、memory-viewer.tmp.html、memory-viewer.html.bak。
5. 按需在入口文件（如 CODEBUDDY.md）补充记忆入口片段，并将 skills/ 下的两个 Skill 复制到当前智能体识别的 skills 目录。
完成后列出修改的文件清单。
```

---

## 日常配合与交接节奏

- **开工**：智能体自动读取 `MEMORY_RULES.md`、`memory/README.md` 和 `memory/current.md`，按需查阅 `decisions.md`、`facts.md` 与当天/当月日志（默认不扫全量历史与归档，省 Token）。
- **收工 / 切智能体 / 额度将尽**：直接说“**执行记忆交接**”（触发 `memory-handoff`），自动核对 Git 变更，更新 `current.md`、沉淀决定与事实，并追加当日 `memory/history/YYYY-MM-DD.md`。
- **每周或里程碑收尾**：直接说“**提炼记忆**”（触发 `memory-consolidate`），把近期日志中的长期结论沉淀到主文件，并将失效条目与超过 14～30 天的旧日志移入 `memory/archive/`。

---

## 记忆查看页面

Windows 用户双击 `打开记忆页面.cmd`，程序会读取当前项目最新的 `memory/`，生成 `memory-viewer.html` 并自动打开。生成过程不启动后台服务，页面打开后可以断网使用。

页面提供：

- 当前目标、决定数量、事实数量和最近会话总览。
- 当前状态、重要决定、已验证事实和历史时间线（同时兼容按天 `YYYY-MM-DD.md` 与按月 `YYYY-MM.md` 日志）。
- 全文搜索，可搜索普通文字、文件路径、工作记录 ID 和原生会话 ID。
- 点击工作记录 ID，集中查看同一次会话在不同记忆文件中的相关记录。

页面只读，不会修改或删除记忆文件。每次双击都会重新生成，因此显示的是启动时最新的记忆内容。`memory-viewer.html` 是本机生成文件，不会提交到 Git。

如果页面生成失败，启动窗口会保留并显示错误。请确认项目中同时存在 `memory/`、`scripts/build-memory-viewer.ps1` 和 `viewer/template.html`。

---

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
