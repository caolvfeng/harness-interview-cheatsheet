# 第 18 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 18. 调度与后台任务

- **Cron / Schedule / Jobs / 后台运行**：教程未涉及 cron、定时任务、后台 job 或无人值守调度。
- **无人值守的安全边界**：教程未设专门的后台任务安全边界；相关约束分散在审批/超时/沙箱章节（见第13、14章）：危险命令拦截、`abort` 超时中断、工具结果截断。


<!-- ===== DeepAgents ===== -->
## 18. 调度与后台任务

- Cron / Schedule / Jobs / 后台运行：教程未涉及。
- 无人值守的安全边界：教程未涉及定时/无人值守调度；相关边界为 `recursion_limit` 不限制成本，生产应在调用方按会话累计 token 与工具调用次数、检测重复调用熔断、为单次 invoke 设墙钟超时，超限保留检查点后中止（第4章「进阶追问与失败路径」）。


<!-- ===== DSH / Cordis ===== -->
## 18. 调度与后台任务

- **Cron / Schedule / Jobs / 后台运行**：`JobService`（jobs.ts，第 17 章）内存 Map 存 Job；`create(id, task, schedule = 'manual')` 初始 `queued`；`run(id)` 置 `running`、写 `result = 已执行：${task}`、直接变 `done`（无 await 真实工作）；`cancel(id)` 任何状态直接改 `cancelled`（含已 done 任务）；`list()` 返回全部。Job 生命周期：`queued → running → done / cancelled`。
- **无人值守的安全边界**：教学版未实现持久化、崩溃恢复、重复触发与并发重入；生产调度要补：取消能中断运行中的执行（AbortSignal/进程组 kill）、终态任务不允许再取消或改状态、同 job 并发触发用锁/租约防重入并定义 overlap 策略（跳过或排队）、失败区分可重试与永久错误、带退避重试与最大次数、状态持久化以便重启恢复（第 17 章）。教程未涉及 Cron 表达式或定时触发器。


<!-- ===== OpenCode ===== -->
## 18. 调度与后台任务

- Cron / Schedule / Jobs / 后台运行：真实 schedule 支持 `in / at / every / cron` 四种语法，状态存 KV 并带租约（第24章）。教学 `ScheduleService` 仅 `everyMs` 周期：`create({sessionID, everyMs, prompt, startAt?})`，`tick(nowMs)` 到期后拿 lease（`schedule:<id>:lease`），lease 时长为间隔的 **80%**（`max(1, floor(everyMs*0.8))`），拿锁才把 prompt 以 **queue** 方式投入 inbox；多实例靠共享 `SharedKv` 互斥，未拿锁记 `skipped`。
- 无人值守的安全边界：Schedule 触发走 queue（空闲后投递），不打断正在运行的 drain；lease 必须自动过期（留 20% 余量给下一周期竞争），否则任务永不触发。子代理后台运行、立即返回 `running`；审批 ask 仍会挂起等待回复，无人值守场景需 policy/always 规则兜底。
- 共享 KV 与 lease 字段：`SharedKv` 存 `key → {value, expiresAt}`；`get` 过期返回 null，`set` 带 TTL。`ScheduleService` 记录 `{sessionID, everyMs, prompt, startAt, nextAt}`；`tick(nowMs)` 遍历到期项，lease key `schedule:<id>:lease`，存在且未过期 → `skipped`；否则写入 lease，owner 标记 `nowMs + max(1, floor(everyMs*0.8))`，再 `inbox.add({delivery:'queue', source:'schedule:<id>'})`，`nextAt=nowMs+everyMs`。多实例靠同一 KV 互斥（第24章 automation.ts）。


<!-- ===== DeerFlow ===== -->
## 18. 调度与后台任务

- **Cron / Schedule / Jobs / 后台运行**：真实 `Scheduler` 只产出“何时跑”的判定，不装配执行策略；cron/once/间隔三类计划。`normalize_cron_expression` 去空白后字段数必须为 5；时区经 `ZoneInfo` 校验，非法时区抛 `ValueError`；once 时刻序列化到 UTC，无时区偏移墙钟时间保持原样；`MAX_INTERVAL_SECONDS` 30 天；`should_advance_schedule_cursor`：周期人工试运行保留调度游标，即便已逾期也不推进（第 21 章）。调度触发的 run 仍走同一 RunManager → Agent → checkpoint → 事件流，不另起执行链路（第 21、附录 D.5 题 28）。
- **无人值守的安全边界**：起源标记 `deerflow_origin={"kind","provider","namespace"}` 绝不接受浏览器/PAT/API 客户端提交值；Gateway 丢弃客户端副本，只盖章服务端启动器设置；合法 kind 枚举 `schedule/im_channel/github/extension/mcp_notification/subagent_batch/coordination_wakeup`；`provider` 至多 32 字符 `[a-z0-9_-]`，`namespace` 1–96 字符且不含 `:`；多余键整体拒绝而非部分保留；它与消息级 `deerflow_scheduled_origin` 是不同键，不得互读（第 21 章）。`non_interactive` 等内部键仅内部调用方可写入；非交互 run 拒绝澄清类工具；普通客户端伪造这些字段时 sanitize 一律丢弃（第 21 章）。mini 对应：计划字典 + due 判定；元数据记 `internal_caller/user_id`；不解析 croniter、不推进游标、不做 origin kind 枚举与 provider/namespace 校验（第 21 章对照表）。


