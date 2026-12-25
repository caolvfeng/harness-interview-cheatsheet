# PI Agent（pi-mono / mini_pi）事实卡

> 样本：PI Agent（真实源码仓库 earendil-works/pi，monorepo 名 pi-mono；教学内核代号 mini_pi）。
> 口径约定：本卡区分「真实源码口径」（教程对照的 pi-mono 锁定源码，教程未给 commit hash）与「教学内核 mini_pi 口径」（本地 TypeScript 教学工程）。凡教程未写的内容一律标「教程未涉及」，不以通用知识补。出处标注到篇/章/小节。

## 0. 身份卡

- **样本名（全名+简称）**：PI Agent / pi-mono（教学内核称 mini_pi；教程标题《PI Agent 工程化教程》，Harness 组成版第二版）。（前言、前置课四）
- **仓库 / 组织**：真实源码仓库 `earendil-works/pi`（pi-mono 单仓多包）；教学工程本地目录 `D:\日常办公\harness-tutorial\pi_agent_tutorial`，package.json 名 `pi-agent-tutorial`、version `1.0.0`。（第1章 1.1、第2章 2.1、package.json）
- **语言与形态（CLI / SDK / 平台…）**：TypeScript；运行 Node.js 22+，用 `--experimental-strip-types` 直接执行 `.ts`（只允许可擦除类型语法：interface/type/泛型/as，不能用 enum/namespace/构造参数属性；本地 import 必须写 `.ts` 后缀）。运行时代码零第三方依赖，devDependencies 仅 `typescript ^5.7.0` 与 `@types/node ^22.10.0`。形态：可复用 Agent 内核（`src/mini_pi`）+ 协议层（`src/rpc`）+ CLI 入口（`src/cli/main.ts`），对内是 SDK 式 `Agent` 门面，对外是 headless JSONL RPC。（前置课一、前置课二、第27章 27.3、package.json）
- **基线版本 / commit**：教程未给出锁定 commit、未标注真实 PI 的版本号；只表述为「基于真实 pi-mono（earendil-works/pi）源码」。教学工程自身版本 1.0.0。（前言、第2章 2.1、第29章 29.3 边界表）
- **一句话定位（≤40 字）**：统一 StreamFn 接模型、双层 Loop 跑工具、规划/子智能体/审批全部外置到扩展的精简 Agent Harness。（第3章、第9章、第11章、第26章综合）
- **五大特色**：
  1. 双层 Loop：内层处理工具调用与 steering，外层处理 follow-up 与结束条件；轮间挂 `prepareNextTurn`、结束判定挂 `finishTurn` 钩子。（第3章 3.1）
  2. 工具执行三段式 `prepare → execute → finalize`，扩展 `tool_call`/`tool_result` 拦截优先于宿主钩子叠加。（第3章 3.2、第4章 4.1）
  3. 扩展四能力 `on / registerTool / registerCommand / appendEntry`，处理器抛错进 diagnostics 不崩主流程，动态 import 带时间戳查询参数实现热加载。（第24章 24.1）
  4. MCP 走 `deferred + tool_search` 按需暴露，工具统一命名 `mcp__<server>__<tool>`，初始只给搜索工具。（第17章 17.2、第19章 19.1）
  5. 资源双位置发现（全局 agentDir + 项目 `.pi`），项目覆盖全局，加载失败收集为 diagnostics 而不抛异常。（第22章 22.1）
- **核心代价 / 短板**（教程「代价/取舍」与 29.3 边界表）：
  1. 模型层是离线确定性 Mock：`MockLLM` / `EchoLLM`，无网络、无密钥、无随机数，未接真实多供应商。（第2章 2.2、第29章 29.3）
  2. 会话只存内存消息数组，不写磁盘；无 JSONL 会话树、无断线重放。（第13章 13.2、第29章 29.3）
  3. 压缩只做消息列表替换；摘要不写入会话条目，无 CompactionEntry 回放、无分支摘要。（第6章 6.2、第29章 29.3）
  4. MCP 仅实现 stdio 客户端；不支持 HTTP、OAuth、资源工具、codemode。（第17章 17.3、第19章 19.1、第29章 29.3）
  5. 内核不内置规划器、不内置子智能体；审批是扩展方案（拦截后靠模型重试），不是运行时 interrupt 恢复；扩展事件为官方最常用子集；无包管理器、无多模态图片块。（第9章、第11章、第26章 26.1、第23章 23.2、第24章 24.1）
- **教程结构（几篇几章、demo/测试数、教学内核边界一句话）**：第零篇 4 节前置课 + 8 篇 30 章 + 附录 A–E；每章五段式（目标与前置 / 术语卡 / 源码逐段讲解 / 动手验证 / 自测题与答案）。教学工程 v2 共 22 个源码文件、3136 行；15 个 `node:test` 测试文件共 101 项用例；14 个可运行 demo，快照共 191 行。mini_pi 用一个包复刻真实 PI 三层包（pi-ai / pi-agent / coding-agent）的核心语义，RPC 单独放 `src/rpc`；设置合并、认证凭据、遥测评测、包管理、多模态等外围模块不复刻。（前言、前置课一 TABLE 1、第29章 29.1、附录 C）

## 1. 总装与组件地图

- **入口 / 装配函数 / 装配顺序**：
  - 教学内核入口：`Agent` 类（`src/mini_pi/agent.ts`，232 行）把「状态 + 队列 + 中断 + 扩展」装配成可复用对象；循环入口 `runAgentLoop`（新任务）与 `runAgentLoopContinue`（续跑，最后一条不能是 assistant）。（第3章 3.1、第4章 4.1）
  - 装配顺序（`Agent` 构造函数）：合并调用方工具与扩展注册工具 → 取 `systemPrompt`（缺省 `DEFAULT_SYSTEM_PROMPT`）→ 取 `model`（缺省 `createModel()`）→ 生成初始 system 消息并在其上声明当前可见工具名清单。（第4章 4.1）
  - `prompt()` 流程：斜杠命令先交扩展 `runCommand`（命中则广播 `agent_settled` 直接返回，不进模型循环）→ 并发检查（`isStreaming` 为真则抛错）→ 新建 `AbortController` → 调 `runAgentLoop` → finally 清运行状态并广播 `agent_settled`。（第4章 4.1）
  - 真实 PI 三层包：`packages/ai`（pi-ai，供应商适配）、`packages/agent`（pi-agent，循环）、`packages/coding-agent`（宿主，会话/资源/扩展/压缩/协议）。（第1章 1.1、前置课四 TABLE 2）
