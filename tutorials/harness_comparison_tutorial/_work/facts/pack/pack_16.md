# 第 16 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 16. 子智能体与委派

- **机制名 / 内置 subagent 列表**：无内置子智能体；扩展注册一个 `task` 工具，参数 `description`（必填）+ 可选 `agent` 类型。真实工程方向另需深度限制、超时与中断传播、并行上限、父级追踪标识、结果大小截断、子 Agent 能否写文件等，教学均未实现。（第11章 11.1）
- **隔离 vs fork / 上下文继承**：最小实现创建新 `Agent` 实例，使用与主 Agent 相同 `streamFn`（真实可换更便宜模型）、专用系统提示、只读工具，不传主会话消息；`await subAgent.prompt(description)` 后把 `getLastAssistantText()` 作为工具结果返回。子 Agent 的工具调用与事件不广播给主会话订阅者，只回最终文本，即上下文隔离。fork 上下文（复制父会话消息给子 Agent）是可选方向，教学未实现。（第11章 11.1）
- **预算（并发 / turn / 超时）**：教程未给出并发数、turn 上限或超时预算；仅列为生产待补项。（第11章 11.1）
- **结果契约 / 回灌**：子 Agent 最终文本作为一条 `toolResult` 回灌主会话；对照 Deep Agents `SubAgentMiddleware`（声明式 `SubAgent` / 编译期 `CompiledSubAgent`，经 task 工具调用，支持 fork 上下文、独立中间件栈与结构化输出）；PI 路线把这些显式暴露在扩展里，由实现者决定边界。（第11章 11.1）


<!-- ===== DeepAgents ===== -->
## 16. 子智能体与委派

- 机制名 / 内置 subagent 列表：`SubAgentMiddleware` + `task` 工具；若规格中无同名子代理，默认自动插入 `general-purpose`（描述「通用子智能体，适合委派需要独立上下文的多步子任务」）；重名抛 `ValueError("duplicate subagent names")`（第13章「子智能体：isolated 默认边界」，subagents.py L14–107）。`SubAgentSpec` 字段：`name / description / system_prompt / tools / mode(isolated|fork) / model / middleware`。
- 隔离 vs fork / 上下文继承：
  - 默认 isolated：子代理只看到自身系统提示与委派描述，看不到父对话历史；父子共享同一 backend，文件是共享副作用，消息历史才隔离（第13章）。
  - fork（beta，运行时触发 `LangChainBetaWarning`）：继承父历史消息与系统提示；教学版 `child_messages=[*state.messages[:-1], HumanMessage(description)]`、`child_system=state.system_prompt`；`messages[:-1]` 去掉刚生成的含 task 调用的助手消息，避免子代理看到递归委派自身（第14章「fork 子智能体与上下文继承（beta）」）。
- 预算（并发 / turn / 超时）：子代理 `max_turns` 继承父代理；并发调度、子代理间通信教程未涉及；当前为父代理经 `task` 工具同步调用子代理的层级委派（第13、15章）。
- 结果契约 / 回灌：只回传最终文本结论作为 task 工具结果进入父消息历史，完整子对话不回传；运行记录含 `name / mode / parent_message_count / child_message_count / child_saw / result / status`，写入 `self.runs` 与 `state.extra["subagent_runs"]`（第13章）。
- 权限收窄三层（真实口径）：`SubAgentSpec.tools` 工具白名单；`spec.middleware` 追加自己的 deny 规则/审批包装；子代理须在自己规格的 `interrupt_on`（或权限 interrupt 规则）显式声明审批门槛，父顶层 `interrupt_on` 不自动继承；无论哪种模式，都不能把父代理要求审批的工具在子代理里改成免审批（第13章「进阶追问」）。
- 教学版漏判点（须主动讲出）：① 构造子 `MiniDeepAgent` 时只传 model/tools/middleware/backend/max_turns，未传 `permissions=`，空规则表在无命中时兜底 allow，等于隐式放开父权限；② `_tool_operation` 只识别 read_file/ls/glob/grep（read）与 write_file/edit_file/delete（write），shell/execute 返回 None，不套文件路径规则（第13、14章）。
- fork 下的中间件与审批：真实 fork 会继承父的自定义 middleware 列表（同名条目被覆盖），但父顶层 `interrupt_on` 不会自动变成子代理的 HITL 中间件；每个 SubAgent 要在自己规格显式配置 interrupt_on，否则 fork 子代理调用写文件/shell 等工具不会暂停等审批；HITL 依赖 checkpointer，子图中断后父图 invoke 返回的 `__interrupt__` 与 `Command(resume=...)` 需由调用方按父子线程关系处理，这是 beta 阶段最易被忽略的边界（第14章）。
- 子代理失败处理：真实子代理可能超时、返回空结论或工具报错；父代理应要求结构化结论，task 结果为空或错误时重试一次或降级自己完成；教学版在子代理结果为错误或空时把内容回传，由父脚本模型据此决策（第15章）。


