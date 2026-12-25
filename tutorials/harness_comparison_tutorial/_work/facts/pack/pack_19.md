# 第 19 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 19. 可观测、回放与评测

- **日志 / 轨迹 / 快照 / VCR / 诊断**：
  - 教学无独立日志模块，可观测性完全依赖事件流：`collectEvents` 收集事件数组、`eventTypes` 映射类型序列断言顺序；扩展加载失败/处理器抛错写入 `diagnostics`（宿主可展示而不中断运行）。（第28章 28.2、第24章 24.1）
  - 常见排错口径（附录 B）：MCP 请求超时先看子进程 stderr、必要时调大 `requestTimeoutMs`；MCP 进程启动失败核对 `command/args` 路径（演示用 `process.execPath`）；规划扩展没拦截 write 先查 `runner.diagnostics` 与 `tool_call` 处理器是否注册；技能不出现查 `SKILL.md` 是否存在、文件名大小写；改扩展后行为没变属 ESM 模块缓存，需经 `loadExtensionFromFile` 重新加载带时间戳的 URL；快照不一致若是有意改动跑 `npm run run:all` 刷新。（附录 B TABLE 40）
  - 快照回归：`tests/demos.test.ts` 遍历 14 个 demo，读取 `outputs/expected/demo_XX_*.txt` 与真实输出逐字比较；快照不含时间戳、耗时、临时路径、随机端口，故稳定；有意改动跑 `npm run run:all` 刷新，意外漂移修代码。（第28章 28.2、附录 C）
  - 真实 PI：`packages/telemetry` 遥测上报；`core/diagnostics.ts`、`settings-diagnostics.ts` 配置与运行诊断；`core/timings.ts` 耗时；`core/crash-log.ts` 崩溃日志；`core/cache-stats.ts` 缓存命中；`packages/evals` 评测脚本与任务集，供提示词/模型/工具改动后回归比较。（第28章 28.1）
- **教学工程的验收口径（demo 数、快照数、测试数）**：101 项测试、15 个 `node:test` 文件；14 个 demo、快照共 191 行。测试分布：demos 14、compaction 5、extensions 10、gateway 3、jsonl 5、loop 22、mcp 5、memory 4、messages 5、planning 3、resources 4、rpc_socket 4、rpc_stdio 7、tool_filter 4、tools 6。命令口径：`npm run test` 输出 `# tests 101` 与 `# pass 101`；`npm run check` = 类型检查 + 测试；`npm run run:all` 运行 14 个 demo 并刷新快照（写出 14 个文件共 191 行）；`node --experimental-strip-types --test tests/mcp.test.ts` 单跑 MCP 测试 5 项通过。（第29章 29.1、附录 C、README 测试表）


<!-- ===== DeepAgents ===== -->
## 19. 可观测、回放与评测

- 日志 / 轨迹 / 快照 / VCR / 诊断：教学 `trace` 事件流可复盘；脚本模型 `requests`、`bound_tool_names` 可断言「模型看到哪些工具、系统提示是否注入记忆/技能目录、第几轮历史被压缩」（第3章）。17 份快照位于 `outputs/expected/<stem>.txt`，`run_all.py --check` 逐字比对；归一化覆盖 `session_<32hex>`、`/tmp/...` 临时路径、十六进制地址、`modified_at` 时间戳；stderr 的 beta 警告不纳入快照比对，仅留作排查（第26章「16 个 demo 总览与运行验收」）。
- 教学工程的验收口径（demo 数、快照数、测试数）：16 个 demo + 1 个 capstone = 17 个脚本；63 项 pytest，分布于 5 个测试文件——`test_mini_core.py`（路径规范化、三类后端、权限规则、工具注册与文件工具）、`test_mini_loop.py`（状态更新、钩子顺序、工具排除、多工具调用、最大轮次、未知工具、异常、权限拒绝、中断审批、恢复、自定义中间件）、`test_mini_features.py`（token 估算、摘要触发与卸载、工具瘦身、规划校验与闸门、子代理注册/隔离/fork、技能解析与覆盖、记忆注入、Rubric 迭代上限）、`test_mcp.py`（真实 mock MCP 子进程握手/列表/调用/未知工具错误/适配器）、`test_demos.py`（17 份快照清单、非空、关键标记并运行 `run_all.py --check`）；完整运行约 40 秒，主要耗时在 17 个子进程；`test_demos.py` 断言退出码 0、PASS 数量 17（第29章「测试体系：63 项 pytest 与快照回归」；README）。
- 测试设计原则：「每个失败模式都有用例」——计划闸门的空 todo、非法 status、无 in_progress 拦截、放行；子代理的重复名、未知类型、空描述；Rubric 的 satisfied、needs_revision、failed、达到上限；MCP 的未启动、未知工具、反向文本；MCP fixture 用 `scope="module"` 复用一次子进程并及时 close，避免进程泄漏。测试失败先看断言消息（mini 测试直接显示期望与实际状态，demo 测试打印 expected 与 actual 差异），不要为变绿随意改快照；先判断是实现 bug、归一化遗漏还是环境依赖变化（第29章）。


