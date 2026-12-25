# OpenCode 事实卡（真实 opencode 仓库 + TypeScript 教学内核 mini_opencode）

> 事实底座：取自教程全文 text_oc.txt（30 章 + 附录 A–E）与配套工程 README.md、mini_opencode 源码（只读核对）。
> 两轨区分：「真实口径」指真实 opencode 仓库（Bun 1.3 的 TypeScript monorepo，legacy 与 V2 两代并存）；「教学内核口径」指零第三方依赖的 `mini_opencode`（17 个 TS 模块，Node 22 类型剥离运行）。教程未涉及的条目写「教程未涉及」，不以通用知识补。出处标注到章号 + 小节名。

## 0. 身份卡

- 样本名（写全名+简称）：OpenCode 工程化教程（简称 OC）；教学内核 `mini_opencode`（包名 `mini-opencode-tutorial`，零依赖复刻）。
- 仓库 / 组织：真实仓库为 Bun 1.3 的 TypeScript monorepo，`legacy packages/opencode` 与 V2 `packages/core` 两代并存，另有 `packages/protocol`、`packages/llm`、`packages/sdk`、`packages/tui` 等（0.4「OpenCode 仓库地图与 Harness 组成总图」、第15章「models.dev、wire 编码与 Claude Agent 桥接」）。教程未给出 GitHub 组织名与锁定 commit。
- 语言与形态（CLI / SDK / 平台…）：TypeScript；形态是可分发的编码 Agent Harness——模型、工具、会话、权限、事件流、终端界面组装成 CLI/SDK 双形态。教学内核为纯 TypeScript 教学工程，`type: module`，`engines.node >=22.6.0`（开发机 v22.23.2），无 `npm install` 步骤（0.1、README）。
- 基线版本 / commit：真实口径仅述及「Bun 1.3 monorepo、双代并存」，未锁定 git commit；教学内核 `mini-opencode-tutorial@1.0.0`，MIT 许可（0.1 package.json）。
- 一句话定位（≤40 字）：把模型、工具、会话、权限、事件流与终端界面组装成可分发 Harness 的 TypeScript 编码 Agent。
- 五大特色：
  1. 单事件总线 + 单调 seq 游标：TUI/Web/SDK 多前端共享同一份只追加事件日志，断线用 `after=` 游标补齐（第2章「事件总线与多客户端一致性」、第27章）。
  2. 协议契约先行：RPC 路由表是唯一事实来源，HTTP 契约、SDK、嵌入式模式都由它派生；真实 protocol 包 18 组 endpoint 并按 schema 生成客户端（第3章「RPC 协议、错误码与生成式客户端」）。
  3. 五域 Hook 插件模型：aisdk/session/permission/shell/tool 五域就地改 payload；工具只能走注册表/Hook 不能新增（第5章「五域 Hook 与插件模型」）。
  4. Inbox 双交付语义：`steer` 在 step 边界切入、`queue` 空闲后投递；用户输入不直接 push 消息数组（第7章「Inbox：steer 与 queue 的交付语义」）。
  5. 权限规则引擎 last-match-wins + 审批三态（once/always/reject）+ 明确不做 OS 沙箱，安全缓解交给 managed policy 与外层隔离（第16、17、18章）。
- 核心代价 / 短板（教程「代价 / 取舍」表述）：
  1. 不做沙箱：SECURITY.md 明说不对 agent 做 OS 隔离，提示注入一旦得逞约等于用户本人授权；真正隔离要放到容器/VM、低权限账号、网络出口控制（第18章「不做沙箱的安全模型：风险与缓解」）。
  2. 插件与 MCP server 运行在主进程同权面：审批规则只管模型发起的 tool 调用，管不住插件代码自身直接读写 fs/fetch（第25章「三种扩展点与它们的权限面」）。
  3. 工具同名后注册者胜出，插件可悄悄替换内置 `read` 实现；能力扩展与审计风险并存（第11章、第25章）。
  4. Code Mode 在工具少时多一层 JS 间接层，不划算；目录预算放不下的工具只能靠 `search()` 被动发现（第13章「Code Mode」）。
  5. 教学内核刻意简化：内存存储、虚拟 FS/虚拟 shell、ScriptedProvider 脚本模型、无真实流式/重试/持久化/多模态；真实系统的后台预压缩、工具列表防抖刷新、FTS 类跨会话检索等未实现（第10、14、18、28章）。
- 教程结构：第零篇 4 节前置课（0.1–0.4）+ 六篇 30 章（第1–30章）+ 附录 A–E；31 个案例（2 个 prelude + demo_01..demo_29，第30章复用 demo_29 轨迹）、31 份输出快照、12 个测试文件共 95 条断言；`mini_opencode` 17 个模块由 `index.ts` 统一导出，demos 按章节编号一一对应（使用说明、附录 B「案例索引（31 个）」、附录 D「测试清单（12 个文件 / 95 条断言）」、README）。

## 1. 总装与组件地图

- 入口 / 装配函数 / 装配顺序：
  - 教学内核入口：`createMiniOpenCode(options)`（`mini_opencode/runtime.ts`，返回 `Runtime` 对象）。
  - 装配顺序（0.4、runtime.ts）：① 建 `EventHub`/`Router`；② 实例化 store、inbox、context、hooks、registry、approval、policy、fs、lsp、shell、worktree、skills、goals、agents Map、journal、outputStore、providers；③ 从虚拟 FS 扫描 `.opencode/agents/*.md` 自定义 agent、收集 AGENTS.md、`skills.scan(fs)`、写入 `date=2026-12-23`；④ 调 `registerPerModelPromptPlugin(hooks)`；⑤ `registerBuiltins()` 注册 14 个原生工具 + 4 个 Code Mode 工具；⑥ `loadModelsDev()` 加载模型目录；⑦ 组装 `SessionRunner`（注入 store/inbox/context/hooks/registry/approval/policy/journal/compaction/getProvider/extraSystem/onIdle/executeToolHook）；⑧ 注册 17 个 RPC 方法；⑨ 返回 runtime。
  - 真实口径：V2 用 Effect 管理服务与依赖，legacy 版用插件 bootstrap；教学版用 40 行分层桶还原「依赖先行」直觉（0.2、第4章「分层边界：import-boundary 测试」）。
