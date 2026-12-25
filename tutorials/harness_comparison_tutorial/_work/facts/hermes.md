# Hermes Agent（NousResearch/hermes-agent @ 9286307440…，mini_hermes）事实卡

> 样本：Hermes Agent（真实仓库 `NousResearch/hermes-agent`；教学内核代号 `mini_hermes`，纯 Python 离线工程）。
> 口径约定：本卡区分「锁定源码口径」（教程对照的 hermes-agent 锁定 commit，行号只对该 commit 有效）与「教学内核 mini_hermes 口径」（本地零依赖 Python 教学工程）。凡教程未写的内容一律标「教程未涉及」，不以通用知识补。出处标注到章/小节；冲突条目见第 21 节。

## 0. 身份卡

- **样本名（全名+简称）**：Hermes Agent（教程标题《Hermes Agent 工程化教程：基于真实 hermes-agent 与 mini_hermes 源码》；教学内核称 `mini_hermes`）。（前言、0.1、README）
- **仓库 / 组织**：`NousResearch/hermes-agent`，MIT 协议；与同名 Hermes 开源模型权重系列无关。官方定位原话 "the only agent with a built-in learning loop"（唯一内建学习闭环的 agent）。（0.1、outline 开篇）
- **语言与形态（CLI / SDK / 平台…）**：Python；gateway-first 长驻通用 agent 运行时，不是编码终端。五种入口：Python 库、CLI、Gateway 消息平台、ACP（编辑器 JSON-RPC）、Batch Runner；真实入口另含 cron、子代理、API 库等。（第 1 章、第 5 章、第 24 章）
- **基线版本 / commit**：main 分支，锁定 commit `9286307440b6863055f4bba3e2e643b0f7beead5`（2026-12-24 15:25:27 UTC，提交信息 `fix(desktop-rig): keep scripted steps alongside cache and fan-out scenarios`）；本机快照 `D:\日常办公\harness-tutorial\_refs\hermes-agent`，可用环境变量 `HERMES_SRC_ROOT` 覆盖。（0.1、附录 B 基线）
- **一句话定位（≤40 字）**：可长期运行、越用越懂你的学习型 agent 运行时，自带 Gateway、Cron 与自演化记忆/技能闭环。（第 30 章 3.1、outline 开篇）
- **五大特色**：
  1. **学习闭环**：有界记忆 `MEMORY.md`/`USER.md` + `memory` 工具；`session_search` 走 SQLite FTS5；任务后自写/自改 `SKILL.md`（`skill_manage`、`/learn`、后台复盘）；Curator 定期修剪、合并、归档；会话可导出 ShareGPT 轨迹。（0.4、第三篇 12–17 章）
  2. **Gateway 常驻**：长驻进程托管 25+ 消息平台适配器；统一会话路由、白名单与 DM 配对、斜杠命令、hook、mirror、cron 触发。（第 2 章、outline 特色二）
  3. **Cron 一等公民**：任务以 JSON 落盘、可挂 skill 与脚本、每次起一个全新无历史 `AIAgent`、结果投递到任意平台；不是定时跑 shell。（第 24 章、outline 特色三）
  4. **模型中立 + 多执行后端**：三种 API 模式收敛到同一内部消息格式；18+ provider、凭据池、主模型回退链；终端 7 个内建后端 + 插件注册后端。（第 8、9、19 章、outline 特色四）
  5. **为长驻与缓存设计**：Prompt 分 stable/context/volatile 三层且会话中冻结；记忆按会话开始快照注入；Anthropic 缓存断点；API 调用与工具执行可中断；迭代预算父子各自独立。（第 10、11、7 章、outline 特色五）
- **核心代价 / 短板**（第 29 章六条取舍）：
  1. 有界记忆写满时新信息进不来，超长条目压缩也救不回，靠 FTS5 跨会话检索补位。（取舍 a）
  2. 自写技能会过时、重叠、冲突，还可能夹带密钥/不可信指令；靠 Curator 状态机 + pin/lock + tar.gz 备份 + 审批/linter 兜底。（取舍 b）
  3. 长驻进程多平台并发与状态一致性成本：并发消息会交错历史，需会话键隔离 + 会话级锁 + 独立会话库 + profile 隔离。（取舍 c）
  4. 缓存友好要求 prompt 会话内冻结，与「随时注入新知识」天然冲突；持久知识等下一会话/压缩边界重建快照，临时通知走 volatile 层。（取舍 d）
  5. 无人值守审批缺口：本地后端无沙箱，隔离下沉到可插拔执行后端，审批层只挡命令不造沙箱。（取舍 e）
  6. 多平台适配成本：各平台消息能力（富文本、文件、按钮、线程、频控、撤回、编辑）差异在适配器与渲染层收口，适配器数量本身是长期维护成本。（取舍 f）
- **教程结构（几篇几章、demo/测试数、教学内核边界一句话）**：第零篇 4 节前置课（0.1–0.4）+ 六篇 31 章 + 附录 A–E；每章五段式（目标与前置 / 术语卡 / 真实源码逐段讲解 / 动手验证 / 自测题与答案）。离线案例 32 个（prelude 2 个 + demo_01..30）、确定性快照 32 份、unittest 用例 345 个（23 个文件：`test_*.py` 22 个 + `_helpers.py`）。`mini_hermes` 为 21 个模块 + `__init__.py`，约 3 900 行，零第三方依赖（`sqlite3` 自带 FTS5、标准库 `threading`/`concurrent.futures`），Python 3.12+（本机实测 3.13.16）；它保留状态机、契约与失败路径，剥掉生产级 provider 客户端、配置体系与平台适配。（前言、附录 C、附录 D、README）

## 1. 总装与组件地图

- **入口 / 装配函数 / 装配顺序**：
  - 门面类 `AIAgent`（真实 `run_agent.py:216`，文件共 1645 行），class docstring 仅一句 "AI Agent with tool calling capabilities"，行为都在 mixin 与 `__init__` 形参里。（0.1、附录 B 第 0.1/1 章）
  - 真实 `AIAgent` 继承 14 个 mixin：`ClientLifecycleMixin, StreamDeliveryMixin, StatusOutputMixin, ApiRequestHooksMixin, ApiErrorSummaryMixin, InterruptControlMixin, TurnExplainersMixin, ActivityTrackingMixin, RateLimitCreditsMixin, SessionPersistenceMixin, CompressionFacadeMixin, TurnFacadeMixin, VisionMessagePrepMixin, ReasoningParamsMixin`（`run_agent.py` L216–230）。（0.1）
  - 两种同步门面方法：`run_conversation()` 返回结构化 `AgentResult`/dict（`final_text, session_id, iterations, events, messages, compressed, interrupted, budget_exhausted, fallback_used`）；`chat()` 是薄封装，只回 `final_response` 字符串（`agent/turn_facade.py` L45、L263–265）。（第 1 章、附录 A 术语表）
  - 五种入口函数（mini `entries.py`）：`run_library / run_cli / run_gateway / run_batch / run_acp`；`EntryResult` 字段 `final_text/session_id/history_len/events/outputs/iterations/extra`；事件骨架 `step → request → api_call → tool_calls/tool_result → final`。（第 1 章）
  - 装配顺序（mini `loop.py` `AIAgent.__init__`）：`config` → `home`（HermesHome）→ `model/child_model_factory/persist` → `session_store/session_id` → 记忆/技能/注册表/管线/回调总线/压缩器 → `cwd/system_parts/depth/max_turns`。（第 30 章 3.6、demo_30 源码段）
