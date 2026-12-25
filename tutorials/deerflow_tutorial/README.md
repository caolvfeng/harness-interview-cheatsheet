# DeerFlow 工程化教程：基于真实 deer-flow 与 mini_deerflow 源码

面向 Agent 算法工程师 / Agent 产品经理求职的机制级教程。以 `bytedance/deer-flow` 真实后端源码为基线，配套一个纯 Python、零第三方依赖、离线可复现的 `mini_deerflow` 教学内核，以及 32 个可运行 demo、32 份确定性快照、13 个 unittest 测试文件与 31 章 + 4 节前置课 + 附录 A–E 的 Word 讲义。

## 基线事实

- 真实仓库：`bytedance/deer-flow`（main），锁定 commit `8466bb9ec06b518a254625ec0c9268ad8aea7ceb`（2026-12-24 23:07:07 +0800，`fix(gateway): wait for committed run status in AgentRuns.wait() (#9715)`）
- 后端版本声明：`backend/pyproject.toml` 为 `2.3.0-dev`，`requires-python >= 3.12`；harness 子包 `deerflow-harness` 同为 `2.3.0-dev`
- 对比基线：`deepagents==0.7.37`（只用于第 30 章对比，不是本工程运行依赖）
- 本机验证环境：Windows + PowerShell 7.6.4 + Python 3.13.16；运行 demo/测试只用标准库；重建 Word 只需 `python-docx==1.2.0`

**三条容易讲错的事实**：

1. DeerFlow 真实实现是 LangGraph 之上的 Harness + FastAPI Gateway，**不是**自研图引擎。`mini_deerflow` 自实现极简 `StateGraph` 只是离线教学手段。
2. Harness 与 App 是**单向依赖**：`backend/app` 装配并调用 `deerflow`（harness），harness 不反向 import app。
3. MCP / 沙箱 / 子代理各有**独立运行时边界**：MCP 是 JSON-RPC 协议适配与会话池，沙箱是租借资源 + 路径/命令边界，子代理是受限执行器 + 预算 + 结果契约，不是 agent 节点里的普通函数。

## 目录结构

```text
deerflow_tutorial/
├─ mini_deerflow/           # 纯 Python 离线教学内核（19 个业务模块 + `__init__.py`，共 20 个 .py）
│  ├─ messages.py           # 消息、ToolCall、add_messages、token 估算
│  ├─ graph.py              # StateGraph / InMemoryCheckpointer / interrupt-resume
│  ├─ models.py             # ScriptedChatModel / FallbackChatModel / ModelRegistry
│  ├─ tools.py              # ToolRegistry、schema 校验、幂等回执、审批门
│  ├─ sandbox.py            # 虚拟挂载、路径映射、VirtualShell、沙箱 Provider/Lease
│  ├─ skills.py             # SKILL.md frontmatter 解析、目录、渐进激活
│  ├─ mcp.py                # Fake stdio JSON-RPC、MCPClient、会话池、工具适配
│  ├─ context.py            # ContextCompactor、工具输出裁剪
│  ├─ subagents.py          # 子代理执行器、预算、取消/超时、结果契约
│  ├─ runtime.py            # RunManager、RunEventStore、StreamBridge(SSE)
│  ├─ approvals.py          # 审批请求/策略/存储
│  ├─ security.py           # 上下文清洗、标签中立化、注入规则、脱敏、上传路径检查
│  ├─ memory.py             # 用户隔离的长期记忆
│  ├─ workspace.py          # 工作区变更记录与 diff
│  ├─ config.py             # AppConfig 与默认值校验
│  ├─ agent.py              # LeadAgent、12 个中间件、工具循环、审批中断/恢复
│  ├─ http.py               # 无框架 GatewayApp HTTP handler
│  ├─ compare.py            # 与 DeepAgents 的九维对比
│  └─ snapshot.py           # deerflow-snapshot/v1 写入/校验
├─ demos/                   # 32 个 demo：prelude_01..02 + demo_01..30（+ _common.py、run_all.py）
├─ snapshots/               # 32 份 JSON 快照 + INDEX.json（由 update_snapshots.py 本地生成，不随 zip 交付）
├─ tests/                   # 13 个标准库 unittest 文件
├─ scripts/                 # 快照/zip/验收/ include 校验辅助脚本
├─ word/
│  ├─ build_word.py         # Markdown → docx（include 真实源码/mini/demo/快照）
│  └─ content/              # 8 个 Markdown 内容文件
├─ docs/                    # outline.md、chapter_specs.md、real_source_map.md
├─ debate/                  # 双智能体评审报告（deerflow/）
├─ README.md
├─ requirements_docx.txt
└─ DeerFlow_工程化教程_基于真实deer-flow与mini_deerflow源码.docx
```

