# 第 1 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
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


<!-- ===== DeepAgents ===== -->
## 1. 总装与组件地图

- 入口 / 装配函数 / 装配顺序：
  - 入口：`deepagents.graph.create_deep_agent`（第2章「真实源码地图与 create_deep_agent 总装」）。
  - 装配步骤（真实口径，graph.py 主栈构造 L920–948、返回 L1024–1037，文件共 1046 行）：
    1. 参数归一化；2. 构造后端；3. 处理子代理规格；4. 构造主栈：`FilesystemMiddleware` →（有内联子代理时）`SubAgentMiddleware` → `_ParentNotifierMiddleware` → `create_summarization_middleware(model, backend)` → `PatchToolCallsMiddleware`；5. 随后追加 profile 额外中间件、Skills、提示缓存、Memory、HITL、内容与拒答保护、工具排除；6. 调用方传入的 `middleware` 合并到核心栈之后、尾部之前；7. 收集所有中间件 state_schema，识别私有字段并同步给 SubAgentMiddleware；8. 校验 profile 排除项都匹配到真实中间件，防止配置写错名字静默失效；9. `create_agent(...).with_config({"recursion_limit": 9999})`。
  - 顺序理由：文件系统尽早提供工具；子代理需共享后端与状态；摘要在每轮模型调用前判断；记忆放尾部避免破坏提示缓存前缀；工具排除必须放最后，防止被自定义中间件恢复（第2章）。
- 组件清单（名称 + 一句话职责，真实口径）：
  1. `FilesystemMiddleware`：提供默认文件工具并绑定权限规则（第2、23章）。
  2. `SubAgentMiddleware`：提供 `task` 工具，管理 isolated/fork 子代理（第13章）。
  3. `_ParentNotifierMiddleware`：父通知中间件（第2章主栈）。
  4. `SummarizationMiddleware`（`create_summarization_middleware`）：上下文摘要压缩与历史落盘（第9章）。
  5. `PatchToolCallsMiddleware`：补丁工具调用（第2章主栈）。
  6. `SkillsMiddleware`：扫描技能目录、注入系统提示目录、处理 pinned_skills（第16章）。
  7. `MemoryMiddleware`：读取 AGENTS.md、剥离 HTML 注释、注入 `<agent_memory>` 块（第18章）。
  8. `HumanInTheLoopMiddleware`：工具执行前中断等待人工审批（第21章）。
  9. `_ToolExclusionMiddleware`：按名称从模型可见工具中剔除工具（第23章）。
  10. `StateBackend / FilesystemBackend / CompositeBackend`：状态内 / 磁盘 / 前缀路由三类存储后端（第6、7章）。
  11. `TodoListMiddleware`：LangChain 提供的规划中间件，profile 级可选，非默认成员（第11章）。
  12. `RubricMiddleware`：最终答复自评与修订循环（第19章）。
  13. state_schema 合并与私有字段识别：汇总主状态与各中间件 schema，私有字段不向子代理传播（第5章）。
  14. MCP 工具适配：SDK 侧经 LangChain 工具接口接入，核心不含 MCP 服务器管理器（第24、25章）。
- 一句话总结「它怎么被拼起来」：`create_deep_agent` 按「文件 → 子代理 → 通知 → 摘要 → 补丁 → profile/技能/记忆/审批/排除」的顺序把中间件叠进 LangChain `create_agent`，后端协议与状态 schema 贯穿装配全程。
- 必需中间件与校验：`FilesystemMiddleware`、`SubAgentMiddleware` 等核心脚手架在 `_REQUIRED_MIDDLEWARE` 中单独声明，profile 排除它们会直接报错，避免产生残缺 Agent；装配末尾还会校验 profile 的排除项是否都匹配到真实中间件，防止配置写错名字静默失效；state_schema 收集后识别私有字段（名下划线开头或标记私有），不同步给子代理，避免父子状态串扰（第1章自测题；第2章；第5章）。
- 六层 Harness 划分：装配层（create_deep_agent 与 profile）、执行层（LangChain/LangGraph 循环与 DeepAgentState）、存储层（后端协议与 State/Filesystem/Composite 后端）、上下文层（摘要、输出卸载、技能渐进披露、记忆注入）、协作层（规划、isolated/fork 子代理）、治理层（权限、HITL、工具排除、Rubric 自评）；每层对应独立中间件或后端，可单独测试、替换（第1章「真实 DeepAgents 与教学源码逐段讲解」）。


<!-- ===== DSH / Cordis ===== -->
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


<!-- ===== OpenCode ===== -->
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


<!-- ===== DeerFlow ===== -->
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


<!-- ===== Codex CLI ===== -->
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


<!-- ===== Hermes Agent ===== -->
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
