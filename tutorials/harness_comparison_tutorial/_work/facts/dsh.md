# DSH（DeepSeek Harness / Cordis 插件化 Harness）事实卡

> 来源：`harness_comparison_tutorial/_work/text_dsh.txt`（《DeepSeek Harness 工程化教程》全文转出，含第零篇 4 节、第一篇～第六篇共 30 章、附录 A–C）。
> 两轨口径：**真实 DSH 口径**＝教程对照的官方 npm 包 / Cordis 体系（reference_packages 内 `dsh_pkg`、`dsh_base_pkg`、`dsh_web_pkg` 与三份 tgz）；**教学内核 mini_dsh 口径**＝零第三方依赖 TypeScript 复刻（`mini_dsh/`，Node 内置类型剥离 + `node:test`）。
> 硬规则：只写教程文本与源码中出现过的内容；教程未涉及的条目明确标注，不用通用知识补。

## 0. 身份卡

- **样本名（全名+简称）**：DeepSeek Harness，简称 **DSH**；教程副标题为"基于真实 DSH 架构与可运行 mini_dsh 源码"（封面 / 教程使用说明）。教学内核名 **mini_dsh**，npm 包名 `mini-dsh-tutorial`，版本 `1.0.0`，`private: true`（第 0.1 章 / package.json）。
- **仓库 / 组织**：
  - 真实口径：官方包归属 `@deepseek-ai/` 作用域；reference_packages 内解包目录 `dsh_base_pkg`＝`@deepseek-ai/dsh-base` `0.0.1-rc.1`，`dsh_web_pkg` 与 `dsh_pkg`＝`@deepseek-ai/dsh-web-app` `0.0.1-rc.1`；对应 tgz 三件 `deepseek-ai-dsh-0.3.0-rc.4.tgz`、`deepseek-ai-dsh-base-0.0.1-rc.1.tgz`、`deepseek-ai-dsh-web-app-0.0.1-rc.1.tgz`；base 包声明仓库 `git+https://github.com/deepseek-ai/deepseek-harness.git`，目录 `packages/bundle/base`，license `BSD-3-Clause`，peer 依赖 `@deepseek-ai/cordis ^4.0.1-rc.1`（reference_packages 包内 package.json / README，只读核对）。
  - 教学口径：本地目录 `D:\日常办公\harness-tutorial\dsh_tutorial\mini_dsh`，无 git 远端仓库，`reference_packages/` 仅作文档与参考包对齐，不含密钥（README / 第 0.1 章）。
- **语言与形态（CLI / SDK / 平台…）**：
  - 真实 DSH：**TypeScript** Agent Harness，不是模型权重；把模型、工具、会话、沙箱、界面组装成可运行 Agent（第 0.1 章）；基于 **Cordis** 插件框架，peer 依赖 `@deepseek-ai/cordis ^4.0.1-rc.1`（base 包 package.json）。同一套插件可组装为 Web、headless、JSON-RPC SDK、Python SDK 等不同形态（第 24 章）。
  - mini_dsh：纯 TypeScript ESM（`"type": "module"`），零第三方依赖，可离线运行、不需要 API Key、不修改真实系统文件（教程使用说明 / 第 0.1 章）。
- **基线版本 / commit**：
  - 真实口径：教程未给出锁定 commit 哈希；参考包为 rc 系列（主包 `0.3.0-rc.4`、base `0.0.1-rc.1`、web-app `0.0.1-rc.1`）。教程明确"遇到版本差异时以 reference_packages 与 package.json 的声明为准，而不是靠记忆"（第 0.1 章）。
  - 教学口径：`engines.node = ">=22.6.0"`；本机 Node 22 不直接运行真实 DSH（官方包声明了更高 Node 版本要求），但可运行零依赖内核（第 0.1 章 / package.json）。
- **一句话定位（≤40 字）**：一切皆插件的 Cordis 型 Agent Harness，Loop 只编排、能力全部经 Context 服务契约接入（第 1 章）。
- **五大特色**：
  1. **万物皆插件**：模型、工具、会话、沙箱、Shell、子代理、UI 都通过稳定服务契约接入，不写死在主循环里（第 1 章 / 术语卡）。
  2. **Context + Service + Fiber**：Context 带作用域做服务查找与事件入口；Service 按名称暴露；Fiber 承载一次插件挂载的状态、配置、副作用与清理函数（第 2 章）。
  3. **inject / provide / effect 生命周期**：`inject` 声明依赖并等 `service:provided` 事件（默认 5 秒超时）；`provide` 写入根服务表；`effect` 登记副作用，卸载时逆序回收（第 3 章）。
  4. **五种事件分发语义**：`emit` / `parallel` / `serial` / `bail` / `waterfall`，分别对应审计观察、并行聚合、串行传递、首非空短路、洋葱式包装（第 0.3 章 / 第 5 章）。
  5. **Profile + Bundle 数据化组装**：Profile 用条目列表描述插件树（plugin 名 / id / config / disabled），ProfileLoader 按序挂载；Bundle 把配置和可执行代码一起分发（第 5 章）。
- **核心代价 / 短板（教程"代价 / 取舍"表述）**：
  1. **调用链变长**：静态调用换成运行时查找，排障必须看服务表与事件顺序（第 1 章 / 第 5 章）。
  2. **生命周期竞态**：插件激活顺序由依赖图决定，存在等待、超时、卸载与旧回调残留等竞态；ProfileLoader 挂载中途失败**没有事务回滚**（第 3 章 / 第 5 章自测题）。
  3. **版本契约成本**：Provider / Consumer 契约需要稳定，类型只在编译期存在，运行时靠字符串服务名对齐（第 0.2 章）。
  4. **组合测试与供应链风险**：插件可动态增删，需要覆盖多插件组合；第三方 MCP server / 插件来源需要审查（第 5 章 / 第 23 章）。
  5. **Hook 不可承载核心业务逻辑**：监听器多层包装后参数可能被前一层改掉，顺序敏感且易短路；核心业务应显式写在服务里（第 5 章）。
