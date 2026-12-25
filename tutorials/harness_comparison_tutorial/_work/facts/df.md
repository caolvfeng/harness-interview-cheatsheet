# DeerFlow 事实卡（bytedance/deer-flow 样本）

> 口径说明：本卡分两条轨——**真实 DeerFlow 口径**（锁定 commit 源码，LangGraph + FastAPI Gateway，非自研图引擎）与**教学内核 mini_deerflow 口径**（纯 Python、自实现极简 StateGraph，离线复刻概念命名与行为契约）。凡教程未给出具体数值/函数名处，写“教程未涉及”，不用通用知识补。出处标注章号；0.x 为前置课。

## 0. 身份卡

- **样本名（全名+简称）**：DeerFlow（教程简称 DeerFlow；教学内核 `mini_deerflow`）。
- **仓库 / 组织**：`bytedance/deer-flow`；harness 子包 pyproject 名 `deerflow-harness`（0.1、附录 B）。
- **语言与形态**：Python；生产形态为“Harness 框架 + 可部署平台”——harness 层提供装配、中间件、工具/沙箱/技能/MCP/子代理/记忆等运行时原语，app 层为 FastAPI Gateway、路由、鉴权、渠道接入与前端（第 1、30 章）。
- **基线版本 / commit**：`8466bb9ec06b518a254625ec0c9268ad8aea7ceb`（提交时间 2026-12-24 23:07:07 +0800，标题 `fix(gateway): wait for committed run status in AgentRuns.wait() (#9715)`）；backend 版本 `2.3.0-dev`，requires-python `>=3.12`；harness 子包版本同为 `2.3.0-dev`（附录 B、附录 E.1）。注意：2.3.0-dev 是仓库源码版本，不代表 PyPI 已发布 2.3.0（附录 B）。
- **一句话定位（≤40 字）**：构建在 LangGraph 之上的 Agent Harness 与可部署服务平台，在图之上填满工程契约（第 30 章、附录 D.1 题 1）。
- **五大特色**：
  1. Harness/App 单向依赖：app 可 import deerflow，deerflow 不得反向 import app（0.1、附录 B）。
  2. 完整服务面：FastAPI Gateway + SSE + IM 渠道 + 调度任务 + 审批 + 审计（第 24、30 章）。
  3. 沙箱 Provider 抽象 + 租约 + 统一虚拟路径 `/mnt/user-data/...`，本地/Docker/AIO 多后端（第 13、30 章）。
  4. MCP 全生命周期托管：会话池、OAuth、工具路由、长任务、用户级配置（第 16、17、30 章）。
  5. 子代理运行时编排：后台委派、并发/总数/turn/超时预算、确定性验收清单、结构化结果契约（第 18–20 章）。
- **核心代价 / 短板**：
  1. 子系统多（approvals/authz/knowledge/channels/scheduler…），学习曲线陡，需按链路读源码（第 30 章）。
  2. 隔离强度与运维成本正相关：容器/远端沙箱要管理生命周期、镜像与网络（第 31 章故事 2）。
  3. 作为库嵌入成本高，依赖较重；嵌入轻量性评分低于库型框架（第 30 章）。
  4. 生产链路长：检查点持久化、run 级归属与回滚、多租户配额、事件落库均为生产必补项（第 31 章）。
  5. 教学内核 mini 是同步内存实现，无外部 provider、真实容器沙箱、多租户持久化与分布式并发，不能与生产等价（第 31 章、附录 E.1）。
- **教程结构**：第零篇 0.1–0.4 前置课；第 1 篇架构主线（第 1–5 章）；第 2 篇装配/模型/上下文（第 6–10 章）；第 3 篇工具/沙箱/技能（第 11–17 章）；第 4 篇子代理与长任务（第 18–21 章）；第 5 篇持久化/流/网关（第 22–26 章）；第 6 篇工程化/对比/求职（第 27–31 章）；附录 A–E。教学工程：32 个离线 demo、32 份确定性快照、13 个测试文件、123 个 test method、452 条 assert 断言；`mini_deerflow` 把每个子系统收敛成单文件，复刻概念命名与行为契约，不复刻真实目录结构（附录 A、附录 C）。

## 1. 总装与组件地图

- **入口 / 装配函数 / 装配顺序**：
  - 真实双入口：`make_lead_agent(config)` 是 LangGraph Server ABI 图工厂，仅返 `.graph`，等于 `assemble_lead_agent(config).graph`；`assemble_lead_agent(config, app_config=None, skill_storage=None)` 返 `LeadAgentAssembly(graph, descriptor 可选, effective_model)`，Gateway worker 用此显式装配结果，不从 LangGraph 私有运行时键反推（第 6、29 章；`agents/lead_agent/agent.py` L950–999）。
  - `agents/__init__.py` 公共出口只暴露图工厂与状态类型：`create_deerflow_agent`、`RuntimeFeatures`、`Next`、`Prev`、`make_lead_agent`、`SandboxState`、`DeltaThreadState`、`ThreadState`；`make_lead_agent` 必须是模块级具体函数（LangGraph Server 从模块 `__dict__` 解析工厂，只挂 `__getattr__` 不可见），内部先 `prime_enabled_skills_cache()` 再委托 factory，其余懒加载（0.1）。
  - 中间件两段装配：`build_lead_runtime_middlewares`（共享运行时）+ `build_middlewares`（lead 专属追加）；三层组织——Layer1 外层包装（输入净化、知识范围、工具输出预算、结果净化+条件 PII 脱敏）；Layer2 before_agent 钩子（线程数据、上传清单、沙箱租约）；Layer3 尾部（悬空调用修补、LLM 错误处理、回执账本、产物句柄解析、授权守卫、沙箱审计、写前拦截）（第 5 章）。
  - `_complete_assembly`：把 recursion_limit 折叠进装配；descriptor 哈希每个工具 description+schema 并探测每个中间件；零观察者快路径（无 agent assembly observers 且无 `capture_requested()`）时 `descriptor=None`（第 6 章）。
  - mini 入口：`build_lead_agent(...)` 对应离线工厂；`assembly()` 产出工具表、技能清单、policies 与 descriptor_hash；默认沙箱 provider 种子 `seed_default_skills`，默认压缩器 `ContextBudget()`，默认链 `default_middlewares()`（第 6 章）。
- **组件清单（名称 + 职责）**：
  1. `LeadAgent` / 主编排图：模型—工具循环骨架，每 run 独立 `_Session`，装配定义复用、会话状态隔离（第 5、31 章）。
  2. `ThreadState`：线程状态与归约通道（0.2、第 2 章）。
  3. 中间件链：横切关注点（目录、上传、上下文预算、记忆、审批、观测），可按配置开关与排序（第 5 章）。
  4. 模型工厂 + fallback 链：多供应商构造、降级与授权过滤（第 7 章）。
  5. 上下文压缩器：摘要压缩 + 工具输出裁剪（第 8 章）。
  6. 工具注册表：builtin/configured/mcp 三来源、deferred 延迟发现、签名哈希（第 11 章）。
  7. 沙箱 Provider + 租约管理器：实例获取/复用/释放、容量控制、虚拟路径映射（第 13 章）。
  8. 技能目录（SkillCatalog）：frontmatter 解析、检索、渐进披露（第 15 章）。
  9. MCP 客户端 + 会话池：JSON-RPC 握手、连接复用、空闲淘汰（第 16、17 章）。
  10. 子代理执行器 + 注册表 + 准入控制器：委派、预算、验收、结果契约（第 18–20 章）。
  11. `RunManager`：run 状态机、二级索引、准入/快照锁、终态提交（第 3 章）。
  12. `RunEventStore`：事件落盘、seq 递增、消息/普通事件分离（第 22 章）。
  13. `StreamBridge`：事件→SSE 帧、断线续传、值快照（第 23 章）。
  14. 检查点器：线程状态快照、恢复、fork（第 4 章）。
  15. 记忆管理器：按 `(agent_name, user_id)` 分桶、检索注入、写回（第 27 章）。
  16. 工作区变更记录器：run 前后快照对比、diff、产物清单、指纹（第 28 章）。
  17. Gateway（app 层）：路由、鉴权、归属校验、渠道适配（第 24 章）。