- **组件清单（名称 + 一句话职责，10–16 个）**（教学内核 `src/mini_pi`）：
  1. `messages.ts`（161 行）：四种角色消息、assistant 内容块、StopReason、Usage 与构造/取文本辅助函数。
  2. `llm.ts`（222 行）：Model 描述、`StreamFn` 类型、`ProviderEvent` 联合、`MockLLM` / `EchoLLM` 两个离线适配器。
  3. `tools.ts`（114 行）：`AgentTool` 声明、JSON Schema 子集、`validateToolArguments`、结果构造 `createTextResult` / `createErrorToolResult`。
  4. `default_tools.ts`（150 行）：read / write / edit / bash 四个默认工具与工作区路径解析 `resolveInWorkspace`。
  5. `events.ts`（36 行）：`AgentEvent` 类型联合与 `AgentEventSink` 回调签名。
  6. `agent_loop.ts`（648 行）：双层循环、工具执行管线、截断保护、terminate 判定、工具集变更声明。
  7. `agent.ts`（232 行）：Agent 门面、steering/followUp 队列、并发保护、事件转发到扩展总线。
  8. `extensions.ts`（167 行）：`ExtensionRunner` 事件总线、工具/命令/自定义条目注册表、故障隔离、文件热加载。
  9. `resources.ts`（161 行）：`ResourceLoader` 双位置发现扩展/技能/模板/系统提示、技能解析、模板渲染。
  10. `compaction.ts`（159 行）：token 估算、阈值判断、切点选择、摘要压缩 `compactMessages`。
  11. `memory.ts`（88 行）：项目记忆向上扫描、候选顺序、realpath 去重、渲染进系统提示。
  12. `tool_filter.ts`（47 行）：include/exclude 通配模式工具可见性筛选。
  13. `mcp.ts`（296 行）：stdio JSON-RPC 客户端、远程工具包装、`tool_search` 与暴露模式组装。
  14. `src/rpc/jsonl.ts`（54 行）：严格 JSONL 序列化与 LF 分帧读取。
  15. `src/rpc/protocol.ts`（57 行）：RPC 命令/响应/事件类型定义。
  16. `src/rpc/transport.ts`（180 行）：Transport 抽象与 stdio/pipe/unix/tcp 四种传输；`rpc_server.ts`（180 行）、`client.ts`（273 行）、`gateway.ts`（162 行）、`cli/main.ts`（81 行）。（各章源码标注、第27章 27.1–27.3）
- **一句话总结「它怎么被拼起来」**：内核围绕一个 `Agent` 门面装配消息状态、双消息队列、扩展总线与工具表；循环在 `agent_loop.ts` 里反复「调模型 → 执行/拦截工具 → 结果回灌」，钩子（`beforeToolCall/afterToolCall/finishTurn/prepareNextTurn`）与扩展把规划、审批、安全、MCP 等能力从内核外挂上去；RPC 层再把同一 Agent 挂到 stdio 或本地 Socket 上对外驱动。（第3、4、24、27章综合）

## 2. 模型接入

- **Provider 抽象 / 支持的供应商**：
  - 抽象：`StreamFn = (model: Model, request: LLMRequest, options?: StreamOptions) => AsyncIterable<ProviderEvent>`；内核只依赖这一个函数类型，换掉 `streamFn` 即可从 Mock 切真实模型，Loop 一行不改。（第2章 2.2）
  - 真实 pi-ai 把 40 多家供应商差异藏在统一流式接口后；教学工程只内置 `MockLLM`（按剧本确定性产出）与 `EchoLLM`（回显最后一条用户消息，供 RPC/CLI 联调）。（第2章 2.2、第1章 1.1）
- **流式 / 工具调用格式**：
  - `ProviderEvent` 联合成员：`start`（partial 空内容）、`text_delta`、`thinking_delta`、`toolcall_end`（一个完整工具调用块）、`done`（带 stopReason 与 usage 的最终消息）、`error`（失败/中断消息）。（第2章 2.2、TABLE 4）
  - `LLMRequest` 只有 `messages: Message[]` 与 `tools: ToolDefinition[]` 两项；工具调用块 `ToolCallContent = { type:'toolCall', id, name, arguments }`，id 缺省由调用序号生成 `call_<index>_<i>`；工具结果靠同一 `toolCallId` 配对。（第2章 2.2、第5章 5.1）
- **回退链 / 重试 / 凭据**：
  - 教学离线：无重试、无凭据；`StreamOptions` 仅透传 `signal?: AbortSignal` 与 `apiKey?: string`。（第2章 2.2）
  - 真实 PI：凭据由 `core/auth-storage.ts` 与 `core/runtime-credentials.ts` 管理，支持 API Key 与 OAuth；模型选择由 `core/model-registry.ts`、`core/model-resolver.ts` 解析，真正调用走 `packages/ai` 供应商实现；教学不复刻这些外围模块。（第2章 2.1、自测题答案3）
- **模型配置在哪**：
  - 教学 `Model` 接口字段：`id / name / provider / api / contextWindow / maxTokens / reasoning / cost{input,output}`；`createModel` 缺省值：`id:'mock-model'`、`provider:'mock'`、`api:'mock'`、`contextWindow:128000`、`maxTokens:4096`、`reasoning:false`、`cost:{0,0}`，可被 `overrides` 覆盖（测试里常用 `createModel({ contextWindow:160 })` 触发压缩）。（第2章 2.2）
  - 真实 PI：设置先经 `core/settings-manager.ts` 合并全局与项目设置，再由 registry/resolver 解析模型；用量统计在 `core/usage-totals.ts`，缓存在 `core/cache-stats.ts`。（第2章 2.1、第8章 8.1）
  - 用量与成本口径：`Usage` 字段含 `input / output / cacheRead / cacheWrite / totalTokens / cost`；教学工程按输入、输出线性计算成本，真实 PI 在 `usage-totals.ts` 按会话汇总、在 `cache-stats.ts` 统计缓存命中。三条限额参数直接约束循环：`contextWindow` 用于压缩判断，`maxTokens` 触顶返回 `stopReason:'length'` 触发截断保护，`maxTurns` 限制最大轮数。成本控制四手段：默认工具集尽量小以省工具声明 token、工具输出分级截断、达阈值即压缩并合理设 `reserveTokens`、为任务设 `maxTurns` 与超时。（第8章 8.1、8.3）

## 3. 主循环（Loop）

