"""8. 上下文工程：token 预算、摘要压缩与工具输出裁剪。

构造 system + 多轮 human / ai(tool_calls) / tool 的长消息，用小预算 ContextBudget 触发
压缩；展示 CompactionReport、保留区不拆散 tool_call/result 对、摘要文本内容，
再用 truncate_tool_output 裁剪一段长工具输出。
"""
from __future__ import annotations

from _common import finish, stage

from mini_deerflow import (
    AIMessage,
    ContextBudget,
    ContextCompactor,
    HumanMessage,
    SystemMessage,
    ToolCall,
    ToolMessage,
    truncate_tool_output,
)
from mini_deerflow.messages import total_tokens


def main() -> None:
    messages = [
        SystemMessage(content="你是成本分析助手，所有结论必须给出数据来源与口径。", id="sys"),
        HumanMessage(
            content="请汇总第一季度线束成本构成，区分主材、加工费与物流费用，并给出同比变化与波动原因。",
            id="h1",
        ),
        AIMessage(
            id="a1",
            tool_calls=[ToolCall(id="call-1", name="calculator", args={"a": 1, "b": 2, "op": "add"})],
            content="先核算主材与加工费两项合计。",
        ),
        ToolMessage(
            content="主材成本 1280 元，加工费 460 元，物流费 120 元；同比主材下降 6.2%，加工费上升 3.1%，物流基本持平。",
            tool_call_id="call-1",
            id="t1",
        ),
        HumanMessage(
            content="再补充第二季度的对比口径，并说明线束供应商报价波动对单车毛利的影响幅度与假设前提。",
            id="h2",
        ),
        AIMessage(
            id="a2",
            tool_calls=[ToolCall(id="call-2", name="calculator", args={"a": 3, "b": 4, "op": "mul"})],
            content="继续核算第二季度主材与加工费。",
        ),
        ToolMessage(
            content="第二季度主材 1310 元，加工费 475 元，物流费 118 元；供应商报价上行约 2.4%，对单车毛利形成小幅挤压。",
            tool_call_id="call-2",
            id="t2",
        ),
        HumanMessage(
            content="最后整理成一页结论，明确标注哪些数据已核验、哪些仍待供应商书面确认。",
            id="h3",
        ),
    ]

    budget = ContextBudget(
        max_tokens=240,
        keep_last=3,
        summary_max_chars=180,
        tool_output_max_chars=160,
    )
    compactor = ContextCompactor(budget)
    new_messages, report = compactor.compact(messages)

    summary_text = next(
        (
            m.content
            for m in new_messages
            if isinstance(m, SystemMessage) and m.metadata.get("kind") == "compaction_summary"
        ),
        "",
    )
    kept_roles = [
        m.role
        for m in new_messages
        if not (isinstance(m, SystemMessage) and m.metadata.get("kind") == "compaction_summary")
    ]
    summary_contains = {kw: (kw in summary_text) for kw in ["历史对话摘要", "工具", "assistant"]}

    long_output = "原始工具输出，包含大量明细行。" * 20
    clipped, truncated_info = truncate_tool_output(long_output, 160)

    finish(
        "demo_08_context_compaction",
        {
            "report": report.to_dict(),
            "kept_roles": kept_roles,
            "summary_contains": summary_contains,
            "truncated_info": truncated_info,
            "after_tokens": total_tokens(new_messages),
        },
    )


if __name__ == "__main__":
    main()