- **教程结构（几篇几章、demo/测试数、教学内核边界一句话）**：第零篇 4 节前置课（0.1 环境 / 0.2 TS 与 Cordis 最小语法 / 0.3 Agent Loop 与事件直觉 / 0.4 仓库地图与总图）；第一篇插件化机制与代价（第 1–5 章）、第二篇核心运行脊柱（第 6–10 章）、第三篇执行环境与安全（第 11–15 章）、第四篇任务规划与子智能体（第 16–21 章）、第五篇技能、协议与生态（第 22–26 章）、第六篇综合验收与求职表达（第 27–30 章）；附录 A 术语表、附录 B 命令速查、附录 C 面试 50 题索引。**16 个独立 demo + 1 个插件化长任务 Capstone；49 项 node:test 测试全部通过；17 份快照 `--check` 全过**（第 29 章 / README）。内核边界：mini_dsh 只复刻教学所需最小契约，真实 OS 沙箱、MCP 握手、Skill 渐进披露、调度租约等均为讲解机制、未落地实现（第 29 章 / 第 30 章自测题）。
- **工具链约束（第 0.1 章 / 第 0.2 章）**：tsconfig 用 `erasableSyntaxOnly` 禁止 enum、namespace、参数属性等需要编译产物的 TS 语法，`allowImportingTsExtensions` 允许源码直接写 `.ts` 后缀导入；`utils.ts` 的 `createId`（计数器递增、十六进制 4 位）、`resetIdCounter`、`now()`（固定时间戳 `2026-12-23T00:00:00.000Z`）、`pretty()`（JSON 美化）保证 demo 快照可重复、测试可断言；测试用 Node 内置 `node:test`，无框架、无模型 SDK、无第三方测试库。

## 1. 总装与组件地图

- **入口 / 装配函数 / 装配顺序**：
  - 装配入口 `createMiniDsh(options: { withBuiltins?: boolean } = {}): Promise<Context>`（runtime.ts，符号 `createMiniDsh`，第 0.4 章 / 第 1 章）。
  - 装配顺序（两步）：① `const ctx = Context.createRoot()` 创建根 Context（同时创建 EventBus 与 root Fiber，uid=0，状态 ACTIVE）；② `await ctx.plugin(corePlugin)`；③ 若 `options.withBuiltins !== false`，再 `await ctx.plugin(builtinToolsPlugin)`；最后返回 ctx。`createMiniDsh({ withBuiltins: false })` 只挂核心服务、不挂模型可见工具，适用于只测 Loop/服务的路径（第 0.4 章自测题）。
  - 插件挂载顺序（`Context.plugin`，context.ts，第 2 章 / 第 3 章）：`normalizePlugin` → disabled 直接返回空 disposer → 新建 Fiber（PENDING）→ 逐个 `inject` 依赖 `waitForService` → 状态 LOADING → `apply(childCtx, config)` → 返回值存为 pluginDisposer → 状态 ACTIVE 并发 `fiber:activated`；`apply` 抛错则 FAILED、`fiber.dispose()` 逆序清理后再抛出。
- **组件清单（名称 + 一句话职责）**：corePlugin 依次 provide 的 18 个服务（runtime.ts，第 0.4 章）：
  1. `systemPrompt`（SystemPromptService）：按 id 注册提示词片段，priority 升序渲染并做 `{{var}}` 插值（第 7 章）。
  2. `llm`（LLMService）：按 provider 名注册模型提供者，保存默认 provider/model，`complete` 时路由（第 10 章）。
  3. `sessions`（SessionRegistry）：按 id 存取 Session，追加式事件日志与会话投影（第 6 章）。
  4. `tools`（ToolRegistryService(ctx)）：工具注册表 + 执行管线（pre-execute / 审批 / execute / post-execute）（第 8 章）。
  5. `sandbox`（SandboxService）：三档写权限策略与路径规范化（第 13 章）。
  6. `fs`（VirtualFS）：内存文件表，读写删除前过沙箱断言（第 11 章）。
  7. `shell`（ShellService）：独占型 Shell Executor 调度（第 4 章 / 第 12 章）。
  8. `terminals`（TerminalService）：按 id 维护命令行的最小 PTY 模拟（第 12 章）。
  9. `memory`（MemoryService）：KV 记忆 + 字符预算压缩判定与摘要生成（第 14 章）。
  10. `planning`（PlanningService）：Goal / Plan / Todo 内存状态（第 16 章）。
  11. `subagents`（SubagentRegistry）：子代理 Provider 注册表，按名分发（第 18 章）。
  12. `skills`（SkillService）：技能 Map 注册与按需读取（第 22 章）。
  13. `mcp`（MCPClientService）：进程内 MCP server 定义表、工具与资源发现（第 23 章）。
  14. `profiles`（ProfileLoader）：插件工厂表与 Profile 条目挂载（第 5 章）。
  15. `jobs`（JobService）：后台任务最小状态机（第 17 章 / 第 21 章）。
  16. `rpc`（RPCGateway）：方法名到处理函数的 Map，call 标准化成功/失败结果（第 20 章 / 第 24 章 / 第 27 章）。
  17. `computer`（ComputerUseService）：已审批 Computer Use 动作记录与风险描述（第 25 章）。
  18. `agentLoop`（AgentLoop(ctx)）：运行脊柱，编排模型请求与工具执行（第 9 章）。
  - 另有 `builtinToolsPlugin`（名 `mini-dsh-builtin-tools`，inject `['tools','fs','skills']`）把底层服务包装成 5 个模型可见工具（第 4 章 / builtins.ts）。
  - 辅助结构：`Context` / `Fiber` / `EventBus` / `ProfileLoader` / `VirtualFS` 等运行时设施（第 2 章 / 第 3 章 / 第 5 章 / 第 11 章）。
  - 导出门面 `index.ts` 依次 `export *` 25 个模块（types、utils、events、fiber、context、session、prompt、tools、llm、sandbox、fs、shell、approval、memory、planning、subagents、skills、mcp、profile、jobs、rpc、computer、loop、builtins、runtime），便于外部按需导入（第 0.4 章）。
- **一句话总结"它怎么被拼起来"**：根 Context 先挂 corePlugin 把 18 个服务经 `provide` 写入根服务表并发事件，再由 builtinToolsPlugin 作为 Consumer 把 fs/skills 等包装成工具；Loop 只从 Context 取 `llm` 与 `tools`，替换 Provider 时 Loop 不改（第 0.4 章 / 第 1 章自测题）。

## 2. 模型接入