<!-- ===== DSH / Cordis ===== -->
## 19. 可观测、回放与评测

- **日志 / 轨迹 / 快照 / VCR / 诊断**：
  - 回放：按 `Session.events` 顺序重放，重建消息与工具调用（第 28 章）。
  - 泄漏诊断：`EventBus.snapshot()` 返回各事件监听器数量；某事件监听器数量随多次挂载/卸载持续增长，说明有插件未清理 effect（第 28 章）。
  - 排障路径：先按 session 回放事件，定位模型看到哪些消息、哪个工具返回错误、哪条 Hook 改写结果；再对照监听器数量与 Fiber effects 检查泄漏（第 28 章）。
  - 教学版**无持久化存储、无指标聚合（token/时延/失败）、无全文检索**；生产需把事件落到可查询存储（带 session/时间/类型索引）并对敏感字段脱敏（第 28 章）。
- **教学工程的验收口径（demo 数、快照数、测试数）**：**16 个独立 demo + 1 个 Capstone 长任务；49 项 node:test 测试全部通过；17 份快照 `--check` 全过**（第 29 章 / README）。新增覆盖 6 类：沙箱绕过、工具异常、参数改写、审批后 tools/execute 改参拒绝、finish 标志、连续压缩保留旧摘要（第 29 章）。命令：`npm test`、`npm run check`、`node demos/run_all.mjs`、`node demos/run_all.mjs --check`、`node demos/run_all.mjs --write`（附录 B / package.json）。


<!-- ===== OpenCode ===== -->
## 19. 可观测、回放与评测

- 日志 / 轨迹 / 快照 / VCR / 诊断：`EventHub.log` 是只追加审计材料，按 seq 可回放重建模型当时看到的输入；`ScriptedProvider.requests` 记录每次请求快照；`ToolOutputStore` 记录 spill 元数据；`HookBus.calls` 记录 hook 调用轨迹。VCR：自定义 fetch 包住真实请求把方法/URL/响应体按序录成 tape，回放按 URL 查表，未录接口直接抛 cache miss 暴露覆盖缺口，完全不联网（第28章「录制回放（VCR）与边界检查」）。真实口径：http-recorder 用 VCR 模式录制模型响应用于回归与离线测试。
- 教学工程的验收口径：31 个案例快照（`outputs/expected/*.json`，`run_all.mjs --check` 逐字节比对）；12 个测试文件 **95 条断言**（附录 D 清单：util-plugin 8、transport 8、tools 10、permission 12、session-inbox 7、context-compaction 8、loop 6、codemode-mcp 6、models 8、agents-subagent 7、skills-automation 7、workspace 8）；`import-boundary` 脚本扫描 import 语句守分层零违规；综合案例 demo_29 验收点：5 个 step、5 次工具调用、bugFixed、LSP 诊断清零、事件 seq 严格递增、shell 测试通过计数 1（第29章）。
- VCR 与边界检查细节：tape 按方法/URL 顺序记录响应；回放按 URL 查表返回，未录接口直接抛 cache miss 暴露覆盖缺口而不是偷偷联网；demo_28 录制 health/agent.list/tool.list 三条，关服后 replayFetch 重放，结果与录制逐字节相等、真实网络调用为 0。`import-boundary` 读入 `mini_opencode` 全部源码文本扫描 import 语句：`transport.ts` 不得导入 runtime/session/loop/tools/workspace，`models.ts` 是叶子，skills/agents/automation 为纯数据服务；demo_04 先验零违规再塞一条违规样例确认检查器会报错（第4、28章）。


