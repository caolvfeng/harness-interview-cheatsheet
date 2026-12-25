# DeepAgents 工程化教学工程（基于真实 deepagents 0.7.37 源码 · Harness 组成版）

面向 Agent 算法工程师 / Agent 产品经理求职与能力成长的机制级教程：双轨实现——纯 Python 教学内核 `mini_deepagents` 逐段复刻 DeepAgents 的 Harness 组成，真实 `deepagents==0.7.37` 离线示例验证框架实际行为。全部 16 个 demo、1 个综合案例、17 份快照和 63 项 pytest 均可离线运行，无需 API Key。

配套讲义：`DeepAgents_工程化教程_基于真实deepagents源码.docx`（第零篇 4 节前置课 + 6 篇 30 章 + 附录 A–E，每章五段式，源码通过 include 指令从工程真实文件与真实 deepagents 源码读取并逐段讲解）。

## 三条容易讲错的真实事实

1. DeepAgents 不自研 Agent Loop：`create_deep_agent` 组装中间件栈后调用 LangChain `create_agent`，底层由 LangGraph 执行。
2. 0.7.37 默认没有 `write_todos`：主栈未挂 `TodoListMiddleware`，只有 `openai_codex` 等 harness profile 或调用方自定义中间件才加入。
3. MCP 不在 `libs/deepagents` SDK 核心：CLI/deploy 在 `libs/code` 侧注册 MCP 服务器，SDK 侧通过 LangChain 工具接入。

## 覆盖的 Harness 组成

装配与主循环、模型接入与离线脚本模型、消息与状态、State/Filesystem/Composite 后端、权限与中断、摘要压缩与历史落盘、工具输出卸载、任务规划与计划闸门、隔离子代理与 fork、技能渐进披露、AGENTS.md 记忆注入、Rubric 自评修订、自定义中间件与 state_schema 扩展、HITL 审批恢复、工具系统与排除、MCP stdio 客户端与工具适配。

## 环境要求

- Python 3.13（工程使用 `.venv`，解释器路径 `.venv\Scripts\python.exe`）
- 依赖见 `requirements.txt`：deepagents==0.7.37、langchain==1.7.1、langgraph==1.3.5、pytest==9.2.0、python-docx
- Windows PowerShell / macOS / Linux 均可；Windows 下多条命令用分号连接，不要用 `&&`

## 快速开始

```powershell
Set-Location 'D:\日常办公\harness-tutorial\deepagents_tutorial'
& '.\.venv\Scripts\python.exe' -m pytest tests -q
& '.\.venv\Scripts\python.exe' demos\run_all.py --check
& '.\.venv\Scripts\python.exe' demos\demo_01_assembly_trace.py
& '.\.venv\Scripts\python.exe' word\build_word.py
```

如缺少虚拟环境，可用 `python -m venv .venv` 后执行 `& '.\.venv\Scripts\python.exe' -m pip install -r requirements.txt`（或按本机环境调整）。

## 讲义结构

- 第零篇 前置课一至四：环境与目录、Python 最小语法、LLM 工具调用与 Loop 直觉、Harness 组成与源码地图
- 第一篇 第 1–4 章：DeepAgents 定位与组成地图、create_deep_agent 总装、模型接入与脚本模型、主循环与 LangChain create_agent
- 第二篇 第 5–10 章：消息与状态、StateBackend、FilesystemBackend 与 CompositeBackend、权限、摘要压缩、工具输出卸载
- 第三篇 第 11–15 章：规划边界、TodoListMiddleware 与计划闸门、隔离子代理、fork 子代理、任务拆解原则
- 第四篇 第 16–20 章：技能发现与渐进披露、多来源治理与安全、Memory 注入、Rubric 自评、自定义中间件
- 第五篇 第 21–25 章：HITL 中断恢复、审批决策设计、工具系统、MCP 架构边界、MCP stdio 桥接实现
- 第六篇 第 26–30 章：demo 总览与验收、capstone 综合案例、mini 与真实实现边界、测试体系、求职面试表达
- 附录 A 术语表、B 报错排查表、C 命令速查、D 16 个 demo 全解、E 面试 50 题

## 目录结构

```text
mini_deepagents/   纯 Python 教学内核（13 个模块）
  types.py / backend.py / permissions.py / tools.py / middleware.py / loop.py
  summarization.py / planning.py / subagents.py / skills.py / memory.py / rubric.py / mcp.py
demos/             16 个真实框架 demo + capstone_long_task.py + run_all.py
examples/          mcp_mock_server.py 与三个最小示例
tests/             5 个测试文件，共 63 项 pytest
outputs/expected/  17 份归一化预期输出快照
word/              9 个讲义 Markdown 内容文件与 python-docx 构建脚本 build_word.py
```