- 组件清单（名称 + 一句话职责，教学内核口径）：
  1. `EventHub`（transport.ts）：只追加事件日志，`seq` 全局单调，`subscribe/ since(after, sessionID)` 支持游标重放（第2章）。
  2. `Router`（transport.ts）：RPC 方法注册表，`register/call/methods`，错误包成 `{ok:false,error}` 不抛到 HTTP 层（第3章）。
  3. `SessionStore`（session.ts）：会话/消息/Part 内存存储，`create/get/addMessage/fork/restore/project`（第6章）。
  4. `InboxService`（session.ts）：steer/queue 待投递项，`add/pending/markDelivered`（第7章）。
  5. `ContextService`（context.ts）：具名指令源 + 哈希变更检测 + baseline 渲染（第9章）。
  6. `HookBus`（plugin.ts）：五域 hook 记录与顺序执行，记录 owner（插件 id）与 calls 轨迹（第5章）。
  7. `ToolRegistry`（tools.ts）：工具 Map，`register/unregister/all/snapshot`，同名后者胜出（第11章）。
  8. `ApprovalService`（permission.ts）：审批请求挂起、`once/always/reject` 回复与 saved 规则（第17章）。
  9. `PolicyService`（permission.ts）：managed policy 硬禁用 tools/providers/mcpServers/skills/websearch（第18章）。
  10. `VirtualFS`（workspace.ts）：路径归一化的内存文件系统，`cwd=/project`（第20章）。
  11. `FakeLsp`：教学版 LSP 规则诊断，写前报错、修复清零（第20章）。
  12. `ShellService` / `createVirtualExecutor` / `PtySession`（workspace.ts）：命令执行器、超时竞速、逐行 PTY transcript（第19章）。
  13. `WorktreeService`（workspace.ts）：隔离工作树，`create/list/remove`，复制到 `/worktrees/<name>`（第20章）。
  14. `SkillService`（skills.ts）：SKILL.md 扫描、目录块、按需加载（第23章）。
  15. `GoalService` / `SharedKv` / `ScheduleService`（automation.ts）：Goal 评审熔断与定时 lease 互斥（第24章）。
  16. `InputJournal`（loop.ts）：输入日志 admitted/delivered/completed 三态，崩溃恢复依据（第8章）。
  17. `ToolOutputStore`（compaction.ts）：超大工具输出截断落盘（第10章）。
  - 运行时附加面：`SessionRunner`（loop.ts，drain/step 循环与恢复）、`McpClient`（mcp.ts，stdio JSON-RPC）、`ScriptedProvider`（models.ts，脚本化模型探针）、`agents` Map（builtinAgents + 自定义 md）、runtime 方法 `client()/embedded()/listen()/registerProvider()/addAgent()/registerMcp()/startSubagent()/runExecute()`。
- 一句话总结「它怎么被拼起来」：`createMiniOpenCode` 先把无依赖的基础服务（总线/存储/策略/FS）实例化，再挂工具注册表、Hook 链、模型目录与 Runner，最后把同一套 `Router/EventHub` 同时暴露给 HTTP 服务器、嵌入式客户端与 RPC 调用方；真实仓库按 Effect 层/插件把同样职责拆开。

## 2. 模型接入

- Provider 抽象 / 支持的供应商：Provider 只暴露 `complete(request)` 一个方法，Loop 不关心背后供应商（第1章「Provider 抽象与多供应商切换」）。真实口径：模型元数据在 models.dev，wire 编码集中在 `packages/llm/src`，provider 在 `plugin/provider/*`；`packages/llm` 分四轴——协议（anthropic-messages/bedrock/gemini/openai-chat/openai-compatible/openai-responses）、路由与认证（含 SigV4）、providers、缓存策略（第15章）。教学内核 `ScriptedProvider` 服务脚本化响应，记录每次请求的 model/system/工具名/消息摘要作为观测探针。
- 流式 / 工具调用格式：教学内核非流式，`complete` 返回 `{text, toolCalls, finishReason, usage:{input,output}}`；`finishReason` 有工具调用为 `tool-calls`，否则 `stop`。wire 编码三种：`openai-chat`（system 当首条消息、工具放 `function.parameters`）、`anthropic-messages`（顶层 system、工具 `input_schema`、tool_result 进 user content 块）、`openai-responses`（`instructions` + `input`）（第15章 `encodeChatRequest`）。
- 回退链 / 重试 / 凭据：模型解析三级回退「缓存 → 内嵌快照 → 网络」，`attempts` 记录每步结果（cache:hit / cache:miss / snapshot:hit / network:ok / network:failed / network:skipped）；真实 models.dev 缓存 60 分钟刷新（第15章、第30章）。教学内核无真实网络、无重试、无凭据管理；`ScriptedProvider.crashAt` 可模拟进程崩溃。Provider 选择顺序：会话 `meta.providerID` → 按 `provider.models` 匹配 modelID → 默认 provider → 第一个 provider；兜底返回 `(no provider registered)` 空实现（runtime.ts `getProvider`）。
- 模型配置在哪：模型标识 `providerID/modelKey`（如 `openai/gpt-5-codex`）；会话 `model` 缺省 `options.model ?? 'openai/gpt-5-codex'`；agent 可带默认 model；`models.list/models.resolve` 两个 RPC 暴露目录与解析结果（第1、15章）。教学快照内嵌 4 provider 6 模型：gpt-5-codex（400000 上下文，openai-responses）、gpt-4.1（128000，openai-chat）、claude-sonnet-5-5（200000，anthropic-messages）、deepseek-v4（128000，openai-chat）。
- 模型选择与切换细节：`getProvider` 先查会话 `meta.providerID`（且该 provider 存在），再遍历 providers 找 `models` 含该 modelID 的，再退默认 provider、第一个 provider；注册第一个 provider 时自动记为 `defaultProviderID`。切换供应商是换 providerID 或模型字符串，Loop 代码一行不改；`ScriptedProvider` 每次请求记录 model/system/工具名/消息摘要（消息文本截 160 字符），并累计 `tokensUsed`、`crashAt` 可在指定轮次抛 `simulated process crash`（第1章）。
- Claude Agent 桥接模型：真实 `plugin/provider/claude-agent` 把 Claude Code 当外部运行时；`buildClaudeAgentEnvelope` 生成启动上下文——system 声明「You are running inside OpenCode (the host process owns permissions and context)」，`claudeCodeBuiltins=[]`、`skills=[]`、`hooks='disabled'`、`permissionMode='dontAsk'`，`allowedTools` 与 `inProcessMcpServer='opencode'` 把 OpenCode 工具经进程内 MCP server 暴露为 `mcp__opencode__<name>`；`runClaudeAgentBridge` 模拟外来 agent 先调一个 OpenCode 工具再回答（第15章）。

## 3. 主循环（Loop）

- 名称与入口：`SessionRunner`（loop.ts）；对外方法 `prompt(sessionID, text, {delivery, source})`（入 inbox，返回 `{queued, itemID, done?}`）、`send`（便捷等待 drain 结束）、`whenIdle`、`recover()`；内部 `drain(sessionID, {force})` 与 `runSteps(sessionID)`。
- 一次 turn / step 的步骤序列（`runSteps`，第8章「Agent Loop：drain、step 与崩溃恢复」）：
  1. step 计数 +1，在 step 边界投递 steer 项（`deliver(..., 'steer', 'boundary')`）；
  2. `context.reconcile` 比对指令源哈希，有变化追加 `[context update]` 系统消息；
  3. `compactSession` 按窗口判断是否压缩，发 `session.compacted` 事件；
  4. `buildRequest` 投影消息、生成工具快照、跑 `session.context` hook、拼 system；
  5. `getProvider` 取 provider，`provider.complete(request)` 本轮只发一次模型请求；
  6. 文本/工具调用写入 assistant 消息，发 `session.assistant` 事件；
  7. 无工具调用 → 返回 `finish='stop'`；有调用 → 同一轮多个 tool_call `Promise.all` 并发执行，结果按调用顺序写回 `tool` 角色消息；
  8. 回到 1，直到无调用、达 maxSteps 或 goal 判决。
  - `drain` 外层循环：idle 投递全部待投递项 → `runSteps` → 清理 delivered → 若 inbox 仍有 pending（queue 项）继续；否则交 `onIdle`（Goal）判决，`continue` 则注入 steer 消息开启下一轮，否则结束；`finally` 清理 running、发 `session.idle`、唤醒 idleWaiters。