<!-- ===== DeerFlow ===== -->
## 19. 可观测、回放与评测

- **日志 / 轨迹 / 快照 / VCR / 诊断**：真实有 RunJournal 回调采集、token 用量追踪、LangfuseMemoryCallbacks（记忆 LLM 调用上观测平台）、装配观察者 `notify_agent_assembled`、子代理回执与验收裁决、工作区变更账本与指纹（第 6、22、27、28 章）。mini：每轮 trace 记录中间件命中明细与 data_blocks；descriptor_hash；事件类型序列与 usage 快照；无外部追踪平台（第 5、6、31 章）。
- **教学工程验收口径**：32/32 demo 在 `--check` 模式通过；13 个测试文件、123 个 test method、452 条 assert 断言全部通过；32 份 `deerflow-snapshot/v1` 快照无缺失、无宿主绝对路径、无时间戳；`check_includes.py` 0 错误；`build_word.py` 能生成非空 docx（附录 A）。快照顶层三字段 `schema/demo/payload`；payload 经 `to_jsonable` 归一化、`sort_keys`；比对失败行级 diff 截断 1200 字符；`SnapshotMismatch` 继承 `AssertionError`；刷新 `DEERFLOW_UPDATE_SNAPSHOTS=1` 或 `--update`；脚本 `scripts/update_snapshots.py`；全量校验 `demos/run_all.py` 默认 `--check` 不写盘；测试 `python -m unittest discover -s tests -p "test_*.py"`（0.4、附录 A、附录 C）。运行依赖仅 Python 标准库，无 LangGraph/LangChain/pytest/网络/API Key；讲义构建依赖 `python-docx==1.2.0`（附录 E.1）。
- **快照归一化约定**：payload 只放确定性数据（计数、id、角色序列、事件类型、状态、哈希、路径契约值），不放时间戳、随机数、内存地址、宿主绝对路径；沙箱内路径是 Harness 契约值（`/mnt/user-data/...`、`/mnt/skills/...`），不是宿主路径；演示等待用 tick/延迟模型表达不 sleep，32 个脚本约 12–18 秒全量跑完；`snapshots/INDEX.json` 为 `deerflow-snapshot-index/v1` 清单，不计入 32 份快照（附录 C）。


<!-- ===== Codex CLI ===== -->
## 19. 可观测、回放与评测

- 日志 / 轨迹 / 快照 / VCR / 诊断：
  - EventLog 事件流（seq 单增、可订阅 / 回放）；rollout JSONL 逐条落盘；工具调用轨迹（调用号 / 工具名 / 成败 / 耗时 / 批次序号 / 备注）；approvalRecords（kind / command / path / decision / decidedBy）；hookCalls（hookId / event / blocked / reason）；network.requests（seq / host / allowed / reason）。
  - 回放：`replayRollout` 还原事件数组；TUI `syncFrom(afterSeq)` 回拨游标重放；无头 `toJsonlEvents` 只映射终态 / 阶段事件，delta / token_count 不进 JSONL。
  - 远程追踪 / Langfuse 类诊断：教程未涉及。
- 教学工程的验收口径（demo 数、快照数、测试数）：
  - 32 个离线案例（prelude 2 + demo_01..30）；32 份快照（JSON，2 空格缩进 + 末尾换行，`--check` 逐字节比对）；12 个测试文件。
  - 断言 115 条（附录 D 分文件：approval-hooks-mcp 11、boundary 4、context-compaction 9、doc-consistency 10、exec-sandbox 10、rollout-extension 21、runtime 9、security-review 8、snapshot 4、surface-appserver 9、thread-loop 12、util-protocol 8）。测试关注点：util-protocol 工具函数与协议队列；thread-loop 线程/轮次/成功失败中断；boundary 模块分层边界与可擦除语法；context-compaction 指令/AGENTS.md/环境/token/压缩；exec-sandbox 路由/补丁/shell/execpolicy/沙箱/网络；approval-hooks-mcp 配置/审批/hooks/MCP 子进程；rollout-extension 落盘/Code Mode/Skills/多代理；surface-appserver app-server/无头/TUI 投影；runtime 装配与安全闸门；security-review 注入回放逐层拦截；snapshot 32 案例可发现与快照一致；doc-consistency 章节与 OUTLINE/README 一致（README 测试清单）。注意 README 写「100+ 条」、OUTLINE 写「90+ 条」，与附录 D 合计 115 存在口径差异，见第 21 节。


