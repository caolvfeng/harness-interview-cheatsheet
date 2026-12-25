# 第 7 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 7. 上下文压缩（Compaction）

- **触发条件（阈值 / 比例 / 窗口）**：`shouldCompact(contextTokens, contextWindow, settings)`：`contextTokens > contextWindow - reserveTokens` 即触发；`reserveTokens` 默认 `16384`（教程注明与真实 PI 一致），`keepRecentMessages` 默认 `4`。（第6章 6.1、TABLE 8）
- **保留窗口 / 摘要位置 / 二次压缩**：
  - `findCutPoint`：从末尾向前留 `keepRecentMessages` 条非系统消息，再把切点后移到 user 消息边界，避免把一轮 assistant 工具调用与对应工具结果拆开。（第6章 6.1）
  - 摘要：`SUMMARIZATION_PROMPT` 要求按 `## 目标 / ## 已完成 / ## 关键决定 / ## 待办与下一步` 四小节输出，保留精确文件路径、函数名与报错信息；摘要落成一条带 `[上下文压缩摘要]` 前缀的 user 消息。（第6章 6.1）
  - 压缩后列表 = 系统消息 + 摘要 user 消息 + 保留的最近消息；`CompactionResult.reason` 取值 `compacted / below_threshold / summary_failed`。（第6章 6.1）
- **历史落盘 / 驱逐策略**：教学不落盘；摘要失败（error 事件或摘要为空）返回 `summary_failed` 并保留原历史不丢，由调用方决定重试或报错；低于阈值 `below_threshold` 原样返回。（第6章 6.1）
- **真实口径 vs 教学简化**：真实 PI 压缩位于 `core/compaction/compaction.ts` 与 `branch-summarization.ts`，压缩结果作为 `CompactionEntry` 写入会话 JSONL（不直接改写历史），支持基于上一版摘要的增量更新与分支分叉时的上下文继承；教学简化为内存消息列表替换。token 估算：教学 `estimateTokens` 按 CJK 字符 1 token、ASCII 4 字符 1 token 粗估；真实 PI 优先用模型返回的 Usage 与 `calculateContextTokens`，估算仅在缺 Usage 时使用。（第6章 6.1、6.2）
- 演示口径：demo 10 用 `contextWindow:160`、`reserveTokens:20`、`keepRecentMessages:2`，压缩前 182 → 压缩后 90（第6章动手验证；注意这是演示覆盖值，不是默认值）。


<!-- ===== DeepAgents ===== -->
## 7. 上下文压缩（Compaction）

- 触发条件（阈值 / 比例 / 窗口，真实口径）：
  - 模型有已知最大输入长度时：`trigger=("fraction", 0.85)`、`keep=("fraction", 0.10)`；
  - 无上限时：`trigger=("tokens", 170000)`、`keep=("messages", 6)`（第9章「上下文摘要压缩与历史落盘」；附录 E 第21题）。
  - demo 06 为让小对话必然触发，显式 `SummarizationMiddleware(trigger=("tokens", 60), keep=("messages", 1), trim_tokens_to_summarize=None)`（第9章）。
- 保留窗口 / 摘要位置 / 二次压缩：保留最近 `keep` 条；`old = messages[:-keep]`、`recent = messages[-keep:]`；反复摘要时旧摘要会被当作历史的一部分再压一次，每次丢细节（第9章「进阶追问」）。
- 历史落盘 / 驱逐策略：原始旧历史写入 `/conversation_history/session_<32位随机hex>.md`，可用 `read_file` 回查；真实实现用 `_summarization_event` 保留原始消息日志以供回放（第9章）。
- 真实口径 vs 教学简化：
  - 真实：调用摘要模型生成结构化摘要；压缩只作用于下一次模型请求，`result["messages"]` 仍是原始完整消息；回放细节保留（第9章）。
  - 教学：`default_summarizer` 为规则函数（目标 / 已完成 / 关键事实最多前 3 条 / 下一步）；`estimate_tokens = len(text)//4` 粗估，`estimate_message_tokens` 另计入工具名与参数 JSON；直接替换 `state.messages` 列表（教学简化，便于观察）（第9章）。
- 反复摘要的衰减与止损：摘要中间件后续看到的是上一轮摘要加新消息，再次触发时旧摘要被再压一次，每次丢细节；实现用 `_summarization_event` 保留原始消息日志、旧历史外置到 conversation_history 供回查，但只保证「可找回」，不保证模型会主动找。止损做法：摘要模板固定保留不可丢字段（目标、已改文件、未完成事项、关键决策），长原文外置为路径而非塞进摘要，关键事实做结构化清单而非散文总结；生产用模型 tokenizer 或保守系数并在接近阈值时提前触发（第9章「进阶追问」）。


<!-- ===== DSH / Cordis ===== -->
## 7. 上下文压缩（Compaction）