- **一句话总结“它怎么被拼起来”**：app 层 Gateway 把 HTTP 入口交给 harness 层 RunManager；RunManager 驱动装配好的 LeadAgent 图，图内中间件链先注入上下文再调模型，模型 tool_call 经注册表/沙箱/子代理执行，结果回状态进下一轮，事件全程入 EventStore 并由 StreamBridge 推送；harness 不感知 app 的路由与鉴权（0.1 拓扑图、第 31 章白板图）。

## 2. 模型接入

- **Provider 抽象 / 支持的供应商**：真实工厂 `create_chat_model(name, thinking_enabled=False, app_config=None, attach_tracing=True, model_overrides=None, **kwargs)`；`name` 空→`config.models[0]`；`resolve_class` 映射 `ChatOpenAI→GuardedChatOpenAI`、`ChatDeepSeek→GuardedChatDeepSeek`、`ChatAnthropic→GuardedChatAnthropic`（第 7 章）。
- **流式 / 工具调用格式**：教程未单列流式协议字段；工具调用经 LangChain 工具 schema 适配；图根部已挂 tracing 时必须 `attach_tracing=False`，否则重复 span（第 7 章）。
- **回退链 / 重试 / 凭据**：`resolve_model_fallbacks` 去重自身/重复项；未知名告警跳过；授权过滤；构建失败跳过；套用备选自身窗口/输出上限/视觉；同一 `model:use` 策略，授权解析失败 fail closed。`None` 覆盖值忽略；覆盖在 thinking/Codex 变换之前施加（第 7 章）。
  - mini：`ModelSpec(name/provider/底层模型名/max_tokens/thinking·vision/fallbacks/api_key_env/温度)`；`FallbackChatModel` 记 `attempts {model, ok/code}`，仅 retryable 继续降级；`ModelError(code/message/retryable)`；validate 要求 `max_tokens>0`、fallback 已注册、非 scripted provider 的 `api_key_env` 前缀须为 `OPENAI_`/`ANTHROPIC_`/`DEEPSEEK_`/`ARK_`/`GEMINI_`；`_build_chain` 检测环；`resolve(requested, default)`（第 7 章）。
  - mini 默认模型 `local-scripted`（max_tokens 4096，无 fallback）；`local-fallback`（max_tokens 2048，fallback→local-scripted）；demo_07 覆盖：主模型 retryable 限流、strict non-retryable `auth_failed`、全败 `no_candidates`（第 1、7 章）。
- **模型配置在哪**：真实 `AppConfig.models` 与运行配置；模型名/thinking/overrides 经装配层传入工厂；mini `AppConfig.models`、`default_model="local-scripted"`（第 1、7 章）。

## 3. 主循环（Loop）

- **名称与入口**：真实执行底座是 LangGraph 图（非自研 loop）；worker 侧入口 `run_agent(bridge, run_manager, record, *, ctx, agent_factory, graph_input, config, thread_incarnation, stream_modes, stream_subgraphs, interrupt_before, interrupt_after, knowledge_scope)`（`runtime/runs/worker.py` L1154，文件 4649 行）。mini 入口 `LeadAgent.run(thread_id, input_text, run_id, user_id, interactive, event_sink)`；循环节点顺序 `prepare → agent → tools → (agent 直到无调用)`（第 29、31 章）。
- **一次 turn / step 的步骤序列**（mini 教学链，第 5、31 章白板图）：
  1. prepare 节点：初始化 thread_data（`/mnt/user-data/{workspace,uploads,outputs}`）、todos/goal，解析斜杠命令激活技能。
  2. 中间件 pre_model 钩子依次跑：线程数据→上传清单→沙箱→摘要→标题→待办→看图→澄清→用量→记忆→技能激活→工具输出预算（mini 默认 12 个）。
  3. 模型调用：装配可见工具 schema，产出回复或 tool_calls。
  4. 工具执行：回执缓存→取工具→审批检查→参数校验→handler→结果包装。
  5. 工具结果回写状态，进入下一回合；无 tool_call 则结束。
- **停止条件 / 最大轮次 / 中断点**：
  - mini `AppConfig.recursion_limit=12`；policies 中 `max_turns=8`；子代理默认 `max_turns=4`（第 1、6 章）。
  - 真实 turn 预算经 `turn_budget.py` 换算成 LangGraph `recursion_limit`：recursion_limit 数的是超步（每个图节点一次），每条中间件 hook 编译成自己的节点（`{middleware}.before_model`、`{middleware}.after_model`），一个回合成本 = before_model 节点 + model + after_model 节点 + tools；不能把 `max_turns` 直接透传成 recursion_limit（第 19 章）。
  - 中断点：审批中断（`__interrupt__`）、GraphBubbleUp（interrupt/pause/resume）穿透上抛；LoopDetectionMiddleware（`max_repeats=3`）可选，不在默认链（第 5、12 章）。
- **RunManager 运行态**：真实 `RunManager` 持有 `_runs`（run_id→RunRecord）与 `_runs_by_thread`（thread_id→有序集合）二级索引；`asyncio.Lock + AsyncKeyedLockTable` 做准入/快照锁；可选 `RunStore` 持久化；`persistence_retry_policy`；记录 `worker_id`；心跳任务与孤儿恢复 `RecoveryTerminalPublisher`；终态提交凭证先暂存确认落库再定稿（第 3 章）。心跳开启时用 `RunOwnedSaver` 包裹 checkpointer，使检查点归属当前 run，便于取消/回滚按 run 清理；预运行快照完成前收到取消 fail-closed（0.4、第 29 章）。
- **与别家不同的地方**：真实图执行与 checkpoint 由 LangGraph 承担，DeerFlow 只在图之上填装配、上下文、工具、服务面；mini 为离线教学自实现极简 StateGraph，不能把教学替代品说成生产实现（附录 D.1 题 1、附录 E.1）。mini `create_run` 生成 `run-0001` 格式；`cancel` 对终态 run 返回 False；`execute` 三路返回 dict(status/output/error/checkpoint_id)、二元组或普通字符串；异常→failed，错误码 `runner_error`；成功事件输出截到 200 字符；取消事件幂等（第 3 章）。demo_03：run-0001 completed（finished_seq 3）、run-0002 failed（runner_error，finished_seq 3）、run-0003 cancelled（finished_seq 2），共 8 事件，线程 `t-lifecycle`（第 3 章）。

## 4. 会话 / 事件 / 协议