<!-- ===== Hermes Agent ===== -->
## 19. 可观测、回放与评测

- **日志 / 轨迹 / 快照 / VCR / 诊断**：
  - 回调：真实 `run_agent.py` 构造期 20+ 回调形参（工具开始/完成、终端读取、预览、连接、主题、通知、事件、反应等），按职责归并为 **8 类** `CALLBACK_KINDS`：`tool_progress / thinking / reasoning / clarify / step / stream_delta / tool_generated / status`。（第 27 章 27.1、第 21 节冲突 6）
  - 一轮回合触发顺序：`step`（每轮迭代开始）→ `thinking`（发起 API 调用前）→ `tool_generated`（模型生成工具调用、尚未执行）→ `tool_progress`（工具执行完成，带成功标志与字符数）→ `reasoning`（响应带推理片段，只记字符数、不进最终 content）→ `stream_delta`（纯文本定稿，记最终文本字符数）；`clarify` 交互工具触发；`status` 承载会话级事件（中断、预算耗尽、压缩、回退）。（第 27 章 27.2）
  - `CallbackBus` 按类别注册处理器、`emit()` 先记带 `t_ms` 时间戳事件再分发；`of_kind()` 过滤，`timeline()` 按 `t_ms` 排序可回放。（第 27 章 27.3）
  - 四类卡点定位：API 等待（thinking 之后长时间无 stream_delta/tool_generated）；工具执行（tool_generated 后 tool_progress 迟迟不回）；上下文压缩（status 记 compact/压缩摘要）；审批阻塞（tool_progress 缺失，审批分支直接返回错误）。（第 27 章 27.4）
  - 运行时统计：`IterationBudget` used/remaining；`FallbackChain.attempts`；`compressions` 列表；`AgentResult` 四状态位 `compressed/interrupted/budget_exhausted/fallback_used`。（第 27 章 27.5）
  - 轨迹导出：ShareGPT 格式 `conversations:[{from,value}]`，`from ∈ system/human/gpt/tool`；reasoning → ``；tool_calls → `<tool_call>{"name":…,"arguments":…}</tool_call>`；tool 条目前缀工具名；`redact_trajectory_value` 递归脱敏（密钥/邮箱/手机/口令），嵌入 tool_call JSON 先解码再按字段脱敏。（第 17 章 17.1、17.2）
  - `save_trajectory` 默认 `trajectory_samples.jsonl` / `failed_trajectories.jsonl`（`completed=False`）；独占锁包写 + flush（#12684）；条目带 `timestamp/model/completed`；`validate_sharegpt` 校验：仅 `{from,value}`、from 合法、value 非空、不连续 human/gpt、首条 system/human、末条 gpt、至少一轮 human/gpt；`meta.turns` 统计 human/gpt 数。（第 17 章 17.3）
- **教学工程的验收口径（demo 数、快照数、测试数）**：
  - 离线案例 32 个（prelude 2 + demo_01..30）；确定性快照 32 份 `outputs/expected/<stem>.txt`，`run_all.py --check` 归一化后逐行比对；`--update` 刷新快照。（附录 C、附录 D）
  - unittest 345 个用例、23 个文件（`test_*.py` 22 个 + `_helpers.py`），`python -m unittest discover tests -q` → OK；已修复 2 处缺陷：D-02 并发委派共享 sqlite 连接 → `SessionStore._lock` 串行化；D-03 `redact_enabled=False` 被绕过 → `_one()` 只 strip。（附录 D、README 测试段）
  - 命令：`python demos\run_all.py --check [子串]`、`python demos\run_all.py --update`、`python -m unittest discover tests -q`、`python word\check_includes.py`、`python word\build_word.py`、`python scripts\make_zip.py`。（附录 D）
