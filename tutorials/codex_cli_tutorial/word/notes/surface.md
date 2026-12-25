# 界面组 · 源码锚点笔记（app_server / exec_headless / tui_projection）

> 基线：openai/codex commit `6d81c1ff938eb52a6984cbe0e7f5de7938a2c6c2`。
> 真实 Rust 源码只读对照，mini_codex 为教学确定性复刻；行号均按该 commit 核对。
> 本组三个模块位于 `mini_codex/`，脊梁（protocol/thread/model/tools/loop/thread_manager 等）未改动；
> 案例从 `../mini_codex/index.ts` 导入脊梁符号，从本组模块文件直接导入界面侧类型与类。

## 1. 模块对照表

| mini 模块 | 职责 | 真实源码锚点（codex-rs/...:行号） |
| --- | --- | --- |
| `app_server.ts` | JSON-RPC 服务端：方法分派、参数校验、错误码；事件总线 → 通知映射；内联客户端（递增 id + 通知游标） | `app-server/src/message_processor.rs:136-148`（`reject_obsolete_request_fields`：入参校验与过时字段拒绝）、`:179`（`initialize_processor` 等处理器字段）、`:275-276`（连接 initialize 后置状态）；`app-server/src/request_processors/thread_processor.rs:1820`（`thread/start`）、`:6095`（`thread/fork`）；`app-server/src/request_processors/turn_processor.rs:829`（`turn/start`）；`app-server/src/outgoing_message.rs:1685`（`thread/start` 出站请求）、`:1905`（`turn/interrupt`）、`:1913`（`turn/start`）；`app-server/src/lib.rs:1286`（入站 `JSONRPCMessage::Notification` 分支）、`:1336-1344`（线程监听器按连接挂载） |
| 协议类型（v2） | 请求参数 / 响应 / 通知载荷的字段形状 | `app-server-protocol/src/protocol/v2/thread.rs:66`（`ThreadStartParams`：cwd/model/approval_policy/sandbox）、`:213-244`（`ThreadStartResponse`：model/cwd/approval_policy/sandbox 回显）；`app-server-protocol/src/protocol/v2/turn.rs:187`（`TurnStartParams`：thread_id/input）；`app-server-protocol/src/protocol/v2/item.rs:1514`（`ItemStartedNotification`）、`:1607`（`ItemCompletedNotification`）、`:1653`（`AgentMessageDeltaNotification`） |
| `exec_headless.ts` | 无头运行：一轮跑完 → JSONL 行 + 人类可读摘要；退出码按终态取值 | `exec/src/lib.rs:985`（`run_exec_session` 主流程）、`:1257`（`thread/resume`）、`:1287` / `:1382`（`start_thread` 新线程）、`:1874`（`fn start_thread`）；`exec/src/exec_events.rs:14-45`（`ThreadEvent` 枚举：`thread.started` / `turn.started` / `turn.completed` / `turn.failed` / `item.completed` / `error`）；`exec/src/event_processor_with_jsonl_output.rs:140-149`（`emit`：事件序列化为 JSONL 行写 stdout）、`:163-180`（`map_item_with_id`：payload → 扁平 ThreadItem）；`exec/src/event_processor_with_human_output.rs:85-123`（`render_item_started`）、`:126-132`（`render_agent_message`：`codex` 前缀）、`:134-180`（`render_item_completed`：命令退出码渲染）；`exec/src/event_processor.rs:13-16`（`CodexStatus::Running / InitiateShutdown`）、`:33`（`process_server_notification` 入口） |
| `tui_projection.ts` | 事件日志 → 聊天视图条目投影；流式累积、落地收尾；断线从指定 seq 重放；状态行与 token 记账 | `tui/src/chatwidget/protocol.rs:184-237`（`TurnStarted` 分派）、`:238-263`（`TurnCompleted`）、`:264-266`（`ItemStarted`）、`:270-272`（`ItemCompleted`）、`:273-290`（`AgentMessageDelta` → `on_keyed_agent_message_delta`）；`tui/src/chatwidget/transcript.rs:80`（`active_streamed_agent_message`：当前流式助手消息的 turn/item 身份）、`:172-183`（`reset_turn_flags`：轮次结束清流式状态）；`tui/src/chatwidget/status_state.rs:14-20`（`working()` 状态指示）；`tui/src/chatwidget/reconnect.rs:13-26`（`begin_cloud_connection` / `finish_cloud_connection`：重连生命周期） |