- 停止条件 / 最大轮次 / 中断点：`maxSteps` 默认 **12**（`options.maxSteps ?? 12`）；超限发 `session.step_limit`，返回 `finish='step_limit'`。drain 完成 `finish` 取值 `stop / step_limit / empty`。中断点：审批 ask 挂起、before hook `reject`、权限 deny、工具异常（变 isError 结果不崩循环）、Goal `paused/blocked/done`。同一会话同时只允许一个 drain；`running.has(sessionID)` 时重复 prompt 返回 `queued=true`。
- 与别家不同的地方：Inbox 把「输入何时可见」变成显式决策；step 边界才切 steer；工具并发执行但写回顺序确定；循环本身不做规划，规划交 Goal 评审与 todo 工具；崩溃恢复走 InputJournal 而非内存队列（第7、8、24章）。
- 等待与并发细节：`whenIdle` 把等待者挂进 `idleWaiters` Map，drain 结束 `resolveIdle` 一次性唤醒；`running` 是按会话 ID 的 Set，同会话重入 prompt 返回 `queued=true`，不同会话可并行。`stepCounter` 每个 drain 从 0 重数，因此工具调用结果不能按 meta.step 过滤，要取刚写入的最后一条 assistant 消息里的 tool_call（第8章 runSteps）。drain 外层 `rounds` 计数：无投递项且非首轮 force 即退出；queue 项 pending 时外层循环继续，不交 Goal 判决。

## 4. 会话 / 事件 / 协议

- 会话模型（消息 / part / item / thread…）：三层 `SessionRecord → Message → Part`。Part 四型：`text`、`tool_call`、`tool_result`、`subagent`；assistant 消息可同时含文本与多个工具调用，调用与结果靠 `callID` 关联（第6章「会话、消息与 Part 模型」）。会话字段含 `id/parentID/title/agent/model/messages/permissionRules/meta/compaction`；fork 复制到指定消息为止，消息重新编号、`parentID` 指向源会话。
- 消息角色与 Part 结构：消息角色 `user/assistant/tool/system`；`tool` 角色消息带 `toolResults: [{callID, name, output, isError}]`；assistant 消息带 `text` 与 `toolCalls: [{callID, name, input}]`；Part 类型与调用 ID 一一对应。`session.created` 事件带 id/agent/model；`session.forked` 带 from/to/parentID；会话标题由隐藏 `title` agent 生成，教程未展开其调用细节（第6章）。
- 事件流 / 持久化：`HubEvent = {seq, type, sessionID?, data}`，`seq` 从 0 全局单调递增，事件只追加不删除。真实口径：SQLite 存 `session_v2 / message / part` 三表，WAL 模式；教学内核为内存 Map + `InputJournal`（JSON 落盘可选 `journalFile`）。事件类型举例：`session.created / inbox.added / session.busy / message.added / session.user / session.request / session.assistant / session.idle / session.compacted / session.tools_dropped / permission.asked / permission.saved / permission.rejected / file.written / session.subagent.started / session.subagent.result / session.recovered / session.forked`（第2、6、8章）。
- 对外协议（RPC / SSE / JSON-RPC / app-server / headless / SDK…）：
  - RPC：`POST /api/rpc/<method>`，body 为 JSON 参数；返回 `{ok:true,result}` 或 `{ok:false,error:{code,message}}`。错误码：`method_not_found`、`bad_request`（非法 JSON，400）、`internal_error`（异常无 code）、`not_found`（404）；业务错误码透传 `permission_denied / subagent_depth / agent_not_subagent / session_not_found / agent_not_found / enoent`。
  - 事件流 SSE：`GET /api/event`（实例级）、`GET /api/session/:id/event?after=seq`（会话级）；帧为 `id/event/data` 三行加空行，`accept: text/event-stream`。
  - 真实口径：`packages/protocol` 按 schema 生成 Promise 风格与 Effect 风格客户端；教学版手写 `call` 呈现同一约定（第3章）。
- 断线重放 / 多客户端一致性：客户端记最后 seq，重连带 `after=`，服务端 `since(after, sessionID)` 过滤 `seq > after` 且会话匹配；sessionID 为空的实例级事件进入每个会话的过滤结果（第2、0.3章）。demo_02：两客户端各拿相同 9 个事件，第三个客户端 `after=3` 补发 seq 4..9。教学内核 17 个 RPC 方法覆盖 7 个分组：`agent / health / models / permission / session / skill / tool`。
- 事件流过滤与 SSE 帧：`since` 条件为 `seq > after && (!sessionID || event.sessionID === undefined || event.sessionID === sessionID)`；实例级事件（`permission.asked`、服务健康变化等）无 sessionID，会话流也会带上，这是权限确认能出现在所有窗口的原因。SSE 帧按 `\n\n` 分帧解析，`waitFor(predicate, timeoutMs=3000)` 支持按谓词等事件，超时 reject「等待事件超时」；`close()` 经 `AbortController.abort()` 取消订阅（第2、0.3章 transport.ts）。

## 5. 中断与恢复

- 检查点 / 恢复机制：`InputJournal` 每条输入状态 `admitted → delivered → completed`；`admitted` 不等于 `completed`。崩溃后 `recover()` 遍历未完成记录：会话壳缺失则按原 ID `restore`，补回 admitted/delivered 的用户消息（meta 标 `recovered`/`recovered-input`），再 `drain(..., {force:true})` 续跑（第8章）。真实口径：prompt 落 SQLite 后唤醒执行，恢复依靠数据库未完成输入记录；教学内核 journal 缺文件时 items 保持空数组不报错（等价空会话），文件 JSON 损坏则构造期 `JSON.parse` 抛错打断启动。
- 中断类型（审批中断 / 工具中断 / 崩溃）：审批 ask 挂起等待 `permission.reply`；before hook `reject`；权限 deny；工具 `__error`/抛异常变 isError；进程崩溃（`crashAt` 模拟）。drain 因异常退出时 `finally` 只清 running/发 idle/唤醒 waiters，不自动重投剩余 queue 项——下一条 prompt 进入时才 `deliver(all)` 带上，生产路径应在启动/recover 按 delivery 重放 admitted 的 queue 项（第8章失败路径）。
- 恢复的关键条件：journal 记录存在且状态非 completed；会话元数据（agent/model）可从 journal 首条还原；已 delivered 消息要按日志补回避免半截历史。教学内核 `recover()` 返回 `{resumed: string[], results: DrainResult[]}`。
- Journal 两条易漏失败路径：journal 文件不存在时 items 保持空数组、不报错，等价全新空会话，`recover()` 遍历不到任何项；文件存在但 JSON 损坏时，构造期 `JSON.parse(raw)` 直接抛错，会把会话服务启动打断。`completeDelivered` 只把同会话 `delivered` 项标 `completed`；`pending()` 过滤掉 `completed`。崩溃在模型调用处发生时，journal 状态停在 `delivered`，新进程据此续跑（第8章 InputJournal、demo_08）。