- **会话模型**：以 thread 为单位；消息角色 `system / human / ai / tool`；`add_messages` 归约：同 id 原位覆盖、新 id 追加、稳定顺序；真实口径缺 id 消息先补 UUID（第 2 章）。ThreadState 通道见第 2 节/第 16 节；mini `state_keys` 15 个：`active_skills、approval_decisions、artifacts、goal、messages、run_id、sandbox、thread_data、title、todos、trace、uploads、usage、user_id、viewed_images`；`usage` 用 `sum_usage` 逐字段相加，`trace/context_reports` 用 `append_list`，其余默认覆盖（第 2 章）。
- **事件流 / 持久化**：真实 `RunEventStore` ABC 七条保证——事件可检索；同线程 seq 严格递增；`list_messages` 只返 `category="message"`；`list_events` 返指定 run 全部；信封字段齐全；`find_latest_ai_message_run_ids` 空输入不做存储；可变输入与返回记录与存储状态隔离（深拷贝）。方法 `put / put_batch / put_if_absent`（幂等，返 `(record, created)`）（0.3、第 22 章）。`RunJournal`（LangChain `BaseCallbackHandler`）把回调采集到事件存储，`flush_threshold` 默认 20，`progress_flush_interval` 默认 5.0 秒；`deerflow_loop_bound=True`、`run_inline=True`（第 22 章）。
  - mini `InMemoryRunEventStore.append` 校验 seq 连续（违例 `ValueError`）；`list(run_id, after_seq=0)` 过滤；`types()` 返类型清单；无 category 分离、无 `put_if_absent`、无批量刷盘与 DB 后端（第 22 章）。
- **对外协议**：HTTP REST + SSE（Gateway）；MCP 侧为 JSON-RPC 2.0（stdio/SSE/HTTP 传输）；SSE 帧 `id: <seq>\nevent: <type>\ndata: <JSON>\n\n`（0.3、第 23、24 章）。
- **断线重放 / 多客户端一致性**：真实桥接层只认 `Last-Event-ID`；`after_seq` 属存储层 REST 分页，两层不做取大值合并（0.3、第 23 章）。`StreamGap` 保留 `requested_event_id / earliest_available_event_id / latest_available_event_id`，缓冲内无保留时边界为 `None`；订阅者落后到缓冲外返 StreamGap 并停止，不伪造完整重放（第 23 章）。哨兵 `HEARTBEAT_SENTINEL(__heartbeat__)`、`END_SENTINEL(__end__)`；生产者租约状态 `untracked / active / expired`（第 23 章）。mini `StreamBridge` 游标取 `after_seq` 与解析后 Last-Event-ID 较大值（教学简化）；`max_values_snapshots=3`，超上限淘汰最旧快照（0.3、第 23 章）。prelude_02：7 事件，run_id `run-0001`，`after_seq=2` 续传 5 帧（0.3）。

## 5. 中断与恢复

- **检查点 / 恢复机制**：真实检查点双模式 `full/delta`；进程启动后冻结；`CheckpointModeMismatchError`（跨模式读取）、`CheckpointModeReconfigurationError`（热切换）；`freeze_checkpoint_channel_mode / freeze_checkpoint_snapshot_frequency`；fail-closed；仅 `full→delta` 迁移被支持。快照节奏 `snapshot_frequency` 必须为正、restart-required、不写入检查点元数据；模式未冻结时 app config 决定、客户端 configurable 键被忽略；冻结后内部注入键（worker/网关）或 app config 必须匹配（0.2、第 4、29 章）。`build_state_mutation_graph` 编译专用单节点图（`_finish_state_mutation` 写完即结束，无待办 next）；`state_schema` 必须是助手图编译时的有效 schema，否则中间件贡献通道被静默丢弃（第 4 章）。
  - mini `InMemoryCheckpointer`：`checkpoint_id` `cp-000001` 单调；`get` 无 id 取末条；fork 写 `parent_id` + `metadata.forged_from`；恢复 `invoke(None)`，resume 补丁先合并、清除 `__interrupt__`；恢复必须有 checkpointer（第 4 章）。`Checkpoint` 字段 `thread_id/checkpoint_id/step/next/state/parent_id/status/metadata`（0.2）。
- **中断类型**：审批中断（HITL，工具调用挂起）；工具异常冒泡（GraphBubbleUp）；取消/超时；崩溃恢复。mini RunStatus：`queued/running/completed/failed/cancelled/interrupted`；`TERMINAL={completed, failed, cancelled, interrupted}`（第 3 章）。
- **恢复的关键条件**：恢复必须持有检查点；节点返回 `__interrupt__` 时该节点尚未完成，恢复重跑当前节点并合并 resume 决策；审批决策以 `approval_decisions` 注入续跑；审批中断时不能提前释放沙箱租约（第 4、25、附录 D.2 题 10）。demo_04：4 条 cp-000001..04，从 cp-000002 恢复；fork cp-000008，`parent_id=cp-000002`，`forked_from=t-resume/cp-000002`（第 4 章）。

## 6. 系统提示装配

- **分层 / 来源**：真实系统提示保持静态；动态上下文（当前日期 + 可选记忆）由 `DynamicContextMiddleware` 作为 `<system-reminder>` 注入首条 HumanMessage，以复用前缀缓存（第 5 章）。记忆文本落在 `<memory>` 块 element-text 位置，后端必须 HTML 转义 `<`、`>`、`&`（否则 `</memory>` 闭合注入块）（第 27 章）。技能经 `SkillActivationMiddleware`：`/skill-name` 开头确定性加载完整 SKILL.md；`slash_source_owner_token=secrets.token_urlsafe(24)`（第 5 章）。
- **静态 vs 动态 / 缓存稳定性**：系统消息每回合重建，固定 `SYSTEM_MESSAGE_ID`；运行时数据块单独成 HumanMessage；保持系统提示静态以复用前缀缓存（第 5 章）。`durable_context_snapshot` 是冻结持久上下文视图，重放时套用当前 PII 策略；稳定策略保留提示前缀，后续变更以追加隐藏消息 ride 上（0.2、ThreadState 注释）。
- **具体文件或函数**：`DynamicContextMiddleware`、`SkillActivationMiddleware`、`DeferredToolPromotionAuditMiddleware`（有 deferred_names 时）、`DurableContextMiddleware`（摘要前捕获已完成委派与已加载技能，再注入持久上下文通道）（第 5 章）；mini 运行时数据块用 `RUNTIME_DATA_TAG` 包裹（第 5 章代码段）。
- **分层来源中的 AGENTS.md / 项目记忆文件**：教程未涉及该类静态项目指令文件。

## 7. 上下文压缩（Compaction）

- **触发条件**：mini `ContextBudget` 默认 `max_tokens=900、keep_last=4、summary_max_chars=220、tool_output_max_chars=600`（demo_08 用 240/3/180/160）；`compact()` 在 before ≤ budget 时原样返回（第 8 章）。真实 `SummarizationEvent`、`ContextCompactionResult(summary_text, messages_to_summarize, preserved_messages, total_tokens, task_history)`；压缩禁用抛 `ContextCompactionDisabled`；`_safe_load_agent_config` 失败返 None，记忆刷新 fail closed（第 8 章）。
- **保留窗口 / 摘要位置 / 二次压缩**：system 与对话分离；`_safe_split_index` 起点落在 ToolMessage 时回退越过配对调用消息；较早消息摘要；摘要为 SystemMessage，`metadata.kind=compaction_summary`（第 8 章）。
- **历史落盘 / 驱逐策略**：教程未给出历史落盘（spill to disk）与二次压缩的生产实现细节；面试口径为“生产还要考虑工具结果卸载、历史落盘与按需召回，不能只靠截断”（第 31 章题 5）。
- **真实口径 vs 教学简化**：mini token 估算为启发式——中文按字符、英文按 4 字符；真实计数依赖具体模型 tokenizer（第 2、8 章）。摘要中间件 `summarization_middleware.py`；压缩报告进状态可观测（第 8 章）。