## 快速开始

```powershell
Set-Location 'D:\日常办公\harness-tutorial\deerflow_tutorial'

# 单个 demo（默认校验快照，不一致会抛 SnapshotMismatch）
python demos\demo_01_architecture_boundary.py
python demos\demo_25_approval_hitl.py

# 全量 32 个 demo 校验（实测约 12–18 秒）
python demos\run_all.py --check

# 全量单元测试（标准库 unittest；本机未装 pytest）
python -m unittest discover -s tests -p "test_*.py" -v

# 重建 Word（需要真实源码参考克隆，见下）
python word\build_word.py

# 打包源码 zip
python scripts\build_zip.py
```

刷新快照（仅在确认输出变化是有意且正确时）：

```powershell
python demos\run_all.py --update
python scripts\update_snapshots.py   # 逐 demo 刷新并生成 snapshots\INDEX.json
```

## 32 个 demo 与章节对应

所有脚本均可独立 `python demos\<name>.py` 运行，快照名 = 脚本去 `.py`。

| # | 脚本 | 快照 | 章节 | 核心验证 |
|---|---|---|---|---|
| 0 | `prelude_01_state_graph.py` | `prelude_01_state_graph` | 0.2 | StateGraph 循环、reducer、checkpoint 历史、add_messages |
| 1 | `prelude_02_stream_protocol.py` | `prelude_02_stream_protocol` | 0.3 | RunManager 事件、SSE 帧、Last-Event-ID/after_seq 续传 |
| 2 | `demo_01_architecture_boundary.py` | `demo_01_architecture_boundary` | 第 1 章 | 四层拓扑、依赖单向边、AppConfig 回环校验 |
| 3 | `demo_02_thread_state.py` | `demo_02_thread_state` | 第 2 章 | 消息角色、state 字段、reducer、usage、title |
| 4 | `demo_03_run_lifecycle.py` | `demo_03_run_lifecycle` | 第 3 章 | RunManager 多 run 生命周期、取消、事件 |
| 5 | `demo_04_checkpoint_resume.py` | `demo_04_checkpoint_resume` | 第 4 章 | 中断/恢复、checkpoint 链、fork |
| 6 | `demo_05_middleware_chain.py` | `demo_05_middleware_chain` | 第 5 章 | 12 个中间件顺序、记忆/上传命中、自定义中间件 |
| 7 | `demo_06_lead_assembly.py` | `demo_06_lead_assembly` | 第 6 章 | assembly descriptor、签名哈希、deferred 工具发现 |
| 8 | `demo_07_model_factory.py` | `demo_07_model_factory` | 第 7 章 | ModelRegistry 校验、fallback 降级、非 retryable 直抛 |
| 9 | `demo_08_context_compaction.py` | `demo_08_context_compaction` | 第 8 章 | 预算内 no-op、超预算摘要、工具输出裁剪 |
| 10 | `demo_09_uploads_artifacts.py` | `demo_09_uploads_artifacts` | 第 9 章 | 上传注入、路径检查、outputs 产物识别 |
| 11 | `demo_10_goal_todos.py` | `demo_10_goal_todos` | 第 10 章 | todos、goal 完成条件、checkpoint next |
| 12 | `demo_11_tool_registry.py` | `demo_11_tool_registry` | 第 11 章 | 多来源注册、deferred 检索、schema 哈希 |
| 13 | `demo_12_tool_semantics.py` | `demo_12_tool_semantics` | 第 12 章 | 参数校验错误、幂等回执、审批拒绝缓存 |
| 14 | `demo_13_sandbox_lease.py` | `demo_13_sandbox_lease` | 第 13 章 | 路径映射/穿越拒绝、租约 refcount、容量上限 |
| 15 | `demo_14_virtual_shell.py` | `demo_14_virtual_shell` | 第 14 章 | 虚拟 shell 命令、重定向、元字符拒绝 |
| 16 | `demo_15_skills_progressive.py` | `demo_15_skills_progressive` | 第 15 章 | 技能目录、渐进 view/activate、slash 激活 |
| 17 | `demo_16_mcp_stdio.py` | `demo_16_mcp_stdio` | 第 16 章 | initialize/list/call/resources、JSON-RPC 错误、工具适配 |
| 18 | `demo_17_mcp_session_pool.py` | `demo_17_mcp_session_pool` | 第 17 章 | 会话复用、TTL 淘汰、慢工具超时、register_into |
| 19 | `demo_18_subagent_delegate.py` | `demo_18_subagent_delegate` | 第 18 章 | 子代理委派、tool_call_id 关联、白名单越权拒绝 |
| 20 | `demo_19_subagent_budget.py` | `demo_19_subagent_budget` | 第 19 章 | 并发/总数/turn/取消/超时/模型错误状态矩阵 |
| 21 | `demo_20_subagent_contract.py` | `demo_20_subagent_contract` | 第 20 章 | 结果契约校验、坏契约拒绝、事件类型 |
| 22 | `demo_21_scheduler_noninteractive.py` | `demo_21_scheduler_noninteractive` | 第 21 章 | 调度 due、非交互拒绝澄清、客户端伪造字段清洗 |
| 23 | `demo_22_run_event_store.py` | `demo_22_run_event_store` | 第 22 章 | 事件 seq 连续、after_seq 重放、断档报错 |
| 24 | `demo_23_stream_bridge.py` | `demo_23_stream_bridge` | 第 23 章 | SSE 解析、Last-Event-ID、limit、values 快照上限 |
| 25 | `demo_24_http_gateway.py` | `demo_24_http_gateway` | 第 24 章 | 线程/run/state/stream/resume 全链路 HTTP handler |
| 26 | `demo_25_approval_hitl.py` | `demo_25_approval_hitl` | 第 25 章 | 审批中断、approved 执行、denied 拒绝、租约释放 |
| 27 | `demo_26_security_boundary.py` | `demo_26_security_boundary` | 第 26 章 | 上下文清洗、标签中立化、注入规则、密钥脱敏、上传路径 |
| 28 | `demo_27_memory.py` | `demo_27_memory` | 第 27 章 | 用户隔离、去重、敏感拒绝、检索排序、记忆块注入 |
| 29 | `demo_28_workspace_changes.py` | `demo_28_workspace_changes` | 第 28 章 | added/modified/deleted、产物、diff、空账本指纹稳定 |
| 30 | `demo_29_capstone_research.py` | `demo_29_capstone_research` | 第 29 章 | 综合链路：事件、checkpoint、usage、产物、账本、技能 |
| 31 | `demo_30_compare_deepagents.py` | `demo_30_compare_deepagents` | 第 30 章 | 与 DeepAgents 0.7.37 九维对比、场景化选型 |

