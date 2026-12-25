# 第 4 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 4. 会话 / 事件 / 协议

- **会话模型（消息 / part / item / thread…）**：
  - 四种角色：`system / user / assistant / toolResult`。assistant 的 `content` 是内容块数组，块类型 `text / thinking / toolCall`，一条消息可同时含思考、文本与多个工具调用；工具结果用独立 `toolResult` 消息，以 `toolCallId` 配对，带 `isError`、`terminate?`、`durationMs?`。（第5章 5.1）
  - 教学里 `AgentMessage` 与 `Message` 同构；真实 PI 的 `AgentMessage` 还可包含扩展自定义条目，调用 LLM 前由 `convertToLlm` 过滤。（第5章 5.1、第3章 3.1 `defaultConvertToLlm`）
- **事件流 / 持久化（JSONL / SQLite / 事件总线…）**：
  - 事件类型（`events.ts`，36 行）：`agent_start / turn_start / message_start / message_update(kind:text|thinking) / message_end / tool_execution_start / tool_execution_update / tool_execution_end / turn_end / agent_end / agent_settled`。内核只经事件对外汇报，UI/RPC/日志/测试订阅同一组事件；真实 PI 用 `EventStream` 包装（以 `agent_end` 为结束谓词），教学用等价回调 sink。（第4章 4.1）
  - 教学持久化：会话保存在 `Agent.state.messages` 内存数组，不落盘；RPC `get_state` 返回 `model{id,provider}`、`isStreaming`、`sessionName?`、`messageCount`、`pendingMessageCount`。（第13章 13.2、第27章 27.2）
  - 真实 PI：`core/session-manager.ts`（2066 行），当前会话格式版本 3；文件由头部 + 条目组成，条目类型含消息、思考级别变更、模型变更、用量、压缩、分支摘要、自定义条目、标签、会话信息、自定义消息、上下文编辑；每条目带 `id` 与 `parentId`，构成可分叉/切换/导出子集的会话树。（第13章 13.1）
- **对外协议（RPC / SSE / JSON-RPC / app-server / headless / SDK…）**：
  - 教学协议：JSONL（每行一条 JSON，LF 分帧），一条管道混跑三类消息——命令（客户端→服务端，带 `id?` 与 `type`）、响应（`type:'response'`，带 `command/success/data?|error?` 与 `id`）、事件（服务端→客户端，无 id，按序推送）。（第27章 27.1）
  - 命令集合：`prompt / steer / follow_up / abort / clear_queue / get_state / get_messages / get_commands / get_last_assistant_text / set_session_name / shutdown`；网关另扩 `attach`、`list_sessions`。（第27章 27.2、27.3）
  - SDK 侧：`Agent` 门面 + `ProtocolClient`（`StdioRpcClient` spawn 子进程走 stdio；`SocketRpcClient` 走本地 Socket）。（第27章 27.2）
- **断线重放 / 多客户端一致性（若有）**：教学无会话重放；多客户端层面，网关把同一会话的事件广播给该会话全部订阅者，命令响应只回发起方；`attach` 切会话后各会话消息/`isStreaming`/队列完全隔离。连接关闭或子进程退出会 reject 全部挂起请求，调用方不会永久挂着。（第27章 27.3、第19章 19.1）


<!-- ===== DeepAgents ===== -->
## 4. 会话 / 事件 / 协议

- 会话模型（消息 / part / item / thread…）：
  - 真实：`DeepAgentState`，`messages` 使用 `DeltaChannel(snapshot_frequency=50)`——每 50 步做一次完整快照，中间只存增量，降低长任务内存与序列化成本；另有后端更新的 `files` 等字段（第5章「消息、状态与 DeepAgentState」）。
  - 教学：`AgentState` dataclass，字段 `messages / system_prompt / todos / memory_contents / skills / pinned_skills / trace / continue_loop / extra / approved_call_ids`；`apply_state_update` 按字段名 setattr，未知字段抛 `AttributeError`（第5章）。
- 事件流 / 持久化（JSONL / SQLite / 事件总线…）：
  - 教学 `trace` 记录 `model_call / assistant / tool_result / summarize / todos_updated / rubric_grade / subagent_done / interrupt / memory_loaded` 等事件（第5章及各机制章）。
  - 真实：HITL 与会话续跑依赖 LangGraph checkpointer（如 `InMemorySaver`）按 `thread_id` 保存检查点；StateBackend 文件存在状态 `files` 字段（第6、21章）。
  - JSONL / SQLite 事件总线：教程未涉及。
