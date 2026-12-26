# -*- coding: utf-8 -*-
r"""demo_17_react_toolnode.py —— 第 17 章 ReAct 与 ToolNode：脚本化模型一轮工具调用 + 工具节点/条件分支对照。

同一份图结构（agent → tools_condition → tools → agent）分别用 mini_langgraph 与真实
langgraph 编译运行，对比消息角色序列；并单独验证 ToolNode 的正常调用、未知工具、工具异常
回灌，以及 handle_tool_errors=False 的抛错路径。
运行：.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_17
"""
import warnings
warnings.filterwarnings("ignore")
from _support import COST_CORPUS, ScriptedModel, dumps, kv, msg_dicts, real_available, real_ns, section


def calc_harness_delta(cu_pct: float) -> str:
    """铜价涨幅折算线束单价区间：铜价每涨 10%，低压线束涨 4%–6%。"""
    lo, hi = round(cu_pct * 0.4, 2), round(cu_pct * 0.6, 2)
    return f"铜价涨 {cu_pct:.1f}% → 线束单价涨 {lo:.1f}%–{hi:.1f}%"


def lookup_bom(category: str) -> str:
    """按类别在成本语料中检索一条 BOM / 报价条目。"""
    hits = [d for d in COST_CORPUS if d["cat"] == category]
    return hits[0]["text"] if hits else "未找到该类别的条目"


def broken_quote(price: str) -> str:
    """模拟外部报价接口：每次调用都抛错（演示错误回灌到 ToolMessage）。"""
    raise RuntimeError("外部报价接口超时（模拟）")


def _real_model(replies):
    """真实侧模型：RunnableLambda 包装脚本化模型，兼容 create_react_agent 静态模型路径。"""
    from langchain_core.runnables import RunnableLambda
    inner = ScriptedModel(replies)
    rl = RunnableLambda(lambda msgs: inner.invoke(msgs))
    rl.bind_tools = lambda tools: rl
    return rl


def _replies(m):
    return [m.AIMessage(content="", tool_calls=[
        {"name": "calc_harness_delta", "args": {"cu_pct": 10.0}, "id": "call-1"}]),
        m.AIMessage(content="结论：铜价涨 10% 时，线束单价上涨 4%–6%，按季度联动调价。")]


def _roles(msgs):
    return [(x["role"], x["content"]) for x in msgs]


def main() -> None:
    import mini_langgraph as mini
    from mini_langgraph import messages as mm

    section("1. 工具定义与 OpenAI 风格 schema")
    tools = [mini.tool(calc_harness_delta), mini.tool(lookup_bom), mini.tool(broken_quote)]
    for t in tools:
        sch = mini.tool_to_openai_schema(t)
        kv("tool", sch["function"]["name"])
        kv("params", dumps(sch["function"]["parameters"]))

    section("2. create_react_agent：工具调用 → 工具回灌 → 结论")
    agent = mini.create_react_agent(ScriptedModel(_replies(mm)), tools)
    out = agent.invoke({"messages": [mm.HumanMessage(content="铜价涨 10%，线束成本影响多少？")]})
    mini_msgs = msg_dicts(out["messages"])
    kv("mini", _roles(mini_msgs))
    if real_available():
        mod = real_ns()
        try:
            from langchain_core import messages as rm
            from langchain_core.tools import tool as real_tool
            real_tools = [real_tool(calc_harness_delta), real_tool(lookup_bom), real_tool(broken_quote)]
            real_agent = mod.create_react_agent(_real_model(_replies(rm)), real_tools)
            real_out = real_agent.invoke({"messages": [rm.HumanMessage(content="铜价涨 10%，线束成本影响多少？")]})
            real_msgs = msg_dicts(real_out["messages"])
            kv("real", _roles(real_msgs))
            kv("same", _roles(mini_msgs) == _roles(real_msgs))
        except Exception as exc:  # noqa: BLE001
            kv("real", f"{type(exc).__name__}: {str(exc).splitlines()[0][:120]}")

    section("3. ToolNode 单独调用：正常 / 未知工具 / 工具异常")
    node = mini.ToolNode(tools)
    state_ok = {"messages": [mm.AIMessage(content="", tool_calls=[
        {"name": "lookup_bom", "args": {"category": "线束"}, "id": "call-2"}])]}
    kv("mini normal", [m.content for m in node.invoke(state_ok)["messages"]])
    state_missing = {"messages": [mm.AIMessage(content="", tool_calls=[
        {"name": "missing_tool", "args": {}, "id": "call-3"}])]}
    kv("mini missing", [m.content for m in node.invoke(state_missing)["messages"]])
    state_broken = {"messages": [mm.AIMessage(content="", tool_calls=[
        {"name": "broken_quote", "args": {"price": "12.5"}, "id": "call-4"}])]}
    kv("mini broken", [m.content for m in node.invoke(state_broken)["messages"]])

    section("4. tools_condition 分支与 handle_tool_errors=False 抛错")
    ai_call = mm.AIMessage(content="", tool_calls=[
        {"name": "lookup_bom", "args": {"category": "BOM"}, "id": "call-5"}])
    ai_plain = mm.AIMessage(content="直接回答，不需要工具")
    kv("mini condition tool_calls", mini.tools_condition({"messages": [ai_call]}))
    kv("mini condition plain", mini.tools_condition({"messages": [ai_plain]}))
    strict = mini.ToolNode(tools, handle_tool_errors=False)
    try:
        strict.invoke(state_missing)
        kv("mini strict", "未抛错")
    except Exception as exc:  # noqa: BLE001
        kv("mini strict", f"{type(exc).__name__}: {str(exc).splitlines()[0][:120]}")

    section("5. 真实侧对照（ToolNode 单独调用需要 config）")
    if real_available():
        mod = real_ns()
        from langchain_core import messages as real_messages
        from langchain_core.tools import tool as real_tool
        try:
            real_node = mod.ToolNode([real_tool(calc_harness_delta), real_tool(lookup_bom), real_tool(broken_quote)])
            real_node.invoke({"messages": [real_messages.AIMessage(content="", tool_calls=[
                {"name": "lookup_bom", "args": {"category": "线束"}, "id": "call-6"}])]})
            kv("real toolnode", "invoke 成功")
        except Exception as exc:  # noqa: BLE001
            kv("real toolnode", f"{type(exc).__name__}: {str(exc).splitlines()[0][:120]}")
        kv("real condition tool_calls", mod.tools_condition({"messages": [ai_call]}))
        kv("real condition plain", mod.tools_condition({"messages": [ai_plain]}))


if __name__ == "__main__":
    main()