- **组件清单（名称 + 一句话职责，10–16 个）**（0.4 总图 13 格，对应 mini 模块）：
  1. `entries.py`：五种入口接线，收口成同一 `run_conversation`。
  2. `loop.py`：核心循环、九步生命周期、可中断调用、并发回填、压缩、子代理。
  3. `message.py`：内部 OpenAI 风格消息、token 估算、R1–R6 严格交替校验、tool_pairs。
  4. `provider.py`：三种 api_mode、ScriptedModel、凭据池、回退链。
  5. `prompt.py`：三层 `PromptTiers`、`FrozenPrompt`、`VolatileLayer`、`CachePlan`。
  6. `compaction.py`：预检/轮间压缩、切点选择、工具对保护。
  7. `memory.py`：`MemoryStore`（2200/1375 字符）、memory 工具、`MemoryProvider`、`MemoryManager`。
  8. `session.py`：SQLite 会话库 + FTS5 检索 + 压缩血缘 + RLock 串行化。
  9. `skills.py`：`SKILL.md` 解析、linter、`SkillRegistry`、`SkillManager`（写入审批）。
  10. `curator.py`：备份 / pin / lock / stale→archived / 重叠合并。
  11. `trajectory.py`：ShareGPT 轨迹导出、脱敏、结构校验。
  12. `registry.py`：`ToolRegistry` 注册、schema、`check_fn` TTL、错误包装。
  13. `execution.py`：7 种后端登记、`LocalBackend`、`FakeContainerBackend`、`TerminalTool`。
  14. `approval.py`：8 条危险规则、`ApprovalPolicy`、`HookBus`、`ToolPipeline`。
  15. `plugins.py`：插件三来源发现、`PluginContext`、单选冲突隔离。
  16. `subagent.py`：`delegate_task`/`delegate_tasks`（隔离历史、独立预算、顺序回填）；另有 `gateway.py`、`cron.py`、`persona.py`、`callbacks.py`。（0.4、README 目录树、附录 B）
- **真实仓库体量（锁定 commit 实测 .py 数）**：`agent/` 586、`tools/` 303、`gateway/` 484（`run.py` 4844 行）、`hermes_cli/` 1083、`persistence/` 191、`cron/` 72、`plugins/` 314、`acp_adapter/` 21、`skills/` 52、`terminal_backends/` 53；顶层另有 `run_agent.py`、`cli.py`、`batch_runner.py`、`hermes_bootstrap.py`、`hermes_constants.py`、`session_keys.py`、`toolsets.py`、`toolset_distributions.py`、`trajectory_compressor.py`、`lineage_adoption.py`。（0.1 目录地图、附录 B 第 30 章）
- **一句话总结「它怎么被拼起来」**：mixin 组合 + 构造注入，入口只负责接线；一个 `AIAgent` 门面持有 provider、工具注册表、会话、记忆、技能、回调，核心循环只有一份，各入口选择挂载哪些观察面回调。（0.1、第 1 章）

## 2. 模型接入

- **Provider 抽象 / 支持的供应商**：
  - 真实工程支持 18 家以上 provider，内置别名映射把 `claude` 归到 anthropic、`codex` 归到 Responses 等；provider 名识别不到再靠 `base_url` 主机名兜底。（第 8 章 8.3）
  - 运行期 provider 由 `agent/agent_init.py:281` `_resolve_api_mode()` 解析；注册表在 `agent/provider_registry.py`，凭据池在 `agent/credential_pool/`，凭据来源在 `agent/credential_sources.py`；mini 只保留 key 列表轮换这一最小形态。（第 8 章 8.3、第 21 节冲突 10）
- **流式 / 工具调用格式**：
  - 三种 api_mode：`chat_completions`、`codex_responses`、`anthropic_messages`；真实另有 `bedrock_converse`；插件可经 `register_transport(api_mode, cls)` 注册自定义传输，已注册模式视为显式，不会被静默改回 Chat Completions。（第 8 章 8.1、8.3）
  - 模式解析四级阶梯（first match wins）：①是否实际路由到 OpenAI 兼容端点 → ②显式传入的 api_mode / 已注册传输 → ③provider 名改写（`openai-codex`/`xai`/`xai-oauth` → Responses；`anthropic`/`api.anthropic.com`/尾缀/`anthropic` → Messages；`bedrock` → Converse；`nous`/`nous-portal`/`nousresearch` 走 `nous_api_mode` 双 wire）→ ④`base_url` 主机名启发式 → 默认 `chat_completions`。URL 驱动判断必须放最后，保证 provider 名改写优先（#63425）。（第 8 章 8.2）
  - 工具 schema 三外壳：Chat Completions `{"type":"function","function":{name,description,parameters}}`；Responses `{"type":"function","name","parameters"}`；Anthropic `{name,description,input_schema}`。（第 8 章 8.2）
  - 用量字段口径：`prompt_tokens ↔ input_tokens`、`completion_tokens ↔ output_tokens`；reasoning 载体 `reasoning_content` / `reasoning.summary` / `thinking` 块，按 provider 策略决定回放时是否上送。（第 8 章 8.2、0.3）
- **回退链 / 重试 / 凭据**：
  - 三类异常：`RateLimitError`（429/限流）、`ServerError`（5xx 服务端）、`AuthError`（401/403）。（第 9 章 9.2）
  - `FallbackChain` 字段：`providers/attempts/switches/active_index/final_provider`；限流与服务端错误直接记录失败并 break 到下一家；鉴权失败先问凭据池 `refresh()` 轮换一把 key，同一 provider 最多一次刷新重试，刷新不出新 key 才切走；成功后更新 `active_index`、累计 `switches`，尝试以 `{provider, outcome, credential, ...}` 记入 `attempts`（凭据标签如 `auth#2`、`fallback#1`）。（第 9 章 9.2）
  - 辅助任务（视觉、压缩、标题生成、审批分类、review 等）各有独立回退链与参数修复阶梯（剥 `temperature`/`max_tokens`/`reasoning`）；全部耗尽抛统一 `LLMError("所有 provider 都失败：回退链耗尽")`。（第 9 章 9.3、附录 A）
- **模型配置在哪**：`HermesConfig` 不可变，派生副本走 `with_(**changes)`（`dataclasses.replace`）；`model/base_url/api_key` 构造期注入；BatchRunner 构造默认 `model="claude-opus-4-20250514"`、`num_workers=4`、`batch_size/run_name/distribution="default"/max_iterations=10`、`ephemeral_system_prompt`（只在执行期使用、不写进轨迹）、`log_prefix_chars=100` 等。（第 4 章、第 5 章 5.3、附录 B 第 5 章）

## 3. 主循环（Loop）

- **名称与入口**：同步核心 `run_conversation()`；内部用后台线程发请求、主线程监听中断事件；mini 实现于 `loop.py`（465 行）。（0.2、第 6 章）
- **一次 turn / step 的步骤序列**（九步生命周期，第 6 章 6.1）：
  1. 追加用户消息并持久化。
  2. 复用冻结 prompt（首次 `prompt_frozen`；复用 `prompt_ready`/`prompt_reused`）。
  3. 预检压缩（50% 阈值）。
  4. 按模式构建 API 消息。
  5. 注入临时通知层（`<system-notice>` 贴最后一条 user 消息）。
  6. 缓存标记（仅 Anthropic 模式打 `cache_control`）。
  7. 可中断 API 调用。
  8. 工具调用回环：assistant(tool_calls) 落库 → 执行工具 → 按序回填 tool 结果 → 回到循环。
  9. 纯文本收尾落库；轮末 `memory_manager.sync_all` 把本轮对话同步给外部记忆提供者。
- **停止条件 / 最大轮次 / 中断点**：
  - 迭代预算 `IterationBudget`（真实 `agent/iteration_budget.py` L26–57）线程安全 `consume/refund`；`execute_code` 类程序化工具调用 refund 不占预算；父子各持一份预算。（第 7 章 7.3）
  - **口径冲突**：文档/`AGENTS.md:15` 常写 max_turns 默认 500；锁定源码 `hermes_cli/config.py` `resolve_turn_limit` 未配置解析为不限（`TURN_LIMIT_UNLIMITED`）；mini 教学镜像按 500 取默认。（第 7 章、第 21 节冲突 2）
  - 中断点 `_interruptible_api_call`：worker 线程把结果/异常放进字典盒子，线程名 `hermes-api-call`（daemon）；主线程轮询 `_interrupt_event`（`threading.Event`），`t.join(0.005)`；事件置位即返回 `None`，盒子里那份响应不再取用，半截响应不落历史。（0.2、第 7 章 7.1）
  - 预算耗尽输出预算耗尽摘要；`AgentResult.budget_exhausted` 标记。（第 6、7 章）
