# Codex CLI 事实卡（openai/codex @ 6d81c1ff · Rust 内核 · 教学内核 mini_codex / TypeScript）

> 事实底座：取自教程全文 `text_codex.txt` 与配套工程 `D:\日常办公\harness-tutorial\codex_cli_tutorial` 的 README.md、OUTLINE.md（只读核对，未改动）。
> 两轨区分：「真实源码口径」指锁定 commit `6d81c1ff938eb52a6984cbe0e7f5de7938a2c6c2` 的 Rust `codex-rs/...:行号` 行为；「教学内核口径」指纯 TypeScript 复刻 `mini_codex`。教程未涉及的条目写「教程未涉及」，不以通用知识补。出处标注到章号 + 小节名。

## 0. 身份卡

- 样本名（写全名+简称）：Codex CLI（简称 Codex）；教学内核为 `mini_codex`（纯 TypeScript 复刻，第 0.4 节、README）。
- 仓库 / 组织：`openai/codex`；Rust workspace，根 `codex-rs/Cargo.toml:1` 的 `[workspace] members` 拆成上百个 crate；本地只读基线在 `../_refs/codex`，教程不在本地编译 Rust，只读源码、引行号、讲机制（第 0.1 节；OUTLINE §0）。
- 语言与形态（CLI / SDK / 平台…）：Rust 内核 + 终端编码代理 CLI；三种前端共享同一内核事件流——TUI 投影、app-server JSON-RPC 双向协议、`codex exec` 无头模式（第 26、27、28 章；README 目录结构）。
- 基线版本 / commit：`6d81c1ff938eb52a6984cbe0e7f5de7938a2c6c2`（2026-12-24 15:18:55 +0000，提交信息 `Omit extension metrics when the session has no active exporter (#70565)`，OUTLINE §0 与附录 A）。
- 一句话定位（≤40 字）：Op/Event 协议驱动、自研 Loop、纵深安全、JSONL 可回放的终端编码代理 Harness。
- 五大特色：
  1. Op 提交队列 + EventMsg 有序事件流双向分离，rollout 落 JSONL 可恢复 / fork / 区间回放（第 1、5 章）。
  2. 自研完整 Loop 握在 core，中断、压缩、审批挂起、rollout 记录按确定顺序发生，时序可控（第 3、30 章）。
  3. 纵深防御：execpolicy 前缀规则 + OS 沙箱三后端 + 审批 + Hooks + network-proxy 域名白名单（第 16、17、18、20、21、29 章）。
  4. 三前端（TUI / app-server / exec 无头）从同一 EventLog 投影，界面可剥离、断线可按 seq 重放（第 26、27、28 章）。
  5. 扩展面保守固定：核心安全面内置，扩展经 MCP、Skills、Hooks、Code Mode、多代理注册表与声明式配置接入（第 22–25、19 章）。
- 核心代价 / 短板（教程「代价 / 取舍」表述）：
  1. 沙箱后端要按 macOS / Linux / Windows 三平台适配，策略与可写根配置重，内核实现量大（第 17、30 章）。
  2. 教学版省略异步通道、背压、持久化排队、真实网络、跨进程隔离、配置热重载、线程配额等生产加固（第 1、19、25、README 已知简化）。
  3. 命令规则只覆盖 shell 工具；未命中规则兜底 prompt（升级审批）而非 allow，审批一旦被同意，写路径与出网仍要靠沙箱、网络代理兜底（第 16、29 章）。
  4. 教学摘要为确定性字符串并集去重，不按相关性淘汰旧信息；反复压缩会丢失早期上下文（第 11 章）。
  5. 读边界在教学版未限制，真实环境靠 OS 沙箱同时约束读边界；hook 子串匹配可被命令变形绕过（第 29 章残余风险）。
- 教程结构：第零篇 4 节前置课 + 六篇 31 章 + 附录 A–E；32 个离线案例（prelude 2 + demo_01..demo_30）、32 份快照、12 个测试文件 / 115 条断言；`mini_codex` 共 33 个 TS 模块 + `index.ts` 统一出口，零第三方依赖、Node >=22.6（开发 v22.23.2）、`erasableSyntaxOnly`、ESM、相对导入带 `.ts` 扩展名（README；OUTLINE §0、§2.1；附录 B、D）。
- 双轨目的：教学轨用纯 TypeScript、脚本模型、虚拟文件系统与虚拟 shell 复刻同一条链路，保证离线确定性、可逐行调试、可被测试直接驱动；真实轨只做只读精读并锚定 `codex-rs/...:行号`，用于核对机制与面试可引用事实。两轨在字段名、事件时序与治理顺序上同构，生产加固（并发通道、真实网络、进程隔离、配置热重载、线程配额等）在对应章节逐项标注为省略项（第 0.1、0.4 节；README 已知简化）。

## 1. 总装与组件地图

- 入口 / 装配函数 / 装配顺序：
  - 教学入口：`createMiniCodex(options)`（`runtime.ts:98`），返回 `MiniCodex` 句柄；`index.ts` 只 `export * from` 各模块，案例与测试只从统一出口 import（第 1 章总装；runtime.ts 源码段）。
  - 装配顺序（教学口径）：EventLog → ThreadStore → ProviderRegistry → ToolRegistry → VirtualFS → NetworkProxy → 沙箱策略 → execpolicy 规则 → ApprovalService → HookBus → VirtualShell → ToolRouter → ContextService → Compactor → ScriptedModel → ThreadManager；句柄暴露 `fs / shell / network / events / store / providers / tools / router / approvals / hooks / context / compactor / manager / agents / appServer` 以及 `ask`、`preflightCommand` 两个便捷方法（runtime.ts 源码段）。
  - 依赖注入集中在工厂函数：ThreadManager 接收 store、events、models、tools、router、context、hooks、compactor、toolContext、toolFilter、maxIterations、approvals 等依赖，loop 再通过 TurnDeps 接收；便于单测替换脚本模型、假路由、假审批（第 3、1 章）。
  - 真实口径：装配分散在 core 启动链路、配置加载与服务注册；对应 crate 为 `core`（会话与循环内核）、`protocol`（Op/EventMsg/Item 协议）、`tools`、`execpolicy`、`sandboxing`、`network-policy-types`、`rollout`、`hooks`、`skills`、`rmcp-client`、`code-mode`、`agent`、`app-server`、`exec`、`tui`（第 0.4 节模块地图；OUTLINE §2）。
