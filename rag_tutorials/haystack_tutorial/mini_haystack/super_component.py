"""mini_haystack/super_component.py —— SuperComponent：把一条 Pipeline 包装成一个组件。

为什么需要它：真实 haystack 3.6.0 的 ``Pipeline.add_component()`` 只接受带 ``__haystack_input__`` 的
组件，直接塞一个 Pipeline 会报 ``AttributeError: 'Pipeline' object has no attribute '__haystack_input__'``。
官方的“嵌套管线”机制是 ``SuperComponent(pipeline, input_mapping=None, output_mapping=None)``：
- 默认输入映射：把子管线每个「未连线的组件输入端口」按端口名分组，``{端口名: ['comp.port', ...]}``；
  同名端口出现在多个组件时，同一个 wrapper 输入会同时喂给这些组件；
- 默认输出映射：取子管线叶子输出 ``{ 'comp.port': 端口名 }``；多个组件产出同名端口会报冲突，
  需要显式 ``output_mapping`` 改名；
- ``run(**kwargs)`` 把 wrapper 输入映射成 ``{comp: {port: value}}``，跑子管线，再把输出映射回 wrapper 输出名。

与真实侧的差异（docs/mini_deltas.md）：
- 真实侧对映射类型有 InvalidMappingTypeError / InvalidMappingValueError 细分异常，mini 统一抛 ValueError；
- mini 不做输入输出的类型冲突校验（真实侧由 ``_resolve_input_types_from_mapping`` 做）。
"""
from __future__ import annotations

from typing import Any

from .component import EMPTY, InputSocket, OutputSocket, Sockets, component
from .pipeline import Pipeline


def _split_path(path: str) -> tuple[str, str]:
    if not isinstance(path, str) or path.count(".") != 1:
        raise ValueError(f"Invalid socket path '{path}': expected 'component.socket'.")
    comp, sock = path.split(".")
    return comp, sock


@component
class SuperComponent:
    def __init__(
        self,
        pipeline: Pipeline,
        input_mapping: dict[str, list[str]] | None = None,
        output_mapping: dict[str, str] | None = None,
    ) -> None:
        if pipeline is None:
            raise ValueError("Pipeline must be provided to SuperComponent.")
        if not isinstance(pipeline, Pipeline):
            raise ValueError("pipeline must be a Pipeline instance.")
        self.pipeline = pipeline

        # —— 输入映射 ——
        if input_mapping is None:
            resolved_in: dict[str, list[str]] = {}
            for comp, node in pipeline._nodes.items():
                for sname, sock in node["input_sockets"].items():
                    if sock.senders:
                        continue
                    resolved_in.setdefault(sname, []).append(f"{comp}.{sname}")
        else:
            resolved_in = dict(input_mapping)
        for wrapper_name, paths in resolved_in.items():
            if not isinstance(paths, list):
                raise ValueError(f"Input mapping values must be lists of socket paths, got {type(paths).__name__} for '{wrapper_name}'.")
            for path in paths:
                comp, sock = _split_path(path)
                if comp not in pipeline._nodes:
                    raise ValueError(f"Component '{comp}' not found among pipeline inputs.")
                if sock not in pipeline._nodes[comp]["input_sockets"]:
                    raise ValueError(f"Input socket '{sock}' not found in component '{comp}'.")
        self.input_mapping = resolved_in

        # —— 输出映射 ——
        if output_mapping is None:
            resolved_out: dict[str, str] = {}
            used: set[str] = set()
            for comp, sock in pipeline.outputs().items():
                for sname in sock:
                    if sname in used:
                        raise ValueError(
                            f"Output name conflict: '{sname}' is produced by multiple components. "
                            "Please provide an output_mapping to resolve this conflict."
                        )
                    used.add(sname)
                    resolved_out[f"{comp}.{sname}"] = sname
        else:
            resolved_out = dict(output_mapping)
        for path, wrapper_name in resolved_out.items():
            if not isinstance(wrapper_name, str):
                raise ValueError("Output names in output_mapping must be strings.")
            comp, sock = _split_path(path)
            if comp not in pipeline._nodes:
                raise ValueError(f"Component '{comp}' not found among pipeline outputs.")
            if sock not in pipeline._nodes[comp]["output_sockets"]:
                raise ValueError(f"Output socket '{sock}' not found in component '{comp}'.")
        self.output_mapping = resolved_out

        # —— 动态端口 ——
        in_socks = Sockets(self, {}, InputSocket)
        for wrapper_name, paths in self.input_mapping.items():
            comp, sock = _split_path(paths[0])
            src_sock = pipeline._nodes[comp]["input_sockets"].get(sock)
            in_socks[wrapper_name] = InputSocket(name=wrapper_name, type=src_sock.type, default_value=EMPTY)
        self.__haystack_input__ = in_socks

        out_socks = Sockets(self, {}, OutputSocket)
        for path, wrapper_name in self.output_mapping.items():
            comp, sock = _split_path(path)
            src_sock = pipeline._nodes[comp]["output_sockets"].get(sock)
            out_socks[wrapper_name] = OutputSocket(name=wrapper_name, type=src_sock.type)
        self.__haystack_output__ = out_socks

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.super_component.SuperComponent",
            "init_parameters": {
                "pipeline": self.pipeline.to_dict(),
                "input_mapping": self.input_mapping,
                "output_mapping": self.output_mapping,
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SuperComponent":
        p = data.get("init_parameters", {})
        return cls(
            pipeline=Pipeline.from_dict(p["pipeline"]),
            input_mapping=p.get("input_mapping"),
            output_mapping=p.get("output_mapping"),
        )

    def run(self, **kwargs: Any) -> dict[str, Any]:
        pipeline_inputs: dict[str, dict[str, Any]] = {}
        for wrapper_name, paths in self.input_mapping.items():
            if wrapper_name not in kwargs:
                continue
            for path in paths:
                comp, sock = _split_path(path)
                pipeline_inputs.setdefault(comp, {})[sock] = kwargs[wrapper_name]
        include = {_split_path(path)[0] for path in self.output_mapping}
        raw = self.pipeline.run(data=pipeline_inputs, include_outputs_from=include)
        outputs: dict[str, Any] = {}
        for path, wrapper_name in self.output_mapping.items():
            comp, sock = _split_path(path)
            if comp in raw and sock in raw[comp]:
                outputs[wrapper_name] = raw[comp][sock]
        return outputs