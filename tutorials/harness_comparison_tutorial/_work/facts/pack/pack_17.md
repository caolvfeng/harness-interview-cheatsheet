# 第 17 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 17. 多代理协作 / 协议 / 前端接入

- **Agent Teams / Workflow / agent registry / message board / ACP / SDK**：教程未涉及 Agent Teams、Workflow、agent registry、message board 或 ACP。多代理协作层面仅有网关 `Gateway`：把多个客户端连接路由到多个会话 Agent，`attach` 切会话、`list_sessions` 查看会话与在线客户端。（第27章 27.3）
- **前端（TUI / Web / Gateway 平台适配器数量）**：教学 CLI 三模式 `rpc`（stdio JSONL RPC）、`rpc-socket`（命名管道/Unix socket/TCP 服务端，首行输出 `LISTEN <地址>`）、`chat`（极简交互式，`you> ` 提示，exit/quit 退出）；启动命令分别为 `npm run cli -- rpc`、`npm run cli -- rpc-socket`、`npm run cli -- chat`；教学以该 CLI 代替官方 pi-tui。Transport 抽象支持四类：stdio 子进程管道、Windows 命名管道（`\\.\pipe\...`）、POSIX Unix domain socket、TCP `127.0.0.1` 回环（兜底，端口 0 自动分配）。（第27章 27.3、`cli/main.ts`、附录 C）
- 真实 PI 前端形态：stdio RPC、print、JSON、TUI（第29章 29.3 边界表）。


<!-- ===== DeepAgents ===== -->
## 17. 多代理协作 / 协议 / 前端接入

- Agent Teams / Workflow / agent registry / message board / ACP / SDK：当前为「主代理通过 `task` 工具调用专员子代理」的层级委派，不是多个平等 Agent 自由群聊；平等交接、自动调度、子代理间通信、LangGraph 多节点编排不在本框架默认能力内（第15章「综合任务拆解模式与多智能体协作原则」）。
- 前端（TUI / Web / Gateway 平台适配器数量）：教程未涉及 TUI / Web / Gateway 适配器；交付形态为 SDK 库（第1章）。


<!-- ===== DSH / Cordis ===== -->
## 17. 多代理协作 / 协议 / 前端接入

- **Agent Teams / Workflow / agent registry / message board / ACP / SDK**：
  - mini_dsh **没有真正的 Workflow 调度器**：`JobService` 只管单任务状态，`SubagentRegistry` 只管按名找执行者；Agent Teams 仅用 JobService + SubagentRegistry 表达任务与执行者分离（第 21 章）。
  - 真实议题（教程口径）：Workflow 把子任务按依赖/阶段编排成执行图；Agent Teams 需身份、通信、发现、中断、收件箱等待；子任务失败应把下游标记 blocked/cancelled 并传播取消；结果汇总需保留来源（第 21 章）。
  - 协议面：ACP、Codex、Claude Code、dsh SDK（第 20 章）；headless、JSON-RPC、Python SDK（第 24 章）。
- **前端（TUI / Web / Gateway 平台适配器数量）**：教程未给前端适配器数量；形态覆盖 Web UI、headless、JSON-RPC SDK、Python SDK（第 24 章）。Host/Client 分层：Host 持有运行时与服务，Client 通过 RPC/事件订阅展示与操作；`Typert RPC` 是真实 DSH 的类型安全远程调用层，提供类型安全远程调用与接口生成、减少手写协议映射错误；教学版用 RPCGateway 方法表近似（第 27 章）。RPCGateway 方法名与参数无 schema 校验，错误只有字符串、没有错误码，也无鉴权/租户隔离；且无订阅/推送通道，事件流、断线重连、会话隔离均未实现（第 24 章 / 第 27 章）。


<!-- ===== OpenCode ===== -->
## 17. 多代理协作 / 协议 / 前端接入

