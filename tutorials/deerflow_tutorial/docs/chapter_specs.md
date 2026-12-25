# 讲义章节规格（写作交接）

## 全局规格

- 目标：Agent 算法工程师 / Agent 产品经理求职导向，机制级深度，不写科普式浅层内容；每个判断给出因果与证据。
- 版本基线：`bytedance/deer-flow` commit `8466bb9ec06b518a254625ec0c9268ad8aea7ceb`，`backend/pyproject.toml` 版本 `2.3.0-dev`，要求 Python >= 3.12。
- 教材双轨：真实源码（按文件路径 + 行号，通过 `{{include:real:...}}` / `{{include:app:...}}` 引入）+ 纯 Python `mini_deerflow`（通过 `{{include:mini_deerflow/...#Lx-Ly}}` / `{{include:...}}` 引入）+ 可运行 `demos` + 确定性 `snapshots`。
- 每章五段式（标题用 `###`，不要用 `####`）：
  1. `### 一、本章目标与前置`：3–5 条目标；前置章节/概念；一句“读完你应该能回答”。
  2. `### 二、术语卡`：Markdown 表格（术语 | 定义 | 源码/代码位置），4–6 行；再补 1–2 段字段契约或输入输出说明。
  3. `### 三、真实源码与 mini 实现逐段讲解`：先 `{{include:real:...#Lx-Ly}}`（或 app），2–4 段解释“这段在做什么、为什么这样设计、失败路径是什么”；再 include mini 对应代码段（可 2–3 段）并逐段讲；最后一张“真实 ↔ mini ↔ 差异”对照表。
  4. `### 四、动手验证`：`{{include:demos/demo_xx.py}}`（demo 全文或核心段）；给出 PowerShell 运行命令；`{{include:snapshots/demo_xx.json#Lx-Ly}}` 截取关键片段（先读快照确定行号）；列出 3–5 个观察点（带具体数字/字段/事件名，必须来自真实快照）；给 1 个“改造练习”。
  5. `### 五、自测题与答案`：3–4 题（概念 + 排障 + 设计取舍），每题给答案与理由，不能只给结论。
- 所有数字、输出、事件名、路径必须来自真实文件/实际运行；禁止编造函数名、行号、命令输出。
- include 指令必须单独一行；可先读 `docs/real_source_map.md`，但以 `python scripts/check_includes.py` 结果为准。
- 文中引用真实源码时写清路径与行号（如 `packages/harness/deerflow/agents/thread_state.py` 第 486–512 行）。
- 语言：简体中文，术语保留英文原词；段落紧凑、信息密度高；每章正文约 3500–5500 汉字（不含代码）。
- 不允许空章、占位符、TODO；完成前必须运行 `python scripts/check_includes.py`（允许其他组未完成文件造成失败，但须保证自己负责文件的 include 全部通过）。

## 篇章与章节映射

### 00_intro.md（第零篇 前置课，4 节）
- `# 第零篇 前置课：从 LangGraph 到 DeerFlow 的最小内核`
- `## 0.1 DeerFlow 是什么：从 Deep Research 到 Super-Agent Harness`
  - 真实：`backend/pyproject.toml` L1–L12（版本/依赖）、`agents/__init__.py` L1–L39
  - mini：`mini_deerflow/__init__.py` L1–L50、`mini_deerflow/compare.py` 对比可后置提及
  - demo：无；快照：无；用版本基线与架构图（代码块文本图）
- `## 0.2 Harness 最小内核：StateGraph、状态归约、线程与检查点`
  - 真实：`agents/thread_state.py` L486–L512、`runtime/checkpoint_mode.py` L22–L90
  - mini：`mini_deerflow/graph.py` L1–L70、L190–L320（按实际行号）
  - demo：`demos/prelude_01_state_graph.py`；快照：`snapshots/prelude_01_state_graph.json`
- `## 0.3 消息、工具调用与流式事件协议`
  - 真实：`runtime/events/store/base.py` L83–L130、`runtime/stream_bridge/base.py` L21–L124
  - mini：`mini_deerflow/messages.py`、`mini_deerflow/runtime.py` 关键段
  - demo：`demos/prelude_02_stream_protocol.py`；快照：`snapshots/prelude_02_stream_protocol.json`