## 6. 系统提示装配

- 分层 / 来源（base、developer、AGENTS.md、skills 目录、环境上下文…）：`buildRequest` 拼两段 system——`base`（`agent.system ?? DEFAULT_BASE_PROMPT`）与 `instructions`（context baseline + `extraSystem` 动态部分）。指令源具名：内置 base 提示词、`AGENTS.md:<path>`（从当前目录一路向上收集，越靠近项目排越后，后写覆盖感更强）、`date`、`mcp:<server>:instructions`；技能目录块 `<available_skills>` 与 Code Mode 工具目录由 `extraSystem` 每次请求动态生成，不进静态 context 源（第9章「系统上下文：AGENTS.md 指令源与 per-model 提示词」、runtime.ts）。
- 静态 vs 动态 / 缓存稳定性的处理：指令源按哈希存值，首次请求不发更新消息；之后源哈希变化才在 step 边界追加一条 `role=system` 的 `[context update]` 消息，不改写历史（保护前缀缓存、可审计）。per-model 提示词由 `session.context` hook 注册（`registerPerModelPromptPlugin`，owner `builtin:optimize`）：模型串含 `gpt` 且不含 `oss`/`gpt-4` 时把主提示词替换为 `GPT_PROMPT`（优先 patch 工具、减少工具调用）；含 `claude` 时追加 `ANTHROPIC_EXTRA`（编辑前先说明意图）；`gpt-4.1` 不动。
- 具体文件或函数：`mini_opencode/context.ts`（`ContextService.set/remove/list/collectAgentsMd/renderBaseline/reconcile`）、`plugin.ts`（`registerPerModelPromptPlugin`、`GPT_PROMPT`）；`DEFAULT_BASE_PROMPT` 文案以「You are OpenCode, a coding agent running in a terminal」为基础（第9章 demo_09 快照）。
- 指令源顺序与哈希：`collectAgentsMd` 从 cwd 逐级向上，收集到的路径按「越靠近项目排越后」入库，后写覆盖感更强；每条源以 `AGENTS.md:<path>` 为 key，内容哈希存在 `context.meta`。`reconcile` 首次请求只把源写入 baseline、不发更新消息；后续任何源哈希变化，才在会话末尾追加 `[context update]` 系统消息并刷新哈希。`date` 源在装配时写入 `context.set('date','2026-12-23')`，进入静态 baseline（第9章、runtime.ts）。

## 7. 上下文压缩（Compaction）

- 触发条件（阈值 / 比例 / 窗口）：默认窗口 `window=128000`（`options.compaction.window ?? 128000`）；`compactionCeiling = window - buffer`；`buffer` 默认 `max(floor(window*0.15), window>=32000 ? 16000 : 0)`，可被 `settings.buffer` 覆盖；`shouldCompact` 要求 `settings.auto` 为真且 token ≥ ceiling（第10章「上下文压缩与工具输出落盘」、compaction.ts `DEFAULT_COMPACTION={auto:true, keepTokens:15000}`）。
- 保留窗口 / 摘要位置 / 二次压缩：从最新 exchange 向前累加直到超 `keepTokens`（默认 15000），保留段必须从一条 user 消息开头；前部替换为七字段结构化摘要：Objective / Requirements / Decisions / Work State / Next Move / Relevant Files / Important Context。二次压缩合并旧 checkpoint，首行标 `[merged checkpoint: newer history wins]`；摘要以 `role=system` 的 `[compaction summary]` 消息经 `project` 投影，原始消息不删除（第6章 `project`）。
- 历史落盘 / 驱逐策略：原始消息仍留在 `session.messages`，压缩只改投影；fork 与审计不受影响。教学内核无后台预压缩、无跨会话驱逐；真实口径支持后台预压缩（第10章）。
- 投影与 meta：`project()` 对压缩会话返回「一条摘要系统消息 + 尾部消息」两段；`session.meta.compaction = {summary, upTo, rounds}` 记录压缩点与轮次；`compactSession` 摘要后 emit `session.compacted {summary, upTo, rounds}`。二次压缩时把旧 checkpoint 并入新摘要，标注 `[merged checkpoint: newer history wins]`；首次压缩摘要行首为 `[checkpoint]`（第6、10章 compaction.ts）。
- 真实口径 vs 教学简化：真实 `session/compaction.ts` 做同样七字段摘要与二次合并；教学版把窗口/摘要/合并逻辑内联到 `compactSession`，token 估算按 4 字符/token 粗估（0.2 `estimateTokens` 口径）。

## 8. 工具输出治理

- 截断 / 落盘 / spill / 预算：`ToolOutputStore.process(text, {maxLines, maxBytes})`；默认 `maxLines=2000`、`maxBytes=50*1024`（50KB）。超限后头尾各留一半（`half=floor(maxLines/2)`），中间写 `outputs/spill/<toolout_XXXX>.log`，给模型的文本为 `head ... [N lines omitted; full output spilled to <displayPath>] ... tail`；未超限原样返回（第10章）。
- 具体阈值与函数：`MAX_LINES=2000`、`MAX_BYTES=50KB`、保留 7 天（策略声明，教学版无定时清理）；`dir` 与 `displayPrefix` 可配置，记录 `{id, displayPath, bytes, lines}`。事件里 assistant 文本截到 120 字符；`ScriptedProvider` 请求消息摘要截到 160 字符；摘要各字段截断 60/80/100/120 字符（第10章、第1章、loop.ts）。
- 目的与代价：省上下文又不丢数据，模型可按需 read/grep 回中间段；失败模式是模型只看头尾以为掌握全文，缓解为 stub 写明省略行数与关键提示（如「含 3 处 ERROR」），提示词要求修改前回读原文。教学版 spill 文件用独立计数器，路径前缀可换，方便测试与真实目录隔离。

## 9. 记忆

- 项目记忆文件（AGENTS.md / MEMORY.md / USER.md …）：项目指令记忆为 AGENTS.md；`collectAgentsMd` 从当前目录向上收集各级 `/AGENTS.md`，按路径具名入库；教学内核未实现 MEMORY.md / USER.md（第9章）。
- 会话记忆 / 跨会话检索（FTS5 / session_search / 长期记忆）：会话内记忆即消息历史与 `meta.todos`；跨会话长期检索、FTS5、session_search、长期记忆库在教程中**未涉及**。输入持久化仅 `InputJournal`（崩溃恢复用），不是记忆检索层（第8章）。
- 写入机制（审批 / 冲突更新 / 有界大小）：AGENTS.md 由装配时扫描入 context，无运行时审批写入；`todo` 工具直接覆写 `session.meta.todos`；指令源哈希变更以追加系统消息同步，不做全文冲突合并（第9章）。
- 教学内核现存「记忆」载体：会话内偏好与指令来自 context 指令源、消息历史与 `meta.todos`；崩溃现场由 `InputJournal` 落盘；除此之外没有用户画像、长期笔记或跨会话检索库。fork 复制源会话到指定消息为止，新会话不继承父会话后续记忆（第6、8、16章）。
- 代价：指令源越多哈希比较与上下文拼接成本越高；教学版无长期记忆，跨会话偏好不沉淀。