- **Provider 抽象 / 支持的供应商**：
  - 抽象接口 `LLMProvider`（types.ts）：`name: string`、`models: string[]`、`complete(messages: ChatMessage[], tools: ToolDefinition[], options?): MaybePromise<LLMResponse>`（第 0.2 章 / 第 10 章）。
  - mini_dsh 内置实现 `ScriptedLLMProvider`：确定性假模型，按脚本游标逐次返回固定响应，离线、无 API Key、可快照（第 10 章）。教程未列出真实供应商名单；真实口径中 base 包依赖含 `dsh-llm-deepseek`、`dsh-llm-pi-ai`、`dsh-llm-retry`、`dsh-credentials-local` 等（base 包 package.json，教程正文未展开）。
- **流式 / 工具调用格式**：
  - 消息格式 `ChatMessage`：`role: 'user'|'assistant'|'system'|'tool'`、`content: string`，可选 `toolCallId`、`toolName`、`toolCalls: ToolCall[]`（types.ts，第 0.2 章）。
  - 工具调用 `ToolCall`：`id`、`name`、`arguments: Record<string, unknown>`；模型响应 `LLMResponse`：`content`、可选 `toolCalls`、`usage { inputTokens, outputTokens }`、`provider`、`model`（types.ts，第 0.2 章 / 第 10 章）。
  - 教学内核未实现流式（SSE / 增量文本）；`complete` 一次性返回完整 `LLMResponse`。
- **回退链 / 重试 / 凭据**：
  - mini_dsh：`LLMService.register` 同名 provider 抛错；首个注册者成为默认；dispose 时若删的是默认 provider，切到剩余列表第一个或清空；`setDefault(provider, model)` 校验 provider 与 model 均存在，否则抛 `Provider 不存在` / `模型不存在`；`complete` 在 `options.provider` 指定时用指定值（model 缺省回退默认 model），否则用默认选择；无默认 provider 抛 `尚未注册 LLM Provider`，provider 查不到抛 `Provider 不存在`（llm.ts，第 10 章）。
  - 重试、超时、用量统计、凭据解析、请求目的声明：教程在第 10 章列为"模型治理还包括"的真实议题，**教学内核未实现**；真实 base 包有 `dsh-llm-retry`、`dsh-credentials-local`、`dsh-timeout-policy` 等对应包（base 包 package.json）。
  - `ScriptedLLMProvider` 的 cursor 只增不减，超出脚本长度后重复最后一条响应；`usage` 缺省回退 `{ inputTokens: 0, outputTokens: 0 }`，`model` 取 `models[0]`（llm.ts，第 10 章）。
- **模型配置在哪**：mini_dsh 配置在代码内：`LLMService` 内存 Map 保存 `defaultSelection { provider, model }`；Loop 每轮渲染系统提示时取 `llm.getDefault()?.model ?? 'scripted-model'`（loop.ts，第 9 章）。教程未涉及配置文件（yaml/json）声明模型的机制。

## 3. 主循环（Loop）

- **名称与入口**：`AgentLoop`（loop.ts，第 9 章）；构造注入 `ctx: Context`；入口 `async run(session: Session, userText: string): Promise<AgentRunResult>`。
- **一次 turn / step 的步骤序列**（loop.ts，第 9 章 run()）：
  1. `session.append('turn/start', { input: userText })`；
  2. `session.append('user/message', { content: userText })`；
  3. 取 `systemPrompt` 服务，存在则 `render({ cwd: '/workspace', model: 默认模型 ?? 'scripted-model' })`，追加 `system/message`；
  4. 进入 `while (iterations < maxIterations)` 循环：`deriveMessages()` 投影消息 → 若 `memory.shouldCompact(messages)` 为真，`memory.compact` 后追加 `compaction/summary` 事件并重新投影 → 取 `tools` 服务与 `llm` 服务（缺 `llm` 抛 `缺少 llm 服务`）→ `llm.complete(messages, tools.list() ?? [])`；
  5. `iterations += 1`，追加 `assistant/message { content, toolCalls: response.toolCalls ?? [] }`；
  6. 无工具调用则 `break`；有调用则逐条：追加 `tool/call { toolCallId, name, arguments }` → `executeTool(call)`（委托 `tools.execute`，缺 `tools` 抛 `缺少 tools 服务`）→ 追加 `tool/result { toolCallId, toolName, content, isError }`；
  7. 若 `iterations >= maxIterations`，置 `finish = 'max_iterations'`；
  8. 循环结束追加 `turn/end { iterations, finish }`；无响应抛 `Agent Loop 未获得模型响应`；返回 `{ sessionId, finalText, response, iterations, finish }`。
- **停止条件 / 最大轮次 / 中断点**：
  - 硬上限 `maxIterations = 6`（loop.ts 私有字段，第 9 章）。
  - 结束标志 `finish: 'stop' | 'max_iterations'`：`stop`＝模型无工具调用自然收尾；`max_iterations`＝最后一轮仍发起工具调用、被迭代上限截断（第 9 章术语卡）。
  - 中断点：审批拒绝（工具主体不运行，结果以 isError 回灌下一轮）；工具异常在默认执行器内标准化为 isError；Loop 本身**未在 executeTool 外层再 catch 一次**，属生产加固点（第 8 章 / 第 9 章自测题）。
- **与别家不同的地方**：Loop 不直接 new 模型和工具，只从 Context 取 `llm.complete` 与 `tools.execute`；模型 / 工具可独立替换，测试里可注入脚本模型（第 0.4 章自测题 / 第 9 章）。压缩在每轮请求前发生，且投影以 `system` 摘要开头；压缩点必须落在完整 exchange 边界，否则严格 API 会因孤立 tool 消息拒绝请求（第 9 章）。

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

## 5. 中断与恢复

- **检查点 / 恢复机制**：教程未涉及专门的 checkpoint 实现。最接近的机制：① 追加式事件日志可完整重建模型曾看到的上下文，回放即按 `Session.events` 顺序重放（第 6 章 / 第 28 章）；② `Session.fork(id, inheritedEventCount = this.events.length)` 复制前 N 条事件并对 payload 做 `structuredClone`，避免父子共享可变对象（session.ts，第 6 章 / 第 19 章）。真实口径有 `dsh-session-checkpoint-policy` 包（base 包 package.json）。
- **中断类型（审批中断 / 工具中断 / 崩溃）**：
  - 审批中断：`ApprovalService.request` 返回 false 时，工具主体不运行，结果 `用户拒绝审批`（isError）（第 8 章 / 第 15 章）。
  - 工具中断：`tools/pre-execute` 置 `denied` 可拦截；审批后参数被改，默认执行器拒绝执行（第 8 章）。
  - 崩溃恢复：**教学版未实现**；JobService 无持久化，进程重启后任务状态丢失（第 17 章）。
