"""mini_haystack/component.py —— 类型化组件协议：``@component``、输入/输出端口（Socket）、静态类型校验。

对齐真实 haystack 3.6.0 的 ``haystack.core.component``：
- ``@component`` 装饰器把类重建为带 ``ComponentMeta`` 元类的子类，并在实例化后解析 run() 的签名与
  ``@component.output_types(...)`` 装饰器，填进 ``instance.__haystack_input__`` / ``__haystack_output__``；
- 组件在 __init__ 里调用 ``component.set_input_type(s)`` / ``component.set_output_types`` 时，手工声明的
  端口会被保留（PromptBuilder、MetadataRouter 就这么做）；
- ``Variadic[T]`` 输入在 Pipeline 里接收「来自多个上游的累积列表」。

mini 的简化：
- 不做 ``run``/``run_async`` 签名一致性校验；
- 不支持 ``pre-init hook``、不做 ``__repr__`` 的完整排版（只给精简版）；
- Variadic 只支持「延迟触发」（等所有上游到达），GreedyVariadic 声明了但调度器按延迟处理。
"""
from __future__ import annotations

import copy
import inspect
from dataclasses import dataclass, field
from types import UnionType
from typing import Annotated, Any, Callable, Iterable, TypeVar, get_args, get_origin, get_type_hints

from .errors import ComponentError

T = TypeVar("T")
HAYSTACK_VARIADIC_ANNOTATION = "__haystack__variadic_t"
HAYSTACK_GREEDY_VARIADIC_ANNOTATION = "__haystack__greedy_variadic_t"

Variadic = Annotated[Iterable[T], HAYSTACK_VARIADIC_ANNOTATION]
GreedyVariadic = Annotated[Iterable[T], HAYSTACK_GREEDY_VARIADIC_ANNOTATION]


class _Empty:
    """InputSocket.default_value 的哨兵：表示没有默认值（必填）。真实侧叫 ``_empty`` 类本身。"""

    def __repr__(self) -> str:
        return ""


EMPTY = _Empty()


@dataclass
class InputSocket:
    name: str
    type: Any
    default_value: Any = EMPTY
    is_variadic: bool = False
    is_greedy: bool = False
    senders: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        meta = getattr(self.type, "__metadata__", None)
        if meta:
            self.is_variadic = meta[0] == HAYSTACK_VARIADIC_ANNOTATION
            self.is_greedy = meta[0] == HAYSTACK_GREEDY_VARIADIC_ANNOTATION
        if self.is_variadic or self.is_greedy:
            outer_args = get_args(self.type)
            inner_args = get_args(outer_args[0])
            if not inner_args:
                raise ComponentError(
                    f"Variadic input '{self.name}' must have a type argument, e.g. Variadic[int]. "
                    f"Got bare {outer_args[0]!r} without a type argument."
                )
            self.type = inner_args[0]

    @property
    def is_mandatory(self) -> bool:
        return self.default_value is EMPTY


@dataclass
class OutputSocket:
    name: str
    type: Any
    receivers: list[str] = field(default_factory=list)


class Sockets:
    """端口字典的薄包装：支持 ``sockets.name`` 与 ``sockets["name"]`` 两种访问。"""

    def __init__(self, component: Any, sockets_dict: dict[str, Any], sockets_io_type: type) -> None:
        self._component = component
        self._sockets_io_type = sockets_io_type
        self._sockets_dict = sockets_dict
        self.__dict__.update(sockets_dict)

    def __setitem__(self, key: str, socket: Any) -> None:
        self._sockets_dict[key] = socket
        self.__dict__[key] = socket

    def __contains__(self, key: str) -> bool:
        return key in self._sockets_dict

    def __getitem__(self, key: str) -> Any:
        return self._sockets_dict[key]

    def __iter__(self):
        return iter(self._sockets_dict.values())

    def __len__(self) -> int:
        return len(self._sockets_dict)

    def get(self, key: str, default: Any = None) -> Any:
        return self._sockets_dict.get(key, default)

    def items(self):
        return self._sockets_dict.items()

    def keys(self):
        return self._sockets_dict.keys()

    def values(self):
        return self._sockets_dict.values()

    @property
    def sockets_dict(self) -> dict[str, Any]:
        return self._sockets_dict

    def __repr__(self) -> str:
        title = "Inputs:" if self._sockets_io_type is InputSocket else "Outputs:"
        return title + "\n" + "\n".join(f"  - {n}: {_type_name(s.type)}" for n, s in self._sockets_dict.items())