<!-- ===== DSH / Cordis ===== -->
## 16. 子智能体与委派

- **机制名 / 内置 subagent 列表**：`SubagentRegistry`（subagents.ts，第 18 章）注册表型服务；`SubagentProvider` 契约 `name + run(task, options)`；教学实现 `InProcessSubagentProvider` 把 runner 函数包成 Provider。
  - **真实 DSH 六类 Provider**（第 18 章术语卡）：进程内 **spawn**、**fork**、**dsh SDK**、**ACP**、**Codex**、**Claude Code**；教学版只实现进程内 spawn/fork 的抽象。真实 base 包含 `dsh-subagent`、`dsh-subagent-spawn`、`dsh-subagent-fork`、`dsh-subagent-claude-code`、`dsh-subagent-codex`、`dsh-subprocess-local`（base 包 package.json）。
- **隔离 vs fork / 上下文继承**：
  - `spawn`：隔离执行单元，不继承父事件，只带任务描述，上下文干净（第 19 章）。
  - `fork`：继承父会话前 `inheritedEventCount` 条事件（`structuredClone` 深拷贝 payload）；默认全量复制，风险是子上下文包含父全部工具输出与历史，token 成本高且敏感数据外泄（第 19 章）。
- **预算（并发 / turn / 超时）**：教学版不规定跨进程审批归属、超时与取消传播；跨进程接入必须对齐：上下文继承范围、cwd/沙箱、权限与审批归属、超时取消、结果格式与错误映射、生命周期清理（第 18 章自测题）。生产建议父进程代答审批（保留统一审批 UI 与审计）或子运行时自带策略，无人应答一律拒绝（第 18 章）。
- **结果契约 / 回灌**：`SubagentResult` 由 runner 返回；注册表 `run(providerName, task, options)` 查不到抛 `子代理 Provider 不存在：${providerName}`，否则调 `provider.run`；`list()` 返回 provider 名数组（第 18 章）。


<!-- ===== OpenCode ===== -->
## 16. 子智能体与委派

- 机制名 / 内置 subagent 列表：`subagent` 工具（runtime `startSubagent`）；内置可作子代理：`general`（通用）、`explore`（只读探索）、`compaction/title/summary`（隐藏）；`build/plan` 为 primary，不能当子代理（第21、22章）。
- 隔离 vs fork / 上下文继承：子会话是普通 session，带 `parentID`、独立消息流；模型继承顺序 `input.model ?? agent.model ?? parent.model`；providerID 继承 `input.providerID ?? runtime.subagentProviderID ?? parent.meta.providerID`。权限以父规则决策为天花板，再用子 agent 规则收紧；子会话不继承父消息历史（第22章「Subagent：后台任务、权限收窄与结果回灌」）。
- 预算（并发 / turn / 超时）：`subagentDepth` 默认 **1**（`options.subagentDepth ?? 1`），超限错误码 `subagent_depth`；教程未显式给出子代理并发数、turn 上限或超时预算。守卫三则：父规则 deny `subagent` → `permission_denied`；深度超限 → `subagent_depth`；primary agent 当子代理 → `agent_not_subagent`。
- 结果契约 / 回灌：job 对象 `{id, childSessionID, parentSessionID, status, done}`，`done` 是等子会话跑完的 Promise；子会话整次 drain 跑完后，取最后一段 assistant 文本包成 `<subagent agent="…" session="…">…</subagent>` 的 **steer** 消息进父 inbox，发 `session.subagent.result`；父若空闲则自动触发 drain。模型选择顺序外，回灌文本是子代理唯一回传内容。
- 子代理生命周期与事件：起手发 `session.subagent.started {jobID, from, to, agent}`；子会话用 `You are a subagent spawned by another session. Work on the task and report back.` 前缀拼接 prompt，`source='subagent'`；job 状态 `running → done/failed`，失败记 `job.error`。子会话 `meta.subagent=true`、`meta.providerID` 继承链同模型；父会话不在 running 集合时才补触发 drain（第22章 runtime.ts `startSubagent`）。


<!-- ===== DeerFlow ===== -->
## 16. 子智能体与委派