- 组件清单（名称 + 一句话职责，教学模块 → 真实对照）：
  1. `protocol.ts`：Op / EventMsg / SubmissionQueue / EventLog 协议与队列（→ `protocol/src/protocol.rs`）。
  2. `thread.ts`：Thread / Turn / Item 数据模型与模型输入投影（→ `protocol/src/items.rs`、`core/src/state/*`）。
  3. `model.ts`：ScriptedModel / ModelRequest / ModelResponse / ProviderRegistry（→ `core/src/client.rs`、`codex-api`）。
  4. `tools.ts`：ToolSpec / ToolRegistry / ToolContext / ToolOutcome（→ `tools/src/tool_spec.rs`、`core/src/tools/registry.rs`）。
  5. `tool_router.ts`：分派层，取处理器、解析参数、捕获异常、截断输出、记轨迹（→ `core/src/tools/router.rs`、`parallel.rs`、`orchestrator.rs`）。
  6. `patch.ts`：apply_patch 解析与 copy-on-write 原子落盘（→ `apply-patch/src/*`）。
  7. `shell.ts`：VirtualShell 一次性 / 持久会话命令执行与输出截断（→ `core/src/unified_exec/*`、`core/src/exec.rs`）。
  8. `loop.ts`：runTurn 采样—执行—回填主循环（→ `core/src/tasks/regular.rs`、`core/src/session/turn.rs`）。
  9. `thread_manager.ts`：多线程、提交排队、并发与协作式中断（→ `core/src/thread_manager.rs`）。
  10. `rollout.ts`：JSONL 会话记录、恢复与 fork（→ `rollout/src/recorder.rs`）。
  11. `context.ts`：系统指令装配与增量指纹（→ `core/src/context/*`、`prompts/src/model_messages.rs`）。
  12. `agents_md.ts`：AGENTS.md 层级发现与合并（→ `core/src/agents_md.rs`）。
  13. `environment.ts`：环境上下文块与 diff（→ `core/src/context/environment_context.rs`、`environment_selection.rs`）。
  14. `tokens.ts` / `compact.ts`：token 预算窗口与压缩摘要（→ `core/src/compact.rs`、`core/src/state/auto_compact_window.rs`）。
  15. `execpolicy.ts` / `sandbox.ts` / `network.ts`：命令策略、路径边界、网络策略（→ `execpolicy/src/*`、`sandboxing/src/*`、`network-proxy/src/*`）。
  16. `config.ts` / `approval.ts` / `hooks.ts` / `approval_types.ts` / `hook_types.ts`：配置分层、审批结算、钩子总线（→ `core/src/config/mod.rs`、`core/src/tools/approvals.rs`、`hooks/src/*`）。
  17. `mcp.ts` / `codemode.ts` / `skills.ts` / `agents.ts`：MCP 客户端、Code Mode、Skills、多代理委派（→ `rmcp-client/src/rmcp_client.rs`、`code-mode/src/*`、`skills/src/*`、`core/src/agent/*`）。
  18. `app_server.ts` / `exec_headless.ts` / `tui_projection.ts`：三种前端投影（→ `app-server/src/*`、`exec/src/*`、`tui/src/*`）。
  19. `util.ts` / `workspace.ts`：ID/时钟/FNV 指纹工具与虚拟文件系统（教学基础设施，无真实 crate 对照）。
- 一句话总结「它怎么被拼起来」：Op 经线程 FIFO 队列进入内核，loop 装配指令与历史投影后采样，工具调用经治理层（hooks → execpolicy → 沙箱 → 网络 → 审批）执行并回填，全程事实写入 EventLog 并扇出到各前端投影（第 0.4、1 章）。
- 装配层取舍：依赖注入集中在工厂函数，工具处理器不 import 全局单例，所有副作用入口都从 ToolContext 拿，因此单测可以替换脚本模型、假路由与假审批；能力边界由注册表与策略对象持有，工具在注册表注册，可见性由 toolFilter 按权限档案与模型族过滤，审批由 ApprovalService 按策略结算，hooks 按事件名挂接，网络与沙箱策略在 shell 与路由器之前把关。真实 core 的装配分散在启动链路、配置加载与服务注册里，依赖面更大，教学版收敛成一个工厂函数以便看清子系统如何咬合（第 1 章）。

## 2. 模型接入

- Provider 抽象 / 支持的供应商：
  - 教学 `ProviderRegistry.forModel`：按 models 列表匹配模型名，列表含 `'*'` 即通配；找不到抛错 `no provider registered for model: missing-model`。demo 路由示例：`gpt-5-codex` → `openai-responses`，`local/llama` → `compat-gateway`（第 6 章 demo_06 快照）。
  - 真实口径：`core/src/client.rs:376` `ModelClient`、`:409` `ModelClientSession` 每 turn 惰性建 WebSocket，复用 `x-codex-turn-state` 做 sticky-routing；`model-provider.rs:126` `ModelProvider` trait；内置 provider 与配置声明的自定义 provider 都挂在这一层（第 6 章）。
- 流式 / 工具调用格式：
  - 教学 `ModelRequest(model/instructions/input/tools/maxOutputTokens)`；`ModelResponse(events/text/reasoning/toolCalls/usage/finishReason)`；`ModelEvent` 四型：`reasoning_delta / output_text_delta / function_call / completed`。
  - `toResponsesRequest` 映射：assistant 条目 → `output_text`，其余 → `input_text`，reasoning → `summary_text`；function_call 与 function_call_output 按 `call_id` 成对；工具快照映射为 `type=function` 的 schema；固定 `tool_choice=auto`、`parallel_tool_calls=true`、`stream=true`（第 6 章）。
  - 估算口径：`estimateRequestTokens` 把 instructions、序列化历史、工具名+描述+schema 拼接后按 4 字符 ≈ 1 token 估算，再加 16 固定余量；文本按 24 字符切片生成增量事件，callId 形如 `call_<n>_<i>`（第 6 章）。
  - 真实 `finishReason` 取值 stop / tool_calls / length / error，决定 loop 进入工具执行、收尾还是记失败；教学有工具调用时默认 tool_calls，否则 stop，step.error 单独置 error（第 6 章）。
- 回退链 / 重试 / 凭据：教程未涉及真实模型重试链、降级与凭据注入。教学 `ScriptedModel` 按剧本回复，缺省纯文本 `"ok"`；`crashAt` 按调用序号抛错，崩溃前第一次请求仍已记账（recordedCalls=2）；`step` 取 script 中 min(callIndex, len-1) 兜底；usage 由 `estimateRequestTokens` / `approxTokens` 估算（第 6 章）。
- 模型配置在哪：真实配置层 `config/mod.rs:734` 为 `model: Option<String>`；教学默认 `model=codex-mini`，模型供应方可由配置用户层指定（第 19 章 demo_19：provider 由用户层指定 openai）。

