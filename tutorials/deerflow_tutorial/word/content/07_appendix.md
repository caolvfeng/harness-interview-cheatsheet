# 附录

## 附录 A 命令与验收清单

本教程的全部命令都在 `D:\日常办公\harness-tutorial\deerflow_tutorial` 下执行。Windows 上使用 PowerShell 7；Python 3.13.16 可直接运行；运行 demo 与测试不需要任何第三方包，只有重建 Word 需要 `python-docx==1.2.0`。

```powershell
Set-Location 'D:\日常办公\harness-tutorial\deerflow_tutorial'

# 1. 仅生成文档依赖（Word 重建需要）
python -m pip install -r requirements_docx.txt

# 2. 跑单个 demo（默认严格比对快照）
python demos\demo_01_architecture_boundary.py
python demos\demo_25_approval_hitl.py

# 3. 全量运行 32 个 demo 并比对 32 份快照
python demos\run_all.py --check

# 4. 快照需要有意更新时
python demos\run_all.py --update
python scripts\update_snapshots.py     # 等价：刷新并重建 snapshots\INDEX.json

# 5. 跑全部单元测试（标准库 unittest，无 pytest）
python -m unittest discover -s tests -p "test_*.py" -v

# 6. 校验 Word 正文中所有 include 指令与行号
python scripts\check_includes.py

# 7. 重建 Word 讲义（需要真实源码参考克隆存在，见 0.1）
python word\build_word.py

# 8. 打包源码 zip
python scripts\build_zip.py
```

验收判定以四条硬指标为准：32/32 demo 在 `--check` 模式下通过；13 个测试文件、123 个 test method、452 条 `assert*` 断言全部通过；32 份 `deerflow-snapshot/v1` 快照无缺失、无宿主绝对路径、无时间戳；`python scripts\check_includes.py` 对全部正文文件 0 错误，且 `python word\build_word.py` 能生成非空 docx。

| 检查项 | 命令 | 期望 |
|---|---|---|
| demo 数量 | `(Get-ChildItem demos -Filter *.py \| Where-Object {$_.Name -notin @('_common.py','run_all.py')}).Count` | 32 |
| 快照数量 | `(Get-ChildItem snapshots -Filter *.json).Count` | 32（`INDEX.json` 不计入） |
| 测试数量 | `python -m unittest discover -s tests -p "test_*.py"` | `Ran 123 tests ... OK` |
| 断言数量 | AST 统计 `tests/test_*.py` 中 `assert` 与 `assert*()` 调用 | 452 |
| 测试文件 | `(Get-ChildItem tests -Filter test_*.py).Count` | 13 |
| 正文 include | `python scripts\check_includes.py` | 全部可解析 |

**关于真实源码参考克隆**：`word\build_word.py` 默认从 `D:\日常办公\harness-tutorial\_refs\deer-flow\backend` 读取 `bytedance/deer-flow` 的源码来填充 `{{include:real:...}}` 与 `{{include:app:...}}`。换机器重建时，先克隆仓库并锁定 commit，再把环境变量 `DEERFLOW_SRC_ROOT` 指向新的 `backend` 目录。源码 zip 只包含教程工程本身，不包含这份第三方参考克隆。

**关于快照校验语义**：`mini_deerflow/snapshot.py` 在快照文件缺失或 `DEERFLOW_UPDATE_SNAPSHOTS=1` 时写入文件；文件已存在且未设置该环境变量时，逐字节比对 `json.dumps(..., ensure_ascii=False, indent=2, sort_keys=True)`，不一致抛 `SnapshotMismatch` 并打印差异。`demos/run_all.py --check` 子进程逐个执行脚本，环境里不设置更新变量，因此任何输出漂移都会失败。

## 附录 B 真实源码地图

真实源码基线：`bytedance/deer-flow` 的 `main` 分支，锁定 commit `8466bb9ec06b518a254625ec0c9268ad8aea7ceb`（提交时间 2026-12-24 23:07:07 +0800，标题 `fix(gateway): wait for committed run status in AgentRuns.wait() (#9715)`）。`backend/pyproject.toml` 声明版本 `2.3.0-dev`、`requires-python >= 3.12`；harness 子包 `backend/packages/harness/pyproject.toml` 为 `deerflow-harness`，版本同为 `2.3.0-dev`。真实仓库中存在 `2.3.0-dev` 不代表 PyPI 已发布 2.3.0；本教程引用的是仓库源码，不是发行版 API 文档。