## 10. 工具注册与执行管线

- 注册表 / 工具定义 schema：`ToolDef` 六字段：`name / description / input / namespace / codemode / execute`；`Tool.make(def)` 即返回定义。注册表为 `Map<name, ToolDef>`，`register` 同名后者胜出，`unregister` 可移除（第11章「工具注册表、每步快照与 per-model 过滤」）。
- 执行管线（校验 → 权限 → 钩子 → 执行 → 结果包装），`executeTool`（tools.ts，第12章「工具执行管线：快照、权限、Hook 与结果」）：
  1. 快照查找：工具不在当前快照 → `stage='snapshot'`，isError；
  2. 权限评估：`resourceFor` 把参数映射成资源（shell/bash→command；read/write/edit/patch→path；webfetch/websearch→url/query；skill→name；subagent/task→agent；question→prompt；兜底 `*`）；`evaluate` 命中 deny → `stage='permission'`；命中 ask → `ctx.ask` 挂起；
  3. `tool.execute.before` hook：可改 input，`payload.reject` 短路 → `stage='before_hook'`；hook 改了 input 则按新资源复评权限（堵 TOCTOU，可能问两次）；
  4. 执行 `tool.execute`；返回 `{__error}` 或抛异常 → isError；
  5. `tool.execute.after` hook 改输出；结果字符串化写回 `tool_result` part，`stage='ok'`。
- 错误包装 / 幂等 / 并发：`__error`/异常统一转 isError 工具结果，作为下一轮上下文而非崩溃循环；同轮多调用 `Promise.all` 并发，写回顺序确定但副作用不保证有序（教学版无锁，写/读并发可能半写）；无幂等键机制（第12章）。
- 工具上下文与 ask 复用：工具内部可经 `ctx.ask(action, resource, detail)` 发起二次确认，与管线级审批共用同一个 `ApprovalService` 与 `permission.asked` 事件；`toolContext` 带 sessionID/callID/agent/model。`question` 工具是模型主动向用户提问的通道，其 ask 规则随所属 agent 规则表变化（第19、21章）。
- 内置工具数量 / 名称：注册表共 **18** 个——14 个原生 `read/write/edit/patch/glob/grep/shell/webfetch/websearch/question/skill/todo/subagent/execute`，4 个 Code Mode 工具 `worktree_create/worktree_list/worktree_remove/session_rename`（第11章；demo_11 快照 `registrySize=18`）。MCP 工具注册名 `mcp_<server>_<tool>`，namespace `mcp_<server>`，默认 `codemode=true`。
- 快照过滤与 per-model 裁剪：`snapshot` 先被规则以资源 `*` `evaluate=deny` 剔掉，再 `policy.toolAllowed` 检查、websearch 开关，最后过 `perModelFilter`。`perModelFilter`：GPT patch 模型（model 串含 `gpt`、不含 `oss`/`gpt-4`）剔除 `edit/write`；其他模型剔除 `patch`。`ToolDef.namespace` 把工具分组（builtin/skill/mcp/通用工具各自归属）；`codemode` 标记该工具是否进 Code Mode 目录（第11章）。
- 管线阶段枚举：`stage ∈ snapshot / permission / before_hook / execute / after_hook / ok`；`resourceFor` 兜底资源 `*`；before hook 改 input 后按新资源复评权限，避免同一工具旧参数放行、新参数越权的 TOCTOU 缺口（第12章）。

## 11. MCP

- 传输（stdio / HTTP / socket）：教学内核 `McpClient.connect` `spawn` 子进程，JSON-RPC 2.0 over stdio 按行通信；`protocolVersion: '2025-06-18'`，`clientInfo {name:'mini_opencode', version:'1.0.0'}`。握手序列：`initialize` → `notifications/initialized` → `tools/list` → `tools/call`；另 `resources/list` → `resources/read`（第14章「MCP：stdio 握手、工具发现与资源读取」）。
- 配置与发现 / 按需暴露 / 资源：server `instructions` 写入上下文源 `mcp:<server>:instructions`；工具注册为 `mcp_<server>_<tool>`，namespace `mcp_<server>`，默认 codemode=true 进 Code Mode 目录。资源按 URI 读取（如 `notes://guide`）；prompt 是 MCP 除工具/资源外的另一类能力（教程未展开 prompt 接入）。
- 会话池 / 超时 / 权限：教学内核无连接池、无超时配置、无 MCP 权限分域；权限靠 managed policy `deny({mcpServers})` 与工具快照过滤（第14、18章）。
- 握手与消息字段：`McpClient` 字段 `name/proc/nextId/buffer/pending/instructions/serverInfo/tools/log`；`nextId` 从 1 递增，`pending` Map 按 id 挂起请求/响应；stdout 按行累积 buffer 解析 JSON-RPC，stderr 只进 `log`。`initialize` 后取 `init.instructions` 与 `init.serverInfo`，发 `notifications/initialized` 再 `tools/list`；`callTool` 把 `result.content[].text` 拼成文本；`listResources/readResource` 对应 `resources/list`、`resources/read`；`close()` `proc.kill()`（第14章 mcp.ts）。
- 真实口径 vs 教学简化：真实 OpenCode 的 MCP 支持 local（stdio）与 remote（HTTP/SSE），工具列表变化会监听并防抖刷新注册表；教学内核仅 spawn stdio 假服务器（`scripts/fake_mcp_server.mjs`），不监听列表变化。真实工具名用 `mcp_<server>_<tool>` 或双下划线形式（第14章）。

## 12. Skill

- SKILL.md 格式 / frontmatter：`---` 包住的 `name`、`description`，正文为操作说明；`parseSkillMd` 缺省 name 取路径倒数第二段（第23章「Skills：SKILL.md 发现、目录块与按需加载」）。
- 发现路径 / 来源优先级：路径正则 `/(\/skills?\/|\/\.claude\/|\/\.agents\/)/` 且文件名 `SKILL.md`；其他目录同名文件不认；扫描结果按 name `localeCompare` 排序。
- 渐进披露 / 目录预算 / 按需加载：常驻上下文只有 `<available_skills>` 名字+描述块；正文靠 `skill` 工具 `load(name)` 按需读取，正文只在需要时进上下文。policy `deny({skills})` 后技能从目录块移除且 `skill` 工具拒绝加载；`SkillService` 本身不认识 policy，拦截发生在工具层。
- 自写技能 / 自进化 / Curator：教程未涉及 Curator、技能自进化或运行时自动生成技能；技能只由文件系统扫描静态发现。

## 13. 执行环境与沙箱