- **恢复的关键条件**：教程未给出崩溃恢复条件；跨进程子代理恢复时须把选定事件投影成消息再序列化，不能把内部事件对象直接丢给外部（第 19 章）。任务调度的崩溃恢复、重复触发、并发重入、失败重试与租约均列为生产待补边界（第 17 章）。

## 6. 系统提示装配

- **分层 / 来源（base、developer、AGENTS.md、skills 目录、环境上下文…）**：
  - mini_dsh 由 `SystemPromptService`（prompt.ts，第 7 章）按 id 注册提示词片段；插件可分别贡献 persona、工作目录、Plan Mode、技能说明并按优先级组合。
  - 变量插值：`render(variables)` 把片段中 `{{var}}` 替换为传入值；Loop 每轮传入 `{ cwd: '/workspace', model: 默认模型名 }`（loop.ts，第 9 章）。
  - 教程未涉及 AGENTS.md / MEMORY.md 等文件来源，也未区分 base/developer 分层；Skill 目录块注入在教学版缺失（第 22 章）。
- **静态 vs 动态 / 缓存稳定性的处理**：
  - 片段冲突时没有结构化合并，只是字符串拼接；优先级相同则注册顺序取决于 Map 插入顺序（prompt.ts，第 7 章）。
  - 系统提示每轮都 append 新事件而不是覆盖第一条：会话日志只追加，模型每轮看到的 system 是什么必须可审计；覆盖会丢失历史版本（第 7 章自测题）。
  - 变量未提供时 interpolate 保留原 `{{key}}` 占位符、不抛错，缺失变量会在输出中可见，也可能把占位符发给模型（第 7 章自测题）。
- **具体文件或函数**：`prompt.ts` / `SystemPromptService.register(id, content, priority = 100)`（同名 id 抛 `系统提示词片段 ${id} 已存在`，返回删除函数）、`render(variables)`、`list()`（返回 `{ id, priority }[]`）；渲染按 `priority` 升序、空行连接。

## 7. 上下文压缩（Compaction）

- **触发条件（阈值 / 比例 / 窗口）**：`MemoryService.compactionThreshold = 500`（字符预算，模拟 token 预算）；`shouldCompact(messages)` 为全部消息 `content.length` 之和 **> 500** 即触发（memory.ts，第 14 章）。
- **保留窗口 / 摘要位置 / 二次压缩**：
  - `compact(messages)`：先筛出已有 `role === 'system'` 且 content 以 `历史摘要：` 开头的消息，去掉前缀后作为 previousSummaries；再筛所有 `user` 消息拼接为用户主题；合并为 `summary`；`retained = messages.slice(-2)`（最后两条）（memory.ts，第 14 章）。
  - 压缩事件追加为 `compaction/summary`；投影时该摘要作为 system 消息置于最前，其后事件重新投影（第 6 章 / 第 9 章）。
  - 二次压缩：本版已把上一轮"历史摘要："system 消息并入新摘要，避免连续压缩逐轮丢信息；旧实现只筛 user 消息，旧摘要会被丢掉（第 14 章自测题）。
- **历史落盘 / 驱逐策略**：原始事件仍保留在 Session.events，压缩只改变投影、不删除历史（第 14 章）；无落盘、无驱逐；`retained` 字段当前未被 AgentLoop 消费，属教学演示字段（第 14 章自测题）。
- **真实口径 vs 教学简化**：Spill（超大工具输出外置）在教学内核**未实现、只讲机制**：真实实现把全文写到会话目录/临时文件，stub 保留头尾、行数与路径，模型用 read_file/grep 回读；分工是 Spill 针对单个大工具输出、Compaction 针对累计历史，顺序应先 spill 再在下一轮请求前 compact（第 14 章）。真实 base 包有 `dsh-spill-local`、`dsh-spill-policy`、`dsh-compact-basic`、`dsh-compact-tool-result-prune`、`dsh-token-meter`（base 包 package.json）。

## 8. 工具输出治理

- **截断 / 落盘 / spill / 预算**：mini_dsh 未实现输出截断、落盘 spill 或输出预算；工具结果原样进入 `tool/result` 事件并投影为 tool 消息（第 8 章 / 第 14 章）。Spill 机制见第 7 节（第 14 章）。
- **具体阈值与函数**：
  - 注册表 `ToolRegistryService`（tools.ts，第 8 章）：`register(tool)` 同名抛 `工具 ${name} 已注册`，并用 `ctx.effect` 登记删除 Map 项的清理；`get/list/schemas`；`schemas()` 只导出 `name/description/inputSchema`，不泄露 execute 实现。
  - 执行管线 `execute(call: ToolCall)`：查表 → `tools/pre-execute` waterfall → 检查 `payload.denied` → 审批 → `tools/execute` waterfall → 无 result 报 `工具未返回结果` → `tools/post-execute` waterfall → 返回 `postPayload.result ?? payload.result`。
  - 默认执行器（构造函数内 effect 注册，监听器名 `default-tool-executor`）：审批通过时 `approvedArgs = structuredClone(payload.args)`；执行前比对 `JSON.stringify(approvedArgs)` 与 `JSON.stringify(args)`，不一致返回 `工具参数在审批后被修改，拒绝执行`（isError）；`tool.execute` 抛错转 `工具执行失败：${message}`（isError）。
- **目的与代价**：目的是把失败标准化为 isError，让 Loop 能把失败作为下一轮模型上下文；代价是 `post-execute` 可改写结果，模型看到的可能不是工具真实输出，审计基线必须保留原始 result 并记录改写者——本教学版未单独存 originalResult，生产应补（第 8 章）。

## 9. 记忆

- **项目记忆文件（AGENTS.md / MEMORY.md / USER.md …）**：教程未涉及任何项目记忆文件；mini_dsh 只有 `MemoryService` 内存 KV（memory.ts，第 14 章）。
- **会话记忆 / 跨会话检索（FTS5 / session_search / 长期记忆）**：`remember(key, value)` / `recall(key)` / `entries()`；无跨会话检索、无 FTS5 / SQLite 全文搜索；会话内历史即 Session 事件日志（第 14 章 / 第 28 章）。真实口径有 `dsh-session-query-sqlite` 等包（base 包 package.json）。
- **写入机制（审批 / 冲突更新 / 有界大小）**：KV 直接 `set`，无审批、无冲突更新策略、无大小上限（memory.ts，第 14 章）。
- **代价**：纯内存、无持久化；压缩摘要依赖字符预算而非真实 token 计量；`retained` 未接线（第 14 章）。