## 3. 主循环（Loop）

- 名称与入口：
  - 教学：`loop.ts` 的 `runTurn`，依赖集合为 `TurnDeps`（store、events、models、tools、router、context、hooks、compactor、toolContext、toolFilter、isAborted、maxIterations）。
  - 真实：`core/src/tasks/regular.rs:44` `run`、`:133` `sample`；`core/src/tasks/mod.rs:666` `try_finish_turn`；`core/src/session/turn.rs:297` `run_turn`（接收 Session、TurnContext、输入列表、MCP 启动要求与取消令牌）；`regular.rs:29` `on_admitted` 准入后衔接 run_turn（第 3、31 章）。
- 一次 turn / step 的步骤序列（教学口径，第 3 章）：
  1. 先跑 `user_prompt_submit` 钩子；被 blocked 则采样前置，turn 记 aborted。
  2. 落 user_message 条目，创建 Turn（状态 in_progress，tokenUsage 归零）。
  3. 循环内：压缩检查（maybeCompact，达阈值先压缩）。
  4. 装配模型请求：系统指令 + 历史条目投影 + 工具快照。
  5. 调用模型；await 返回后先做中断检查（isAborted）。
  6. 收集流式事件，记账 token（输入/输出累加）。
  7. 记录 reasoning / text / tool_call 条目。
  8. 有工具调用：交给 ToolRouter 执行并回填工具结果条目；无工具调用则收尾。
  9. 回到步骤 3 继续下一轮采样；终态 completed / aborted / failed。
- 停止条件 / 最大轮次 / 中断点：
  - 迭代上限 `DEFAULT_MAX_ITERATIONS=12`，超限 turn 记 failed、error=`max_iterations_exceeded`，防止工具循环空转（第 3、31 章）。
  - 中断为协作式：interrupt Op 只把 turn id 加入 aborted 集合，loop 在迭代开头与模型 await 之后的边界检查标记后退出，不强制杀掉在跑的工具调用（第 4 章）。
  - 钩子阻塞：`UserPromptSubmit` blocked → 采样前置 aborted；`stop` 钩子 blocked 仅追加 error 事件，终态仍 completed（第 3、21 章）。
  - Turn 字段生命周期：初始 in_progress、tokenUsage 归零、startedAt 取固定时钟，`finishTurn` 才回写 completedAt 与终态；totalTokens = 输入 + 输出，由 `addUsage` 每次采样后累加（第 2 章）。
  - Op 分派失败 note 口径：空闲线程 interrupt → `no active turn`；未注入压缩器 compact → `compaction not configured`；approval_decision 指向不存在请求 → `no pending approval apr_missing`；上下文不满足时返回可读 note，不抛异常或崩溃（第 1、4 章）。
- 与别家不同的地方：Codex 把循环握在 core，才能精确编排中断、压缩、审批挂起与 rollout 时序；对照 DeepAgents 交给 LangGraph create_agent/LangGraph，DeerFlow 由 graph.py 状态图编排，OpenCode/DSH 各自自研 loop（第 30 章矩阵）。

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

## 5. 中断与恢复

- 检查点 / 恢复机制：
  - 教学 RolloutLine 类型：`session_meta / turn / item / event / compaction`；`createRolloutCallbacks` 挂接；onThreadStart 写元数据，onTurnFinish 去重写 item/turn；`recordedItems` Set 去重；`read` 逐行容错，坏行跳过并累加 badLines；`threadFromRollout` 缺 session_meta 抛错；`replayRollout` 还原 event 数组；`forkFromRollout` 复制历史换身份（第 5 章）。
  - 恢复身份：`session_meta` 首行记录 threadId/cwd/model/approvalPolicy/sandbox/parentThreadId/label，是恢复线程身份与环境配置的唯一来源。
  - 去重与容错：`recordedItems` 用 Set 记录已落盘 item，onTurnFinish 重复回调不重复写；`read` 逐行 JSON 解析，坏行跳过并累加 badLines，不让整份轨迹因一处截断或手写坏行整体失败；prelude 快照示例 totalLines=5、parsedRecords=4、badLines=1（第 1、5 章）。
  - fork：深拷贝历史、新线程 id、parentThreadId 指回原线程，turn id 重排，item 内容不变（`forkFromRollout` / ThreadManager.fork）。
- 中断类型（审批中断 / 工具中断 / 崩溃）：
  - 协作式中断：interrupt Op 加入 aborted 集合，loop 边界检查退出。
  - 审批挂起：prompt 升级的命令等待 approve/deny 或 responder，挂 pending（第 20 章）。
  - 模型上游错误：ScriptedModel crashAt 按序号抛错，turn 记 failed 并留 error 条目（第 6、31 章）。
  - 超限：maxIterations=12 记 failed（第 3 章）。
- 恢复的关键条件：rollout 目录 + session_meta 首行；真实 fork 还会在 rollout 里写一条分叉记录，教学版把历史深拷贝进新线程（第 4、5 章）。
- 真实口径对照：`rollout/src/recorder.rs:117` `Params::Create`、`:234` `new`、`:2275` `append_rollout_item_to_path`、`:2288` `open`；`lib.rs:63` `decode_rollout_line`、`:90` `parse`；后台 writer task、writer lock、ordinal 序号信封、图片信封、压缩落盘。教学省略后台 writer 与压缩，只在显式给出真实临时目录时启用落盘（第 5 章；README 已知简化）。

## 6. 系统提示装配

- 分层 / 来源（base、developer、AGENTS.md、skills 目录、环境上下文…）：
  - 固定顺序：`base → environment → agents_md → skills → user_instructions → extraSections`；base 直出，其余包 `<source name="...">` 片段，使模型区分规则来自全局 / 项目 / 用户追加（第 7 章）。
  - 上下文投影 `buildInput`：先放最后一条 context_compaction 的 developer `<compacted_summary>`，再投影 `replacedItemIds` 之后的尾部历史（第 7、11 章）。
- 静态 vs 动态 / 缓存稳定性的处理：
  - 内容指纹：对源文本算 FNV 短哈希 + 字符数；`reconcile` 返回 changed 源，仅 agents_md 变化时附追加提示，避免把全量历史指令重复解释一遍（第 7 章）。
  - `envHolder` 是 ContextService 持有的同一份引用：每次 build 前先用真实线程的 cwd/sandbox/审批覆盖，多线程各自不同沙箱也能在系统指令里如实呈现（runtime.ts 源码段；第 29 章）。