| 真实路径（相对 `backend/`） | 职责 | 本教程主要引用章节 |
|---|---|---|
| `packages/harness/deerflow/agents/__init__.py` | harness 公共出口，只暴露图工厂与状态类型 | 0.1、第 1 章 |
| `packages/harness/deerflow/agents/lead_agent/agent.py` | `build_middlewares`、`make_lead_agent`、`assemble_lead_agent` 与中间件装配顺序 | 第 4、5、6、29 章 |
| `packages/harness/deerflow/agents/thread_state.py` | `ThreadState` 字段与归约器契约 | 0.2、第 2、10 章 |
| `packages/harness/deerflow/runtime/runs/manager.py` | `RunManager`：创建、取消、执行与状态提交 | 第 3、22 章 |
| `packages/harness/deerflow/runtime/runs/worker.py` | worker 侧 `run_agent` 执行入口 | 0.4、第 3、29 章 |
| `packages/harness/deerflow/runtime/journal.py` | `RunJournal`：run 级运行记录 | 第 22 章 |
| `packages/harness/deerflow/runtime/events/store/base.py` | `RunEventStore` 抽象：单调 seq、隔离、批量写入 | 0.3、第 22 章 |
| `packages/harness/deerflow/runtime/stream_bridge/base.py` | `StreamBridge`、`StreamEvent`、`StreamGap` | 0.3、第 23 章 |
| `packages/harness/deerflow/runtime/checkpoint_state.py` | checkpoint 状态读写与合法节点校验 | 第 4 章 |
| `packages/harness/deerflow/runtime/checkpoint_mode.py` | checkpoint channel mode 冻结与兼容检查 | 0.2、第 4 章 |
| `packages/harness/deerflow/runtime/context_compaction.py` | 上下文压缩策略 | 第 8 章 |
| `packages/harness/deerflow/runtime/goal.py` | goal 完成条件、冲突与格式错误 | 第 10 章 |
| `packages/harness/deerflow/runtime/run_origin.py` | run 来源（交互/调度/子代理）标记 | 第 21 章 |
| `packages/harness/deerflow/runtime/user_context.py` | 认证用户 ContextVar 与绑定校验 | 第 26 章 |
| `packages/harness/deerflow/models/factory.py` | 多供应商模型构造 `create_chat_model` | 第 7 章 |
| `packages/harness/deerflow/models/fallbacks.py` | 模型 fallback 链解析与降级授权 | 第 7 章 |
| `packages/harness/deerflow/agents/middlewares/summarization_middleware.py` | 摘要压缩中间件 | 第 8 章 |
| `packages/harness/deerflow/agents/middlewares/thread_data_middleware.py` | 线程目录懒初始化 | 第 9 章 |
| `packages/harness/deerflow/agents/middlewares/uploads_middleware.py` | 当前 run 上传文件注入与标签中立化 | 第 9 章 |
| `packages/harness/deerflow/agents/middlewares/tool_error_handling_middleware.py` | 工具异常转错误 ToolMessage | 第 12 章 |
| `packages/harness/deerflow/agents/middlewares/tool_receipt_middleware.py` | 工具回执与引用账本 | 第 12 章 |
| `packages/harness/deerflow/agents/middlewares/input_sanitization_middleware.py` | 用户输入中框架保留标签的中立化 | 第 26 章 |
| `packages/harness/deerflow/tools/tools.py` | `get_available_tools` 工具来源合并与延迟工具 | 第 11 章 |
| `packages/harness/deerflow/sandbox/sandbox_provider.py` | 沙箱 Provider 抽象、获取与释放 | 第 13 章 |
| `packages/harness/deerflow/sandbox/lease.py` | `SandboxClientLease`、`SandboxLeaseManager` | 第 13 章 |
| `packages/harness/deerflow/sandbox/command_scope.py` | 命令取消归属与作用域 ContextVar | 第 14 章 |
| `packages/harness/deerflow/sandbox/path_patterns.py` | 宿主路径与虚拟路径回写匹配 | 第 14、26 章 |
| `packages/harness/deerflow/skills/parser.py` | SKILL.md frontmatter 与 allowed-tools 解析 | 第 15 章 |
| `packages/harness/deerflow/skills/catalog.py` | 技能目录检索与渐进披露 | 第 15 章 |
| `packages/harness/deerflow/mcp/client.py` | MCP server 参数与配置构造 | 第 16 章 |
| `packages/harness/deerflow/mcp/tools.py` | MCP 工具适配、名称校验与结果转换 | 第 16 章 |
| `packages/harness/deerflow/mcp/session_pool.py` | MCP 会话池：LRU、并发合并、空闲淘汰 | 第 17 章 |
| `packages/harness/deerflow/subagents/executor.py` | 子代理执行器与同步/异步入口 | 第 18 章 |
| `packages/harness/deerflow/subagents/config.py` | `SubagentConfig` 默认预算 | 第 19 章 |
| `packages/harness/deerflow/subagents/capacity.py` | 并发容量与排队/拒绝 | 第 19 章 |
| `packages/harness/deerflow/subagents/turn_budget.py` | max_turns 与图 recursion_limit 换算 | 第 19 章 |
| `packages/harness/deerflow/subagents/acceptance_checks.py` | 确定性验收检查 | 第 20 章 |
| `packages/harness/deerflow/subagents/status_contract.py` | 子代理结果状态契约 | 第 20 章 |
| `packages/harness/deerflow/approvals/middleware.py` | `ToolApprovalMiddleware` 审批拦截 | 第 25 章 |
| `packages/harness/deerflow/approvals/protocol.py` | 审批请求/决策协议 | 第 25 章 |
| `packages/harness/deerflow/agents/memory/manager.py` | 长期记忆分桶、写入、检索与 HTML 转义 | 第 27 章 |
| `packages/harness/deerflow/workspace_changes/diff.py` | 工作区快照比较 | 第 28 章 |
| `packages/harness/deerflow/workspace_changes/recorder.py` | 工作区变更记录器 | 第 28 章 |
| `packages/harness/deerflow/scheduler/schedules.py` | cron/时区/间隔与下次运行时间 | 第 21 章 |
| `app/gateway/app.py` | FastAPI Gateway 装配、路由挂载与健康检查 | 第 1、24 章 |
| `app/gateway/routers/thread_runs.py` | 线程 run 创建、流式、查询、取消路由 | 第 24 章 |