- **与别家不同的地方**：
  - 交互工具集合 `{"clarify", "ask_user"}` 强制串行；多个工具用 `ThreadPoolExecutor(max_workers=min(4, n))` 并发提交，futures 列表按原调用顺序构造，再逐个 `f.result()` 取回——谁先完成不影响回填顺序。（第 7 章 7.2）
  - 真实循环按职责拆进上百个 `turn_*.py`：`turn_request_assembly / turn_api_call / turn_tool_round / turn_context_compaction / turn_final_response / turn_finalizer`；prompt 恢复/重建由 `_restore_or_build_system_prompt`（`conversation_loop.py` L805–830）完成：先从会话库读已缓存 prompt，校验与当前运行时（模型、能力面）是否匹配，匹配则复用；行状态 `missing/null/empty/present`。（第 6 章 6.2、附录 B 第 6 章）
  - 工具调用参数损坏有标记位 `_TOOL_CALL_ARGUMENTS_CORRUPTION_MARKER`（issue #15236）。（0.1）

## 4. 会话 / 事件 / 协议

- **会话模型（消息 / part / item / thread…）**：内部消息是 OpenAI 风格 `list[dict]`，角色 `system/user/assistant/tool`；`tool_calls` 含 `id/function.name/function.arguments`；tool 消息用 `tool_call_id` 回指；`reasoning` 独立字段。（0.3）
  - 严格交替规则 R1–R6：system 仅一条且最前；`assistant(tool_calls)` 之后只能接 tool；逐条按序应答；禁止孤立 tool；禁止连续两条 user、禁止连续纯文本 assistant；末条必须是 assistant 纯文本。`tool_pairs` 返回 `(assistant 下标, 最后对应 tool 下标)` 闭区间，压缩边界不能切开一个 tool 对。（0.3、第 11 章）
- **事件流 / 持久化（JSONL / SQLite / 事件总线…）**：
  - SQLite 表：`sessions(id/parent_id/root_id/title/platform/created_at)`、`messages(自增主键 id/session_id/seq/role/content/tool_calls/tool_call_id/name/reasoning/ts)`、虚表 `messages_fts`（`fts5(content, session_id UNINDEXED, seq UNINDEXED)`）；索引 `idx_messages_session(session_id, seq)`。（第 3 章 3.1）
  - 仅 `user/assistant/tool` 且有文本内容的消息入 FTS；append 先算 seq 再写 messages 再决定 FTS 索引。（第 3 章 3.1、第 13 章）
  - 连接 `check_same_thread=False` + `threading.RLock`（`@_locked` 装饰器）串行化；`/resume` 走 `load(session_id)` 按 seq ASC 回放。（第 3 章 3.2、第 13 章）
  - 压缩血缘：`create_child_session(parent_id, summary)`，父会话不删；`lineage()` 返回 `chain/root/children/depth`；`_resolve_to_parent` 沿 `parent_session_id` 走到根，标记 `has_compression_hop`，区分压缩分裂血缘与委派血缘。（第 3 章 3.3、第 13 章）
  - 事件骨架 `step → request → api_call → tool_calls/tool_result → final`，进 `AgentResult.events`；真实观察器对应 `turn_observer_lifecycle.py`、`stream_delivery.py`、`activity_tracking.py`。（第 6 章 6.2）
- **对外协议（RPC / SSE / JSON-RPC / app-server / headless / SDK…）**：
  - ACP（Agent Client Protocol）：stdio 上 JSON-RPC 2.0；三段 `initialize`（协商协议版本与能力）→ `session/new`（开独立会话）→ `session/prompt`（跑一轮）；错误码 `-32601` method not found、`-32700` parse error、`-32602` unknown sessionId；`sessionId` 形如 `acp_<hex8>`；`serve()` 一行一帧；另有 `session/cancel` 取消确认。（第 5 章 5.1、附录 A）
  - Python 库入口直接 `new AIAgent(...)` 后调 `run_conversation()`；Batch Runner 每条任务全新会话、互不共享历史。（第 1、5 章）
- **断线重放 / 多客户端一致性**：
  - Gateway 会话键 `agent:{profile}:{platform}:{chat_type}:{chat_id}`，thread 非空追加 `:thread:{thread_id}`；会话级 `threading.Lock` 非阻塞 `acquire(blocking=False)`，抢不到回 `busy`（文案「上一条还在处理中，请稍候。」），避免两条消息历史交错。（第 2 章 2.3、第 29 章取舍 c）
  - 会话状态持久化到 SQLite，进程重启后按 session key 恢复；Hygiene 每轮新建 AIAgent，内存失败计数会被清零，所以失败 streak 镜像到按 session key 持久化的 SQLite（`gateway/run.py` `_hygiene_cooldown_for_failure`，#79624）。（第 30 章 3.6）

## 5. 中断与恢复

- **检查点 / 恢复机制**：用户消息、assistant 工具调用消息、tool 结果、最终 assistant 答复都即时落库，保证进程崩溃后会话可按 seq 回放；被中断丢弃的响应不落库。（第 6 章 6.2、第 7 章 7.1）
- **中断类型（审批中断 / 工具中断 / 崩溃）**：
  - 用户中断：`_interrupt_event` 置位，API 调用中断返回 `None`，半截响应不写历史，`AgentResult.interrupted=True`。（第 7 章 7.1、第 27 章）
  - 审批阻塞：终端命令在审批闸被拒，工具不进入执行段，不产生 `tool_progress`，在管线审批分支直接返回错误结果。（第 21 章、第 27 章 27.4）
  - 预算耗尽：`IterationBudget` 耗尽 emit `budget_exhausted`，回摘要性答复。（第 7 章 7.3）
  - 回退：主模型失败切备用 provider，走 status 通道 `fallback` 事件。（第 9 章、第 27 章）
- **恢复的关键条件**：会话消息与血缘在 SQLite 可回放；真实中断控制分散在 `agent/interrupt_control.py`、`interrupt_scope.py`、`turn_interrupt_exit.py`；ACP 取消还要联动在跑回合的中断标志与忙碌回合回收。（第 7 章 7.1、第 5 章 5.1）
- 会话留存：真实 `session_retention.py` 提供 `run_auto_archive / run_auto_prune_and_vacuum`，镜像不做自动修剪，只在 demo 演示血缘与检索。（第 3 章）

## 6. 系统提示装配

- **分层 / 来源（base、developer、AGENTS.md、skills 目录、环境上下文…）**：
  - 三层 `PromptTiers`：`stable`（身份、SOUL、工具指引、技能索引）→ `context`（AGENTS.md、`.hermes.md` 等上下文文件、调用方 `system_message`、工作区快照）→ `volatile`（技能索引、`MEMORY.md`、`USER.md`、外部记忆、时间戳行）；层间 `\n\n` 拼接。（第 10 章 10.1、附录 A）
  - 五份会变文件边界（`persona.py` `FILE_BOUNDARIES`）：`SOUL.md` 用户手写、很少变 → stable；`AGENTS.md` 仓库维护、随提交变 → context；`.hermes.md` 项目专属、优先于同目录 AGENTS.md → context；`MEMORY.md` 上限 2200 字符（约 800 token）；`USER.md` 上限 1375 字符（约 500 token），agent 自写 → volatile 快照。（第 26 章 26.1、第 12 章）
  - 上下文文件收集：`_find_git_root` 找最近含 `.git` 的祖先，找不到根只看 cwd（避免向上走到 `/tmp`、`/home` 捡到 planted 文件）；候选链 `AGENTS.override.md → AGENTS.md → agents.md`；类型优先级 `.hermes.md > AGENTS.md > CLAUDE.md > .cursorrules`；mini 文件读取上限 4000 字符，超长截断。（第 26 章 26.2）
