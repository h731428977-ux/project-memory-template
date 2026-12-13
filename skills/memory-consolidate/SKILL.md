---
name: memory-consolidate
description: 定期蒸馏与归档项目记忆。将近期 history 日志中的长期结论提炼进 decisions.md / facts.md，并将已失效条目和过期日志移入 memory/archive/，防止上下文膨胀。
---

# 项目记忆蒸馏与归档（Memory Consolidate）

当用户说“提炼记忆”、“整理项目记忆”、“归档旧日志”或 `decisions.md` / `facts.md` 超过 150 行时，按以下步骤执行：

## 执行步骤

1. **盘点记忆目录**
   - 读取 `MEMORY_RULES.md`、`memory/decisions.md`、`memory/facts.md`，并列出 `memory/history/` 下的日志文件与日期范围。

2. **从历史日志提炼长期结论**
   - 检查尚未归档的旧日志，提取反复出现或具有长期价值的架构约定、环境约束、踩坑方案与业务规则。
   - 去重后精简写入 `memory/decisions.md` 或 `memory/facts.md`，保留原来源工作记录 ID。

3. **归档已失效条目**
   - 将 `decisions.md` 中状态为 `已失效` / `已被替代` 的条目移至 `memory/archive/decisions-archive.md`。
   - 将 `facts.md` 中状态为 `已失效` 的条目移至 `memory/archive/facts-archive.md`。
   - 不删除有效条目，也不丢失溯源 ID。

4. **归档过期日志文件**
   - 默认将超过 14～30 天的按天日志（`YYYY-MM-DD.md`）或超过 3 个月的按月日志（`YYYY-MM.md`）移入 `memory/archive/history/`（如用户指定了保留天数，以用户为准）。

5. **汇报整理结果**
   - 列出本次新提炼的条数、归档的失效条数、移入 `memory/archive/history/` 的文件清单，以及整理后主文件的行数变化。