## 验收与实测数据

| 指标 | 实测值 |
|---|---|
| 离线 demo | 32 个（prelude 2 + demo_01..demo_30） |
| demo 校验模式 | `32/32 demos passed`（约 12–18 秒） |
| 快照 | 32 份，schema `deerflow-snapshot/v1`，无宿主绝对路径/时间戳 |
| 测试文件 | 13 个（纯标准库 `unittest`） |
| test method | 123 个 |
| 断言 | 452 条 AST 计数的 `assert` / `assert*()` 调用 |
| 测试结果 | `Ran 123 tests ... OK`（0 失败 / 0 错误 / 0 跳过） |
| Word 正文内容文件 | 8 个（`00_intro` + `01_p1`…`06_p6` + `07_appendix`） |
| 正文 include | 222 个（真实 harness / app / mini / demo / 快照） |
| Word 结构 | 8 个一级标题（第零篇 + 六篇 + 附录）；40 个二级标题 = 4 节前置课 + 31 章 + 附录 A–E |
| 重建 Word | `python word\\build_word.py`（约 400–500 KB） |

## Word 讲义结构

- 封面 + 目录域 + 页码；每个“篇”另起一页；`Heading 1/2/3` 对应篇/章/五段式小节。
- **第零篇** 4 节前置课：0.1 DeerFlow 是什么；0.2 StateGraph/归约/检查点；0.3 消息/工具调用/流式协议；0.4 离线复现与边界。
- **第 1 篇** 第 1–5 章：服务拓扑与单向边界、ThreadState、Run 生命周期、检查点恢复、中间件链。
- **第 2 篇** 第 6–10 章：Lead Agent 装配、模型工厂/fallback、上下文压缩、uploads/artifacts、goal/todos。
- **第 3 篇** 第 11–17 章：工具注册、工具执行语义、沙箱租约、虚拟 shell 安全、Skills、MCP stdio、MCP 会话池。
- **第 4 篇** 第 18–21 章：子代理执行器、预算/取消/超时、结果契约/验收、调度非交互 run。
- **第 5 篇** 第 22–26 章：RunEventStore、StreamBridge/SSE、Gateway HTTP、HITL 审批、安全边界。
- **第 6 篇** 第 27–31 章：长期记忆、工作区变更、综合案例、DeerFlow vs DeepAgents、求职表达（90 秒介绍/白板图/深挖故事/追问/简历 bullet）。
- **附录** A 命令与验收、B 真实源码地图、C 快照 schema 与 32 份清单、D 30 道面试题含追问、E 版本校准与排障。
- 第 0–30 章（第 31 章除外）五段式：本章目标与前置 / 术语卡 / 真实源码与 mini 逐段讲解 / 动手验证 / 自测题与答案。每章含真实源码与 mini 对照表、demo 全文或核心段、快照关键数值观察点、改造练习与带因果解释的答案。