## 2. JSON-RPC 协议要点（app_server.ts）

- **双向消息分类**：客户端 → 服务端是**请求**（`jsonrpc:"2.0"` + `id` + `method` + `params`，应答带 `result` 或 `error`）；服务端 → 客户端是**通知**（同 `jsonrpc` 但无 `id`，只广播不应答）。真实传输层是 stdio 帧或 HTTP 长连接；教学版用内存数组 `notifications` 代替出站队列，`AppServerClient` 内联调用 `server.handle` 并自维护递增 id 与通知游标。
- **错误码**（JSON-RPC 2.0 标准段）：`-32601` 方法不存在、`-32602` 参数非法、`-32700` 报文解析失败（教学版保留常量，传输层反序列化失败才用）。未知方法响应体形如 `{ error: { code: -32601, message: "method not found: <method>" } }`；缺参响应 `-32602`，消息指明缺哪个参数。错误按响应体原样返回，不在服务端抛异常。
- **方法面**（对齐 v2 协议命名）：`initialize`（握手与能力声明）、`thread/start`（新开线程）、`thread/list`（线程与轮次计数）、`thread/resume`（回到已有线程；不存在 → `-32602`）、`thread/fork`（派生新线程并回传 `parentThreadId`）、`turn/start`（受理一轮，**不阻塞**）、`turn/interrupt`（受理中断）、`thread/compact`（可选压缩）。
- **事件桥**：`startEventBridge()` 先按 `events.lastSeq()` 回放历史事件，再 `events.subscribe` 订阅后续新事件；取消函数断开订阅。内核 `EventMsg` 经 `mapEventToNotification` 转成斜杠风格通知：`thread/started`、`turn/started`、`item/started`、`item/completed`、`turn/completed`、`turn/aborted`、`thread/idle`、`approval/requested`、`token/count`、`error`；`agent_message_delta` 映射为可选的 `item/agentMessage/delta`（注释说明：调用方可只订阅终态条目）。
- **受理语义**：`turn/start` 拿到 `manager.submit` 返回的 Promise 后立即回 `accepted: true`，Promise 挂入 `pendingTurns`；`settle()` 用 `Promise.allSettled` 等全部已受理轮次结束，demo/测试再从通知流断言终态。这对应真实 `TurnAdmission` 先受理、后台 turn 任务推进的分工（message_processor.rs 中 `turn_admission` 字段）。
- **参数校验**：`thread/start` 的 cwd/model/approvalPolicy/sandbox/label 全可选，缺 `params` 不判错；`thread/resume`、`thread/fork`、`turn/start`、`turn/interrupt`、`thread/compact` 校验 `threadId`，`turn/start` 另校验 `input`（字符串或 `[{type:"text",text}]` 数组，空文本拒绝）。

## 3. 无头出口映射要点（exec_headless.ts）

- **两条出口**：`toJsonlEvents` 产出 `codex exec --json` 风格的结构化行（供 SDK/CI 程序消费）；`formatHuman` 产出简洁人类摘要（`codex> <文本>`、`• Ran <cmd> (exit N)`、`✔ done`、`✘ <错误>`）。两者都跟随事件 seq 顺序，确定性可复现。
- **JSONL 类型映射**：`thread_started → thread.started`（`thread_id`）、`turn_started → turn.started`、`item_completed → item.completed`（扁平 item：`id/type/text/tool/command/exit_code/status`）、`turn_completed → turn.completed`（`status` + 可选 `usage`）、`turn_aborted → turn.failed`、`error → error`。流式 `agent_message_delta` 不进无头 JSONL（真实协议中增量是 item 级进度通知，教学版不实现）。
- **退出码口径**：终态 `completed` 且有终态文本 → `0`；`failed` / `aborted` / 终态文本为空 → `1`。真实 exec 在错误路径上以非零退出码退出（lib.rs 多处 `process::exit(1)`），正常跑完退出 0；`CodexStatus` 只区分 `Running` 与 `InitiateShutdown`，终态成败由 turn 结果判定。
- **采集边界**：`runExec` 在提交 prompt 前记录起始 `seq`，只取 `events.since(seq, threadId)` 的新事件；给定 `threadId` 复用已有线程，否则按 `cwd/model` 新建。

