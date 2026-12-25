# DeepAgents 工程化教程（基于真实 deepagents 0.7.37 源码 · Harness 组成版）

面向 Agent 算法工程师 / Agent 产品经理求职与能力成长的机制级教程：双轨实现——纯 Python 教学内核 `mini_deepagents` 逐段复刻 DeepAgents 的 Harness 组成，真实 `deepagents==0.7.37` 离线脚本模型示例验证框架实际行为。全部 16 个 demo、1 个综合案例、17 份快照和 63 项 pytest 均可离线运行，无需 API Key。

- 讲义：`DeepAgents_工程化教程_基于真实deepagents源码.md`（第零篇 4 节前置课 + 6 篇 30 章 + 附录 A–E，每章五段式）

## 三条容易讲错的真实事实

1. DeepAgents 不自研 Agent Loop：`create_deep_agent` 组装中间件栈后调用 LangChain `create_agent`，底层由 LangGraph 执行。
2. 0.7.37 默认没有 `write_todos`：主栈未挂 `TodoListMiddleware`，只有 `openai_codex` 等 harness profile 或调用方自定义中间件才加入。
3. MCP 不在 `libs/deepagents` SDK 核心：CLI/deploy 在 `libs/code` 侧注册 MCP 服务器，SDK 侧通过 LangChain 工具接入。

## 目录结构

```text
mini_deepagents/   纯 Python 教学内核（13 个模块）：types / backend / permissions / tools / middleware / loop / summarization / planning / subagents / skills / memory / rubric / mcp
demos/             16 个真实框架 demo + capstone_long_task.py + run_all.py
examples/          mcp_mock_server.py 与三个最小示例
tests/             5 个测试文件 + conftest.py，共 63 项 pytest
outputs/expected/  17 份归一化预期输出快照
requirements.txt   deepagents==0.7.37、langchain==1.7.1、langgraph==1.3.5、pytest==9.2.0
```

## 快速开始

环境：Python 3.13（依赖见 `requirements.txt`；Windows 下多条命令用分号连接，不要用 `&&`）。

```powershell
python -m venv .venv
& '.\.venv\Scripts\python.exe' -m pip install -r requirements.txt
& '.\.venv\Scripts\python.exe' -m pytest tests -q            # 63 passed
& '.\.venv\Scripts\python.exe' demos\run_all.py --check      # 17 份快照全部通过
& '.\.venv\Scripts\python.exe' demos\demo_01_assembly_trace.py
```

## 说明

本工程为教学实现，mini 版与真实 DeepAgents 的一致点与差异见讲义第 28 章边界表：mini 版未实现流式事件、异步并发、持久化 checkpointer、多模态、完整 MCP 资源与提示能力、LangSmith 可观测和真实模型重试降级。真实 deepagents 源码不包含在仓库内。