- **静态 vs 动态 / 缓存稳定性的处理**：
  - `FrozenPrompt.from_sources` 会话开始取快照；会话中改写记忆不影响本轮，下一会话才生效。（第 10 章 10.2、prelude_frozen_prompt）
  - `rebuild_after_compaction` 深拷贝 tiers，仅替换 volatile 中 `# MEMORY.md` / `# USER.md` 两节，stable/context 逐字节不动，`build_count+1`。（第 10 章 10.2、第 29 章取舍 d）
  - 临时通知层（预算警告、上下文压力、本轮提醒）只在当次请求拼到最后一条 user 上，不写回系统提示、不落库。（第 6 章九步、第 10 章）
- **具体文件或函数**：真实 `agent/system_prompt.py` 1040 行；`build_system_prompt_parts` L850；`_skills_prompt` L369；`agent/prompt_builder.py` 2000 行（`_find_git_root` L138、`_agents_md_candidates` L1830–1846、`build_memory_guidance` L220）；`agent/prompt_caching.py:18` `PromptCachePlan`。（附录 B 第 10、26 章）
- **缓存断点**：`CachePlan` 在 stable 尾、context 尾各打断点，volatile 尾不打；`mark_messages` 在最后一条非 system 消息打移动断点；真实默认四断点（静态 system 前缀、system 尾、最后两条非 system 消息），共享同一 TTL（5m 或 1h）。（第 10 章 10.3、第 26 章）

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

## 8. 工具输出治理

- **截断 / 落盘 / spill / 预算**：
  - 终端工具 `TerminalTool` `max_output_chars=2000`；未超长原样返回；超长按「60% 头部 + 尾部」切分：`head=int(2000*0.6)`，`tail=2000-head-40`，中间插截断标记，记录 `truncated` 标志；每条命令写进 `process_log` 供排障与回放。（第 19 章 19.4）
  - 未配置后端直接返回退出码 127 与 stderr 说明，不抛异常；本地后端超时按 `TimeoutExpired` 归成退出码 124。（第 19 章 19.3、19.4）
  - 会话检索摘要 `max_chars=1200`（真实单条 `max_content_len=1200` 发现性上限），超长截断补省略号。（第 13 章 13.3）
- **具体阈值与函数**：
  - 回填模型上下文的工具错误体上限 `_MAX_TOOL_ERROR_CHARS=2048`（`tools/registry.py:50`）；日志保留更长前缀 `_MAX_LOGGED_ERROR_CHARS=8192`；截断标记 `… [truncated]`；真实另有 `_bound_json_error_result` 扫 JSON 结果里的 `error` 字段（防 handler 直接 `json.dumps({"error":...})` 绕过截断，错误跨重试一轮轮堆叠）。（第 18 章 18.2、附录 B 第 18 章）
  - `ExecResult` 统一信封：`command/backend/exit_code/stdout/stderr/cwd/duration_ms/truncated/env_keys`；`one_line()` 把 stdout 压成单行摘要。（第 19 章 19.2）
- **目的与代价**：异常堆栈可能很长且重试跨回合堆叠，有界截断保证错误体始终占固定上下文预算；日志留长前缀供排障。代价是回填给模型的上下文看不到完整错误细节。（第 18 章 18.2）

## 9. 记忆

- **项目记忆文件（AGENTS.md / MEMORY.md / USER.md …）**：
  - `memories_dir` 下两份人可读、agent 可写的 Markdown：`MEMORY.md`（自身长期事实记忆：环境事实、稳定偏好、流程口径，2200 字符/约 800 token）与 `USER.md`（用户画像：角色、职责、表达偏好，1375 字符/约 500 token），各占配额互不挤占。（第 12 章 12.1、附录 A）
  - `AGENTS.md`/`.hermes.md` 是仓库/项目约定文件，进 context 层，不是记忆配额。（第 26 章）
- **会话记忆 / 跨会话检索（FTS5 / session_search / 长期记忆）**：
  - `session_search` 是 agent 级工具：模型在当前会话想不起旧细节时主动调用，工具返回命中片段和出处 `[session_id:seq]` citation，不把全部历史塞进 prompt。（第 13 章 13.1）
  - FTS5 + bm25 排序；mini `search(query, *, limit=5, exclude_session=None)`，查询词逐词加引号、词间 OR，最多取前 12 个词，空查询退化 `""`；真实 `search_messages` `limit=20`，支持来源/角色/时间边界/会话白名单/分页/`SearchSort.RELEVANCE`。（第 13 章 13.2、13.3）
  - 兜底文案「没有找到与「…」相关的历史会话。」；压缩摘要前缀清单 `[CONTEXT COMPACTION`、`[CONTEXT SUMMARY]:`，浏览/检索不把摘要句当独立事实重复命中（mini 不做该排除）。（第 13 章 13.3）
  - 外部记忆提供者：`MemoryProvider` ABC（`agent/memory_provider.py:131`），钩子 `is_available/initialize/hermes_home 绑定/system_prompt_block/prefetch/sync_turn/on_turn_start/get_tool_schemas/handle_tool_call/shutdown`；`MemoryManager`（`agent/memory_manager.py:205`）内置记忆永远第一、外部最多一个、fan-out 异常隔离；mini `add_provider` 不可用直接拒、已有提供者再注册抛 `ProviderConflictError`。Honcho 式辩证用户建模定位：加深「你是谁」的模型，不替代 MEMORY.md 稳定事实配额。（第 16 章 16.1、16.2）
- **写入机制（审批 / 冲突更新 / 有界大小）**：
  - `MemoryStore` 每 AIAgent 一份，同时持有加载时冻结的 prompt 快照；条目用 `§` 分隔；`add` 校验非空、禁 `§`、去重；`_commit` 先拼候选整体算字符数，超限返回 `over_limit`、原文完整保留；`save()` 临时文件再 replace。（第 12 章 12.2、12.3）
  - **锁定源码动作**：`_STORE_ACTIONS` 含 `add/replace/remove/patch` + 批量 `operations`（一批操作作为全有或全无单元提交）；mini 实现 `add/replace/patch/remove`；没有 `read` 动作（内容已在 volatile 快照里）。`_MAX_CONSOLIDATION_FAILURES_PER_TURN=3`（issue #42405）。（第 12 章 12.2、第 21 节冲突 1）
- **代价**：写满时新信息进不来；超长条目压缩也救不回；过程细节必须回历史会话找；FTS5 不做语义向量检索，词面不重合会漏召，外部提供者可接向量式召回属另一条扩展路线。（第 13 章 13.4、第 29 章取舍 a）

## 10. 工具注册与执行管线

- **注册表 / 工具定义 schema**：
  - `ToolRegistry` 进程内单例；register-at-import；`ToolEntry` 字段 `名称/toolset/schema/handler/check_fn/check_fn_ttl/超时`。（第 18 章 18.1）
  - 工具文件导入即调 `register(registry)`；`discover_builtin_tools` 遍历 `_TOOL_MODULES` 元组，单模块失败记 warning 跳过；同名同工具集重复登记静默覆盖；少登记一个抛 `MissingRegistrationError`；真实静态脚本 `scripts/check_tool_discovery.py`（被 `just check` 调用）扫描漏登记模块。（第 18 章 18.1、18.3）
- **执行管线（校验 → 权限 → 钩子 → 执行 → 结果包装）**：
  - 管线顺序：存在性检查 → `check_fn` 门控 → pre hook（pass/deny/rewrite）→ 审批门控（仅 `APPROVAL_TOOLS` 且含 command）→ 注册表分发 → post hook（只读观察）→ 结果包装。（第 21 章 21.1、第 18 章 18.3）
  - 分发边界：任何 handler 异常都被包装成 `ToolResult`，不炸循环；`TypeError` 参数错误与其余异常分别归类，统一压成错误文本再走有界截断；成功与失败都写进 `dispatch_log`。（第 18 章 18.3）