## 10. 工具注册与执行管线

- **注册表 / 工具定义 schema**：
  - `ToolDefinition`（types.ts）：`name`、`description`、`inputSchema: Record<string, unknown>`、`execute(args: Record<string, unknown>, ctx?): MaybePromise<ToolResult>`。
  - `ToolResult`：`content: string`、`isError?`、`metadata?`。注册表为 `Map<string, ToolDefinition>`，同名快速失败（第 8 章）。
- **执行管线（校验 → 权限 → 钩子 → 执行 → 结果包装）**（tools.ts，第 8 章）：
  1. 查表：找不到工具返回 `工具不存在：${name}`（isError）；
  2. 构造 `payload { tool, args: call.arguments }`；
  3. `tools/pre-execute` waterfall：可改写参数、可置 `denied`/`reason` 拒绝；
  4. 权限/审批：若存在 `approval` 服务，`approval.request(tool, payload.args)`——审批必须看到 pre-execute 改写后的最终参数；拒绝返回 `用户拒绝审批`；通过则 `approvedArgs = structuredClone(payload.args)` 冻结快照；
  5. `tools/execute` waterfall：默认执行器比对参数快照、调 `tool.execute(args, ctx)`、捕获异常转 isError；
  6. `tools/post-execute` waterfall：可改写结果；
  7. 结果包装：缺 result 报 `工具未返回结果`；最终返回 post 处理后的 result。
- **错误包装 / 幂等 / 并发**：错误统一标准化为 `isError: true` + 文本 content；教程未涉及工具幂等声明与并发执行策略；工具逐条串行执行（Loop 内 `for...of`，第 9 章）。
- **内置工具数量 / 名称**：内置 5 个（builtins.ts，第 4 章）：`echo`（原样返回 text）、`read_file`（读虚拟 FS，错误 isError）、`write_file`（写虚拟 FS，回 `已写入 ${path}`）、`list_files`（按 prefix 列文件，空则 `空`）、`load_skill`（按 name 取 instructions，取不到 `技能不存在：${name}` isError）。`builtinToolsPlugin` inject `['tools','fs','skills']`。

## 11. MCP

- **传输（stdio / HTTP / socket）**：教学占位 `MCPClientService`（mcp.ts，第 23 章）只在进程内 Map 存 server 定义，**没有握手、超时、断线重连与清单刷新**。真实 MCP 传输：stdio、HTTP/SSE；协议为 JSON-RPC（第 23 章术语卡）。
- **配置与发现 / 按需暴露 / 资源**：
  - `MCPServerDefinition`（types.ts）：`name`、`tools: ToolDefinition[]`、`resources?: Array<{ uri: string; content: string }>`。
  - 方法：`connect(server)` 同名抛 `MCP Server 已连接：${name}`，返回移除函数；`listTools()` 返回 `{ server, name }[]`；`readResource(uri)` 按 uri 找 content，找不到抛 `MCP 资源不存在：${uri}`；`listServers()` 返回名称数组（mcp.ts，第 23 章）。
  - 教学版 MCP 工具**不会自动注册进模型工具列表**：需上层适配成 ToolDefinition 并注册、做权限过滤（第 23 章自测题）。
- **会话池 / 超时 / 权限**：教学版未实现连接生命周期、会话池、超时取消与资源权限控制；真实客户端至少要 initialize → initialized 通知 → tools/list / resources/list，带协议版本协商与超时；`tools/listChanged` 后防抖刷新；stdio 子进程退出清理其工具并标记错误；HTTP/SSE 断线重连与请求 id 匹配；资源按 uri 做权限控制，server 能力声明做供应链审查（第 23 章）。
- **真实口径 vs 教学简化**：RPCGateway 与 MCPClientService 是"接缝形状"占位，不是 ACP/Codex/Claude Code 真实实现（第 20 章）。真实 base 包 MCP/外部生态对接由各子代理与工具包承担（base 包 package.json）。

## 12. Skill

- **SKILL.md 格式 / frontmatter**：教学版 `SkillDefinition`（types.ts）：`name`、`description`、`instructions`、`metadata?`；**不校验 frontmatter**，skills.ts 本身也不生成系统提示目录（第 22 章）。
- **发现路径 / 来源优先级**：教程未涉及技能目录扫描、文件路径与来源优先级；`SkillService` 只有 `register/get/list` 三个方法（第 22 章）。
- **渐进披露 / 目录预算 / 按需加载**：概念上"常驻只有目录（名字+描述），正文在模型调用 `load_skill` 时按需加载"；教学版只实现 Map 注册与加载，**缺目录块注入、缺发现路径与优先级、缺 frontmatter 校验与 name 唯一性治理、缺加载后会话内去重与 pinned 机制、缺按 policy 屏蔽**（第 22 章）。
- **自写技能 / 自进化 / Curator（如有）**：教程未涉及自写技能、技能自进化或 Curator 机制。

## 13. 执行环境与沙箱

- **Shell / PTY / 文件系统**：
  - Shell：`ShellService` 独占型调度，`setProvider` 已有 provider 抛 `Shell Provider 已存在，请先卸载旧 Provider`，返回 disposer 按名字清空；`getProviderName()`；`execute(command)` 无 provider 抛 `尚未注册 Shell Provider`（shell.ts，第 4 章 / 第 12 章）。
  - 教学执行器 `VirtualShellProvider`（name `virtual-shell`）基于 VirtualFS，按空格切命令，只支持 `pwd`（stdout `/workspace`）、`echo`、`ls`、`cat`；未知命令返回 `exitCode 127` 与 stderr `命令不存在：${binary}`；不解析引号、管道与重定向（shell.ts，第 12 章）。
  - PTY：`TerminalService` 用 `Map<string, string[]>` 保存逐行输入，`open/write/read`；write 无会话抛 `终端不存在：${id}`；不代表真实伪终端（第 12 章）。
  - 文件系统：`VirtualFS`（fs.ts，第 11 章）内存 Map，`FileRecord { path, content, modifiedAt }`；read/write/delete 先过沙箱断言；`list(prefix = '/')` 只按 `path.startsWith(prefix)` 过滤；初始文件 `/workspace/README.md`（content `# mini_dsh workspace`）。