- **名称与入口**：`runAgentLoop(prompts, context, config, emit, signal?)` 与 `runAgentLoopContinue(context, config, emit, signal?)`；实现于 `src/mini_pi/agent_loop.ts`（648 行）。（第3章 3.1）
- **一次 turn / step 的步骤序列**（`runLoop` 双层循环）：
  1. 外层 `while(true)`；内层 `while(hasMoreToolCalls || pendingMessages.length>0)`。
  2. `turns++`，超过 `maxTurns`（缺省 `config.maxTurns ?? 20`）即广播 `agent_end` 并返回 `reason:'max_turns'`。
  3. 若上一轮存在：调 `prepareNextTurn(lastTurn, signal)`，可换模型、换工具集、追加消息（真实 PI 的压缩/摘要就在此钩子完成）；之后再拉一次 steering 防轮间插话漏入。
  4. `declareToolChanges`：对比当前工具名与已声明集合，有增删就写一条带 `tools` / `toolsAdded` / `toolsRemoved` 的 system 消息。
  5. 把 pending（steering 及准备阶段追加）消息并入消息流。
  6. `streamAssistantResponse`：先 `transformContext` 裁剪消息 → `convertToLlm`（缺省 `defaultConvertToLlm` 只留 system/user/assistant/toolResult 四类角色）→ 调 `streamFn` → 消费 `text_delta/thinking_delta/toolcall_end` 更新 partial 并广播 `message_update`，`done/error` 落成最终 assistant 消息。
  7. 终态判定：`stopReason==='error'` 或 `'aborted'` → 调 `finishTurn`、广播 `turn_end/agent_end`，返回 `error` 或 `aborted`。
  8. 取 `toolCalls`；若 `stopReason==='length'` 走 `failToolCallsFromTruncatedMessage` 整批判失败；否则 `executeToolCalls` 并行/串行执行。
  9. 组装 `lastTurn={message, toolResults, messages}`，调 `finishTurn` 决策；广播 `turn_end`；`decision.action==='end'` 则返回 `completed`。
  10. 拉取 steering；内层退出后拉 follow-up，非空则把 follow-up 作为 pending 再开一轮，否则退出外层循环。（第3章 3.1）
- **停止条件 / 最大轮次 / 中断点**：
  - 停止：模型 `error/aborted`；`finishTurn` 返回 `{action:'end'}`；无工具调用且无 steering/follow-up；`maxTurns` 护栏；一批工具结果 `terminate===true` 全部为真时不再请求模型（`shouldTerminateToolBatch`）。（第3章 3.1、3.2）
  - 中断点：`AbortSignal` 贯穿 prepare/execute/模型流；`abort()` 经 `AbortController` 触发，模型流产出 `error(aborted)`；运行中再次 `prompt` 直接抛并发错误（提示等待完成、`abort()` 或改用 `steer()/followUp()`）。（第3章 3.2、第4章 4.1）
- **与别家不同的地方**：显式区分 steering（下一轮前插话）与 follow-up（本应结束时再开一轮）两条队列；轮间 `prepareNextTurn` 与结束 `finishTurn` 双钩子；工具集变化用增量 system 消息声明，保持「可执行工具」与「模型被告知的工具」一致；`length` 截断保护是整批拒绝而非挑单个半截调用。（第3章 3.1、3.2）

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

## 5. 中断与恢复

- **检查点 / 恢复机制**：
  - 教学：无持久化检查点；续跑入口 `runAgentLoopContinue`（要求上下文非空、末条不是 assistant）。需要持久化时教程给出的最小做法：每条新消息追加写 JSONL，恢复时逐行读出并过滤四类角色；压缩摘要作为一条 user 消息写入并记录压缩标记，加载时按序回放得到等价上下文。（第3章 3.1、第13章 13.2）
  - 真实 PI：会话树 + `CompactionEntry`；打开会话按树投影当前分支消息，压缩条目告诉加载器「此前历史已总结为这段摘要」，从而恢复等价上下文。（第13章 13.1、第6章 6.2）
- **中断类型（审批中断 / 工具中断 / 崩溃）**：
  - 审批/拦截中断：扩展 `tool_call` 返回 `{block, reason?}` 阻断工具执行（规划闸门、权限闸门、审批待批均走此路）。（第10章 10.1、第25章 25.1、第26章 26.1）
  - 工具中断：execute 阶段捕获工具抛错，收口为 `isError` 结果，不外泄为循环崩溃；找不到工具转 `missingToolError` 错误结果。（第3章 3.1 prepare/execute）
  - 模型/任务中断：`abort` 经 `AbortController` 中断模型流，返回 `aborted`；模型 `error` 结束本轮与任务。（第3章 3.1）
- **恢复的关键条件**：错误要分类处理——模型报错可退避重试；工具失败转成错误结果交模型自愈；主动取消/超时不应重试。真实 PI 的 `core/agent-session.ts`（4673 行）负责创建 Agent、会话文件、扩展事件、触发压缩、自动重试与上下文溢出恢复；教学把重试/恢复留作扩展点：外层捕获 `status==='error'` 退避重试、在 `prepareNextTurn`/轮间调 `compactMessages` 压缩、用 abort 配合 `AbortSignal` 处理超时。（第4章 4.2）

## 6. 系统提示装配

- **分层 / 来源（base、developer、AGENTS.md、skills 目录、环境上下文…）**：
  - 教学装配顺序：基础提示（`DEFAULT_SYSTEM_PROMPT`：「你是一个严谨的工程助手。先理解目标，再决定是否调用工具；只根据工具返回的事实作答，不确定就明确说明。」）→ 追加规则（`APPEND_SYSTEM.md`）→ 项目约定（AGENTS.md 等渲染段）→ 技能索引。（第4章 4.1、第12章 12.2、第21章 21.2、第22章 22.1）
  - 项目记忆来源：`CONTEXT_FILE_CANDIDATES = ['AGENTS.override.md','AGENTS.md','AGENTS.MD','CLAUDE.md','CLAUDE.MD']`，每个目录取第一个命中；渲染标题 `## 项目约定（从 AGENTS.md 等文件自动加载）`。（第12章 12.1、12.2）
  - 真实 PI：`core/system-prompt.ts` 把系统提示拆成基础规则、工具说明、项目上下文、技能索引、追加规则等 section，按稳定顺序拼装。（第21章 21.2）
