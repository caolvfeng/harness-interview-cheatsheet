# 前言　怎么用这本讲义

## 这本讲义解决什么问题

DeepAgents 是 LangChain 生态里把“文件系统、子智能体、摘要压缩、权限、技能、记忆、审批”等 Agent Harness 能力打成默认中间件栈的一个框架。很多人能照着 README 写出 `create_deep_agent(model=...)`，却说不清三件事：默认栈里到底装了哪些中间件、每个中间件在 LangGraph 的哪个钩子上介入、把某个组成去掉或替换后会发生什么。求职面试里，面试官追问“DeepAgents 的 Loop 是自研的吗”“它默认有 write_todos 吗”“子智能体默认能看到父对话吗”“MCP 在 SDK 里吗”，能答出源码级事实的人并不多。

本讲义采用双轨：一条轨是纯 Python 的 `mini_deepagents`，用不到两千行把 DeepAgents 的关键机制按同样语义复刻出来，便于逐行调试；另一条轨是真实 `deepagents==0.7.37` 的离线 scripted model 示例，逐项打印中间件顺序、绑定工具、状态字段和输出快照。两条轨对照，既能看到机制，也能看到真实框架的工程取舍。

## 五段式章节结构

第 1 至 30 章统一采用五段式，便于自学、复习和面试表达：

| 段落 | 要解决的问题 | 学习产出 |
| 本章目标与前置 | 学完能解释什么、能改什么、先修哪章 | 可验收的学习目标 |
| 术语卡 | 本章出现的英文术语、状态字段、参数名 | 面试可用的精确表述 |
| 真实 DeepAgents 与教学源码逐段讲解 | 真实源码怎么做，mini 版怎么复刻，差异在哪里 | 能指着代码讲机制 |
| 动手验证 | 给出可直接运行的命令、demo 或 pytest 用例 | 可复现的输出证据 |
| 自测题与答案 | 5 道概念题 + 2 道代码阅读题 | 自查是否真的学会 |

## 版本与事实基线

讲义中的真实行为都以本机安装的 `deepagents==0.7.37`、`langchain==1.7.1`、`langgraph==1.3.5` 为准。三处最容易讲错的事实先写在前面：第一，DeepAgents 不自研 Agent Loop，`create_deep_agent` 组装完中间件后调用 LangChain 的 `create_agent`，底层由 LangGraph 驱动；第二，0.7.37 默认不挂 `TodoListMiddleware`，只有 `openai_codex` 等 harness profile 才显式加入，所以默认绑定工具里没有 `write_todos`；第三，MCP 不在 `libs/deepagents` 的 SDK 核心里，CLI 和 deploy 侧在 `libs/code` 里注册 MCP 服务器，SDK 侧通过 LangChain 工具接入。

## 配套工程怎么跑

在 PowerShell 中进入 `D:\日常办公\harness-tutorial\deepagents_tutorial`，使用工程内的 `.venv\Scripts\python.exe`：

```powershell
Set-Location 'D:\日常办公\harness-tutorial\deepagents_tutorial'
& '.\.venv\Scripts\python.exe' -m pytest tests -q
& '.\.venv\Scripts\python.exe' demos\run_all.py --check
& '.\.venv\Scripts\python.exe' demos\demo_01_assembly_trace.py
```

全部 16 个 demo、1 个综合案例与 63 项 pytest 都可以离线运行，不需要 API Key。Word 讲义由 `python word/build_word.py` 从 `word/content/*.md` 组装，代码片段通过 include 指令直接读取工程内真实文件或真实 deepagents 源码，避免文档与代码脱节。

## 建议的学习路线

零基础读者按顺序读第零篇，再按第一篇到第六篇推进；有 Agent 开发经验的读者可直接从第一章开始，遇到不熟的术语回第零篇查。每章读完后至少运行一次对应 demo，并尝试改一处参数观察输出变化；只看不跑，学不到中间件顺序、状态字段和边界条件。求职前重点复盘第 1、3、4、6、11、13、16、21、24、28、30 章，这些章节覆盖了面试最常问的架构取舍。