- **沙箱后端 / 档位（如 Seatbelt、Landlock、三档权限…）**：三档 `SandboxMode`（types.ts / sandbox.ts，第 13 章）：`read-only`（禁止写入）、`workspace-write`（只允许写工作区）、`danger-full-access`（放开路径限制）。构造默认 `mode = 'workspace-write'`、`workspaceRoot = '/workspace'`，root 经 `posix.resolve` 规范化。
- **路径边界 / 网络策略**：`normalize` 要求绝对路径（否则抛 `非法路径：${path}`），再 `posix.resolve`；`isInsideWorkspace` 用 `posix.relative(root, target)` 判断，相对路径不以 `..` 开头且非绝对路径才放行；`assertRead` 只做规范化；`assertWrite` 按模式拒绝。本版已修复早期 `startsWith(root)` 绕过：`/workspace-other/a`、`/workspace/../etc/passwd` 被拒，`/workspace/sub/../a` 规范化为 `/workspace/a` 放行。未覆盖符号链接（realpath）解析与大小写不敏感文件系统；教程未涉及网络策略（第 13 章）。
- **它是否做沙箱**：教学版**只做策略层**约束经过它的组件；子进程自己写文件、Shell 里执行 `rm` 拦不住，真实隔离必须靠 OS 级隔离（教程点名 bwrap / Landlock / 容器）（第 13 章）。`list(prefix)` 当前未做读权限检查，属教学简化，生产应在枚举接口复用读权限检查（第 11 章自测题）。

## 14. 审批与安全

- **审批流 / 决策类型（once / always / reject / ask…）**：`ApprovalService`（approval.ts，第 15 章）策略 `ApprovalPolicy` 三档：`always-allow`（直接 true）、`always-deny`（直接 false）、`ask`（从 FIFO `answers` 队列 `shift()`，无答案默认 `false`）。构造默认 `policy = 'ask'`；`enqueueAnswer(answer)` 入队；`request(tool, args)` 先记审计再按策略返回。
- **危险命令规则 / 权限规则引擎**：教学版无命令解析/前缀白名单；教程指出模型可能把 `rm -rf build` 改成 `rm -fr build`、换 shell 工具或拆多条命令，规则应对命令做语义解析/前缀白名单、同类工具统一策略、限制可用工具集，并把拒绝原因作为工具错误回传（第 15 章）。
- **HITL 中断与恢复**：审批位于 pre-execute 之后、tools/execute 之前；拒绝时工具主体不产生副作用；审批通过后参数以 `structuredClone` 冻结，默认执行器执行前比对，防 `tools/execute` 瀑布二次改参（第 8 章 / 第 15 章）。并发 ask 时 FIFO 答案会错配到别的请求，生产必须按 request id 关联 responder（第 15 章自测题）。
- **提示注入 / 安全边界（若有专门章节）**：教程未设专门提示注入章节；安全边界议题包括：外部进程权限继承须显式定义、不能默认放行（第 18 章 / 第 20 章）；Computer Use 动作未审批不入记录（第 25 章）；自修改插件运行在主进程同权限下，必须限制可写目录、代码审查、进程隔离、回滚与签名（第 26 章）。
- **审计字段缺口**：教学版 `requests` 只存 `{ tool, arguments }`；最小审计字段至少应有 sessionID、request id、时间戳、决策结果、拒绝原因、审批人/来源（第 15 章术语卡 / 自测题）。

## 15. 任务规划

- **规划机制名称（TodoList / Goal / Plan / todo 工具…）**：`PlanningService`（planning.ts，第 16 章）三部分：`goal?: string`（长期方向）、`plans: Plan[]`（`{ id, markdown, approved }`）、`todos: TodoItem[]`（`{ id, title, status }`）。方法：`setGoal`、`addPlan(id, markdown)`（初始 `approved=false`）、`approvePlan(id)`（找不到抛 `计划不存在：${id}`）、`listPlans`、`addTodo(id, title)`（初始 `status='pending'`）、`updateTodo(id, status)`（找不到抛 `待办不存在：${id}`）、`listTodos`。
- **是否有默认规划**：Loop 不自动生成 Plan/Todo；规划状态由服务内部维护，工具调用不强制经过规划（第 9 章 / 第 16 章）。
- **计划闸门 / 完成判定**：教学版**没有把 Plan 闸门接到工具执行管线**：即使 plan 未批准，工具也不会自动被拦；真实 DSH 计划闸门会在 pre-execute 检查是否存在已批准计划。Todo 也没有每轮重写/无进展检测，模型可长期占位 in_progress；生产要把 approved 作为工具执行前置条件，并对 todo 变化做无进展计数熔断（第 16 章）。

## 16. 子智能体与委派

- **机制名 / 内置 subagent 列表**：`SubagentRegistry`（subagents.ts，第 18 章）注册表型服务；`SubagentProvider` 契约 `name + run(task, options)`；教学实现 `InProcessSubagentProvider` 把 runner 函数包成 Provider。
  - **真实 DSH 六类 Provider**（第 18 章术语卡）：进程内 **spawn**、**fork**、**dsh SDK**、**ACP**、**Codex**、**Claude Code**；教学版只实现进程内 spawn/fork 的抽象。真实 base 包含 `dsh-subagent`、`dsh-subagent-spawn`、`dsh-subagent-fork`、`dsh-subagent-claude-code`、`dsh-subagent-codex`、`dsh-subprocess-local`（base 包 package.json）。
- **隔离 vs fork / 上下文继承**：
  - `spawn`：隔离执行单元，不继承父事件，只带任务描述，上下文干净（第 19 章）。
  - `fork`：继承父会话前 `inheritedEventCount` 条事件（`structuredClone` 深拷贝 payload）；默认全量复制，风险是子上下文包含父全部工具输出与历史，token 成本高且敏感数据外泄（第 19 章）。
- **预算（并发 / turn / 超时）**：教学版不规定跨进程审批归属、超时与取消传播；跨进程接入必须对齐：上下文继承范围、cwd/沙箱、权限与审批归属、超时取消、结果格式与错误映射、生命周期清理（第 18 章自测题）。生产建议父进程代答审批（保留统一审批 UI 与审计）或子运行时自带策略，无人应答一律拒绝（第 18 章）。
- **结果契约 / 回灌**：`SubagentResult` 由 runner 返回；注册表 `run(providerName, task, options)` 查不到抛 `子代理 Provider 不存在：${providerName}`，否则调 `provider.run`；`list()` 返回 provider 名数组（第 18 章）。