## 8. 工具输出治理

- **截断 / 落盘 / spill / 预算**：`truncate_tool_output` 头半尾半保留，标记 `...[truncated N chars]...`，返 `{truncated, original_chars, kept_chars, omitted_chars}`；`clip_tool_message` 回写元数据（第 8 章）。真实工具输出预算由 Layer1 工具输出预算中间件控制；write_file 按模型有效输出预算在描述尾部追加预算提示，让模型不把流式 80 KB 上限误当成单次补全上限；该适配通过克隆工具改描述完成，不就地修改模块级单例（第 11 章）。
- **具体阈值与函数**：mini 工具输出预算 `tool_output_max_chars=600`（ContextBudget）；真实流式上限注释为 80 KB（第 11 章）。会话内文件展示限额：`_MAX_FILES_PER_CONTEXT_SECTION=10`、`_MAX_DISPLAY_FILE_SIZE_BYTES=1024**4`（第 9 章）。
- **目的与代价**：目的是控制上下文膨胀与注意力稀释；代价是截断后细节不可恢复，需要时重新查询（第 8、31 章）。

## 9. 记忆

- **项目记忆文件**：教程未涉及 AGENTS.md / MEMORY.md / USER.md 式项目记忆文件；长期记忆走后端可插拔的 MemoryManager 抽象（第 27 章）。
- **会话记忆 / 跨会话检索**：真实 `MemoryManager`（pydantic BaseModel + 抽象方法），按 `(agent_name, user_id)` 分桶；`user_id=None` 表示全局记忆；`thread_id` 对齐对话线程。Tier-1 必实现 `add / get_context`；`search` 为 Tier-2 可选，后端必须显式置 `supports_search=True` 才能被工具模式使用；`search(query, top_k=5, user_id, agent_name, category)`，category 过滤发生在 top_k 切片之前（第 27 章）。后端可替换：DeerMem、Honcho、Mem0、OpenViking、Noop；契约不假设后端存储“事实”（第 27 章）。
  - mini `MemoryMiddleware`：取最近一条用户消息作 query，`build_context_block(user_id, human, k=3)` 构造数据块追加；命中数按 `block.count("- [mem-")` 统计；`enable_memory` 关闭或无记忆时返 `{enabled: False, hits: 0}`（第 27 章）。mini 检索为词项重叠，非向量召回（第 31 章）。
- **写入机制**：`add(thread_id, messages, *, agent_name, user_id, trace_id)` 把原始对话消息排队（生产后端防抖、异步落库）；用户输入与最终回复的筛选是后端私有行为，不进契约；过滤/纠错/强化检测均为后端私有（第 27 章）。mini `remember(user_id, text, *, tags, source="conversation", confidence=0.7, supersedes)`：无 user_id 拒绝；敏感内容（`sk-`/密码/password/token）记 `rejected: sensitive_content` 返 None；写入后记 `remembered` 或 `deduped`（第 27 章）。`MemoryItem` 字段 `id/user_id/text/tags/source/confidence/created_seq/supersedes`（第 27 章）。
- **代价**：记忆可信度梯度与误沉淀风险；记忆是抽取后稳定可复用的偏好/事实，不等同聊天历史；直接把历史当记忆会膨胀上下文、混淆时效、放大注入面（第 31 章、附录 D.4 题 25）。

## 10. 工具注册与执行管线

- **注册表 / 工具定义 schema**：真实 `get_available_tools` 三来源合并——配置化工具（`resolve_variable`）+ 内置工具（按能力开关）+ MCP 工具（缓存发现）；`cfg.name` 与 `loaded.name` 不一致告警、以 `loaded.name` 绑定（issue #1803）（第 11 章）。内置工具集：状态查询、上传清单、子代理工具、视觉工具、CUA 工具等，按调度能力、后台任务可用性、上传工具开关、技能进化配置、子代理开关、视觉支持、CUA 开关条件追加（第 11 章术语卡）。
  - mini `ToolRegistry`：`names/schemas(include_deferred)、by_source`；`search(query, limit=5)` 词项重叠打分（name/description/tags）；`signature_hash` SHA-256 截断 12 位；`source ∈ builtin/configured/mcp`；重名注册抛错；deferred 工具不入默认 schema，运行时由工具搜索工具提升（第 11 章）。mini 内置示例工具 `calculator`、`echo`（builtin）；`write_file` 为 builtin（第 9、11 章）。
- **执行管线**（mini，第 12 章）：回执缓存 → 取工具（`tool_not_found`）→ 审批检查（`approval_required/approval_denied`，retryable=false，入回执）→ `validate_arguments`（`invalid_arguments`，入回执）→ handler。真实 `ToolErrorHandlingMiddleware.wrap_tool_call/awrap_tool_call`：GraphBubbleUp（interrupt/pause/resume）穿透上抛；其余异常→错误 ToolMessage。`ToolReceiptMiddleware`：回执键运行时拥有、总是覆盖（防工具伪造证据）；`render_mode` always/delegation_only；盖章失败只告警不阻断（第 12 章）。
- **错误包装 / 幂等 / 并发**：`ToolResult {ok, content, error{code/message/retryable/details}, meta}`；ToolError 原样包装；未预期异常→`tool_execution_failed`；同 call_id 重复调用返首次结果，后补 approved 不能绕过首次拒绝（第 12 章）。错误码：`invalid_arguments/tool_not_found/division_by_zero/approval_required/approval_denied/tool_execution_failed`（第 12 章）。
- **内置工具数量 / 名称**：真实内置工具数量教程未逐一枚举；mini 默认名单 `calculator、echo`，deferred 示例 `notes_search`（source=mcp）（第 11 章 demo_06/11）。

## 11. MCP

- **传输**：真实 `build_server_params` 支持 stdio（`command` 必填，`args/cwd/env`）与 sse/http（`url` 必填，`personal_public_network` 挂 httpx 工厂，`headers` 经 `illegal_header_value_reason` 校验）；`stdio_binding_fingerprint` 不含密钥取指纹（第 16 章）。MCP 是 JSON-RPC 2.0 协议，可用 stdio、SSE、HTTP 等多种传输，再被适配成 Harness Tool；不要把 MCP 说成普通 RPC（附录 D.2 题 14、第 31 章题 2）。
- **配置与发现 / 按需暴露 / 资源**：握手 `initialize`（protocolVersion/capabilities/clientInfo）→ 服务端返 serverInfo 与 capabilities → `notifications/initialized`；之后 `tools/list`、`tools/call`；通知无 id 无响应；resources 与 tools 两类对象（第 16 章）。结果转换：宿主路径→`/mnt/user-data/` 虚拟路径翻译，文件本身不复制；`ResourceLink` 永不转 URL file 块；http(s) 图片链接保留图片块；其余链接降级短文本占位 + resource_links；未解析路径不泄露 `file://` URI；`data:/blob:` URI 丢弃（第 16 章）。
- **会话池 / 超时 / 权限**：真实 `MCPSessionPool`：`MAX_SESSIONS=256`；`SESSION_CLOSE_TIMEOUT=_MCP_DISCONNECT_CLEANUP_TIMEOUT_SECONDS`；条目键 `(server_name, scope_key, owning_loop, ownership_domain)`；`_inflight` 在途创建合并；`threading.Lock`；`_active_calls` 按 owner 身份计数；`_teardown_tasks` 强引用回收任务；`_bindings`、`_retired` 退役标志；`get_session` 校验绑定不符抛 `StaleMCPBindingError`；指纹防 remove/re-add ABA；容量满先淘汰空闲受害者（第 17 章）。
  - mini `MCPSessionPool`：`max_sessions=4、ttl_ticks=3`；`register_server`；`tick(n)`；`_evict_expired`：refcount=0 且 `clock-last_used_tick>ttl_ticks`；`acquire` 复用 refcount；`register_into` 返限定名（第 17 章）。`FakeStdioTransport` exchange timeout 5.0s，按 `estimated_latency_s` 判超时；错误码 `-32600` 未握手调用、`-32002` 未初始化会话、`-32602` 未知工具、`-32001` 超时；`MCPToolAdapter` 限定名 `mcp__<server>__<tool>`；handler 错误 `mcp_timeout`(retryable)、`mcp_error`（仅 -32001/-32000 retryable）、`mcp_tool_error`(retryable=false)；文本块聚合（第 16 章）。
