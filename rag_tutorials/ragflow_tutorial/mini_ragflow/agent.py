# -*- coding: utf-8 -*-
"""mini_ragflow.agent —— Agentic RAG 循环、工具注册表与 scope 校验。

真实侧 Agentic RAG 在 `internal/agent`（工具循环、规划、证据累积、迭代上限），
工具/MCP 在 `internal/mcp`；mini 复刻「规划→工具调用→证据记录→停止」闭环与
scope 越权、未知工具、缺参三类错误。
"""
from dataclasses import dataclass, field
from typing import Any, Callable, Optional, Sequence

from .errors import NotFoundError, PermissionDeniedError, ValidationError


@dataclass
class ToolSpec:
    """工具注册项：函数、描述、所需 scope、必需参数。"""

    name: str
    description: str
    fn: Callable[[dict[str, Any]], Any]
    scopes: tuple[str, ...] = ()
    required: tuple[str, ...] = ()


class ToolRegistry:
    """工具注册表：参数校验、scope 鉴权、分发调用。"""

    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(
        self,
        name: str,
        fn: Callable[[dict[str, Any]], Any],
        description: str = "",
        scopes: Sequence[str] = (),
        required: Sequence[str] = (),
    ) -> None:
        self._tools[name] = ToolSpec(
            name=name,
            description=description,
            fn=fn,
            scopes=tuple(scopes),
            required=tuple(required),
        )

    def call(self, name: str, args: dict[str, Any], scopes: Sequence[str] = ()) -> Any:
        spec = self._tools.get(name)
        if spec is None:
            raise NotFoundError(f"unknown tool: {name}")
        for need in spec.scopes:
            if need not in scopes:
                raise PermissionDeniedError(f"tool {name} requires scope {need}")
        for key in spec.required:
            if key not in args:
                raise ValidationError(f"tool {name} missing arg: {key}")
        return spec.fn(args)

    def names(self) -> list[str]:
        return sorted(self._tools)


@dataclass
class AgentResult:
    """Agentic RAG 运行结果。"""

    answer: str
    citations: list[dict[str, Any]] = field(default_factory=list)
    steps: list[dict[str, Any]] = field(default_factory=list)
    iterations: int = 0
    used_tools: list[str] = field(default_factory=list)
    evidence: list[dict[str, Any]] = field(default_factory=list)


class AgenticRAG:
    """带工具循环的 Agentic RAG：按计划逐步调用检索/阅读工具，累积证据后作答。"""

    def __init__(
        self,
        db: Any,
        engine: Any,
        model: Any,
        kb_ids: list[str],
        max_iterations: int = 4,
    ) -> None:
        self.db = db
        self.engine = engine
        self.model = model
        self.kb_ids = list(kb_ids)
        self.max_iterations = max_iterations
        self.registry = ToolRegistry()
        self._register_tools()

    def _register_tools(self) -> None:
        reg = self.registry
        reg.register("search_chunks", self._search, "向量+关键词召回", scopes=("search",), required=("query",))
        reg.register("grep_chunks", self._grep, "全文关键词过滤", scopes=("search",), required=("pattern",))
        reg.register("list_chunks", self._list, "列出知识库分块", scopes=("read",))
        reg.register("navigate_tree", self._navigate, "沿层级树导航", scopes=("read",))
        reg.register("think", self._think, "记录思考", scopes=("read",))
        reg.register("todo_write", self._todo, "写入待办", scopes=("read",))

    # ── 工具实现 ──────────────────────────────────────────────────────

    def _search(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        hits = self.engine.search(args["query"], self.kb_ids, top_k=5)
        return [
            {"chunk_id": c.id, "doc_name": c.doc_name, "content": c.content, "score": s}
            for c, s in hits
        ]

    def _grep(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        pattern = args["pattern"]
        chunks = self.db.list_chunks(kb_id=None, tenant_id=None)
        matched = [c for c in chunks if pattern in c.content]
        return [{"chunk_id": c.id, "content": c.content} for c in matched]

    def _list(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        chunks = self.db.list_chunks()
        return [{"chunk_id": c.id, "content": c.content} for c in chunks]

    def _navigate(self, args: dict[str, Any]) -> list[dict[str, Any]]:
        return [{"node": args.get("node", ""), "sources": []}]

    def _think(self, args: dict[str, Any]) -> dict[str, Any]:
        return {"thought": args.get("thought", "")}

    def _todo(self, args: dict[str, Any]) -> dict[str, Any]:
        return {"todos": args.get("todos", [])}

    # ── 主循环 ──────────────────────────────────────────────────────

    def _load_plan(self, plan: Optional[list[dict[str, Any]]]) -> list[dict[str, Any]]:
        if plan is not None:
            return list(plan)
        model_plan = getattr(self.model, "plan", None)
        if model_plan is not None:
            return list(model_plan)
        return [{"tool": "think", "args": {"thought": "无计划工具调用"}, "stop": True}]

    def run(
        self,
        question: str,
        scopes: Sequence[str] = ("search", "read"),
        plan: Optional[list[dict[str, Any]]] = None,
    ) -> AgentResult:
        steps: list[dict[str, Any]] = []
        evidence: list[dict[str, Any]] = []
        used_tools: list[str] = []
        citations: list[dict[str, Any]] = []
        remaining = self._load_plan(plan)
        scopes_tuple = tuple(scopes)
        stopped = False

        for iteration in range(1, self.max_iterations + 1):
            if not remaining:
                steps.append({"step": iteration, "tool": "stop", "reason": "plan exhausted"})
                stopped = True
                break
            step_plan = remaining.pop(0)
            tool = step_plan["tool"]
            args = step_plan.get("args", {})
            result = self.registry.call(tool, args, scopes=scopes_tuple)
            result_size = len(result) if isinstance(result, (list, dict)) else 1
            steps.append({"step": iteration, "tool": tool, "args": args, "result_size": result_size})
            used_tools.append(tool)
            evidence.append({"tool": tool, "result": result})
            if isinstance(result, list):
                for item in result:
                    if "chunk_id" in item:
                        citations.append(item)
            if step_plan.get("stop"):
                stopped = True
                break
        else:
            steps.append({"step": self.max_iterations + 1, "tool": "stop", "reason": "max_iterations"})

        if hasattr(self.model, "chat"):
            answer = self.model.chat([{"role": "user", "content": question}])
        else:
            answer = "；".join(e["tool"] for e in evidence) or question
        if not stopped and not remaining:
            answer = str(answer)

        return AgentResult(
            answer=str(answer),
            citations=citations,
            steps=steps,
            iterations=len(steps),
            used_tools=sorted(set(used_tools)),
            evidence=evidence,
        )