- **机制名 / 内置 subagent 列表**：`SubagentExecutor` + `SubagentConfig` + `Registry` + `SubagentExecutionCapacity` + `turn_budget` + `acceptance_checks` + `status_contract`（第 18–20 章）。注册表三来源：内置 `BUILTIN_SUBAGENTS`、托管（持久化 `ManagedSubagentDefinition`）、`config.yaml` `custom_agents`；`_MANAGED_SIGNATURE_TTL_SECONDS=1.0`；缓存签名→定义元组，只缓存签名不缓存不可变内容本身（第 18 章）。内置代理预算：general-purpose `max_turns=150`、bash `max_turns=60`（第 19 章）。
- **隔离 vs fork / 上下文继承**：执行器构造三组——身份上下文（`user_id, user_role, oauth_provider, oauth_id, run_id, channel_user_id, trace_id, deerflow_trace_id`）；执行资源（`tools, sandbox_state, thread_data, uploaded_files, thread_id, knowledge_scope, extensions, context_snapshot`）；策略运行时（`execution_capacity, acceptance_criteria, approval_runtime, agent_mcp_authority, parent_sandbox_skills`）。身份必须从父工具运行上下文捕获，不得从模型输入/配置推断（第 18 章）。工具白名单空=继承父级；显式列表独立生效；黑名单在白名单之上再排除；skills 白名单为空继承父级，空列表禁用子代理技能，显式非空列表独立生效且仍受宿主技能授权约束；技能正文运行时懒加载；`allowed-tools` 仅是兼容元数据，从不限制本子代理工具（第 18、19 章）。
- **预算（并发 / turn / 超时）**：真实 `SubagentConfig` 默认 `max_turns=50、timeout_seconds=900`；全局 `subagents.max_turns` 覆盖单代理值；全局 `subagents.timeout_seconds` 默认 1800 秒（30 分钟）分层叠加，900 仅在无不同全局值时生效；`disallowed_tools` 默认 `["task"]`（子代理默认不能再向下派一层）（第 19 章）。准入控制器 FIFO：`max_running / max_queued / admission_policy(reject|wait) / queue_timeout_seconds`；排队等待者只持有 future，不占有执行线程；取消优先于排队超时报告；显式失败 `SubagentCapacityRejected`、`SubagentCapacityTimeout`（第 19 章）。
  - mini `SubagentSpec`：`max_turns=4、timeout_s=10.0、turn_latency_s=1.0`；`SubagentBudget`：`max_concurrent=2、max_total=4、default_max_turns=4、default_timeout_s=10.0`；`CancelToken(cancelled/cancel_on_turn/reason)`，`should_cancel` 在 turn 边界检查，不打断进行中工具调用；`delegate` 生成 `execution_id=sa-0001`；`total_started ≥ max_total`→`rejected(max_total_exceeded)`；`active ≥ max_concurrent`→拒绝（第 18、19 章）。
- **结果契约 / 回灌**：真实状态枚举 `completed/failed/cancelled/timed_out/polling_timed_out`；Stop reason `token_capped/turn_capped/loop_capped/model_length_capped/model_stream_interrupted`。封顶但仍产出最终答复的运行保持 `status=completed`，封顶原因记 `subagent_stop_reason`；封顶且无可用输出才 `failed + stop_reason`；旧前端忽略未知字段，新增字段向后兼容（第 20 章）。结构化事实放在 `ToolMessage.additional_kwargs`：`subagent_status / subagent_stop_reason / subagent_error / subagent_result_brief / subagent_result_sha256 / subagent_model_name / subagent_token_usage / subagent_tool_receipts / subagent_receipt_verdict / subagent_acceptance_verdict`；哈希形状 `[0-9a-f]{64}` 约束；共享 fixture `contracts/subagent_status_contract.json` 跨 Python/TS 固定枚举；acceptance verdict 是校验 JSON 结构而非枚举（第 20 章）。
  - 验收叶子族：CSV 表头列、JSON 合法（50,000 字节封顶）、Markdown 标题精确匹配、JSON 顶层键集合、文件存在/非空（限定共享线程工作区路径域，越界 `checked=False` UNVERIFIED）、`file_written` 类型化声明、`tests_passed` 锚定到具体已记录执行；其余不可判定项 `checked=False` 渲染 UNVERIFIED，绝不静默通过。叶子布尔只用 `checked/holds`，`satisfied/verified/passed` 专属运行时硬门（第 20 章）。
  - mini `SubagentResult`：`execution_id/spec_name/task/status/output/turns/tool_calls/usage/error/elapsed_s/tool_call_id/events`；`check_contract(result, *, required_sections, min_chars, max_turns)` 返 `ContractReport(ok, violations)`；`execution_id↔tool_call_id` 双向映射 `correlations`（第 18、20 章）。


