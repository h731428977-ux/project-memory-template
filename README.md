# 项目级通用记忆模板

这套模板不依赖后台服务、MCP 或 Hook。记忆以 Markdown 文件保存在项目目录中，跟随项目一起复制、备份和交接。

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