- `## 0.4 离线复现方法：mini_deerflow 的边界、命令与快照约定`
  - 真实：`runtime/runs/worker.py` L1154–L1200
  - mini：`mini_deerflow/snapshot.py` 全文
  - demo：无；列出 `demos/run_all.py`、`scripts/update_snapshots.py`、`python -m unittest discover -s tests -p "test_*.py"`、约束（无 API Key、无第三方依赖、Windows PowerShell 用 `;` 不用 `&&`）；说明哪些是 mini 简化：异步并发、真实 provider、完整 OAuth/DB/容器沙箱等。

### 01_p1.md（第 1 篇 架构与运行主线，第 1–5 章）
- `# 第 1 篇 架构与运行主线`
- `## 第 1 章 服务拓扑与 Harness/App 单向边界`：demo_01；真实 `app:gateway/app.py` L1190–L1225 + `agents/__init__.py` L1–L39；mini `mini_deerflow/http.py` 顶部 + `mini_deerflow/config.py`。
- `## 第 2 章 ThreadState：线程状态、字段契约与 reducer`：demo_02；真实 `agents/thread_state.py` L486–L512；mini `mini_deerflow/graph.py` `_merge` 段 + `mini_deerflow/agent.py` prepare 段。
- `## 第 3 章 Run 生命周期：RunManager、worker 与取消`：demo_03；真实 `runtime/runs/manager.py` L404–L457 + `runtime/runs/worker.py` L1154–L1215；mini `mini_deerflow/runtime.py` RunManager 段。
- `## 第 4 章 检查点：checkpoint、恢复与 fork`：demo_04；真实 `agents/lead_agent/agent.py` L977–L999 + `runtime/checkpoint_state.py` L116–L148；mini `mini_deerflow/graph.py` `InMemoryCheckpointer` / `_iter_run` 段。
- `## 第 5 章 中间件链：模型调用前到底发生了什么`：demo_05；真实 `agents/lead_agent/agent.py` L584–L640 + L486–L520；mini `mini_deerflow/agent.py` `default_middlewares` 与 `agent_node` 段；列出真实核心中间件顺序（ThreadData, Uploads, Sandbox, Summarization, Title, TodoList, ViewImage, Clarification, 以及动态上下文/技能激活等）与 mini 12 个中间件映射。
- 演示脚本对应：`demo_01_architecture_boundary.py` … `demo_05_middleware_chain.py`，快照同名。

### 02_p2.md（第 2 篇 装配、模型与上下文，第 6–10 章）
- `# 第 2 篇 装配、模型与上下文`
- `## 第 6 章 Lead Agent 装配：make_lead_agent 与 assembly descriptor`：demo_06；真实 `agents/lead_agent/agent.py` L950–L1075；mini `mini_deerflow/agent.py` `assembly()` + `build_lead_agent`。
- `## 第 7 章 模型工厂：多供应商、参数解析与 fallback`：demo_07；真实 `models/factory.py` L621–L700 + `models/fallbacks.py` L51–L69、L149–L205；mini `mini_deerflow/models.py`。
- `## 第 8 章 上下文工程：摘要压缩、token 预算与工具输出裁剪`：demo_08；真实 `agents/middlewares/summarization_middleware.py` L129–L200 + `runtime/context_compaction.py` L68–L110；mini `mini_deerflow/context.py` 全文。
- `## 第 9 章 文件面：uploads、artifacts 与线程数据目录`：demo_09；真实 `agents/middlewares/thread_data_middleware.py` L8–L93 + `agents/middlewares/uploads_middleware.py` L1–L80；mini `mini_deerflow/sandbox.py` 路径映射段 + `agent.py` UploadsMiddleware。
- `## 第 10 章 目标与规划：todos、goal 状态与完成判定`：demo_10；真实 `agents/thread_state.py` L486–L512 + `runtime/goal.py` L78–L130、L596–L640；mini `mini_deerflow/agent.py` prepare 中 todos/goal + `graph.py` update_state；明确真实 `goal` 是 thread-scoped 完成条件，不能和 todo 列表混为一谈。