- Agent Teams / Workflow / agent registry / message board / ACP / SDK：教程未涉及 Teams、Workflow、message board、ACP 协议；agent 注册表即 `agents` Map（builtinAgents + `.opencode/agents/*.md` 自定义），子代理经 `subagent` 工具委派，无平级消息板。RPC 暴露 `agent.list`（id/mode/hidden/model）。
- 前端（TUI / Web / Gateway 平台适配器数量）：真实 TUI 用 SolidJS + OpenTUI 渲染，Web 用 React/Solid；两者都消费 `GET /api/event` 与 `GET /api/session/:id/event`（第27章「多前端渲染、断线重连与权限事件」）。教学内核前端为无状态渲染器：TUI 风格渲染文本行、Web 风格渲染 JSON 对象，同一份 seq 流喂给两者；嵌入式客户端 `createEmbeddedClient` 把同一 handler 当 fetch 注入，不监听端口、不触网络（第26章「嵌入式客户端 vs 真实 HTTP 服务器」）。
- 渲染器与权限事件：渲染器是把 `HubEvent` 映射为界面元素的纯函数，可独立测试，不持有会话状态；第二次 send 触发 shell 的 ask 审批时，`permission.asked` 同时出现在会话流与实例流，Web 前端据此弹窗。迟到窗口用 `after=5` 补拉 6..26，序列与原始流尾部一致，前端崩溃重开不需要后端特殊接口（第27章）。嵌入式客户端返回 `{...client, networkRequests:0}`，demo 期间全局 fetch 计数为 0；远程客户端打到 127.0.0.1 临时端口，health/agent.list/tool.list/session.messages 四项结果与 embedded 逐字节一致（第26章）。


<!-- ===== DeerFlow ===== -->
## 17. 多代理协作 / 协议 / 前端接入

- **Agent Teams / Workflow / registry / ACP / SDK**：教程未涉及 Agent Teams、message board、ACP 协议；子代理经内部 `SubagentExecutor` 委派与注册表装配，不暴露通用多代理协作总线（第 18 章）。真实依赖方向上 harness 可被 CLI、网关、调度器、子代理内嵌等多种宿主装配（附录 D.1 题 2）。
- **前端（TUI / Web / Gateway 平台适配器数量）**：真实服务拓扑——Nginx 端口 2026（TLS 终止/静态兜底）、Gateway 8001、Frontend SPA 3000、Provisioner 8002（沙箱与技能供给）；路由 `/api/langgraph/*→gateway`、`/api/*→gateway`、`/*→frontend:3000`（第 1 章）。渠道接入含浏览器与 IM 渠道；教程未单列 TUI；适配器精确数量教程未枚举（0.1、第 24 章）。Gateway 端点分组 `models/mcp/memory/skills/artifacts/health`；路由器 `feedback / thread_runs / runs`（无状态 stream/wait）（第 24 章）。
- **Gateway 路由与错误路径**：`create_run` 是后台入口，声明 “Create a background run (returns immediately)”，记录经 `start_run` 创建后返 RunResponse；`stream_run` 同资源 SSE 入口返 `StreamingResponse`，响应带 `Content-Location` 头指向 run 资源 URL，与 LangGraph Platform 协议对齐；两入口都带权限装饰器与作用域化幂等键（按 `(request, thread_id)` 作用域化，避免跨线程复用）（第 24 章）。权限装饰器 `require_permission("runs","create", owner_check=True, require_existing=True)`：鉴权通过后校验调用方是线程所有者、目标线程已存在；错误分层 401 未带身份、404 线程/run/路由不存在、405 方法不允许、400 请求体或输入非法、409 无可恢复中断；mini 无 403 与 CSRF 中间件、无角色/权限矩阵、无幂等键（第 24 章对照表）。mini `handle(method, path, headers, body, internal_caller)` 不起真实端口，正则路径匹配后直调返 `HTTPResponse`；鉴权退化为小写 `x-user-id` 头，缺失返 401；线程列表按当前用户过滤（第 24 章）。


<!-- ===== Codex CLI ===== -->
## 17. 多代理协作 / 协议 / 前端接入

- Agent Teams / Workflow / agent registry / message board / ACP / SDK：教学 agent registry + 单向追加消息板（占位语义，见第 16 节）；真实消息板按会话身份保存、句柄释放后回收、无持久化，向已有线程投递走 `control.rs:145` send_input。ACP 等其他协作协议：教程未涉及。
- 前端（TUI / Web / Gateway 平台适配器数量）：三种前端共享同一 EventLog——TUI 投影（`tui_projection.ts`）、app-server JSON-RPC 客户端、exec 无头；教程未涉及 Web 前端或 Gateway 平台适配器。
- app-server 协议细节（第 26 章）：
  - 方法：`initialize / thread/start / thread/list / thread/resume / thread/fork / turn/start / turn/interrupt / thread/compact`。
  - 错误码：`-32601` method not found；`-32602` missing param。
  - 非阻塞受理：`turn/start` 先受理立即回 `accepted:true`，Promise 挂入 pendingTurns，`settle` 用 `Promise.allSettled` 等已受理轮次结束；事件桥先回放游标之后历史事件，再订阅后续新事件；`mapEventToNotification` 按 v2 斜杠风格映射。
  - **能力宣告边界**：`capabilities.approvals=true` 仅能力宣告，教学方法面没有审批 resolve 入站方法；审批决定由内部 `ThreadManager.submit(approval_decision)` 结算。真实 v2 才有 ExecApproval / PatchApproval 回传请求。
  - 真实锚点：`message_processor.rs:136` 拒过时字段、`:161` turn_admission、`:179` processors、`:275` initialize 提交连接会话状态；`thread_processor.rs:1820 / :6095`；`turn_processor.rs:829`；`v2/thread.rs:66` ThreadStartParams、`:213` ThreadStartResponse；`turn.rs:187` TurnStartParams。
