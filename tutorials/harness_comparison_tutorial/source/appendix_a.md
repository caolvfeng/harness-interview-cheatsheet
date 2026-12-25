# 附录 A　术语表（对照版）

> 按 Harness 二十个组成分组；每条先给一句话解释，再标注七个样本里的叫法或写法。样本简称：PI、DA（DeepAgents）、DSH、OC（OpenCode）、DF（DeerFlow）、Codex（Codex CLI）、Hermes。每条之后附一段分组对照提示，说明这一组在七家之间的总体差异。

## 01 总装与入口

- **装配（Assembly）**：把模型、工具、会话、权限等零件按顺序拼成一个可运行对象，内部细节对入口隐藏。PI：Agent 类；DA：create_deep_agent；DSH：createMiniDsh；OC：createMiniOpenCode；DF：assemble_lead_agent；Codex：createMiniCodex；Hermes：AIAgent。
- **教学内核（Mini Kernel）**：剥离生产加固后复刻核心语义的最小实现，便于逐行调试与直接写测试。七家分别为 mini_pi、mini_deepagents、mini_dsh、mini_opencode、mini_deerflow、mini_codex、mini_hermes。
- **无头模式（Headless Mode）**：无图形界面，经协议或 SDK 被其他程序调用，不面向终端用户交互。PI：JSONL RPC；DA：SDK；DSH：JSON-RPC SDK；OC：SDK 嵌入式；DF：FastAPI Gateway；Codex：codex exec；Hermes：Batch Runner。
- **门面（Facade）**：对外暴露的统一入口对象，把状态、队列、中断与扩展装配收在后面。PI：Agent 门面；DA：create_deep_agent 入口；OC：Runtime 对象；Codex：MiniCodex 句柄；Hermes：AIAgent 类。

**对照提示**：七家装配顺序都是先有状态与入口，再挂模型、工具与会话；SDK 型样本把装配结果作为门面暴露给调用方，CLI 型样本再在外面包一层入口，教学内核与真实仓库的目录结构不必一一对应。

## 02 模型接入

- **模型提供商（Provider）**：封装某家模型 API 调用的抽象层，更换提供商时主循环一行不改。PI：StreamFn；DA：LangChain 聊天模型；DSH：LLMProvider；OC：Provider.complete；DF：create_chat_model 工厂；Codex：ProviderRegistry；Hermes：18+ provider 池。
- **流式输出（Streaming）**：模型边生成边把片段推给前端，不等全部写完再一次性返回。PI：ProviderEvent 增量；DA：教学未实现；OC：事件流；DF：stream_modes；Codex：EventMsg；Hermes：stream_delta。
- **回退链（Fallback Chain）**：主模型不可用时按顺序切换备用模型，保证请求不至于直接失败。PI：教程未涉及；DA：未涉及；DSH：未涉及；OC：三级回退；DF：工厂按名解析；Codex：注册表匹配；Hermes：FallbackChain。
- **凭据（Credential）**：调用模型所需的密钥与认证信息，教学内核通常不落盘真实密钥。PI：教学无密钥；DA：未涉及；DSH：无；OC：教学未持久化；DF：经配置传入；Codex：未涉及；Hermes：凭据池。

**对照提示**：教学内核普遍接离线脚本模型或 Mock，不持有真实密钥；真实侧的多供应商、回退链与凭据池在 mini 上只保留抽象接口，对照时不要把真实 provider 数量写成教学能力。

## 03 主循环

- **主循环（Loop）**：模型调用、工具执行、再回模型反复迭代直到结束的执行循环。PI：双层 Loop；DA：交 LangGraph 图；DSH：AgentLoop；OC：SessionRunner；DF：LangGraph worker；Codex：runTurn；Hermes：run_conversation。
- **轮次（Turn）**：一次从用户输入到最终答复的迭代单元，内部可含多轮模型与工具往返。Codex：turn；Hermes：一轮回合；OC：step/drain；DF：run_agent；PI：任务与续跑两段。
- **最大轮次（Max Turns）**：防止循环失控的迭代上限，超过即停止迭代并交还控制。PI：maxTurns 缺省 20（超限 reason=max_turns）；DA：框架侧不控模型调用次数、只把 recursion_limit 抬到 9999，demo_14 自定义中间件里的 6 次只是预算提醒；DSH：maxIterations=6；OC：maxSteps 默认 12（超限 finish=step_limit）；DF：max_turns 换算 recursion_limit；Codex：maxIterations=12（超限记 failed）；Hermes：主循环 agent.max_turns 与子代理 delegation.max_iterations 是两个预算（文档 500 / 50，锁定源码未配置即不限）。
- **中断信号（Abort Signal）**：通知循环停止执行的信号，用于人工打断、超时退出或崩溃回收。PI：signal 参数；DA：interrupt_on；OC：中断；Codex：中断；Hermes：中断事件；DSH：未单列；DF：命令取消。