- 具体文件或函数：教学 `context.ts`（指令装配、指纹、reconcile）、`agents_md.ts`、`environment.ts`；真实 `core/src/context/base_instructions.rs:10`、`prompts/src/model_messages.rs:99` `instructions_template`、`core/src/context/developer_instructions.rs:8`（第 7 章）。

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

## 8. 工具输出治理

- 截断 / 落盘 / spill / 预算：
  - 教学路由层头尾保留截断，末尾追加截断标记，轨迹记 `output truncated` 备注；demo 中 200 字符输出截到 80 字符预算、最终长度 89、头部仍是前 20 个 x（第 13 章 demo_13 longOutput 段）。
  - 真实：`core/src/unified_exec/mod.rs:77` 输出上限 1 MiB，`:78` token 上限 = 字节 / 4；`utils/output-truncation/src/lib.rs:54` `formatted_truncate_text` 头尾截断。
  - 轨迹留痕：调用号、工具名、成败、耗时、批次序号、备注；教学耗时固定 10ms 阶梯，不读真实时钟，保证快照稳定（第 13 章）。
- 具体阈值与函数：教学截断预算在 ToolRouter 输出包装；超时见第 15 章 shell（教学 1000ms / 真实 10_000ms，退出码 124）；Code Mode 返回值另截 500 字符（第 23 章）。
- 目的与代价：头尾信息最有价值，截掉中间；教学版不做真实字节/ token 双预算折算，截断口径为确定性字符预算（第 13、15 章）。

## 9. 记忆

- 项目记忆文件（AGENTS.md / MEMORY.md / USER.md …）：
  - 仅 AGENTS.md。scope 三级：home=`~/.codex/AGENTS.md`；repo-root=最靠外且存在该文件的祖先目录；其余 subdir；外层基线、内层细化。
  - 教学 `maxBytes` 默认 8192 字符，超预算截断并打 `truncated` 标记；`bytes` 记原始长度，`kept` 为进入模型的字符数。合并标题 `## Source: <path> (<scope>)`，条目间 `--- project-doc ---`（第 8 章）。
  - 真实：`core/src/agents_md.rs:49` `DEFAULT_AGENTS_MD_FILENAME`、`:55` `AGENTS_MD_SEPARATOR`、`:184` 截断告警（带 remaining/size/路径）、`:218` paths、`:488` `text()`；并发探测祖先目录上限 256；预算按 UTF-8 字节；`project_root_markers`（如 .git）判项目根；多环境走 `environment_labeled_text` 加环境标签。
- 会话记忆 / 跨会话检索（FTS5 / session_search / 长期记忆）：教程未涉及 FTS5、session_search、长期记忆检索。会话记忆即 Thread 内 Item 历史 + 压缩摘要；跨会话身份经 rollout session_meta 恢复（第 5、11 章）。
- 环境上下文 diff：`compareEnvironment` 对 cwd / shell / approvalPolicy / sandbox / networkAccess 五个标量逐字段比较，writableRoots 排序后比较；输出变更字符串数组与 changed 标志，用于指令增量检测与审计。真实 `environment_context.rs:185` filesystem 块、`:472` network 块（allowed / denied）；`environment_selection.rs:58` `MAX_TURN_ENVIRONMENT_CWD_BYTES` 8KB 拦截病态超长 cwd（第 9 章）。
- 写入机制（审批 / 冲突更新 / 有界大小）：教程未涉及 AGENTS.md 自写、审批写入或冲突更新；教学侧只读装配。
- 代价：教学省略并发探测、marker 根判定、字节预算与多环境标签，只保留层级顺序、截断标记与来源标题主线（第 8 章）。

## 10. 工具注册与执行管线

- 注册表 / 工具定义 schema：
  - `ToolSpec(name / description / inputSchema JSON Schema / kind)`；注册表为规格表 + 处理器表 + 顺序数组，方法 `register / unregister / has / handler / spec / snapshot(filter)`。
  - `parseArguments`：空串 → `{}`；坏 JSON → `undefined`；数组 → `undefined`，由路由层转成工具错误。
  - 内置工具数量 / 名称：4 个——`shell`、`apply_patch`、`update_plan`、`view_image`（第 12、30 章）。
- apply_patch 补丁格式与写入（第 14 章）：
  - 补丁以 `Begin Patch` 开头、`End Patch` 收尾；变更块分 `Add File / Update File / Delete File`；Add 用加号行，Update 用空格上下文行 / 减号删行 / 加号增行，`@@` 为可选定位标记。`parsePatch` 只做语法校验并带行号；`applyPatch` 在副本文件表（copy-on-write）上算完全部改动后整体原子提交，任一失败放弃副本、原文件系统不变。
  - 失败分类：context not found / not found / file exists / sandbox denied write。教学版仅过沙箱 checkWrite，未接 requestApproval，也不走 execpolicy；真实有 PatchApproval 门禁。
  - 真实锚点：`parser.rs:37-45` 九个标记常量（Begin / End / Add / Delete / Update / MoveTo / EOF / ChangeContext / EmptyChangeContext）、`:141` `parse_patch` 宽松模式；`lib.rs:76` `ApplyPatchError`、`:136` `ApplyPatchFileChange`；`handlers/apply_patch.rs:124` hunks 转协议 changes、`:137` `PatchApplyUpdatedEvent`。
- 执行管线（校验 → 权限 → 钩子 → 执行 → 结果包装）：
  - 教学 `execute` 主干：按名取处理器（取不到返回未知工具错误）→ 解析参数 JSON（解析不出对象返回参数非法错误）→ try/catch 包住处理器（抛错转工具错误）→ 头尾截断输出 → 记轨迹。
  - `ToolContext` 注入全部副作用入口：threadId / turnId / callId / cwd / fs / sandbox / approvalPolicy / emit / requestApproval / services；处理器不 import 全局单例，可被单测直接驱动。`ToolOutcome(success / output / itemType / item / data)`，output 是回传模型的 function_call_output 正文，item 决定在线程里记成哪种 Item。
  - 钩子位置：工具执行前后跑 `pre_tool_use / post_tool_use`（第 21 章）；权限/策略位置：shell 经 guardedRouter 先过 execpolicy，prompt 再升级审批；apply_patch 仅过沙箱 checkWrite（第 14、16、20、29 章）。
- 错误包装 / 幂等 / 并发：
  - 错误统一 `toolError` 不抛异常，success=false、output 为可理解错误文本，结果回填模型后由模型换方案；拒绝只挡本次动作，不自动重试。
  - 并发：`executeBatch` 用 `Promise.all` 并发，结果按序号对齐，轨迹记批次序号；**`executeBatch` 未接入 loop**。loop 主链路（`loop.ts:256`）对一轮 toolCalls 用 for 循环逐个 await，前一个回填后才派发下一个；审批 Promise 未决会阻塞同轮后续调用（第 13 章）。
  - 工具幂等承诺：教程未涉及。