- **静态 vs 动态 / 缓存稳定性的处理**：提示缓存要求请求前缀稳定，故系统提示与工具声明在会话中尽量不变；动态加工具走 `declareToolChanges` 追加增量声明，而不是悄悄重排系统提示；压缩摘要追加在历史前部、保留区保持稳定；每次请求都会变的内容（时间戳、随机数）不要进前缀。教学未实现缓存计费，但 `Usage.cacheRead/cacheWrite` 预留了统计口径。（第8章 8.2、第21章 21.2）
- **具体文件或函数**：`agent.ts` 的 `DEFAULT_SYSTEM_PROMPT`；`memory.ts` 的 `loadProjectMemory / renderProjectMemory / buildSystemPromptWithMemory`；`resources.ts` 的 `ResourceLoader.reload`（产出 `systemPrompt`、`appendSystemPrompt`、`extensions/skills/prompts/diagnostics`）、`parseSkillMarkdown`、`renderPromptTemplate`。`reload` 扫描两个根目录：`extensions` 下 `.ts/.mjs/.js` 入集合并按文件名排序；`skills/<name>/SKILL.md` 解析后按技能名入 Map（同名后者覆盖，缺 `SKILL.md` 记一条 diagnostics）；`prompts/*.md` 取首个非空行作描述（截 100 字）；`SYSTEM.md` 项目覆盖全局，`APPEND_SYSTEM.md` 追加。加载器不缓存结果，每次 `reload` 重读磁盘；模板占位符 `{{args}}`、`{{$ARGUMENTS}}` 等价替换为调用参数，其余 `{{key}}` 用 vars 填充，未知变量原样保留。（第12章 12.2、第21章 21.1、第22章 22.1）

## 7. 上下文压缩（Compaction）

- **触发条件（阈值 / 比例 / 窗口）**：`shouldCompact(contextTokens, contextWindow, settings)`：`contextTokens > contextWindow - reserveTokens` 即触发；`reserveTokens` 默认 `16384`（教程注明与真实 PI 一致），`keepRecentMessages` 默认 `4`。（第6章 6.1、TABLE 8）
- **保留窗口 / 摘要位置 / 二次压缩**：
  - `findCutPoint`：从末尾向前留 `keepRecentMessages` 条非系统消息，再把切点后移到 user 消息边界，避免把一轮 assistant 工具调用与对应工具结果拆开。（第6章 6.1）
  - 摘要：`SUMMARIZATION_PROMPT` 要求按 `## 目标 / ## 已完成 / ## 关键决定 / ## 待办与下一步` 四小节输出，保留精确文件路径、函数名与报错信息；摘要落成一条带 `[上下文压缩摘要]` 前缀的 user 消息。（第6章 6.1）
  - 压缩后列表 = 系统消息 + 摘要 user 消息 + 保留的最近消息；`CompactionResult.reason` 取值 `compacted / below_threshold / summary_failed`。（第6章 6.1）
- **历史落盘 / 驱逐策略**：教学不落盘；摘要失败（error 事件或摘要为空）返回 `summary_failed` 并保留原历史不丢，由调用方决定重试或报错；低于阈值 `below_threshold` 原样返回。（第6章 6.1）
- **真实口径 vs 教学简化**：真实 PI 压缩位于 `core/compaction/compaction.ts` 与 `branch-summarization.ts`，压缩结果作为 `CompactionEntry` 写入会话 JSONL（不直接改写历史），支持基于上一版摘要的增量更新与分支分叉时的上下文继承；教学简化为内存消息列表替换。token 估算：教学 `estimateTokens` 按 CJK 字符 1 token、ASCII 4 字符 1 token 粗估；真实 PI 优先用模型返回的 Usage 与 `calculateContextTokens`，估算仅在缺 Usage 时使用。（第6章 6.1、6.2）
- 演示口径：demo 10 用 `contextWindow:160`、`reserveTokens:20`、`keepRecentMessages:2`，压缩前 182 → 压缩后 90（第6章动手验证；注意这是演示覆盖值，不是默认值）。

## 8. 工具输出治理

- **截断 / 落盘 / spill / 预算**：
  - 教学 `read` 工具：单行超 `MAX_LINE_CHARS=2000` 字符截断并附 `…[单行超长已截断]`；默认 `DEFAULT_READ_LINES=2000` 行，用 `offset`（起始行，0 开始）/ `limit` 分页；返回 `truncated: offset+limit < lines.length` 与 `totalLines/returnedLines`。（第7章 7.1、第15章 15.1）
  - 教学 bash：`exec` 带 `timeout`（默认 `30000` ms）、`maxBuffer: 1024*1024`（1MB）、`windowsHide:true`；失败返回错误结果文本。（第15章 15.1）
- **具体阈值与函数**：`resolveInWorkspace` 做路径边界；真实 PI 在 `core/tools/truncate.ts` 提供 `truncateHead / truncateTail / truncateLine`，bash 工具用 `output-accumulator.ts` 在上限内按策略保留头部或尾部，并在结果里写明原始大小与截断说明。（第7章 7.2、第15章 15.1）
- **目的与代价**：原则是截断必须让模型知道「内容被截断了、怎么拿剩余部分」，不能悄悄丢数据；代价是大文件/长输出需要模型显式分页再次读取。教学工具结果只有文本块，无图片/附件块。（第7章 7.2、第23章 23.2）

## 9. 记忆

- **项目记忆文件（AGENTS.md / MEMORY.md / USER.md …）**：候选顺序 `AGENTS.override.md → AGENTS.md → AGENTS.MD → CLAUDE.md → CLAUDE.MD`；从 cwd 向上扫描，`maxDepth` 默认 `32` 层防无限循环；用 `realpath` 去重（同一文件经不同路径只算一次，应对嵌套 worktree/符号链接）；结果顺序「根目录在前、cwd 在后」，越靠近工作目录的约定越靠后、权重越高；读取去 BOM。（第12章 12.1、12.2）
- **会话记忆 / 跨会话检索（FTS5 / session_search / 长期记忆）**：
  - 教学会话记忆 = 内存消息数组；真实 PI 为 SessionManager JSONL 会话树（见第4、13章）。（第13章 13.1、13.2）
  - 长期记忆：PI 无内置向量记忆；扩展示例在扩展加载时读主目录/工作区 `.pi-memory.json`，把偏好注入系统提示，注册 `remember` 工具显式写新事实，并用 `appendEntry('memory_update', …)` 记录变更。（第14章 14.2）
- **写入机制（审批 / 冲突更新 / 有界大小）**：教学项目记忆只读加载；长期记忆生产需考虑：写入是否人工确认、事实冲突如何更新而非无限追加、敏感信息过滤、检索用全文匹配还是向量；先有结构化字段（事实、来源、时间、作用域）再谈检索技术。教学未实现写入审批、冲突去重与有界大小。（第14章 14.2）
- **代价**：方法/检查清单类内容应放 Skill 按需加载，写进 AGENTS.md 会导致每次请求都注入大量步骤文本；长期记忆需要额外存储与检索成本。（第14章 14.1）

## 10. 工具注册与执行管线