## 17 个脚本与对应章节

| 脚本 | 演示内容 | 讲义章节 |
| demo_01_assembly_trace.py | 默认绑定工具与中间件钩子顺序 | 第 1、2、4 章 |
| demo_02_state_files.py | StateBackend 虚拟文件与 `result["files"]` | 第 6 章 |
| demo_03_filesystem_backend.py | 磁盘后端 CRUD/glob/grep/edit/delete | 第 7 章 |
| demo_04_composite_routing.py | CompositeBackend 最长前缀路由 | 第 7 章 |
| demo_05_permissions.py | 权限规则拒绝敏感写入、放行普通写入 | 第 8 章 |
| demo_06_summarization_offload.py | 摘要压缩触发与会话历史落盘 | 第 9 章 |
| demo_07_tool_output_slimming.py | 大工具输出卸载为 artifact 与头尾预览 | 第 10 章 |
| demo_08_planning_todo.py | 挂载 TodoListMiddleware 与 mini 计划闸门 | 第 11、12 章 |
| demo_09_subagent_isolated.py | 隔离子代理上下文边界 | 第 13 章 |
| demo_10_subagent_fork.py | fork 子代理继承父上下文与 beta 警告 | 第 14 章 |
| demo_11_rubric_revision.py | Rubric 两轮评估与修订 | 第 19 章 |
| demo_12_skills_disclosure.py | 技能覆盖、目录披露与 pinned 全文 | 第 16、17 章 |
| demo_13_memory_inject.py | 多 AGENTS.md 注入与 HTML 注释剥离 | 第 18 章 |
| demo_14_custom_middleware.py | 自定义状态、模型包装与工具拦截 | 第 20 章 |
| demo_15_hitl_resume.py | HITL 中断、批准与拒绝恢复 | 第 21、22 章 |
| demo_16_mcp_tools.py | MCP stdio 客户端、StructuredTool 适配与真实接入 | 第 23–25 章 |
| capstone_long_task.py | mini 轨端到端长任务综合案例 | 第 15、27 章 |

## 测试覆盖（实测 63 项）

| 文件 | 关注点 |
| tests/test_mini_core.py | 路径规范化、三类后端、权限首条命中、工具注册与文件工具 |
| tests/test_mini_loop.py | 状态更新、钩子顺序、工具排除、多工具调用、异常、权限、中断恢复、自定义中间件 |
| tests/test_mini_features.py | 摘要与卸载、规划闸门、子代理隔离/fork、技能加载、记忆注入、Rubric |
| tests/test_mcp.py | 真实 mock MCP 子进程握手、列表、调用、错误与工具适配 |
| tests/test_demos.py | 17 份快照清单、关键标记与 `run_all.py --check` 全量比对 |

最新验收：

- `pytest tests -q`：63 passed
- `demos/run_all.py --check`：17 份快照全部通过，其中 session id、临时路径、十六进制地址、文件修改时间已归一化
- `word/build_word.py`：已生成 `DeepAgents_工程化教程_基于真实deepagents源码.docx`

## 讲义重生成

讲义内容在 `word/content/`（按文件名排序：`00_intro.md`、`00a_p0.md`、`01_p1.md` 至 `06_p6.md`、`07_appendix.md`），源码引用使用 `{{include:路径}}`、`{{include:路径#Lx-Ly}}` 或 `{{include:real:graph.py#Lx-Ly}}`（后者读取本机真实 deepagents 源码目录，路径在 `word/build_word.py` 的 `REAL_SRC` 中配置）。修改后执行：

```powershell
& '.\.venv\Scripts\python.exe' word\build_word.py
```

若目标 docx 被 Word 占用，构建脚本会抛出权限错误，请先关闭文档后重新生成。

## 说明

本工程为教学实现，mini 版与真实 DeepAgents 的一致点与差异见讲义第 28 章边界表：mini 版未实现流式事件、异步并发、持久化 checkpointer、多模态、完整 MCP 资源与提示能力、LangSmith 可观测和真实模型重试降级。真实 deepagents 源码不包含在压缩包内，`word/build_word.py` 中 `REAL_SRC` 指向本机源码参考目录，如需在其他机器重建包含真实源码片段的 Word，请同步修改该路径。