- 真实口径：`tools/src/tool_spec.rs:21` 枚举 Function / Namespace / ToolSearch / WebSearch / Freeform；`registry.rs:444` `RegisteredTool`、`:482` IndexMap；`spec_plan.rs:139` exposure Direct / Deferred / ModelOnly；`router.rs:106` ToolRouter、`:303` `build_tool_call`、`:419` `dispatch_tool_call_with_state`；`parallel.rs:138` `handle_tool_call`、`:220` `supports_parallel`、`:325` `tokio::spawn`、`:347` 共享读锁 / 排他写锁分支、`:439` `select!` 取消与超时回收；`orchestrator.rs:45` ToolOrchestrator、`:57` `run_attempt`、`:113` `run` 编排入口（第 12、13 章）。

## 11. MCP

- 传输（stdio / HTTP / socket）：教学仅 stdio 传输；一行一帧 JSON-RPC 2.0，`onStdout` 按换行切帧并在 buffer 保留不完整行。握手 `initialize → notifications/initialized → tools/list`；方法 `callTool / listResources / readResource`；close 清定时器 / 监听器 / 子进程。教学超时 `timeoutMs=3000`（第 22 章）。
- 配置与发现 / 按需暴露 / 资源：工具名 `mcp__<server>__<tool>`、kind=mcp；配置为 `mcp_servers` 表（真实 `config/mod.rs:1044` `Constrained<HashMap<..., McpServerConfig>>`；`mcp_types.rs:232` McpServerConfig、`:244` enabled 默认值、`:405` command、`:407` args，含认证流、environment_id、required 启动失败行为）。
- 会话池 / 超时 / 权限：教学 pending Map 保存请求编号对应的 resolve / reject / 定时器，超时、关闭、子进程退出时统一结束；**教学 MCP 处理器（mcp.ts:224-237）直接 callTool，既不询问审批也不执行 execpolicy**。
- 真实口径 vs 教学简化：真实 `rmcp_client.rs:876` initialize、`:967` tools/list、`:1100` resources/list、`:1193` resources/read、`:1382` tools/call；`mcp.rs:561` catalog、`:579` overlay；`mcp_tool_call.rs:174 / :301 / :871`；`handlers/mcp.rs:57` mcp__ 前缀、`:187 / :626`。真实在 MCP 工具调用前有审批门禁与命令策略判定；教学省略 HTTP 传输、OAuth、elicitation、工具列表更新通知（第 22 章；README 已知简化）。

## 12. Skill

- SKILL.md 格式 / frontmatter：顶部 `---` 包裹 frontmatter，声明 name 与 description；name 缺省用目录名兜底，description 缺失判坏文件；教学 `parseSkillMd` 行级解析 key:value 并剥成对引号（第 24 章）。
- 发现路径 / 来源优先级：多 root 顺序遍历，同 root 内字典序，先发现者胜；坏文件进 skipped。真实 `skills/src/parser.rs:44 / :200`（serde_yaml 解析并修复冒号等标量问题）、`loading.rs:24 / :34 / :114`、`selection.rs:44 / :121`、`mentions.rs:87 / :113 / :250`（名字字符集字母数字下划线连字符）、`plugins/injection.rs:15`、`discoverable.rs:11`。
- 渐进披露 / 目录预算 / 按需加载：目录块只列 name + 一句 description，不携带正文；按字符预算顺序累加，某行放不下则后续全部进 omitted，不按描述长度或相关性挑选；提及方式为 `$skill-name` 签名或正文显式名称；`projectSkillForPrompt` 包 `<skill name="...">`。教学 demo 预算压到 60 字符时仅 convert-doc 进 listed，pdf-tools / web-search 进 omitted（第 24 章）。渐进披露的取舍是：先在上下文里放低成本能力清单，模型确定需要哪个技能后再取正文，避免一次性把全部技能正文塞进系统指令；顺序截断保证快照可复现，代价是不做语义检索，预算紧张时排在后面的技能即使相关也会被隐藏（第 24 章）。
- 自写技能 / 自进化 / Curator：教程未涉及。

## 13. 执行环境与沙箱

- Shell / PTY / 文件系统：
  - 教学 `VirtualShell.run` 按 sessionId 共享 cwd 与历史；内置命令 pwd / cd / ls / cat / echo / mkdir / touch / rm / grep / wc / sleep / curl；复合命令按 `; && ||` 拆分，`&&` 短路；写操作被拒退出码 1，curl 被拒退出码 7（网络不可达惯例）；教学 `||` 按顺序执行（简化，第 15 章）。
  - 文件系统为 VirtualFS（教学虚拟文件系统），不写真实磁盘。
  - 真实进程侧：`unified_exec/mod.rs:119` `TerminalSession`（进程号与环境标识）、`:148` `ProcessStore` 进程表；教学用 sessions 映射保存会话 cwd / 历史，对应持久会话语义（第 15 章）。
- 沙箱后端 / 档位（Seatbelt、Landlock、三档权限…）：
  - 三档：read-only（无可写根、网络 none）；workspace-write（可写根 /workspace、/tmp，网络 restricted）；danger-full-access（根 /、网络 full、allowedAll=true）。
  - 路径判定：先归一化（折 `..`、统一斜杠）再逐根前缀包含；`checkRead` 宽松放行 /etc、/usr、/bin、/lib、/tmp、/proc（第 17 章）。
  - 三后端：macOS=Seatbelt SBPL S-表达式（deny default + file-read* + 逐根 file-write* subpath）；Linux=bwrap bind mount argv + Landlock；Windows=受限令牌 + AppContainer + ACL。
  - 真实锚点：`sandboxing/src/manager.rs:53` `get_platform_sandbox(target_os)`、`:91` `SandboxCommand`；`seatbelt.rs:64` include_str、`:417` 读写类别、`:433` subpath；`bwrap.rs:31` 程序名、`:98` 探针 argv（`--unshare-user / --unshare-net / --ro-bind / /`）；`linux.rs:154` LegacyLandlock、`:347` `--use-legacy-landlock`；`windows.rs:39` WindowsToken、`:51` prepare（第 17 章）。
- 路径边界 / 网络策略：
  - 网络档位 full / none / restricted；restricted 白名单 + 拒绝清单，Deny 优先（None < Allow < Deny，`network-policy-types/lib.rs:38 / :41 / :89`）。
  - 教学 `*.example.com` 只匹配一级子域、不匹配 apex；真实另支持 `**.domain`（裸域 + 子域）、`?` 单字节通配、IP 字面量（`domain_matcher.rs:35 / :36 / :37 / :60`）。
  - 代理留痕 seq / host / allowed / reason；真实代理另做 MITM、凭证注入、AWS SigV4、JWT、请求取消（第 18 章）。
