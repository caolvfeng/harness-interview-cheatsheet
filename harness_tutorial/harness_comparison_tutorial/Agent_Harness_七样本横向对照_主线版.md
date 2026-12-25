# Agent Harness 七样本横向对照（主线版）

> 七样本：**PI Agent · DeepAgents · DSH / Cordis · OpenCode · DeerFlow · Codex CLI · Hermes Agent**
> 一句话：七家做的是同一件事——把一次模型调用组织成“多步、可控上下文、可调工具、可恢复、可扩展”的运行时。差别不在“有没有”，而在**责任怎么分、边界画在哪、代价谁来付**。

## 怎么读

- **第 0 章**先给三样东西：七家速览表、三个分水岭、四段 16 站主线。读完这三样，后面每一章你都知道它在总图里的位置。
- 以后每一站格式相同：**这一站解决什么（2–3 句）→ 七家对照表 → 看表结论（3–4 条）**。
- 不写类比、不写反例、不写自测；只讲差异、字段与取舍。单个产品的完整细节回到各自教程。
- **口径**：标“教学”的数字来自配套 `mini_*` 教学内核（同一机制的简化实现）；未标的是产品源码口径。

---

# 第 0 章 总览

## 0.1 七家速览（一张表）

| 样本 | 语言 · 形态 | 一句话定位 | Loop 归谁 |
|---|---|---|---|
| **PI**（pi-mono） | TypeScript · 可嵌入内核 + RPC/CLI | 最小内核：一个 `StreamFn` 接模型，双层 Loop 跑工具；默认只带 read / write / edit / bash 4 个工具，规划、子代理、审批全部外置给扩展 | 自研 `runAgentLoop` |
| **DeepAgents** | Python · SDK（LangChain 生态） | 把文件、子代理、摘要、技能、记忆、审批打成默认中间件栈，搭在 LangChain `create_agent` 上 | 借 LangGraph 图（LangChain） |
| **DSH / Cordis** | TypeScript · 插件化内核 | 万物皆插件：Loop 只做编排，能力全部经 Context 服务契约接入 | 自研 `AgentLoop` |
| **OpenCode** | TypeScript/Bun · CLI + Server SDK | 一条单调 `seq` 事件总线，TUI/Web/SDK 多前端共享同一份事件日志 | 自研 `SessionRunner` |
| **DeerFlow** | Python · Harness + 可部署平台 | 在 LangGraph 图上补齐 Gateway、沙箱、调度、子代理、审批等工程契约 | 借 LangGraph 图（worker） |
| **Codex CLI** | Rust · 终端编码代理 CLI | Op 提交队列 + EventMsg 事件流，五层纵深安全 + rollout JSONL 可回放 | 自研核心 Loop（core） |
| **Hermes** | Python · 常驻 agent 运行时 | 学习闭环：有界记忆 + FTS5 检索 + 自写技能 + Curator；Gateway 常驻、Cron 一等公民 | 自研 `run_conversation` |

> 版本基线：DeepAgents 0.7.37（langchain 1.7.1 / langgraph 1.3.5）；DeerFlow 2.3.0-dev @ `8466bb9`；Codex @ `6d81c1f`；Hermes @ `9286307`；PI / DSH / OpenCode 未锁 commit。

## 0.2 三个分水岭（后面所有差异的根）

**分水岭一：Loop 谁写。**

- 自研（PI、DSH、OpenCode、Codex、Hermes）：停止条件、中断点、压缩时机、审批挂起、落盘时序都握在自己手里（Codex 的卖点就是“时序可控”）。
- 借框架（DeepAgents、DeerFlow）：不写调度，直接用 LangGraph 的图 = loop；代价是 interrupt / checkpoint 必须按 LangGraph 的玩法（`Command(resume=…)`、checkpointer）。

**分水岭二：交付形态（按主形态归并）。**

> 归并口径：0.1 的"语言 · 形态"列如实写了双形态（PI 另有 RPC/CLI、OpenCode 另有 Server SDK），这里**只按主形态归一类**，不再单列。

- 嵌入库 / SDK（PI、DeepAgents、DSH）——只给接口，审批的人由宿主决定；
- 终端 CLI（Codex、OpenCode）——面对终端用户，审批弹窗、TUI 投影是产品的一部分；
- 平台 / 常驻运行时（DeerFlow、Hermes）——Gateway、多租户、消息平台、调度都要自己管。

**分水岭三：扩展观。**

- **中间件栈**（DeepAgents）：一列钩子按顺序包在模型调用外（`wrap_model_call` 洋葱）；
- **插件 + 服务契约**（DSH / Cordis）：能力注册进容器（`provide` / `inject`），用到时按名字查、等它就绪；
- **插件 + 有限登记面**（Hermes）：插件三来源（user / project / entry_point），但 `PluginContext` 只给五个登记面（register_tool / register_hook / register_command / select_memory_provider / select_context_engine），拿不到 agent 历史、模型与内部状态——不是全量服务契约，是"能力裁剪后的登记"；
- **事件钩子 / 注册表**（PI、OpenCode、Codex）：在某事件上插一手，或往注册表里塞一个工具。

## 0.3 几个会反复出现的词（先认脸）

| 词 | 一句话 |
|---|---|
| 中间件（middleware） | 按固定顺序包在模型或工具调用外面的钩子（`before_model`、`wrap_model_call`、`after_model`…） |
| 洋葱（wrap） | `wrap_model_call` 逆序包装：外层先进入、后退出，可同时改请求和响应 |
| waterfall（瀑布） | DSH 的事件分发方式：多个监听器串行传参，任一层可改写或短路 |
| provide / inject | 插件把能力按名字注册进容器（provide），别的插件按名字取用并等它就绪（inject） |
| steering（插话） | 用户在模型/工具执行途中补一句，到下一轮或 step 边界才被看见 |
| deferred 工具 | 先只暴露“搜索工具”，模型搜到哪个再把它提升为可调用工具（按需暴露） |
| lease（租约） | 定时任务多实例互斥：拿到租约的实例才执行，其余记 skipped |
| spill（溢出落盘） | 超长工具输出把头尾留下、中间写文件，返回里写明省略了多少行与文件路径 |
| VCR（录像回放） | 把一次模型请求/响应录成 tape，测试时重放，不真调模型 |
| checkpointer / rollout | 检查点（LangGraph 的状态存储）与逐步追加的轨迹文件（Codex 的 JSONL），用来恢复与回放 |

> 每一站表格的样本顺序固定：**PI → DeepAgents → DSH → OpenCode → DeerFlow → Codex → Hermes**，方便上下对照。

## 0.4 主线：四段 16 站（**部件参与顺序**，不是时间线）

> **先说明两件事**：这张表是"部件参与顺序"，不是"一次请求按时间走过的 16 步"。
> - **装配期就已发生**：第 1 站（装配时建初始 system 消息）与第 4 站（系统提示的拼装顺序）其实是同一件事的两个视角——第 4 站是把第 1 站里"取 systemPrompt"那一步展开细讲。
> - **loop 内反复触发**：第 5 站（压缩看 `tokens > 窗口 − reserve`）、第 6 站（输出超长才截）都不是"第 5 步做一次"，是在主循环里按条件反复出现。
> - **两头都在**：第 7 站记忆，一头在装配期（注入进系统提示），一头在运行期（agent 写、`session_search` 查）。
>
> 读法：**{1, 4} 装配期 → {2, 3} 每次交互 → {5, 6} loop 内按需 → {7} 贯穿 → {8, 9, 10} 工具被调用时 → {11, 12} 每次工具执行 → {13–16} 按需 / 工程面**。