**依赖方向**：`backend/app` 装配并调用 `deerflow`（harness），harness 不反向 import app。因此教程里讲到网关、鉴权、渠道、调度入口时使用 `app:` 前缀；讲到可复用图、状态、中间件、工具、沙箱、MCP、子代理、记忆时使用 `real:` 前缀。

## 附录 C Snapshot schema 与快照清单

所有快照由 `mini_deerflow/snapshot.py::snapshot(name, payload)` 写出，顶层固定三字段：`schema`（固定 `"deerflow-snapshot/v1"`）、`demo`（脚本去 `.py` 的 stem）、`payload`（可 JSON 化的确定性结果）。写入时 `to_jsonable` 把消息、dataclass、集合转成 JSON 基础类型；随后 `json.dumps(..., ensure_ascii=False, indent=2, sort_keys=True)` 并补末尾换行。校验模式要求与磁盘内容逐字节一致；不一致时先把 `payload` 重新按相同格式展开，再逐行给出 `-`（快照有）与 `+`（当前有）的差异。

**归一化约定**：payload 只放确定性数据（计数、id、角色序列、事件类型、状态、哈希、路径契约值），不放时间戳、随机数、内存地址、宿主绝对路径。沙箱内路径是 Harness 契约值（`/mnt/user-data/...`、`/mnt/skills/...`），不是宿主路径。演示里的等待用 tick/延迟模型表达，不 `sleep`，因此 32 个脚本可在约 12–18 秒内全量跑完。

| # | 快照（`snapshots\<name>.json`） | 对应章节 | payload 关键字段 |
|---|---|---|---|
| 0 | `prelude_01_state_graph` | 0.2 | `node_sequence`、`checkpoint_count`、`message_ids` |
| 1 | `prelude_02_stream_protocol` | 0.3 | `event_types`、`frame_count`、`resumed_frame_count` |
| 2 | `demo_01_architecture_boundary` | 第 1 章 | `boundary_ok`、`routes`、`config_errors` |
| 3 | `demo_02_thread_state` | 第 2 章 | `message_roles`、`state_keys`、`usage`、`title` |
| 4 | `demo_03_run_lifecycle` | 第 3 章 | `runs`、`thread_runs`、`event_types` |
| 5 | `demo_04_checkpoint_resume` | 第 4 章 | `history`、`resumed_state`、`forked_checkpoint` |
| 6 | `demo_05_middleware_chain` | 第 5 章 | `first_iteration_middlewares`、`second_iteration_count`、`custom_middleware_seen` |
| 7 | `demo_06_lead_assembly` | 第 6 章 | `assembly`、`hash_stable`、`deferred_search` |
| 8 | `demo_07_model_factory` | 第 7 章 | `resolved`、`attempts`、`fallback_output`、`validation_errors` |
| 9 | `demo_08_context_compaction` | 第 8 章 | `report`、`kept_roles`、`truncated_info` |
| 10 | `demo_09_uploads_artifacts` | 第 9 章 | `upload_names`、`artifacts`、`path_checks`、`report_content` |
| 11 | `demo_10_goal_todos` | 第 10 章 | `todos`、`goal`、`goal_completed`、`checkpoint_next` |
| 12 | `demo_11_tool_registry` | 第 11 章 | `by_source`、`default_names`、`deferred_search`、`hash_equal` |
| 13 | `demo_12_tool_semantics` | 第 12 章 | `cases`、`receipt_ids`、`approval_denial_cached` |
| 14 | `demo_13_sandbox_lease` | 第 13 章 | `acquire_log`、`capacity_error`、`traversal_error`、`final_stats` |
| 15 | `demo_14_virtual_shell` | 第 14 章 | `commands`、`security_error`、`history_count` |
| 16 | `demo_15_skills_progressive` | 第 15 章 | `catalog_prompt`、`viewed`、`activation`、`stats` |
| 17 | `demo_16_mcp_stdio` | 第 16 章 | `tools`、`adapter_result`、`transport_counts`、`protocol_error` |
| 18 | `demo_17_mcp_session_pool` | 第 17 章 | `events`、`final_sessions`、`timeout_result`、`slow_ok` |
| 19 | `demo_18_subagent_delegate` | 第 18 章 | `result`、`correlations`、`forbidden_case`、`stats` |
| 20 | `demo_19_subagent_budget` | 第 19 章 | `cases`、`stats` |
| 21 | `demo_20_subagent_contract` | 第 20 章 | `good_contract`、`bad_contract`、`event_types` |
| 22 | `demo_21_scheduler_noninteractive` | 第 21 章 | `schedule_due`、`run_status`、`clarification_error_code`、`sanitized_dropped` |
| 23 | `demo_22_run_event_store` | 第 22 章 | `events`、`replay_after_2`、`gap_error`、`types` |
| 24 | `demo_23_stream_bridge` | 第 23 章 | `parsed`、`resumed_seqs`、`limited_count`、`values_count` |
| 25 | `demo_24_http_gateway` | 第 24 章 | `responses`、`run_status`、`sse_frame_count`、`state_title` |
| 26 | `demo_25_approval_hitl` | 第 25 章 | `pending_request`、`approved`、`denied`、`event_types` |
| 27 | `demo_26_security_boundary` | 第 26 章 | `client_sanitized`、`internal_sanitized`、`injection_rules`、`upload_checks` |
| 28 | `demo_27_memory` | 第 27 章 | `user_a_items`、`user_b_items`、`recall`、`rejected`、`block` |
| 29 | `demo_28_workspace_changes` | 第 28 章 | `summary`、`changes`、`artifacts`、`fingerprint`、`noop_fingerprint_stable` |
| 30 | `demo_29_capstone_research` | 第 29 章 | `run`、`event_types`、`checkpoint_id`、`usage`、`ledger_summary` |
| 31 | `demo_30_compare_deepagents` | 第 30 章 | `baseline`、`rows`、`scores`、`choose_deerflow_when`、`verdict` |

