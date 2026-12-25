# 七样本 × 二十组成 速览摘要（matrix_digest）


## pack_01 · # 第 1 节 · 七样本横向素材

- **PI Agent**：入口 / 装配函数 / 装配顺序：；教学内核入口：Agent 类（src/mini_pi/agent.ts，232 行）把「状态 + 队列 + 中断 + 扩展」装配成可复用对象；循环入口 runAgentLoop（新任务）与 runAgentLoopContinue（续跑，最后一条不能是 assistant）。
- **DeepAgents**：入口 / 装配函数 / 装配顺序：；入口：deepagents.graph.create_deep_agent（第2章「真实源码地图与 create_deep_agent 总装」）。
- **DSH / Cordis**：入口 / 装配函数 / 装配顺序：；装配入口 createMiniDsh(options: { withBuiltins?: boolean } = {}): Promise<Context>（runtime.ts，符号 createMiniDsh，第 0.4 章 / 第 1 章）。
- **OpenCode**：入口 / 装配函数 / 装配顺序：；教学内核入口：createMiniOpenCode(options)（mini_opencode/runtime.ts，返回 Runtime 对象）。
- **DeerFlow**：入口 / 装配函数 / 装配顺序：；真实双入口：make_lead_agent(config) 是 LangGraph Server ABI 图工厂，仅返 .graph，等于 assemble_lead_agent(config).graph；assemble_lead_agent(config, app_config=None, skill_storage=None) 返 L
- **Codex CLI**：入口 / 装配函数 / 装配顺序：；教学入口：createMiniCodex(options)（runtime.ts:98），返回 MiniCodex 句柄；index.ts 只 export * from 各模块，案例与测试只从统一出口 import（第 1 章总装；runtime.ts 源码段）。
- **Hermes Agent**：入口 / 装配函数 / 装配顺序：；门面类 AIAgent（真实 run_agent.py:216，文件共 1645 行），class docstring 仅一句 "AI Agent with tool calling capabilities"，行为都在 mixin 与 __init__ 形参里。

## pack_02 · # 第 2 节 · 七样本横向素材