| 段 | 站 | 这一站回答的问题 |
|---|---|---|
| **一、跑起来** | 1 装配与模型接入 | 一个 Agent 怎么被拼出来；换模型要改哪里 |
| | 2 主循环 | 一个 turn 里“模型 → 工具 → 模型”怎么转，谁决定停 |
| | 3 会话、事件与恢复 | 消息怎么存、事件怎么流、崩了从哪续 |
| **二、管上下文** | 4 系统提示装配 | 模型看到的第一句话由谁决定、按什么顺序拼 |
| | 5 上下文压缩 | 满了以后删什么、留什么、怎么摘要 |
| | 6 工具输出治理 | 长输出怎么不撑爆上下文 |
| | 7 记忆 | “记忆”到底指什么：项目约定、长期事实、用户画像、跨会话检索 |
| **三、用能力** | 8 工具注册表与执行管线 | 工具怎么定义、校验、执行、包装 |
| | 9 MCP | 外部工具怎么接进来、怎么暴露给模型 |
| | 10 Skill | 经验怎么写成可复用的“说明书” |
| | 11 执行环境与沙箱 | 命令跑在哪、边界在哪 |
| | 12 审批与安全 | 谁按下确认键；默认值站在哪一边 |
| **四、协作与工程** | 13 任务规划 | Todo / Plan / Goal 到底谁记、谁判完成 |
| | 14 子智能体与多代理 | 怎么委派、隔离还是继承 |
| | 15 常驻、定时与后台 | 谁有 cron / 后台任务 / 常驻网关 |
| | 16 扩展机制与可观测 | 怎么加能力；出问题怎么回放 |

---

# 第一篇 跑起来

## 第 1 站 装配与模型接入

**这一站解决什么**：从一个调用入口到“一个能跑的 Agent 对象”——各家靠什么函数把部件拼起来；以及模型这一侧的抽象边界（换模型要动哪里）。

| 样本 | 装配入口：怎么拼 | 模型接入的抽象 |
|---|---|---|
| **PI** | `Agent` 类构造函数：合并调用方与扩展工具 → 取 systemPrompt → 取 model → 建初始 system 消息并声明可见工具；循环另有 `runAgentLoop / runAgentLoopContinue` | 只有一个函数类型 `StreamFn = (model, request, options) => AsyncIterable<ProviderEvent>`；换掉它就从 Mock 切真实模型，Loop 一行不改；真实 pi-ai 把 40+ 供应商藏在其后 |
| **DeepAgents** | `create_deep_agent(model=…)` 按固定顺序叠中间件栈：核心栈 `Filesystem` → `SubAgent` → 父通知 → 摘要 → `PatchToolCalls` → 再追加 profile 的额外件（Skills、提示缓存、Memory、HITL、工具排除）；最后 `create_agent(...).with_config(recursion_limit=9999)` | 传 LangChain 聊天模型对象或模型名字符串；中间件用 `wrap_model_call` / `bind_tools` 改模型看得到的工具与提示 |
| **DSH** | `createMiniDsh()`：`Context.createRoot()` → 挂 corePlugin（一次 provide 18 个服务）→ 挂 builtinToolsPlugin | `LLMProvider{ name, models, complete(messages, tools, options) }`；Loop 经服务表取 `llm`，换 provider 不改 Loop |
| **OpenCode** | `createMiniOpenCode(options)`：建 EventHub/Router → 各 store/service → 注册 14 个原生工具 + 4 个 Code Mode 工具 → 注册 17 个 RPC 方法 | `Provider.complete(request)` 一个方法；模型元数据在 models.dev，wire 编码集中在 `packages/llm` |
| **DeerFlow** | `assemble_lead_agent(config)` 返装配结果（含 graph）；`make_lead_agent(config)` 是 LangGraph Server 的图工厂（等于 `.graph`） | `create_chat_model(name, …)` 工厂，映射到 ChatOpenAI / ChatDeepSeek / ChatAnthropic 的 Guarded 子类，带 fallback 解析 |
| **Codex CLI** | `createMiniCodex(options)`：EventLog → ThreadStore → ProviderRegistry → ToolRegistry → … → ThreadManager；只从 `index.ts` 统一出口 import | `ProviderRegistry.forModel` 按 models 列表匹配（含 `*` 即通配）；真实 `ModelClient` 每 turn 惰性建 WebSocket |
| **Hermes** | `AIAgent` 门面（`run_agent.py` 1645 行，14 个 mixin）；`run_conversation()` 返结构化结果，`chat()` 只回文本；五种入口：库 / CLI / Gateway / ACP / Batch | 18+ provider + 别名映射；三种 api_mode（chat_completions / codex_responses / anthropic_messages）收敛到同一份内部消息格式 |

**看表结论**

- 装配都是“工厂函数 + 显式依赖注入”，差异在**装配单位**：PI 是“一个对象 + 可挂扩展”，DeepAgents 是“一列中间件”，DSH 是“一棵插件树（Context / Service / Fiber）”，OpenCode、Codex 是“按层建 runtime 对象”。
- 模型层都是**一条函数/接口边界**（PI 的 `StreamFn`、DSH 的 `LLMProvider`、OpenCode 的 `complete`）——**换模型不改 Loop** 是共同设计；DeepAgents、DeerFlow 把这一层交给 LangChain。
- 装配函数同时就是“能力清单”：DSH 的 18 个服务、OpenCode 的 17 个 RPC 方法，都在装配时一次注册。
- 代价：插件化（DSH）换来可替换，但调用链变长、运行时查找多；中间件栈（DeepAgents/DeerFlow）少写调度，但与 LangChain/LangGraph 版本强绑定。

---

## 第 2 站 主循环

**这一站解决什么**：一个 turn 里“模型 → 工具 → 模型”这个圈怎么转；每轮开始前补什么；什么时候停。

| 样本 | 循环在哪 / 入口 | 一个 step 的要点 | 停止条件 |
|---|---|---|---|
| **PI** | 自研 `runAgentLoop`（648 行）；双层循环：内层跑工具调用与 steering，外层跑 follow-up | 轮间 `prepareNextTurn`（可换模型/工具/追加消息）→ `declareToolChanges` → `streamAssistantResponse` → 工具三段式执行 | `maxTurns` 默认 20；末条为 assistant 纯文本 |
| **DeepAgents** | 不自研：LangChain `create_agent` + LangGraph 图；教学 `_run`（246 行）复刻同构 | `before_model` → `modify_request` → `wrap_model_call`（逆序洋葱）→ `after_model` → 有 tool_calls 就执行 → 无则 `after_agent` + `continue_loop` | `recursion_limit=9999`；`continue_loop`（Rubric 修订用） |
| **DSH** | 自研 `AgentLoop.run(session, text)`，构造注入 `Context` | 追加 turn/start、user/message → `systemPrompt.render` → 循环{投影消息 → 压缩检查 → `llm.complete` → 写 assistant/message → 执行工具} | `maxIterations = 6`；结局 `stop` / `max_iterations` |
| **OpenCode** | 自研 `SessionRunner`：`drain` 外层推进到空闲，`runSteps` 内层一步一次模型请求 | step 边界投 steer → `context.reconcile` → 压缩 → `buildRequest`（含工具快照）→ `provider.complete` 一次 → 工具 `Promise.all` 并发、按调用序写回 | `maxSteps` 默认 12；无工具调用 / goal 判决 |
| **DeerFlow** | LangGraph 图（worker `run_agent`）；教学 `LeadAgent.run`：prepare → agent → tools → 回到 agent | 12 个 pre_model 中间件钩子 → 模型 → 工具执行（回执缓存 → 审批 → 参数校验 → handler）→ 回写 | 教学 `recursion_limit=12`、`max_turns=8`；无 tool_call 结束 |
| **Codex CLI** | 自研 `runTurn`（真实 `core::tasks::run_turn`） | 压缩检查 → 装配请求 → 模型 → 中断检查 → 记账 token → 录 reasoning/text/tool_call → ToolRouter 执行回填 | `DEFAULT_MAX_ITERATIONS=12`；completed / aborted / failed |
| **Hermes** | 自研 `run_conversation()`：后台线程发请求、主线程监听中断 | 预检压缩 → 构建消息 → 临时通知层 → 缓存标记 → 可中断调用 → 工具回环 → 收尾落库 | `IterationBudget`（线程安全 consume/refund；父子各一份；文档常写 500，锁定源码未配置时=不限） |

**看表结论**