快照之外，`snapshots\INDEX.json` 是 `scripts\update_snapshots.py` 生成的清单（schema `deerflow-snapshot-index/v1`），只记录 32 个 demo 与快照的对应关系、字节数，不计入 32 份快照。

## 附录 D 面试题库（30 题，含追问）

题目按主题分组；每题的“好答案要点”是面试官期待看到的结构，不是背稿。建议先自己回答，再用追问检验深度。

### D.1 架构与状态（1–6）

**1. 用一句话说清 DeerFlow 是什么，以及它和 LangGraph 的关系。**
要点：DeerFlow 是构建在 LangGraph 之上的 Agent Harness 与服务平台：harness 提供 lead agent 装配、中间件链、工具/沙箱/技能/MCP/子代理/记忆等运行时能力；app 层是 FastAPI Gateway、渠道与前端接入。LangGraph 负责图执行与 checkpoint，DeerFlow 负责“在图之上填满工程契约”。追问：为什么不是“自研 LangGraph”？答：真实依赖里有 LangGraph，mini 只是为了离线教学自实现了极简 StateGraph，不要把教学替代品说成生产实现。

**2. 为什么 harness 与 app 必须单向依赖？**
要点：harness 是可复用骨架，被 CLI、网关、调度器、子代理内嵌等多种宿主装配；一旦 harness import app 的路由或鉴权对象，就被绑定到 FastAPI 部署，无法独立测试与迁移。追问：边界在代码里怎么验证？答：看 `agents/__init__.py` 出口只暴露图工厂与状态类型；依赖扫描中 `deerflow` 不出现对 `app` 的 import；mini 用依赖边列表断言。

**3. ThreadState 的字段如何分类？为什么不能全部用覆盖语义？**
要点：消息通道用追加/按 id 覆盖；累积型（artifacts、todos、viewed_images、tool_artifacts、delegations 等）要合并/去重/裁剪；单值展示字段（title、summary_text）覆盖即可。若全用覆盖，节点只返回部分状态就会把其他累积字段抹掉；若全用追加，标题每次重复追加无法替换。追问：reducer 要处理哪些边界？答：空补丁、重复写入幂等、非法条目、缺省字段不清空。

**4. checkpoint 与“消息历史”有什么不同？**
要点：checkpoint 保存的是某个 super-step 后的完整线程状态快照（含 next、metadata、parent_id、step），历史消息只是其中 messages 通道的一部分。恢复执行从 checkpoint 的 next 继续；fork 是从某个历史 checkpoint 复制到新 thread。追问：为什么中断时 next 指向当前节点？答：节点返回 `__interrupt__` 时该节点尚未完成，恢复要重跑当前节点并合并 resume 决策；若 next 指向后继节点，审批结果就无处消费。

**5. 中间件链在模型调用前做什么？请按顺序说 4 类。**
要点：以真实 `build_middlewares` 为例：先做线程数据与上传文件注入，再做沙箱/技能上下文，再做 todo/标题/记忆等上下文拼装，最后经过 Clarification 与工具输出预算控制；不同中间件有的在模型前改请求，有的在工具调用前后包一层。 mini 将其压成 12 个可观测 `pre_process`，trace 记录每轮顺序。追问：中间件顺序错了会怎样？答：例如 Clarification 在工具后而不是前，就无法在模型发起澄清前拦截；Summarization 在 Memory 后会把记忆摘要掉；Uploads 放在 SkillActivation 后会污染技能提示。