## 4. TUI 投影要点（tui_projection.ts）

- **游标模型**：`TranscriptProjection` 持有 `cursor`（事件日志消费游标）与 `entries`（当前视图条目）。`sync()` 消费 `seq > cursor` 的增量并推进游标；`syncFrom(afterSeq)` 把游标回拨、清空视图后从该 seq 重放，等价于断线重连后补拉增量。多前端各持一份投影，互不干扰。
- **流式累积与落地收尾**：`agent_message_delta` 先累积进缓冲并在视图中挂一条 `provisional` 助手条目；`item_completed(agent_message)` 落地时就地把该条目标记 `settled`，**不新增第二条**。reasoning 同理。这对应真实 TUI 的 `active_streamed_agent_message`（transcript.rs:80）在 delta 期间持有身份、item 落地后收尾的做法。
- **条目类型**：`user`（用户消息）、`assistant`（助手回复）、`tool`（工具条目：`command_execution → $ cmd → exit N`；`file_change → patched N files: <paths>`；`mcp_tool_call → mcp <tool> ok`）、`reasoning`、`system`（轮次开始/结束/审批请求）、`error`。
- **状态与记账**：`approval_requested` 写入 `pendingApproval`（`requestId/kind/summary`），`pendingSummary()` 取摘要；`token_count` 累加输入/输出 token，`totalTokens = input + output`。`statusLine()`：运行中 `working: turn <id>, N tools, T tokens`，空闲 `idle`。`renderStatic` 把条目渲染成 `<kind>: <text>` 纯文本行，供快照比对。
- **重连一致性**：测试中前端 B `syncFrom(midpointSeq)` 得到的条目，与前端 A 在该 seq 之后的条目逐字节一致（JSON 深比较）。

## 5. 案例与测试映射

| 案例 | 覆盖模块 | 快照 |
| --- | --- | --- |
| `demos/demo_26_app_server.mjs` | AppServer/AppServerClient：initialize、thread/start、turn/start、通知回放、thread/list、thread/fork、thread/resume、未知方法 `-32601`、缺参 `-32602`、turn/interrupt | `outputs/expected/26_app_server.json` |
| `demos/demo_27_exec_headless.mjs` | runExec 成功轮（exitCode 0、JSONL 类型序列、item 摘要、human 摘要）与失败轮（exitCode 1、error 行） | `outputs/expected/27_exec_headless.json` |
| `demos/demo_28_tui_projection.mjs` | 两轮投影：工具条目、审批请求、token 记账；前端 A 实时 sync、前端 B 断线重连补拉并比对一致性；statusLine/tokenUsage/renderStatic/pendingSummary | `outputs/expected/28_tui_projection.json` |

测试：`tests/surface-appserver.test.mjs`（9 条断言）覆盖 initialize 握手、缺参与未知线程校验、list/fork/resume 结构、未知方法 `-32601`、事件桥通知（`item/completed`、`turn/completed`、`thread/idle`）、exec JSONL 类型序列与双退出码、formatHuman 确定性、delta 累积与落地不重复、tool 条目与审批/token 记账、`syncFrom` 重连一致性、statusLine 工作/空闲两态与 renderStatic 稳定性。

## 6. 教学取舍与边界

- 真实 app-server 的传输层（stdio/HTTP 帧、连接会话、鉴权、连接级通知投递）、`thread/turn` 之外的几十个方法（搜索、文件、MCP、配置、协作等）、通知的完整载荷字段（时间戳、usage、内容 token 等）均未复刻；教学版只保留线程/轮次/审批主链路。
- 真实 exec 的 JSONL 还有 `item.started` / `item.updated` 与进度字段；教学版只输出终态/阶段事件。
- 真实 TUI 的 Markdown 渲染、历史单元格布局缓存、云消息回放、MCP/动态工具分组等不在投影层复刻；`TranscriptProjection` 只保证「事件 → 条目」的确定性投影与游标重放语义。