def _type_name(tp: Any) -> str:
    if tp is Any:
        return "typing.Any"
    if tp is None or tp is type(None):
        return "NoneType"
    origin = get_origin(tp)
    if origin is UnionType or str(origin) == "typing.Union":
        return "typing.Union[" + ", ".join(_type_name(a) for a in get_args(tp)) + "]"
    if origin in (list, dict, tuple, set):
        args = get_args(tp)
        if args:
            return f"{origin.__name__}[{', '.join(_type_name(a) for a in args)}]"
        return origin.__name__
    return getattr(tp, "__name__", str(tp))


def _resolve_annotation(func: Callable[..., Any]) -> dict[str, Any]:
    """把 run() 的参数注解解析出来；字符串注解（from __future__ import annotations）会尽量还原。"""
    try:
        hints = get_type_hints(func, include_extras=True)
    except Exception:
        hints = {}
    out: dict[str, Any] = {}
    for name, p in inspect.signature(func).parameters.items():
        if name == "self":
            continue
        out[name] = hints.get(name, p.annotation if p.annotation is not inspect.Parameter.empty else Any)
    return out


class ComponentMeta(type):
    """组件类的元类：实例化后建立 __haystack_input__ / __haystack_output__ 两个 Sockets。"""

    def __call__(cls, *args: Any, **kwargs: Any) -> Any:
        instance = super().__call__(*args, **kwargs)
        ComponentMeta._parse_input_sockets(cls, instance)
        ComponentMeta._parse_output_sockets(cls, instance)
        instance.__haystack_added_to_pipeline__ = None
        instance.__haystack_supports_async__ = hasattr(cls, "run_async")
        return instance

    @staticmethod
    def _parse_input_sockets(cls: type, instance: Any) -> None:
        if not hasattr(instance, "__haystack_input__"):
            instance.__haystack_input__ = Sockets(instance, {}, InputSocket)
        sockets: Sockets = instance.__haystack_input__
        run_sig = inspect.signature(cls.run)
        annotations = _resolve_annotation(cls.run)
        for name, p in run_sig.parameters.items():
            if name == "self" or p.kind in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD):
                continue
            existing = sockets.get(name)
            if existing is not None:
                # set_input_type 在 __init__ 里手工声明过的端口优先保留（真实侧同规则：run 签名不能覆盖）
                continue
            socket_kwargs: dict[str, Any] = {"name": name, "type": annotations.get(name, Any)}
            if p.default is not inspect.Parameter.empty:
                socket_kwargs["default_value"] = p.default
            sockets[name] = InputSocket(**socket_kwargs)

    @staticmethod
    def _parse_output_sockets(cls: type, instance: Any) -> None:
        if hasattr(instance, "__haystack_output__"):
            return
        cache = getattr(getattr(instance, "run"), "_output_types_cache", {})
        instance.__haystack_output__ = Sockets(instance, copy.deepcopy(cache), OutputSocket)