**6. 为什么把“中间件”作为装配单元，而不是把逻辑写进 agent 节点？**
要点：中间件把横切关注点（目录、上传、上下文预算、记忆、审批、观测）从主循环解耦，可按配置开关与排序，也便于单测与 trace；agent 节点只保留“调用模型—路由工具”的骨架。追问：代价是什么？答：顺序敏感、隐式状态耦合、调试要能看到 trace/descriptor，所以 DeerFlow 才需要 assembly descriptor 与 trace。

### D.2 工具、沙箱与 MCP（7–15）

**7. 工具注册表如何兼容内置、配置与 MCP 三类来源？**
要点：每条工具记录来源、参数 schema、是否 deferred、是否需审批、描述与 handler；注册表按名称去重并支持 replace；延迟工具不进入默认 schema，只通过检索暴露，降低上下文占用与提示注入面。追问：工具名冲突怎么处理？答：重复注册默认报错，显式 `replace=True` 才能覆盖；来源保留在元数据里用于排障与分组。

**8. 工具参数校验失败与 handler 抛异常，错误契约有何不同？**
要点：校验失败是 `invalid_arguments`，不执行 handler；handler 的 `ToolError` 保留原错误码，普通异常统一包装为 `tool_execution_error`（或同类执行错误），两者都转为工具失败结果而非让图崩溃，模型能看到错误并修正。追问：为什么要区分 retryable？答：可重试错误允许 fallback、重试或换参，非可重试错误直接暴露给调用方/模型避免死循环。

**9. 同一 call_id 的幂等回执解决什么问题？审批拒绝要不要缓存？**
要点：模型/客户端重试可能重复提交同一个工具调用，回执让同 call_id 只执行一次并返回首次结果，避免重复扣费、重复写文件；审批拒绝同样要写入回执，否则同 call_id 后续补一个 `approved` 就能绕过首次拒绝（mini 曾暴露过这个缺口并已修复）。追问：审批通过后想再执行同参数怎么办？答：用新的 call_id，审批语义绑定的是“具体这次 action fingerprint”，不是工具名。

**10. 沙箱 Provider 与租约（lease）的关系是什么？**
要点：Provider 负责按 thread 获取/复用一个沙箱实例并管容量，租约是对外的引用计数句柄：acquire 时 refcount+1，release 时 -1，到 0 才真正释放；同一 thread 的多个 run 并行时共享沙箱但互不销毁。追问：审批中断时为什么不能 release？答：中断后 run 尚未结束，恢复还要继续用同一个沙箱与文件；提前释放会让恢复读到空目录或新建沙箱，上下文断裂。

**11. 虚拟路径映射如何防路径穿越？**
要点：所有路径先做规范化（拼接 cwd、折叠 `..`），再判断是否落在允许的挂载根内（`/mnt/user-data/{workspace,uploads,outputs}`、`/mnt/skills`、`/home/user`），越界抛 `SandboxPathError`；只读根 `/mnt/skills` 拒绝写入。追问：`../etc/passwd` 和 `../../../../etc/passwd` 有何区别？答：前者规范化后可能仍落在 `/mnt/user-data` 内，需看目标是否在挂载根；后者解析到 `/etc/passwd` 必须拒绝。真实 `path_patterns.py` 处理的是宿主路径回写为虚拟路径，方向相反但同样强调段边界。

**12. 虚拟 shell 为什么禁止 `;`、`|`、反引号、`$(...)`、`&>` 等元字符？**
要点：这些结构允许命令串联、管道外泄、命令替换与重定向绕过，使“只允许白名单命令”的静态检查失效；教学内核直接报 `ShellSecurityError`，真实系统则把命令执行放进隔离沙箱并做命令作用域/取消管理。追问：只做字符串黑名单够不够？答：不够，真实边界是容器/虚拟机隔离 + 最小化挂载 + 无网络/受限网络 + 资源限额，语法检查只是第一道。

**13. Skills 的“渐进披露”披露的是什么？**
要点：发现阶段只把每个技能的 name 与 description 放进系统提示/目录，让模型知道有什么能力；真正需要时再 `view` 读取 SKILL.md 全文，`activate` 后才把规则纳入上下文并允许对应工具；`allowed-tools` 是技能级工具白名单。追问：为什么不把所有 SKILL.md 全塞进上下文？答：token 成本、注意力稀释、提示注入面都随文本量上升；按需加载能把上下文留给当前任务。

**14. MCP 的 initialize 握手与 tools/list、tools/call 的协议边界是什么？**
要点：客户端先发 `initialize`（含 protocolVersion、capabilities、clientInfo），服务端返回 serverInfo 与 capabilities，再发 `notifications/initialized`；之后才能 `tools/list` 与 `tools/call`；未初始化调用要分两层：mini client 守卫在未握手时直接调 `tools/list` 抛 `-32600`（demo_16 实测），若请求到达未初始化的 server，`handle` 返回 `-32002 Server not initialized`；未知工具是参数错误（`-32602`），未知方法是 `-32601`。追问：MCP 是 HTTP RPC 吗？答：不是，MCP 是 JSON-RPC 2.0 协议，可用 stdio、SSE、HTTP 等多种传输；DeerFlow 里 MCP 工具再被适配成 Harness 的 Tool。