- Shell / PTY / 文件系统：`ShellService.run` 超时竞速（`timeoutMs` 兜底默认 10000ms；shell 工具入参 `timeoutMs ?? 5000`）；超时返回 `timedOut` 与退出码 **124**，非零退出带 exit code 与 stderr；`PtySession` 逐行 `write` 记录 `$ <line>` transcript。`VirtualFS` 路径归一化，`cwd=/project`；worktree 复制到 `/worktrees/<name>`（第19、20章）。
- 沙箱后端 / 档位（如 Seatbelt、Landlock、三档权限…）：**不做 OS 沙箱**。真实 SECURITY.md 立场相同：OpenCode 不是沙箱，请勿在不可信环境运行；企业版靠 managed policy 与外部隔离缓解（第18章「不做沙箱的安全模型：风险与缓解」）。
- 路径边界 / 网络策略：教学内核无路径硬边界（demo_18 默认规则下 `write ../../etc/evil.txt` 落到工作区外成功）；`external_directory` 是控制工作目录之外路径的特殊 action。联网由 `websearch` 开关与 provider 配置决定；教学 webfetch/websearch 返回教学占位文本。
- 虚拟执行器与 PTY：`createVirtualExecutor` 内置 `pwd/echo/ls/cat/sleep` 解析，未知命令返回 `command not found: <cmd>` 退出码 **127**；`shellHandlers`（extra 命令表）按完整命令名优先于内置解析。`ShellRequest` 字段 `{command, cwd, timeoutMs, shell, env}`；`shell.create.before` hook 可在执行器前改写这些字段。`PtySession` 逐行 `write`，buffer 记 `$ <line>` 与输出，`transcript()` 拼回完整终端记录；PTY 与一次性命令是两种使用形态（第19章 workspace.ts）。
- 编辑工具失败语义与 LSP 回路：`applyEdit` 0 匹配报错「未找到目标文本」；>1 匹配且未声明 replaceAll 拒绝写入（「匹配到 2 处，需要更多上下文或 replaceAll」）。patch 语法为 `*** Begin Patch / *** Add File: <path> / *** Update File: <path> / *** Delete File: <path> / *** End Patch`，update 段逐行减号替换加号，上下文行必须存在；新增行无减号则追加。`FakeLsp.diagnose(fs, path?)` 按规则扫文件给出诊断，形成「编辑 → 诊断 → 再编辑」反馈回路；worktree `create(name, from='/project')` 复制源目录下文件到 `/worktrees/<name>`，`remove` 整树删除（第20章 workspace.ts、demo_20）。
- 它是否做沙箱（不做也要写清）：明确不做。权限规则与审批是交互护栏而非 OS 隔离；插件/hook 运行在主进程与 OpenCode 同权限；真正隔离要外层兜底：容器/虚拟机、专用低权限账号、网络出口控制、工作区外设只读、API key 以环境变量托管（第18章三条企业落地建议）。

## 14. 审批与安全

- 审批流 / 决策类型（once / always / reject / ask…）：规则判定 `ask` 时 `ApprovalService.ask` 生成请求、发 `permission.asked`（带 request id/action/resource/detail）、等待客户端 `permission.reply`。三态：`once` 仅本次放行；`always` 存成规则（shell 存「命令首词 + ` *`」，其他工具存 `*`）并发 `permission.saved`；`reject` 带用户消息（第17章「审批流：once、always、reject 与挂起失败」）。
- 危险命令规则 / 权限规则引擎：规则三元组 `(action, resource, effect)`，effect ∈ `allow/deny/ask`；**last-match-wins**，通配符 `*` 与 `?`；完全无规则命中默认 `ask`。默认规则 `DEFAULT_RULES`：`* allow *`；`read *.env ask`；`read *.env.* ask`；`read *.env.example allow`。合并顺序：全局默认 → 内置 agent 规则 → agent 自定义规则 → session 规则 → 已保存 always 规则；子代理以父规则实际决策为天花板再收紧（`deriveChildRules`，WeakMap 给每条 child allow 关联父规则集，兼容任意 glob 包含关系）（第16章「权限规则引擎：last-match-wins 与通配符」）。
- 内置 agent 规则表（`builtinAgentRules`，第16、21章）：`build` 仅 `question * allow`；`plan` 允许 question，默认 deny edit/write `*`，仅对 `~/.opencode/plan/*` 放开 edit/write；`general` deny `question *` 与 `subagent *`；`explore` 先 `* deny *`，再放行 shell/grep/glob/webfetch/websearch/read/`external_directory`。规则合并经 `agentRules(agent, DEFAULT_RULES)`：全局默认 → 内置 agent 规则 → agent.permissions。
- HITL 中断与恢复：审批请求挂起在 `waiters` Map；reject 会让该会话所有 pending 请求一起失败，用户消息作为工具错误回传模型，其他会话请求不受影响。always 规则在下一次 `executeTool` 合并进规则列表，第二次同前缀命令不再弹窗。教学 saved 为内存数组随进程消失；真实实现写 SQLite 可按会话/项目/全局分域。
- 提示注入 / 安全边界（若有专门章节）：第18章专章讨论；提示注入可诱导模型调用危险工具或诱导用户点同意，审批依赖用户每次看懂风险，不能替代沙箱。插件/MCP 供应链：插件在主进程同权、MCP 是外部进程但有文件/网络能力；治理为签名/allowlist 插件版本 + 锁文件审计、低权限账号/容器 + 网络出口限制、managed policy 禁用不必要 MCP server/工具/provider 并审查 server 声明能力。

## 15. 任务规划

- 规划机制名称（TodoList / Goal / Plan / todo 工具…）：`todo` 工具写会话 todo 列表（`meta.todos`）；`GoalService` 在会话将 idle 时由隐藏 reviewer 给五态判决 `done / continue / blocked / paused / wait`；`plan` 是只读规划型内置 agent（第15、21、24章）。
- 是否有默认规划（没有就明确写「默认没有」）：Loop 本身**默认没有**规划步骤；不自动生成计划，计划靠模型调 `todo` 工具或选 `plan` agent；Goal 评审循环需 `set(sessionID, objective)` 后才启用。
- 计划闸门 / 完成判定：Goal 两保险丝——`maxRounds=50`、`maxNoProgress=3`；连续三轮 `continue` 视为无进展自动 `paused`；模型提交进展调 `noteProgress` 清零无进展计数。`continue` 注入「Continue working on the goal…」steer 消息开下一轮；`done/paused/blocked` 结束该 goal（第24章「Goal 评审循环与 Schedule 定时触发」）。
- todo 工具与 plan agent：`todo` 工具入参 `{todos: [{id, title, status}]}`，直接覆写 `session.meta.todos`；`status` 取 `pending/in_progress/completed`。`plan` 是只读规划型内置 agent：edit/write 默认 deny，仅允许在 `~/.opencode/plan/*` 落计划；规划产物是计划文本与 todo 列表，不是自动执行的工作流（第21、15章）。

## 16. 子智能体与委派