### 03_p3.md（第 3 篇 工具、沙箱与技能，第 11–17 章）
- `# 第 3 篇 工具、沙箱与技能`
- `## 第 11 章 工具系统：三类来源合并与延迟工具发现`：demo_11；真实 `tools/tools.py` L163–L245；mini `mini_deerflow/tools.py` ToolRegistry 段。
- `## 第 12 章 工具执行语义：参数校验、错误包装、回执与幂等`：demo_12；真实 `agents/middlewares/tool_error_handling_middleware.py` L95–L118、L389–L430 + `tool_receipt_middleware.py` L45–L115；mini `mini_deerflow/tools.py` validate/invoke 段。
- `## 第 13 章 沙箱抽象：Provider、租约、虚拟路径与隔离`：demo_13；真实 `sandbox/sandbox_provider.py` L22–L70、L111–L190 + `sandbox/lease.py` L263–L320；mini `mini_deerflow/sandbox.py` VirtualPathMapper/LocalVirtualSandboxProvider。
- `## 第 14 章 沙箱工具：shell/文件操作的命令边界与安全`：demo_14；真实 `sandbox/command_scope.py` L1–L73 + `sandbox/path_patterns.py` L1–L80；mini `mini_deerflow/sandbox.py` VirtualShell。
- `## 第 15 章 Skills：发现、frontmatter、渐进式加载与激活`：demo_15；真实 `skills/parser.py` L110–L140、L213–L290 + `skills/catalog.py` L123–L180；mini `mini_deerflow/skills.py`。
- `## 第 16 章 MCP 协议：stdio JSON-RPC、工具发现与调用`：demo_16；真实 `mcp/client.py` L14–L82 + `mcp/tools.py` L493–L540；mini `mini_deerflow/mcp.py` FakeStdioTransport/MCPClient/MCPToolAdapter。
- `## 第 17 章 MCP 工程化：会话池、路由、超时、权限与长任务`：demo_17；真实 `mcp/session_pool.py` L213–L268、L556–L625；mini `mini_deerflow/mcp.py` MCPSessionPool；讲清真实生产里的 OAuth/绑定/租约与 mini 简化。

### 04_p4.md（第 4 篇 子代理与长任务编排，第 18–21 章）
- `# 第 4 篇 子代理与长任务编排`
- `## 第 18 章 子代理执行器：委派、工具相关性与后台运行`：demo_18；真实 `subagents/executor.py` L991–L1060、L2577–L2635 + `subagents/registry.py` L1–L80；mini `mini_deerflow/subagents.py` SubagentExecutor。
- `## 第 19 章 子代理预算：并发/总数/turn 限制、取消与超时`：demo_19；真实 `subagents/config.py` L1–L60 + `subagents/capacity.py` L1–L100 + `subagents/turn_budget.py` L30–L95；mini `mini_deerflow/subagents.py` budget/CancelToken。
- `## 第 20 章 子代理结果契约：状态、验收检查与可观测性`：demo_20；真实 `subagents/acceptance_checks.py` L1–L70 + `subagents/status_contract.py` L1–L80；mini `mini_deerflow/subagents.py` SubagentResult/check_contract。
- `## 第 21 章 调度任务：Scheduler 如何复用同一 Run 生命周期`：demo_21；真实 `scheduler/schedules.py` L1–L80 + `runtime/run_origin.py` L1–L66；mini `mini_deerflow/http.py` internal_caller/sanitize 段 + `security.py`；核心论点：scheduler 只决定何时（cron/once/timezone），run 仍走同一 RunManager/Agent，非交互策略会关闭 ask_clarification。

### 05_p5.md（第 5 篇 持久化、流与网关，第 22–26 章）
- `# 第 5 篇 持久化、流与网关`
- `## 第 22 章 事件存储：RunEventStore、journal 与重放`：demo_22；真实 `runtime/events/store/base.py` L83–L130 + `runtime/journal.py` L326–L360；mini `mini_deerflow/runtime.py` RunEventStore/RunManager。
- `## 第 23 章 流式桥接：StreamBridge、SSE 帧与断线恢复`：demo_23；真实 `runtime/stream_bridge/base.py` L21–L124；mini `mini_deerflow/runtime.py` StreamBridge。
- `## 第 24 章 Gateway HTTP：线程/运行 API 与后端适配`：demo_24；真实 `app:gateway/routers/thread_runs.py` L1382–L1420 + `app:gateway/app.py` L1190–L1225、L1520–L1530；mini `mini_deerflow/http.py` GatewayApp。
- `## 第 25 章 HITL 与审批：工具人工确认、恢复与拒绝`：demo_25；真实 `approvals/middleware.py` L60–L112、L253–L285 + `approvals/protocol.py` L1–L25；mini `mini_deerflow/approvals.py` + `agent.py` tools_node 中断/恢复段。
- `## 第 26 章 安全模型：运行上下文信任边界、路径穿越与注入`：demo_26；真实 `runtime/user_context.py` L1–L90 + `agents/middlewares/input_sanitization_middleware.py` L1–L80；mini `mini_deerflow/security.py`。