**15. MCP 会话池为什么要按 server + scope + loop + ownership 做键？**
要点：同一个 MCP server 可能被不同用户、不同租户或不同事件循环访问，会话里可能承载鉴权/订阅状态；键里包含 `(server_name, scope_key, owning_loop, ownership_domain)` 能防止跨用户串会话与跨 loop 使用连接。池内用 inflight 合并并发 acquire、OrderedDict 做 LRU、idle 超时淘汰，并用 binding fingerprint 防 ABA。追问：为什么不每次调用都新建 stdio 连接？答：进程启动与握手昂贵，且部分 server 保存会话态；池化复用 + 审批的淘汰策略兼顾性能与隔离。

### D.3 子代理、事件与网关（16–22）

**16. 子代理和主 agent 是什么关系？**
要点：主 agent 把子任务委派给受限的 SubagentExecutor：子代理有自己的 system prompt、工具白名单、max_turns、timeout 与预算，结果回填给父上下文并用 tool_call_id 关联；父 agent 不被子代理的中间消息污染上下文，只消费结构化结果。追问：为什么不让子代理直接改父状态？答：隔离失败、控制上下文与成本、便于取消/超时/验收；父状态只保留相关性和最终契约。

**17. 子代理预算要限制哪些维度？**
要点：并发数（max_concurrent）、总执行数（max_total）、单个 max_turns、超时（timeout）、取消令牌、token/模型调用消耗；超预算返回明确状态而不是静默截断——mini 用 `budget_exhausted`/`rejected`/`timeout`/`cancelled`；真实 `status_contract.py` 的五枚举是 `completed`/`failed`/`cancelled`/`timed_out`/`polling_timed_out`，预算触顶按有无可用产出拆成 `completed` 或 `failed`，原因写入 `subagent_stop_reason`（如 `turn_capped`）。追问：真实 `turn_budget.py` 为什么要做 max_turns 与 recursion_limit 的换算？答：LangGraph 的 recursion_limit 按 super-step 计数，中间件 hook 也会编译成图节点，一个“模型回合”可能对应多个 step；不换算会在中间件多的图上误触发递归上限。

**18. 子代理的验收契约有什么用？**
要点：`acceptance_checks.py` 用确定性检查（如 markdown 必需标题、JSON 合法、CSV 列、文件存在、测试通过）验证子代理输出，`UNVERIFIED` 不能被当成通过；mini 的 `check_contract` 校验必需章节与最小长度、max_turns。追问：为什么不能只靠 LLM 自评？答：自评不可复现、可被投机；确定性检查可测试、可回归，LLM 评审只作为补充。

**19. RunEventStore 的 seq 契约是什么？**
要点：事件按 run 划分，seq 从 1 开始严格连续递增；同一 run 内不允许跳号、重号；不同 run 互不干扰；支持 `put`、`put_batch`、`put_if_absent` 等幂等写入。mini 的 `InMemoryRunEventStore.append` 对断档直接抛 `ValueError`。追问：为什么 seq 必须连续？答：SSE 的 `Last-Event-ID` 与 `after_seq` 重放依赖单调序列，断档会让客户端要么漏事件要么重复消费，无法判断“中间是否丢了”。

**20. StreamBridge 如何支持断线续传？**
要点：把 RunEvent 编码为 SSE 帧（`id`、`event`、`data`），客户端重连时带 `Last-Event-ID`，桥只回放该 seq 之后的事件（`after_seq` 属于存储层 REST 分页入口，真实桥接不把它与 `Last-Event-ID` 取大值合并；mini 为教学统一两种入口）；`limit` 限制单次帧数，`values` 快照只保留最近若干个防止内存膨胀，子代理事件用 namespace 留在 payload 中而非拆成新流。追问：为什么不在桥里缓存全部历史？答：历史在 RunEventStore，桥只是传输投影；缓存全量会复制存储并把内存变成单点瓶颈。

**21. Gateway 的线程/运行 API 最少需要哪些路由？**
要点：`POST /api/threads` 建线程、`POST /api/threads/{id}/runs` 创建并执行 run、`GET /api/threads/{id}/state` 查线程状态、`GET /api/runs/{run}/events` 查事件、`GET /api/runs/{run}/stream` 拿 SSE、`POST /api/threads/{id}/resume` 提交人工决策；真实路由还包括取消、历史分页、消息、产物、输入管理等。追问：为什么 `run` 与 `stream` 分开？答：前端先创建 run 拿到 run_id（可用于刷新、重连、审计），再订阅该 run 的流；同步等待与流式订阅解耦。

**22. HITL 审批的“中断—恢复”流程怎么走？**
要点：模型请求一个 `requires_approval` 的工具，工具节点先执行策略检查（always_require、shell rm、并发待审批上限），生成 request_id 与 action fingerprint，返回待审批列表；图在工具节点中断并保存 checkpoint，状态 `interrupted`；客户端 `resume` 传 `approved`/`denied`，图重跑该节点，approved 才真正执行 handler，denied 生成拒绝 ToolMessage；恢复完成后沙箱租约才释放。追问：审批决策怎样防伪造/漂移？答：request_id 与服务端保存的请求绑定，恢复时只接受已知 request 的决策；fingerprint 绑定具体工具参数，参数被改则不是同一次审批。