- **错误包装 / 幂等 / 并发**：错误体有界（2048/8192，见第 8 节）；多工具 `ThreadPoolExecutor(max_workers=min(4, n))` 并发、按原序回填；交互工具串行。（第 7、18 章）
- **内置工具数量 / 名称（若教程有）**：
  - 四个 agent 级拦截工具（不走注册表，循环内联执行，注册表即便收到也只回 stub 错误）：`_AGENT_LOOP_TOOLS = {"todo_list", "memory", "session_search", "delegate_task"}`（`tools/calls.py` L69–80）；另有 `_READ_SEARCH_TOOLS = {"read_file", "search_files"}`。（第 18 章 18.4、附录 A）
  - 可用性门控 `check_fn`：返回 False 的工具对模型不可见；真实 TTL 30 秒（`_CHECK_FN_TTL_SECONDS`）+ 60 秒抖动宽限（最近成功过的探测在宽限内临时失败沿用上次结论）+ 探测线程 10 秒超时；mini 仅保留「TTL 缓存 + 异常判不可用」主干；可 `invalidate_checks()`。（第 18 章 18.2）

## 11. MCP

- **传输（stdio / HTTP / socket）**：教程未明确列 MCP 传输类型；真实 `tools/mcp/` 目录下 `transport.py` 管配置与传输，`connection.py` 管连接。（第 22 章 22.1）
- **配置与发现 / 按需暴露 / 资源**：
  - `MCPManager`（`tools/mcp/manager.py` 1208 行）按 profile 管理 MCP 服务端：发现、状态、探测、注册与摘除；`handlers.py` 桥接调用，`runtime.py` 生命周期，`policy.py` 策略。（第 22 章 22.1）
  - 握手后流程：连接服务端 → 列出 `(tool_name, description, schema)` → 登记进注册表 → 调用时桥接转发到远端 → 断线/重连按服务端键摘除旧清单、重铺新清单。MCP 工具归 `mcp-*` 工具集，摘除归属检查对 `mcp-*` 豁免。（第 22 章 22.1）
  - 服务端可按配置 `enabled: false` 跳过而不断线；教程未涉及 MCP 资源（resources）、prompts 原语。（第 22 章 22.3）
- **会话池 / 超时 / 权限**：教程未涉及专门 MCP 会话池与超时配置；远端 MCP 服务探测不可用时，工具在 schema 层被 check_fn 门控掉，不 advertised 给模型；探测抛异常按不可用处理，不拖垮其余工具。（第 22 章 22.5）
- **真实口径 vs 教学简化**：
  - 断线摘除：mini `unregister(name)` 先清 check_fn 缓存再从工具表移除；真实工程区分归属——插件只能摘除自己作用域内工具，跨 profile 插件模块不能摘除全局工具；断线时「缓存里有、线上服务端没列」的幽灵工具一并摘除记日志。（第 22 章 22.2）
  - 名冲突：mini 重复名直接抛 `ValueError("工具名重复注册")`；真实区分两种情形：同工具集内重连（MCP 刷新）允许；跨工具集影子覆盖默认拒绝，覆盖内置需 `override=True` 且插件命名空间被操作者显式 opt-in（`allow_tool_override`）；归属按 handler 定义模块穿透识别，防回调链/partial/包装层洗白。（第 22 章 22.4）
  - 风险提示：MCP schema 与描述来自远端、本地不可控，恶意/被注入服务端可在描述里诱导模型调用敏感动作；服务端应在可信边界内接入，远端工具仍走统一审批、钩子管线与 check_fn 门控。（第 22 章 22.6）

## 12. Skill

- **SKILL.md 格式 / frontmatter**：路径 `<home>/skills/<name>/SKILL.md`，frontmatter 含 `name/description`，正文按需加 `references/`；技能正文软预算真实约 24k 字符（mini 简化成 300 行提醒 W102），常驻规则留 SKILL.md、话题深度移 references/。（第 14 章 14.1、14.2）
- **发现路径 / 来源优先级**：`skills_dir` 扫描；真实记录来源标记 `agent/bundled/hub`；bundled 与 Hub 技能带 provenance，Curator 不对其归档或合并。（第 15 章 15.2、第 14 章）
- **渐进披露 / 目录预算 / 按需加载**：三层 `index_block`（只给 name + description）→ `load_body`（命中才加载正文）→ `read_reference`（打开 `references/<rel>`，resolve 后越界检查，必须仍在技能目录内）；`skill_view` 加载正文后后续每轮留在上下文。（第 14 章 14.1、第 15 章）
- **自写技能 / 自进化 / Curator**：
  - `skill_manage` 动作 `create/patch`（含批量 operations）；链路 lint → 审批挂起 → 落盘 → `registry.scan()` 重扫索引。（第 14 章 14.2）
  - linter 建议性：error 级不落盘、warning 级只提示；mini 编码 E001–E003 错误、W101–W105 警告；真实 `skill_linter.py` 227 行、`skill_manager_tool.py` 1076 行。（第 14 章 14.2、第 31 章 3.3）
  - `write_approval=True` 时写入进 pending 字典（`pend_NNN`），批准前不进索引、`index_block()` 看不到；audit 账本记录前后快照。（第 14 章 14.2、第 25 章 25.3）
  - `/learn` 从成功对话、目录、URL 或口述流程起草；`build_learn_prompt`（`agent/learn_prompt.py` L148–172）把请求拆成「要采集的来源」与「约束要求」，先查已有技能、能复用就 patch 扩展；Hub 技能落盘前独立扫描危险命令、外发脚本、明文凭据，命中即拦截。（第 14 章 14.3）
  - Curator 状态机 `active → stale → archived`：锚点 `last_activity_at` 缺失回退 `created_at`，再缺锚当前；`use_count=0` 新技能不误归档；跳过 pinned / cron 引用技能 / locked / bundled·hub。（第 15 章 15.1、15.2）
  - 合并：只在 agent 自写、未 pin、未 lock、active 的候选之间算描述字符二元组 Jaccard，≥0.55 视为重叠；保留较新者，被并入者正文附在保留者之后并打「合并自」标记，旧者归档。（第 15 章 15.2）
  - 备份：`snapshot_skills` tar.gz（`compresslevel=6`）打 `skills/`、排除顶层备份/归档目录，UTC 时间戳命名、同秒加 `-NN` 后缀；`_prune_old` 按 keep 份数修剪，`protect_ids` 保护；恢复走 `hermes curator restore`。（第 15 章 15.3）
  - `CuratorReport` 字段 `marked_stale/archived/reactivated/checked/seeded/skipped_pinned/skipped_locked/skipped_immutable/merged`；**`deleted` 永远是空列表**——从不自动删除，归档可恢复（#29912）。（第 15 章 15.1、附录 A）
  - `pin` 只防归档、合并仍可改；`lock` 拒绝一切写入路径（`skill_manage`/`write_file`/`patch`/`terminal`），含 `--yolo`、cron、子代理、curator；agent 不能自解锁，用户本人编辑器/CLI 修改不拦。（第 15 章 15.4、第 25 章 25.4）
  - 真实 `agent/curator.py` 1220 行（`apply_automatic_transitions` L210、`CURATOR_REVIEW_PROMPT` L293）、`agent/curator_backup.py` 529 行；dry-run 先出报告、人批准后 `hermes curator run` 实跑。（附录 B 第 15 章）

## 13. 执行环境与沙箱

- **Shell / PTY / 文件系统**：终端工具编排可插拔后端；本地后端直接在本机进程树跑命令，工作目录可配置，环境变量以本机 `os.environ` 为底叠加调用方传入项；真实另有本地 Python 路径注入、本地密钥交接、本地环境策略等加厚件。（第 19 章 19.3）
- **沙箱后端 / 档位**：
  - 真实 `_ENV_BUILDERS` 内建 7 个：`local、docker、modal、daytona、vercel_sandbox、ssh、device`；**`singularity` 不在内建表，属插件目录注册后端**。mini `BACKENDS` 教学清单 = `("local","docker","ssh","daytona","modal","singularity","vercel_sandbox")`。（第 19 章 19.1、第 21 节冲突 7）
  - `LocalBackend` `isolated=False`：不做文件系统、网络或进程隔离，命令能读到本机一切可读文件，安全靠审批与工具策略兜底。（第 19 章 19.3）
  - 容器替身 `FakeContainerBackend` `isolated=True`：工作目录固定 `/workspace`；环境变量只透传白名单（替身 `HERMES_ENV、TZ`），未名单内变量丢弃并记 `dropped`；挂载 `host:/data → /workspace/data`。真实 Docker 后端加厚件含挂载守卫、挂载归属检查、出口策略、文件同步。（第 19 章 19.3）
