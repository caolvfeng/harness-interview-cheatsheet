# -*- coding: utf-8 -*-
"""第 12 章 ReAct Agent 模式 —— Thought/Action/Observation 循环，五段确定性演示：
① 默认单步收口；② 脚本化 plan 多步；③ max_steps 触步数上限；④ repeat_last 触无新证据
收口；⑤ reject_tool 工具失败进观察后继续收口。

真实锚点：
- Agent 问答编排：``internal/application/service/session_agent_qa.go#L46-L110``；
- Agent 常量与步数：``internal/agent/const.go#L25-L44``；
- 工具循环：``internal/agent/tool_loop.go#L30-L50``；
- 网页搜索工具：``internal/agent/tools/web_search.go#L17-L20``。
mini 模块：mini_weknora/agent.py（ScriptedBrain / ReActAgent / AgentRun）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import ReActAgent, ScriptedBrain, Tool, ToolRegistry


def _registry(fx) -> ToolRegistry:
    def kb_search(query: str) -> str:
        hits = fx.index.search_keyword(query, top_k=2)
        return "；".join(h["text"].splitlines()[0] for h in hits)

    def web_search(query: str) -> str:
        return f"[web] 联网检索「{query}」的占位结果（mini 不接真实搜索）"

    tools = ToolRegistry()
    tools.register(Tool("kb_search", "检索知识库",
                        {"properties": {"query": {"type": "string"}}, "required": ["query"]},
                        kb_search))
    tools.register(Tool("web_search", "联网搜索",
                        {"properties": {"query": {"type": "string"}}, "required": ["query"]},
                        web_search))
    return tools


def _brief(run) -> dict:
    return {
        "status": run.status,
        "used_tools": run.used_tools,
        "answer": run.answer,
        "steps": [
            {"thought": st.thought, "action": st.action, "observation": st.observation}
            for st in run.steps
        ],
    }


def main() -> None:
    fx = S.build_fixture()
    tools = _registry(fx)

    print(S.section("12.1 默认脑：一轮 kb_search 后收口（completed）"))
    run_default = ReActAgent(tools, max_steps=8).run("在知识库查询审批权限")
    print(S.kv("result", _brief(run_default)))

    print(S.section("12.2 脚本化 plan：kb_search → web_search 多步后收口"))
    brain_plan = ScriptedBrain(plan=["kb_search", "web_search"])
    run_plan = ReActAgent(tools, brain=brain_plan, max_steps=8).run("审批权限和联网标准")
    print(S.kv("result", _brief(run_plan)))

    print(S.section("12.3 max_steps=1：未收口即触步数上限（max_steps）"))
    bounded = ReActAgent(tools, brain=ScriptedBrain(), max_steps=1)
    run_bounded = bounded.run("在知识库查询报销时限")
    print(S.kv("result", _brief(run_bounded)))

    print(S.section("12.4 repeat_last：重复末动作观察无变化，触 no_new_evidence"))
    brain_repeat = ScriptedBrain(plan=["kb_search"], repeat_last=2)
    run_repeat = ReActAgent(tools, brain=brain_repeat, stop_on_no_new_evidence=True).run(
        "在知识库查询供应商准入")
    print(S.kv("result", _brief(run_repeat)))

    print(S.section("12.5 reject_tool：首轮打被拒工具，错误进观察后继续收口"))
    brain_reject = ScriptedBrain(reject_tool="ghost_tool")
    run_reject = ReActAgent(tools, brain=brain_reject, max_steps=4).run("在知识库查询审批权限")
    print(S.kv("result", _brief(run_reject)))

    print(S.section("12.6 五态口径"))
    print(S.kv("statuses", ["completed", "max_steps", "no_new_evidence", "pending_approval", "failed"]))


if __name__ == "__main__":
    main()