- 机制名 / 内置 subagent 列表：`subagent` 工具（runtime `startSubagent`）；内置可作子代理：`general`（通用）、`explore`（只读探索）、`compaction/title/summary`（隐藏）；`build/plan` 为 primary，不能当子代理（第21、22章）。
- 隔离 vs fork / 上下文继承：子会话是普通 session，带 `parentID`、独立消息流；模型继承顺序 `input.model ?? agent.model ?? parent.model`；providerID 继承 `input.providerID ?? runtime.subagentProviderID ?? parent.meta.providerID`。权限以父规则决策为天花板，再用子 agent 规则收紧；子会话不继承父消息历史（第22章「Subagent：后台任务、权限收窄与结果回灌」）。
- 预算（并发 / turn / 超时）：`subagentDepth` 默认 **1**（`options.subagentDepth ?? 1`），超限错误码 `subagent_depth`；教程未显式给出子代理并发数、turn 上限或超时预算。守卫三则：父规则 deny `subagent` → `permission_denied`；深度超限 → `subagent_depth`；primary agent 当子代理 → `agent_not_subagent`。
- 结果契约 / 回灌：job 对象 `{id, childSessionID, parentSessionID, status, done}`，`done` 是等子会话跑完的 Promise；子会话整次 drain 跑完后，取最后一段 assistant 文本包成 `<subagent agent="…" session="…">…</subagent>` 的 **steer** 消息进父 inbox，发 `session.subagent.result`；父若空闲则自动触发 drain。模型选择顺序外，回灌文本是子代理唯一回传内容。
- 子代理生命周期与事件：起手发 `session.subagent.started {jobID, from, to, agent}`；子会话用 `You are a subagent spawned by another session. Work on the task and report back.` 前缀拼接 prompt，`source='subagent'`；job 状态 `running → done/failed`，失败记 `job.error`。子会话 `meta.subagent=true`、`meta.providerID` 继承链同模型；父会话不在 running 集合时才补触发 drain（第22章 runtime.ts `startSubagent`）。

## 17. 多代理协作 / 协议 / 前端接入

- Agent Teams / Workflow / agent registry / message board / ACP / SDK：教程未涉及 Teams、Workflow、message board、ACP 协议；agent 注册表即 `agents` Map（builtinAgents + `.opencode/agents/*.md` 自定义），子代理经 `subagent` 工具委派，无平级消息板。RPC 暴露 `agent.list`（id/mode/hidden/model）。
- 自定义 agent 加载：装配时扫 `.opencode/agents/*.md`，frontmatter 一行 JSON 写 `description/mode/model/permissions`，正文即 system；`addAgent` 可运行时注册。内置 agent 共 7 个：`build/plan/general/explore` 可见，`compaction/title/summary` 隐藏（hidden=true）；`agent_not_found` 对应注册表里查不到的 id，`agent_not_subagent` 对应 primary 模式被当子代理（第21、22章）。
- 前端（TUI / Web / Gateway 平台适配器数量）：真实 TUI 用 SolidJS + OpenTUI 渲染，Web 用 React/Solid；两者都消费 `GET /api/event` 与 `GET /api/session/:id/event`（第27章「多前端渲染、断线重连与权限事件」）。教学内核前端为无状态渲染器：TUI 风格渲染文本行、Web 风格渲染 JSON 对象，同一份 seq 流喂给两者；嵌入式客户端 `createEmbeddedClient` 把同一 handler 当 fetch 注入，不监听端口、不触网络（第26章「嵌入式客户端 vs 真实 HTTP 服务器」）。
- 渲染器与权限事件：渲染器是把 `HubEvent` 映射为界面元素的纯函数，可独立测试，不持有会话状态；第二次 send 触发 shell 的 ask 审批时，`permission.asked` 同时出现在会话流与实例流，Web 前端据此弹窗。迟到窗口用 `after=5` 补拉 6..26，序列与原始流尾部一致，前端崩溃重开不需要后端特殊接口（第27章）。嵌入式客户端返回 `{...client, networkRequests:0}`，demo 期间全局 fetch 计数为 0；远程客户端打到 127.0.0.1 临时端口，health/agent.list/tool.list/session.messages 四项结果与 embedded 逐字节一致（第26章）。

## 18. 调度与后台任务

- Cron / Schedule / Jobs / 后台运行：真实 schedule 支持 `in / at / every / cron` 四种语法，状态存 KV 并带租约（第24章）。教学 `ScheduleService` 仅 `everyMs` 周期：`create({sessionID, everyMs, prompt, startAt?})`，`tick(nowMs)` 到期后拿 lease（`schedule:<id>:lease`），lease 时长为间隔的 **80%**（`max(1, floor(everyMs*0.8))`），拿锁才把 prompt 以 **queue** 方式投入 inbox；多实例靠共享 `SharedKv` 互斥，未拿锁记 `skipped`。
- 无人值守的安全边界：Schedule 触发走 queue（空闲后投递），不打断正在运行的 drain；lease 必须自动过期（留 20% 余量给下一周期竞争），否则任务永不触发。子代理后台运行、立即返回 `running`；审批 ask 仍会挂起等待回复，无人值守场景需 policy/always 规则兜底。
- 共享 KV 与 lease 字段：`SharedKv` 存 `key → {value, expiresAt}`；`get` 过期返回 null，`set` 带 TTL。`ScheduleService` 记录 `{sessionID, everyMs, prompt, startAt, nextAt}`；`tick(nowMs)` 遍历到期项，lease key `schedule:<id>:lease`，存在且未过期 → `skipped`；否则写入 lease，owner 标记 `nowMs + max(1, floor(everyMs*0.8))`，再 `inbox.add({delivery:'queue', source:'schedule:<id>'})`，`nextAt=nowMs+everyMs`。多实例靠同一 KV 互斥（第24章 automation.ts）。

## 19. 可观测、回放与评测

- 日志 / 轨迹 / 快照 / VCR / 诊断：`EventHub.log` 是只追加审计材料，按 seq 可回放重建模型当时看到的输入；`ScriptedProvider.requests` 记录每次请求快照；`ToolOutputStore` 记录 spill 元数据；`HookBus.calls` 记录 hook 调用轨迹。VCR：自定义 fetch 包住真实请求把方法/URL/响应体按序录成 tape，回放按 URL 查表，未录接口直接抛 cache miss 暴露覆盖缺口，完全不联网（第28章「录制回放（VCR）与边界检查」）。真实口径：http-recorder 用 VCR 模式录制模型响应用于回归与离线测试。
- 教学工程的验收口径：31 个案例快照（`outputs/expected/*.json`，`run_all.mjs --check` 逐字节比对）；12 个测试文件 **95 条断言**（附录 D 清单：util-plugin 8、transport 8、tools 10、permission 12、session-inbox 7、context-compaction 8、loop 6、codemode-mcp 6、models 8、agents-subagent 7、skills-automation 7、workspace 8）；`import-boundary` 脚本扫描 import 语句守分层零违规；综合案例 demo_29 验收点：5 个 step、5 次工具调用、bugFixed、LSP 诊断清零、事件 seq 严格递增、shell 测试通过计数 1（第29章）。
- VCR 与边界检查细节：tape 按方法/URL 顺序记录响应；回放按 URL 查表返回，未录接口直接抛 cache miss 暴露覆盖缺口而不是偷偷联网；demo_28 录制 health/agent.list/tool.list 三条，关服后 replayFetch 重放，结果与录制逐字节相等、真实网络调用为 0。`import-boundary` 读入 `mini_opencode` 全部源码文本扫描 import 语句：`transport.ts` 不得导入 runtime/session/loop/tools/workspace，`models.ts` 是叶子，skills/agents/automation 为纯数据服务；demo_04 先验零违规再塞一条违规样例确认检查器会报错（第4、28章）。

