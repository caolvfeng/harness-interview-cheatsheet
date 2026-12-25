# DeerFlow 工程化教程：基于真实 deer-flow 与 mini_deerflow 源码

面向 Agent 算法工程师 / Agent 产品经理求职的机制级教程。以 `bytedance/deer-flow` 真实后端源码为基线，配套一个纯 Python、零第三方依赖、离线可复现的 `mini_deerflow` 教学内核，以及 32 个可运行 demo、32 份确定性快照、13 个 unittest 测试文件。

- 讲义：`DeerFlow_工程化教程_基于真实deer-flow与mini_deerflow源码.md`（第零篇 4 节前置课 + 六篇 31 章 + 附录 A–E）

## 基线事实

- 真实仓库：`bytedance/deer-flow`（main），锁定 commit `8466bb9ec06b518a254625ec0c9268ad8aea7ceb`（2026-12-24，`fix(gateway): wait for committed run status in AgentRuns.wait() (#9715)`）
- 后端版本声明：`backend/pyproject.toml` 为 `2.3.0-dev`，`requires-python >= 3.12`；harness 子包 `deerflow-harness` 同为 `2.3.0-dev`
- 对比基线：`deepagents==0.7.37`（只用于第 30 章对比，不是本工程运行依赖）

**三条容易讲错的事实**：

1. DeerFlow 真实实现是 LangGraph 之上的 Harness + FastAPI Gateway，**不是**自研图引擎。`mini_deerflow` 自实现极简 `StateGraph` 只是离线教学手段。
2. Harness 与 App 是**单向依赖**：`backend/app` 装配并调用 `deerflow`（harness），harness 不反向 import app。
3. MCP / 沙箱 / 子代理各有**独立运行时边界**：MCP 是 JSON-RPC 协议适配与会话池，沙箱是租借资源 + 路径/命令边界，子代理是受限执行器 + 预算 + 结果契约，不是 agent 节点里的普通函数。

## 目录结构

```text
mini_deerflow/   纯 Python 教学内核（19 个业务模块 + __init__.py）：messages / graph / models / tools / sandbox / skills / mcp / context / subagents / runtime / approvals / security / memory 等
demos/           32 个 demo + run_all.py 与 _common.py
snapshots/       32 份确定性输出快照（demo_01..demo_30 等）
tests/           13 个 unittest 测试文件（123 个用例）
```

## 快速开始

环境：Python >= 3.12（实测 3.13.16），只用标准库。

```powershell
python demos\run_all.py --check               # 32/32 demo 快照一致（实测约 14 秒）
python -m unittest discover -s tests -q       # 123 个用例 OK
python demos\demo_01_architecture_boundary.py # 单独运行某个 demo（默认与快照比对）
```

## 已知边界

- `mini_deerflow` 是教学内核，不是生产替代品：没有真实 LLM 供应商、数据库、容器隔离、多租户鉴权、asyncio 调度与分布式事件总线；对应真实能力在讲义每章「真实 ↔ mini ↔ 差异」表逐项标注。
- `ScriptedChatModel` 按脚本顺序返回，确保 32 个 demo 无需 API Key、无需网络、完全确定性。
- 快照校验严格逐字节；修改内核或 demo 输出后必须确认变更合理再刷新快照（`python demos\run_all.py --update`）。
- 本教程对真实源码的引用锁定上述 commit；不能假定其他 commit 行号相同或 API 未变。