- **触发条件（阈值 / 比例 / 窗口）**：`MemoryService.compactionThreshold = 500`（字符预算，模拟 token 预算）；`shouldCompact(messages)` 为全部消息 `content.length` 之和 **> 500** 即触发（memory.ts，第 14 章）。
- **保留窗口 / 摘要位置 / 二次压缩**：
  - `compact(messages)`：先筛出已有 `role === 'system'` 且 content 以 `历史摘要：` 开头的消息，去掉前缀后作为 previousSummaries；再筛所有 `user` 消息拼接为用户主题；合并为 `summary`；`retained = messages.slice(-2)`（最后两条）（memory.ts，第 14 章）。
  - 压缩事件追加为 `compaction/summary`；投影时该摘要作为 system 消息置于最前，其后事件重新投影（第 6 章 / 第 9 章）。
  - 二次压缩：本版已把上一轮"历史摘要："system 消息并入新摘要，避免连续压缩逐轮丢信息；旧实现只筛 user 消息，旧摘要会被丢掉（第 14 章自测题）。
- **历史落盘 / 驱逐策略**：原始事件仍保留在 Session.events，压缩只改变投影、不删除历史（第 14 章）；无落盘、无驱逐；`retained` 字段当前未被 AgentLoop 消费，属教学演示字段（第 14 章自测题）。
- **真实口径 vs 教学简化**：Spill（超大工具输出外置）在教学内核**未实现、只讲机制**：真实实现把全文写到会话目录/临时文件，stub 保留头尾、行数与路径，模型用 read_file/grep 回读；分工是 Spill 针对单个大工具输出、Compaction 针对累计历史，顺序应先 spill 再在下一轮请求前 compact（第 14 章）。真实 base 包有 `dsh-spill-local`、`dsh-spill-policy`、`dsh-compact-basic`、`dsh-compact-tool-result-prune`、`dsh-token-meter`（base 包 package.json）。


<!-- ===== OpenCode ===== -->
## 7. 上下文压缩（Compaction）

- 触发条件（阈值 / 比例 / 窗口）：默认窗口 `window=128000`（`options.compaction.window ?? 128000`）；`compactionCeiling = window - buffer`；`buffer` 默认 `max(floor(window*0.15), window>=32000 ? 16000 : 0)`，可被 `settings.buffer` 覆盖；`shouldCompact` 要求 `settings.auto` 为真且 token ≥ ceiling（第10章「上下文压缩与工具输出落盘」、compaction.ts `DEFAULT_COMPACTION={auto:true, keepTokens:15000}`）。
- 保留窗口 / 摘要位置 / 二次压缩：从最新 exchange 向前累加直到超 `keepTokens`（默认 15000），保留段必须从一条 user 消息开头；前部替换为七字段结构化摘要：Objective / Requirements / Decisions / Work State / Next Move / Relevant Files / Important Context。二次压缩合并旧 checkpoint，首行标 `[merged checkpoint: newer history wins]`；摘要以 `role=system` 的 `[compaction summary]` 消息经 `project` 投影，原始消息不删除（第6章 `project`）。
- 历史落盘 / 驱逐策略：原始消息仍留在 `session.messages`，压缩只改投影；fork 与审计不受影响。教学内核无后台预压缩、无跨会话驱逐；真实口径支持后台预压缩（第10章）。
- 投影与 meta：`project()` 对压缩会话返回「一条摘要系统消息 + 尾部消息」两段；`session.meta.compaction = {summary, upTo, rounds}` 记录压缩点与轮次；`compactSession` 摘要后 emit `session.compacted {summary, upTo, rounds}`。二次压缩时把旧 checkpoint 并入新摘要，标注 `[merged checkpoint: newer history wins]`；首次压缩摘要行首为 `[checkpoint]`（第6、10章 compaction.ts）。
- 真实口径 vs 教学简化：真实 `session/compaction.ts` 做同样七字段摘要与二次合并；教学版把窗口/摘要/合并逻辑内联到 `compactSession`，token 估算按 4 字符/token 粗估（0.2 `estimateTokens` 口径）。


<!-- ===== DeerFlow ===== -->
## 7. 上下文压缩（Compaction）

- **触发条件**：mini `ContextBudget` 默认 `max_tokens=900、keep_last=4、summary_max_chars=220、tool_output_max_chars=600`（demo_08 用 240/3/180/160）；`compact()` 在 before ≤ budget 时原样返回（第 8 章）。真实 `SummarizationEvent`、`ContextCompactionResult(summary_text, messages_to_summarize, preserved_messages, total_tokens, task_history)`；压缩禁用抛 `ContextCompactionDisabled`；`_safe_load_agent_config` 失败返 None，记忆刷新 fail closed（第 8 章）。
- **保留窗口 / 摘要位置 / 二次压缩**：system 与对话分离；`_safe_split_index` 起点落在 ToolMessage 时回退越过配对调用消息；较早消息摘要；摘要为 SystemMessage，`metadata.kind=compaction_summary`（第 8 章）。
- **历史落盘 / 驱逐策略**：教程未给出历史落盘（spill to disk）与二次压缩的生产实现细节；面试口径为“生产还要考虑工具结果卸载、历史落盘与按需召回，不能只靠截断”（第 31 章题 5）。
- **真实口径 vs 教学简化**：mini token 估算为启发式——中文按字符、英文按 4 字符；真实计数依赖具体模型 tokenizer（第 2、8 章）。摘要中间件 `summarization_middleware.py`；压缩报告进状态可观测（第 8 章）。