**对照提示**：自研循环的样本把中断、压缩、审批挂起的顺序握在自己手里；复用图引擎的样本把循环交给框架，自身只叠加中间件钩子。轮次与最大轮次是两个概念：前者描述一次交互，后者是防止失控的上限。

## 04 会话与事件

- **事件流（Event Stream）**：按序追加、可被订阅与回放的运行记录，是多客户端共享的事实源。PI：事件数组；DA：trace 事件流；DSH：Session.events；OC：EventHub.log；DF：trace 记录；Codex：EventLog；Hermes：CallbackBus。
- **会话（Session / Thread）**：一次连续对话的容器，持有消息、状态与上下文归属。PI：内存消息数组；DA：DeepAgentState；DSH：Session；OC：SessionRecord→Message→Part；DF：thread；Codex：Thread；Hermes：会话库。
- **游标（Cursor）**：断线后从哪条事件继续的序号或标识，用于补齐错过的记录。PI：无；DA：未涉及；DSH：事件序号；OC：after= 游标；DF：Last-Event-ID 与 after_seq 分层；Codex：afterSeq；Hermes：按 seq 序号升序回放。
- **事件类型（Event Type）**：对运行记录按性质归类的标签，便于过滤与断言顺序。PI：eventTypes 映射；DSH：事件类型；OC：seq 序号；Codex：EventMsg；Hermes：CALLBACK_KINDS 八类。

**对照提示**：事件流既是运行记录也是多客户端共享的事实源；会话模型决定消息怎么组织，游标决定断线后从哪条继续。有的样本把事件分类成少数几类回调，有的只保留单调递增序号，复盘粒度因此不同。

## 05 中断与恢复

- **检查点（Checkpoint）**：保存现场以便崩溃后恢复的快照，记录状态与进度。PI：无持久化检查点；DA：interrupt_on 恢复；DSH：事件日志可重建；OC：InputJournal；DF：full/delta 双模式；Codex：rollout；Hermes：即时落库。
- **续跑（Resume）**：从中断处接着执行而不是从头再来，保留已有上下文。PI：runAgentLoopContinue；DA：同 config 续跑；DSH：事件回放；OC：recover()；Codex：rollout 恢复；Hermes：按 seq 回放；DF：检查点恢复。
- **分支（Fork）**：复制一段现场另开一条会话，在分叉点之后各自演化。PI：未涉及；DA：fork 继承父历史（beta）；DSH：Session.fork；OC：parentThreadId；Codex：parentThreadId；Hermes：新会话隔离；DF：未单列。

**对照提示**：教学内核大多没有持久化检查点，恢复主要依赖事件日志回放；fork 用于在分叉点另开分支，而不是接着原会话继续。继承父历史的分支要额外承担 token 成本与噪声污染。

## 06 系统提示

- **系统提示（System Prompt）**：模型开场看到的身份、规则与工作方式说明，决定行为基线。PI：DEFAULT_SYSTEM_PROMPT；DA：final_system_prompt；DSH：SystemPromptService 片段；OC：base+instructions；DF：DynamicContextMiddleware；Codex：base 起固定顺序；Hermes：PromptTiers 三层。
- **提示分层（Prompt Layering）**：把规则按来源叠成多层提示，分别管理稳定性与更新时机。PI：基础→规则→项目约定→技能；DA：技能目录块加记忆块；OC：base 与 instructions 两段；DF：静态加动态注入；Codex：固定来源顺序；Hermes：stable/context/volatile。
- **缓存断点（Cache Breakpoint）**：在稳定内容与可变内容之间留出边界，便于命中模型前缀缓存。Hermes：三层冻结加 Anthropic 缓存断点；其余六家教学内核未单列。