- **注册表 / 工具定义 schema**：
  - `AgentTool<TArgs>`：`name / label? / description / parameters: JsonSchemaObject / executionMode?: 'parallel'|'sequential' / execute(toolCallId, args, signal?, onUpdate?) => Promise<AgentToolResult>`；发给模型的 `ToolDefinition` 由 `toToolDefinition` 抽 `name/description/parameters`。（第16章 16.1、第15章 15.1）
  - Schema 子集：`type`（object/string/number/integer/boolean/array）、`description`、`properties`、`required`、`items`、`enum`、`additionalProperties?`；校验规则：参数必须 object；必填缺失报错；类型不匹配报错（number 同时接受 integer）；enum 不在列表报错；数组 `items` 逐个检查。（第16章 16.1）
- **执行管线（校验 → 权限 → 钩子 → 执行 → 结果包装）**：
  - `prepare`：中断检查 → 找工具（找不到转 `missingToolError` 错误结果）→ `validateToolArguments` → 扩展 `tool_call` 拦截（`block` 可阻断、可带 `terminate`）→ 宿主 `beforeToolCall` 叠加。（第3章 3.1 `prepareToolCall`、第4章 4.1）
  - `execute`：`performance.now()` 计时，捕获工具异常收口为 `isError` 结果，支持 `onUpdate` 进度回调（`tool_execution_update` 事件）。（第3章 3.1 `executePreparedToolCall`）
  - `finalize`：扩展 `tool_result` 先改写 content/isError，宿主 `afterToolCall` 再叠加；钩子自身抛错整体判失败。（第3章 3.1 `finalizeExecutedToolCall`、第4章 4.1）
- **错误包装 / 幂等 / 并发**：`createErrorToolResult(message)` 构造错误结果；`terminate` 标记在整批全部为真时结束循环。并发：`toolExecution` 可选 `parallel/sequential`；批内任一工具 `executionMode==='sequential'` 整批串行；并行用 `Promise.all` 按输入顺序返回，保证工具结果与 assistant 工具调用顺序配对。真实 PI 另有 `core/file-mutation-queue.ts` 把同一文件的并发写串行化；教学工程 `write/edit` 均为 `sequential`，天然串行，不设该队列。（第3章 3.1、3.2、第15章 15.1）
- **内置工具数量 / 名称**：教学默认四个：`read / write / edit / bash`。真实 PI 另有 `grep/find/ls` 等，但默认工具集刻意精简以减少工具声明 token 与选择难度。（第15章 15.1、自测题答案35）
- 补充：`write/edit/bash` 为 `sequential`（有副作用），`read` 为 `parallel`；`edit` 要求 `oldText` 逐字符唯一匹配，找不到或出现多次都失败；`write` 父目录自动创建。（第15章 15.1）
- 工具可见性筛选（`tool_filter.ts`，47 行）：`ToolFilter { include?: string[]; exclude?: string[] }`；`include` 为空或缺省表示全部候选，先按 include 过滤，再按 exclude 移除，exclude 优先级更高；通配符 `*` 匹配任意字符，其余字符按字面整串匹配（`patternToRegExp` 把 `*` 转 `.*`、其他正则元字符转义）。`hiddenToolNames` 返回被筛掉的工具名供日志说明。真实 PI 的 `--tools` / `--exclude-tools` 同语义；MCP 工具名统一 `mcp__<server>__<tool>`，可用 `mcp__*` 整类过滤。demo 12：`include=[read,write,edit]` 加 `exclude=[edit]`，可见工具为 read、write。（第16章 16.2、动手验证）

## 11. MCP

- **传输（stdio / HTTP / socket）**：教学 `McpStdioClient` 用 `spawn` 启动子进程，stdio 三通道 pipe；协议 JSON-RPC 2.0 over stdio，行分隔 JSON。真实 PI 支持 stdio 与 HTTP 两种服务。（第19章 19.1、第17章 17.1）
- **配置与发现 / 按需暴露 / 资源**：
  - 真实：独立包 `packages/mcp`，内置 MCP 扩展读取 `mcp.json` 管理连接；`core/mcp-servers.ts` 只校验与保存配置；扩展可经 `registerMcpServer` 动态注册服务；资源工具 `list_mcp_resources / list_mcp_resource_templates / read_mcp_resource`。（第17章 17.1、18.3）
  - 教学：`McpServerConfig { command, args?, env?, cwd?, requestTimeoutMs? }`；发现流程 `initialize → tools/list → wrapMcpTool`；资源工具省略。（第19章 19.1）
  - 按需激活：`createToolSearchTool(catalog, activate)` 返回名为 `tool_search` 的工具，参数 `query`；执行时在目录中按名称与描述做**不区分大小写的子串匹配**，对每个命中工具调 `activate(match.tool)`（demo 中即 `agent.addTool(tool)` 追加到 `state.tools`），循环在下一次请求前比较工具声明，发现新增就写一条带 `toolsAdded` 的 system 消息；无匹配时返回可用工具清单，便于模型换关键词重试。（第18章 18.2）
  - 暴露方式（真实四种）：`direct`（直接声明给模型）、`deferred`（不声明，模型调 `tool_search` 命中后激活）、`codemode`（只允许脚本调用、不声明给模型）、`hidden`（已连接但不可达）。教学 `McpExposure` 仅实现 `direct/deferred/hidden`，codemode 不实现。（第17章 17.1、第19章 19.1）
- **会话池 / 超时 / 权限**：`requestTimeoutMs` 默认 `15000` ms；`#pending` 表按递增 id 保存 Promise 与定时器；连接关闭/进程退出/超时都清定时器并拒绝挂起请求；远程工具包装后 `executionMode:'sequential'`；工具名 `mcp__<server>__<tool>`；握手 `initialize`（协议版本 `2024-11-05`、clientInfo `mini_pi/1.0.0`）后发 `notifications/initialized` 通知。（第19章 19.1）
- **真实口径 vs 教学简化**：教学不支持 HTTP、OAuth、资源工具、codemode；远程 `isError` 与调用异常都收口为本地 `isError` 工具结果，不抛进循环。mock 服务 `examples/mcp/mock_mcp_server.mjs`（96 行）提供 `weather_lookup`、`reverse_text` 两工具，处理 `initialize / notifications/initialized / tools/list / tools/call`。（第18章 18.1、第19章 19.1、第17章 17.3）

## 12. Skill

