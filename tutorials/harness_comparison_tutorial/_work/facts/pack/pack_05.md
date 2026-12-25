# 第 5 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 5. 中断与恢复

- **检查点 / 恢复机制**：
  - 教学：无持久化检查点；续跑入口 `runAgentLoopContinue`（要求上下文非空、末条不是 assistant）。需要持久化时教程给出的最小做法：每条新消息追加写 JSONL，恢复时逐行读出并过滤四类角色；压缩摘要作为一条 user 消息写入并记录压缩标记，加载时按序回放得到等价上下文。（第3章 3.1、第13章 13.2）
  - 真实 PI：会话树 + `CompactionEntry`；打开会话按树投影当前分支消息，压缩条目告诉加载器「此前历史已总结为这段摘要」，从而恢复等价上下文。（第13章 13.1、第6章 6.2）
- **中断类型（审批中断 / 工具中断 / 崩溃）**：
  - 审批/拦截中断：扩展 `tool_call` 返回 `{block, reason?}` 阻断工具执行（规划闸门、权限闸门、审批待批均走此路）。（第10章 10.1、第25章 25.1、第26章 26.1）
  - 工具中断：execute 阶段捕获工具抛错，收口为 `isError` 结果，不外泄为循环崩溃；找不到工具转 `missingToolError` 错误结果。（第3章 3.1 prepare/execute）
  - 模型/任务中断：`abort` 经 `AbortController` 中断模型流，返回 `aborted`；模型 `error` 结束本轮与任务。（第3章 3.1）
- **恢复的关键条件**：错误要分类处理——模型报错可退避重试；工具失败转成错误结果交模型自愈；主动取消/超时不应重试。真实 PI 的 `core/agent-session.ts`（4673 行）负责创建 Agent、会话文件、扩展事件、触发压缩、自动重试与上下文溢出恢复；教学把重试/恢复留作扩展点：外层捕获 `status==='error'` 退避重试、在 `prepareNextTurn`/轮间调 `compactMessages` 压缩、用 abort 配合 `AbortSignal` 处理超时。（第4章 4.2）


<!-- ===== DeepAgents ===== -->
## 5. 中断与恢复

- 检查点 / 恢复机制：真实口径——`interrupt_on` 显式配置或权限规则 `mode="interrupt"` 都会进入 `HumanInTheLoopMiddleware`；模型请求被标记工具时，图在工具节点前中断，首次 invoke 结果含 `__interrupt__`，其中 action request 描述待审批工具与参数；调用方用相同 config（同一 `thread_id`）`agent.invoke(Command(resume={"decisions":[...]}), config)` 恢复（第21章「HITL 中断与恢复：interrupt_on 与 checkpointer」，demo_15_hitl_resume.py）。
- 中断类型（审批中断 / 工具中断 / 崩溃）：
  - 审批中断：`interrupt_on` 工具名或权限 interrupt 规则命中，工具执行前暂停。
  - 工具拒绝：权限 `deny` 直接在 `_run_tool` 返回 `Permission denied` 错误结果，不暂停、不进入 HITL（第8章）。
  - 崩溃中断的持久化恢复：教程未涉及（第21章）。
- 恢复的关键条件：必须配置 checkpointer；已批准 call id 写入 `approved_call_ids`，真正执行时跳过二次 deny/中断判断；教学版 decision 缺省为 reject，未明确批准不执行；没有暂停态时 `resume` 抛 `RuntimeError`（第21、22章）。
- 权限 interrupt 与 interrupt_on 合并位置：`graph.py` 中 `_merge_fs_interrupt_on(_build_interrupt_on_from_permissions(...), interrupt_on)`（第22章「代码阅读」）。
- 教学版暂停与恢复对象：`PausedRun` 保存暂停时的 state、待执行 calls、原因映射 reasons、轮次 turns；`resume(decisions)` 按 call id 判断：批准则加入 `approved_call_ids` 并执行，拒绝则返回「Permission denied by human」错误工具消息后继续模型循环；decision 缺省为 reject；不在原因列表但 decision 为 approve 的调用仍允许执行并记录 approved_call_ids，便于人工主动放行（第21章；第22章自测题）。


<!-- ===== DSH / Cordis ===== -->
## 5. 中断与恢复

- **检查点 / 恢复机制**：教程未涉及专门的 checkpoint 实现。最接近的机制：① 追加式事件日志可完整重建模型曾看到的上下文，回放即按 `Session.events` 顺序重放（第 6 章 / 第 28 章）；② `Session.fork(id, inheritedEventCount = this.events.length)` 复制前 N 条事件并对 payload 做 `structuredClone`，避免父子共享可变对象（session.ts，第 6 章 / 第 19 章）。真实口径有 `dsh-session-checkpoint-policy` 包（base 包 package.json）。
- **中断类型（审批中断 / 工具中断 / 崩溃）**：
  - 审批中断：`ApprovalService.request` 返回 false 时，工具主体不运行，结果 `用户拒绝审批`（isError）（第 8 章 / 第 15 章）。
  - 工具中断：`tools/pre-execute` 置 `denied` 可拦截；审批后参数被改，默认执行器拒绝执行（第 8 章）。
  - 崩溃恢复：**教学版未实现**；JobService 无持久化，进程重启后任务状态丢失（第 17 章）。
- **恢复的关键条件**：教程未给出崩溃恢复条件；跨进程子代理恢复时须把选定事件投影成消息再序列化，不能把内部事件对象直接丢给外部（第 19 章）。任务调度的崩溃恢复、重复触发、并发重入、失败重试与租约均列为生产待补边界（第 17 章）。


<!-- ===== OpenCode ===== -->
## 5. 中断与恢复