- **路径边界 / 网络策略**：
  - 文件工具 `FileTool._resolve` 先 `resolve()` 归一化再比对根目录，越界 `PermissionError("路径越界")`；读不到返回 `{ok:False, error:"文件不存在"}`。（第 20 章 20.1）
  - 浏览器 `BrowserSupervisor.is_allowed` 只放行 `https://` 与 `http://`，`file:///etc/passwd` 一类本地文件直接拦；区分 `blocked:True`（策略拒绝）与 `blocked:False`（页面不存在）。（第 20 章 20.2）
- **它是否做沙箱（不做也要写清）**：审批层不提供沙箱；隔离下沉到可插拔执行后端，profile 隔离只限制单 HERMES_HOME 爆炸半径。云沙箱持久化文件系统 ≠ 存活进程（跨重建/空闲回收/退出不保证长驻进程）。（第 25 章 25.6、第 19 章）
- **代码执行（PTC）**：Programmatic Tool Calling：脚本经 RPC 调 Hermes 工具，仅 stdout 回填；本地内核 `code_kernel.py`（Unix 套接字，Windows 回环 TCP）、远端 `code_kernel_remote.py`。（第 20 章 20.3）

## 14. 审批与安全

- **审批流 / 决策类型（once / always / reject / ask…）**：
  - `ApprovalPolicy` 三态构造参数：`interactive`（是否有人可问）、`yolo`（是否旁路）、`approver`（审批回调）。决策顺序：无危险规则 → `no_rule` 直接放行；开 yolo → `yolo_bypass` 旁路；非交互态 → `unattended_blocked` 拒绝；没配审批回调 → `denied` 拒绝；最后才交 approver 判定。（第 25 章 25.1、第 21 章）
  - 五种 `Decision.status`：`no_rule/approved/denied/yolo_bypass/unattended_blocked`；`decided_by=policy/approver/yolo/nobody`；每条决策追加进 `self.audit`，yolo 也留痕——旁路的是询问，不是留痕。（第 25 章 25.1）
- **危险命令规则 / 权限规则引擎**：`DANGER_RULES` 八类：`rm_root / rm_wildcard / sudo / curl_pipe_sh / chmod_777 / mkfs`（含 `dd if=…of=/dev/`）`/ power / write_system`。（第 21 章 21.1、附录 A）
  - 管线：pre hooks（pass/deny/rewrite）→ 审批门控（仅 `APPROVAL_TOOLS` 且含 command）→ 注册表分发 → post hooks（只读观察）。（第 21 章 21.2）
- **HITL 中断与恢复**：审批回调面向命令文本；子代理 worker 线程不继承 CLI 线程局部回调，默认 `_subagent_auto_deny`，显式 `delegation.subagent_auto_approve` 才放行；网关会话另走审批队列等待决策。（第 23 章 23.5、第 21 章）
- **提示注入 / 安全边界（若有专门章节）**：
  - 上下文文件注入前 `_scan_context_content` 扫 prompt 注入：用户自己 HERMES_HOME 里的文件只告警放行，仓库随 checkout 到达的文件直接替换成阻塞提示；读取时截掉 YAML frontmatter。（第 26 章 26.2）
  - 写入闸 `write_approval`：分 memory（`MEMORY.md`/`USER.md`）与 skills（`SKILL.md` + 文件）两类；`false`（默认）自由写；`true` 绝不直接提交——交互 CLI 内联询问，其余路径 staged 到 `<HERMES_HOME>/pending/{memory,skills}/<id>.json` 等带外审批。已知缺口 #60440：通用 `write_file`/`patch` 目前不过这道闸。（第 25 章 25.3、`approval/write_approval.py` L2–13）
  - 入口授权：`dm_policy/group_policy` 分 `open/allowlist/disabled/pairing`；未授权 DM 行为 `pair/ignore/decline`；配了白名单默认 `ignore`（降噪、不泄露存在性）；陌生群聊 denied；配对码 `secrets.token_hex(3).upper()`，`hermes pair <code>` 确认。（第 25 章 25.5、第 2 章）
  - 模块口径：`tools/approval.py` 是约 35 行薄 shim，转发 `approval/` 包；真实实现在 `approval/gate.py`（约 2000 行）、`approval/yolo.py`、`approval/write_approval.py`（448 行）；gate.py 检测含 `approval/detection/`、`floors/prompt/gateway_wait/smart/human_wait`。（第 21 章、第 21 节冲突 9）

## 15. 任务规划

- **规划机制名称（TodoList / Goal / Plan / todo 工具…）**：教程未涉及独立规划模块或计划状态机。唯一规划相关工具是 agent 级拦截工具 `todo_list`（`_AGENT_LOOP_TOOLS` 之一，循环内联执行，读写 agent 自身待办状态）。（第 18 章 18.4）
- **是否有默认规划（没有就明确写「默认没有」）**：教程未描述默认规划流程、计划生成器或 ReAct 之外的多步规划闸门；循环本身是「模型决定是否调用工具」的反应式回合。（第 3、18 章）
- **计划闸门 / 完成判定**：教程未涉及计划完成判定机制；回合结束判定为模型产出纯文本答复（末条必须 assistant 纯文本，R1–R6）。（0.3、第 3 章）

## 16. 子智能体与委派

- **机制名 / 内置 subagent 列表**：`delegate_task`（单任务）/ `delegate_tasks`（并行多任务）；真实 `tools/delegate_task_tool.py`、`tools/delegate_tool_tasks.py`、`agent/subagents/`（`spawn.py`、`config.py`）。（第 23 章、附录 B）
- **隔离 vs fork / 上下文继承**：全新会话、隔离上下文，`inherited_messages=0`，不复用父对话历史；`task_id = task_<uuid hex[:6]>`；深度父=0、子=1，`MAX_DEPTH=1`，更深需显式配置 `max_spawn_depth`；子代理禁用工具默认含 `clarify/memory/cronjob`。（第 23 章 23.1、23.2）
- **预算（并发 / turn / 超时）**：独立 `IterationBudget`；真实并发上限 `max_concurrent_children=10`，另有单次调用任务数上限、单次委派成本上限；按 group 分组投递（同一 group 结果等齐后一条消息回来）；默认不挂墙钟硬超时（`DEFAULT_CHILD_TIMEOUT=None`），靠心跳 stale 监控，`delegation.child_timeout_seconds` 才显式开启。（第 23 章 23.3）
  - **口径冲突**：`delegation.max_iterations` 文档口径默认 50；真实 `agent/subagents/config.py` `_get_max_iterations()` 走 `resolve_turn_limit`，未配置/0/-1/unlimited 为不限；mini 教学镜像取 50。（第 23 章 23.3、第 21 节冲突 8）
- **结果契约 / 回灌**：`DelegationResult` 字段 `task_id/task/output/status(ok/budget_exhausted/error)/iterations/budget/session_id/child_history_len`；结果回填为一条工具结果，按原调用顺序回灌。（第 23 章 23.4）
  - `delegate_tasks` 并行 `ThreadPoolExecutor(max_workers=min(max_workers, len))`，futures 顺序 = 任务列表顺序，顺序回填。（第 23 章 23.4）

## 17. 多代理协作 / 协议 / 前端接入