**对照提示**：提示分层把稳定规则和可变上下文分开，缓存断点跟着分层走；动态注入部分不能挤掉稳定身份描述。越是长驻型样本，越讲究哪些内容会话内冻结、哪些内容随轮次更新。

## 07 上下文压缩

- **压缩（Compaction）**：上下文太长时把旧对话压成摘要以腾出窗口空间。PI：shouldCompact；DA：摘要中间件；DSH：compactionThreshold 500 字符；OC：ceiling/keepTokens；DF：ContextBudget；Codex：autoCompactAt；Hermes：threshold 0.50。
- **保留窗口（Keep Window）**：压缩后必须留下的最近内容，避免遗忘刚发生的关键对话。PI：keepRecentMessages 4；DA：keep fraction 0.10；DSH：最后 2 条；OC：keepTokens 15000；DF：keep_last 4；Codex：keepRecentItems 4；Hermes：protect_last_n 20。
- **摘要（Summary）**：旧消息压缩后的文字摘要，回写上下文作为历史代表。PI：摘要作 user 消息；DA：_summarization_event 留原始消息；DSH：summary；OC：压缩摘要；DF：summary_max_chars；Codex：字符串并集去重；Hermes：compressions 列表。

**对照提示**：各家阈值口径不同，有用 token 比例、有用字符预算；保留窗口决定压缩后留下最近哪些消息，摘要代表被压掉的历史。重复摘要会让早期需求逐层衰减，有损压缩的代价要在选型时一并考虑。

## 08 工具输出治理

- **输出截断（Truncation）**：超长结果砍头去尾并加截断标记，防止撑爆上下文。PI：单行 2000 字符；DA：输出卸载；DSH：未实现；OC：maxLines 2000、maxBytes 50KB；DF：truncate_tool_output；Codex：80 字符预算；Hermes：2000 字符、60% 头加尾。
- **落盘溢出（Spill）**：大块内容写到文件、只留指针或摘要给模型，正文不进上下文。PI：未单列；DA：_blob_offload；DSH：未实现；OC：ToolOutputStore spill 日志；DF：未单列；Codex：轨迹备注；Hermes：process_log。
- **输出预算（Output Budget）**：工具结果可占用的字符或 token 上限，超出即治理。PI：未单列；DA：工具瘦身中间件；DSH：未实现；OC：maxBytes；DF：tool_output_max_chars 600；Codex：真实 1 MiB 上限；Hermes：max_output_chars 2000。

**对照提示**：截断、落盘、预算三件事配合使用，保证工具长结果不挤爆上下文；教学内核常只实现其中一两种，其余在真实侧由卸载、裁剪与淘汰中间件配合完成。

## 09 记忆

- **项目记忆文件（Project Memory）**：写在仓库里、跨会话留存的长期约定与事实文件。PI：AGENTS.md 候选链；DA：sources 读入；DSH：未涉及；OC：AGENTS.md；DF：未涉及；Codex：AGENTS.md 三级；Hermes：MEMORY.md/USER.md。
- **跨会话检索（Cross-session Search）**：在历史会话里按关键词找记录，弥补有界记忆装不下的内容。PI：未涉及；DA：未涉及；DSH：内存 KV recall；OC：未实现；DF：MemoryManager 分桶；Codex：未涉及；Hermes：session_search 加 SQLite FTS5。
- **长期记忆（Long-term Memory）**：跨会话留存的事实、偏好与经验，越用越懂使用者。PI：内存消息数组；DA：MemoryMiddleware；DSH：内存 KV；OC：会话内；DF：后端可插拔；Codex：未涉及；Hermes：有界记忆加 Curator 修剪。

**对照提示**：项目记忆文件进仓库，跨会话检索补有界记忆的容量；教学内核多为内存或词项匹配，真实向量检索与长期后端留到生产。写满之后新信息进不来，是有界记忆的共同代价。

## 10 工具注册与执行

- **工具注册表（Tool Registry）**：登记模型可调用工具的名字、定义与处理器，统一归属。PI：AgentTool；DA：ToolRegistry；DSH：ToolDefinition；OC：ToolDef/ToolRegistry；DF：三来源合并；Codex：规格表加处理器表；Hermes：ToolRegistry 单例。
- **工具执行管线（Tool Execution Pipeline）**：参数校验、权限判定、执行、结果包装的完整流程。PI：prepare→execute→finalize；DA：中间件包装；DSH：pre-execute 改写；OC：execute 调用；DF：中间件链；Codex：执行路由；Hermes：check_fn 加超时。
- **同名覆盖（Registration Override）**：后注册的同名工具替换先注册者，或重名直接报错。PI：重名抛错；DA：重名抛 ValueError；DSH：注册表按名；OC：后者胜出；DF：以 loaded.name 绑定；Codex：注册表；Hermes：覆盖层优先。