- 7 家里 5 家自研 Loop；DeepAgents、DeerFlow 直接站在 LangGraph 上。自研的代价是自己写清停止条件、中断点、事件；好处是**时序可控**（Codex：“中断、压缩、审批挂起、rollout 记录按确定顺序发生”）。
- “每轮开始前补什么”是四家最讲究的地方：PI 的 `prepareNextTurn`（换模型/工具）、Codex 的 maybeCompact（压缩前移）、Hermes 的预检压缩、OpenCode 的 `context.reconcile`——都把**交界处要做的修补**做成显式钩子。
- 停止分三类，不要混成一句：**正常结束**都是“无工具调用、助手纯文本收尾”；**硬熔断**各有上限——PI `maxTurns` 20 / DSH `maxIterations` 6 / OpenCode `maxSteps` 12 / Codex 12 / DeerFlow 教学 12+8 / DeepAgents 靠图递归上限 / Hermes `IterationBudget`；**另有一条路**：OpenCode 在会话将 idle 时还有 goal 五态判决（continue 会接着跑）。
- 一个细节：OpenCode 的“一步”明文规定**只发一次模型请求**，多个 tool_call 并发跑完再进下一步——这让“步数”可预测、可计费。

---

## 第 3 站 会话模型、事件与恢复

**这一站解决什么**：历史怎么表示（追加事件日志 / 逐行 JSONL / 关系表 / 消息数组 + 快照）、事件怎么流、进程崩了从哪儿续。

| 样本 | 会话模型：消息怎么表示 | 事件 / 持久化 / 恢复 |
|---|---|---|
| **PI** | 四角色 system / user / assistant / toolResult；assistant 的 content 是块数组（text / thinking / toolCall）；工具结果独立消息，带 `toolCallId` | 教学只存内存，不落盘；续跑入口 `runAgentLoopContinue`。真实 PI：会话树 + JSONL + `CompactionEntry` |
| **DeepAgents** | `DeepAgentState.messages` 用 `DeltaChannel(snapshot_frequency=50)`：每 50 步完整快照，中间存增量 | 恢复靠 LangGraph checkpointer + `Command(resume=…)`；教学无 checkpointer；原始历史落 `/conversation_history/*.md` 可回查 |
| **DSH** | **Session 的追加式事件日志**是唯一事实源；8 类事件：`turn/start`、`turn/end`、`user/message`、`system/message`、`assistant/message`、`tool/call`、`tool/result`、`compaction/summary`；`deriveMessages()` 只投影“最后一条 compaction/summary 之后”的事件 | 按事件顺序重放即可重建模型当时看到的上下文；无持久化、无崩溃恢复；`Session.fork(id, n)` 深拷贝前 n 条事件 |
| **OpenCode** | 三层 `SessionRecord → Message → Part`（text / tool_call / tool_result / subagent）；调用与结果靠 `callID` 关联 | `EventHub` 只追加、`seq` 全局单调；`InputJournal`（admitted → delivered → completed），崩溃后 `recover()` 补回未完成输入并续跑 |
| **DeerFlow** | 以 thread 为单位；`add_messages` 归约（同 id 原位覆盖、新 id 追加）；mini ThreadState 15 个通道 | 真实检查点双模式 full / delta（启动即冻结，跨模式报错）；`RunEventStore` 保证同线程 seq 严格递增；mini 用 InMemoryCheckpointer |
| **Codex CLI** | `Thread → Turn → Item`（扁平、type 标签：user_message / agent_message / reasoning / tool_call / command_execution / plan / …） | **Rollout JSONL** 逐条追加（session_meta / turn / item / event / compaction），可恢复、fork、区间回放；坏行跳过并累计 badLines |
| **Hermes** | OpenAI 风格 `list[dict]`，严格交替规则 **R1–R6**：① system 唯一且最前 ② `assistant(tool_calls)` 后只能接 tool ③ 逐条按序应答 ④ 禁止孤立 tool ⑤ 禁止连续两条 user、禁止连续两条纯文本 assistant ⑥ 末条必须是 assistant 纯文本 | 每条消息即时写 SQLite（sessions / messages，带 seq），可崩溃回放；被中断丢弃的响应不落库 |

**看表结论**

- 四类落点，别看成一类：**追加事件日志**（DSH、OpenCode EventHub、Codex EventLog、DeerFlow RunEventStore）——“发生过什么”才是事实，消息只是投影；**会话树 + 逐行 JSONL**（真实 PI：树是结构、JSONL 是追加文件，不是数据库）；**关系表**（Hermes 的 SQLite：sessions + messages，带 seq）；**消息数组 + 状态快照**（DeepAgents 的 DeltaChannel、LangGraph checkpointer）。
- 走事件日志路线的都能**实时投影 + 回放**：OpenCode 按 seq 重建模型当时看到的输入、DSH 顺序重放、Codex `replayRollout`。
- 恢复关键词各家不同：checkpointer（DeepAgents / DeerFlow）· InputJournal + recover（OpenCode）· Rollout（Codex）· 消息即时落库（Hermes）。PI 教学版明确“没有持久化”，它是**续跑**，不是恢复。
- 清洗数据的功夫：Codex 的 rollout 能“坏行跳过不整体失败”，Hermes 有“被中断的半截响应不落库”——都是为回放可靠。

---

# 第二篇 管上下文

## 第 4 站 系统提示装配

**这一站解决什么**：模型看到的第一句话由谁决定、按什么顺序拼、哪些部分要冻结以保住前缀缓存。

| 样本 | 拼装顺序 / 分层 | 动态内容怎么进来 |
|---|---|---|
| **PI** | 默认基础提示 → `APPEND_SYSTEM.md` → AGENTS.md 等项目约定 → 技能索引 | 动态加工具用 `declareToolChanges` 追加一条 system 消息声明，不重排系统提示 |
| **DeepAgents** | `final_system_prompt`（profile 可改）+ Skills 目录块（`## Skills System`）+ `<agent_memory>` 记忆块 + pinned 技能全文 | 记忆中间件放**栈尾**，避免记忆变化破坏前面的缓存前缀；Anthropic 下记忆块可加 `cache_control` |
| **DSH** | `SystemPromptService` 按 id 注册片段（persona / cwd / Plan Mode / 技能说明），按 priority 排序（默认 100），`{{var}}` 插值 | 系统提示作为事件**追加**而非覆盖（可审计）；片段冲突只做字符串拼接 |
| **OpenCode** | `buildRequest` 拼两段 system：`base`（agent.system ?? 默认）+ `instructions`（context baseline + extraSystem 动态块） | 指令源按哈希存值；哈希变化才在 step 边界追加一条 `[context update]` 系统消息 |
| **DeerFlow** | 系统提示保持静态；动态（日期 + 记忆）由 `DynamicContextMiddleware` 注入 | 动态内容作为 `<system-reminder>` 放进首条 HumanMessage，复用前缀缓存；记忆文本要 HTML 转义 |
| **Codex CLI** | 固定顺序：base → environment → agents_md → skills → user_instructions → extraSections；除 base 外包 `<source name="…">` | 源文本做 FNV 短哈希 + 字符数，变了才提示；`envHolder` 是同一份引用（多线程各自沙箱如实呈现） |
| **Hermes** | 三层 `PromptTiers`：stable（身份、工具指引）→ context（AGENTS.md、.hermes.md、工作区快照）→ volatile（技能索引、MEMORY.md、USER.md、时间戳） | 三层**会话内冻结**保缓存；临时通知走 volatile；Anthropic 缓存断点 |

**看表结论**

- 共同顺序：基础规则 → 环境 → 项目约定 → 技能/记忆 → 动态补充。
- 差异在**动态内容放哪**：PI 追加增量 system 消息；OpenCode 用 `[context update]` 追加；DeerFlow 塞进首条 HumanMessage 的 `<system-reminder>`；Hermes 按“变化频率”分三层、并把最易变项放 volatile。
- 一致目标：**前缀缓存**——把稳定内容放前面，变化内容尽量追加而不是重排（Codex 的哈希比对、OpenCode 的 `[context update]`、Hermes 的冻结层都是这一目的）。
- 只有 Hermes 把“稳定/变化”写成显式三层结构；其他家要么靠经验把记忆放栈尾（DeepAgents），要么靠追加机制（PI/OpenCode/Codex）。