<!-- ===== Codex CLI ===== -->
## 16. 子智能体与委派

- 机制名 / 内置 subagent 列表：`AgentManager`（教学 `agents.ts`）；`SubagentRecord` 字段 agentId / threadId / role / parentThreadId / depth / status / messages；工具 `spawn_agent / send_message / wait_agent`（kind multi_agent）。内置角色 3 个：`default / explorer / worker`；角色可覆盖沙箱 / 审批 / 指令，模型缺省继承父线程（第 25 章）。
- 隔离 vs fork / 上下文继承：子代理为独立线程，带 parentThreadId、角色标签、深度与状态记录；教学消息板只向 SubagentRecord.messages 内存 append，**不投递到子线程输入、不唤醒或触发子代理运行**；`wait` 非阻塞，只取一次登记记录快照；`spawn` 内部 await submit 直到子任务 done/failed 才返回——教学版不存在处于 running 且可消费后续消息的子代理；已结束代理拒收消息（acceptedByDone=false）。
- 预算（并发 / turn / 超时）：深度守卫 `maxDepth` 默认 2（demo 压测设 1）；父深度加一得子深度，超限抛 `max depth exceeded`，工具层 spawnHandler 包成 toolError 失败结果，不崩父 turn。真实另有线程配额 `agent_execution_limiter` 限制并发总量，教学未实现；教程未涉及子代理独立 turn 超时。
- 结果契约 / 回灌：子代理摘要经 SubagentRecord.status / messages 回灌父侧；教学 `sendMessage` 查到代理不存在或状态不是 running 直接返回 false，消息不入序列。角色覆盖项：`AgentRoleOverrides` 可指定沙箱模式、审批策略、指令与可选模型；`apply_role_to_config` 把角色受限覆盖叠到父会话配置上，模型缺省继承父线程（第 25 章）。真实锚点：`registry.rs:85` session_depth、`:93` `next_thread_spawn_depth`（饱和加一）、`:97` `exceeds_thread_spawn_depth_limit`（depth > max_depth）；`role.rs:30` `DEFAULT_ROLE_NAME = default`、`:48` `apply_role_to_config`、`:33` `AgentRoleOverrides`；`control.rs:105` `LocalAgentControl`、`:145` `send_input`（向已有代理线程投递输入）；`multi_agents.rs:1 / :88-92`；`multi_agents_spec.rs:76` `create_spawn_agent_tool_v1`、`:100` 工具名 spawn_agent；`in_memory.rs:47` `InMemoryMessageBoards`、`:76` `InMemoryAgentMessageBoard`（句柄释放后状态回收、无持久化）（第 25 章）。


<!-- ===== Hermes Agent ===== -->
## 16. 子智能体与委派

- **机制名 / 内置 subagent 列表**：`delegate_task`（单任务）/ `delegate_tasks`（并行多任务）；真实 `tools/delegate_task_tool.py`、`tools/delegate_tool_tasks.py`、`agent/subagents/`（`spawn.py`、`config.py`）。（第 23 章、附录 B）
- **隔离 vs fork / 上下文继承**：全新会话、隔离上下文，`inherited_messages=0`，不复用父对话历史；`task_id = task_<uuid hex[:6]>`；深度父=0、子=1，`MAX_DEPTH=1`，更深需显式配置 `max_spawn_depth`；子代理禁用工具默认含 `clarify/memory/cronjob`。（第 23 章 23.1、23.2）
- **预算（并发 / turn / 超时）**：独立 `IterationBudget`；真实并发上限 `max_concurrent_children=10`，另有单次调用任务数上限、单次委派成本上限；按 group 分组投递（同一 group 结果等齐后一条消息回来）；默认不挂墙钟硬超时（`DEFAULT_CHILD_TIMEOUT=None`），靠心跳 stale 监控，`delegation.child_timeout_seconds` 才显式开启。（第 23 章 23.3）
  - **口径冲突**：`delegation.max_iterations` 文档口径默认 50；真实 `agent/subagents/config.py` `_get_max_iterations()` 走 `resolve_turn_limit`，未配置/0/-1/unlimited 为不限；mini 教学镜像取 50。（第 23 章 23.3、第 21 节冲突 8）
- **结果契约 / 回灌**：`DelegationResult` 字段 `task_id/task/output/status(ok/budget_exhausted/error)/iterations/budget/session_id/child_history_len`；结果回填为一条工具结果，按原调用顺序回灌。（第 23 章 23.4）
  - `delegate_tasks` 并行 `ThreadPoolExecutor(max_workers=min(max_workers, len))`，futures 顺序 = 任务列表顺序，顺序回填。（第 23 章 23.4）
