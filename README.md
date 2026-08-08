# 项目级通用记忆模板

这套模板不依赖后台服务、MCP 或 Hook。记忆以 Markdown 文件保存在项目目录中，跟随项目一起复制、备份和交接。

## 兼容哪些智能体

原则上，只要智能体支持项目级 Markdown 指令文件，并且能够读取和写入项目目录中的文件，就可以使用这套记忆模板。

项目指令文件叫什么并不重要，例如 `AGENTS.md`、`CLAUDE.md`、`GEMINI.md`，或者其他智能体使用的项目规则 Markdown。只需在它会自动读取的项目指令文件中加入对 `MEMORY_RULES.md` 的引用即可。

因此，本模板不绑定某个智能体，也不要求安装专用插件；Codex、Claude Code、Gemini、Antigravity，以及其他具备上述能力的智能体都可以共用同一套项目记忆。

## 使用方法

1. 将本目录中的 `MEMORY_RULES.md` 和 `memory/` 复制到目标项目根目录。
2. 打开 `ENTRY_SNIPPETS.md`，把对应片段追加到项目已有的 `AGENTS.md`、`CLAUDE.md`、`GEMINI.md` 中。
3. 保留各入口文件原有内容；不需要用模板覆盖它们。
4. 以后若要调整记忆规则，只修改项目根目录的 `MEMORY_RULES.md`。

每次新会话会使用一个统一的“工作记录 ID”关联当前状态、决定、事实和月度历史。智能体能够获取软件原生会话 ID 时也会记录，便于进一步追溯。

## 复制后的结构

```text
项目根目录/
├─ AGENTS.md              # 由你维护，只添加记忆入口片段
├─ CLAUDE.md              # 由你维护，只添加记忆入口片段
├─ GEMINI.md              # 由你维护，只添加记忆入口片段
├─ MEMORY_RULES.md        # 所有智能体共用的记忆规则
└─ memory/
   ├─ README.md
   ├─ current.md
   ├─ decisions.md
   ├─ facts.md
   └─ history/
      └─ YYYY-MM.md       # 首次产生历史记录时创建
```
