# 第 15 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 15. 任务规划

- **规划机制名称（TodoList / Goal / Plan / todo 工具…）**：PI 内核不内置 plan mode、不内置 todo 工具；默认规划能力来自系统提示（先理解目标、先读相关文件再修改、完成后验证）与精简工具集。教学扩展示例：`write_todos` 工具 + `tool_call` 计划闸门 + `appendEntry` 记录。（第9章 9.1、第10章 10.1）
- **是否有默认规划（没有就明确写「默认没有」）**：默认没有。内核不维护待办清单；待办状态若放进内核，还要处理压缩是否保留、子智能体是否继承、会话恢复如何重建等同步问题，这是 PI 选择不内置的理由。（第9章 9.1、9.2）
- **计划闸门 / 完成判定**：
  - 闸门：`SIDE_EFFECT_TOOLS = {write, edit, bash}`；调用这些工具前，若不存在状态为 `in_progress` 的待办，返回 `block` 并提示先 `write_todos` 登记。（第10章 10.1）
  - `TodoItem { id:number; content:string; status:'pending'|'in_progress'|'completed' }`；同一时间最多一项 `in_progress`，否则工具返回 `isError`；注册斜杠命令 `/todos` 查看清单；`appendEntry('todos', …)` 留痕。（第10章 10.1）
  - 完成判定：教学未实现自动把待办标记 completed；规划组成三职责 = 显式待办状态、执行前计划闸门、可观测与持久化。（第9章 9.2、第10章 10.2）


<!-- ===== DeepAgents ===== -->
## 15. 任务规划

- 规划机制名称：真实为 LangChain `TodoListMiddleware`（注册 `write_todos` 工具、维护 `todos` 状态）；教学为 `PlanningMiddleware`（第11章「任务规划边界」、第12章「TodoListMiddleware 与任务清单」，planning.py 全文 81 行）。
- 是否有默认规划（没有就明确写「默认没有」）：0.7.37 默认没有。主栈未挂 TodoListMiddleware，首轮绑定工具清单只有文件工具加 `task`，无 `write_todos`；仅 `openai_codex` 等 harness profile 经 `extra_middleware` 显式加入，或由调用方 `create_deep_agent(middleware=[...])` 自定义传入（第11章）。
- 计划闸门 / 完成判定：教学 `enforce_gate=True` 时，`write_file/edit_file/delete`（`MUTATING_TOOLS`）前要求至少一个 `in_progress` 任务，否则返回带 `blocked_by_plan_gate=True` 元数据的错误结果并记入 `blocked_calls`；todos 每项 `content` + `status`（`pending / in_progress / completed`），语义为整表重写而非增量 patch。真实「只允许一个 in_progress」「无 in_progress 不允许写文件」属更强策略，需自定义中间件或额外提示约束（第12章）。
- 不默认开启的原因：规划增加额外模型调用与 token 消耗；不同模型对 plan-and-execute 提示词契合度不同；TodoListMiddleware 维护状态字段需与自定义 state_schema 协同（第11章）。
- 闸门取舍与失败模式：硬闸门能减少模型忘记规划就乱写的情况，但也可能卡住简单任务，或诱导模型为通过闸门形式化填一个 in_progress 任务；生产折中是只对多步、写操作密集或高风险任务启用，并配合清晰错误提示引导修正。`write_todos` 语义是每轮提交完整清单而非增量 patch，旧状态被覆盖；常见失败模式是模型永远只标一项 in_progress、其余全 pending 占位不推进；闸门应要求「有且仅有一个 in_progress」或「推进后必须变化」，并对连续多轮清单不变做无进展计数，超限拒绝继续交回上层；并行子代理各写整表会丢更新，需局部更新/加锁/单写者（第12章「进阶追问」）。


<!-- ===== DSH / Cordis ===== -->
## 15. 任务规划

- **规划机制名称（TodoList / Goal / Plan / todo 工具…）**：`PlanningService`（planning.ts，第 16 章）三部分：`goal?: string`（长期方向）、`plans: Plan[]`（`{ id, markdown, approved }`）、`todos: TodoItem[]`（`{ id, title, status }`）。方法：`setGoal`、`addPlan(id, markdown)`（初始 `approved=false`）、`approvePlan(id)`（找不到抛 `计划不存在：${id}`）、`listPlans`、`addTodo(id, title)`（初始 `status='pending'`）、`updateTodo(id, status)`（找不到抛 `待办不存在：${id}`）、`listTodos`。
- **是否有默认规划**：Loop 不自动生成 Plan/Todo；规划状态由服务内部维护，工具调用不强制经过规划（第 9 章 / 第 16 章）。
- **计划闸门 / 完成判定**：教学版**没有把 Plan 闸门接到工具执行管线**：即使 plan 未批准，工具也不会自动被拦；真实 DSH 计划闸门会在 pre-execute 检查是否存在已批准计划。Todo 也没有每轮重写/无进展检测，模型可长期占位 in_progress；生产要把 approved 作为工具执行前置条件，并对 todo 变化做无进展计数熔断（第 16 章）。