- **PI Agent**：Provider 抽象 / 支持的供应商：；抽象：StreamFn = (model: Model, request: LLMRequest, options?: StreamOptions) => AsyncIterable<ProviderEvent>；内核只依赖这一个函数类型，换掉 streamFn 即可从 Mock 切真实模型，Loop 一行不改。
- **DeepAgents**：Provider 抽象 / 支持的供应商：create_deep_agent(model=...) 接受 LangChain 聊天模型对象或模型标识字符串；中间件通过 wrap_model_call 或 bind_tools 影响模型可见的工具与提示词（第3章「模型接入与离线脚本模型」）。教程未枚举具体供应商清单。；流式 / 工具调用格式：真实模型走 LangChain 标准工
- **DSH / Cordis**：Provider 抽象 / 支持的供应商：；抽象接口 LLMProvider（types.ts）：name: string、models: string[]、complete(messages: ChatMessage[], tools: ToolDefinition[], options?): MaybePromise<LLMResponse>（第 0.2 章 / 第 10 
- **OpenCode**：Provider 抽象 / 支持的供应商：Provider 只暴露 complete(request) 一个方法，Loop 不关心背后供应商（第1章「Provider 抽象与多供应商切换」）。真实口径：模型元数据在 models.dev，wire 编码集中在 packages/llm/src，provider 在 plugin/provider/*；packages/llm 分
- **DeerFlow**：Provider 抽象 / 支持的供应商：真实工厂 create_chat_model(name, thinking_enabled=False, app_config=None, attach_tracing=True, model_overrides=None, kwargs)；name 空→config.models[0]；resolve_class 映射 ChatOpe
- **Codex CLI**：Provider 抽象 / 支持的供应商：；教学 ProviderRegistry.forModel：按 models 列表匹配模型名，列表含 '*' 即通配；找不到抛错 no provider registered for model: missing-model。demo 路由示例：gpt-5-codex → openai-responses，local/llama → c
- **Hermes Agent**：Provider 抽象 / 支持的供应商：；真实工程支持 18 家以上 provider，内置别名映射把 claude 归到 anthropic、codex 归到 Responses 等；provider 名识别不到再靠 base_url 主机名兜底。

## pack_03 · # 第 3 节 · 七样本横向素材

- **PI Agent**：名称与入口：runAgentLoop(prompts, context, config, emit, signal?) 与 runAgentLoopContinue(context, config, emit, signal?)；实现于 src/mini_pi/agent_loop.ts（648 行）。；一次 turn / step 的步骤序列（runLoop 双层循环）：
- **DeepAgents**：名称与入口：；真实口径：DeepAgents 不自研 Agent Loop；create_deep_agent 组装完中间件后调用 LangChain create_agent，底层由 LangGraph 图（模型节点、工具节点、条件边）驱动（第4章「主循环：不自研 Loop，交给 LangChain create_agent」）。
- **DSH / Cordis**：名称与入口：AgentLoop（loop.ts，第 9 章）；构造注入 ctx: Context；入口 async run(session: Session, userText: string): Promise<AgentRunResult>。；一次 turn / step 的步骤序列（loop.ts，第 9 章 run()）：
- **OpenCode**：名称与入口：SessionRunner（loop.ts）；对外方法 prompt(sessionID, text, {delivery, source})（入 inbox，返回 {queued, itemID, done?}）、send（便捷等待 drain 结束）、whenIdle、recover()；内部 drain(sessionID, {force}) 与 runSte
- **DeerFlow**：名称与入口：真实执行底座是 LangGraph 图（非自研 loop）；worker 侧入口 run_agent(bridge, run_manager, record, *, ctx, agent_factory, graph_input, config, thread_incarnation, stream_modes, stream_subgraphs, interrup
- **Codex CLI**：名称与入口：；教学：loop.ts 的 runTurn，依赖集合为 TurnDeps（store、events、models、tools、router、context、hooks、compactor、toolContext、toolFilter、isAborted、maxIterations）。
- **Hermes Agent**：名称与入口：同步核心 run_conversation()；内部用后台线程发请求、主线程监听中断事件；mini 实现于 loop.py（465 行）。；一次 turn / step 的步骤序列（九步生命周期，第 6 章 6.1）：

## pack_04 · # 第 4 节 · 七样本横向素材

- **PI Agent**：会话模型（消息 / part / item / thread…）：；四种角色：system / user / assistant / toolResult。assistant 的 content 是内容块数组，块类型 text / thinking / toolCall，一条消息可同时含思考、文本与多个工具调用；工具结果用独立 toolResult 消息，以 toolCallI
- **DeepAgents**：会话模型（消息 / part / item / thread…）：；真实：DeepAgentState，messages 使用 DeltaChannel(snapshot_frequency=50)——每 50 步做一次完整快照，中间只存增量，降低长任务内存与序列化成本；另有后端更新的 files 等字段（第5章「消息、状态与 DeepAgentState」）。
- **DSH / Cordis**：会话模型（消息 / part / item / thread…）：；mini_dsh 以 Session 追加式事件日志为唯一事实源：Session.events: SessionEvent[]，事件 { id, type, timestamp, payload }；SessionRegistry 用 Map<string, Session> 管理 create/get/lis
- **OpenCode**：会话模型（消息 / part / item / thread…）：三层 SessionRecord → Message → Part。Part 四型：text、tool_call、tool_result、subagent；assistant 消息可同时含文本与多个工具调用，调用与结果靠 callID 关联（第6章「会话、消息与 Part 模型」）。会话字段含 id/parent
- **DeerFlow**：会话模型：以 thread 为单位；消息角色 system / human / ai / tool；add_messages 归约：同 id 原位覆盖、新 id 追加、稳定顺序；真实口径缺 id 消息先补 UUID（第 2 章）。ThreadState 通道见第 2 节/第 16 节；mini state_keys 15 个：active_skills、approval_dec
- **Codex CLI**：会话模型（消息 / part / item / thread…）：；Thread：id / createdAt / cwd / model / approvalPolicy / sandbox / status(idle|active) / turns，可选 parentThreadId / rolloutPath / label。
- **Hermes Agent**：会话模型（消息 / part / item / thread…）：内部消息是 OpenAI 风格 list[dict]，角色 system/user/assistant/tool；tool_calls 含 id/function.name/function.arguments；tool 消息用 tool_call_id 回指；reasoning 独立字段。（0.3）；严格交替规

## pack_05 · # 第 5 节 · 七样本横向素材

- **PI Agent**：检查点 / 恢复机制：；教学：无持久化检查点；续跑入口 runAgentLoopContinue（要求上下文非空、末条不是 assistant）。需要持久化时教程给出的最小做法：每条新消息追加写 JSONL，恢复时逐行读出并过滤四类角色；压缩摘要作为一条 user 消息写入并记录压缩标记，加载时按序回放得到等价上下文。
- **DeepAgents**：检查点 / 恢复机制：真实口径——interrupt_on 显式配置或权限规则 mode="interrupt" 都会进入 HumanInTheLoopMiddleware；模型请求被标记工具时，图在工具节点前中断，首次 invoke 结果含 __interrupt__，其中 action request 描述待审批工具与参数；调用方用相同 config（同一 thread_i
- **DSH / Cordis**：检查点 / 恢复机制：教程未涉及专门的 checkpoint 实现。最接近的机制：① 追加式事件日志可完整重建模型曾看到的上下文，回放即按 Session.events 顺序重放（第 6 章 / 第 28 章）；② Session.fork(id, inheritedEventCount = this.events.length) 复制前 N 条事件并对 payload 做 s
- **OpenCode**：检查点 / 恢复机制：InputJournal 每条输入状态 admitted → delivered → completed；admitted 不等于 completed。崩溃后 recover() 遍历未完成记录：会话壳缺失则按原 ID restore，补回 admitted/delivered 的用户消息（meta 标 recovered/recovered-input）
- **DeerFlow**：检查点 / 恢复机制：真实检查点双模式 full/delta；进程启动后冻结；CheckpointModeMismatchError（跨模式读取）、CheckpointModeReconfigurationError（热切换）；freeze_checkpoint_channel_mode / freeze_checkpoint_snapshot_frequency；fail-c
- **Codex CLI**：检查点 / 恢复机制：；教学 RolloutLine 类型：session_meta / turn / item / event / compaction；createRolloutCallbacks 挂接；onThreadStart 写元数据，onTurnFinish 去重写 item/turn；recordedItems Set 去重；read 逐行容错，坏行跳过并累加 b
- **Hermes Agent**：检查点 / 恢复机制：用户消息、assistant 工具调用消息、tool 结果、最终 assistant 答复都即时落库，保证进程崩溃后会话可按 seq 回放；被中断丢弃的响应不落库。；中断类型（审批中断 / 工具中断 / 崩溃）：

## pack_06 · # 第 6 节 · 七样本横向素材

- **PI Agent**：分层 / 来源（base、developer、AGENTS.md、skills 目录、环境上下文…）：；教学装配顺序：基础提示（DEFAULT_SYSTEM_PROMPT：「你是一个严谨的工程助手。先理解目标，再决定是否调用工具；只根据工具返回的事实作答，不确定就明确说明。」）→ 追加规则（APPEND_SYSTEM.md）→ 项目约定（AGENTS.md 等渲染段）→ 技能索
- **DeepAgents**：分层 / 来源（base、developer、AGENTS.md、skills 目录、环境上下文…）：；基础提示词 final_system_prompt；profile 可定制基础提示词与工具描述覆盖（tool_description_overrides）；Skills 目录块（## Skills System）；Memory 的 <agent_memory> 块；pinne
- **DSH / Cordis**：分层 / 来源（base、developer、AGENTS.md、skills 目录、环境上下文…）：；mini_dsh 由 SystemPromptService（prompt.ts，第 7 章）按 id 注册提示词片段；插件可分别贡献 persona、工作目录、Plan Mode、技能说明并按优先级组合。
- **OpenCode**：分层 / 来源（base、developer、AGENTS.md、skills 目录、环境上下文…）：buildRequest 拼两段 system——base（agent.system ?? DEFAULT_BASE_PROMPT）与 instructions（context baseline + extraSystem 动态部分）。指令源具名：内置 base 提示词、AGE
- **DeerFlow**：分层 / 来源：真实系统提示保持静态；动态上下文（当前日期 + 可选记忆）由 DynamicContextMiddleware 作为 <system-reminder> 注入首条 HumanMessage，以复用前缀缓存（第 5 章）。记忆文本落在 <memory> 块 element-text 位置，后端必须 HTML 转义 <、>、&（否则 </memory> 闭合注入块）
- **Codex CLI**：分层 / 来源（base、developer、AGENTS.md、skills 目录、环境上下文…）：；固定顺序：base → environment → agents_md → skills → user_instructions → extraSections；base 直出，其余包 <source name="..."> 片段，使模型区分规则来自全局 / 项目 / 用户追
- **Hermes Agent**：分层 / 来源（base、developer、AGENTS.md、skills 目录、环境上下文…）：；三层 PromptTiers：stable（身份、SOUL、工具指引、技能索引）→ context（AGENTS.md、.hermes.md 等上下文文件、调用方 system_message、工作区快照）→ volatile（技能索引、MEMORY.md、USER.md、外

## pack_07 · # 第 7 节 · 七样本横向素材

- **PI Agent**：触发条件（阈值 / 比例 / 窗口）：shouldCompact(contextTokens, contextWindow, settings)：contextTokens > contextWindow - reserveTokens 即触发；reserveTokens 默认 16384（教程注明与真实 PI 一致），keepRecentMessages 默认 4。；保留窗口
- **DeepAgents**：触发条件（阈值 / 比例 / 窗口，真实口径）：；模型有已知最大输入长度时：trigger=("fraction", 0.85)、keep=("fraction", 0.10)；
- **DSH / Cordis**：触发条件（阈值 / 比例 / 窗口）：MemoryService.compactionThreshold = 500（字符预算，模拟 token 预算）；shouldCompact(messages) 为全部消息 content.length 之和 > 500 即触发（memory.ts，第 14 章）。；保留窗口 / 摘要位置 / 二次压缩：
- **OpenCode**：触发条件（阈值 / 比例 / 窗口）：默认窗口 window=128000（options.compaction.window ?? 128000）；compactionCeiling = window - buffer；buffer 默认 max(floor(window*0.15), window>=32000 ? 16000 : 0)，可被 settings.buffer
- **DeerFlow**：触发条件：mini ContextBudget 默认 max_tokens=900、keep_last=4、summary_max_chars=220、tool_output_max_chars=600（demo_08 用 240/3/180/160）；compact() 在 before ≤ budget 时原样返回（第 8 章）。真实 SummarizationEvent、
- **Codex CLI**：触发条件（阈值 / 比例 / 窗口）：；三段预算：标称窗口 / 有效窗口 / 自动压缩阈值。真实有效窗口默认标称窗口 95%（openai_models.rs:411），自动压缩限额默认窗口 90%（openai_models.rs:630）；教学预留比例取 5%，对应字段 autoCompactAt。
- **Hermes Agent**：触发条件（阈值 / 比例 / 窗口）：；真实 threshold=0.50（config_defaults.py L566–575）；窗口小于 512K 的模型还有 0.75 下限（只升不降）；threshold_tokens 绝对上限取比例与绝对数较小值；target_ratio=0.20。

## pack_08 · # 第 8 节 · 七样本横向素材

- **PI Agent**：截断 / 落盘 / spill / 预算：；教学 read 工具：单行超 MAX_LINE_CHARS=2000 字符截断并附 …[单行超长已截断]；默认 DEFAULT_READ_LINES=2000 行，用 offset（起始行，0 开始）/ limit 分页；返回 truncated: offset+limit < lines.length 与 totalLines/re
- **DeepAgents**：截断 / 落盘 / spill / 预算：真实目录含 _blob_offload.py（大块内容外置）、_overflow_clip.py（溢出裁剪）、_message_eviction.py（消息淘汰），与摘要中间件配合形成分级上下文治理（第10章「工具输出卸载与长上下文保护」）。；具体阈值与函数：教学 ToolOutputSlimMiddleware(backend, ma
- **DSH / Cordis**：截断 / 落盘 / spill / 预算：mini_dsh 未实现输出截断、落盘 spill 或输出预算；工具结果原样进入 tool/result 事件并投影为 tool 消息（第 8 章 / 第 14 章）。Spill 机制见第 7 节（第 14 章）。；具体阈值与函数：
- **OpenCode**：截断 / 落盘 / spill / 预算：ToolOutputStore.process(text, {maxLines, maxBytes})；默认 maxLines=2000、maxBytes=50*1024（50KB）。超限后头尾各留一半（half=floor(maxLines/2)），中间写 outputs/spill/<toolout_XXXX>.log，给模型的文本
- **DeerFlow**：截断 / 落盘 / spill / 预算：truncate_tool_output 头半尾半保留，标记 ...[truncated N chars]...，返 {truncated, original_chars, kept_chars, omitted_chars}；clip_tool_message 回写元数据（第 8 章）。真实工具输出预算由 Layer1 工具输出预算中
- **Codex CLI**：截断 / 落盘 / spill / 预算：；教学路由层头尾保留截断，末尾追加截断标记，轨迹记 output truncated 备注；demo 中 200 字符输出截到 80 字符预算、最终长度 89、头部仍是前 20 个 x（第 13 章 demo_13 longOutput 段）。
- **Hermes Agent**：截断 / 落盘 / spill / 预算：；终端工具 TerminalTool max_output_chars=2000；未超长原样返回；超长按「60% 头部 + 尾部」切分：head=int(2000*0.6)，tail=2000-head-40，中间插截断标记，记录 truncated 标志；每条命令写进 process_log 供排障与回放。

## pack_09 · # 第 9 节 · 七样本横向素材

- **PI Agent**：项目记忆文件（AGENTS.md / MEMORY.md / USER.md …）：候选顺序 AGENTS.override.md → AGENTS.md → AGENTS.MD → CLAUDE.md → CLAUDE.MD；从 cwd 向上扫描，maxDepth 默认 32 层防无限循环；用 realpath 去重（同一文件经不同路径只算一次，应对嵌套 worktree/符
- **DeepAgents**：项目记忆文件（AGENTS.md / MEMORY.md / USER.md …）：MemoryMiddleware 通过 sources 接收后端中的文件路径（如 /AGENTS.md）；before_agent 读取并 strip_html_comments 正则剥离 <!-- ... -->，modify_request 包进 <agent_memory>、<file p
- **DSH / Cordis**：项目记忆文件（AGENTS.md / MEMORY.md / USER.md …）：教程未涉及任何项目记忆文件；mini_dsh 只有 MemoryService 内存 KV（memory.ts，第 14 章）。；会话记忆 / 跨会话检索（FTS5 / session_search / 长期记忆）：remember(key, value) / recall(key) / ent
- **OpenCode**：项目记忆文件（AGENTS.md / MEMORY.md / USER.md …）：项目指令记忆为 AGENTS.md；collectAgentsMd 从当前目录向上收集各级 /AGENTS.md，按路径具名入库；教学内核未实现 MEMORY.md / USER.md（第9章）。；会话记忆 / 跨会话检索（FTS5 / session_search / 长期记忆）：会话内记忆即
- **DeerFlow**：项目记忆文件：教程未涉及 AGENTS.md / MEMORY.md / USER.md 式项目记忆文件；长期记忆走后端可插拔的 MemoryManager 抽象（第 27 章）。；会话记忆 / 跨会话检索：真实 MemoryManager（pydantic BaseModel + 抽象方法），按 (agent_name, user_id) 分桶；user_id=None 表示
- **Codex CLI**：项目记忆文件（AGENTS.md / MEMORY.md / USER.md …）：；仅 AGENTS.md。scope 三级：home=~/.codex/AGENTS.md；repo-root=最靠外且存在该文件的祖先目录；其余 subdir；外层基线、内层细化。
- **Hermes Agent**：项目记忆文件（AGENTS.md / MEMORY.md / USER.md …）：；memories_dir 下两份人可读、agent 可写的 Markdown：MEMORY.md（自身长期事实记忆：环境事实、稳定偏好、流程口径，2200 字符/约 800 token）与 USER.md（用户画像：角色、职责、表达偏好，1375 字符/约 500 token），各占配额互不挤

## pack_10 · # 第 10 节 · 七样本横向素材

- **PI Agent**：注册表 / 工具定义 schema：；AgentTool<TArgs>：name / label? / description / parameters: JsonSchemaObject / executionMode?: 'parallel'|'sequential' / execute(toolCallId, args, signal?, onUpdate?) => Pr
- **DeepAgents**：注册表 / 工具定义 schema：教学 ToolRegistry（register / get / names / all / select(include, exclude)，重名抛 ValueError("duplicate tool: ...")）；ToolSpec(name, description, parameters JSON Schema, func)（第23
- **DSH / Cordis**：注册表 / 工具定义 schema：；ToolDefinition（types.ts）：name、description、inputSchema: Record<string, unknown>、execute(args: Record<string, unknown>, ctx?): MaybePromise<ToolResult>。
- **OpenCode**：注册表 / 工具定义 schema：ToolDef 六字段：name / description / input / namespace / codemode / execute；Tool.make(def) 即返回定义。注册表为 Map<name, ToolDef>，register 同名后者胜出，unregister 可移除（第11章「工具注册表、每步快照与 per-mod
- **DeerFlow**：注册表 / 工具定义 schema：真实 get_available_tools 三来源合并——配置化工具（resolve_variable）+ 内置工具（按能力开关）+ MCP 工具（缓存发现）；cfg.name 与 loaded.name 不一致告警、以 loaded.name 绑定（issue #1803）（第 11 章）。内置工具集：状态查询、上传清单、子代理工具、视觉
- **Codex CLI**：注册表 / 工具定义 schema：；ToolSpec(name / description / inputSchema JSON Schema / kind)；注册表为规格表 + 处理器表 + 顺序数组，方法 register / unregister / has / handler / spec / snapshot(filter)。
- **Hermes Agent**：注册表 / 工具定义 schema：；ToolRegistry 进程内单例；register-at-import；ToolEntry 字段 名称/toolset/schema/handler/check_fn/check_fn_ttl/超时。

## pack_11 · # 第 11 节 · 七样本横向素材

- **PI Agent**：传输（stdio / HTTP / socket）：教学 McpStdioClient 用 spawn 启动子进程，stdio 三通道 pipe；协议 JSON-RPC 2.0 over stdio，行分隔 JSON。真实 PI 支持 stdio 与 HTTP 两种服务。；配置与发现 / 按需暴露 / 资源：
- **DeepAgents**：传输（stdio / HTTP / socket）：教学实现为 stdio——subprocess.Popen 启动服务器子进程，stdin 写请求、stdout 按行读响应、stderr 留日志；教程提及 HTTP/SSE 等为协议层面，未实现（第24、25章）。；配置与发现 / 按需暴露 / 资源：SDK 核心无内置 MCP 服务器管理器；CLI/deploy 在 libs
- **DSH / Cordis**：传输（stdio / HTTP / socket）：教学占位 MCPClientService（mcp.ts，第 23 章）只在进程内 Map 存 server 定义，没有握手、超时、断线重连与清单刷新。真实 MCP 传输：stdio、HTTP/SSE；协议为 JSON-RPC（第 23 章术语卡）。；配置与发现 / 按需暴露 / 资源：
- **OpenCode**：传输（stdio / HTTP / socket）：教学内核 McpClient.connect spawn 子进程，JSON-RPC 2.0 over stdio 按行通信；protocolVersion: '2025-06-18'，clientInfo {name:'mini_opencode', version:'1.0.0'}。握手序列：initialize → not
- **DeerFlow**：传输：真实 build_server_params 支持 stdio（command 必填，args/cwd/env）与 sse/http（url 必填，personal_public_network 挂 httpx 工厂，headers 经 illegal_header_value_reason 校验）；stdio_binding_fingerprint 不含密钥取指纹（第 
- **Codex CLI**：传输（stdio / HTTP / socket）：教学仅 stdio 传输；一行一帧 JSON-RPC 2.0，onStdout 按换行切帧并在 buffer 保留不完整行。握手 initialize → notifications/initialized → tools/list；方法 callTool / listResources / readResource；clos
- **Hermes Agent**：传输（stdio / HTTP / socket）：教程未明确列 MCP 传输类型；真实 tools/mcp/ 目录下 transport.py 管配置与传输，connection.py 管连接。；配置与发现 / 按需暴露 / 资源：

## pack_12 · # 第 12 节 · 七样本横向素材

- **PI Agent**：SKILL.md 格式 / frontmatter：路径 skills/<name>/SKILL.md；front matter 由两行三个减号包起，声明 name 与 description；parseSkillMarkdown 无 front matter 时取一级标题后首段作描述（截断 120 字符）。示例 examples/.pi/skills/code-review/
- **DeepAgents**：SKILL.md 格式 / frontmatter：路径 <source>/<技能名>/SKILL.md；frontmatter 至少含 name、description，且 name 必须与所在目录名一致；不符的文件被忽略并产生 warning（第16章「Skills 发现与渐进披露」，skills.py 共 113 行）。；发现路径 / 来源优先级：扫描 sources 下
- **DSH / Cordis**：SKILL.md 格式 / frontmatter：教学版 SkillDefinition（types.ts）：name、description、instructions、metadata?；不校验 frontmatter，skills.ts 本身也不生成系统提示目录（第 22 章）。；发现路径 / 来源优先级：教程未涉及技能目录扫描、文件路径与来源优先级；SkillServi
- **OpenCode**：SKILL.md 格式 / frontmatter：--- 包住的 name、description，正文为操作说明；parseSkillMd 缺省 name 取路径倒数第二段（第23章「Skills：SKILL.md 发现、目录块与按需加载」）。；发现路径 / 来源优先级：路径正则 /(\/skills?\/|\/\.claude\/|\/\.agents\/)/ 且文件名 
- **DeerFlow**：SKILL.md 格式 / frontmatter：真实 parse_skill_file：文件名须 SKILL.md；frontmatter 正则；YAML 失败写 diagnostics 槽不打断扫描；name/description 非空必填；license 可选；allowed-tools 空格串或 YAML 序列（字符串形式做便携别名归一）；required-secr
- **Codex CLI**：SKILL.md 格式 / frontmatter：顶部 --- 包裹 frontmatter，声明 name 与 description；name 缺省用目录名兜底，description 缺失判坏文件；教学 parseSkillMd 行级解析 key:value 并剥成对引号（第 24 章）。；发现路径 / 来源优先级：多 root 顺序遍历，同 root 内字典序，先发现
- **Hermes Agent**：SKILL.md 格式 / frontmatter：路径 <home>/skills/<name>/SKILL.md，frontmatter 含 name/description，正文按需加 references/；技能正文软预算真实约 24k 字符（mini 简化成 300 行提醒 W102），常驻规则留 SKILL.md、话题深度移 references/。；发现路径 / 

## pack_13 · # 第 13 节 · 七样本横向素材

- **PI Agent**：Shell / PTY / 文件系统：bash 工具走 node:child_process 的 exec（非 PTY），cwd 为 workspace，timeout 默认 30000 ms，maxBuffer 1MB，windowsHide:true；文件类工具用 node:fs/promises，全部限制在 workspace 内。；沙箱后端 / 档位（如 Seatbel
- **DeepAgents**：Shell / PTY / 文件系统：教程内置工具集无 shell/execute 类工具；文件系统由后端抽象：MemoryBackend（内存字典）、DiskBackend（本地目录）、CompositeBackend（前缀路由）（第6、7章）。；沙箱后端 / 档位（Seatbelt、Landlock、三档权限…）：教程未实现任何沙箱后端或权限档位；0.7.37 文件权限 a
- **DSH / Cordis**：Shell / PTY / 文件系统：；Shell：ShellService 独占型调度，setProvider 已有 provider 抛 Shell Provider 已存在，请先卸载旧 Provider，返回 disposer 按名字清空；getProviderName()；execute(command) 无 provider 抛 尚未注册 Shell Provider
- **OpenCode**：Shell / PTY / 文件系统：ShellService.run 超时竞速（timeoutMs 兜底默认 10000ms；shell 工具入参 timeoutMs ?? 5000）；超时返回 timedOut 与退出码 124，非零退出带 exit code 与 stderr；PtySession 逐行 write 记录 $ <line> transcript。Virtu
- **DeerFlow**：Shell / PTY / 文件系统：真实 CommandScope：token/cancelled/cleaned/lock/processes；check() 抛 CommandScopeCancelled；CommandScopes；command_owner ContextVar，ENV DEERFLOW_COMMAND_OWNER；取消的排队命令不能占锁等他者 IO（
- **Codex CLI**：Shell / PTY / 文件系统：；教学 VirtualShell.run 按 sessionId 共享 cwd 与历史；内置命令 pwd / cd / ls / cat / echo / mkdir / touch / rm / grep / wc / sleep / curl；复合命令按 ; && || 拆分，&& 短路；写操作被拒退出码 1，curl 被拒退出码 7（
- **Hermes Agent**：Shell / PTY / 文件系统：终端工具编排可插拔后端；本地后端直接在本机进程树跑命令，工作目录可配置，环境变量以本机 os.environ 为底叠加调用方传入项；真实另有本地 Python 路径注入、本地密钥交接、本地环境策略等加厚件。；沙箱后端 / 档位：

## pack_14 · # 第 14 节 · 七样本横向素材

- **PI Agent**：审批流 / 决策类型（once / always / reject / ask…）：；真实 PI：扩展拦截 + 扩展 UI 确认；在 tool_call 事件判断工具是否属高风险类别（写文件、执行命令），需审批时向用户展示工具名与参数，等待允许/拒绝，并把结果写入审计记录。
- **DeepAgents**：审批流 / 决策类型（once / always / reject / ask…）：decisions 列表与待处理 action requests 一一对应；常见类型 approve（按原参数执行）、reject（不执行，返回拒绝错误）；部分版本支持 edit（修改参数后执行，支持程度因版本而异）；每个 decision 可带消息说明（第22章「HITL 决策类型、拒绝与生产
- **DSH / Cordis**：审批流 / 决策类型（once / always / reject / ask…）：ApprovalService（approval.ts，第 15 章）策略 ApprovalPolicy 三档：always-allow（直接 true）、always-deny（直接 false）、ask（从 FIFO answers 队列 shift()，无答案默认 false）。构造默认 
- **OpenCode**：审批流 / 决策类型（once / always / reject / ask…）：规则判定 ask 时 ApprovalService.ask 生成请求、发 permission.asked（带 request id/action/resource/detail）、等待客户端 permission.reply。三态：once 仅本次放行；always 存成规则（shell 存
- **DeerFlow**：审批流 / 决策类型：真实 ToolApprovalMiddleware 共享 Ask / Auto / Full 三种模式的操作绑定与强制内层护栏；决策 approved / denied；状态机 pending → approved / denied / expired；决策人、原因写入审计；终态请求不可再决策（第 25 章）。mini ApprovalPolicy：alw
- **Codex CLI**：审批流 / 决策类型（once / always / reject / ask…）：；真实 AskForApproval（protocol.rs:1167）：UnlessTrusted / OnRequest / Granular / Never。
- **Hermes Agent**：审批流 / 决策类型（once / always / reject / ask…）：；ApprovalPolicy 三态构造参数：interactive（是否有人可问）、yolo（是否旁路）、approver（审批回调）。决策顺序：无危险规则 → no_rule 直接放行；开 yolo → yolo_bypass 旁路；非交互态 → unattended_blocked 拒绝；

## pack_15 · # 第 15 节 · 七样本横向素材

- **PI Agent**：规划机制名称（TodoList / Goal / Plan / todo 工具…）：PI 内核不内置 plan mode、不内置 todo 工具；默认规划能力来自系统提示（先理解目标、先读相关文件再修改、完成后验证）与精简工具集。教学扩展示例：write_todos 工具 + tool_call 计划闸门 + appendEntry 记录。；是否有默认规划（没有就明确写「默认没
- **DeepAgents**：规划机制名称：真实为 LangChain TodoListMiddleware（注册 write_todos 工具、维护 todos 状态）；教学为 PlanningMiddleware（第11章「任务规划边界」、第12章「TodoListMiddleware 与任务清单」，planning.py 全文 81 行）。；是否有默认规划（没有就明确写「默认没有」）：0.7.37 默
- **DSH / Cordis**：规划机制名称（TodoList / Goal / Plan / todo 工具…）：PlanningService（planning.ts，第 16 章）三部分：goal?: string（长期方向）、plans: Plan[]（{ id, markdown, approved }）、todos: TodoItem[]（{ id, title, status }）。方法：set
- **OpenCode**：规划机制名称（TodoList / Goal / Plan / todo 工具…）：todo 工具写会话 todo 列表（meta.todos）；GoalService 在会话将 idle 时由隐藏 reviewer 给五态判决 done / continue / blocked / paused / wait；plan 是只读规划型内置 agent（第15、21、24章）。；
- **DeerFlow**：规划机制名称：双轨——todos（待办清单，merge_todos）与 goal（线程级完成条件与证据，merge_goal）；两者 reducer、判定与生命周期不同，不可混淆（第 10 章、第 31 章翻车点）。GoalState：objective、status、last_evaluation(satisfied/blocker)、continuation_count、n
- **Codex CLI**：规划机制名称（TodoList / Goal / Plan / todo 工具…）：内置工具 update_plan，产出 plan 条目进 Thread 展示；plan 条目不进模型输入（modelInputFromItems 跳过 plan / error / context_compaction）（第 2、12 章）。；是否有默认规划（没有就明确写「默认没有」）：教程未涉
- **Hermes Agent**：规划机制名称（TodoList / Goal / Plan / todo 工具…）：教程未涉及独立规划模块或计划状态机。唯一规划相关工具是 agent 级拦截工具 todo_list（_AGENT_LOOP_TOOLS 之一，循环内联执行，读写 agent 自身待办状态）。；是否有默认规划（没有就明确写「默认没有」）：教程未描述默认规划流程、计划生成器或 ReAct 之外的多步

## pack_16 · # 第 16 节 · 七样本横向素材

- **PI Agent**：机制名 / 内置 subagent 列表：无内置子智能体；扩展注册一个 task 工具，参数 description（必填）+ 可选 agent 类型。真实工程方向另需深度限制、超时与中断传播、并行上限、父级追踪标识、结果大小截断、子 Agent 能否写文件等，教学均未实现。；隔离 vs fork / 上下文继承：最小实现创建新 Agent 实例，使用与主 Agent 相同 s
- **DeepAgents**：机制名 / 内置 subagent 列表：SubAgentMiddleware + task 工具；若规格中无同名子代理，默认自动插入 general-purpose（描述「通用子智能体，适合委派需要独立上下文的多步子任务」）；重名抛 ValueError("duplicate subagent names")（第13章「子智能体：isolated 默认边界」，subagent
- **DSH / Cordis**：机制名 / 内置 subagent 列表：SubagentRegistry（subagents.ts，第 18 章）注册表型服务；SubagentProvider 契约 name + run(task, options)；教学实现 InProcessSubagentProvider 把 runner 函数包成 Provider。；真实 DSH 六类 Provider（第 18 
- **OpenCode**：机制名 / 内置 subagent 列表：subagent 工具（runtime startSubagent）；内置可作子代理：general（通用）、explore（只读探索）、compaction/title/summary（隐藏）；build/plan 为 primary，不能当子代理（第21、22章）。；隔离 vs fork / 上下文继承：子会话是普通 session
- **DeerFlow**：机制名 / 内置 subagent 列表：SubagentExecutor + SubagentConfig + Registry + SubagentExecutionCapacity + turn_budget + acceptance_checks + status_contract（第 18–20 章）。注册表三来源：内置 BUILTIN_SUBAGENTS、托管（持久
- **Codex CLI**：机制名 / 内置 subagent 列表：AgentManager（教学 agents.ts）；SubagentRecord 字段 agentId / threadId / role / parentThreadId / depth / status / messages；工具 spawn_agent / send_message / wait_agent（kind multi
- **Hermes Agent**：机制名 / 内置 subagent 列表：delegate_task（单任务）/ delegate_tasks（并行多任务）；真实 tools/delegate_task_tool.py、tools/delegate_tool_tasks.py、agent/subagents/（spawn.py、config.py）。；隔离 vs fork / 上下文继承：全新会话、隔离上下文

## pack_17 · # 第 17 节 · 七样本横向素材

- **PI Agent**：Agent Teams / Workflow / agent registry / message board / ACP / SDK：教程未涉及 Agent Teams、Workflow、agent registry、message board 或 ACP。多代理协作层面仅有网关 Gateway：把多个客户端连接路由到多个会话 Agent，attach 切会话、list_se
- **DeepAgents**：Agent Teams / Workflow / agent registry / message board / ACP / SDK：当前为「主代理通过 task 工具调用专员子代理」的层级委派，不是多个平等 Agent 自由群聊；平等交接、自动调度、子代理间通信、LangGraph 多节点编排不在本框架默认能力内（第15章「综合任务拆解模式与多智能体协作原则」）。；前端（T
- **DSH / Cordis**：Agent Teams / Workflow / agent registry / message board / ACP / SDK：；mini_dsh 没有真正的 Workflow 调度器：JobService 只管单任务状态，SubagentRegistry 只管按名找执行者；Agent Teams 仅用 JobService + SubagentRegistry 表达任
- **OpenCode**：Agent Teams / Workflow / agent registry / message board / ACP / SDK：教程未涉及 Teams、Workflow、message board、ACP 协议；agent 注册表即 agents Map（builtinAgents + .opencode/agents/*.md 自定义），子代理经 subagent 工
- **DeerFlow**：Agent Teams / Workflow / registry / ACP / SDK：教程未涉及 Agent Teams、message board、ACP 协议；子代理经内部 SubagentExecutor 委派与注册表装配，不暴露通用多代理协作总线（第 18 章）。真实依赖方向上 harness 可被 CLI、网关、调度器、子代理内嵌等多种宿主装配（附录 D.1 题
- **Codex CLI**：Agent Teams / Workflow / agent registry / message board / ACP / SDK：教学 agent registry + 单向追加消息板（占位语义，见第 16 节）；真实消息板按会话身份保存、句柄释放后回收、无持久化，向已有线程投递走 control.rs:145 send_input。ACP 等其他协作协议：教程未涉及。；
- **Hermes Agent**：Agent Teams / Workflow / agent registry / message board / ACP / SDK：教程未涉及 Agent Teams、共享消息板或外部 agent registry；唯一多代理形态是第 16 节的子代理委派（隔离上下文、独立预算、结果回灌）。ACP 编辑器协议见第 4 节。；前端（TUI / Web / Gateway 平台

## pack_18 · # 第 18 节 · 七样本横向素材

- **PI Agent**：Cron / Schedule / Jobs / 后台运行：教程未涉及 cron、定时任务、后台 job 或无人值守调度。；无人值守的安全边界：教程未设专门的后台任务安全边界；相关约束分散在审批/超时/沙箱章节（见第13、14章）：危险命令拦截、abort 超时中断、工具结果截断。
- **DeepAgents**：Cron / Schedule / Jobs / 后台运行：教程未涉及。；无人值守的安全边界：教程未涉及定时/无人值守调度；相关边界为 recursion_limit 不限制成本，生产应在调用方按会话累计 token 与工具调用次数、检测重复调用熔断、为单次 invoke 设墙钟超时，超限保留检查点后中止（第4章「进阶追问与失败路径」）。
- **DSH / Cordis**：Cron / Schedule / Jobs / 后台运行：JobService（jobs.ts，第 17 章）内存 Map 存 Job；create(id, task, schedule = 'manual') 初始 queued；run(id) 置 running、写 result = 已执行：${task}、直接变 done（无 await 真实工作）；cancel(id
- **OpenCode**：Cron / Schedule / Jobs / 后台运行：真实 schedule 支持 in / at / every / cron 四种语法，状态存 KV 并带租约（第24章）。教学 ScheduleService 仅 everyMs 周期：create({sessionID, everyMs, prompt, startAt?})，tick(nowMs) 到期后拿 lea
- **DeerFlow**：Cron / Schedule / Jobs / 后台运行：真实 Scheduler 只产出“何时跑”的判定，不装配执行策略；cron/once/间隔三类计划。normalize_cron_expression 去空白后字段数必须为 5；时区经 ZoneInfo 校验，非法时区抛 ValueError；once 时刻序列化到 UTC，无时区偏移墙钟时间保持原样；MAX_INTE
- **Codex CLI**：Cron / Schedule / Jobs / 后台运行：教程未涉及 Cron、Schedule、Jobs 或后台任务调度。；唯一后台任务：真实 rollout recorder 的后台 writer task（见第 5 节）；教学 rollout 仅在显式给出真实临时目录时启用，避免案例默认写盘（runtime.ts 装配段）。
- **Hermes Agent**：Cron / Schedule / Jobs / 后台运行：；Cron 任务声明式落盘 jobs.json，原子写（先 .tmp 再 replace）；mini CronJob 字段 id/name/schedule/prompt/skills/deliver/enabled/next_run/last_run/last_status/run_count。

## pack_19 · # 第 19 节 · 七样本横向素材

- **PI Agent**：日志 / 轨迹 / 快照 / VCR / 诊断：；教学无独立日志模块，可观测性完全依赖事件流：collectEvents 收集事件数组、eventTypes 映射类型序列断言顺序；扩展加载失败/处理器抛错写入 diagnostics（宿主可展示而不中断运行）。
- **DeepAgents**：日志 / 轨迹 / 快照 / VCR / 诊断：教学 trace 事件流可复盘；脚本模型 requests、bound_tool_names 可断言「模型看到哪些工具、系统提示是否注入记忆/技能目录、第几轮历史被压缩」（第3章）。17 份快照位于 outputs/expected/<stem>.txt，run_all.py --check 逐字比对；归一化覆盖 session_
- **DSH / Cordis**：日志 / 轨迹 / 快照 / VCR / 诊断：；回放：按 Session.events 顺序重放，重建消息与工具调用（第 28 章）。
- **OpenCode**：日志 / 轨迹 / 快照 / VCR / 诊断：EventHub.log 是只追加审计材料，按 seq 可回放重建模型当时看到的输入；ScriptedProvider.requests 记录每次请求快照；ToolOutputStore 记录 spill 元数据；HookBus.calls 记录 hook 调用轨迹。VCR：自定义 fetch 包住真实请求把方法/URL/响应体按
- **DeerFlow**：日志 / 轨迹 / 快照 / VCR / 诊断：真实有 RunJournal 回调采集、token 用量追踪、LangfuseMemoryCallbacks（记忆 LLM 调用上观测平台）、装配观察者 notify_agent_assembled、子代理回执与验收裁决、工作区变更账本与指纹（第 6、22、27、28 章）。mini：每轮 trace 记录中间件命中明细与 dat
- **Codex CLI**：日志 / 轨迹 / 快照 / VCR / 诊断：；EventLog 事件流（seq 单增、可订阅 / 回放）；rollout JSONL 逐条落盘；工具调用轨迹（调用号 / 工具名 / 成败 / 耗时 / 批次序号 / 备注）；approvalRecords（kind / command / path / decision / decidedBy）；hookCalls（hook
- **Hermes Agent**：日志 / 轨迹 / 快照 / VCR / 诊断：；回调：真实 run_agent.py 构造期 20+ 回调形参（工具开始/完成、终端读取、预览、连接、主题、通知、事件、反应等），按职责归并为 8 类 CALLBACK_KINDS：tool_progress / thinking / reasoning / clarify / step / stream_delta / too

## pack_20 · # 第 20 节 · 七样本横向素材

- **PI Agent**：扩展点（插件 / middleware / hooks / 扩展 API）：扩展是默认导出 function (pi: ExtensionAPI) => void | Promise<void> 的模块；ExtensionAPI 四能力：on(event, handler) 订阅/拦截事件、registerTool(tool) 注册模型可调用工具、registerCommand
- **DeepAgents**：扩展点（插件 / middleware / hooks / 扩展 API）：；自定义 AgentMiddleware：按需实现 before_agent / before_model / modify_request / wrap_model_call / after_model / wrap_tool_call / after_agent（第20章「自定义 Middlewar
- **DSH / Cordis**：扩展点（插件 / middleware / hooks / 扩展 API）：；插件单元：Plugin 可为 PluginDefinition（id?/name?/disabled?/config?/inject?/provide?/apply(ctx, config)）或插件函数；经 ctx.plugin(plugin, config?) 挂载（types.ts / conte
- **OpenCode**：扩展点（插件 / middleware / hooks / 扩展 API）：三种扩展点（第25章「三种扩展点与它们的权限面」）：① 注册表 registry.register(Tool.make(...))，namespace 分组、codemode 默认 true，模型经 execute 调用；② hook 插件：installPlugin(hooks, {id, setup
- **DeerFlow**：扩展点（插件 / middleware / hooks / 扩展 API）：；中间件：AgentMiddleware 生命周期钩子 before_agent/after_agent/before_model/after_model/wrap_tool_call/awrap_tool_call；custom_middlewares 可注入链；IsolatedMiddleware 
- **Codex CLI**：扩展点（插件 / middleware / hooks / 扩展 API）：；MCP（stdio 外部服务器工具 / 资源）、Skills（SKILL.md 按需注入）、Hooks（生命周期拦截）、Code Mode（工具即代码沙箱）、多代理注册表；声明式配置 config.toml / requirements.toml 约束扩展。真实另有 plugins 面（plugins
- **Hermes Agent**：扩展点（插件 / middleware / hooks / 扩展 API）：；插件三来源（mini）：user（home/plugins/<name>/plugin.py）、project（<project>/.hermes/plugins/<name>/plugin.py）、entry_point；真实另有 bundled；优先级 project > user > bundl