---

## 第 5 站 上下文压缩

**这一站解决什么**：上下文满了删什么、留什么、怎么摘要；摘要失败怎么办；原历史还要不要。

| 样本 | 触发条件 | 保留 / 摘要 / 二次压缩 |
|---|---|---|
| **PI** | `tokens > contextWindow - reserveTokens`，`reserveTokens` 默认 **16384**；`keepRecentMessages` 默认 **4** | 切点向后对齐 user 边界（不拆工具对）；摘要四小节（目标 / 已完成 / 关键决定 / 待办），落成带前缀的一条 user 消息；摘要失败保留原历史 |
| **DeepAgents** | 有窗口：`trigger=("fraction", 0.85)`、`keep=("fraction", 0.10)`；无上限：`tokens 170000` / `messages 6` | 旧历史写 `/conversation_history/session_<hex>.md` 可回查；真实压缩只作用于**下一次请求**；反复压缩会把旧摘要当历史再压（已知代价） |
| **DSH** | 教学：`compactionThreshold = 500` 字符（字符预算模拟 token），`>500` 触发 | 保留最后 2 条；摘要落 `compaction/summary` 事件，投影时放最前；旧摘要并入新摘要；**原始事件不删** |
| **OpenCode** | 教学：窗口 **128000**，`buffer = max(窗口×15%, 16000)`，到 `窗口 − buffer` 触发；`keepTokens` 默认 **15000** | 保留段必须从 user 开头；七字段结构化摘要；二次压缩合并旧 checkpoint（`[merged checkpoint: newer history wins]`）；**只改投影，不删原始消息** |
| **DeerFlow** | 教学：`max_tokens=900`、`keep_last=4`、`summary_max_chars=220` | 切点落在 ToolMessage 时回退越过配对调用；摘要作为 SystemMessage（`metadata.kind=compaction_summary`） |
| **Codex CLI** | 三段预算，两个百分比都**乘标称窗口**（不是相互叠乘）：标称窗口 → 有效窗口 **95%** → 自动压缩阈值 **90%**；`>=` 触发（128k：reserve=128000×5%=6400，阈值=128000×90%=115200；教学里 5% 预留即 reserve 6400，阈值字段叫 `autoCompactAt`） | `keepRecentItems` 默认 **4**；六字段摘要各截 200 字符，以 developer 消息 `<compacted_summary>` 注入；二次压缩逐字段合并（objective 旧值优先、files 并集…） |
| **Hermes** | 真实 `threshold=0.50`、`target_ratio=0.20`；`keep_last 20`；`protect_first_n=3`、`protect_last_n=20` | 摘要器失败 → fallback → 静态摘要器（`strategy=llm/fallback`）；摘要与首条 user 合并，避免连续两条 user（违反 R5） |

**看表结论**

- 触发阈值两派：**比例**（DeepAgents 0.85/0.10、OpenCode 15% buffer、Codex 90%、Hermes 50%）与**教学字符预算**（DSH 500、DeerFlow 900）——后者只是把 token 预算教学化，不要当真实阈值引用。
- 保留区普遍守一条：**切点不得拆散 tool_call 与对应的 tool_result**（PI 对齐 user、DeerFlow 回退越过 ToolMessage、Hermes 的 `choose_boundary` 落在工具对内则前移）。
- 二次压缩三种做法：合并旧摘要（OpenCode / Codex / Hermes）、把旧摘要并进新摘要并修正（DSH）、把旧摘要当普通历史再压（DeepAgents——教学样例里可见的代价：反复压缩会逐层丢细节）。
- “只改投影不删原文”已是主流（DSH / OpenCode / DeerFlow）——原文留着才能回查、fork、审计。

---

## 第 6 站 工具输出治理

**这一站解决什么**：一次工具调用吐出几万字符时，怎么让它不撑爆上下文，又不丢关键信息。

| 样本 | 机制 | 保留策略 / 去向 |
|---|---|---|
| **PI** | `read`：单行 2000 字符截断、默认 2000 行分页（offset / limit）；bash：timeout 30000ms、maxBuffer 1MB | 真实 `truncateHead / truncateTail / truncateLine`；结果里写明原始大小，让模型知道“被截了” |
| **DeepAgents** | `ToolOutputSlimMiddleware(max_chars=300, preview_chars=120)`：超长算 sha256 前 12 位，写 `/artifacts/{tool_name}-{digest}.txt`，返回 stub（总字数、路径、头尾预览） | **错误结果不卸载**（错误要马上读完）；另有 `_blob_offload` / `_overflow_clip` / `_message_eviction` 分级治理 |
| **DSH** | 教学未实现截断 / spill；工具结果原样进 `tool/result` 事件 | 只在教程里讲机制：Spill 管单个大输出，Compaction 管整段历史 |
| **OpenCode** | `ToolOutputStore.process(text, {maxLines=2000, maxBytes=50KB})`：超限头尾各半，中间写 `outputs/spill/<toolout_XXXX>.log` | 返回 `head … [N lines omitted; full output spilled to …] … tail`；文件保留 7 天 |
| **DeerFlow** | `truncate_tool_output` 头半尾半，标 `...[truncated N chars]...`；教学 `tool_output_max_chars=600` | 真实有 Layer1 工具输出预算中间件；write_file 描述里追加预算提示 |
| **Codex CLI** | 路由层头尾截断 + 末尾截断标记；真实上限 1 MiB，token = 字节 ÷ 4；Code Mode 返回值另截 500 字符 | 头尾保留、中间砍掉——“头尾信息最有价值” |
| **Hermes** | 终端 `max_output_chars=2000`：60% 头 + 尾部切分；未配置后端返回 127；错误体上限 2048（上下文）/ 8192（日志） | 每条命令写 `process_log` 供排障与回放；错误日志留更长前缀 |

**看表结论**

- 三种做法，别写成两种：**纯截断**（PI、Codex、Hermes、DeerFlow 教学）；**截断 + 落盘**（DeepAgents artifact、OpenCode spill）；**未实现**（DSH 教学：工具结果原样进 `tool/result` 事件，只在教程里讲机制）。落盘能让模型 read/grep 回读全文，代价是文件生命周期与路径管理。
- 保留策略高度一致：**头尾留、中间砍**（OpenCode 各半、DeerFlow 各半、Hermes 60/40、Codex 头尾、DeepAgents 头尾 preview）——模型最需要开头的结论和结尾的报错。
- 一个细节分叉：DeepAgents 坚持“错误不卸载”，别家多数是统一截断。
- 共同的失败模式：模型只看头尾就以为掌握了全文；缓解手段是 stub 里写清“省略了多少、去哪里读”。

---

## 第 7 站 记忆

**这一站解决什么**：“记忆”这个词在七家指的东西并不一样：项目约定、长期事实、用户画像、跨会话检索。

| 样本 | 项目记忆（AGENTS.md 类） | 长期记忆 / 跨会话检索 |
|---|---|---|
| **PI** | 候选顺序 `AGENTS.override.md → AGENTS.md → CLAUDE.md`；从 cwd 向上扫描（maxDepth 32，realpath 去重；根在前、cwd 在后） | 无内置；扩展示例用 `.pi-memory.json` + `remember` 工具 |
| **DeepAgents** | `MemoryMiddleware`：`sources` 传后端里的文件路径（如 `/AGENTS.md`）→ `before_agent` 读文件、剥 HTML 注释 → `modify_request` 包进 `<agent_memory>` + `<file path="…">` 追加到系统提示末尾；文件不存在静默跳过（不阻塞启动）；注入只做一次（标记去重） | 只读：无写入、无冲突去重、无大小上限（自述缺口）；无 FTS / 跨会话检索；历史靠 `/conversation_history/` 文件回查 |
| **DSH** | 教学无项目记忆文件 | 只有内存 KV（remember / recall）；无跨会话检索（真实有 dsh-session-query-sqlite 等包） |
| **OpenCode** | `collectAgentsMd` 向上收集各级 AGENTS.md，按路径具名入库 | 无 MEMORY.md / USER.md、无跨会话检索；InputJournal 只做恢复 |
| **DeerFlow** | 无 | 长期记忆走可插拔的 `MemoryManager`，按 (agent_name, user_id) 分桶；后端可换（DeerMem / Honcho / Mem0 / OpenViking / Noop）；`search` 是 Tier-2 可选 |
| **Codex CLI** | 只有 AGENTS.md；三级 scope（home / repo-root / subdir）；预算 8192 字符，超限截断 | 无跨会话检索 |
| **Hermes** | 仓库约定走 AGENTS.md / .hermes.md（属于 context 层，不算“记忆配额”） | **`MEMORY.md`（自身长期事实，2200 字符 ≈ 800 token）+ `USER.md`（用户画像，1375 字符 ≈ 500 token）**，agent 可写、各占配额；**写满即止**——新信息进不来、超长条目压缩也救不回，缺口靠检索补位；`session_search` 工具走 SQLite FTS5 + bm25，返回片段带 `[session_id:seq]` 引用；Curator 定期修剪/合并/归档 |