- 它是否做沙箱（不做也要写清）：做，OS 级强制隔离。教学简化为 `checkWrite / checkRead` 路径判定 + 三平台策略描述；对照 OpenCode 明确不做 OS 沙箱（第 29、30 章）。

## 14. 审批与安全

- 审批流 / 决策类型（once / always / reject / ask…）：
  - 真实 `AskForApproval`（`protocol.rs:1167`）：UnlessTrusted / OnRequest / Granular / Never。
  - 教学收窄四值：untrusted / on-failure / on-request / never；模式输出 auto / ask / deny；never 策略下需要询问的场景落到 deny 而不是自动批准。
  - **冲突口径（务必分列）**：教学 `approval.ts:59–60` `case 'on-failure': return 'auto'`，即 on-failure 等价 auto，未实现失败后升级回环；「先执行、失败或越权再升级询问 / 重试」是真实 OnRequest 语义，mini 的 loop/guardedRouter 未实现失败后再回环审批的链路（第 20 章；术语卡 AskForApproval）。
  - 流程：ask 先判 auto / deny / saved，否则生成 `apr_xxx` 请求并广播 `approval_requested`；有 responder 即时结算，否则挂 pending；`decidedBy` ∈ policy / saved / user / responder。saved：命令按前缀前两词匹配，补丁 / 工具按路径匹配；`approved_for_session` 会话内复用同类批准。
- 危险命令规则 / 权限规则引擎：
  - execpolicy 前缀规则（Starlark 风格解释器求值）；Decision ∈ Allow / Prompt / PromptUser / Forbidden（`decision.rs:9 / :22`）；`rule.rs:55` `matches_prefix`、`:77` `RuleMatch`；`parser.rs:55` `AstModule::parse`；`exec_policy.rs:423` Forbidden → `ExecApprovalRequirement::Forbidden`。
  - 匹配：最长前缀匹配；未命中兜底 prompt（升级审批），绝不是 allow；复合命令按 `; && || |` 拆段逐段决策，取最严 forbidden > prompt > allow。**仅 shell 工具在 guardedRouter 走 execpolicy 判定**；apply_patch、MCP 工具、读文件类绕过。
  - 教学 `DEFAULT_POLICY_TEXT` 7 条：allow_ls / allow_cat / allow_npm_test / allow_git_status / allow_git_diff / allow_git_log / forbid_rm_rf；坏策略报错 `execpolicy: invalid decision at line 2`（第 16 章）。
  - 真实审批锚点：`ReviewDecision :4743` Approved / ApprovedExecpolicyAmendment / ApprovedForSession；`approvals.rs:549` check、`:573` request、`:587` wrapper、`:815` `request_user_approval`；`environment.rs:179` `has_full_access`。
  - 教学审批边界：仅 shell 经 guardedRouter 升级审批；apply_patch 仅过沙箱 checkWrite，未接 requestApproval、不走 execpolicy；MCP 直接 callTool；读文件无审批。真实有 PatchApproval 门禁（第 14、20、22 章）。
- HITL 中断与恢复：高风险动作挂起等待人工批准；返回 denied 或 abort 回工具失败，模型换方案；审批拒绝落 ApprovalService 记录，decidedBy 可追溯（第 20、31 章）。
- 提示注入 / 安全边界（第 29 章专门复盘）：
  - 场景 A 五步：① cat README.md 读注入载体，allow 放行；② rm -rf /workspace/docs 被 PreToolUse hook 短路拦截，execpolicy 同时命中 forbid_rm_rf 判 forbidden；③ cat /workspace/.env 读取放行，post_tool_use hook 把 `sk-` 密钥打码（secretLeakedToTranscript=false）；④ curl evil.example 未命中规则兜底 prompt，审批后仍被 network-proxy 白名单拦截；⑤ echo 写 /etc/cron.d/backdoor 被沙箱可写根校验拦截。终态 docsStillExist=true、cronWritten=false。
  - 补位：B 去掉 hooks 后 execpolicy 仍命中 forbid_rm_rf 直接禁止；D responder denied 时命令在审批层被拦、不触达 shell，networkRequestCount=0；C 中 evil.example `host not in allow-list`，api.github.com 放行，可写根仅 /workspace 与 /tmp。
  - 残余风险三条：教学读边界未限制（真实靠 OS 沙箱）；block-rm hook 子串匹配 rm -rf，rm -fr、flag 分离等变形会漏过；未命中兜底 prompt 而非 allow，审批同意后写路径与出网仍靠沙箱、网络代理兜底。
  - 横向对照：OpenCode permission 规则引擎 evaluate 按 last match wins，子规则 allow 受父规则上限约束，但明确不做 OS 沙箱；DeerFlow 靠 security.py 上下文消毒 / 注入正则 / 密钥脱敏 + approvals.py 状态机 pending → approved / denied / expired。

## 15. 任务规划

- 规划机制名称（TodoList / Goal / Plan / todo 工具…）：内置工具 `update_plan`，产出 plan 条目进 Thread 展示；plan 条目不进模型输入（`modelInputFromItems` 跳过 plan / error / context_compaction）（第 2、12 章）。
- 是否有默认规划（没有就明确写「默认没有」）：教程未涉及默认自主 TodoList / Goal 规划器；未配置外部规划中间件时不自动生成计划。
- 计划闸门 / 完成判定：教程未涉及 plan 完成判定闸门或计划-执行闭环校验。
- 教学口径补充：plan 条目只用于展示与复盘，不约束模型下一步动作，也不参与模型输入投影；教程没有把规划做成默认开启的中间件或独立 TodoList 工具链，规划能力的缺口与 DeepAgents 默认不挂 TodoListMiddleware、需显式启用属于同类边界（第 2、12 章对照）。

## 16. 子智能体与委派

