# 真实源码坐标（bytedance/deer-flow@8466bb9ec06b518a254625ec0c9268ad8aea7ceb）

- 后端版本：`backend/pyproject.toml` = `2.3.0-dev`，`requires-python >= 3.12`
- Harness 根：`backend/packages/harness/deerflow/`
- App 根：`backend/app/`
- 本机参考克隆：`D:\日常办公\harness-tutorial\_refs\deer-flow`

Word 构建中的 include 语法：
- `{{include:real:agents/lead_agent/agent.py#L950-L953}}` → Harness 源码
- `{{include:app:gateway/routers/thread_runs.py#L1382-L1399}}` → App 源码
- `{{include:demos/demo_xx.py}}` → 工程内 demo
- `{{include:mini_deerflow/agent.py#L1-L40}}` → mini 源码

## 逐章真实源码坐标（可直接作为 include）

| 章 | 主题 | 真实源码（harness 相对路径，除非注明 app:） |
|---|---|---|
| 0.1 | 定位与版本 | `backend/pyproject.toml` L1–L12（版本/依赖）；`agents/__init__.py` L1–L39；`config/app_config.py` 顶部 |
| 0.2 | StateGraph/checkpoint | `agents/thread_state.py` L486–L512；`runtime/checkpoint_mode.py` L22–L90 |
| 0.3 | 消息与事件 | `runtime/events/store/base.py` L83–L130；`runtime/stream_bridge/base.py` L21–L124 |
| 0.4 | 离线复现 | `runtime/runs/worker.py` L1154–L1200（入口签名） |
| 1 | 拓扑与边界 | `app:gateway/app.py` L1190–L1225；`agents/__init__.py` L1–L39；`tools/types.py` L1–L8 |
| 2 | ThreadState | `agents/thread_state.py` L486–L512；`agents/thread_state.py` L101–L130（merge_sandbox） |
| 3 | Run 生命周期 | `runtime/runs/manager.py` L404–L457；`runtime/runs/worker.py` L1154–L1215 |
| 4 | 检查点恢复 | `agents/lead_agent/agent.py` L977–L999；`runtime/checkpoint_state.py` L116–L148；`runtime/checkpoint_mode.py` L81–L104 |
| 5 | 中间件链 | `agents/lead_agent/agent.py` L584–L640；`agents/lead_agent/agent.py` L486–L520 |
| 6 | Lead Agent 装配 | `agents/lead_agent/agent.py` L950–L1075 |
| 7 | 模型工厂/fallback | `models/factory.py` L621–L700；`models/fallbacks.py` L51–L69、L149–L205 |
| 8 | 上下文压缩 | `agents/middlewares/summarization_middleware.py` L129–L200；`runtime/context_compaction.py` L68–L110 |
| 9 | uploads/artifacts | `agents/middlewares/thread_data_middleware.py` L8–L93；`agents/middlewares/uploads_middleware.py` L1–L80 |
| 10 | todos/goal | `agents/thread_state.py` L486–L512；`runtime/goal.py` L78–L130、L596–L640 |
| 11 | 工具来源合并 | `tools/tools.py` L163–L245；`tools/tools.py` L245–L320 |
| 12 | 工具错误/回执 | `agents/middlewares/tool_error_handling_middleware.py` L95–L118、L389–L430；`agents/middlewares/tool_receipt_middleware.py` L45–L115 |
| 13 | 沙箱抽象/租约 | `sandbox/sandbox_provider.py` L22–L70、L111–L190；`sandbox/lease.py` L263–L320 |
| 14 | 沙箱命令边界 | `sandbox/command_scope.py` L1–L73；`sandbox/path_patterns.py` L1–L80；`sandbox/middleware.py` 顶部 |
| 15 | Skills | `skills/parser.py` L110–L140、L213–L290；`skills/catalog.py` L123–L180 |
| 16 | MCP stdio | `mcp/client.py` L14–L82；`mcp/tools.py` L493–L540、L744–L800 |
| 17 | MCP 会话池 | `mcp/session_pool.py` L213–L268、L556–L625 |
| 18 | 子代理执行器 | `subagents/executor.py` L991–L1060、L2577–L2635；`subagents/registry.py` L1–L80 |
| 19 | 子代理预算 | `subagents/config.py` L1–L60；`subagents/capacity.py` L1–L100；`subagents/turn_budget.py` L30–L95 |
| 20 | 子代理契约 | `subagents/acceptance_checks.py` L1–L70；`subagents/status_contract.py` L1–L80 |
| 21 | 调度任务 | `scheduler/schedules.py` L1–L80；`app:scheduler/` 运行时文件；`runtime/run_origin.py` L1–L66 |
| 22 | RunEventStore | `runtime/events/store/base.py` L83–L130；`runtime/journal.py` L326–L360 |
| 23 | StreamBridge/SSE | `runtime/stream_bridge/base.py` L21–L124 |
| 24 | Gateway HTTP | `app:gateway/routers/thread_runs.py` L1382–L1420；`app:gateway/app.py` L1190–L1225；`app:gateway/app.py` L1520–L1530 |
| 25 | HITL 审批 | `approvals/middleware.py` L60–L112、L253–L285；`approvals/protocol.py` L1–L25 |
| 26 | 安全边界 | `runtime/user_context.py` L1–L90；`agents/middlewares/input_sanitization_middleware.py` L1–L80；`sandbox/path_patterns.py` L1–L50 |
| 27 | 长期记忆 | `agents/memory/manager.py` L132–L180、L269–L315、L351–L367 |
| 28 | 工作区变更 | `workspace_changes/diff.py` L1–L75；`workspace_changes/recorder.py` L1–L70 |
| 29 | 综合案例 | 综合 `runtime/runs/worker.py` L1154–L1215（入口签名）与 `agents/lead_agent/agent.py` L950–L1075 |
| 30 | 与 DeepAgents 对比 | 本工程 `mini_deerflow/compare.py`；DeepAgents 基线 `deepagents==0.7.37`（见 `deepagents_tutorial/README.md`） |
| 31 | 求职表达 | 本工程 `demos/demo_29_capstone_research.py` 与 `demos/demo_30_compare_deepagents.py` |

> 注：上表部分行号跨度以 include 构建时校验为准；若越界，构建脚本会报错并提示文件总行数，按实际调整。引用时优先引用已核对的小段（如 `agent.py` L950–L1000、`thread_state.py` L486–L512、`tools/tools.py` L163–L245、`approvals/middleware.py` L60–L112 等）。