- **真实口径 vs 教学简化**：真实有 OAuth、用户级配置、长任务、跨 loop 归属与 LRU 空闲淘汰；mini 为进程内字典 + tick 过期模型，无 OAuth 与跨进程会话（第 17、30 章）。

## 12. Skill

- **SKILL.md 格式 / frontmatter**：真实 `parse_skill_file`：文件名须 `SKILL.md`；frontmatter 正则；YAML 失败写 diagnostics 槽不打断扫描；`name/description` 非空必填；`license` 可选；`allowed-tools` 空格串或 YAML 序列（字符串形式做便携别名归一）；`required-secrets`、`secrets-autonomous`（第 15 章）。mini `NAME_RE`：小写字母/数字/连字符 2–64 位；`SkillValidationError`（第 15 章）。
- **发现路径 / 来源优先级**：真实 `SkillCatalog` 不可变；技能从沙箱技能投影目录扫描；mini 从 `/mnt/skills/<name>/SKILL.md`（`count("/")==4`）扫描（第 6、15 章）。
- **渐进披露 / 目录预算 / 按需加载**：三层——catalog（仅名+描述常驻）/ view（按需读正文）/ activate（完整指令+允许工具入本次 run）；`handle_slash` 激活（第 15 章）。真实 search 三形态：`select:a,b` 精确（无长度/结果上限）、`+required` 前缀必含、自由文本意图排序；普通查询截断到 `MAX_QUERY_CHARS`、返 `MAX_RESULTS` 条（具体数值教程未给出，仅给常量名）（第 15 章）。
- **自写技能 / 自进化 / Curator**：真实内置工具追加条件含“技能进化配置”开关（第 11 章）；教程未单列技能 Curator 自进化流程。mini 种子技能 `data-audit、research-brief`（第 6、15 章）。

## 13. 执行环境与沙箱

- **Shell / PTY / 文件系统**：真实 `CommandScope`：`token/cancelled/cleaned/lock/processes`；`check()` 抛 `CommandScopeCancelled`；`CommandScopes`；`command_owner` ContextVar，ENV `DEERFLOW_COMMAND_OWNER`；取消的排队命令不能占锁等他者 IO（第 14 章）。mini `VirtualShell` 命令白名单 `{pwd, echo, ls, cat, mkdir, write, wc, grep, rm, cd, head}`；`FORBIDDEN_TOKENS=; | 反引号 $( &> 2>`；退出码 0 成功、1 越界/文件/用法错误、127 未知命令、2 解析错误；`execute` timeout 默认 5.0s；支持 `&&` 串联、`>>` 重定向；`ShellSecurityError`（第 14 章）。
- **沙箱后端 / 档位**：真实 `SandboxProvider` 能力字段 `uses_thread_data_mounts、supports_instance_recovery、needs_upload_permission_adjustment、supports_isolated_bash、supports_agent_skill_isolation、supports_lazy_agent_skill_isolation、supports_skill_view_pinning、require_isolated_skill_scope、can_preserve_skill_view`；后端档位本地/Docker/AIO（第 13、30 章）。生命周期：`acquire`（抽象，返 ID）、`acquire_async(asyncio.to_thread)`、`acquire_instance/report_failure/release_instance`、`sync_agent_skills`（bind-mount no-op）、`get、get_scoped`。`SandboxLeaseManager` 键 `(user_id, thread_id)`；`RLock + AcquireSerializer`；`_async_acquires` 在途分组共享创建；绑定/实例返回/失败记录分存（第 13 章）。
  - mini `LocalVirtualSandboxProvider`：`max_active` 类默认 8（demo_13 设 2，AppConfig 口径 4——两处口径不一致，见第 21 节）；`acquire` 复用 refcount++；满员 `SandboxCapacityError`；`release` 归零→`released=True`；`/mnt/skills` 只读，写入 `SandboxPathError`；`SandboxLease` `lease_id=lease-0001`（第 13 章）。
- **路径边界 / 网络策略**：`VirtualPathMapper`：physical_base `.deer-flow/threads/<thread_id>/user-data`；MOUNT_ROOTS 校验；越界 `SandboxPathError`；`to_physical` 分 `user-data/skills/home` 三支；挂载根 `/mnt/user-data/{workspace,uploads,outputs}`、`/mnt/skills`、`/home/user`（第 9、13、附录 D.2 题 11）。真实路径模式：`_SEGMENT_BOUNDARY (?=/|$|[^\w./-])`；`PATH_START_BOUNDARY` 左视后 `[\w.~-]`；尾部终止符 `"\"';&|<>():,`；已知假阴性：短选项紧贴值（`-o/data/x`）不识别，要求空格或 `=`（第 14 章）。网络策略教程未给具体档位；真实边界为容器/虚拟机隔离 + 最小化挂载 + 无网络/受限网络 + 资源限额，语法检查只是第一道（附录 D.2 题 12）。
- **它是否做沙箱**：真实做 Provider 抽象 + 租约 + 虚拟路径 + 命令/作用域管理；mini 用内存字典文件系统 + 白名单 shell 复刻契约，不提供真实隔离（第 13、14、31 章）。

## 14. 审批与安全

