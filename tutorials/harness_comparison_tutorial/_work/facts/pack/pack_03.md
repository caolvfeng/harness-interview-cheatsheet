# 第 3 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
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


<!-- ===== DeepAgents ===== -->
## 3. 主循环（Loop）

- 名称与入口：
  - 真实口径：DeepAgents 不自研 Agent Loop；`create_deep_agent` 组装完中间件后调用 LangChain `create_agent`，底层由 LangGraph 图（模型节点、工具节点、条件边）驱动（第4章「主循环：不自研 Loop，交给 LangChain create_agent」）。
  - 教学口径：`MiniDeepAgent._run`，`while turns < max_turns`（mini_deepagents/loop.py，文件共 246 行；`_run` L127–175、工具与权限段 L176–246）。
- 一次 turn / step 的步骤序列（mini `_run`）：
  1. `turns` 递增，trace 追加 `model_call` 事件；
  2. 构造 `ModelRequest`：system_prompt + `SystemMessage(content=state.system_prompt)` + 历史消息 + 注册表全部工具；
  3. 按声明顺序对所有中间件执行 `before_model`；
  4. 按声明顺序执行 `modify_request` 修改请求；
  5. `reversed(self.middleware)` 逆序包装 `wrap_model_call` 形成洋葱，调用模型；
  6. 逆序执行 `after_model`；
  7. 把 `AIMessage(content, tool_calls)` 追加进 `state.messages`，trace 记 assistant 事件；
  8. 无 tool_calls：执行 `after_agent`，检查 `continue_loop`（Rubric 修订靠它触发），`continue_loop=False` 返回 `completed`，为真则 continue；
  9. 有 tool_calls：`_interrupt_reasons` 检查审批/权限中断；命中则保存 `PausedRun`，返回 `interrupted`；
  10. 逐个执行工具：`_run_tool` 内逆序包装 `wrap_tool_call` 洋葱，回填 `ToolMessage(content, tool_call_id, name, is_error)`；
  11. 超过 `max_turns` 返回 `max_turns`（第4章；loop.py 源码段）。
- 停止条件 / 最大轮次 / 中断点：
  - 真实：模型不再返回工具调用时，条件边路由到结束节点；循环次数不由 DeepAgents 控制，仅通过 `.with_config({"recursion_limit": 9999})` 抬高 LangGraph 图步数上限（第2、4章）。
  - 教学：`max_turns` 硬上限；中断点在工具调用前（`_interrupt_reasons`）。
  - `recursion_limit=9999` 的代价：只抬高步数上限，不限制成本、不限制模型重复调用工具、不提供超时；模型陷入「调工具→报错→再调」死循环时只会烧更多 token（第4章「进阶追问与失败路径」）。
- 与别家不同的地方：Loop 控制权在 LangChain/LangGraph；DeepAgents 只叠加中间件钩子 `before_agent / before_model / wrap_model_call / after_model / wrap_tool_call / after_agent`；不实现 while 循环、不做图调度（第4章）。


<!-- ===== DSH / Cordis ===== -->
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


<!-- ===== OpenCode ===== -->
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


<!-- ===== DeerFlow ===== -->
## 3. 主循环（Loop）

- **名称与入口**：真实执行底座是 LangGraph 图（非自研 loop）；worker 侧入口 `run_agent(bridge, run_manager, record, *, ctx, agent_factory, graph_input, config, thread_incarnation, stream_modes, stream_subgraphs, interrupt_before, interrupt_after, knowledge_scope)`（`runtime/runs/worker.py` L1154，文件 4649 行）。mini 入口 `LeadAgent.run(thread_id, input_text, run_id, user_id, interactive, event_sink)`；循环节点顺序 `prepare → agent → tools → (agent 直到无调用)`（第 29、31 章）。
- **一次 turn / step 的步骤序列**（mini 教学链，第 5、31 章白板图）：
  1. prepare 节点：初始化 thread_data（`/mnt/user-data/{workspace,uploads,outputs}`）、todos/goal，解析斜杠命令激活技能。
  2. 中间件 pre_model 钩子依次跑：线程数据→上传清单→沙箱→摘要→标题→待办→看图→澄清→用量→记忆→技能激活→工具输出预算（mini 默认 12 个）。
  3. 模型调用：装配可见工具 schema，产出回复或 tool_calls。
  4. 工具执行：回执缓存→取工具→审批检查→参数校验→handler→结果包装。
  5. 工具结果回写状态，进入下一回合；无 tool_call 则结束。
- **停止条件 / 最大轮次 / 中断点**：
  - mini `AppConfig.recursion_limit=12`；policies 中 `max_turns=8`；子代理默认 `max_turns=4`（第 1、6 章）。
  - 真实 turn 预算经 `turn_budget.py` 换算成 LangGraph `recursion_limit`：recursion_limit 数的是超步（每个图节点一次），每条中间件 hook 编译成自己的节点（`{middleware}.before_model`、`{middleware}.after_model`），一个回合成本 = before_model 节点 + model + after_model 节点 + tools；不能把 `max_turns` 直接透传成 recursion_limit（第 19 章）。
  - 中断点：审批中断（`__interrupt__`）、GraphBubbleUp（interrupt/pause/resume）穿透上抛；LoopDetectionMiddleware（`max_repeats=3`）可选，不在默认链（第 5、12 章）。