- 检查点 / 恢复机制：`InputJournal` 每条输入状态 `admitted → delivered → completed`；`admitted` 不等于 `completed`。崩溃后 `recover()` 遍历未完成记录：会话壳缺失则按原 ID `restore`，补回 admitted/delivered 的用户消息（meta 标 `recovered`/`recovered-input`），再 `drain(..., {force:true})` 续跑（第8章）。真实口径：prompt 落 SQLite 后唤醒执行，恢复依靠数据库未完成输入记录；教学内核 journal 缺文件时 items 保持空数组不报错（等价空会话），文件 JSON 损坏则构造期 `JSON.parse` 抛错打断启动。
- 中断类型（审批中断 / 工具中断 / 崩溃）：审批 ask 挂起等待 `permission.reply`；before hook `reject`；权限 deny；工具 `__error`/抛异常变 isError；进程崩溃（`crashAt` 模拟）。drain 因异常退出时 `finally` 只清 running/发 idle/唤醒 waiters，不自动重投剩余 queue 项——下一条 prompt 进入时才 `deliver(all)` 带上，生产路径应在启动/recover 按 delivery 重放 admitted 的 queue 项（第8章失败路径）。
- 恢复的关键条件：journal 记录存在且状态非 completed；会话元数据（agent/model）可从 journal 首条还原；已 delivered 消息要按日志补回避免半截历史。教学内核 `recover()` 返回 `{resumed: string[], results: DrainResult[]}`。
- Journal 两条易漏失败路径：journal 文件不存在时 items 保持空数组、不报错，等价全新空会话，`recover()` 遍历不到任何项；文件存在但 JSON 损坏时，构造期 `JSON.parse(raw)` 直接抛错，会把会话服务启动打断。`completeDelivered` 只把同会话 `delivered` 项标 `completed`；`pending()` 过滤掉 `completed`。崩溃在模型调用处发生时，journal 状态停在 `delivered`，新进程据此续跑（第8章 InputJournal、demo_08）。


<!-- ===== DeerFlow ===== -->
## 5. 中断与恢复

- **检查点 / 恢复机制**：真实检查点双模式 `full/delta`；进程启动后冻结；`CheckpointModeMismatchError`（跨模式读取）、`CheckpointModeReconfigurationError`（热切换）；`freeze_checkpoint_channel_mode / freeze_checkpoint_snapshot_frequency`；fail-closed；仅 `full→delta` 迁移被支持。快照节奏 `snapshot_frequency` 必须为正、restart-required、不写入检查点元数据；模式未冻结时 app config 决定、客户端 configurable 键被忽略；冻结后内部注入键（worker/网关）或 app config 必须匹配（0.2、第 4、29 章）。`build_state_mutation_graph` 编译专用单节点图（`_finish_state_mutation` 写完即结束，无待办 next）；`state_schema` 必须是助手图编译时的有效 schema，否则中间件贡献通道被静默丢弃（第 4 章）。
  - mini `InMemoryCheckpointer`：`checkpoint_id` `cp-000001` 单调；`get` 无 id 取末条；fork 写 `parent_id` + `metadata.forged_from`；恢复 `invoke(None)`，resume 补丁先合并、清除 `__interrupt__`；恢复必须有 checkpointer（第 4 章）。`Checkpoint` 字段 `thread_id/checkpoint_id/step/next/state/parent_id/status/metadata`（0.2）。
- **中断类型**：审批中断（HITL，工具调用挂起）；工具异常冒泡（GraphBubbleUp）；取消/超时；崩溃恢复。mini RunStatus：`queued/running/completed/failed/cancelled/interrupted`；`TERMINAL={completed, failed, cancelled, interrupted}`（第 3 章）。
- **恢复的关键条件**：恢复必须持有检查点；节点返回 `__interrupt__` 时该节点尚未完成，恢复重跑当前节点并合并 resume 决策；审批决策以 `approval_decisions` 注入续跑；审批中断时不能提前释放沙箱租约（第 4、25、附录 D.2 题 10）。demo_04：4 条 cp-000001..04，从 cp-000002 恢复；fork cp-000008，`parent_id=cp-000002`，`forked_from=t-resume/cp-000002`（第 4 章）。


<!-- ===== Codex CLI ===== -->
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


<!-- ===== Hermes Agent ===== -->
## 5. 中断与恢复

- **检查点 / 恢复机制**：用户消息、assistant 工具调用消息、tool 结果、最终 assistant 答复都即时落库，保证进程崩溃后会话可按 seq 回放；被中断丢弃的响应不落库。（第 6 章 6.2、第 7 章 7.1）
- **中断类型（审批中断 / 工具中断 / 崩溃）**：
  - 用户中断：`_interrupt_event` 置位，API 调用中断返回 `None`，半截响应不写历史，`AgentResult.interrupted=True`。（第 7 章 7.1、第 27 章）
  - 审批阻塞：终端命令在审批闸被拒，工具不进入执行段，不产生 `tool_progress`，在管线审批分支直接返回错误结果。（第 21 章、第 27 章 27.4）
  - 预算耗尽：`IterationBudget` 耗尽 emit `budget_exhausted`，回摘要性答复。（第 7 章 7.3）
  - 回退：主模型失败切备用 provider，走 status 通道 `fallback` 事件。（第 9 章、第 27 章）
- **恢复的关键条件**：会话消息与血缘在 SQLite 可回放；真实中断控制分散在 `agent/interrupt_control.py`、`interrupt_scope.py`、`turn_interrupt_exit.py`；ACP 取消还要联动在跑回合的中断标志与忙碌回合回收。（第 7 章 7.1、第 5 章 5.1）
- 会话留存：真实 `session_retention.py` 提供 `run_auto_archive / run_auto_prune_and_vacuum`，镜像不做自动修剪，只在 demo 演示血缘与检索。（第 3 章）