**看表结论**

- 四家（PI、DeepAgents、Codex、OpenCode）把“记忆”做成了**AGENTS.md 注入**——只读、只在系统提示里；DSH 教学版没有；DeerFlow 走**外接后端**；只有 Hermes 做成**可写 + 可检索 + 自动整理**的闭环。
- 差异不在“有没有 AGENTS.md”，而在**谁写、能不能检索**：只读注入 vs agent 自写（Hermes）+ 工具检索（`session_search`）+ Curator 收尾。
- Hermes 的配额设计值得记：MEMORY.md 2200 字符 / USER.md 1375 字符，各有配额互不挤占——有界才能自动整理；写满后靠 FTS5 检索补位。
- DeerFlow 的分桶键 `(agent_name, user_id)` 是平台型做法：同一 agent 对多用户各一份记忆。

---

# 第三篇 用能力

## 第 8 站 工具注册表与执行管线

**这一站解决什么**：工具怎么定义、怎么注册、调用时经过哪几道关、出错怎么包装。

| 样本 | 工具定义 / 注册表 | 执行管线（要点） |
|---|---|---|
| **PI** | `AgentTool{name, description, parameters(JSON Schema), executionMode?, execute}`；合并调用方与扩展注册的工具 | 三段式 `prepare → execute → finalize`；扩展 `tool_call` / `tool_result` 拦截优先；参数校验（类型、必填、enum、数组 items） |
| **DeepAgents** | `ToolRegistry(register / get / names / all / select(include, exclude))`，重名抛错；`ToolSpec(name, description, parameters, func)` | `_run_tool`：权限（deny 直接拒）→ 查表 → 逆序 `wrap_tool_call`（洋葱）→ 执行 → 异常转错误结果 |
| **DSH** | `ToolDefinition{name, description, inputSchema, execute}`；注册表 Map，同名快速失败 | 查表 → `tools/pre-execute` waterfall → 审批 → `tools/execute` waterfall → `tools/post-execute` waterfall |
| **OpenCode** | `ToolDef{name, description, input, namespace, codemode, execute}`；Map，**同名后者胜出**，可 unregister | `executeTool`：快照查找 → 权限评估（resourceFor）→ 工具事件 before → 执行 → after；**每步一份工具快照**（可过滤） |
| **DeerFlow** | `get_available_tools` 三来源合并：配置化 + 内置 + MCP；教学 ToolRegistry 带 search（词项重叠）、signature_hash、deferred 工具 | 回执缓存 → 取工具 → 审批 → 参数校验 → handler → 结果包装（失败回执要幂等） |
| **Codex CLI** | `ToolSpec(name, description, inputSchema, kind)`；规格表 + 处理器表 + 顺序数组；内置 4 工具：shell / apply_patch / update_plan / view_image | 路由层 parseArguments（空串 `{}`、坏 JSON → undefined）→ 权限/沙箱 → 执行 → 截断包装；apply_patch 在副本上原子提交 |
| **Hermes** | `ToolRegistry` 进程内单例，import 时注册；`ToolEntry{名称, toolset, schema, handler, check_fn, check_fn_ttl, 超时}` | 存在性 → `check_fn` 门控 → pre hook（pass / deny / rewrite）→ 审批门控 → 分发 → post hook（只读）→ 包装 |

**看表结论**

- 七家定义同构：`name + description + JSON Schema + execute`；共性是**注册表 + 分阶段管线**。几道关，照着表里的箭头数：DeepAgents 5 道（权限 → 查表 → 逆序 `wrap_tool_call` → 执行 → 异常兜底）；DSH 5 道（查表 → `pre-execute` waterfall → 审批 → `execute` waterfall → `post-execute` waterfall）；OpenCode 5 步（快照查找 → 权限 → before 事件 → 执行 → after 事件）；Hermes 7 步（存在性 → `check_fn` 门控 → pre hook → 审批门控 → 分发 → post hook → 包装）。
- 同名策略有分歧：DSH / DeepAgents 抛错，OpenCode 明确“后者胜出”（插件可替换内置 `read`，是个审计风险点），Hermes 同工具集静默覆盖。
- 审批在管线里的位置决定“审的是改前还是改后的参数”：DSH 审批通过后参数被 `structuredClone` 冻结、执行前比对，防 post 钩子二次改参。
- 只有 OpenCode 显式做**每步工具快照**：模型在 step 里看到的工具集是那一刻的快照，中途注册/过滤不影响本次调用。

---

## 第 9 站 MCP

**这一站解决什么**：外部工具（MCP server）怎么接进来、变成模型能调用的工具、怎么避免被一堆工具撑爆上下文。

| 样本 | 传输 / 协议 | 暴露与治理 |
|---|---|---|
| **PI** | 教学 stdio（JSON-RPC 2.0 行分隔）；真实支持 stdio + HTTP | 暴露 `direct / deferred / hidden`（真实另有 codemode）；deferred 靠 `tool_search` 按需激活；命名 `mcp__<server>__<tool>`；超时 15000ms |
| **DeepAgents** | 教学 stdio（Popen），超时 10.0s，close 等 3s 再 kill；HTTP/SSE 只是协议说明 | SDK 核心无 MCP 管理器（CLI/deploy 侧接）；对 `create_deep_agent` 来说 MCP 工具与普通工具无区别 |
| **DSH** | 教学占位 `MCPClientService`（只有 Map，无握手/超时/重连）；真实 stdio + HTTP/SSE | `MCPServerDefinition{name, tools, resources}`；connect / listTools / readResource |
| **OpenCode** | 教学 stdio，protocolVersion `2025-06-18`；握手 initialize → notifications/initialized → tools/list | 工具注册 `mcp_<server>_<tool>`；server instructions 写进 context 源 `mcp:<server>:instructions` |
| **DeerFlow** | stdio + sse/http（url 必填，headers 经校验） | 工具并入同一张 `get_available_tools` 表；**按需暴露** = deferred 工具 + search 提升（教学侧机制，同第 8 站）；**托管全生命周期**：会话池（MAX_SESSIONS=256）、OAuth、工具路由、长任务、用户级配置 |
| **Codex CLI** | 仅 stdio，一行一帧 JSON-RPC，超时 3000ms；initialize → initialized → tools/list | 工具名 `mcp__<server>__<tool>`、kind=mcp；配置 `mcp_servers` 表 |
| **Hermes** | 教程未列传输；真实 `tools/mcp/transport.py`、`connection.py` | `MCPManager` 按 profile 管理：发现、状态、探测、注册与摘除；工具归 `mcp-*` toolset |

**看表结论**

- 传输：教学几乎都只做 stdio，真实再加 HTTP/SSE（PI、DSH、DeerFlow）；**DeerFlow 是唯一把 MCP 当托管服务做的**（会话池、OAuth、用户级配置）。
- 只有 PI 与 DeerFlow 显式做“按需暴露”：PI 的 `deferred + tool_search`（PI 格），DeerFlow 的 deferred 工具 + search（DeerFlow 格 + 第 8 站）；其余家接进来就全量可见。
- 共同设计：**接进来就归一成普通工具**（同一个 ToolDef / ToolSpec 进同一注册表）——MCP 是“接缝”，不是另一套体系。
- 命名有约定：`mcp__<server>__<tool>`（PI、Codex）、`mcp_<server>_<tool>`（OpenCode）——都为了让模型知道工具来自哪个 server。

