# -*- coding: utf-8 -*-
"""mini_ragflow.workflow —— Canvas 工作流 DSL 校验与执行。

真实侧 Canvas 在 `internal/agent/canvas`（DSL 编译、组件调度、变量引用、条件分支、trace），
组件在 `internal/agent/component`；mini 复刻 begin/retrieval/llm/condition/end 五类组件、
``{{var}}`` 变量引用与确定性执行轨迹。
"""
import re
from dataclasses import dataclass, field
from typing import Any, Optional

from .errors import WorkflowError

_VAR_RE = re.compile(r"\{\{([a-zA-Z_][a-zA-Z0-9_.]*)\}\}")
_COND_RE = re.compile(r"^\s*([A-Za-z_.]+)\s*(>=|<=|==|>|<)\s*([0-9.]+)\s*$")
_KNOWN_VARS = {"sys.query", "retrieval.chunks", "llm.output"}


@dataclass
class WorkflowRun:
    """工作流运行结果：各组件输出、轨迹与错误。"""

    outputs: dict[str, Any] = field(default_factory=dict)
    trace: list[str] = field(default_factory=list)
    error: Optional[str] = None


def _collect_vars(spec: dict[str, Any]) -> list[str]:
    vars_found: list[str] = []
    for comp in spec.get("components", {}).values():
        config = comp.get("config", {})
        for value in config.values():
            if isinstance(value, str):
                vars_found.extend(m.group(1) for m in _VAR_RE.finditer(value))
    return vars_found


def validate(spec: dict[str, Any]) -> list[str]:
    """校验 DSL：组件类型、起始节点、悬空边、环、未定义变量。"""
    errors: list[str] = []
    components = spec.get("components", {})
    edges = spec.get("edges", [])

    known_types = {"begin", "retrieval", "llm", "condition", "end"}
    for cid, comp in components.items():
        ctype = comp.get("type", "")
        if ctype not in known_types:
            errors.append(f"unknown component: {ctype}")

    has_begin = any(c.get("type") == "begin" for c in components.values())
    if not spec.get("start") and not has_begin:
        errors.append("missing start node")

    for edge in edges:
        src, dst = edge.get("src"), edge.get("dst")
        if dst not in components:
            errors.append(f"dangling edge: {src}->{dst}")

    # 环检测（DFS）
    graph: dict[str, list[str]] = {}
    for edge in edges:
        graph.setdefault(edge.get("src"), []).append(edge.get("dst"))
    state: dict[str, int] = {}

    def dfs(node: str) -> bool:
        state[node] = 1
        for nxt in graph.get(node, []):
            if state.get(nxt) == 1:
                return True
            if state.get(nxt, 0) == 0 and dfs(nxt):
                return True
        state[node] = 2
        return False

    start = spec.get("start") or next((c for c, v in components.items() if v.get("type") == "begin"), None)
    if start and dfs(start):
        errors.append("cycle detected")

    for var in _collect_vars(spec):
        if var in _KNOWN_VARS or var.startswith("var."):
            continue
        errors.append(f"undefined variable: {var}")

    return errors


class CanvasWorkflow:
    """Canvas 工作流执行器：模型负责生成，dialog 负责检索。"""

    def __init__(self, model: Any, dialog: Any = None) -> None:
        self.model = model
        self.dialog = dialog

    def _resolve(self, var: str, query: str, outputs: dict[str, Any]) -> Any:
        if var == "sys.query":
            return query
        if var == "retrieval.chunks":
            return outputs.get("retrieval", {}).get("chunks", [])
        if var == "llm.output":
            return outputs.get("llm", {}).get("output", "")
        if var.startswith("var."):
            return outputs.get("variables", {}).get(var[4:])
        raise WorkflowError(f"undefined variable: {var}")

    def _render(self, text: str, query: str, outputs: dict[str, Any]) -> str:
        def repl(match: re.Match[str]) -> str:
            value = self._resolve(match.group(1), query, outputs)
            return str(value)
        return _VAR_RE.sub(repl, text)

    def _next_node(
        self,
        edges: list[dict[str, str]],
        node: str,
        comp: dict[str, Any],
        outputs: dict[str, Any],
    ) -> Optional[str]:
        if comp.get("type") == "condition":
            config = comp.get("config", {})
            match = _COND_RE.match(config.get("expr", ""))
            if match:
                var, op, rhs = match.group(1), match.group(2), float(match.group(3))
                raw = self._resolve(var, "", outputs)
                lhs = float(raw) if isinstance(raw, (int, float)) else 0.0
                ok = {">=": lhs >= rhs, "<=": lhs <= rhs, "==": lhs == rhs,
                      ">": lhs > rhs, "<": lhs < rhs}[op]
                return config.get("true") if ok else config.get("false")
            return None
        for edge in edges:
            if edge.get("src") == node:
                return edge.get("dst")
        return None

    def run(self, spec: dict[str, Any], query: str, conversation_id: Optional[str] = None) -> WorkflowRun:
        errors = validate(spec)
        if errors:
            return WorkflowRun(outputs={}, trace=[], error=errors[0])

        components = spec["components"]
        edges = spec.get("edges", [])
        start = spec.get("start") or next(c for c, v in components.items() if v.get("type") == "begin")

        outputs: dict[str, Any] = {}
        trace: list[str] = []
        node: Optional[str] = start
        visited: set[str] = set()

        while node is not None and node not in visited:
            visited.add(node)
            trace.append(node)
            comp = components[node]
            ctype = comp.get("type")
            config = comp.get("config", {})

            if ctype == "begin":
                outputs[node] = {"query": query}
            elif ctype == "retrieval":
                resolved_query = self._render(config.get("query", "{{sys.query}}"), query, outputs)
                if self.dialog is not None:
                    hits = self.dialog.engine.search(resolved_query, self.dialog.kb_ids, top_k=5)
                    outputs[node] = {"chunks": [c.id for c, _ in hits], "scores": [s for _, s in hits]}
                else:
                    outputs[node] = {"chunks": [], "scores": []}
            elif ctype == "llm":
                prompt = self._render(config.get("prompt", "{{sys.query}}"), query, outputs)
                reply = self.model.chat([{"role": "user", "content": prompt}])
                outputs[node] = {"output": reply}
            elif ctype == "condition":
                outputs[node] = {"branched": True}
            elif ctype == "end":
                break

            node = self._next_node(edges, node, comp, outputs)

        return WorkflowRun(outputs=outputs, trace=trace, error=None)
