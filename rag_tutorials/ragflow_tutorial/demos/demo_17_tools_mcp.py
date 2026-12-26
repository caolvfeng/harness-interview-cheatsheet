# -*- coding: utf-8 -*-
"""第 17 章 工具与 MCP：演示 ToolRegistry 的 register / names / call 三条主路径——
正常调用、未知工具 NotFoundError（unknown tool: x）、scope 不足 PermissionDeniedError
（tool x requires scope ...）、缺参 ValidationError（tool x missing arg: ...）；
并逐个调用 AgenticRAG 内置的六个工具（search_chunks / grep_chunks / list_chunks /
navigate_tree / think / todo_write）并查看 result_size。

真实锚点：internal/mcp/tools.json（commit 229eb4dc，工具清单声明）与
internal/agent/component/agent_mcp.go（MCP 工具接入组件）；mini 未建模 MCP 协议帧，
ToolRegistry 对应工具注册与鉴权分发这一层。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S

from mini_ragflow import AgenticRAG, RagFlowError, ScriptedModel, ToolRegistry


def _capture(fn) -> dict:
    """执行一个调用并捕获异常类别与文案。"""
    try:
        fn()
        return {"raised": None}
    except RagFlowError as exc:
        return {"raised": type(exc).__name__, "message": str(exc)}


def main() -> None:
    fx = S.build_fixture()

    print(S.section("自建注册表：正常调用与三类错误"))
    reg = ToolRegistry()
    reg.register("echo", lambda a: {"echo": a["text"]}, description="回显文本",
                 scopes=("read",), required=("text",))
    reg.register("secret_read", lambda a: {"secret": "仅管理员可见"}, description="受限读取",
                 scopes=("admin",))
    print(S.kv("registered_names", reg.names()))
    print(S.kv("normal_call", reg.call("echo", {"text": "hello"}, scopes=("read",))))
    print(S.kv("unknown_tool", _capture(lambda: reg.call("x", {}, scopes=("read",)))))
    print(S.kv("scope_denied", _capture(lambda: reg.call("secret_read", {}, scopes=("read",)))))
    print(S.kv("missing_arg", _capture(lambda: reg.call("echo", {}, scopes=("read",)))))

    print(S.section("内置六工具逐个调用（search / read scope 齐全）"))
    agent = AgenticRAG(fx.db, fx.engine, ScriptedModel(), kb_ids=[fx.kb.id])
    builtin = [
        ("search_chunks", {"query": "线束 铜价"}),
        ("grep_chunks", {"pattern": "成本"}),
        ("list_chunks", {}),
        ("navigate_tree", {"node": "root"}),
        ("think", {"thought": "汇总已定位的依据"}),
        ("todo_write", {"todos": ["复核报价条款"]}),
    ]
    records = []
    for name, args in builtin:
        result = agent.registry.call(name, args, scopes=("search", "read"))
        result_size = len(result) if isinstance(result, (list, dict)) else 1
        records.append({"tool": name, "result_size": result_size})
    print(S.kv("builtin_names", agent.registry.names()))
    print(S.kv("builtin_calls", records))

    print(S.section("内置工具 scope 边界：search_chunks 缺 search scope 被拒"))
    print(S.kv("search_scope_denied",
               _capture(lambda: agent.registry.call("search_chunks", {"query": "线束"}, scopes=("read",)))))


if __name__ == "__main__":
    main()