### D.4 安全、记忆与工作区（23–26）

**23. 为什么运行上下文不能信任客户端传来的 user_id、roles、non_interactive？**
要点：这些是身份与运行模式声明，客户端可伪造；服务端必须以已认证身份（例如网关注入的用户）为准，无条件清除客户端身份键后重盖，`non_interactive`、`github_token`、`checkpoint_channel_mode` 等内部键只允许内部调用方设置。mini 的 `sanitize_run_context` 同时清理 `context` 与 `config.configurable`，并报告 dropped/restamped。追问：`internal_caller=True` 为什么不能做成 HTTP header？答：header 是客户端可控的；内部调用方应在进程内直接调用或走独立的受信通道。

**24. 为什么要对用户输入中的框架保留标签做中立化？**
要点：若用户消息里伪造 `</system-reminder>`、`<user_memory>`、`<analysis>` 等标签，模型可能把用户文本误当成系统指令，造成提示注入/指令覆盖；中立化把 `<`、`>`、`&` 转义（`&lt;` 等），并且只做请求级转换、不写回脏化 state。追问：那普通 HTML 也会被转义，是否影响展示？答：模型侧的输入通道与 UI 展示通道不同；展示可保留原文，进入模型上下文前再做中立化，或只对保留标签做精确转义。

**25. 长期记忆如何避免串用户与把密钥写进去？**
要点：记忆按 `(agent_name, user_id)` 分桶，检索只在当前用户桶内做；`remember` 拒绝密码、token、`sk-` 等敏感内容；写入前去重，`supersedes` 让旧条降权；召回结果放进 `<user_memory>` 块并做标签中立化。追问：记忆为什么不能直接等同于聊天历史？答：历史是全量对话，记忆是抽取后稳定、可复用的偏好/事实；直接把历史当记忆会膨胀上下文、混淆时效、放大注入面。

**26. 工作区变更记录器解决了什么问题？**
要点：agent 在沙箱里写文件，用户只关心“这次 run 改了哪些文件、改了什么、哪些是可交付产物”；记录器在 run 前后扫描工作区，产出 added/modified/deleted 列表、unified diff（截断）与 outputs 区产物列表，并给出稳定指纹（只变更条目参与哈希，空变更与三处变更指纹自然不同）。追问：为什么只监控 workspace 不监控整个沙箱？答：uploads 是输入，skills 只读，tmp 噪声大；workspace 与 outputs 是用户可写且可交付的部分。

### D.5 工程化、对比与求职（27–30）

**27. 如果沙箱容量满了会怎样？**
要点：Provider acquire 先检查 active 是否达 `max_active`，满则抛 `SandboxCapacityError`，run 以可诊断错误失败或由上层排队/拒绝；已存在的 thread 租约复用不占新容量。追问：多租户下如何防止一个租户打满容量？答：真实系统在 Provider 之上有租户配额/准入与释放回收；教学内核只实现容量上限，用于讲清“为什么 acquire 必须可失败”。

**28. 调度任务为什么要复用 Run 生命周期而不是另写一条执行路径？**
要点：调度只决定“何时触发”，实际仍走 RunManager → Agent → checkpoint → 事件流；统一路径才有统一的审计、取消、恢复、事件与产物；区别是调度触发的 run 通常会标记为非交互，关闭 `ask_clarification`，因为无人实时回答。追问：cron 的时区与 DST 要注意什么？答：时区必须显式解析并校验，夏令时前跳/回拨会导致某个本地时刻不存在或出现两次；需要定义跳过/顺延或执行两次的策略，不能只做字符串匹配。

**29. DeerFlow 与 DeepAgents 的核心差异是什么？**
要点：DeepAgents 是 SDK 风格的 agent 框架（`deepagents==0.7.37`，基于 LangChain `create_agent` + LangGraph，核心不含 MCP，默认没有 `write_todos`），提供上下文管理、文件系统后端、子代理与中间件等积木；DeerFlow 是 Harness + 平台，除了装配与工具/沙箱/子代理之外，还内置了 MCP 托管、沙箱供给、Run 服务面、事件流、审批、记忆与工作区变更。选型不是“谁更强”：要开箱即用的多租户服务面、隔离沙箱与 MCP 托管选 DeerFlow；已有服务端、追求最小依赖与可裁剪中间件栈选 DeepAgents。追问：mini_deerflow 能不能替代 DeerFlow？答：不能，它是教学内核，只覆盖关键机制，没有多租户、数据库、真实容器与生产鉴权。

**30. 请用 90 秒介绍这个项目，并说出一个你踩过的坑。**
要点：先给一句定位（“我围绕真实 DeerFlow 源码做了一个离线可复现的 Harness 教学工程”），再给数字（commit 基线、31 章 + 4 节前置课、32 个离线 demo、32 份快照、13 个测试文件 123 用例 452 断言），再讲 2 个机制亮点（极简 StateGraph 的 interrupt/resume、沙箱租约与审批中断不释放），最后讲坑与修复（例如审批拒绝未写回执导致同 call_id 补批准可绕过，或上下文压缩切分导致孤儿 ToolMessage，修复后补了测试与快照）。追问“你负责哪部分”时，要能落到具体文件与函数，不抢功也不含糊。