---

## 第 10 站 Skill

**这一站解决什么**：经验怎么写成可复用的“说明书”，怎么被模型发现、按需加载。

| 样本 | 格式与 discovery | 渐进披露 / 治理 |
|---|---|---|
| **PI** | `skills/<name>/SKILL.md`（frontmatter 声明 name / description）；全局 `~/.pi/agent/skills` 与项目 `.pi/skills`，项目覆盖全局 | 系统提示只注入索引（名 + 描述），正文按需读；无 frontmatter 时取一级标题后首段当描述 |
| **DeepAgents** | `<source>/<name>/SKILL.md`，**name 必须等于目录名**，不符忽略并警告；后加载的 source 覆盖 | 目录块 `## Skills System`；`read_file(limit=1000)` 读全文；单技能上限 10 MiB；pinned 技能全文入提示 |
| **DSH** | 教学 `SkillDefinition{name, description, instructions}`，**不校验 frontmatter** | 只有 register / get / list；**没有**目录注入、**没有**发现路径、**没有**来源优先级（只在概念上讲了：常驻目录 + `load_skill` 按需） |
| **OpenCode** | `---` frontmatter；路径正则含 `/skills/`、`/.claude/`、`/.agents/`；缺 name 取路径倒数第二段 | 常驻 `<available_skills>` 目录块；`skill` 工具 `load(name)`；policy deny 后从目录移除且拒绝加载 |
| **DeerFlow** | 文件名须 `SKILL.md`；YAML 失败写 diagnostics 不中断；name/description 必填；license、allowed-tools、required-secrets | 从沙箱技能投影目录扫描；`SkillCatalog` 不可变 |
| **Codex CLI** | frontmatter name / description；缺 name 用目录名，缺 description 判坏文件 | 多 root 顺序遍历（同 root 字典序，先发现者胜）；目录块 + 按需加载 |
| **Hermes** | `<home>/skills/<name>/SKILL.md`，正文软预算约 24k 字符，深度内容放 `references/` | 三层：`index_block`（名 + 描述）→ `load_body` → `read_reference`；**agent 自己写 / 改 SKILL.md**（`skill_manage`）+ Curator 修剪 |

**看表结论**

- 格式已经事实标准化：`SKILL.md` + YAML frontmatter（name / description）+ 正文；渐进披露一致（常驻只给目录，按需读正文）。
- 分叉在**谁写技能**：六家是“人写 → 系统扫 → 模型读”，只有 Hermes 多一条“agent 自写 + Curator 修剪/合并/归档”（学习闭环）。
- 校验严格度差异大：DeepAgents 要求 name 等于目录名；DeerFlow 容错到“YAML 失败只记 diagnostics”；DSH 教学版干脆不校验——这些都是可对照的取舍（严格=可预期，宽松=不易因个别文件失败阻断启动）。
- Hermes 的“正文软预算 + references/ 目录”是另一种渐进披露：常驻规则留在 SKILL.md，话题深度移进 references。

---

## 第 11 站 执行环境与沙箱

**这一站解决什么**：命令在哪跑、文件写到哪、边界由谁兜底。

| 样本 | Shell / 文件系统 | 沙箱 / 档位 / 边界 |
|---|---|---|
| **PI** | bash = `child_process.exec`（非 PTY），cwd=workspace，timeout 30s，maxBuffer 1MB；文件工具限 workspace | 教学无沙箱、无档位；`resolveInWorkspace` 越界即抛错；真实 PI 有项目信任 + 沙箱环境变量 |
| **DeepAgents** | 无 shell / execute 内置工具；文件系统三后端：Memory / Disk / Composite | 无沙箱；文件权限只有 read / write 两种 operation；DiskBackend 越界抛 `path escapes root` |
| **DSH** | ShellService 独占 provider；教学 VirtualShell 只支持 pwd / echo / ls / cat，未知命令 127 | 三档：read-only / workspace-write / danger-full-access；OS 级隔离与命令语义白名单是教学未做边界 |
| **OpenCode** | `ShellService.run` 超时竞速（默认 10s，shell 工具 5s），超时退出码 124；VirtualFS `cwd=/project`；PtySession 记 transcript | **明确不做 OS 沙箱**（SECURITY.md 立场）；靠 managed policy + 外层容器/VM 隔离 |
| **DeerFlow** | CommandScope（token / cancelled / cleaned / lock / processes）；教学 VirtualShell 白名单 + 禁用管道、重定向与 `$()` 等元字符 | `SandboxProvider` 抽象 + 租约 + 统一虚拟路径 `/mnt/user-data/...`；本地 / Docker / AIO 多后端 |
| **Codex CLI** | VirtualShell 共享 cwd / 历史；内置 pwd、ls、cat 到 curl 等命令；复合命令按分号、`&&`、逻辑或拆分，`&&` 短路 | 三档 read-only / workspace-write / danger-full-access；**OS 沙箱多后端**（Seatbelt / Landlock 等）+ network-proxy 域名白名单 |
| **Hermes** | 终端工具可插拔后端；本地后端直接在本机进程树跑；退出码 127（无后端）/ 124（超时） | 7 个内建后端（local / docker / modal / daytona / vercel_sandbox / ssh / device）+ 插件注册；`LocalBackend isolated=False`，隔离交给可插拔后端 |

**看表结论**

- 按“完整沙箱抽象”（三件都齐：**策略档位 + OS 级隔离后端 + 路径/网络边界**）算，只有两家：**Codex**（三档 + OS 沙箱多后端 + execpolicy + 网络代理 + 审批 = 五层纵深）、**DeerFlow**（Provider 抽象 + 租约 + 虚拟路径 + 多后端）。另两家只做到一半——**DSH** 有策略三档但 OS 隔离教学未做；**Hermes** 有 7 个后端抽象但本地后端 `isolated=False`。**不要把四家并列叫“产品级”**。
- OpenCode 的“不做沙箱”是立场不是缺陷：SECURITY.md 明说“提示注入成功 ≈ 用户授权”，隔离靠外层容器/低权限账号；DeepAgents 也自述“权限规则是交互护栏，不是安全边界”。
- 共同抽象是**虚拟路径 + 路径边界**：DeerFlow 的 `/mnt/user-data/...`、OpenCode 的 `/project`、Codex 的 VirtualFS、PI 的 `resolveInWorkspace`。
- 差距最大的是“命令语义”：只有 Codex 有 execpolicy 前缀规则 + 网络域名白名单；DSH 的“语义白名单”只写在教程里没落地。

---

## 第 12 站 审批与安全

**这一站解决什么**：谁按下确认键、默认放行还是默认询问、“审完再改参”怎么防。

| 样本 | 规则 / 决策模型 | 默认与挂起 |
|---|---|---|
| **PI** | 扩展拦截：`tool_call` 里判高风险 → block；`permission-gate.ts` 四条正则（rm -rf / mkfs / shutdown / format） | 审批是**扩展方案**（block 后用户 `/approve`，模型重试），不是运行时 interrupt；审批 key = `toolName:JSON(args)` |
| **DeepAgents** | `FilesystemPermission{operations(read/write), paths(glob), mode(allow/deny/interrupt/ask)}`；**首条命中即返回** | **无命中默认 allow**；interrupt 转 HITL（checkpointer + `Command(resume={"decisions":[…]})`）；decision：approve / reject |
| **DSH** | `ApprovalService` 三档：always-allow / always-deny / ask（FIFO answers 队列） | 默认 ask；ask 无答案**默认拒绝**；审批在 pre-execute 后、execute 前；通过后参数冻结、执行前比对 |
| **OpenCode** | 规则三元组 `(action, resource, effect)`；**last-match-wins**，通配符 `*` `?` | 无规则命中默认 ask；内置默认规则 `* allow *` + `*.env ask`；三态 once / always / reject；always 存成规则（shell 存“命令首词 + *”） |
| **DeerFlow** | `ToolApprovalMiddleware` 三模式 Ask / Auto / Full；状态机 pending → approved / denied / expired | 决策人、原因写审计；终态不可再决策；参数编辑后同时评估编辑后与原始参数；after_model 校验 tool_call id，缺失/重复整组丢弃 |
| **Codex CLI** | 真实 `AskForApproval`：UnlessTrusted / OnRequest / Granular / Never（教学收窄为 untrusted / on-failure / on-request / never） | 流程：auto → deny → saved → 否则生成 `apr_xxx` 挂起；`decidedBy` ∈ policy / saved / user；另有 execpolicy + Hooks |
| **Hermes** | `ApprovalPolicy{interactive, yolo, approver}`；`DANGER_RULES` 八类（rm_root、sudo、curl_pipe_sh、chmod_777、mkfs…） | 决策顺序：无危险规则放行 → yolo 旁路 → 非交互拒绝 → 无回调拒绝 → approver；五种 Decision.status；**yolo 也留审计** |