**对照提示**：注册表统一归属与命名，执行管线管校验、权限、执行与包装；同名是覆盖还是报错，是区分各家注册表语义的关键点。允许静默覆盖的样本，要额外考虑审计与误替换风险。

## 11 MCP

- **MCP（Model Context Protocol）**：把外部工具接进 Agent 的 JSON-RPC 2.0 协议层，含握手与调用。PI：stdio 教学；DA：stdio 教学；DSH：占位接缝；OC：stdio 教学；DF：stdio 加 SSE/HTTP；Codex：stdio 教学；Hermes：tools/mcp 目录。
- **按需暴露（Deferred Exposure）**：先只给搜索工具，选中后再暴露真实工具，控制初始目录预算。PI：deferred 加 tool_search；DA：按需绑定；DSH：未单列；OC：归一 ToolDef；DF：缓存发现；Codex：未单列；Hermes：未单列。
- **会话池（Session Pool）**：复用 MCP 服务器连接以避免反复握手，管理生命周期。PI：未单列；DA：子进程复用；DSH：占位；OC：未单列；DF：会话池托管；Codex：未单列；Hermes：未单列。

**对照提示**：MCP 是面向模型工具发现与调用的协议层，不是又一个通用 RPC 框架；教学大多只实现 stdio，真实的 HTTP/SSE、会话池与 OAuth 在 mini 上为占位或省略。

## 12 Skill

- **技能（Skill）**：把经验写成可复用说明书文件，按需加载给模型参考。PI：SKILL.md；DA：SKILL.md；DSH：SkillDefinition；OC：SKILL.md；DF：parse_skill_file；Codex：SKILL.md；Hermes：SKILL.md 加 references。
- **渐进披露（Progressive Disclosure）**：先给目录卡片，选中后才注入技能正文，省上下文。PI：技能索引；DA：技能目录块；DSH：教学未生成目录；OC：目录块按需；DF：frontmatter 解析；Codex：多 root 遍历；Hermes：软预算提醒。
- **技能目录预算（Directory Budget）**：留给技能索引的 token 或字符上限，放不下则被动发现。OC：2000 token 目录预算；Hermes：正文约 24k 字符；其余五家教学内核未单列。

**对照提示**：技能用说明书文件承载，渐进披露先给目录再给正文；目录预算放不下的技能只能被动发现。技能文件的命名、描述校验与来源扫描，教学实现和真实系统常有删减。

## 13 执行环境与沙箱

- **执行环境（Execution Environment）**：命令实际运行的位置、目录与进程边界。PI：child_process；DA：无 shell 工具；DSH：ShellService 独占；OC：虚拟 shell/PtySession；DF：CommandScope；Codex：VirtualShell；Hermes：可插拔后端。
- **沙箱（Sandbox）**：限制命令读写路径与网络出口的隔离层，防止越界。PI：限 workspace；DA：未实现；DSH：路径校验；OC：明确不做 OS 沙箱；DF：Provider 抽象多后端；Codex：真实 OS 三后端；Hermes：隔离下沉后端。
- **超时（Timeout）**：工具或命令最长运行时限，超时即中断避免卡死循环。PI：30000ms；DA：未单列；DSH：未单列；OC：shell 5000ms、兜底 10000ms；DF：命令超时；Codex：shell 教学超时 1000ms（真实 10000ms、退出码 124），Code Mode 另有 timeoutMs=1000，它的 maxResultChars=500 是返回值截断预算而不是超时；Hermes：工具超时。

**对照提示**：执行环境管命令跑在哪，沙箱管边界卡在哪；教学内核多用虚拟 Shell 或内存后端，真实 OS 隔离属于生产加固。路径校验不等于内核级隔离，两者不要混为一谈。

## 14 审批与安全