- **SKILL.md 格式 / frontmatter**：路径 `skills/<name>/SKILL.md`；front matter 由两行三个减号包起，声明 `name` 与 `description`；`parseSkillMarkdown` 无 front matter 时取一级标题后首段作描述（截断 120 字符）。示例 `examples/.pi/skills/code-review/SKILL.md`（30 行）。（第20章 20.1、第22章 22.1）
- **发现路径 / 来源优先级**：全局 `~/.pi/agent/{extensions,skills,prompts}` 与项目 `<cwd>/.pi/{extensions,skills,prompts}`；roots 顺序全局在前、项目在后，同名后者覆盖前者（项目优先）。（第22章 22.1）
- **渐进披露 / 目录预算 / 按需加载**：系统提示只注入技能索引（名称 + 描述），模型判断需要时再读 SKILL.md 全文，或经斜杠命令 `/skill:code-review` 加载；技能越多，避免全文塞入每次请求的收益越大。教学 demo 06 演示把技能索引拼进系统提示交给 Agent。（第20章 20.2、第22章 22.1）
- **自写技能 / 自进化 / Curator**：教程未涉及自进化技能与 Curator 机制。真实 PI `core/skills.ts` 校验名称长度、描述长度、名称与目录名一致，处理 `.gitignore/.ignore/.fdignore` 忽略规则，并支持 `disable-model-invocation` 字段。（第20章 20.1）

## 13. 执行环境与沙箱

- **Shell / PTY / 文件系统**：bash 工具走 `node:child_process` 的 `exec`（非 PTY），`cwd` 为 workspace，`timeout` 默认 30000 ms，`maxBuffer` 1MB，`windowsHide:true`；文件类工具用 `node:fs/promises`，全部限制在 workspace 内。（第15章 15.1）
- **沙箱后端 / 档位（如 Seatbelt、Landlock、三档权限…）**：教学无独立沙箱后端、无权限档位；路径边界由 `resolveInWorkspace` 解析相对路径，以 `..` 开头或是绝对路径即抛「路径越界」。真实 PI 有项目信任（`trust-manager.ts`：首次在某目录运行询问是否信任该项目及其配置）与沙箱环境变量（`bash-executor.ts`），在受限环境中运行 bash。（第15章 15.1、第25章 25.2）
- **路径边界 / 网络策略**：教学未实现网络隔离策略；越界路径在文件工具与 bash 工作区层面拒绝。（第15章 15.1）
- **它是否做沙箱（不做也要写清）**：mini_pi 不做系统级沙箱，只做工作区路径限制 + 工具调用拦截 + 输出检查三层；执行环境隔离（第四层）在教学中留作扩展方向。（第25章 25.2）

## 14. 审批与安全

- **审批流 / 决策类型（once / always / reject / ask…）**：
  - 真实 PI：扩展拦截 + 扩展 UI 确认；在 `tool_call` 事件判断工具是否属高风险类别（写文件、执行命令），需审批时向用户展示工具名与参数，等待允许/拒绝，并把结果写入审计记录。（第26章 26.1）
  - 教学：`ExtensionContext.ui.notify` 只做通知记录、无阻塞交互；最小审批原型在扩展里维护「待审批表」：高风险调用先登记并返回 `block`（原因写明等待审批），用户经斜杠命令 `/approve <编号>` 放行后，模型重新发起同一调用，扩展查到放行记录再放行并删除记录。审批 key = `toolName:JSON.stringify(arguments)`。（第26章 26.1）
  - once/always/reject/ask 这类粒度决策：教程未逐项列出。
- **危险命令规则 / 权限规则引擎**：示例扩展 `permission-gate.ts`（66 行）四条 `GATE_RULES` 正则：`rm -r / rm -rf`、`mkfs(.*)`、`shutdown/reboot/poweroff`、`format X:`；命中即 `{block:true, reason}`。另注册 `gate_rules` 工具与 `/gate`、`/audit` 命令，`tool_execution_end` 写 `tool_audit` 审计条目。（第25章 25.1）
- **HITL 中断与恢复**：PI 路线 = 拦截后靠模型重新发起调用；对照 Deep Agents `HumanInTheLoopMiddleware` + `interrupt_on` 是运行时暂停、保存图状态、外部确认后恢复执行，不需模型重发。生产审批单需编号与过期时间、参数摘要防偷换、放行只能用一次、审批记录持久化。（第26章 26.1）
- **提示注入 / 安全边界（若有专门章节）**：完整 Harness 安全至少四层——① 工作区路径限制；② 工具调用拦截；③ 执行环境隔离（真实 PI 项目信任 + 沙箱）；④ 输出检查（防敏感/异常内容进入上下文）。系统提示只是建议，模型可能忽略，真正约束必须在 Harness 代码里执行。（第1章 1.2、第25章 25.2）

## 15. 任务规划

- **规划机制名称（TodoList / Goal / Plan / todo 工具…）**：PI 内核不内置 plan mode、不内置 todo 工具；默认规划能力来自系统提示（先理解目标、先读相关文件再修改、完成后验证）与精简工具集。教学扩展示例：`write_todos` 工具 + `tool_call` 计划闸门 + `appendEntry` 记录。（第9章 9.1、第10章 10.1）
- **是否有默认规划（没有就明确写「默认没有」）**：默认没有。内核不维护待办清单；待办状态若放进内核，还要处理压缩是否保留、子智能体是否继承、会话恢复如何重建等同步问题，这是 PI 选择不内置的理由。（第9章 9.1、9.2）
- **计划闸门 / 完成判定**：
  - 闸门：`SIDE_EFFECT_TOOLS = {write, edit, bash}`；调用这些工具前，若不存在状态为 `in_progress` 的待办，返回 `block` 并提示先 `write_todos` 登记。（第10章 10.1）
  - `TodoItem { id:number; content:string; status:'pending'|'in_progress'|'completed' }`；同一时间最多一项 `in_progress`，否则工具返回 `isError`；注册斜杠命令 `/todos` 查看清单；`appendEntry('todos', …)` 留痕。（第10章 10.1）
  - 完成判定：教学未实现自动把待办标记 completed；规划组成三职责 = 显式待办状态、执行前计划闸门、可观测与持久化。（第9章 9.2、第10章 10.2）

## 16. 子智能体与委派