**看表结论**

- 三档词汇是共同的：allow / ask / deny（DeepAgents 的 mode、DSH 的三档、OpenCode 的 effect、DeerFlow 的 Ask/Auto/Full、Codex 的 approval policy、Hermes 的规则 + policy）。
- **默认值分歧最大**：DeepAgents 无命中默认 allow；OpenCode 无命中默认 ask（但默认规则 `* allow *` 实际上放行）；DSH 的 ask 无答案默认拒绝——同一张表，安全姿态完全不同。
- “审完再改参”有两种防法：**显式**——DSH 审批通过后 `structuredClone` 冻结参数、执行前比对；DeerFlow 参数被编辑后**同时评估编辑后与原始参数**。**隐式**——PI 用审批 key = `toolName:JSON(args)` 绑参：args 一变 key 就变，旧的放行作废，要重新批。
- 审批之外的兜底：Codex 有 execpolicy + OS 沙箱 + 网络代理；OpenCode、DeepAgents 明说规则不是安全边界——要不要把审批当“唯一防线”，是选型时先问的问题。

---

# 第四篇 协作与工程

## 第 13 站 任务规划

**这一站解决什么**：Todo、Plan、Goal 到底谁记、谁批准、谁判“任务完成”。

| 样本 | 规划机制 | 是否默认 / 闸门 |
|---|---|---|
| **PI** | **默认没有**（不内置 plan mode、不内置 todo 工具）；扩展示例：`write_todos` 工具 + `tool_call` 计划闸门 + `appendEntry` 记录 | 默认无；理由是待办若进内核，要处理“压缩是否保留、子代理是否继承、恢复如何重建” |
| **DeepAgents** | **0.7.37 默认没有**（主栈没挂 TodoListMiddleware）；可用 profile / middleware 显式启用 `write_todos`（真实即 LangChain TodoListMiddleware） | 默认无；教学 `PlanningMiddleware` 81 行，可作可选中间件 |
| **DSH** | `PlanningService`：goal + plans[{id, markdown, approved}] + todos[{id, title, status}]；setGoal / addPlan / approvePlan / addTodo / updateTodo | 三层齐全（goal / plan / todo）；plan 需显式 approve |
| **OpenCode** | `todo` 工具写 `meta.todos`；`GoalService` 在会话将 idle 时由隐藏 reviewer 给五态判决 done / continue / blocked / paused / wait；`plan` 是只读规划型内置 agent | Goal 需 `set(objective)` 才启用；保险丝 `maxRounds=50`、`maxNoProgress=3` |
| **DeerFlow** | 双轨：todos（`merge_todos`）与 goal（`merge_goal`：objective / status / last_evaluation / continuation_count / max_continuations） | 两者 reducer、判定、生命周期不同，不可混；`/goal` 四意图 status / clear / set / from_chat |
| **Codex CLI** | 内置工具 `update_plan`，产 plan 条目进 Thread 展示；**plan 条目不进模型输入** | 只管展示与复盘，不约束下一步；没有默认自主规划器 |
| **Hermes** | 未涉及独立规划模块；唯一相关是 agent 级拦截工具 `todo_list`（读写自身待办状态） | 循环是“模型决定是否调工具”的反应式回合 |

**看表结论**

- 没有一家把“规划”设成**默认强制执行路径**：PI 与 DeepAgents 默认没有，Codex 的 `update_plan` 只展示、Hermes 只有 `todo_list`。唯一设了闸门的是 DSH——“plan 需显式 approve”，但那是**对 plan 的审批**，不是“必须按计划执行”。
- 真正做成“规划状态机”的是三家：DSH（goal / plans / todos 三种对象 + approvePlan）、OpenCode（Goal reviewer 五态 + 两道保险丝）、DeerFlow（goal 带 continuation_count 与证据）。
- 最关键的一组概念：**todo 是给模型/用户看的清单，goal 是完成判定**——DeerFlow 明确“todos 与 goal 不可混淆”；Codex 的 plan 甚至不进模型输入，只进 Thread 展示。
- “为什么 PI 不内置规划”值得记住：待办状态一旦进内核，就要回答压缩、子代理继承、恢复重建三个问题——不内置是把复杂度外推给扩展。

---

## 第 14 站 子智能体与多代理

**这一站解决什么**：怎么把子任务委派出去；子代理看到什么、能不能继承父历史；授权与预算怎么管。

| 样本 | 机制 / 内置角色 | 隔离 vs 继承 |
|---|---|---|
| **PI** | 无内置；扩展注册 `task` 工具（description + 可选 agent 类型） | 新建 Agent 实例：同 `streamFn`、专用提示、只读工具、**不传主历史**，只回最终文本；无深度限制 / 并行上限 |
| **DeepAgents** | `SubAgentMiddleware` + `task` 工具；默认自动插入 `general-purpose`；`SubAgentSpec{name, description, system_prompt, tools, mode, model, middleware}` | 默认 **isolated**（只看自身提示 + 委派描述）；**fork** 继承父历史（0.7.37 仍 beta）；父子共享同一 backend（文件是共享副作用） |
| **DSH** | `SubagentRegistry` + `SubagentProvider{name, run(task, options)}`；真实六类 Provider：spawn / fork / dsh SDK / ACP / Codex / Claude Code | 教学只实现进程内 spawn / fork；JobService + Registry 表达“任务与执行者分离”，无真正 Workflow 调度器 |
| **OpenCode** | `subagent` 工具 `startSubagent`；可当子代理：general、explore（隐藏：compaction / title / summary）；build / plan 是 primary，不能当子代理 | 子会话是普通 session（parentID + 独立消息流）；权限以父规则为天花板、子规则收紧；深度默认 1 |
| **DeerFlow** | `SubagentExecutor` + Registry（内置 / 托管 / 自定义）+ 预算（并发 2 / 总数 4 / turn_budget / 超时；真实默认 max_turns 50、timeout 900s） | 后台委派 + 确定性验收清单 + 结构化结果契约回灌 |
| **Codex CLI** | `AgentManager`；`SubagentRecord{agentId, threadId, role, parentThreadId, depth, status}`；工具 spawn_agent / send_message / wait_agent；角色 default / explorer / worker | 子代理是独立线程；`maxDepth` 默认 2；角色可覆盖沙箱 / 审批 / 指令 |
| **Hermes** | `delegate_task`（单）/ `delegate_tasks`（并行） | 全新会话、`inherited_messages=0`、`MAX_DEPTH=1`；子代理禁用 clarify / memory / cronjob 工具；独立预算、结果回灌 |

**看表结论**

- 七家全是**层级委派**（主代理调工具 → 起子代理），没有一家是“平级 Agent 自由群聊”的产品级实现：DSH 明说没有 Workflow 调度器，Codex 的子代理是独立线程（spawn_agent / send_message / wait_agent 三件套，属主 → 子投递而非群聊）。
- 默认隔离：isolated（只看委派描述）为主流；fork（继承父历史）只有 DeepAgents 有且是 beta；OpenCode 是“带 parentID 的独立子会话”。
- 治理各有抓手：Codex 有角色（explorer / worker）与深度默认 2；DeerFlow 有预算熔断 + 验收清单；Hermes 有 `MAX_DEPTH=1` + 禁用工具集；OpenCode 有“父规则为天花板”的权限继承。
- 共同代价：子代理让 token 成本翻倍、父历史可能污染判断（DeepAgents 自述 fork 的两个代价）——所以默认隔离。

