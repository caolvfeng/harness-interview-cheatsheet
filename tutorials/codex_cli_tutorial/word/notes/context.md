# 上下文与压缩组 · 源码锚点笔记（context / agents_md / environment / tokens / compact）

> 基线：openai/codex commit `6d81c1ff938eb52a6984cbe0e7f5de7938a2c6c2`。
> 真实 Rust 源码只读对照，mini_codex 为教学确定性复刻；行号均按该 commit 核对。

## 1. 模块对照表

| mini 模块 | 职责 | 真实源码锚点（codex-rs/...:行号） |
| --- | --- | --- |
| `environment.ts` | cwd/shell/审批策略/沙箱/网络权限的模型可读摘要与字段 diff | `core/src/context/environment_context.rs:185`（`<filesystem>` render）、`:472-478`（`<network>` render）；`protocol/src/environment.rs:41-48`（TurnEnvironmentSelection：cwd/workspace_roots）；`core/src/environment_selection.rs:58`（cwd 上限校验） |
| `agents_md.ts` | home → repo-root → subdir 逐层发现 AGENTS.md、预算截断、带来源合并 | `core/src/agents_md.rs:49`（默认文件名）、`:51`（本地 override）、`:55`（`AGENTS_MD_SEPARATOR`）、`:184-196`（超预算截断告警）、`:218-299`（`agents_md_paths`：marker 找根、root→cwd 收集）、`:488-529`（多文件合并文本） |
| `tokens.ts` | 历史 token 估算、压缩窗口预算、阈值触发判断 | `core/src/state/auto_compact_window.rs:33-44`（窗口 id 与 prefill 基线状态）；`protocol/src/openai_models.rs:410-412`（默认有效窗口比例 95）、`:616-618`（resolved_context_window）、`:621-625`（usable = window×percent/100）、`:627-638`（auto compact limit = window×9/10）；`core/src/session/context_window.rs:115`（active_context_tokens）、`:143-145`（full window limit）、`:167-169`（token_limit_reached） |
| `compact.ts` | 确定性摘要抽取、压缩替换、二次压缩合并、自动/手动压缩记录与事件 | `core/src/compact.rs:71`（用户消息预算上限）、`:91-95`（new_compaction_item）、`:267-273`（run_compact_task_inner）、`:436`（摘要前缀拼接）、`:765-798`（保留近期用户消息 + 摘要片段追加）；`core/src/session/async_compaction.rs:61-91`（maybe_start 阈值门槛）；`core/src/session/compaction_replacement.rs:75`（suffix 保留）、`:87-109`（prefix 重建 + 保留尾部） |
| `context.ts` | base 指令 + 具名指令源分层组装、历史投影、压缩摘要注入、哈希增量检测 | `core/src/context/base_instructions.rs:10-13`（BaseInstructionsFragment，developer 角色）；`prompts/src/model_messages.rs:99-101`（instructions_template 解析）、`:350-358`（压缩前后 framing）；`core/src/context/developer_instructions.rs`、`user_instructions.rs`（具名指令片段） |

## 2. 阈值公式与常量（tokens.ts）

真实公式（来源行号见上表）：

- `usable_context_window = contextWindow × effective_percent / 100`，`effective_percent` 默认 **95**（openai_models.rs:410-412），教学版 `reservePercent` 默认 **5**（100 − 95），`reserve = floor(contextWindow × reservePercent / 100)`，下限 `minReserve`。
- `autoCompactAt = floor(contextWindow × 9 / 10)`（openai_models.rs:630，`context_window * 9 / 10`）。
- 触发条件：`historyTokens(used) >= autoCompactAt`（context_window.rs:167-169 为饱和加法后比较）。
- 教学版 token 估算用 `approxTokens`（4 字符 ≈ 1 token），真实实现走模型 tokenizer；`estimateItemTokens` 计入 text / output / arguments / command / summary / 文件变更路径。

> 注意：`auto_compact_window.rs` 本身只追踪窗口 id 轮换与 prefill 基线，阈值数字不在该文件里；阈值公式落在 `openai_models.rs` 与 `session/context_window.rs`。

## 3. Compaction 机制要点（compact.ts）

- 真实链路：采样压缩提示 → 模型产出摘要 → 保留近期历史 + 追加 `ContextCompaction` 片段 → 替换会话历史（compact.rs:267、:765-798；compaction_replacement.rs:87-109）。
- 教学版不调模型：`summarizeHistory` 从 item 字段确定性抽取六字段摘要（objective / progress / decisions / nextSteps / files / constraints），对应 `prompts/templates/compact/prompt.md` 要求的「进度、决策、约束、下一步、关键数据」。
- 二次压缩：已有 `context_compaction` item 时，旧摘要字段经 `mergeSummaries` 合并进新摘要（目标/文件/约束去重并集，下一步取最新），对应 compaction_replacement.rs 中旧 prefix 基线保留、suffix 延续的做法。
- `replacedItemIds` 记录被折叠的 item；`ContextService.build` 投影时只放摘要之后的尾部 item，摘要以 developer 消息 `<compacted_summary>` 注入。
- 事件：`context_compacted` 携带 `source: auto|manual`、`replacedCount`、`summaryChars`，对应真实 `EventMsg::context_compacted`。

## 4. 指令装配结构（context.ts）

- `BASE_INSTRUCTIONS` 教学改写自 `prompts/src/model_messages.rs` 的结构，非原文照抄；真实 base 指令由模型目录 `instructions_template` 提供（model_messages.rs:99-101）。
- 具名源按 `environment → agents_md → skills → user_instructions` 顺序包进 `<source name="...">` 标签；`sources()` 用 FNV 哈希（util.ts `sha`）做内容指纹，`reconcile()` 与上次基线比对出变更源，AGENTS.md 变化时附追加提示。
- `environment` 支持函数形式：运行中环境（cwd、沙箱）变化后，下一轮装配现取并可被哈希检出。

## 5. 案例与测试映射

| 案例 | 覆盖模块 | 快照 |
| --- | --- | --- |
| `demos/demo_07_instructions.mjs` | context.ts 指令装配、sources、reconcile | `outputs/expected/07_instructions.json` |
| `demos/demo_08_agents_md.mjs` | agents_md.ts 层级发现、截断、合并 | `outputs/expected/08_agents_md.json` |
| `demos/demo_09_environment_context.mjs` | environment.ts 构造、渲染、diff | `outputs/expected/09_environment_context.json` |
| `demos/demo_10_token_budget.mjs` | tokens.ts 窗口公式、逐项估算、触发判断 | `outputs/expected/10_token_budget.json` |
| `demos/demo_11_compaction.mjs` | compact.ts 手动压缩、二次合并、loop 自动压缩 | `outputs/expected/11_compaction.json` |

测试：`tests/context-compaction.test.mjs`（9 条断言）覆盖指令源哈希与 reconcile、AGENTS.md 层级与截断、环境格式与对比、窗口阈值、摘要抽取、replacedItemIds 与投影、二次合并、maybeCompact 触发与事件。