## 17. 多代理协作 / 协议 / 前端接入

- **Agent Teams / Workflow / agent registry / message board / ACP / SDK**：
  - mini_dsh **没有真正的 Workflow 调度器**：`JobService` 只管单任务状态，`SubagentRegistry` 只管按名找执行者；Agent Teams 仅用 JobService + SubagentRegistry 表达任务与执行者分离（第 21 章）。
  - 真实议题（教程口径）：Workflow 把子任务按依赖/阶段编排成执行图；Agent Teams 需身份、通信、发现、中断、收件箱等待；子任务失败应把下游标记 blocked/cancelled 并传播取消；结果汇总需保留来源（第 21 章）。
  - 协议面：ACP、Codex、Claude Code、dsh SDK（第 20 章）；headless、JSON-RPC、Python SDK（第 24 章）。
- **前端（TUI / Web / Gateway 平台适配器数量）**：教程未给前端适配器数量；形态覆盖 Web UI、headless、JSON-RPC SDK、Python SDK（第 24 章）。Host/Client 分层：Host 持有运行时与服务，Client 通过 RPC/事件订阅展示与操作；`Typert RPC` 是真实 DSH 的类型安全远程调用层，提供类型安全远程调用与接口生成、减少手写协议映射错误；教学版用 RPCGateway 方法表近似（第 27 章）。RPCGateway 方法名与参数无 schema 校验，错误只有字符串、没有错误码，也无鉴权/租户隔离；且无订阅/推送通道，事件流、断线重连、会话隔离均未实现（第 24 章 / 第 27 章）。

## 18. 调度与后台任务

- **Cron / Schedule / Jobs / 后台运行**：`JobService`（jobs.ts，第 17 章）内存 Map 存 Job；`create(id, task, schedule = 'manual')` 初始 `queued`；`run(id)` 置 `running`、写 `result = 已执行：${task}`、直接变 `done`（无 await 真实工作）；`cancel(id)` 任何状态直接改 `cancelled`（含已 done 任务）；`list()` 返回全部。Job 生命周期：`queued → running → done / cancelled`。
- **无人值守的安全边界**：教学版未实现持久化、崩溃恢复、重复触发与并发重入；生产调度要补：取消能中断运行中的执行（AbortSignal/进程组 kill）、终态任务不允许再取消或改状态、同 job 并发触发用锁/租约防重入并定义 overlap 策略（跳过或排队）、失败区分可重试与永久错误、带退避重试与最大次数、状态持久化以便重启恢复（第 17 章）。教程未涉及 Cron 表达式或定时触发器。

## 19. 可观测、回放与评测

- **日志 / 轨迹 / 快照 / VCR / 诊断**：
  - 回放：按 `Session.events` 顺序重放，重建消息与工具调用（第 28 章）。
  - 泄漏诊断：`EventBus.snapshot()` 返回各事件监听器数量；某事件监听器数量随多次挂载/卸载持续增长，说明有插件未清理 effect（第 28 章）。
  - 排障路径：先按 session 回放事件，定位模型看到哪些消息、哪个工具返回错误、哪条 Hook 改写结果；再对照监听器数量与 Fiber effects 检查泄漏（第 28 章）。
  - 教学版**无持久化存储、无指标聚合（token/时延/失败）、无全文检索**；生产需把事件落到可查询存储（带 session/时间/类型索引）并对敏感字段脱敏（第 28 章）。
- **教学工程的验收口径（demo 数、快照数、测试数）**：**16 个独立 demo + 1 个 Capstone 长任务；49 项 node:test 测试全部通过；17 份快照 `--check` 全过**（第 29 章 / README）。新增覆盖 6 类：沙箱绕过、工具异常、参数改写、审批后 tools/execute 改参拒绝、finish 标志、连续压缩保留旧摘要（第 29 章）。命令：`npm test`、`npm run check`、`node demos/run_all.mjs`、`node demos/run_all.mjs --check`、`node demos/run_all.mjs --write`（附录 B / package.json）。

## 20. 扩展机制

- **扩展点（插件 / middleware / hooks / 扩展 API）**：
  - **插件单元**：`Plugin` 可为 `PluginDefinition`（`id?/name?/disabled?/config?/inject?/provide?/apply(ctx, config)`）或插件函数；经 `ctx.plugin(plugin, config?)` 挂载（types.ts / context.ts，第 0.2 章 / 第 3 章）。
  - **服务接缝**：`provide(name, value)` 写根服务表并发 `service:provided`，重复 provide 同名抛错；`get/has` 沿 parent 链查找；`provide` 返回的 disposer 在 Fiber 卸载时删除服务并发 `service:disposed`（第 2 章）。
  - **事件 Hook**：`ctx.on(event, listener, prepend?)` 把监听器登记到 Fiber effect；五种分发语义可选（第 3 章 / 第 0.3 章）。
  - **Profile / Bundle**：`ProfileLoader.register(name, plugin)` 挂工厂；`mount(ctx, profile)` 按 entries 顺序 `ctx.plugin`，缺失工厂抛 `Profile 引用了未注册插件：${entry.plugin}`；entry 可覆盖 id、disabled、config（第 5 章）。
  - **注册表型扩展**：工具、子代理、技能、MCP server 均按名字 Map 注册、可动态增删；Shell/终端为独占型（第 4 章）。
- **自修改边界（如有）**：**Creator Mode**：Agent 可新增插件、调整配置或扩展工具；自修改本质是高风险写操作（第 26 章）。可逆性依赖 effect：新插件注册的监听器/服务/定时器都要登记，卸载时 Fiber 逆序回收；绕过 `ctx.effect` 自己 `setInterval` 或 `bus.on`，卸载后仍会运行，自修改就不可逆。开放自修改前至少需：代码审查/签名、低权限或容器运行、可写路径限制、网络出口控制、回滚与审计；教程未实现真正的 `cordis_*` 工具或沙箱编译，只用 ProfileLoader + createMiniDsh 示意配置驱动能力（第 26 章）。

## 21. 文档口径 vs 源码口径（冲突清单）

> 以下逐条列教程明确标出的"文档/旧说法 vs 本版源码"差异；裁定以教程当前源码为准。