## 20. 扩展机制

- 扩展点（插件 / middleware / hooks / 扩展 API）：三种扩展点（第25章「三种扩展点与它们的权限面」）：① 注册表 `registry.register(Tool.make(...))`，namespace 分组、codemode 默认 true，模型经 `execute` 调用；② hook 插件：`installPlugin(hooks, {id, setup(ctx)})`，`ctx.on(domain, name, fn)` 绑定 owner=plugin.id，可在 shell.create.before/tool.execute.before/after/session.context 改流程；③ `registerMcp` 接入外部 MCP server。内置工具、插件工具、MCP 工具最后都归一成同一个 `ToolDef` 进 `ToolRegistry`，区别只在「谁来执行」和「默认进不进 Code Mode」。
- 插件模型与 Hook 五域：插件对象 `{id, setup(ctx)}`；`HookBus` 每条记录 `{domain, name, owner, fn}`，`calls[]` 记调用轨迹（domain/name/owner/input）。五域为 **aisdk、session、permission、shell、tool**；`session.context` hook 只允许删改提示词/过滤工具，不能新增工具——试图加 tool 会被丢弃并 emit `session.tools_dropped {tool, reason:'context_hook_added'}`。同名工具 `register` 后注册者覆盖内置实现；`unregister` 可移除。插件代码与主进程同权，审批规则管不到它直接调用的 fs/fetch（第5、25章）。
- 自修改边界（如有）：教程未涉及运行时改写自身代码；可扩展面包括注册自定义 agent（`.opencode/agents/*.md`，frontmatter `description/mode/model/permissions` JSON 一行，正文即 system）、注册自定义技能、同名覆盖内置工具实现。插件加载进主进程，信任边界外扩；审批规则管不住插件自身直接调用 fs/fetch。

## 21. 文档口径 vs 源码口径（冲突清单）

- RPC 组数：真实 protocol **18 组 endpoint**；教学内核只注册 **17 个方法**（runtime 注释「18 组接口里的最小子集」），demo_03 `endpointGroups` 为 7 组、`methodCount=17`（第3章、0.4）。
- 内置工具计数：第11章正文列 **14 个原生工具**（含 `execute`）+ 4 个 Code Mode 工具，demo_11 `registrySize=18`；第13章叙述称 `nativeToolList` 13 个（把 `execute` 除外的口径）。以注册表快照 18 个、14+4 为教学内核口径。
- MCP 传输：真实支持 local stdio + remote HTTP/SSE；教学内核仅 spawn stdio 子进程，无防抖刷新（第14章）。
- 持久化：真实 SQLite（`session_v2/message/part`，WAL）；教学内核内存 Map + 可选 JSON journal（第6、8章）。
- 权限持久化：真实 always 规则写 SQLite、可分会话/项目/全局域；教学 `saved` 是内存数组，进程消失即失效；WeakMap 关联的子规则天花板不可序列化，持久化需重新 derive（第16章）。
- 模型目录：真实 models.dev 社区目录（缓存 60 分钟刷新 + 网络）；教学 `MODELS_SNAPSHOT` 内嵌 4 provider 6 模型，三级回退里「网络」在教学版被跳过（network:skipped）（第15章）。
- Code Mode 执行器：真实基于 acorn 解释器（`packages/codemode`）；教学用 Node `vm` 模块，`vm.timeout` 只约束同步执行，await 挂起靠外层 `Promise.race` 同时限拒绝（第13章）。
- 技能发现：真实目录含 `skills/`、`.claude/`、`.agents/`；教学正则 `/(\/skills?\/|\/\.claude\/|\/\.agents\/)/`，两者口径一致（第23章）。
- 子代理深度：真实 depth 默认 1；教学 `options.subagentDepth ?? 1`，口径一致（第22章）。
- 前端框架：真实 TUI SolidJS+OpenTUI、Web React/Solid；教学仅事件流 + 教学渲染器，无真实 UI 框架（第27章）。
- Claude 桥接：真实 `plugin/provider/claude-agent` 把 OpenCode 工具经进程内 MCP server 暴露为 `mcp__opencode__<name>`；教学 `buildClaudeAgentEnvelope`/`runClaudeAgentBridge` 模拟外部 agent 回调工具，`allowedTools` 前缀 `mcp__opencode__`（第15章）。

## 22. 可引用的数字与金句（每条 ≤30 字，尽量附章号）

- 31 个案例、31 份快照、12 个测试文件 95 条断言（使用说明/附录 B/D）。
- 教学内核 17 个 TS 模块、零第三方依赖（0.4/README）。
- 内置 14 原生工具 + 4 Code Mode 工具，注册表共 18 个（第11章）。
- RPC 17 方法、7 分组；真实 protocol 18 组 endpoint（第3章）。
- 默认 maxSteps=12；子代理深度默认 1（第8、22章）。
- 压缩窗口默认 128000；keepTokens 默认 15000（第10章）。
- buffer 默认 max(15% 窗口, 窗口≥32000 取 16000)（第10章）。
- spill 阈值 2000 行 / 50KB，头尾各留 1000 行，保留 7 天（第10章）。
- Code Mode 目录预算 2000 token（4 字符/token ≈8000 字符），描述截 120 字符（第13章）。
- Code Mode vm 超时 500ms，返回值截 2000 字符（第13章）。
- demo_13：64 个工具目录只列 49、隐藏 15（第13章）。
- Goal 保险丝 maxRounds=50、maxNoProgress=3（第24章）。
- Schedule lease 时长 = 间隔 80%，queue 投递（第24章）。
- MCP protocolVersion 2025-06-18，JSON-RPC 2.0 over stdio（第14章）。
- 权限规则 last-match-wins，无命中默认 ask（第16章）。
- 内置 7 个 agent：build/plan/general/explore + 隐藏 compaction/title/summary（第21章）。
- 模型快照：400000 / 200000 / 128000 上下文窗口（第15章）。
- 「工具只能走注册表，context hook 只允许删改」（第5章）。
- 「事件是只追加的审计材料，不是队列」（第2、0.3章）。
- 「OpenCode 不做沙箱，提示注入成功 ≈ 用户授权」（第18章）。

## 23. 一句话对照钩子（给写作章用）

- 事件：单总线 + 单调 seq 游标，多前端共享同一只追加日志，断线按 after 补齐。
- 协议：RPC 路由表是唯一事实来源，HTTP/SDK/嵌入式都由它派生；SSE 双事件流（实例级 + 会话级）。
- 循环：drain 推进到空闲，step 内一次模型请求，工具并发执行、有序写回；Inbox 决定输入何时可见。
- 权限：last-match-wins 规则引擎 + once/always/reject 审批，但明确不做 OS 沙箱，隔离靠外层。
- 扩展：注册表 Tool / Hook 插件 / MCP 三种扩展点，同权风险随信任边界外扩。
- 自动化：Goal 五态评审熔断 + Schedule lease 互斥定时；子代理后台跑、steer 回灌带标签结果。
