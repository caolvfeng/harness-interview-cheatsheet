"""DeerFlow 与 DeepAgents 的结构化对比（教学口径）。

DeepAgents 侧事实基线：deepagents==0.7.37（LangGraph/LangChain 中间件栈）。
DeerFlow 侧事实基线：bytedance/deer-flow@8466bb9，backend 2.3.0-dev。
"""
from __future__ import annotations

from typing import Any

COMPARISON_ROWS: list[dict[str, str]] = [
    {
        "dimension": "定位",
        "deerflow": "Super-Agent Harness + 可部署服务：Gateway、沙箱、渠道、调度、控制台一体",
        "deepagents": "Agent Harness 库：提供中间件与后端原语，嵌进调用方应用",
        "implication": "要完整产品/服务选 DeerFlow；要嵌入已有系统选 DeepAgents",
    },
    {
        "dimension": "执行底座",
        "deerflow": "LangGraph（Gateway 内嵌 runtime，兼容 LangGraph SDK 路由）",
        "deepagents": "LangChain create_agent + LangGraph（本身不自研 loop）",
        "implication": "两者都依赖 LangGraph；面试要能说到 StateGraph/checkpoint/ interrupt",
    },
    {
        "dimension": "装配边界",
        "deerflow": "make_lead_agent + assembly descriptor；Harness/App 单向依赖",
        "deepagents": "create_deep_agent 组装默认中间件栈；调用方传入 model/tools/backend",
        "implication": "DeerFlow 的装配面更宽，包含配置、技能、MCP、子代理、审批",
    },
    {
        "dimension": "沙箱与工具执行",
        "deerflow": "SandboxProvider 抽象 + 本地/Docker/AIO + 虚拟路径 /mnt/user-data + 租约",
        "deepagents": "FilesystemBackend/StateBackend 偏虚拟文件系统；命令执行依赖后端或外部沙箱",
        "implication": "生产隔离与路径契约是 DeerFlow 的强项，也是其运维成本",
    },
    {
        "dimension": "子代理",
        "deerflow": "SubagentExecutor 后台委派，execution_id 与 tool_call_id 关联，预算/验收/批量",
        "deepagents": "内置 subagents 中间件，支持隔离子代理与 fork 继承上下文",
        "implication": "DeerFlow 偏运行时编排与持久化；DeepAgents 偏 SDK 级组合",
    },
    {
        "dimension": "MCP",
        "deerflow": "完整的 MCP 生命周期：会话池、OAuth、工具路由、长任务、用户级配置",
        "deepagents": "SDK 核心不内置 MCP；CLI/deploy 或调用方通过 LangChain 工具接入",
        "implication": "需要托管多 MCP 服务器与会话复用时 DeerFlow 更省事",
    },
    {
        "dimension": "服务面与渠道",
        "deerflow": "FastAPI Gateway + SSE + IM 渠道 + 调度任务 + 审计与审批",
        "deepagents": "无内置 Gateway/渠道；运行面由宿主应用提供",
        "implication": "DeerFlow 的复杂度换来开箱即用的服务能力",
    },
    {
        "dimension": "学习曲线与可裁剪性",
        "deerflow": "子系统多（approvals/authz/knowledge/channels…），需要按链路读源码",
        "deepagents": "模块少、概念集中，适合先吃透 Harness 原语",
        "implication": "面试项目：DeepAgents 易讲清，DeerFlow 易体现系统深度",
    },
    {
        "dimension": "适合的求职叙事",
        "deerflow": "端到端平台工程：状态机、流式、沙箱、隔离、HITL、可观测",
        "deepagents": "Agent 内核与中间件设计：上下文工程、后端抽象、子代理隔离",
        "implication": "两者可组合成一条完整作品线：先 DeepAgents 讲内核，再 DeerFlow 讲平台",
    },
]


def compare_harnesses() -> dict[str, Any]:
    return {
        "deerflow_baseline": {
            "repo": "bytedance/deer-flow",
            "commit": "8466bb9ec06b518a254625ec0c9268ad8aea7ceb",
            "backend_version": "2.3.0-dev",
            "python": ">=3.12",
        },
        "deepagents_baseline": {
            "package": "deepagents==0.7.37",
            "runtime": "LangChain create_agent + LangGraph",
        },
        "rows": [dict(row) for row in COMPARISON_ROWS],
        "choose_deerflow_when": [
            "需要开箱即用的线程/运行 API、SSE、渠道与调度",
            "需要在隔离沙箱里跑命令并统一虚拟路径",
            "需要托管多个 MCP server、技能目录与审批流程",
        ],
        "choose_deepagents_when": [
            "已有服务端，只想嵌入一个可组合的 Agent 内核",
            "需要最小依赖和清晰的可裁剪中间件栈",
            "团队更熟悉 LangChain 生态且不需要内置多租户服务面",
        ],
    }