- 对外协议（RPC / SSE / JSON-RPC / app-server / headless / SDK…）：
  - 形态为 SDK 库：`create_deep_agent` 返回可 `invoke` 的 LangChain 图；HITL 恢复用 LangGraph `Command(resume={"decisions": [...]})`；MCP 桥接侧走 JSON-RPC 2.0 stdio（第21、25章）。
  - RPC / SSE / app-server / headless 多客户端协议：教程未涉及。
- 断线重放 / 多客户端一致性（若有）：HITL 依赖 checkpointer + thread_id；内存 checkpointer 进程退出即丢失，只能用于 demo，生产须配持久化 saver（SQLite/Postgres）并做版本兼容与清理策略（第21章「进阶追问」）。多客户端一致性：教程未涉及。


<!-- ===== DSH / Cordis ===== -->
## 4. 会话 / 事件 / 协议

- **会话模型（消息 / part / item / thread…）**：
  - mini_dsh 以 **Session 追加式事件日志**为唯一事实源：`Session.events: SessionEvent[]`，事件 `{ id, type, timestamp, payload }`；`SessionRegistry` 用 `Map<string, Session>` 管理 create/get/list（session.ts，第 6 章）。
  - 事件类型 `SessionEventType` 共 8 类（types.ts，第 0.2 章）：`turn/start`、`turn/end`、`user/message`、`system/message`、`assistant/message`、`tool/call`、`tool/result`、`compaction/summary`。
  - 事件投影 `deriveMessages()`：找最后一条 `compaction/summary`，有则返回"系统摘要消息（`role: 'system'`，content `历史摘要：…`）+ 之后事件投影"，无则投影全部；`projectEvents` 只投影 4 类：`system/message`、`user/message`、`assistant/message`（带 `toolCalls`）、`tool/result`（带 `toolCallId`/`toolName`）；`turn/start`、`turn/end`、`tool/call`、`compaction/summary` 走 default 丢弃（session.ts，第 6 章）。
  - 配对关系：`assistant/message` 的 payload.toolCalls 携带调用 id 与名字，`tool/result` 的 toolCallId 与之配对；`tool/call` 事件不进投影不影响配对（第 6 章自测题）。
- **事件流 / 持久化（JSONL / SQLite / 事件总线…）**：
  - 进程内事件总线 `EventBus`（events.ts，第 0.3 章）：`on/off/removeOwner/listenerCount/snapshot`；五种分发 `emit`（顺序 await、忽略返回值）、`parallel`（Promise.all 收集）、`serial`（上一个返回值作为下一个 payload）、`bail`（首个非 undefined/null 即返回）、`waterfall`（递归 dispatch 把 `next` 传给当前监听器，不调 next 即短路）。监听器条目含 `id`、`listener`、`ownerId`、`prepend`；`on` 返回 disposer，`removeOwner(ownerId)` 批量摘除某插件挂载的全部监听；`EventMeta` 可带 `source` 与任意扩展字段。
  - 内部发布的服务事件：`service:provided`、`service:disposed`、`fiber:activated`（context.ts，第 2 章 / 第 3 章）；工具管线事件 `tools/pre-execute`、`tools/execute`、`tools/post-execute`（tools.ts，第 8 章）。
  - **持久化：mini_dsh 无落盘**，事件只在内存；教程未涉及 JSONL/SQLite 落地（第 28 章）。真实口径：base 包含 `dsh-session-persistence-jsonl`、`dsh-session-query-sqlite`、`dsh-session-projection`、`dsh-session-checkpoint-policy` 等包（base 包 package.json，教程正文未展开）。
- **对外协议（RPC / SSE / JSON-RPC / app-server / headless / SDK…）**：
  - mini_dsh 占位 `RPCGateway`（rpc.ts）：请求 `{ method, params? }`，响应 `{ ok: true, result } | { ok: false, error }`；方法不存在与处理函数抛错都走 `ok:false`（第 20 章 / 第 24 章）。
  - 真实协议面（教程口径）：ACP（Agent 通信协议）、Codex、Claude Code、dsh SDK 作为外部运行时委派；headless、JSON-RPC、Python SDK 作为不同形态入口；MCP 本身是 JSON-RPC 协议（第 20 章 / 第 23 章 / 第 24 章）。
- **断线重放 / 多客户端一致性（若有）**：mini_dsh 未实现事件订阅/推送、游标重放、会话隔离与并发取消；多前端一致性在第 27 章列为真实要求：状态变化发事件并带单调序号、客户端带上次序号重连补拉；写操作走同一 RPC 入口并做权限校验。教学版只演示方法路由。


<!-- ===== OpenCode ===== -->
## 4. 会话 / 事件 / 协议