- **机制名 / 内置 subagent 列表**：无内置子智能体；扩展注册一个 `task` 工具，参数 `description`（必填）+ 可选 `agent` 类型。真实工程方向另需深度限制、超时与中断传播、并行上限、父级追踪标识、结果大小截断、子 Agent 能否写文件等，教学均未实现。（第11章 11.1）
- **隔离 vs fork / 上下文继承**：最小实现创建新 `Agent` 实例，使用与主 Agent 相同 `streamFn`（真实可换更便宜模型）、专用系统提示、只读工具，不传主会话消息；`await subAgent.prompt(description)` 后把 `getLastAssistantText()` 作为工具结果返回。子 Agent 的工具调用与事件不广播给主会话订阅者，只回最终文本，即上下文隔离。fork 上下文（复制父会话消息给子 Agent）是可选方向，教学未实现。（第11章 11.1）
- **预算（并发 / turn / 超时）**：教程未给出并发数、turn 上限或超时预算；仅列为生产待补项。（第11章 11.1）
- **结果契约 / 回灌**：子 Agent 最终文本作为一条 `toolResult` 回灌主会话；对照 Deep Agents `SubAgentMiddleware`（声明式 `SubAgent` / 编译期 `CompiledSubAgent`，经 task 工具调用，支持 fork 上下文、独立中间件栈与结构化输出）；PI 路线把这些显式暴露在扩展里，由实现者决定边界。（第11章 11.1）

## 17. 多代理协作 / 协议 / 前端接入

- **Agent Teams / Workflow / agent registry / message board / ACP / SDK**：教程未涉及 Agent Teams、Workflow、agent registry、message board 或 ACP。多代理协作层面仅有网关 `Gateway`：把多个客户端连接路由到多个会话 Agent，`attach` 切会话、`list_sessions` 查看会话与在线客户端。（第27章 27.3）
- **前端（TUI / Web / Gateway 平台适配器数量）**：教学 CLI 三模式 `rpc`（stdio JSONL RPC）、`rpc-socket`（命名管道/Unix socket/TCP 服务端，首行输出 `LISTEN <地址>`）、`chat`（极简交互式，`you> ` 提示，exit/quit 退出）；启动命令分别为 `npm run cli -- rpc`、`npm run cli -- rpc-socket`、`npm run cli -- chat`；教学以该 CLI 代替官方 pi-tui。Transport 抽象支持四类：stdio 子进程管道、Windows 命名管道（`\\.\pipe\...`）、POSIX Unix domain socket、TCP `127.0.0.1` 回环（兜底，端口 0 自动分配）。（第27章 27.3、`cli/main.ts`、附录 C）
- 真实 PI 前端形态：stdio RPC、print、JSON、TUI（第29章 29.3 边界表）。

## 18. 调度与后台任务

- **Cron / Schedule / Jobs / 后台运行**：教程未涉及 cron、定时任务、后台 job 或无人值守调度。
- **无人值守的安全边界**：教程未设专门的后台任务安全边界；相关约束分散在审批/超时/沙箱章节（见第13、14章）：危险命令拦截、`abort` 超时中断、工具结果截断。

## 19. 可观测、回放与评测

- **日志 / 轨迹 / 快照 / VCR / 诊断**：
  - 教学无独立日志模块，可观测性完全依赖事件流：`collectEvents` 收集事件数组、`eventTypes` 映射类型序列断言顺序；扩展加载失败/处理器抛错写入 `diagnostics`（宿主可展示而不中断运行）。（第28章 28.2、第24章 24.1）
  - 常见排错口径（附录 B）：MCP 请求超时先看子进程 stderr、必要时调大 `requestTimeoutMs`；MCP 进程启动失败核对 `command/args` 路径（演示用 `process.execPath`）；规划扩展没拦截 write 先查 `runner.diagnostics` 与 `tool_call` 处理器是否注册；技能不出现查 `SKILL.md` 是否存在、文件名大小写；改扩展后行为没变属 ESM 模块缓存，需经 `loadExtensionFromFile` 重新加载带时间戳的 URL；快照不一致若是有意改动跑 `npm run run:all` 刷新。（附录 B TABLE 40）
  - 快照回归：`tests/demos.test.ts` 遍历 14 个 demo，读取 `outputs/expected/demo_XX_*.txt` 与真实输出逐字比较；快照不含时间戳、耗时、临时路径、随机端口，故稳定；有意改动跑 `npm run run:all` 刷新，意外漂移修代码。（第28章 28.2、附录 C）
  - 真实 PI：`packages/telemetry` 遥测上报；`core/diagnostics.ts`、`settings-diagnostics.ts` 配置与运行诊断；`core/timings.ts` 耗时；`core/crash-log.ts` 崩溃日志；`core/cache-stats.ts` 缓存命中；`packages/evals` 评测脚本与任务集，供提示词/模型/工具改动后回归比较。（第28章 28.1）
- **教学工程的验收口径（demo 数、快照数、测试数）**：101 项测试、15 个 `node:test` 文件；14 个 demo、快照共 191 行。测试分布：demos 14、compaction 5、extensions 10、gateway 3、jsonl 5、loop 22、mcp 5、memory 4、messages 5、planning 3、resources 4、rpc_socket 4、rpc_stdio 7、tool_filter 4、tools 6。命令口径：`npm run test` 输出 `# tests 101` 与 `# pass 101`；`npm run check` = 类型检查 + 测试；`npm run run:all` 运行 14 个 demo 并刷新快照（写出 14 个文件共 191 行）；`node --experimental-strip-types --test tests/mcp.test.ts` 单跑 MCP 测试 5 项通过。（第29章 29.1、附录 C、README 测试表）

## 20. 扩展机制

- **扩展点（插件 / middleware / hooks / 扩展 API）**：扩展是默认导出 `function (pi: ExtensionAPI) => void | Promise<void>` 的模块；`ExtensionAPI` 四能力：`on(event, handler)` 订阅/拦截事件、`registerTool(tool)` 注册模型可调用工具、`registerCommand(name, options)` 注册斜杠命令、`appendEntry(customType, data?)` 持久化自定义状态。教学实现的事件子集：`tool_call / tool_result / tool_execution_end`。（第24章 24.1）
- **自修改边界（如有）**：扩展可注册工具/命令、拦截与改写工具调用结果、记录自定义条目；不能修改内核循环。真实 PI 扩展还支持 UI 交互、模型提供商注册、MCP 服务注册与更细粒度事件，教学保留最核心四件事。（第24章 24.1）
- **故障隔离 / 热加载**：`on` 处理器包一层 try/catch，异常写入 `diagnostics` 并返回 `undefined`；`loadExtensionFromFile` 动态 import 取 default 导出调用，加载失败返回 `{ok:false,error}` 并写 diagnostics，不抛给主流程；重名工具注册抛错。热加载用 `pathToFileURL(filePath).href + '?t=' + Date.now()` 时间戳查询参数绕过 ESM 模块缓存。`emit` 按注册顺序调用处理器，返回最后一个非 undefined 的结果，支持后注册扩展覆盖先前拦截/改写。（第24章 24.1）

## 21. 文档口径 vs 源码口径（冲突清单）