## 真实源码参考克隆（重建 Word 需要）

Word 中 `{{include:real:path#Lx-Ly}}` 与 `{{include:app:path#Lx-Ly}}` 从本机真实源码读取：

- 默认路径：`D:\日常办公\harness-tutorial\_refs\deer-flow\backend`
- 可用环境变量 `DEERFLOW_SRC_ROOT` 指向其他机器的 `backend` 目录
- 换机器时：`git clone` 后 `git checkout 8466bb9ec06b518a254625ec0c9268ad8aea7ceb`，确保 `backend\packages\harness\deerflow` 与 `backend\app` 存在
- **源码 zip 不打包真实源码克隆**；只打包本教程工程（mini、demos、tests、snapshots、word、scripts、docs、README、docx）

## 已知边界与设计说明

- `mini_deerflow` 是教学内核，不是生产替代品：没有真实 LLM 供应商、数据库、容器隔离、多租户鉴权、asyncio 调度与分布式事件总线；对应真实能力在每章“真实 ↔ mini ↔ 差异”表逐项标注。
- `ScriptedChatModel` 按脚本顺序返回，确保 32 个 demo 无需 API Key、无需网络、完全确定性。
- 快照校验严格逐字节；修改内核或 demo 输出后必须确认变更合理再刷新快照。
- 本教程对真实源码的引用锁定上述 commit；不能假定其他 commit 行号相同或 API 未变。
- 若 `build_word.py` 报 include 越界：先跑 `python scripts\check_includes.py`；行号均需落在对应真实文件范围内。