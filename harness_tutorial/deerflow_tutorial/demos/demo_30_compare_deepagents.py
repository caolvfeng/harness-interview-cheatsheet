"""demo_30 DeerFlow vs DeepAgents：同题能力映射、评分矩阵与选型 verdict。

要点：
- 复用 mini_deerflow.compare.compare_harnesses() 的事实基线与对比行。
- 六个维度（平台服务、沙箱隔离、子代理运行时、MCP 托管、嵌入轻量性、学习曲线）各打 1-5 分并给理由。
- 输出不同场景下的选择结论 verdict。
"""
from __future__ import annotations

from _common import stage, finish

from mini_deerflow import compare_harnesses


def main() -> None:
    stage("取事实基线与对比行")
    comparison = compare_harnesses()
    baseline = {
        "deerflow": comparison["deerflow_baseline"],
        "deepagents": comparison["deepagents_baseline"],
    }
    rows = comparison["rows"]

    stage("六维评分矩阵（1-5 分，附理由）")
    scores = {
        "平台服务": {
            "deerflow": 5,
            "deepagents": 2,
            "reason": "DeerFlow 内置 Gateway、SSE、渠道、调度与审批；DeepAgents 是库，运行面由宿主应用提供。",
        },
        "沙箱隔离": {
            "deerflow": 5,
            "deepagents": 3,
            "reason": "DeerFlow 有 SandboxProvider 抽象、租约与 /mnt/user-data 路径契约；DeepAgents 偏虚拟文件系统，命令执行依赖后端。",
        },
        "子代理运行时": {
            "deerflow": 4,
            "deepagents": 4,
            "reason": "两者都支持隔离子代理与上下文继承；DeerFlow 偏后台编排与持久化，DeepAgents 偏 SDK 级组合。",
        },
        "MCP 托管": {
            "deerflow": 5,
            "deepagents": 2,
            "reason": "DeerFlow 有会话池、OAuth、工具路由与长任务；DeepAgents 核心不内置 MCP，需调用方经 LangChain 工具接入。",
        },
        "嵌入轻量性": {
            "deerflow": 2,
            "deepagents": 5,
            "reason": "DeepAgents 模块少、依赖轻，易嵌入已有服务；DeerFlow 子系统多，作为库嵌入成本高。",
        },
        "学习曲线": {
            "deerflow": 2,
            "deepagents": 4,
            "reason": "DeepAgents 概念集中，易先吃透 Harness 原语；DeerFlow 需要按链路读 approvals/authz/channels 等子系统。",
        },
    }

    choose_deerflow_when = comparison["choose_deerflow_when"]
    choose_deepagents_when = comparison["choose_deepagents_when"]
    verdict = (
        "要开箱即用的多租户服务面、隔离沙箱与多 MCP 托管选 DeerFlow；"
        "已有服务端、追求最小依赖与可裁剪中间件栈选 DeepAgents。"
        "求职叙事上可组合成一条作品线：先用 DeepAgents 讲内核与上下文工程，再用 DeerFlow 讲平台工程深度。"
    )

    finish(
        "demo_30_compare_deepagents",
        {
            "baseline": baseline,
            "rows": rows,
            "scores": scores,
            "choose_deerflow_when": choose_deerflow_when,
            "choose_deepagents_when": choose_deepagents_when,
            "verdict": verdict,
        },
    )


if __name__ == "__main__":
    main()