### 06_p6.md（第 6 篇 工程化、对比与求职，第 27–31 章）
- `# 第 6 篇 工程化、对比与求职`
- `## 第 27 章 长期记忆：用户画像、检索与写回`：demo_27；真实 `agents/memory/manager.py` L132–L180、L269–L315、L351–L367；mini `mini_deerflow/memory.py`。
- `## 第 28 章 工作区变更：扫描、diff、产物回收与提交`：demo_28；真实 `workspace_changes/diff.py` L1–L75 + `workspace_changes/recorder.py` L1–L70；mini `mini_deerflow/workspace.py`。
- `## 第 29 章 综合案例：一次可恢复的深度研究任务`：demo_29；真实 `runtime/runs/worker.py` L1154–L1215 + `agents/lead_agent/agent.py` L950–L1075（综合映射）；mini 多个模块串联；写清链路：输入 → prepare/uploads/skills → agent/tool loop → sandbox 产物 → run events/SSE → workspace changes → checkpoint。
- `## 第 30 章 DeerFlow vs DeepAgents：同题对比与选型边界`：demo_30；无真实 include，使用 `mini_deerflow/compare.py`；必须明确 DeepAgents 事实基线 `deepagents==0.7.37`、不自研 loop（LangChain create_agent + LangGraph）、SDK 核心不含 MCP、默认没有 write_todos；对比表覆盖定位/执行底座/装配/沙箱/子代理/MCP/服务面/学习曲线/求职叙事；给出场景化选型，不做“谁更强”的绝对判断。
- `## 第 31 章 求职表达：如何把 DeerFlow 讲成面试作品`：无 demo；给出 90 秒项目介绍、3 个深挖故事（状态/恢复、沙箱隔离、审批中断）、白板架构图、高频追问 12 条与答法、简历 3 条 bullet、常见翻车点（把 DeerFlow 说成自研 LangGraph、把 MCP 说成 RPC、把审批说成简单 if）；引用 demo_29/demo_30 证据。

### 07_appendix.md（附录 A–E）
- `# 附录`
- `## 附录 A 命令与验收清单`：环境、运行 demo、刷新/校验快照、unittest、构建 Word、构建 zip、验收判定。
- `## 附录 B 真实源码地图`：commit、版本、目录职责、按章节的真实源码坐标表（可用 docs/real_source_map.md 精简）。
- `## 附录 C Snapshot schema 与快照清单`：schema、归一化规则、32 个快照列表（demo 名 → 章节 → 核心断言）。
- `## 附录 D 面试题库（30 题，含追问）`：按架构/状态/工具沙箱/MCP/子代理/事件流/安全/对比/工程化分组；每题含追问与“好答案要点”。
- `## 附录 E 版本校准与故障排查`：commit/版本/依赖矩阵、Windows PowerShell 注意事项、include 越界、快照不一致、python-docx 被占用、编码问题、常见报错定位。

## 写作约束补充
- 不写“本章将介绍”的空话；直接进入机制。
- 至少每章一张表（术语卡之外可再有对照表）。
- 真实源码片段不要整文件倒；每章 1–2 个 include、总行数 ≤ 120 行为宜（第 6 章可 950–1075）。
- mini 源码 include 选核心函数/类，2–4 段，总行数 ≤ 140 行；demo 全文可 include（≤ 160 行），快照截 30–70 行。
- 文末不要写致谢、不要写“由于篇幅”。
- 章标题格式严格：`## 第 1 章 ...`、`## 0.1 ...`、`## 附录 A ...`。