- **Agent Teams / Workflow / agent registry / message board / ACP / SDK**：教程未涉及 Agent Teams、共享消息板或外部 agent registry；唯一多代理形态是第 16 节的子代理委派（隔离上下文、独立预算、结果回灌）。ACP 编辑器协议见第 4 节。（第 23 章、第 5 章）
- **前端（TUI / Web / Gateway 平台适配器数量）**：
  - Gateway 长驻进程托管 25+ 消息平台适配器（官方文档口径；仓库 `plugins/platforms` 实测 21 个平台插件目录，其余内置在 `gateway/platforms`）。（第 2 章 2.1、README）
  - `MessageEvent` 字段 `text/message_type/user_id/user_name/source/raw_message/message_id/ledger_message_id`（`gateway/platforms/event.py` L103–122）；`PlatformAdapter` 把平台消息归一化成事件、`send` 回传。（第 2 章 2.1）
  - 斜杠命令 `/new /reset /status /compress /help` 在路由层拦截、不进模型循环（真实另有 `/approve /deny /topic /stop`）；hook 在授权前执行，`drop/rewrite/pass`；`mirror_to` 镜像带 `[mirrored from <platform>]` 前缀；stats 字段 `received/replied/denied/pairing/busy/hooked/commands`。（第 2 章 2.2、2.3）
  - `GatewayRunner` 继承 19 个 gateway mixin（`gateway/run.py` L3073–3089）。（0.4、第 2 章）
  - 展示侧：`agent/display.py` 是一组纯展示函数、不依赖 AIAgent；同一事件 CLI 渲染 spinner/emoji 单行进度，聊天平台发平实进度消息；平台差异止于入口适配器与展示渲染层，内核 persona/记忆/技能不感知平台。（第 26 章 26.4）

## 18. 调度与后台任务

- **Cron / Schedule / Jobs / 后台运行**：
  - Cron 任务声明式落盘 `jobs.json`，原子写（先 `.tmp` 再 replace）；mini `CronJob` 字段 `id/name/schedule/prompt/skills/deliver/enabled/next_run/last_run/last_status/run_count`。（第 24 章 24.1）
  - 真实 `JOB_DEFINITION_FIELDS` 冻结集合（作者字段）：`name/prompt/skills/skill/model/provider/base_url/script/no_agent/monitor_script/monitor_url/context_from/schedule/schedule_display/deliver/origin/enabled_toolsets/workdir/attach_to_session/reasoning_effort/failure_deliver/timezone/grace_minutes/jitter_seconds/catch_up/wrap_response`；调度器推进字段 `next_run_at/state/last_status/run_count` 合并外部记录时保留不动。（第 24 章 24.1、`cron/job_definition.py` L22–28）
  - schedule：mini 支持 `every:30s|5m|2h`（单位 `s/m/h`，**无 `d` 分支**）与 5 段 cron（分 0–59/时 0–23/日 1–31/月 1–12/周 0–6，0 为周日）；真实 `parse_duration()` 支持 `m/h/d/day` 及裸单位，用 croniter 校验，支持自然语言短语与一次性 ISO 时间戳。（第 24 章 24.2）
  - `fire()`：`make_agent` 全新无历史 agent → `agent.chat(prompt)` → `deliver`（`local` 或 `platform:chat_id`）→ 回写 `last_run/last_status/run_count/next_run`；`CronFire` 字段 `job_id/name/fired_at/session_id/status/output/delivered_to/history_len/iterations/next_run`；快照 `history_len=2`（一条 user + 一条 assistant），两次触发 session_id 不同。（第 24 章 24.3、demo_24）
  - 技能正文以 `<skill name="...">…</skill>` 只读参考块拼在任务 prompt 前缀，属于本轮 prompt 一部分，不是系统提示缓存前缀。（第 24 章 24.3）
  - 真实 `attach_to_session` 可并入既有会话；`failure_deliver` 独立失败投递通道；`occurrences.py` 换算具体触发时刻（一次性、重复次数、宽限补跑、抖动）；mini 未实现这些。（第 24 章 24.2、24.5）
- **无人值守的安全边界**：
  - 三条无人路径：cron 定时触发、gateway 外部消息入口、子代理委派；四道防线——①入口授权 allowlist/DM 配对 ②命令审批 `ApprovalPolicy` ③技能/记忆写入闸 `write_approval` ④技能锁 pin/lock。（第 25 章 25.1、25.7）
  - 审批≠沙箱：隔离责任在可插拔执行后端，profile 隔离只限制爆炸半径；同一 profile 内后端共享同一执行环境。（第 25 章 25.6）
  - 外部 provider fire 认领顺序（`gateway/cron_fire.py` `_admit()`）：sessions-only 网关拒收（409）→ 预留一条在飞计数 → 等 scheduler bootstrap → 内置进程内调度器回 `gone` → 外部 provider `verify_fire(token)` 验崩 fail-closed 401 → 查 ESTOP 急停。（第 24 章 24.4）
  - yolo 按会话维度持有，压缩轮转/换会话 id 时旁路随会话迁移（`transfer_session_yolo`）；frozen 进程级 `--yolo` 全局生效，不可被会话级恢复覆盖。（第 25 章 25.2）

## 19. 可观测、回放与评测

- **日志 / 轨迹 / 快照 / VCR / 诊断**：
  - 回调：真实 `run_agent.py` 构造期 20+ 回调形参（工具开始/完成、终端读取、预览、连接、主题、通知、事件、反应等），按职责归并为 **8 类** `CALLBACK_KINDS`：`tool_progress / thinking / reasoning / clarify / step / stream_delta / tool_generated / status`。（第 27 章 27.1、第 21 节冲突 6）
  - 一轮回合触发顺序：`step`（每轮迭代开始）→ `thinking`（发起 API 调用前）→ `tool_generated`（模型生成工具调用、尚未执行）→ `tool_progress`（工具执行完成，带成功标志与字符数）→ `reasoning`（响应带推理片段，只记字符数、不进最终 content）→ `stream_delta`（纯文本定稿，记最终文本字符数）；`clarify` 交互工具触发；`status` 承载会话级事件（中断、预算耗尽、压缩、回退）。（第 27 章 27.2）
  - `CallbackBus` 按类别注册处理器、`emit()` 先记带 `t_ms` 时间戳事件再分发；`of_kind()` 过滤，`timeline()` 按 `t_ms` 排序可回放。（第 27 章 27.3）
  - 四类卡点定位：API 等待（thinking 之后长时间无 stream_delta/tool_generated）；工具执行（tool_generated 后 tool_progress 迟迟不回）；上下文压缩（status 记 compact/压缩摘要）；审批阻塞（tool_progress 缺失，审批分支直接返回错误）。（第 27 章 27.4）
  - 运行时统计：`IterationBudget` used/remaining；`FallbackChain.attempts`；`compressions` 列表；`AgentResult` 四状态位 `compressed/interrupted/budget_exhausted/fallback_used`。（第 27 章 27.5）
  - 轨迹导出：ShareGPT 格式 `conversations:[{from,value}]`，`from ∈ system/human/gpt/tool`；reasoning → ``；tool_calls → `<tool_call>{"name":…,"arguments":…}</tool_call>`；tool 条目前缀工具名；`redact_trajectory_value` 递归脱敏（密钥/邮箱/手机/口令），嵌入 tool_call JSON 先解码再按字段脱敏。（第 17 章 17.1、17.2）
  - `save_trajectory` 默认 `trajectory_samples.jsonl` / `failed_trajectories.jsonl`（`completed=False`）；独占锁包写 + flush（#12684）；条目带 `timestamp/model/completed`；`validate_sharegpt` 校验：仅 `{from,value}`、from 合法、value 非空、不连续 human/gpt、首条 system/human、末条 gpt、至少一轮 human/gpt；`meta.turns` 统计 human/gpt 数。（第 17 章 17.3）
- **教学工程的验收口径（demo 数、快照数、测试数）**：
  - 离线案例 32 个（prelude 2 + demo_01..30）；确定性快照 32 份 `outputs/expected/<stem>.txt`，`run_all.py --check` 归一化后逐行比对；`--update` 刷新快照。（附录 C、附录 D）
  - unittest 345 个用例、23 个文件（`test_*.py` 22 个 + `_helpers.py`），`python -m unittest discover tests -q` → OK；已修复 2 处缺陷：D-02 并发委派共享 sqlite 连接 → `SessionStore._lock` 串行化；D-03 `redact_enabled=False` 被绕过 → `_one()` 只 strip。（附录 D、README 测试段）
  - 命令：`python demos\run_all.py --check [子串]`、`python demos\run_all.py --update`、`python -m unittest discover tests -q`、`python word\check_includes.py`、`python word\build_word.py`、`python scripts\make_zip.py`。（附录 D）

