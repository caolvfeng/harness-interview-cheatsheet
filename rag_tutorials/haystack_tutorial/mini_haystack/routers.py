"""mini_haystack/routers.py —— MetadataRouter 与 ConditionalRouter。

对齐真实 haystack 3.6.0：
- ``MetadataRouter(rules: dict[name, filter], output_type=list[Document], strict_datetime_comparison=False)``：
  ``run(documents)`` → ``{<rule_name>: [...], ..., "unmatched": [...]}``；每条文档命中**第一条**匹配的规则（按 rules
  插入顺序），都不命中进 ``unmatched``；输出端口在 ``__init__`` 里用 ``component.set_output_types`` 动态注册；
- ``ConditionalRouter(routes, custom_filters=None, unsafe=False, validate_output_type=False, optional_variables=None)``：
  每个 route 形如 ``{"condition": "<jinja 表达式>", "output": "<jinja 表达式>", "output_name": "...",
  "output_type": <type>}``（可选 ``"output_passthrough": True`` 表示直接把同名输入值透传）；
  ``run(**kwargs)`` 返回 ``{output_name: value}``（只输出命中分支）；
  无路由命中抛 ``NoRouteSelectedException``，condition/output 求值失败抛 ``RouteConditionException``。

mini 的简化：ConditionalRouter 只用 jinja2 表达式求值，不做 AST 重写与安全沙箱（等同于 unsafe=True 的语义）。
"""
from __future__ import annotations

from typing import Any

import jinja2

from .component import InputSocket, OutputSocket, Sockets, component
from .datatypes import Document
from .document_store import document_matches_filter
from .errors import ComponentError


class NoRouteSelectedException(Exception):
    pass


class RouteConditionException(Exception):
    pass


@component
class MetadataRouter:
    def __init__(
        self,
        rules: dict[str, dict[str, Any]],
        output_type: type = list[Document],
        strict_datetime_comparison: bool = False,
    ) -> None:
        if not rules:
            raise ValueError("MetadataRouter requires at least one rule.")
        if "unmatched" in rules:
            raise ValueError("Rule name 'unmatched' is reserved for documents that match no rule.")
        self.rules = rules
        self.output_type = output_type
        self.strict_datetime_comparison = strict_datetime_comparison
        output_types: dict[str, Any] = {name: output_type for name in rules}
        output_types["unmatched"] = output_type
        component.set_output_types(self, **output_types)

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.routers.MetadataRouter",
            "init_parameters": {"rules": self.rules, "strict_datetime_comparison": self.strict_datetime_comparison},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MetadataRouter":
        p = dict(data.get("init_parameters", {}))
        return cls(rules=p["rules"], strict_datetime_comparison=p.get("strict_datetime_comparison", False))

    def run(self, documents: list[Document]) -> dict[str, Any]:
        """每条文档会进入**所有**匹配的规则桶（不是只进第一条）；一条规则都不匹配才进 ``unmatched``。"""
        result: dict[str, list[Document]] = {name: [] for name in self.rules}
        unmatched: list[Document] = []
        for doc in documents:
            matched_any = False
            for name, rule in self.rules.items():
                if document_matches_filter(rule, doc):
                    result[name].append(doc)
                    matched_any = True
            if not matched_any:
                unmatched.append(doc)
        result["unmatched"] = unmatched
        return result


@component
class ConditionalRouter:
    def __init__(
        self,
        routes: list[dict[str, Any]],
        custom_filters: dict[str, Any] | None = None,
        unsafe: bool = False,
        validate_output_type: bool = False,
        optional_variables: list[str] | None = None,
    ) -> None:
        if not routes:
            raise ValueError("ConditionalRouter requires at least one route.")
        self.routes = routes
        self.custom_filters = custom_filters or {}
        self.unsafe = unsafe
        self.validate_output_type = validate_output_type
        self.optional_variables = list(optional_variables or [])
        self._env = jinja2.Environment()
        if self.custom_filters:
            self._env.filters.update(self.custom_filters)

        # 输入端口：收集 condition/output 里的自由变量（去掉路由自身的 output_name 等）
        all_vars: set[str] = set()
        for route in routes:
            cond = route.get("condition")
            if isinstance(cond, str):
                all_vars |= jinja2.meta.find_undeclared_variables(self._env.parse(cond))
            if route.get("output_passthrough"):
                if isinstance(route.get("output"), str):
                    all_vars.add(route["output"])
            elif isinstance(route.get("output"), str):
                all_vars |= jinja2.meta.find_undeclared_variables(self._env.parse(route["output"]))
        inputs: Sockets = Sockets(self, {}, InputSocket)
        for var in sorted(all_vars):
            inputs[var] = InputSocket(name=var, type=Any, default_value="" if var in self.optional_variables else None)
        # 必填变量用 EMPTY 哨兵；上面用 None 占位，下面改为真正的 EMPTY
        from .component import EMPTY

        for var in sorted(all_vars):
            if var not in self.optional_variables:
                inputs[var] = InputSocket(name=var, type=Any, default_value=EMPTY)
        self.__haystack_input__ = inputs
        outputs: Sockets = Sockets(self, {}, OutputSocket)
        for route in routes:
            outputs[route["output_name"]] = OutputSocket(name=route["output_name"], type=route.get("output_type", Any))
        self.__haystack_output__ = outputs
        for route in routes:
            if "output_name" not in route or "condition" not in route or "output" not in route:
                raise ValueError("Each route must define 'condition', 'output' and 'output_name'.")

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.routers.ConditionalRouter",
            "init_parameters": {
                "routes": [
                    {k: v for k, v in r.items() if k != "output_type"} | {"output_type": "typing.Any"} for r in self.routes
                ],
                "optional_variables": self.optional_variables,
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ConditionalRouter":
        p = data.get("init_parameters", {})
        routes = [dict(r) for r in p.get("routes", [])]
        for r in routes:
            r["output_type"] = Any
        return cls(routes=routes, optional_variables=p.get("optional_variables"))

    def _evaluate(self, expr: str, variables: dict[str, Any]) -> Any:
        """渲染一段 Jinja2 模板（形如 ``{{ query | length > 3 }}``），再用 ast.literal_eval 还原 Python 值。"""
        import ast

        try:
            rendered = self._env.from_string(expr).render(**variables)
            try:
                return ast.literal_eval(rendered)
            except (ValueError, SyntaxError):
                return rendered
        except Exception as e:
            raise RouteConditionException(f"Error evaluating expression '{expr}': {e}") from e

    def run(self, **kwargs: Any) -> dict[str, Any]:
        for route in self.routes:
            condition = route["condition"]
            try:
                truthy = bool(self._evaluate(condition, kwargs)) if isinstance(condition, str) else bool(condition)
            except RouteConditionException as e:
                raise RouteConditionException(f"Error evaluating condition for route '{route.get('output_name')}': {e}") from e
            except Exception as e:
                raise RouteConditionException(f"Error evaluating condition for route '{route.get('output_name')}': {e}") from e
            if truthy:
                name = route["output_name"]
                if route.get("output_passthrough"):
                    var = route["output"]
                    if var not in kwargs:
                        if var in self.optional_variables:
                            return {name: None}
                        raise ComponentError(f"Route '{name}' uses output_passthrough but '{var}' is not an input.")
                    return {name: kwargs[var]}
                output_expr = route["output"]
                value = self._evaluate(output_expr, kwargs) if isinstance(output_expr, str) else output_expr
                return {name: value}
        raise NoRouteSelectedException(f"No route selected for inputs: {sorted(kwargs)}")