- 会话模型（消息 / part / item / thread…）：三层 `SessionRecord → Message → Part`。Part 四型：`text`、`tool_call`、`tool_result`、`subagent`；assistant 消息可同时含文本与多个工具调用，调用与结果靠 `callID` 关联（第6章「会话、消息与 Part 模型」）。会话字段含 `id/parentID/title/agent/model/messages/permissionRules/meta/compaction`；fork 复制到指定消息为止，消息重新编号、`parentID` 指向源会话。
- 事件流 / 持久化：`HubEvent = {seq, type, sessionID?, data}`，`seq` 从 0 全局单调递增，事件只追加不删除。真实口径：SQLite 存 `session_v2 / message / part` 三表，WAL 模式；教学内核为内存 Map + `InputJournal`（JSON 落盘可选 `journalFile`）。事件类型举例：`session.created / inbox.added / session.busy / message.added / session.user / session.request / session.assistant / session.idle / session.compacted / session.tools_dropped / permission.asked / permission.saved / permission.rejected / file.written / session.subagent.started / session.subagent.result / session.recovered / session.forked`（第2、6、8章）。
- 对外协议（RPC / SSE / JSON-RPC / app-server / headless / SDK…）：
  - RPC：`POST /api/rpc/<method>`，body 为 JSON 参数；返回 `{ok:true,result}` 或 `{ok:false,error:{code,message}}`。错误码：`method_not_found`、`bad_request`（非法 JSON，400）、`internal_error`（异常无 code）、`not_found`（404）；业务错误码透传 `permission_denied / subagent_depth / agent_not_subagent / session_not_found / agent_not_found / enoent`。
  - 事件流 SSE：`GET /api/event`（实例级）、`GET /api/session/:id/event?after=seq`（会话级）；帧为 `id/event/data` 三行加空行，`accept: text/event-stream`。
  - 真实口径：`packages/protocol` 按 schema 生成 Promise 风格与 Effect 风格客户端；教学版手写 `call` 呈现同一约定（第3章）。
- 断线重放 / 多客户端一致性：客户端记最后 seq，重连带 `after=`，服务端 `since(after, sessionID)` 过滤 `seq > after` 且会话匹配；sessionID 为空的实例级事件进入每个会话的过滤结果（第2、0.3章）。demo_02：两客户端各拿相同 9 个事件，第三个客户端 `after=3` 补发 seq 4..9。教学内核 17 个 RPC 方法覆盖 7 个分组：`agent / health / models / permission / session / skill / tool`。
- 事件流过滤与 SSE 帧：`since` 条件为 `seq > after && (!sessionID || event.sessionID === undefined || event.sessionID === sessionID)`；实例级事件（`permission.asked`、服务健康变化等）无 sessionID，会话流也会带上，这是权限确认能出现在所有窗口的原因。SSE 帧按 `\n\n` 分帧解析，`waitFor(predicate, timeoutMs=3000)` 支持按谓词等事件，超时 reject「等待事件超时」；`close()` 经 `AbortController.abort()` 取消订阅（第2、0.3章 transport.ts）。


<!-- ===== DeerFlow ===== -->
## 4. 会话 / 事件 / 协议

- **会话模型**：以 thread 为单位；消息角色 `system / human / ai / tool`；`add_messages` 归约：同 id 原位覆盖、新 id 追加、稳定顺序；真实口径缺 id 消息先补 UUID（第 2 章）。ThreadState 通道见第 2 节/第 16 节；mini `state_keys` 15 个：`active_skills、approval_decisions、artifacts、goal、messages、run_id、sandbox、thread_data、title、todos、trace、uploads、usage、user_id、viewed_images`；`usage` 用 `sum_usage` 逐字段相加，`trace/context_reports` 用 `append_list`，其余默认覆盖（第 2 章）。
- **事件流 / 持久化**：真实 `RunEventStore` ABC 七条保证——事件可检索；同线程 seq 严格递增；`list_messages` 只返 `category="message"`；`list_events` 返指定 run 全部；信封字段齐全；`find_latest_ai_message_run_ids` 空输入不做存储；可变输入与返回记录与存储状态隔离（深拷贝）。方法 `put / put_batch / put_if_absent`（幂等，返 `(record, created)`）（0.3、第 22 章）。`RunJournal`（LangChain `BaseCallbackHandler`）把回调采集到事件存储，`flush_threshold` 默认 20，`progress_flush_interval` 默认 5.0 秒；`deerflow_loop_bound=True`、`run_inline=True`（第 22 章）。
  - mini `InMemoryRunEventStore.append` 校验 seq 连续（违例 `ValueError`）；`list(run_id, after_seq=0)` 过滤；`types()` 返类型清单；无 category 分离、无 `put_if_absent`、无批量刷盘与 DB 后端（第 22 章）。