- **流式事件分类数**：`llm.ts` 文件头注释写「合并为 5 类」，但 `ProviderEvent` 联合、TABLE 4 与正文「六种事件」均列 6 类：`start / text_delta / thinking_delta / toolcall_end / done / error`。裁定：以代码联合与正文 6 类为准。（第2章 2.2）
- **规划/子智能体是否内置**：真实 PI README 明确跳过 plan mode 与 sub-agents；教程第9、11章据此写「内核无内置，靠提示与扩展/包」，不要写成「PI 自带 TodoList/SubAgent」。（第9章 9.1、第11章 11.1）
- **压缩默认预留**：`reserveTokens` 默认 `16384`（注明与真实 PI 一致）；demo 10 的 `reserveTokens:20`、`keepRecentMessages:2` 是演示覆盖值，`keepRecentMessages` 缺省为 `4`，不可把演示值当默认值。（第6章 6.1、demo 10）
- **MCP 暴露方式数量**：真实四种 `direct/deferred/codemode/hidden`；教学 `McpExposure` 类型只有 `direct/deferred/hidden`，codemode 明确不实现。（第17章 17.1、第19章 19.1）
- **AgentMessage 类型**：教学 `AgentMessage = Message`（四角色同构）；真实 PI 的 AgentMessage 可含扩展自定义条目，靠 `convertToLlm` 在调用 LLM 前过滤。（第5章 5.1、第3章 3.1）
- **read 工具的图片文案 vs 实现**：`read` 工具 description 文案写「图片以附件形式返回」，但教学工程按 23.2 边界未实现图片/附件块，工具结果只有文本块；附件处理属于真实 PI 的 `tool-result-images.ts` / `image-*` 模块，教学不复刻。（第15章 15.1、第23章 23.2）
- **会话持久化格式**：真实 PI 会话格式版本 3、JSONL 会话树（`session-manager.ts` 2066 行）；教学无版本号、无落盘。（第13章 13.1、13.2）
- **外围模块归属**：设置合并、模型 registry/resolver/runtime、auth-storage/runtime-credentials、usage-totals、cache-stats、telemetry、diagnostics、timings、crash-log、evals、package-manager、file-processor/image-*、tool-result-images 均为真实 PI 模块；教学仅留对应抽象或完全不复刻。（第2、8、12、23、28章各小节）
- **v2 复刻范围**：教学 v2 在 v1 基础上新增 compaction、memory、tool_filter、mcp 四个模块，外加 planning 规划扩展示例；真实 PI 三层包为 `packages/ai`（pi-ai）、`packages/agent`（pi-agent）、`packages/coding-agent`（宿主），教学把三层语义压进 `src/mini_pi` 单包，RPC 单独放 `src/rpc`。（第29章 29.1、自测题答案1）
- **关键源码行数（教学工程，便于核对）**：llm.ts 222、agent_loop.ts 648、events.ts 36、agent.ts 232、messages.ts 161、compaction.ts 159、default_tools.ts 150、tools.ts 114、tool_filter.ts 47、memory.ts 88、resources.ts 161、extensions.ts 167、mcp.ts 296、jsonl.ts 54、protocol.ts 57、rpc_server.ts 180、client.ts 273、transport.ts 180、gateway.ts 162、main.ts 81；mock_mcp_server.mjs 96、planning.ts 85、permission-gate.ts 66。真实 PI 对照：agent-session.ts 4673 行、session-manager.ts 2066 行。（各章源码头注、第4章 4.2、第13章 13.1）

## 22. 可引用的数字与金句（每条 ≤30 字，附章号）

- 16 个 Harness 组成，按组成而非文件名组织教学。（前言/第1章）
- 教学 v2：22 个源码文件、3136 行。（前言/第30章）
- 101 项测试、15 个测试文件、14 个 demo、快照 191 行。（第29章/附录 C）
- 真实 pi-ai 适配 40 多家供应商，统一在 StreamFn 后。（第2章 2.2）
- `maxTurns` 缺省 20，防工具死循环。（第3章 3.1）
- 压缩预留 `reserveTokens` 默认 16384。（第6章 6.1）
- 压缩保留最近 `keepRecentMessages` 默认 4 条，切点对齐 user。（第6章 6.1）
- read 单行 2000 字符、默认 2000 行分页。（第7章 7.1/第15章）
- bash 超时默认 30000 ms、输出上限 1MB。（第15章 15.1）
- MCP 请求超时默认 15000 ms；协议版本 2024-11-05。（第19章 19.1）
- 默认工具四个：read / write / edit / bash。（第15章 15.1）
- MCP 工具命名 `mcp__<server>__<tool>`。（第16章 16.2/第19章）
- 项目记忆向上扫描默认 32 层，realpath 去重。（第12章 12.2）
- 四层安全边界：路径、拦截、隔离、输出检查。（第25章 25.2）
- 扩展四入口：on / registerTool / registerCommand / appendEntry。（第24章 24.1）
- JSONL 只认 LF 分帧，不用 readline（避开 U+2028/2029）。（第27章 27.1）
- 触发截断保护的 stopReason 是 `length`，整批拒绝。（第3章 3.1/第8章）
- 规划/子智能体/审批均外置扩展，内核保持精简。（第9/11/26章）

## 23. 一句话对照钩子（给写作章用）

- **总装**：小内核加厚宿主——三层包语义压进 mini_pi 单包，规划、安全、审批、MCP 全靠钩子与扩展外挂。
- **Loop**：双层循环 + steering/follow-up 双队列，轮间 `prepareNextTurn`、结束 `finishTurn` 双钩子。
- **工具**：prepare/execute/finalize 三段式，扩展拦截优先于宿主钩子，并行 `Promise.all` 保序。
- **规划与委派**：内核零内置，`write_todos` 闸门与 `task` 委派都以扩展工具形态补上。
- **MCP**：deferred + `tool_search` 按需激活，`mcp__server__tool` 命名，初始只暴露搜索工具。
- **协议**：手写 LF 分帧 JSONL，Transport 抽象跑 stdio/pipe/unix/tcp，网关做多会话路由与事件广播。
- **综合案例链路**：启动向上加载 AGENTS.md 拼进系统提示 → ResourceLoader 注入技能索引 → 工具经 include/exclude 筛选 → `write_todos` 登记待办、计划闸门放行写操作 → 外部数据先 `tool_search` 激活 MCP 工具再查询 → token 超阈值调 `compactMessages` 压缩 → 事件流追踪 + 快照回归。链路里真正的 Harness 核心行为只有四类：装配、循环、拦截、压缩，其余均为可插拔组成。（第29章 29.2）