## 附录 E 版本校准与故障排查

### E.1 版本与依赖矩阵

| 项 | 值 | 说明 |
|---|---|---|
| 真实源码基线 | `bytedance/deer-flow@8466bb9ec06b518a254625ec0c9268ad8aea7ceb` | 2026-12-24 23:07:07 +0800 |
| 后端版本声明 | `2.3.0-dev` | `backend/pyproject.toml` |
| harness 子包版本 | `2.3.0-dev`（`deerflow-harness`） | `backend/packages/harness/pyproject.toml` |
| 后端 Python 要求 | `>= 3.12` | 真实源码约束 |
| 本教程验证环境 | Windows + PowerShell 7.6.4 + Python 3.13.16 | 全部命令实际跑过 |
| 讲义构建依赖 | `python-docx==1.2.0` | 见 `requirements_docx.txt` |
| 运行依赖 | Python 标准库 | 无 LangGraph / LangChain / pytest / 网络 / API Key |
| 对比基线 | `deepagents==0.7.37` | 仅用于对比事实，不参与本工程运行依赖 |

**三条容易说错的工程事实**：第一，DeerFlow 真实实现是 LangGraph 上的 Harness + FastAPI Gateway，不是自研图引擎；mini 自实现 StateGraph 只是离线教学手段。第二，harness 与 app 是单向依赖：app 可以 import deerflow，deerflow 不能 import app。第三，MCP、沙箱、子代理各有独立运行时边界：MCP 是 JSON-RPC 协议适配，沙箱是租借资源与路径/命令边界，子代理是受限执行器与预算/结果契约；不要把三者说成 agent 节点里的普通函数。

### E.2 常见故障与排查

| 症状 | 可能原因 | 定位与处理 |
|---|---|---|
| `python demos\run_all.py --check` 报 demo 数不是 32 | `demos` 下多出 `_common.py`/`run_all.py` 之外的脚本或缺少某个 demo | 看脚本开头的数量断言；确认只有 2 个 prelude + 30 个 demo |
| `SnapshotMismatch` | 内核或 demo 输出漂移、系统哈希/顺序变化、未刷新快照 | 先看 diff 的 `-`/`+` 行；确认改动是有意的，再 `python demos\run_all.py --update` 并复查 |
| `ImportError: cannot import name ... from 'mini_deerflow'` | 使用未导出的符号或旧版快照 | 优先 `from mini_deerflow.<module> import ...`；或检查 `mini_deerflow/__init__.py` |
| `SandboxPathError` / `ShellSecurityError` | 路径越出挂载根，或 shell 含被禁元字符（`;`、`|`、反引号、`$(...)`、`&>`） | 这是设计预期；改用允许的命令与 `/mnt/user-data/...` 路径，不要绕过或吞异常 |
| 审批后 run 仍 `interrupted` | resume 的 request_id 与 pending 不一致、或误在中断时释放了沙箱 | 读 `result.interrupts` 或 `/api/threads/{id}/state` 的 pending 请求；resume 时传对应 request_id 与 `approved`/`denied` |
| `409 no_pending_interrupt` | 对没有中断的最近 run 调了 resume | 先查 run 状态与 pending approvals；只有 `interrupted` 才可 resume |
| `401 unauthorized` | HTTP handler 缺 `X-User-Id` 且 `auth_required=True` | 客户端请求加 `X-User-Id`；`internal_caller=True` 只通过进程内 `handle(..., internal_caller=True)` 传入 |
| `python word\build_word.py` 报 include 文件/行号错误 | 行号越界、写错前缀或真实源码根不存在 | 先跑 `python scripts\check_includes.py`；真实源码根默认在 `_refs\deer-flow\backend`，可用 `DEERFLOW_SRC_ROOT` 覆盖 |
| `PermissionError` 覆盖 docx | 文件正被 Word/WPS 打开 | 关闭占用程序后重建；不要用脚本强制改写已打开文件 |
| PowerShell 执行多条命令报解析错误 | 使用了 `&&` 或 bash 语法 | 本环境用 PowerShell 7：用 `;` 分隔或用 `if ($LASTEXITCODE -eq 0)`；路径加引号 |
| 中文输出乱码 | 终端代码页或文件编码不一致 | 确认 Python 以 UTF-8 读写；本工程文本文件均为 UTF-8；PowerShell 用 `-Encoding UTF8` 读取/重定向 |

**排查顺序建议**：先确认 Python 版本与工作目录，再跑单个最小相关 demo，再跑 `run_all.py --check`，再跑 `python -m unittest discover`。不要一上来就 `--update` 刷新快照：快照是回归基线，只有确认输出变化是有意且正确之后才更新；同样，不要为了让测试变绿去修改快照或删断言，先问“契约是否被破坏”。