class _Component:
    """``component`` 单例：既是 ``@component`` 装饰器，又暴露 ``output_types`` 等注册 API。"""

    def __init__(self) -> None:
        self.registry: dict[str, type] = {}

    # —— 在 __init__ 里手工声明端口（PromptBuilder/MetadataRouter 用）——
    def set_input_type(self, instance: Any, name: str, type: Any, default: Any = EMPTY) -> None:
        if not hasattr(instance, "__haystack_input__"):
            instance.__haystack_input__ = Sockets(instance, {}, InputSocket)
        instance.__haystack_input__[name] = InputSocket(name=name, type=type, default_value=default)

    def set_input_types(self, instance: Any, **types: Any) -> None:
        instance.__haystack_input__ = Sockets(
            instance, {name: InputSocket(name=name, type=t) for name, t in types.items()}, InputSocket
        )

    def set_output_types(self, instance: Any, **types: Any) -> None:
        if hasattr(getattr(instance, "run", None), "_output_types_cache"):
            raise ComponentError(
                "Cannot call `set_output_types` on a component that already has the 'output_types' decorator "
                "on its `run` method."
            )
        instance.__haystack_output__ = Sockets(
            instance, {name: OutputSocket(name=name, type=t) for name, t in types.items()}, OutputSocket
        )

    def output_types(self, **types: Any) -> Callable[[Callable], Callable]:
        def decorator(run_method: Callable) -> Callable:
            if run_method.__name__ not in ("run", "run_async"):
                raise ComponentError("'output_types' decorator can only be used on 'run' and 'run_async' methods")
            run_method._output_types_cache = {
                name: OutputSocket(name=name, type=t) for name, t in types.items()
            }
            return run_method

        return decorator

    def _component(self, cls: type) -> type:
        if not hasattr(cls, "run"):
            raise ComponentError(f"{cls.__name__} must have a 'run()' method. See the docs for more information.")
        namespace = {k: v for k, v in dict(cls.__dict__).items() if k not in ("__dict__", "__weakref__")}
        new_cls = ComponentMeta(cls.__name__, cls.__bases__, namespace)
        class_path = f"{new_cls.__module__}.{new_cls.__name__}"
        self.registry[class_path] = new_cls
        return new_cls

    def __call__(self, cls: type | None = None):
        def wrap(c: type) -> type:
            return self._component(c)

        if cls is not None:
            return wrap(cls)
        return wrap


component = _Component()


# ───────────────────────────── 类型兼容（Pipeline.connect 用） ─────────────────────────────

def _is_union(tp: Any) -> bool:
    return get_origin(tp) is UnionType or str(get_origin(tp)) == "typing.Union"


def types_are_compatible(sender_type: Any, receiver_type: Any) -> bool:
    """判断「输出端口类型 -> 输入端口类型」能否连接。

    规则（简化自真实 ``haystack.core.type_utils._types_are_compatible``）：
    - 任一侧是 Any 都兼容；
    - Union 逐项匹配（如 ``str | None`` 对 ``str``）；
    - 泛型容器（list/dict/tuple/set）比 origin，再递归比较参数；
    - 两个普通类：``issubclass(sender, receiver)``（子类可当父类用）。
    """
    if sender_type is Any or receiver_type is Any:
        return True
    if sender_type == receiver_type:
        return True
    if sender_type is None:
        sender_type = type(None)
    if receiver_type is None:
        receiver_type = type(None)
    if _is_union(sender_type):
        return all(types_are_compatible(a, receiver_type) for a in get_args(sender_type))
    if _is_union(receiver_type):
        return any(types_are_compatible(sender_type, a) for a in get_args(receiver_type))
    so, ro = get_origin(sender_type), get_origin(receiver_type)
    if so is not None or ro is not None:
        if so != ro:
            # 允许 list[X] 与裸 list 互通
            if so is list and receiver_type is list:
                return True
            if ro is list and sender_type is list:
                return True
            return False
        sa, ra = get_args(sender_type), get_args(receiver_type)
        if not sa or not ra:
            return True
        if len(sa) != len(ra):
            return False
        return all(types_are_compatible(a, b) for a, b in zip(sa, ra))
    if isinstance(sender_type, type) and isinstance(receiver_type, type):
        try:
            return issubclass(sender_type, receiver_type)
        except TypeError:
            return False
    return False