- **审批（Approval）**：危险动作交人工确认后再执行，记录决策人与理由。PI：扩展拦截；DA：HITL decisions；DSH：三档策略；OC：once/always/reject；DF：pending→approved/denied；Codex：AskForApproval；Hermes：interactive/yolo/approver。
- **规则引擎（Policy Engine）**：按 allow/ask/deny 规则判定动作能否执行，命中顺序有语义。PI：扩展规则；DA：首条命中；DSH：ApprovalPolicy；OC：last-match-wins；DF：Ask/Auto/Full；Codex：execpolicy 前缀；Hermes：决策顺序。
- **提示注入（Prompt Injection）**：外部内容伪造指令劫持 Agent，属于残余安全风险。七家均列为残余风险；OC 明示不做 OS 隔离；Codex 用 security-review 回放逐层拦截；DF 记审计；Hermes 递归脱敏。

**对照提示**：审批规则的命中顺序语义各家不同，不能混讲；提示注入是残余风险，最终要靠外层隔离与扩展审查兜底。审批层只挡模型发起的动作，管不到扩展自身直接调用的接口。

## 15 任务规划

- **待办清单（Todo）**：拆开任务的步骤列表与状态跟踪，防止跑偏半途而废。PI：扩展示例；DA：write_todos 默认不挂；DSH：TodoItem；OC：meta.todos；DF：merge_todos；Codex：update_plan；Hermes：todo_list。
- **计划（Plan）**：需批准或展示的步骤方案，闸门通过后才放行执行。PI：提示驱动；DA：TodoListMiddleware；DSH：plans 带 approved；OC：只读规划型 agent；DF：merge_goal；Codex：plan 条目不进模型输入；Hermes：未涉及。
- **目标（Goal）**：线程级完成条件与证据要求，判定任务是否真正做完。PI：未涉及；DA：未单列；DSH：goal 长期方向；OC：GoalService 五态判决；DF：GoalState；Codex：未涉及；Hermes：未涉及。

**对照提示**：待办、计划、目标三者职责不同：清单列步骤，计划求批准，目标判完成；教学样本默认多不带规划中间件，需要 profile 或显式挂载才启用。

## 16 子智能体

- **子智能体（Subagent）**：父 Agent 委派任务的独立执行单元，隔离完成后回灌结果。PI：扩展 task 工具；DA：SubAgentMiddleware 加 task；DSH：SubagentRegistry；OC：subagent 工具；DF：SubagentExecutor；Codex：AgentManager；Hermes：delegate_task(s)。
- **上下文隔离（Isolation）**：子智能体不继承父对话历史，避免噪声污染判断。PI：新实例同配置；DA：isolated 默认；DSH：InProcess 提供者；OC：普通子会话；DF：隔离上下文；Codex：SubagentRecord；Hermes：全新会话。
- **委派预算（Delegation Budget）**：并发、总数、轮次与超时上限，约束委派规模。PI：未实现；DA：未单列；DSH：未单列；OC：subagentDepth 默认 1；DF：并发/总数/turn/超时；Codex：深度限制；Hermes：父子预算独立。

**对照提示**：委派先看上下文是否隔离，再看预算上限；结果以结构化契约回灌，不在子会话里直接写父会话状态。继承父历史的 fork 分支会线性消耗 token，需要在预算上单独约束。

## 17 多代理与协议

- **JSON-RPC**：以 JSON 消息做远程调用的协议格式，跨进程与跨语言通信。PI：RPC stdio/socket；DA：未涉及；DSH：RPCGateway 占位；OC：RPC 路由表；DF：内部调用；Codex：app-server 协议；Hermes：ACP。
- **多代理协作总线（Agent Team Bus）**：平等 Agent 间自由通信的机制，而非层级委派。PI：未涉及；DA：层级委派；DSH：JobService 加 Registry；OC：未涉及；DF：未涉及；Codex：消息板占位；Hermes：未涉及。
- **装配观察者（Assemble Observer）**：装配完成或事件发生时通知订阅方，收集扩展信息。PI：未涉及；DA：未涉及；DSH：service:provided 事件；OC：HookBus owner 标记；DF：notify_agent_assembled；Codex：未涉及；Hermes：通知回调。

**对照提示**：多数样本仍是层级委派而非平等协作总线；协议层把内部调用和对外协议分开，避免把 SDK 接口说成对外协议。消息板在教学内核里多为占位语义，不等于真实投递。

## 18 调度与后台

