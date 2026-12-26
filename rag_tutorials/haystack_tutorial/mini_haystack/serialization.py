"""mini_haystack/serialization.py —— 组件与管线的 ``{"type", "init_parameters"}`` 序列化信封。

对齐真实 haystack：``default_to_dict`` / ``default_from_dict`` / ``component_to_dict`` / ``component_from_dict``。
与真实侧相同的约定：
- ``type`` 是「模块.类名」全限定名；
- ``init_parameters`` 里的对象若有 ``to_dict()`` 就自动展开；
- 反序列化时先查 ``component.registry``（``@component`` 注册过的类），找不到就导入模块再查。

mini 的简化：不做模块白名单安全校验（真实 3.6.0 有 ``serialization_security`` 允许列表）。
"""
from __future__ import annotations

import importlib
import inspect
from typing import Any

from .component import component
from .datatypes import Document, Secret
from .errors import DeserializationError, SerializationError


def generate_qualified_class_name(cls: type) -> str:
    return f"{cls.__module__}.{cls.__name__}"


def default_to_dict(obj: Any, **init_parameters: Any) -> dict[str, Any]:
    serialized_params: dict[str, Any] = {}
    for key, value in init_parameters.items():
        if value is not None and hasattr(value, "to_dict") and callable(value.to_dict):
            serialized_params[key] = value.to_dict()
        else:
            serialized_params[key] = value
    return {"type": generate_qualified_class_name(type(obj)), "init_parameters": serialized_params}


def _resolve_type(type_name: str) -> type | None:
    if type_name in component.registry:
        return component.registry[type_name]
    if "." in type_name:
        module_name, _, cls_name = type_name.rpartition(".")
        try:
            module = importlib.import_module(module_name)
        except Exception:
            return None
        cls = getattr(module, cls_name, None)
        if isinstance(cls, type):
            return cls
    # 允许用短名（如 "InMemoryDocumentStore"）查找已注册的 mini 组件
    for registered_name, registered_cls in component.registry.items():
        if registered_name.rsplit(".", 1)[-1] == type_name:
            return registered_cls
    return None


def _deserialize_value(value: Any) -> Any:
    if isinstance(value, dict):
        # Secret 信封：{"type": "env_var", "env_vars": [...], "strict": ...}
        if value.get("type") == "env_var" and "env_vars" in value:
            return Secret.from_dict(value)
        if "type" in value and "init_parameters" in value:
            cls = _resolve_type(value["type"])
            if cls is not None and hasattr(cls, "from_dict"):
                return cls.from_dict(value)
        return {k: _deserialize_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_deserialize_value(v) for v in value]
    return value


def _looks_like_typed_envelope(value: Any) -> bool:
    return isinstance(value, dict) and "type" in value and "init_parameters" in value


def default_from_dict(cls: type, data: dict[str, Any]) -> Any:
    if not isinstance(data, dict):
        raise DeserializationError(f"Expected a dictionary, got {type(data).__name__}.")
    type_name = data.get("type")
    if type_name is not None and type_name != generate_qualified_class_name(cls):
        # 允许短名匹配（真实侧只比对全限定名）
        if not (isinstance(type_name, str) and type_name.rsplit(".", 1)[-1] == cls.__name__):
            raise DeserializationError(f"Type mismatch: expected {generate_qualified_class_name(cls)}, got {type_name}.")
    init_params = data.get("init_parameters", {})
    if not isinstance(init_params, dict):
        raise DeserializationError("'init_parameters' must be a dictionary.")
    resolved = {k: _deserialize_value(v) for k, v in init_params.items()}
    try:
        return cls(**resolved)
    except TypeError as e:
        raise DeserializationError(f"Failed to instantiate {cls.__name__} with {list(resolved)}: {e}") from e


def _is_allowed_type(value: Any) -> bool:
    return isinstance(value, (str, int, float, bool, list, dict, set, tuple, type(None)))


def _check_serializable(obj: Any, name: str, data: Any) -> None:
    if isinstance(data, dict):
        for k, v in data.items():
            if not isinstance(k, str):
                raise SerializationError(f"Component '{name}' has a non-string key in serialized data.")
            if not _is_allowed_type(v):
                raise SerializationError(
                    f"Component '{name}' of type '{type(obj).__name__}' has an unsupported value "
                    f"of type '{type(v).__name__}' under key '{k}'."
                )
            if isinstance(v, (list, set, tuple)):
                for item in v:
                    if not _is_allowed_type(item):
                        raise SerializationError(
                            f"Component '{name}' has an unsupported nested value of type '{type(item).__name__}'."
                        )
                    _check_serializable(obj, name, item)
            elif isinstance(v, dict):
                _check_serializable(obj, name, v)


def component_to_dict(obj: Any, name: str) -> dict[str, Any]:
    """把组件实例序列化成 ``{"type", "init_parameters"}``。

    若组件自己实现了 ``to_dict()`` 就用它；否则反射 ``__init__`` 参数名并从同名属性取值
    （真实侧的默认行为：组件必须把每个 __init__ 参数赋给同名属性）。
    """
    if hasattr(obj, "to_dict"):
        data = obj.to_dict()
    else:
        init_parameters: dict[str, Any] = {}
        for param_name, param in inspect.signature(obj.__init__).parameters.items():
            if param_name in ("self", "args", "kwargs"):
                continue
            try:
                param_value = getattr(obj, param_name)
            except AttributeError as e:
                if param.default is inspect.Parameter.empty:
                    raise SerializationError(
                        f"Cannot determine the value of the init parameter '{param_name}' "
                        f"for the class {obj.__class__.__name__}."
                    ) from e
                param_value = param.default
            init_parameters[param_name] = param_value
        data = default_to_dict(obj, **init_parameters)
    _check_serializable(obj, name, data)
    return data


def component_from_dict(cls: type, data: dict[str, Any], name: str) -> Any:
    if hasattr(cls, "from_dict"):
        return cls.from_dict(data)
    return default_from_dict(cls, data)


def deserialize_documents(items: list[dict[str, Any]]) -> list[Document]:
    return [Document.from_dict(d) if isinstance(d, dict) else d for d in items]