- **审批流 / 决策类型**：真实 `ToolApprovalMiddleware` 共享 Ask / Auto / Full 三种模式的操作绑定与强制内层护栏；决策 `approved / denied`；状态机 `pending → approved / denied / expired`；决策人、原因写入审计；终态请求不可再决策（第 25 章）。mini `ApprovalPolicy`：`always_require=[]`、`max_pending=8`、`require_shell_rm=true`；`requires` 裁决是否需要审批（第 1、25 章）。
- **危险命令规则 / 权限规则引擎**：真实 after_model 校验工具调用 ID 可用性——缺失/为空/重复时整组调用丢弃（含共享同一审批 ID 的普通调用），清空 tool_calls 并写入说明，工具不执行（第 25 章）。审批计划含 `request_id`（真实 `tool_approval:<uuid4>`）、`tool_call_id`、描述符、参数深拷贝与策略指纹；参数编辑后裁决同时评估编辑后与原始参数（第 25 章）。协议层 `approval_responses` 兼容 resume 列表与分组嵌套；`combine_approval_payloads` 合并动作、待批 ID 与允许决策集合，允许决策取交集（第 25 章）。
- **HITL 中断与恢复**：根调用用持久 LangGraph interrupt；子代理经宿主拥有的审批桥保持原调用挂起，不重放整段委派任务（第 25 章）。审批服务不可用时 fail-closed 走拒绝回执（“审批服务不可用，操作需要重新评审”），不放行；`GraphBubbleUp` 直接上抛（第 25 章）。mini `ApprovalStore.create` 分配 `apr-0001` 序号化请求 ID，深拷贝参数写审计；`decide` 校验决策值合法且仍为 pending；`expire` 只把待批置 expired；拒绝回执 `code=approval_denied、retryable=False`（第 25 章）。恢复后沙箱租约才释放（附录 D.2 题 10）。
- **提示注入 / 安全边界**：三层——入口上下文（身份/内部标记能否被客户端写）、输入内容（不可信文本中和与注入检测）、资源访问（上传/沙箱路径与 shell 命令校验）（第 26 章）。真实身份 `bind_authenticated_user` 只在可信主机鉴权边界设置；存储归属本身不等于认证，内部与鉴权关闭调用方也有用户 ID，这类绑定 None；身份值不得从 run 上下文、配置、请求参数或模型输入推导；子任务/线程继承证明，全新上下文 fail-closed（第 26 章）。输入护栏：每条真实用户消息转义阻塞 XML 风格标签；转换请求作用域，线程状态保留原始文本，覆盖整段对话而非只扫最新回合；阻塞名单覆盖框架注入授权块（system-reminder、memory、analysis、role 等），普通 HTML/XML 标签（div、span）不转义；干净输入再包纯文本边界标记（第 26 章）。
  - mini 键清单：`TRUSTED_CONTEXT_KEYS={non_interactive, disable_clarification, github_token, checkpoint_channel_mode, scheduler_capability, is_subagent, is_bootstrap}`；`IDENTITY_KEYS={user_id, principal_id, tenant_id, roles, auth_source}`；`SANDBOX_LIFECYCLE_KEYS={sandbox_id, sandbox_provider, lease_id, sandbox_state, container_id}`。`sanitize_run_context`：身份与沙箱字段无条件弹出记 dropped；可信内部键仅非 internal_caller 时弹出；`config.configurable` 第二层同样清洗；重盖 `user_id`（认证态）、`auth_source=internal/client`、`sandbox_id=sandbox-<user_id>`（第 21、26 章）。密钥正则 `sk-[A-Za-z0-9_-]{8,}`、`ghp_[A-Za-z0-9]{12,}`、`AKIA[0-9A-Z]{12,}`、`bearer\s+...`；注入规则五类：`override_instructions / override_instructions_zh / system_prompt_probe / tag_forging / exfiltration`；`redact_secrets` 替换 `[REDACTED]` 并计数；`neutralize_untrusted` 剥离不可见控制字符并转义 `& < >`；`check_upload_path` 拒 `../`、绝对路径、目录分隔、隐藏名与 DOS 设备名（第 26 章）。

## 15. 任务规划

- **规划机制名称**：双轨——`todos`（待办清单，`merge_todos`）与 `goal`（线程级完成条件与证据，`merge_goal`）；两者 reducer、判定与生命周期不同，不可混淆（第 10 章、第 31 章翻车点）。`GoalState`：`objective、status、last_evaluation(satisfied/blocker)、continuation_count、no_progress_count、max_continuations、max_no_progress_continuations`；`GoalCommand /goal` 四意图 `status/clear/set/from_chat`（第 10 章）。
- **是否有默认规划**：mini `AppConfig.features.plan_mode=True`（记忆、mcp 同为 True）（第 1 章）；教程未声明 DeerFlow 内置独立规划器/planner；规划进度落在 todos，完成条件落在 goal。注意对比侧事实：DeepAgents 默认主栈没有 write_todos（第 30 章，属对比口径）。
- **计划闸门 / 完成判定**：真实 `should_continue_goal`：satisfied→False；blocker 不在 `CONTINUABLE_GOAL_BLOCKERS`→False；再查预算（`continuation_count < max_continuations` 且 `no_progress_count < max_no_progress_continuations`）。真实有隐藏延续轮；`external_wait` blocker 等外部结果唤醒（`goal_waits_for_external_result`）（第 10 章）。`DEFAULT_MAX_GOAL_CONTINUATIONS / DEFAULT_MAX_NO_PROGRESS_CONTINUATIONS` 具体数值教程未给出（常量名见 `runtime/goal.py`）。mini goal 缺省 `{status:active, condition:"", evidence:[]}`；`goal_completed`：condition 全部关键词出现在 evidence 文本即完成；mini 无延续循环（第 10 章）。

## 16. 子智能体与委派

- **机制名 / 内置 subagent 列表**：`SubagentExecutor` + `SubagentConfig` + `Registry` + `SubagentExecutionCapacity` + `turn_budget` + `acceptance_checks` + `status_contract`（第 18–20 章）。注册表三来源：内置 `BUILTIN_SUBAGENTS`、托管（持久化 `ManagedSubagentDefinition`）、`config.yaml` `custom_agents`；`_MANAGED_SIGNATURE_TTL_SECONDS=1.0`；缓存签名→定义元组，只缓存签名不缓存不可变内容本身（第 18 章）。内置代理预算：general-purpose `max_turns=150`、bash `max_turns=60`（第 19 章）。
- **隔离 vs fork / 上下文继承**：执行器构造三组——身份上下文（`user_id, user_role, oauth_provider, oauth_id, run_id, channel_user_id, trace_id, deerflow_trace_id`）；执行资源（`tools, sandbox_state, thread_data, uploaded_files, thread_id, knowledge_scope, extensions, context_snapshot`）；策略运行时（`execution_capacity, acceptance_criteria, approval_runtime, agent_mcp_authority, parent_sandbox_skills`）。身份必须从父工具运行上下文捕获，不得从模型输入/配置推断（第 18 章）。工具白名单空=继承父级；显式列表独立生效；黑名单在白名单之上再排除；skills 白名单为空继承父级，空列表禁用子代理技能，显式非空列表独立生效且仍受宿主技能授权约束；技能正文运行时懒加载；`allowed-tools` 仅是兼容元数据，从不限制本子代理工具（第 18、19 章）。
- **预算（并发 / turn / 超时）**：真实 `SubagentConfig` 默认 `max_turns=50、timeout_seconds=900`；全局 `subagents.max_turns` 覆盖单代理值；全局 `subagents.timeout_seconds` 默认 1800 秒（30 分钟）分层叠加，900 仅在无不同全局值时生效；`disallowed_tools` 默认 `["task"]`（子代理默认不能再向下派一层）（第 19 章）。准入控制器 FIFO：`max_running / max_queued / admission_policy(reject|wait) / queue_timeout_seconds`；排队等待者只持有 future，不占有执行线程；取消优先于排队超时报告；显式失败 `SubagentCapacityRejected`、`SubagentCapacityTimeout`（第 19 章）。
  - mini `SubagentSpec`：`max_turns=4、timeout_s=10.0、turn_latency_s=1.0`；`SubagentBudget`：`max_concurrent=2、max_total=4、default_max_turns=4、default_timeout_s=10.0`；`CancelToken(cancelled/cancel_on_turn/reason)`，`should_cancel` 在 turn 边界检查，不打断进行中工具调用；`delegate` 生成 `execution_id=sa-0001`；`total_started ≥ max_total`→`rejected(max_total_exceeded)`；`active ≥ max_concurrent`→拒绝（第 18、19 章）。