<!-- ===== OpenCode ===== -->
## 15. 任务规划

- 规划机制名称（TodoList / Goal / Plan / todo 工具…）：`todo` 工具写会话 todo 列表（`meta.todos`）；`GoalService` 在会话将 idle 时由隐藏 reviewer 给五态判决 `done / continue / blocked / paused / wait`；`plan` 是只读规划型内置 agent（第15、21、24章）。
- 是否有默认规划（没有就明确写「默认没有」）：Loop 本身**默认没有**规划步骤；不自动生成计划，计划靠模型调 `todo` 工具或选 `plan` agent；Goal 评审循环需 `set(sessionID, objective)` 后才启用。
- 计划闸门 / 完成判定：Goal 两保险丝——`maxRounds=50`、`maxNoProgress=3`；连续三轮 `continue` 视为无进展自动 `paused`；模型提交进展调 `noteProgress` 清零无进展计数。`continue` 注入「Continue working on the goal…」steer 消息开下一轮；`done/paused/blocked` 结束该 goal（第24章「Goal 评审循环与 Schedule 定时触发」）。
- todo 工具与 plan agent：`todo` 工具入参 `{todos: [{id, title, status}]}`，直接覆写 `session.meta.todos`；`status` 取 `pending/in_progress/completed`。`plan` 是只读规划型内置 agent：edit/write 默认 deny，仅允许在 `~/.opencode/plan/*` 落计划；规划产物是计划文本与 todo 列表，不是自动执行的工作流（第21、15章）。


<!-- ===== DeerFlow ===== -->
## 15. 任务规划

- **规划机制名称**：双轨——`todos`（待办清单，`merge_todos`）与 `goal`（线程级完成条件与证据，`merge_goal`）；两者 reducer、判定与生命周期不同，不可混淆（第 10 章、第 31 章翻车点）。`GoalState`：`objective、status、last_evaluation(satisfied/blocker)、continuation_count、no_progress_count、max_continuations、max_no_progress_continuations`；`GoalCommand /goal` 四意图 `status/clear/set/from_chat`（第 10 章）。
- **是否有默认规划**：mini `AppConfig.features.plan_mode=True`（记忆、mcp 同为 True）（第 1 章）；教程未声明 DeerFlow 内置独立规划器/planner；规划进度落在 todos，完成条件落在 goal。注意对比侧事实：DeepAgents 默认主栈没有 write_todos（第 30 章，属对比口径）。
- **计划闸门 / 完成判定**：真实 `should_continue_goal`：satisfied→False；blocker 不在 `CONTINUABLE_GOAL_BLOCKERS`→False；再查预算（`continuation_count < max_continuations` 且 `no_progress_count < max_no_progress_continuations`）。真实有隐藏延续轮；`external_wait` blocker 等外部结果唤醒（`goal_waits_for_external_result`）（第 10 章）。`DEFAULT_MAX_GOAL_CONTINUATIONS / DEFAULT_MAX_NO_PROGRESS_CONTINUATIONS` 具体数值教程未给出（常量名见 `runtime/goal.py`）。mini goal 缺省 `{status:active, condition:"", evidence:[]}`；`goal_completed`：condition 全部关键词出现在 evidence 文本即完成；mini 无延续循环（第 10 章）。


<!-- ===== Codex CLI ===== -->
## 15. 任务规划

- 规划机制名称（TodoList / Goal / Plan / todo 工具…）：内置工具 `update_plan`，产出 plan 条目进 Thread 展示；plan 条目不进模型输入（`modelInputFromItems` 跳过 plan / error / context_compaction）（第 2、12 章）。
- 是否有默认规划（没有就明确写「默认没有」）：教程未涉及默认自主 TodoList / Goal 规划器；未配置外部规划中间件时不自动生成计划。
- 计划闸门 / 完成判定：教程未涉及 plan 完成判定闸门或计划-执行闭环校验。
- 教学口径补充：plan 条目只用于展示与复盘，不约束模型下一步动作，也不参与模型输入投影；教程没有把规划做成默认开启的中间件或独立 TodoList 工具链，规划能力的缺口与 DeepAgents 默认不挂 TodoListMiddleware、需显式启用属于同类边界（第 2、12 章对照）。


<!-- ===== Hermes Agent ===== -->
## 15. 任务规划

- **规划机制名称（TodoList / Goal / Plan / todo 工具…）**：教程未涉及独立规划模块或计划状态机。唯一规划相关工具是 agent 级拦截工具 `todo_list`（`_AGENT_LOOP_TOOLS` 之一，循环内联执行，读写 agent 自身待办状态）。（第 18 章 18.4）
- **是否有默认规划（没有就明确写「默认没有」）**：教程未描述默认规划流程、计划生成器或 ReAct 之外的多步规划闸门；循环本身是「模型决定是否调用工具」的反应式回合。（第 3、18 章）
- **计划闸门 / 完成判定**：教程未涉及计划完成判定机制；回合结束判定为模型产出纯文本答复（末条必须 assistant 纯文本，R1–R6）。（0.3、第 3 章）