- 前端投影口径（第 27、28 章）：
  - 无头出口：`runExec` 提交前记起始 seq，只采 `events.since(seq, threadId)` 增量；`ExecRunResult(threadId / exitCode / finalText / lines / human)`。`toJsonlEvents` 映射 thread.started / turn.started / item.completed / turn.completed / turn.failed / error，delta 与 token_count 不进 JSONL；`formatHuman` 前缀 `codex>`，命令条目 `• Ran <cmd> (exit N)`，完成 `✔ done`、失败/中断 `✘`。退出码：completed 且 finalText 非空 → 0；failed / aborted / 空文本 → 1。真实 `exec/src/lib.rs:985` `run_exec_session`、`exec_events.rs:13` ThreadEvent（serde tag=type）、`event_processor_with_jsonl_output.rs:140` emit（序列化失败回退 error 行）、`:163` `map_item_with_id`。
  - TUI 投影：`TranscriptProjection(events / threadId / cursor / entries)`；`sync()` 消费 seq>cursor 增量，`syncFrom(afterSeq)` 回拨清空重放；条目类 user / assistant / tool / reasoning / system / error；`approval_requested` 写入 `pendingApproval(requestId / kind / summary)`；`token_count` 累加；statusLine 空闲 `idle`、运行中 `working: turn <id>, N tools, T tokens`。流式第一条 delta 插 provisional 临时条目就地更新，item 落地 `finalizeProvisional` 就地收尾。真实 `app_server_session.rs:1397` `next_event`、`chatwidget/protocol.rs:273` `AgentMessageDelta`、`transcript.rs:80` `active_streamed_agent_message`、`:172` `reset_turn_flags`。


<!-- ===== Hermes Agent ===== -->
## 17. 多代理协作 / 协议 / 前端接入

- **Agent Teams / Workflow / agent registry / message board / ACP / SDK**：教程未涉及 Agent Teams、共享消息板或外部 agent registry；唯一多代理形态是第 16 节的子代理委派（隔离上下文、独立预算、结果回灌）。ACP 编辑器协议见第 4 节。（第 23 章、第 5 章）
- **前端（TUI / Web / Gateway 平台适配器数量）**：
  - Gateway 长驻进程托管 25+ 消息平台适配器（官方文档口径；仓库 `plugins/platforms` 实测 21 个平台插件目录，其余内置在 `gateway/platforms`）。（第 2 章 2.1、README）
  - `MessageEvent` 字段 `text/message_type/user_id/user_name/source/raw_message/message_id/ledger_message_id`（`gateway/platforms/event.py` L103–122）；`PlatformAdapter` 把平台消息归一化成事件、`send` 回传。（第 2 章 2.1）
  - 斜杠命令 `/new /reset /status /compress /help` 在路由层拦截、不进模型循环（真实另有 `/approve /deny /topic /stop`）；hook 在授权前执行，`drop/rewrite/pass`；`mirror_to` 镜像带 `[mirrored from <platform>]` 前缀；stats 字段 `received/replied/denied/pairing/busy/hooked/commands`。（第 2 章 2.2、2.3）
  - `GatewayRunner` 继承 19 个 gateway mixin（`gateway/run.py` L3073–3089）。（0.4、第 2 章）
  - 展示侧：`agent/display.py` 是一组纯展示函数、不依赖 AIAgent；同一事件 CLI 渲染 spinner/emoji 单行进度，聊天平台发平实进度消息；平台差异止于入口适配器与展示渲染层，内核 persona/记忆/技能不感知平台。（第 26 章 26.4）