- **结果契约 / 回灌**：真实状态枚举 `completed/failed/cancelled/timed_out/polling_timed_out`；Stop reason `token_capped/turn_capped/loop_capped/model_length_capped/model_stream_interrupted`。封顶但仍产出最终答复的运行保持 `status=completed`，封顶原因记 `subagent_stop_reason`；封顶且无可用输出才 `failed + stop_reason`；旧前端忽略未知字段，新增字段向后兼容（第 20 章）。结构化事实放在 `ToolMessage.additional_kwargs`：`subagent_status / subagent_stop_reason / subagent_error / subagent_result_brief / subagent_result_sha256 / subagent_model_name / subagent_token_usage / subagent_tool_receipts / subagent_receipt_verdict / subagent_acceptance_verdict`；哈希形状 `[0-9a-f]{64}` 约束；共享 fixture `contracts/subagent_status_contract.json` 跨 Python/TS 固定枚举；acceptance verdict 是校验 JSON 结构而非枚举（第 20 章）。
  - 验收叶子族：CSV 表头列、JSON 合法（50,000 字节封顶）、Markdown 标题精确匹配、JSON 顶层键集合、文件存在/非空（限定共享线程工作区路径域，越界 `checked=False` UNVERIFIED）、`file_written` 类型化声明、`tests_passed` 锚定到具体已记录执行；其余不可判定项 `checked=False` 渲染 UNVERIFIED，绝不静默通过。叶子布尔只用 `checked/holds`，`satisfied/verified/passed` 专属运行时硬门（第 20 章）。
  - mini `SubagentResult`：`execution_id/spec_name/task/status/output/turns/tool_calls/usage/error/elapsed_s/tool_call_id/events`；`check_contract(result, *, required_sections, min_chars, max_turns)` 返 `ContractReport(ok, violations)`；`execution_id↔tool_call_id` 双向映射 `correlations`（第 18、20 章）。

## 17. 多代理协作 / 协议 / 前端接入

- **Agent Teams / Workflow / registry / ACP / SDK**：教程未涉及 Agent Teams、message board、ACP 协议；子代理经内部 `SubagentExecutor` 委派与注册表装配，不暴露通用多代理协作总线（第 18 章）。真实依赖方向上 harness 可被 CLI、网关、调度器、子代理内嵌等多种宿主装配（附录 D.1 题 2）。
- **前端（TUI / Web / Gateway 平台适配器数量）**：真实服务拓扑——Nginx 端口 2026（TLS 终止/静态兜底）、Gateway 8001、Frontend SPA 3000、Provisioner 8002（沙箱与技能供给）；路由 `/api/langgraph/*→gateway`、`/api/*→gateway`、`/*→frontend:3000`（第 1 章）。渠道接入含浏览器与 IM 渠道；教程未单列 TUI；适配器精确数量教程未枚举（0.1、第 24 章）。Gateway 端点分组 `models/mcp/memory/skills/artifacts/health`；路由器 `feedback / thread_runs / runs`（无状态 stream/wait）（第 24 章）。
- **Gateway 路由与错误路径**：`create_run` 是后台入口，声明 “Create a background run (returns immediately)”，记录经 `start_run` 创建后返 RunResponse；`stream_run` 同资源 SSE 入口返 `StreamingResponse`，响应带 `Content-Location` 头指向 run 资源 URL，与 LangGraph Platform 协议对齐；两入口都带权限装饰器与作用域化幂等键（按 `(request, thread_id)` 作用域化，避免跨线程复用）（第 24 章）。权限装饰器 `require_permission("runs","create", owner_check=True, require_existing=True)`：鉴权通过后校验调用方是线程所有者、目标线程已存在；错误分层 401 未带身份、404 线程/run/路由不存在、405 方法不允许、400 请求体或输入非法、409 无可恢复中断；mini 无 403 与 CSRF 中间件、无角色/权限矩阵、无幂等键（第 24 章对照表）。mini `handle(method, path, headers, body, internal_caller)` 不起真实端口，正则路径匹配后直调返 `HTTPResponse`；鉴权退化为小写 `x-user-id` 头，缺失返 401；线程列表按当前用户过滤（第 24 章）。

## 18. 调度与后台任务

- **Cron / Schedule / Jobs / 后台运行**：真实 `Scheduler` 只产出“何时跑”的判定，不装配执行策略；cron/once/间隔三类计划。`normalize_cron_expression` 去空白后字段数必须为 5；时区经 `ZoneInfo` 校验，非法时区抛 `ValueError`；once 时刻序列化到 UTC，无时区偏移墙钟时间保持原样；`MAX_INTERVAL_SECONDS` 30 天；`should_advance_schedule_cursor`：周期人工试运行保留调度游标，即便已逾期也不推进（第 21 章）。调度触发的 run 仍走同一 RunManager → Agent → checkpoint → 事件流，不另起执行链路（第 21、附录 D.5 题 28）。
- **无人值守的安全边界**：起源标记 `deerflow_origin={"kind","provider","namespace"}` 绝不接受浏览器/PAT/API 客户端提交值；Gateway 丢弃客户端副本，只盖章服务端启动器设置；合法 kind 枚举 `schedule/im_channel/github/extension/mcp_notification/subagent_batch/coordination_wakeup`；`provider` 至多 32 字符 `[a-z0-9_-]`，`namespace` 1–96 字符且不含 `:`；多余键整体拒绝而非部分保留；它与消息级 `deerflow_scheduled_origin` 是不同键，不得互读（第 21 章）。`non_interactive` 等内部键仅内部调用方可写入；非交互 run 拒绝澄清类工具；普通客户端伪造这些字段时 sanitize 一律丢弃（第 21 章）。mini 对应：计划字典 + due 判定；元数据记 `internal_caller/user_id`；不解析 croniter、不推进游标、不做 origin kind 枚举与 provider/namespace 校验（第 21 章对照表）。

## 19. 可观测、回放与评测

- **日志 / 轨迹 / 快照 / VCR / 诊断**：真实有 RunJournal 回调采集、token 用量追踪、LangfuseMemoryCallbacks（记忆 LLM 调用上观测平台）、装配观察者 `notify_agent_assembled`、子代理回执与验收裁决、工作区变更账本与指纹（第 6、22、27、28 章）。mini：每轮 trace 记录中间件命中明细与 data_blocks；descriptor_hash；事件类型序列与 usage 快照；无外部追踪平台（第 5、6、31 章）。
- **教学工程验收口径**：32/32 demo 在 `--check` 模式通过；13 个测试文件、123 个 test method、452 条 assert 断言全部通过；32 份 `deerflow-snapshot/v1` 快照无缺失、无宿主绝对路径、无时间戳；`check_includes.py` 0 错误；`build_word.py` 能生成非空 docx（附录 A）。快照顶层三字段 `schema/demo/payload`；payload 经 `to_jsonable` 归一化、`sort_keys`；比对失败行级 diff 截断 1200 字符；`SnapshotMismatch` 继承 `AssertionError`；刷新 `DEERFLOW_UPDATE_SNAPSHOTS=1` 或 `--update`；脚本 `scripts/update_snapshots.py`；全量校验 `demos/run_all.py` 默认 `--check` 不写盘；测试 `python -m unittest discover -s tests -p "test_*.py"`（0.4、附录 A、附录 C）。运行依赖仅 Python 标准库，无 LangGraph/LangChain/pytest/网络/API Key；讲义构建依赖 `python-docx==1.2.0`（附录 E.1）。
- **快照归一化约定**：payload 只放确定性数据（计数、id、角色序列、事件类型、状态、哈希、路径契约值），不放时间戳、随机数、内存地址、宿主绝对路径；沙箱内路径是 Harness 契约值（`/mnt/user-data/...`、`/mnt/skills/...`），不是宿主路径；演示等待用 tick/延迟模型表达不 sleep，32 个脚本约 12–18 秒全量跑完；`snapshots/INDEX.json` 为 `deerflow-snapshot-index/v1` 清单，不计入 32 份快照（附录 C）。