<!-- ===== Codex CLI ===== -->
## 18. 调度与后台任务

- Cron / Schedule / Jobs / 后台运行：教程未涉及 Cron、Schedule、Jobs 或后台任务调度。
- 唯一后台任务：真实 rollout recorder 的后台 writer task（见第 5 节）；教学 rollout 仅在显式给出真实临时目录时启用，避免案例默认写盘（runtime.ts 装配段）。
- 无人值守的安全边界：exec 无头场景不挂 TTY、拿不到中途审批弹窗与流式反馈，必须预先确定审批策略——要么受限沙箱自动放行只读 / 工作区写操作，要么由调用方预置批准决策；否则挂起的审批会让一轮任务永远等待。CI 常见做法是把沙箱压到 read-only 或 workspace-write，再用白名单命令兜底（第 27 章）。无头出口只承诺终态与阶段事件，流式 delta 被有意省略；上游不能依赖无头出口拿逐字增量，需要进度反馈时应走 app-server 或 TUI 投影（第 27、28 章）。


<!-- ===== Hermes Agent ===== -->
## 18. 调度与后台任务

- **Cron / Schedule / Jobs / 后台运行**：
  - Cron 任务声明式落盘 `jobs.json`，原子写（先 `.tmp` 再 replace）；mini `CronJob` 字段 `id/name/schedule/prompt/skills/deliver/enabled/next_run/last_run/last_status/run_count`。（第 24 章 24.1）
  - 真实 `JOB_DEFINITION_FIELDS` 冻结集合（作者字段）：`name/prompt/skills/skill/model/provider/base_url/script/no_agent/monitor_script/monitor_url/context_from/schedule/schedule_display/deliver/origin/enabled_toolsets/workdir/attach_to_session/reasoning_effort/failure_deliver/timezone/grace_minutes/jitter_seconds/catch_up/wrap_response`；调度器推进字段 `next_run_at/state/last_status/run_count` 合并外部记录时保留不动。（第 24 章 24.1、`cron/job_definition.py` L22–28）
  - schedule：mini 支持 `every:30s|5m|2h`（单位 `s/m/h`，**无 `d` 分支**）与 5 段 cron（分 0–59/时 0–23/日 1–31/月 1–12/周 0–6，0 为周日）；真实 `parse_duration()` 支持 `m/h/d/day` 及裸单位，用 croniter 校验，支持自然语言短语与一次性 ISO 时间戳。（第 24 章 24.2）
  - `fire()`：`make_agent` 全新无历史 agent → `agent.chat(prompt)` → `deliver`（`local` 或 `platform:chat_id`）→ 回写 `last_run/last_status/run_count/next_run`；`CronFire` 字段 `job_id/name/fired_at/session_id/status/output/delivered_to/history_len/iterations/next_run`；快照 `history_len=2`（一条 user + 一条 assistant），两次触发 session_id 不同。（第 24 章 24.3、demo_24）
  - 技能正文以 `<skill name="...">…</skill>` 只读参考块拼在任务 prompt 前缀，属于本轮 prompt 一部分，不是系统提示缓存前缀。（第 24 章 24.3）
  - 真实 `attach_to_session` 可并入既有会话；`failure_deliver` 独立失败投递通道；`occurrences.py` 换算具体触发时刻（一次性、重复次数、宽限补跑、抖动）；mini 未实现这些。（第 24 章 24.2、24.5）
- **无人值守的安全边界**：
  - 三条无人路径：cron 定时触发、gateway 外部消息入口、子代理委派；四道防线——①入口授权 allowlist/DM 配对 ②命令审批 `ApprovalPolicy` ③技能/记忆写入闸 `write_approval` ④技能锁 pin/lock。（第 25 章 25.1、25.7）
  - 审批≠沙箱：隔离责任在可插拔执行后端，profile 隔离只限制爆炸半径；同一 profile 内后端共享同一执行环境。（第 25 章 25.6）
  - 外部 provider fire 认领顺序（`gateway/cron_fire.py` `_admit()`）：sessions-only 网关拒收（409）→ 预留一条在飞计数 → 等 scheduler bootstrap → 内置进程内调度器回 `gone` → 外部 provider `verify_fire(token)` 验崩 fail-closed 401 → 查 ESTOP 急停。（第 24 章 24.4）
  - yolo 按会话维度持有，压缩轮转/换会话 id 时旁路随会话迁移（`transfer_session_yolo`）；frozen 进程级 `--yolo` 全局生效，不可被会话级恢复覆盖。（第 25 章 25.2）