1. **审批参数口径（第 8 章 tools.ts）**：旧版 execute 误传原始 `call.arguments` 给 approval 与 `tools/execute`，出现"审批的是 A、执行的是 B"；本版已改为把 `payload.args`（pre-execute 改写后的最终参数）传给审批与执行管线。**裁定：以源码 `execute` 当前实现为准。**
2. **连续压缩旧摘要口径（第 14 章 memory.ts）**：旧实现 `compact` 只筛 user 消息，上一轮"历史摘要："system 消息被丢弃，信息逐轮衰减；本版把已有摘要消息并入新摘要。**裁定：以本版 `compact` 为准。**
3. **retained 字段（第 14 章）**：`compact` 返回 `retained`（最后两条消息），但 AgentLoop 目前只消费 `summary`；文档若把 retained 描述为"已回灌上下文"属夸大。**裁定：retained 为教学演示字段，未接线。**
4. **ProfileLoader 事务性（第 5 章）**：文档直觉上"挂载失败应回滚"；源码当前实现**没有事务回滚**——中途某条 entry 失败，已 push 进局部 disposers 的插件仍激活，调用方拿不到返回数组就无法统一卸载；生产应 try/catch 逆序 dispose 已挂项后再抛错。
5. **路径校验口径（第 13 章 sandbox.ts）**：早期只做 `path.startsWith(root)`，可被 `/workspace-other/a`、`/workspace/../etc/passwd` 绕过；本版已用 `posix.resolve`/`posix.relative` 修复；但符号链接 realpath、大小写不敏感 FS 仍未覆盖。**裁定：策略层修复已落地，OS 级隔离未做。**
6. **FS 枚举校验（第 11 章 fs.ts）**：`list(prefix)` 教学版未做沙箱读检查，read-only 模式仍可枚举；文档若称"枚举同样受沙箱约束"不成立。生产需在 list/glob 层复用读权限检查。
7. **Plan 闸门（第 16 章 planning.ts）**：教程概念上有"计划闸门"，源码中 PlanningService 与 ToolRegistry **未接线**，未批准 Plan 不会拦截工具；真实 DSH 闸门在 pre-execute 检查已批准计划。**裁定：教学版闸门为概念占位。**
8. **Job 终态（第 17 章 jobs.ts）**：源码 `cancel` 可把已 done 任务直接改成 cancelled，历史被改写；生产应拒绝取消终态任务或只记录取消请求。
9. **外部运行时占位（第 20 / 23 章）**：RPCGateway、MCPClientService 只是接缝形状（method/params、ok/result/error），不是 ACP/Codex/Claude Code/真实 MCP 的实现；文档不得把占位当成完整桥接。
10. **RPC 同名方法覆盖（第 24 章 rpc.ts）**：`RPCGateway.register` 对同名方法**直接 set 覆盖、不报错**；后注册者静默替换先注册者，生产应禁止或显式版本化。
11. **Skill 完整性（第 22 章）**：教学版缺目录块、frontmatter 校验、发现路径、加载去重/pinned、policy 屏蔽；文档若按"完整渐进披露"描述需打折扣。
12. **Loop 兜底（第 9 章 loop.ts）**：工具异常已在默认执行器标准化为 isError；若自定义执行器替换默认执行器又抛错，Loop 当前不再外层 catch，属生产加固点。
13. **真实 DSH 版本边界（第 0.1 章）**：教程未在正文锁定 commit；真实包为 rc 系列且 Node 版本要求高于本机 Node 22；mini_dsh `engines.node >=22.6.0`，零依赖可离线。**裁定：版本差异以 reference_packages 与 package.json 声明为准。**

## 22. 可引用的数字与金句（每条 ≤30 字，附章号）

- 核心服务 18 个，由 corePlugin 一次性 provide（第 0.4 章）。
- 内置模型可见工具 5 个：echo/read_file/write_file/list_files/load_skill（第 4 章）。
- AgentLoop 硬上限 `maxIterations = 6`（第 9 章）。
- 结束标志 `stop` / `max_iterations`，二者不可混猜（第 9 章）。
- 压缩阈值 `compactionThreshold = 500` 字符（第 14 章）。
- inject 等待服务超时 `timeoutMs = 5000`（第 3 章）。
- 提示词片段默认 `priority = 100`（第 7 章）。
- 沙箱三档：read-only / workspace-write / danger-full-access（第 13 章）。
- 审批三档：always-allow / ask / always-deny，无答案默认拒绝（第 15 章）。
- Job 四态：queued / running / done / cancelled（第 17 章）。
- 真实六类子代理 Provider：spawn/fork/dsh SDK/ACP/Codex/Claude Code（第 18 章）。
- 事件总线五种分发：emit/parallel/serial/bail/waterfall（第 0.3 章）。
- 8 类会话事件；投影只落地 4 类消息（第 6 章）。
- 16 个 demo + 1 个 Capstone；49 测试；17 份快照（第 29 章）。
- 未知 Shell 命令退出码 `127`（第 12 章）。
- 万物皆插件：替换 Shell/模型/工具而不改 Loop（第 1 章）。
- 监听器不回 off，卸载后旧回调仍响应事件（第 3 章）。
- Hook 适合审计审批治理，不适合承载核心业务（第 5 章）。
- Spill 管单个大输出，Compaction 管整段历史（第 14 章）。
- 绕过 effect 的定时器/监听器，卸载后仍会残留（第 26 章）。

## 23. 一句话对照钩子（给写作章用）

- **总装**：根 Context 先挂 corePlugin 提供 18 个服务，再挂 builtinToolsPlugin 包装工具，Loop 只经服务契约取 llm/tools。
- **插件化**：Context 查服务、Fiber 管生命周期、effect 逆序回收，inject 按依赖图而非手工排序激活插件。
- **会话**：只追加不覆盖的事件日志是唯一事实源，投影成消息隔离存储格式与模型协议，fork 深拷贝前 N 条事件。
- **工具**：pre-execute → 审批 → execute → post-execute 四条瀑布，审批后参数快照比对防二次改参。
- **安全**：三档策略层沙箱 + 审批默认拒绝，OS 级隔离与命令语义白名单是教学版明确未做的边界。
- **生态与代价**：Profile/Bundle 数据化组装，RPC/ACP/MCP 均为接缝占位；插件化换来可替换性，代价是调用链、竞态、组合测试与供应链成本。