## 20. 扩展机制

- **扩展点（插件 / middleware / hooks / 扩展 API）**：
  - 插件三来源（mini）：user（`home/plugins/<name>/plugin.py`）、project（`<project>/.hermes/plugins/<name>/plugin.py`）、entry_point；真实另有 bundled；优先级 project > user > bundled（真实）。（第 4 章 4.2）
  - `PluginContext` 注册面：`register_tool / register_hook / register_command / select_memory_provider / select_context_engine`；插件拿不到 agent 历史、模型或内部状态。（第 4 章 4.3）
  - 单选约束：`select_memory_provider`、`select_context_engine` 各自只能被一个插件选择，二次选择抛 `PluginConflictError`；坏插件 try/except 记 `PluginRecord.error`、`loaded=False`，不拖垮主程序与其他插件。（第 4 章 4.3）
  - 插件工具打 `plugin:<name>` 工具集，登记到 profile 作用域覆盖层（`_scoped_tools`），读取先覆盖层后全局；可按启用集合与平台开关，卸载重载时摘除恢复。（第 22 章 22.3）
  - 钩子：`pre_tool_call` 可 deny/rewrite，`post_tool_call` 只读观察；额外事件挂 `extra_hooks`。（第 21 章、第 22 章）
  - 真实 `PluginManager`（`hermes_cli/plugins.py` L288–319；`discover_plugins` L1033）：`scope_key/home_path/_saw_home/_discovery_lock=RLock`。（附录 B 第 4 章）
- **自修改边界（如有）**：agent 可自写/自改 SKILL.md、MEMORY.md/USER.md，但受 write_approval 挂起、linter 建议性报错、lock 拒绝、Curator 修剪约束；不可改内部循环、配置与他人锁定技能；技能 lock 后 agent 不能自解锁。（第 12、14、15、25 章）

## 21. 文档口径 vs 源码口径（冲突清单）

> 依据 `docs/source_map.md`「口径对照」表与附录 B TABLE 44；文档与源码冲突时以锁定源码为准，教程两写。

1. **记忆工具动作**：文档口径 `add/replace/remove`；锁定源码 `tools/memory_tool.py:108` 的 `_STORE_ACTIONS` 还含 `patch`（条目内子串替换）与批量 `operations`（全有或全无）。裁定：写「文档三动作 + 源码 patch/批量」；mini 实现 `add/replace/patch/remove`。
2. **`agent.max_turns` 默认**：文档/`agent/AGENTS.md:15` 写 "default 500"；锁定源码 `hermes_cli/config.py:1546` `resolve_turn_limit(raw, default=TURN_LIMIT_UNLIMITED)` 未配置即不限。裁定：两写；mini 为教学取 500。
3. **上下文引擎**：文档称 `context_engine.py`；源码实际是包 `agent/context_engine/`（`contract.py:182` `ContextEngine` ABC）。裁定：写真实包路径。
4. **`skill_commands.py`**：文档称独立文件；源码不存在同名文件，技能命令散在 `hermes_cli/cli_commands_mixin.py`、`tools/skills_tool.py` 等处。裁定：附真实路径。
5. **压缩阈值**：文档称预检 50%、Gateway 轮间 85%；`config_defaults.py:569` `"threshold": 0.50` 确认；85% 属 Gateway hygiene 侧配置（`gateway/run.py` L121–334 一带）。裁定：分别引用，不混为一个阈值。
6. **回调数量**：文档称「8 类回调」；`run_agent.py:253–266` 实际有 20+ 个回调形参。裁定：说明「按职责归并为 8 类」，平台/展示专用形参不计入。
7. **终端后端**：文档/大纲并列 7 种 local/docker/ssh/daytona/modal/singularity/vercel sandbox；`terminal_backends/backends.py` 的 `_ENV_BUILDERS` 内建为 local、docker、modal、daytona、vercel_sandbox、ssh、**device**；singularity 属插件目录注册后端。裁定：写「内建 7 个（含 device）+ 插件注册」。
8. **`delegation.max_iterations`**：文档口径默认 50；`agent/subagents/config.py` `_get_max_iterations()` 走 `resolve_turn_limit`，未配置/0/-1/unlimited 为不限。裁定：两写；mini 取 50。
9. **审批模块**：文档列 `tools/approval.py`、`approval_yolo.py`、`approval_wrappers.py`；三者均为薄 shim，真实流程在 `approval/` 包（`gate.py`、`yolo.py`、`write_approval.py`）。裁定：写「门面在 tools/，实现看 approval/ 包」。
10. **runtime provider**：文档称 `agent/runtime_provider.py` 的 `resolve_runtime_provider`；该文件不存在；实时解析在 `agent/agent_init.py:281` `_resolve_api_mode()`，注册表 `agent/provider_registry.py`，凭据池 `agent/credential_pool/`。裁定：按真实文件锚定；`resolve_runtime_provider` 只作为 mini 教学函数名出现。

## 22. 可引用的数字与金句（每条 ≤30 字，附章号）

- "the only agent with a built-in learning loop"（0.1 官方定位）
- 锁定 commit `9286307440b6863055f4bba3e2e643b0f7beead5`（附录 B）
- 五种入口：库 / CLI / Gateway / ACP / Batch（第 1 章）
- 25+ 平台适配器；plugins/platforms 实测 21 个目录（第 2 章）
- 18+ provider 与别名（第 8 章）
- 内建 7 后端（含 device）+ 插件注册 singularity（第 19 章）
- MEMORY.md 2200 字符（约 800 token）；USER.md 1375 字符（约 500 token）（第 12 章）
- 压缩 threshold 0.50；hygiene 0.85；keep_last 20（第 11 章）
- protect_first_n=3、protect_last_n=20；target_ratio 0.20（第 11 章）
- 工具错误上限 2048（上下文）/ 8192（日志）（第 18 章）
- 终端输出 2000 字符，60% 头 + 尾；未配置后端 127（第 19 章）
- session_search mini limit=5、max_chars=1200、最多前 12 词；真实 limit=20（第 13 章）
- Curator 合并 Jaccard ≥0.55；`deleted` 恒空列表（第 15 章）
- 工具/子代理并发 `min(4, n)`；子代理 MAX_DEPTH=1、max_concurrent_children=10（第 7、23 章）
- 八条危险规则；五种 Decision 结局；8 类回调（第 21、27 章）
- 缓存四断点，共享 TTL 5m 或 1h（第 10 章）
- 记忆合并失败上限 `_MAX_CONSOLIDATION_FAILURES_PER_TURN=3`（第 12 章）
- BatchRunner 默认 `claude-opus-4-20250514`、num_workers=4（第 5 章）
- 32 案例 / 32 快照 / 345 用例 / 23 测试文件 / 21 模块 + `__init__` / 约 3 900 行（附录 D）

## 23. 一句话对照钩子（给写作章用）

- **长驻 gateway-first**：一个内核活在 25+ 平台，会话按 session key 隔离、会话级锁串行，进程重启后从 SQLite 恢复。（第 2、4、30 章）
- **学习闭环运行时自写自修剪**：有界记忆 + FTS5 检索 + 自写 SKILL.md + Curator 归档合并 + ShareGPT 脱敏轨迹，产物全部落盘可追溯。（第三篇 12–17 章）
- **Cron 一等公民**：到点跑一次完整 agent 回合（全新无历史、技能注入、结果投递平台），不是 shell 定时；无人值守安全边界单列。（第 24、25 章）
- **模型中立**：三种 API 模式 + 18+ provider + 凭据池回退链，换模型不改循环；模式解析四级阶梯 first-match。（第 8、9 章）
- **隔离交给可插拔后端**：审批层只挡命令不造沙箱，本地后端 `isolated=False`，容器/远端后端承担路径与进程边界。（第 13、19、25 章）
- **缓存优先的长驻设计**：Prompt 三层会话内冻结，记忆走开始快照，临时通知走 volatile 临时层，缓存断点落在稳定前缀。（第 10、11 章）