<!-- ===== Codex CLI ===== -->
## 7. 上下文压缩（Compaction）

- 触发条件（阈值 / 比例 / 窗口）：
  - 三段预算：标称窗口 / 有效窗口 / 自动压缩阈值。真实有效窗口默认标称窗口 95%（`openai_models.rs:411`），自动压缩限额默认窗口 90%（`openai_models.rs:630`）；教学预留比例取 5%，对应字段 `autoCompactAt`。
  - 饱和加法（saturating add）在占用比较时使用：`context_window.rs:57`、`:135`；`:143` 全窗口硬顶不可逾越，`:167` 饱和到达是自动压缩主动干预点，两者分离。比较 `>=` 即触发。
  - 教学样例：128k 窗口（128000）reserve 6400、autoCompactAt 115200；272k 窗口 reserve 13600、阈值 244800（第 10、30 章）。
- 保留窗口 / 摘要位置 / 二次压缩：
  - `keepRecentItems` 默认 4（demo 可压测到 1）；压缩项带 `replacedItemIds`。
  - 教学确定性抽取六字段：objective / progress / decisions(nextSteps 对应 nextSteps) / files / constraints，每字段截 200 字符；摘要以 developer 消息 `<compacted_summary>` 注入。
  - 二次压缩合并规则：objective 旧值优先；files / constraints 做并集；progress / decision 按行合并去重；nextSteps 取最新。事件 `context_compacted` 记录 source(auto/manual)、折叠条数、摘要字符数（第 11 章 demo_11：manual 段 12 条历史折叠后 replacedCount=8、保留最近 4 条，压缩后输入首条 developer、共 5 条；secondCompaction replacedCount=12、objectiveRetained=true；auto 段 summaryChars=306）。
- 历史落盘 / 驱逐策略：教学折叠边界就是消息数组切片位置；压缩后保留最近 N 条尾部，其余折叠为一条摘要项。
- 真实口径 vs 教学简化：
  - 真实 `compact.rs:71` 用户消息预算上限 20_000 tokens、`:91` `new_compaction_item`、`:267` `run_compact_task_inner_impl`（采样→摘要→替换）、`:436` `SUMMARY_PREFIX`、`:765` `build_compacted_history`（常驻项保留与近期用户消息回灌）；`async_compaction.rs:61` `maybe_start`（特性开关与阈值门槛）；`compaction_replacement.rs:75` suffix 保留、`:87` prefix 重建后 splice 进历史。
  - 教学不识别挂起（pending）工具调用、不做调用—结果配对保留校验；若切片落在调用与结果之间，投影可能出现孤立结果项。真实有成对保留与 pending 规则，挂起工具调用受保护（第 11 章术语卡「配对保留与挂起调用」）。


<!-- ===== Hermes Agent ===== -->
## 7. 上下文压缩（Compaction）

- **触发条件（阈值 / 比例 / 窗口）**：
  - 真实 `threshold=0.50`（`config_defaults.py` L566–575）；窗口小于 512K 的模型还有 0.75 下限（只升不降）；`threshold_tokens` 绝对上限取比例与绝对数较小值；`target_ratio=0.20`。（第 11 章 11.1、附录 B 第 11 章）
  - mini 两阈值：`preflight_compact_ratio=0.50`（每轮开头预检）、`hygiene_compact_ratio=0.85`（Gateway 轮间卫生压缩）、`keep_last_messages=20`。（第 11 章 11.1、README 目录树）
- **保留窗口 / 摘要位置 / 二次压缩**：
  - 真实压缩器（`agent/context_compressor.py` 4931 行）参数：`protect_first_n=3`、`protect_last_n=20`；`tail_mode` 分 `lean`（默认，小尾 + 摘要要点）与 `legacy`（0.20×窗口原文尾）；`proactive_prune_min_result_chars=8000`、`proactive_prune_min_reclaim_tokens=4096`、`min_tail_user_messages=1`。（第 11 章 11.2）
  - 切点 `choose_boundary` 落在工具对内则前移到该对起点；摘要先 `on_pre_compress` 刷记忆盘；主摘要器失败 → `fallback_summarizer` → 内置静态摘要器，`strategy=llm/fallback`；摘要与保留的首条 user 合并，避免连续两条 user（R5）。（第 11 章 11.2）
  - 压缩后 `_sanitize_tool_pairs` 清理孤立 tool 消息。（第 11 章）
- **历史落盘 / 驱逐策略**：压缩产生子会话（`create_child_session`），父会话原始消息仍完整保留、不删；血缘链可回溯；案例 10 轮历史（23 条）压缩后保留 3 条 + 摘要。（第 3、11 章、demo_11）
- **真实口径 vs 教学简化**：真实 `ContextEngine` 是包 `agent/context_engine/`（`contract.py:182` `ContextEngine` ABC），不是单文件；mini 把压缩策略压进 `compaction.py`；压力估算 mini 按 2.75 字符/token。（第 11 章、第 16 章、第 21 节冲突 3）