---

## 第 15 站 常驻、定时与后台

**这一站解决什么**：有没有 cron、后台任务、常驻网关；无人值守时安全边界在哪。

| 样本 | 有没有 |
|---|---|
| **PI** | 未涉及 cron / 后台任务 |
| **DeepAgents** | 未涉及 |
| **DSH** | `JobService`（内存 Map）：create → queued → run → done / cancel → cancelled（教学占位，无 await 真工作、无持久化） |
| **OpenCode** | 教学 `ScheduleService` 仅 everyMs；`tick` 到期拿 lease（间隔 80%），拿锁才以 queue 投递；真实支持 in / at / every / cron |
| **DeerFlow** | `Scheduler`：cron（5 字段）/ once / 间隔（上限 30 天）；时区 `ZoneInfo` 校验；**调度触发仍走同一 RunManager → Agent → checkpoint**，不另起链路；平台侧另有 FastAPI Gateway（路由 / 鉴权 / IM 渠道接入） |
| **Codex CLI** | 未涉及 cron；只有 rollout recorder 的后台 writer task；`exec` 无头场景要**预置审批策略**（否则挂起的审批永远等） |
| **Hermes** | **Cron 一等公民**：`jobs.json` 原子写，字段含 schedule / prompt / skills / deliver / next_run / last_status；到点起一个全新无历史的 agent 回合，结果投递到任意平台；Gateway 常驻托管 25+ 平台适配器 |

**看表结论**

- 只有 **Hermes** 与 **DeerFlow** 把“定时 / 常驻”做成核心组成（Hermes：Cron + Gateway；DeerFlow：Scheduler + Gateway + 渠道）；OpenCode 用 Schedule + lease 做定时且多实例互斥；DSH 只是教学占位；PI、DeepAgents、Codex 没有。
- 值得记的一句话：Hermes 的 cron “不是 shell 定时”，而是**起一个完整 agent 回合**（全新无历史、注入技能、结果投递）。
- 无人值守的安全边界是短板：只有 Codex 明说“无头场景要预置审批策略”，Hermes 单列了“无人值守审批缺口”——本地后端无沙箱，隔离下沉到可插拔后端。

---

## 第 16 站 扩展机制与可观测

**这一站解决什么**：怎么给 Harness 加能力；出了事怎么回放、怎么测。

| 样本 | 扩展点 | 可观测 / 回放 |
|---|---|---|
| **PI** | 扩展 = 默认导出 `(pi: ExtensionAPI) => void` 的模块；四能力：`on(event)` / `registerTool` / `registerCommand` / `appendEntry` | 无独立日志；可观测靠事件流 `collectEvents`；扩展抛错写 `diagnostics`，不崩主流程 |
| **DeepAgents** | 自定义 `AgentMiddleware`：before_agent / before_model / modify_request / wrap_model_call / after_model / wrap_tool_call / after_agent；`state_schema` 扩展状态 | trace 事件流 + 17 份快照（`--check` 逐字比对）；脚本模型可断言“模型看到了哪些工具、第几轮被压缩” |
| **DSH** | `PluginDefinition{inject, provide, apply}` 经 `ctx.plugin` 挂载；五种事件分发 emit / parallel / serial / bail / waterfall；Profile / Bundle 数据化组装 | 按 `Session.events` 回放；`EventBus.snapshot()` 查监听器泄漏；无持久化、无指标聚合 |
| **OpenCode** | 三种扩展点：`registry.register(Tool)` / hook 插件（五域：aisdk / session / permission / shell / tool）/ `registerMcp` | `EventHub.log` 按 seq 回放；`ScriptedProvider.requests` 存每次请求快照；VCR tape 录制回放 |
| **DeerFlow** | `AgentMiddleware` 生命周期钩子 + `custom_middlewares`；装配观察者 `notify_agent_assembled`；`ExtensionData` | RunJournal 回调、token 用量追踪、Langfuse 回调、子代理回执、工作区变更账本与指纹 |
| **Codex CLI** | MCP / Skills / Hooks（pre_tool_use、post_tool_use、user_prompt_submit、stop）/ Code Mode / 多代理注册表；`config.toml`、`requirements.toml` 声明式约束 | `EventLog`（seq 单增）+ rollout JSONL 逐条落盘；approvalRecords / hookCalls / network.requests 三类轨迹 |
| **Hermes** | 插件三来源（user / project / entry_point）；`PluginContext`：register_tool / register_hook / register_command / select_memory_provider / select_context_engine | 8 类 `CALLBACK_KINDS`（tool_progress / thinking / reasoning / step / stream_delta / status…）；轨迹可导出 ShareGPT |

**看表结论**

- 扩展回到 0.2 的四种做法：**中间件**（DeepAgents：按顺序包住模型/工具调用）、**插件 + 服务契约**（DSH 的 `provide` / `inject`）、**插件 + 有限登记面**（Hermes 的 `PluginContext` 五登记面，拿不到内部状态）、**事件钩子 / 注册表**（PI、OpenCode、Codex）。
- 可观测的共同底座都是**事件日志**（EventLog / EventHub / Session.events / EventBus / trace）；差别在**是否落盘**：Codex 的 rollout JSONL 最硬（可恢复、可 fork、可区间回放），OpenCode 有 VCR，DSH、PI 只有内存事件流。
- 扩展点越多，信任边界越要外扩：OpenCode 自述“插件与 MCP server 跑在主进程同权面，审批规则管不住插件代码本身直接读写 fs”。
- Hermes 的扩展面最小但最克制：`PluginContext` 拿不到 agent 历史、模型或内部状态，只能注册——这是用“能力裁剪”换安全边界。

---

# 附录 A 七家一句话速查

| 样本 | 最值得学的一项 | 最该知道的一项代价 |
|---|---|---|
| **PI** | 极小内核 + 扩展 API，`StreamFn` 一行换模型 | 教学版无持久化；规划 / 子代理 / 审批全外置 |
| **DeepAgents** | 中间件栈把 Harness 能力做全，可组合可替换 | 权限默认 allow，只是交互护栏；默认不挂 Todo；与 LangChain 版本强绑定 |
| **DSH / Cordis** | 万物插件 + 服务契约，换 Shell / 模型 / 工具不改 Loop | 调用链长、生命周期竞态、组合测试与供应链成本 |
| **OpenCode** | 单事件总线 + seq + 多前端共享日志 | 明确不做沙箱；插件与 MCP 同权 |
| **DeerFlow** | 服务面最全：Gateway、沙箱、调度、子代理、审批 | 子系统多、学习曲线陡、作为库嵌入重 |
| **Codex CLI** | 五层纵深安全（三档 + OS 沙箱多后端 + execpolicy + network-proxy + 审批）+ JSONL 回放 | 沙箱多平台适配重；教学版省略并发与长任务等生产加固 |
| **Hermes** | 学习闭环（记忆 + 自写技能 + Curator）+ Gateway + Cron | 有界记忆写满进不来；自写技能会过时 / 夹带；长驻并发成本 |

# 附录 B 什么场景看谁（选型一句话）

| 想学 / 想要 | 看它 |
|---|---|
| 最小可运行 Harness、自己嵌入一个 Agent | **PI** |
| 中间件栈、LangChain 生态里的 Agent 组装 | **DeepAgents** |
| 插件化、依赖注入、服务契约 | **DSH / Cordis** |
| 事件总线（seq 单调）+ 多前端共享会话 + 重放审计 | **OpenCode** |
| 平台化：网关、沙箱、调度、审批、多租户 | **DeerFlow** |
| 终端编码代理、纵深安全、可回放轨迹 | **Codex CLI** |
| 常驻运行时、记忆/技能自演化、Cron | **Hermes** |