- **定时任务（Cron / Schedule）**：按时间规则自动触发的任务，人不在也能跑。PI：未涉及；DA：未涉及；DSH：JobService；OC：真实 in/at/every/cron，教学 everyMs；DF：cron/once/间隔；Codex：未涉及；Hermes：jobs.json 原子落盘。
- **后台任务（Background Job）**：人不在时继续跑的工作单元，结果事后投递。PI：未涉及；DA：未涉及；DSH：JobService 内存 Map；OC：ScheduleService；DF：Scheduler；Codex：recorder writer；Hermes：CronJob。
- **无人值守边界（Unattended Boundary）**：无人工在场时的安全限制，危险动作先拒绝。PI：未设专门；DA：调用方自行熔断；DSH：未单列；OC：未单列；DF：fail-closed；Codex：审批兜底；Hermes：unattended_blocked 拒绝。

**对照提示**：定时与后台是长驻型样本的强项，库型与教学样本通常未涉及；无人值守时危险动作先拒绝，而不是默认放行。后台任务的状态落盘、结果投递与失败回收属于生产必补项。

## 19 可观测与评测

- **轨迹（Trajectory）**：一次任务全过程的事件与工具记录，可供复盘与导出。PI：事件数组；DA：trace；DSH：Session.events；OC：EventHub.log；DF：trace；Codex：rollout JSONL；Hermes：ShareGPT 导出。
- **快照回归（Snapshot Regression）**：确定性输出存基线、新结果逐字比对，捕捉漂移。PI：14 个 demo、191 行；DA：17 份；DSH：17 份；OC：31 份；DF：32 份；Codex：32 份；Hermes：32 份。
- **录制回放（VCR）**：录下外部响应供离线回放，未录接口报覆盖缺口。OC：fetch tape 加 cache miss；DA：脚本模型近似；其余五家教程未涉及。
- **诊断（Diagnostics）**：收集异常与失败供展示而不中断主流程。PI：diagnostics 槽；DA：断言消息；DSH：监听器计数；OC：HookBus.calls；DF：错误记录；Codex：hookCalls 留痕；Hermes：PluginRecord.error。
- **评测（Evaluation）**：改动后跑任务集比较提示词、模型与工具有没有回归。PI：packages/evals；DA：测试加快照；DSH：测试；OC：测试加边界脚本；DF：测试断言；Codex：测试；Hermes：测试。

**对照提示**：轨迹用于复盘，快照用于回归，VCR 用于离线复现，诊断用于不中断地收集异常；评测在教学侧多由测试与快照替代，真实侧才有独立任务集与遥测上报。

## 20 扩展机制

- **插件（Plugin）**：按约定接口挂载、可被卸载的能力单元，承载完整外围功能。PI：扩展模块；DA：中间件；DSH：PluginDefinition；OC：installPlugin；DF：中间件链；Codex：保守扩展面；Hermes：三来源目录。
- **中间件（Middleware）**：在主流程各环节插入包装逻辑的层，不改内核即可介入。PI：未单列；DA：AgentMiddleware 七钩子；DSH：服务层；OC：未单列；DF：AgentMiddleware 生命周期；Codex：未单列；Hermes：pre/post_tool_call。
- **钩子（Hook）**：在生命周期节点上登记的拦截回调，可观察或就地改写负载。PI：on(event)；DA：生命周期钩子；DSH：ctx.on；OC：五域 HookBus；DF：生命周期钩子；Codex：pre/post_tool_use；Hermes：register_hook。
- **服务契约（Service Contract）**：按名字查找与提供能力的接缝及卸载回收规则。PI：未涉及；DA：未涉及；DSH：provide/get/has 加 Fiber；OC：未涉及；DF：后端可替换；Codex：未涉及；Hermes：提供者单选。
- **自修改边界（Self-modification Boundary）**：Agent 运行时能改自己什么、不能改什么的界限。PI：不能改内核循环；DA：未涉及；DSH：Creator Mode 高风险；OC：未涉及运行时改写；DF：未记载；Codex：未涉及；Hermes：限技能记忆，受审批与 lock 约束。

**对照提示**：插件、中间件、钩子按介入范围从大到小排列；自修改必须先有副作用登记、审批与回滚，否则限制在只读层。扩展面越大，兼容矩阵、信任风险和卸载责任也随之上升，这是开放与收敛之间的取舍。