## 20. 扩展机制

- **扩展点（插件 / middleware / hooks / 扩展 API）**：
  - 中间件：`AgentMiddleware` 生命周期钩子 `before_agent/after_agent/before_model/after_model/wrap_tool_call/awrap_tool_call`；`custom_middlewares` 可注入链；`IsolatedMiddleware` 镜像内层身份以便 LangChain 工厂按类级身份计数（第 5、19 章）。
  - 装配观察者：`get_agent_build_extensions()`、`notify_agent_assembled(descriptor, resolved_extensions)`；零观察者快路径跳过 descriptor 计算（第 6 章）。
  - 扩展数据：`deerflow_extension_api.ExtensionData/TaskInfo`；`deerflow.extensions.get_loaded_extensions()`；扩展通知 `notify_task_start / lead_task_id / read_only_copy` 在扩展数据与任务信息就绪后挂载（第 18、29 章）。
  - 可插拔后端：模型工厂、记忆后端、沙箱 Provider、事件存储、检查点后端均可替换（第 7、13、22、27 章）。
  - 技能存储：`skill_storage` 由嵌入宿主提供请求级技能存储，以配置沙箱技能挂载为容器根（第 29 章）。
- **自修改边界**：教程未记载 Agent 自修改自身 loop 或自我改写代码的机制；技能进化受配置开关控制；子代理 `disallowed_tools` 默认含 `task`，限制向下再委派（第 11、19 章）。

## 21. 文档口径 vs 源码口径（冲突清单）

1. **桥接续传游标**：教程/教学口径容易把 `Last-Event-ID` 与 `after_seq` 当成同一游标；真实源码口径桥接层只认 `Last-Event-ID`，`after_seq` 属存储层 REST 分页，两层不做取大值合并；mini 为教学在桥接入口把两者取大值合并——写对照表时以真实分层为准（0.3、第 23 章、第 31 章题 7）。
2. **沙箱 `max_active` 口径**：mini Provider 类默认 `max_active=8`，而 `AppConfig` 配置口径为 4（demo_13 显式设 2）；两处数值不同，写作须标明是类默认还是配置值（第 1、13 章）。
3. **turn 预算 vs recursion_limit**：文档/口语易把 `max_turns` 说成图递归上限；源码口径 `max_turns` 是操作员写的代理级“思考+行动”回合策略，须经 `turn_budget.py` 按实际装配链节点数换算成 `recursion_limit`；直接透传会被中间件链深度除一次（子代理链编译七到八个循环节点，`max_turns=150` 实际只买到约 18 回合）（第 19 章）。
4. **检查点模式可否被客户端重配**：文档可能暗示客户端 configurable 键可设 checkpoint 模式；源码口径模式进程启动后冻结，未冻结时 app config 决定、客户端键被忽略；冻结后内部注入键或 app config 必须匹配，违例 fail-closed；快照节奏随行冻结、不可客户端注入（0.2、第 4、29 章）。
5. **MCP 是否等于普通 RPC**：教程裁定 MCP 是面向模型工具发现与调用的 JSON-RPC 2.0 协议层（握手、工具列表、参数 schema、调用、错误回执、会话池），不能描述成“又一个 RPC 框架”（附录 D.2 题 14、第 31 章题 2）。
6. **记忆检索是否向量召回**：mini 用词项重叠打分；真实后端才可插拔向量检索（DeerMem 等支持 query 相关排序）；不能把教学内核说成向量记忆（第 27、31 章）。
7. **图引擎归属**：真实 DeerFlow 是 LangGraph 之上的 Harness + FastAPI Gateway，不是自研图引擎；mini 自实现极简 StateGraph 只是离线教学手段，二者不可混写（附录 E.1、附录 D.1 题 1）。
8. **审批服务故障取向**：口径易错为“审批不可用时放行”；源码口径 fail-closed：审批服务异常统一走拒绝回执，工具不执行（第 25 章）。
9. **版本号性质**：`2.3.0-dev` 是仓库源码声明版本，不代表 PyPI 已发布 2.3.0；教程引用的是锁定 commit 源码，不是发行版 API 文档（附录 B）。
10. **对比侧 DeepAgents 事实边界**：“SDK 核心不含 MCP”不等于完全不能用 MCP（注册在 CLI/deploy 侧，SDK 经 LangChain 工具接入）；“默认没有 write_todos”不等于不支持规划（待办中间件需特定 profile 或显式挂载）；沙箱对比须区分“虚拟文件系统后端”与“命令执行隔离”（第 30 章）。

## 22. 可引用的数字与金句（每条 ≤30 字，附章号）

- 基线 commit `8466bb9ec…aea7ceb`，backend `2.3.0-dev`，Python `>=3.12`（附录 B/E.1）。
- harness 包名 `deerflow-harness`，版本同为 `2.3.0-dev`（0.1）。
- 服务端口：Nginx 2026 / Gateway 8001 / SPA 3000 / Provisioner 8002（第 1 章）。
- mini 中间件默认链 12 个；LoopDetection 可选不在默认链（第 5 章）。
- mini 上下文预算：max_tokens 900 / keep_last 4 / 摘要 220 字 / 工具输出 600 字（第 8 章）。
- mini 子代理预算：并发 2 / 总数 4 / 默认 4 turn / 超时 10.0s（第 18、19 章）。
- 真实 SubagentConfig 默认 max_turns 50、timeout_seconds 900（第 19 章）。
- 真实内置代理：general-purpose 150 turn、bash 60 turn（第 19 章）。
- 全局子代理超时默认 1800 秒（30 分钟）（第 19 章）。
- 真实 MCP 会话池 `MAX_SESSIONS=256`；mini 池 max_sessions=4、ttl_ticks=3（第 17 章）。
- Journal 批刷阈值 20；进度上报间隔 5.0 秒（第 22 章）。
- 工作区限额：200 文件 / 2000 扫描 / 单文件 256 KiB / 总 diff 1 MiB（第 28 章）。
- 调度间隔上限 30 天；cron 五字段（第 21 章）。
- 教学工程：32 demo / 32 快照 / 13 测试文件 / 123 用例 / 452 断言（附录 A）。
- 综合案例 demo_29：34 事件、cp-000007、707 输入 / 16 输出 token（第 31 章）。
- 六维评分：平台 5:2、隔离 5:3、子代理 4:4、MCP 5:2、轻量 2:5、曲线 2:4（第 30 章）。
- “两者都依赖 LangGraph；面试要能说到 StateGraph/checkpoint/interrupt”（第 30 章）。
- “隔离强度与运维成本正相关；先定路径契约与命令边界”（第 31 章故事 2）。
- “可从产物重建的状态不进检查点；审批决策/待办/摘要才持久化”（第 31 章故事 1）。

## 23. 一句话对照钩子（给写作章用）

- DeerFlow 是 LangGraph 之上的 Harness + 可部署平台，harness/app 单向依赖，图引擎不自研。
- 服务面最完整：FastAPI Gateway + SSE + IM 渠道 + 调度 + 审批 + 审计一体。
- 沙箱走 Provider 抽象 + 租约 + `/mnt/user-data` 虚拟路径，本地/Docker/AIO 多档。
- MCP 托管全生命周期：会话池、OAuth、工具路由、长任务、用户级配置。
- 子代理是运行时编排：后台委派、预算熔断、确定性验收清单、结构化结果契约回灌。
- 代价是子系统多、嵌入重、运维成本高；mini 内核仅复刻契约，不等价生产系统。
