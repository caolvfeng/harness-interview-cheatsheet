# DeerFlow 工程化教程 · 执行大纲（已确认）

> 版本基线：`bytedance/deer-flow` main，commit `8466bb9ec06b518a254625ec0c9268ad8aea7ceb`
> 后端版本：`backend/pyproject.toml` = `2.3.0-dev`，`requires-python >= 3.12`
> 教程工程：纯 Python 3.12+ 离线可运行，不依赖 LangGraph / LangChain。

## 第零篇 前置课（4 节）

- 0.1 DeerFlow 是什么：从 Deep Research 到 Super-Agent Harness
- 0.2 Harness 最小内核：StateGraph、状态归约、线程与检查点（`prelude_01_state_graph.py`）
- 0.3 消息、工具调用与流式事件协议（`prelude_02_stream_protocol.py`）
- 0.4 离线复现方法：`mini_deerflow` 的边界、命令与快照约定

## 第 1 篇 架构与运行主线（第 1–5 章）

1. 服务拓扑与 Harness/App 单向边界（`demo_01_architecture_boundary.py`）
2. ThreadState：线程状态、字段契约与 reducer（`demo_02_thread_state.py`）
3. Run 生命周期：RunManager、worker 与取消（`demo_03_run_lifecycle.py`）
4. 检查点：checkpoint、恢复与 fork（`demo_04_checkpoint_resume.py`）
5. 中间件链：模型调用前到底发生了什么（`demo_05_middleware_chain.py`）

## 第 2 篇 装配、模型与上下文（第 6–10 章）

6. Lead Agent 装配：`make_lead_agent` 与 assembly descriptor（`demo_06_lead_assembly.py`）
7. 模型工厂：多供应商、参数解析与 fallback（`demo_07_model_factory.py`）
8. 上下文工程：摘要压缩、token 预算与工具输出裁剪（`demo_08_context_compaction.py`）
9. 文件面：uploads、artifacts 与线程数据目录（`demo_09_uploads_artifacts.py`）
10. 目标与规划：todos、goal 状态与完成判定（`demo_10_goal_todos.py`）

## 第 3 篇 工具、沙箱与技能（第 11–17 章）

11. 工具系统：三类来源合并与延迟工具发现（`demo_11_tool_registry.py`）
12. 工具执行语义：参数校验、错误包装、回执与幂等（`demo_12_tool_semantics.py`）
13. 沙箱抽象：Provider、租约、虚拟路径与隔离（`demo_13_sandbox_lease.py`）
14. 沙箱工具：shell/文件操作的命令边界与安全（`demo_14_virtual_shell.py`）
15. Skills：发现、frontmatter、渐进式加载与激活（`demo_15_skills_progressive.py`）
16. MCP 协议：stdio JSON-RPC、工具发现与调用（`demo_16_mcp_stdio.py`）
17. MCP 工程化：会话池、路由、超时、权限与长任务（`demo_17_mcp_session_pool.py`）

## 第 4 篇 子代理与长任务编排（第 18–21 章）

18. 子代理执行器：委派、工具相关性与后台运行（`demo_18_subagent_delegate.py`）
19. 子代理预算：并发/总数/turn 限制、取消与超时（`demo_19_subagent_budget.py`）
20. 子代理结果契约：状态、验收检查与可观测性（`demo_20_subagent_contract.py`）
21. 调度任务：Scheduler 如何复用同一 Run 生命周期（`demo_21_scheduler_noninteractive.py`）

## 第 5 篇 持久化、流与网关（第 22–26 章）

22. 事件存储：RunEventStore、journal 与重放（`demo_22_run_event_store.py`）
23. 流式桥接：StreamBridge、SSE 帧与断线恢复（`demo_23_stream_bridge.py`）
24. Gateway HTTP：线程/运行 API 与后端适配（`demo_24_http_gateway.py`）
25. HITL 与审批：工具人工确认、恢复与拒绝（`demo_25_approval_hitl.py`）
26. 安全模型：运行上下文信任边界、路径穿越与注入（`demo_26_security_boundary.py`）

## 第 6 篇 工程化、对比与求职（第 27–31 章）

27. 长期记忆：用户画像、检索与写回（`demo_27_memory.py`）
28. 工作区变更：扫描、diff、产物回收与提交（`demo_28_workspace_changes.py`）
29. 综合案例：一次可恢复的深度研究任务（`demo_29_capstone_research.py`）
30. DeerFlow vs DeepAgents：同题对比与选型边界（`demo_30_compare_deepagents.py`）
31. 求职表达：如何把 DeerFlow 讲成面试作品（无 demo，附问答演练）

## 附录 A–E

- A 命令与验收清单
- B 真实源码地图（commit + 路径 + 符号）
- C Snapshot schema 与快照清单
- D 面试题库（30 题，含追问）
- E 版本校准与故障排查

## 交付规格

- 32 个案例：`prelude` 2 个 + `demo_01..demo_30`
- 32 个快照：每个案例一个确定性 JSON 快照（另加汇总清单）
- 测试：13 个文件 / 123 用例 / 452 断言，`unittest` 零外部依赖
- Word：每章五段式（目标与前置、术语卡、真实+mini 源码逐段讲解、动手验证、自测题与答案）
- 双智能体多轮评审：面试官 + 候选者，直到 P0/P1 清零，报告写入 `debate/deerflow/`