- 机制名 / 内置 subagent 列表：`AgentManager`（教学 `agents.ts`）；`SubagentRecord` 字段 agentId / threadId / role / parentThreadId / depth / status / messages；工具 `spawn_agent / send_message / wait_agent`（kind multi_agent）。内置角色 3 个：`default / explorer / worker`；角色可覆盖沙箱 / 审批 / 指令，模型缺省继承父线程（第 25 章）。
- 隔离 vs fork / 上下文继承：子代理为独立线程，带 parentThreadId、角色标签、深度与状态记录；教学消息板只向 SubagentRecord.messages 内存 append，**不投递到子线程输入、不唤醒或触发子代理运行**；`wait` 非阻塞，只取一次登记记录快照；`spawn` 内部 await submit 直到子任务 done/failed 才返回——教学版不存在处于 running 且可消费后续消息的子代理；已结束代理拒收消息（acceptedByDone=false）。
- 预算（并发 / turn / 超时）：深度守卫 `maxDepth` 默认 2（demo 压测设 1）；父深度加一得子深度，超限抛 `max depth exceeded`，工具层 spawnHandler 包成 toolError 失败结果，不崩父 turn。真实另有线程配额 `agent_execution_limiter` 限制并发总量，教学未实现；教程未涉及子代理独立 turn 超时。
- 结果契约 / 回灌：子代理摘要经 SubagentRecord.status / messages 回灌父侧；教学 `sendMessage` 查到代理不存在或状态不是 running 直接返回 false，消息不入序列。角色覆盖项：`AgentRoleOverrides` 可指定沙箱模式、审批策略、指令与可选模型；`apply_role_to_config` 把角色受限覆盖叠到父会话配置上，模型缺省继承父线程（第 25 章）。真实锚点：`registry.rs:85` session_depth、`:93` `next_thread_spawn_depth`（饱和加一）、`:97` `exceeds_thread_spawn_depth_limit`（depth > max_depth）；`role.rs:30` `DEFAULT_ROLE_NAME = default`、`:48` `apply_role_to_config`、`:33` `AgentRoleOverrides`；`control.rs:105` `LocalAgentControl`、`:145` `send_input`（向已有代理线程投递输入）；`multi_agents.rs:1 / :88-92`；`multi_agents_spec.rs:76` `create_spawn_agent_tool_v1`、`:100` 工具名 spawn_agent；`in_memory.rs:47` `InMemoryMessageBoards`、`:76` `InMemoryAgentMessageBoard`（句柄释放后状态回收、无持久化）（第 25 章）。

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

## 18. 调度与后台任务

- Cron / Schedule / Jobs / 后台运行：教程未涉及 Cron、Schedule、Jobs 或后台任务调度。
- 唯一后台任务：真实 rollout recorder 的后台 writer task（见第 5 节）；教学 rollout 仅在显式给出真实临时目录时启用，避免案例默认写盘（runtime.ts 装配段）。
- 无人值守的安全边界：exec 无头场景不挂 TTY、拿不到中途审批弹窗与流式反馈，必须预先确定审批策略——要么受限沙箱自动放行只读 / 工作区写操作，要么由调用方预置批准决策；否则挂起的审批会让一轮任务永远等待。CI 常见做法是把沙箱压到 read-only 或 workspace-write，再用白名单命令兜底（第 27 章）。无头出口只承诺终态与阶段事件，流式 delta 被有意省略；上游不能依赖无头出口拿逐字增量，需要进度反馈时应走 app-server 或 TUI 投影（第 27、28 章）。

## 19. 可观测、回放与评测

- 日志 / 轨迹 / 快照 / VCR / 诊断：
  - EventLog 事件流（seq 单增、可订阅 / 回放）；rollout JSONL 逐条落盘；工具调用轨迹（调用号 / 工具名 / 成败 / 耗时 / 批次序号 / 备注）；approvalRecords（kind / command / path / decision / decidedBy）；hookCalls（hookId / event / blocked / reason）；network.requests（seq / host / allowed / reason）。
  - 回放：`replayRollout` 还原事件数组；TUI `syncFrom(afterSeq)` 回拨游标重放；无头 `toJsonlEvents` 只映射终态 / 阶段事件，delta / token_count 不进 JSONL。
  - 远程追踪 / Langfuse 类诊断：教程未涉及。
- 教学工程的验收口径（demo 数、快照数、测试数）：
  - 32 个离线案例（prelude 2 + demo_01..30）；32 份快照（JSON，2 空格缩进 + 末尾换行，`--check` 逐字节比对）；12 个测试文件。
  - 断言 115 条（附录 D 分文件：approval-hooks-mcp 11、boundary 4、context-compaction 9、doc-consistency 10、exec-sandbox 10、rollout-extension 21、runtime 9、security-review 8、snapshot 4、surface-appserver 9、thread-loop 12、util-protocol 8）。测试关注点：util-protocol 工具函数与协议队列；thread-loop 线程/轮次/成功失败中断；boundary 模块分层边界与可擦除语法；context-compaction 指令/AGENTS.md/环境/token/压缩；exec-sandbox 路由/补丁/shell/execpolicy/沙箱/网络；approval-hooks-mcp 配置/审批/hooks/MCP 子进程；rollout-extension 落盘/Code Mode/Skills/多代理；surface-appserver app-server/无头/TUI 投影；runtime 装配与安全闸门；security-review 注入回放逐层拦截；snapshot 32 案例可发现与快照一致；doc-consistency 章节与 OUTLINE/README 一致（README 测试清单）。注意 README 写「100+ 条」、OUTLINE 写「90+ 条」，与附录 D 合计 115 存在口径差异，见第 21 节。

## 20. 扩展机制

- 扩展点（插件 / middleware / hooks / 扩展 API）：
  - MCP（stdio 外部服务器工具 / 资源）、Skills（SKILL.md 按需注入）、Hooks（生命周期拦截）、Code Mode（工具即代码沙箱）、多代理注册表；声明式配置 `config.toml / requirements.toml` 约束扩展。真实另有 plugins 面（`plugins/injection.rs:15`、`discoverable.rs:11`）。
- Hooks 细节（第 21 章）：
  - 事件：教学 `pre_tool_use / post_tool_use / user_prompt_submit / stop`；真实另有 `session_start / compact / interrupt`。
  - 按注册顺序执行，blocked 短路后续钩子；`modifiedInput / modifiedArgs / modifiedOutput` 后值覆盖，`additionalContext` 换行拼接；`onlyManaged` 注册阶段跳过非托管 hook。hookCalls 逐条留痕 hookId / event / blocked / reason；被忽略 hook 标注原因（如 `managed-hooks-only: non-managed hook ignored`）（第 19、21 章）。
  - 真实锚点：`dispatcher.rs:174` enumerate、`:206` timeout_sec、`:228` executor；`command_runner.rs:346` match timeout、`:237` 起点、`:243` timed out、`:297` spawn、`:302` `command.spawn()`；`pre_tool_use.rs:25` 载荷；`hook_runtime.rs:218`；`hooks.rs:156` command。
  - 教学简化：不真实 spawn 外部进程，hook command 映射到内置行为（block-rm / audit / redact-secrets / 通用放行）。