- **RunManager 运行态**：真实 `RunManager` 持有 `_runs`（run_id→RunRecord）与 `_runs_by_thread`（thread_id→有序集合）二级索引；`asyncio.Lock + AsyncKeyedLockTable` 做准入/快照锁；可选 `RunStore` 持久化；`persistence_retry_policy`；记录 `worker_id`；心跳任务与孤儿恢复 `RecoveryTerminalPublisher`；终态提交凭证先暂存确认落库再定稿（第 3 章）。心跳开启时用 `RunOwnedSaver` 包裹 checkpointer，使检查点归属当前 run，便于取消/回滚按 run 清理；预运行快照完成前收到取消 fail-closed（0.4、第 29 章）。
- **与别家不同的地方**：真实图执行与 checkpoint 由 LangGraph 承担，DeerFlow 只在图之上填装配、上下文、工具、服务面；mini 为离线教学自实现极简 StateGraph，不能把教学替代品说成生产实现（附录 D.1 题 1、附录 E.1）。mini `create_run` 生成 `run-0001` 格式；`cancel` 对终态 run 返回 False；`execute` 三路返回 dict(status/output/error/checkpoint_id)、二元组或普通字符串；异常→failed，错误码 `runner_error`；成功事件输出截到 200 字符；取消事件幂等（第 3 章）。demo_03：run-0001 completed（finished_seq 3）、run-0002 failed（runner_error，finished_seq 3）、run-0003 cancelled（finished_seq 2），共 8 事件，线程 `t-lifecycle`（第 3 章）。


<!-- ===== Codex CLI ===== -->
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


<!-- ===== Hermes Agent ===== -->
## 3. 主循环（Loop）

- **名称与入口**：同步核心 `run_conversation()`；内部用后台线程发请求、主线程监听中断事件；mini 实现于 `loop.py`（465 行）。（0.2、第 6 章）
- **一次 turn / step 的步骤序列**（九步生命周期，第 6 章 6.1）：
  1. 追加用户消息并持久化。
  2. 复用冻结 prompt（首次 `prompt_frozen`；复用 `prompt_ready`/`prompt_reused`）。
  3. 预检压缩（50% 阈值）。
  4. 按模式构建 API 消息。
  5. 注入临时通知层（`<system-notice>` 贴最后一条 user 消息）。
  6. 缓存标记（仅 Anthropic 模式打 `cache_control`）。
  7. 可中断 API 调用。
  8. 工具调用回环：assistant(tool_calls) 落库 → 执行工具 → 按序回填 tool 结果 → 回到循环。
  9. 纯文本收尾落库；轮末 `memory_manager.sync_all` 把本轮对话同步给外部记忆提供者。
- **停止条件 / 最大轮次 / 中断点**：
  - 迭代预算 `IterationBudget`（真实 `agent/iteration_budget.py` L26–57）线程安全 `consume/refund`；`execute_code` 类程序化工具调用 refund 不占预算；父子各持一份预算。（第 7 章 7.3）
  - **口径冲突**：文档/`AGENTS.md:15` 常写 max_turns 默认 500；锁定源码 `hermes_cli/config.py` `resolve_turn_limit` 未配置解析为不限（`TURN_LIMIT_UNLIMITED`）；mini 教学镜像按 500 取默认。（第 7 章、第 21 节冲突 2）
  - 中断点 `_interruptible_api_call`：worker 线程把结果/异常放进字典盒子，线程名 `hermes-api-call`（daemon）；主线程轮询 `_interrupt_event`（`threading.Event`），`t.join(0.005)`；事件置位即返回 `None`，盒子里那份响应不再取用，半截响应不落历史。（0.2、第 7 章 7.1）
  - 预算耗尽输出预算耗尽摘要；`AgentResult.budget_exhausted` 标记。（第 6、7 章）
- **与别家不同的地方**：
  - 交互工具集合 `{"clarify", "ask_user"}` 强制串行；多个工具用 `ThreadPoolExecutor(max_workers=min(4, n))` 并发提交，futures 列表按原调用顺序构造，再逐个 `f.result()` 取回——谁先完成不影响回填顺序。（第 7 章 7.2）
  - 真实循环按职责拆进上百个 `turn_*.py`：`turn_request_assembly / turn_api_call / turn_tool_round / turn_context_compaction / turn_final_response / turn_finalizer`；prompt 恢复/重建由 `_restore_or_build_system_prompt`（`conversation_loop.py` L805–830）完成：先从会话库读已缓存 prompt，校验与当前运行时（模型、能力面）是否匹配，匹配则复用；行状态 `missing/null/empty/present`。（第 6 章 6.2、附录 B 第 6 章）
  - 工具调用参数损坏有标记位 `_TOOL_CALL_ARGUMENTS_CORRUPTION_MARKER`（issue #15236）。（0.1）
