"""demo 15：HumanInTheLoop 中断审批：write_file 执行前暂停，分别走批准与拒绝恢复。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from deepagents import create_deep_agent
from deepagents.backends import StateBackend
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from demos._support import ScriptedChatModel, final, last_tool_messages, tool_call


def run_case(decision: dict) -> None:
    model = ScriptedChatModel(
        script=[
            tool_call("write_file", {"file_path": "/prod/config.yml", "content": "env: prod\n"}, "call_write"),
            final("审批流程结束。"),
        ]
    )
    agent = create_deep_agent(
        model=model,
        tools=[],
        backend=StateBackend(),
        checkpointer=InMemorySaver(),
        interrupt_on={"write_file": True},
    )
    config = {"configurable": {"thread_id": f"hitl-{decision['type']}"}}
    first = agent.invoke({"messages": [{"role": "user", "content": "写生产配置"}]}, config)
    interrupts = first.get("__interrupt__", [])
    print(f"[{decision['type']}] 是否中断：", bool(interrupts))
    if interrupts:
        request = interrupts[0].value
        print(f"[{decision['type']}] 待审批工具：", [item["name"] for item in request.get("action_requests", [])])
    resumed = agent.invoke(Command(resume={"decisions": [decision]}), config)
    print(f"[{decision['type']}] 恢复后文件：", sorted(resumed.get("files", {})))
    for message in last_tool_messages(resumed):
        print(f"[{decision['type']}] 工具状态：", message.status, str(message.content)[:80])
    print(f"[{decision['type']}] 最终回复：", resumed["messages"][-1].content)


def main() -> None:
    run_case({"type": "approve"})
    run_case({"type": "reject"})


if __name__ == "__main__":
    main()