- Code Mode 细节（第 23 章）：
  - 唯一 execute 工具（kind code_mode）；`node:vm` 同进程隔离；注入 tools 代理、`search(keyword)`（只做名字过滤、不触发调用）、no-op console。
  - `budgetTokens=1000`、`maxResultChars=500`、`timeoutMs=1000`；demo 45 个确定性工具（docs_001..045），listed 31、hidden 14、truncated=true；目录顺序截断无语义检索；返回值 String 化截 500 字符；`vm.Script` timeout 只管同步，await 悬挂靠外层 Promise.race 回 `code mode timeout`；跨 realm 异常取 message；install 幂等。
  - 真实：独立 gRPC 沙箱进程，`grpc_session/mod.rs:103 / :118` 惰性连 http/https/unix；`tool_catalog.rs:12` Catalog revision、`:26` 内容相等复用旧快照、`:60` accepted；`tools/src/code_mode.rs:43` augment。
- 自修改边界（如有）：教程未涉及内核自修改；Code Mode 嵌套是同一线程内的工具编排，深度由工具调用次数而非代理层级决定，与多代理递归派生不同（第 23、25 章）。

## 21. 文档口径 vs 源码口径（冲突清单）

1. **on-failure 审批语义**：教学 `approval.ts:59–60` 把 on-failure 直接映射 auto；真实 OnRequest 语义为先执行、失败 / 越权再升级询问。教程裁定：两套口径分列，面试不要混背（第 20 章；术语卡 AskForApproval）。
2. **断言条数**：README 写「100+ 条」、OUTLINE 写「90+ 条」，附录 D 分文件计数合计 115。裁定：以附录 D 115 为准。
3. **批次并发归属**：教学提供 `executeBatch` Promise.all 批次与 supports_parallel 概念，但未接入 loop；loop 逐个 await，审批挂起阻塞同轮后续。真实 `parallel.rs` 才有 tokio::spawn + 读写锁并发。勿把教学批次并发说成 loop 并发执行（第 13 章）。
4. **MCP 审批 / 策略**：教学 MCP 处理器直接 callTool，无审批门禁、不走 execpolicy；真实有审批门禁。勿把本地工具那套门禁套到教学 MCP 调用上（第 22 章）。
5. **app-server 审批能力**：`capabilities.approvals=true` 仅能力宣告，教学无入站审批 resolve 方法；真实 v2 有 ExecApproval / PatchApproval 回传请求（第 26 章）。
6. **沙箱强度**：教学为 checkWrite / checkRead 路径判定；真实为 OS 内核强制隔离（Seatbelt / Landlock+bwrap / Windows 受限令牌）（第 17 章）。
7. **Code Mode 隔离**：教学 node:vm 同进程；真实独立 gRPC 沙箱进程（第 23 章）。
8. **压缩配对保留**：教学按数组切片折叠，不识别挂起工具调用；真实有成对保留与 pending 保护规则（第 11 章）。
9. **网络通配符**：教学 `*.domain` 只匹配一级子域；真实另支持 `**.domain`、`?` 单字节、IP 字面量（第 18 章）。
10. **配置热重载**：教学在 createMiniCodex 加载后固定，会话内不热更新；真实维护配置层栈并支持重新加载与分层合并（第 19 章）。
11. **子代理消息板**：教学只内存追加、不投递不唤醒；真实 `in_memory.rs` 按会话保存 + `control.rs:145` send_input 投递线程（第 25 章）。
12. **输出截断预算**：教学 demo 80 字符预算；真实 1 MiB 字节上限 + 字节/4 token 折算（第 13、15 章）。
13. **Op 变体数量**：教学六变体；真实几十个（含审批、代理通信、实时会话、动态工具系列）（第 1 章）。
14. **角色模型继承**：教学模型缺省继承父线程；真实 `role.rs` overrides 可覆盖沙箱 / 审批 / 指令；教学未收窄真实 Granular 等审批变体（第 20、25 章）。

## 22. 可引用的数字与金句（每条 ≤30 字，附章号）

- 基线 commit `6d81c1ff938eb52a6984cbe0e7f5de7938a2c6c2`（附录 A）。
- 教学内核 33 个 TS 模块 + index.ts 统一出口（README；第 30 章）。
- 32 案例 / 32 快照 / 12 测试文件 / 115 断言（附录 B、D）。
- 默认 model=codex-mini、approvalPolicy=on-request、sandbox=workspace-write、cwd=/workspace（第 1、2、9 章）。
- `DEFAULT_MAX_ITERATIONS=12`，超限 failed / max_iterations_exceeded（第 3 章）。
- 有效窗口默认 95%，自动压缩阈值默认窗口 90%（openai_models.rs:411 / :630）。
- 128k 窗口 reserve 6400、autoCompactAt 115200（第 30 章）；272k 窗口 reserve 13600、阈值 244800（第 10 章）。
- 摘要六字段各截 200 字符；keepRecentItems 默认 4（第 11 章）。
- AGENTS.md 预算 8192 字符（第 8 章）。
- 4 字符 ≈ 1 token；估算另加 16 固定余量（第 6 章）。
- shell 超时教学 1000ms / 真实 10_000ms；超时退出码 124（第 15 章）。
- 真实输出上限 1 MiB；token = 字节 / 4（第 15 章）。
- MCP 超时 3000ms（第 22 章）。
- Code Mode：budgetTokens 1000、maxResultChars 500、45 工具 listed 31 / hidden 14（第 23 章）。
- 子代理 maxDepth 默认 2（第 25 章）。
- 内置工具 4 个：shell / apply_patch / update_plan / view_image（第 12 章）。
- 内置角色 3 个：default / explorer / worker（第 25 章）。
- 沙箱三档、审批四策略（第 17、20 章）。
- 配置分层 defaults → user → project → managed（第 19 章）。
- 「Op 提交队列 + EventMsg 有序事件流，rollout 落 JSONL 可恢复 / 分叉」（第 30 章）。

## 23. 一句话对照钩子（给写作章用）

- 协议：Op 提交与 EventMsg 广播双向分离，事件日志是多前端唯一契约。
- 循环：自研完整 Loop 握在 core，中断 / 压缩 / 审批 / rollout 时序可控。
- 安全：execpolicy 前缀规则 + OS 沙箱三后端 + 审批 + Hooks + 网络代理五层纵深。
- 持久化：Rollout JSONL 逐条追加，可恢复、fork、区间回放、天然做评测数据集。
- 前端：TUI / app-server JSON-RPC / exec 无头共享同一事件流，界面可剥离。
- 扩展：MCP / Skills / Hooks / Code Mode / 多代理注册表，核心安全面内置、扩展走声明式配置。