- **对外协议**：HTTP REST + SSE（Gateway）；MCP 侧为 JSON-RPC 2.0（stdio/SSE/HTTP 传输）；SSE 帧 `id: <seq>\nevent: <type>\ndata: <JSON>\n\n`（0.3、第 23、24 章）。
- **断线重放 / 多客户端一致性**：真实桥接层只认 `Last-Event-ID`；`after_seq` 属存储层 REST 分页，两层不做取大值合并（0.3、第 23 章）。`StreamGap` 保留 `requested_event_id / earliest_available_event_id / latest_available_event_id`，缓冲内无保留时边界为 `None`；订阅者落后到缓冲外返 StreamGap 并停止，不伪造完整重放（第 23 章）。哨兵 `HEARTBEAT_SENTINEL(__heartbeat__)`、`END_SENTINEL(__end__)`；生产者租约状态 `untracked / active / expired`（第 23 章）。mini `StreamBridge` 游标取 `after_seq` 与解析后 Last-Event-ID 较大值（教学简化）；`max_values_snapshots=3`，超上限淘汰最旧快照（0.3、第 23 章）。prelude_02：7 事件，run_id `run-0001`，`after_seq=2` 续传 5 帧（0.3）。


<!-- ===== Codex CLI ===== -->
## 4. 会话 / 事件 / 协议

- 会话模型（消息 / part / item / thread…）：
  - `Thread`：id / createdAt / cwd / model / approvalPolicy / sandbox / status(idle|active) / turns，可选 `parentThreadId / rolloutPath / label`。
  - `Turn`：id / index / status(in_progress|completed|aborted|failed) / items / tokenUsage / startedAt / completedAt / error。
  - `Item`：扁平 interface，`type` 标签区分变体（user_message / agent_message / reasoning / tool_call / command_execution / file_change / mcp_tool_call / plan / error / context_compaction 等）。
  - 投影规则：`modelInputFromItems` 把历史 Item 投影成模型输入；`plan / error / context_compaction` 不进模型输入；`command_execution` 必须带 callId 才被识别为某次工具调用的回填结果，孤立结果不回填；投影支持 afterItemId 起点（第 2 章）。
  - 真实：`protocol/src/items.rs:59` `#[serde(tag="type")]`、`:61` `TurnItem`、`:95` `UserMessageItem(id/client_id/content)`。
- 事件流 / 持久化（JSONL / SQLite / 事件总线…）：
  - 教学 `EventLog` 只追加、seq 单增，方法 `emit / since / subscribe / byType / lastSeq`；`EventMsg` 字段 `seq / threadId / turnId? / type / data / ts`。
  - 持久化见第 5 章 Rollout JSONL；进程内事件总线为内存订阅，真实侧扇出到 TUI、app-server、exec 等多前端（第 1 章）。
- 对外协议（RPC / SSE / JSON-RPC / app-server / headless / SDK…）：
  - 教学 Op 六变体：`user_input / interrupt / compact / approval_decision / steer / shutdown`；`SubmissionQueue` 每线程一条 FIFO，方法 `submit / drain / peek / size`，队列实例持有 threadId，不同线程互不串扰。
  - 真实：`protocol.rs:703` `pub enum Op`、`:1545` `pub enum EventMsg`、`:1542` `#[serde(tag="type", rename_all="snake_case")]`。真实 Op 有几十个变体：Interrupt / InterruptAgent / InterruptIfNoPendingInput / CleanBackgroundTerminals / ExecApproval / PatchApproval / InterAgentCommunication / 实时会话 Start/Attach/Text/Audio / DynamicToolResponse/Result 等（第 1、4 章）。
  - 对外 RPC：app-server JSON-RPC 2.0（第 26 章）；无头出口 JSONL（第 27 章）。
- 断线重放 / 多客户端一致性：`since(afterSeq, threadId)` 游标回放；多个前端各持一份游标与投影，互不干扰；真实侧 ThreadId / TurnId / CallId / RequestId 是不同 newtype 包裹的 UUID v7，类型层不允许互换，教学版只在字符串前缀（thr/turn/item/apr）上保留这条直觉（第 1、28 章）。
- ThreadManager 并发口径：教学维护 running / queued / aborted / shutdownFlag 四组状态；每线程至多一个 active turn，忙线程新输入 FIFO 排队并先返回 Promise 凭据，当前轮结束后由 runChain 按序 drain；协作式中断；fork 深拷贝历史、新线程 id、parentThreadId 指回。真实 `thread_manager.rs:396` 薄句柄 `Arc<ThreadManagerState>`、`:790`、`:243` `ForkSnapshot`（变体 `TruncateBeforeNthUserMessage / Interrupted`）；`registry.rs:35` 用 RwLock 保护登记表（第 4 章）。


<!-- ===== Hermes Agent ===== -->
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
