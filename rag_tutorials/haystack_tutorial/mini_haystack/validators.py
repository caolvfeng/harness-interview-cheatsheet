"""mini_haystack/validators.py —— JsonSchemaValidator（校验 ChatMessage 里的 JSON 文本）。

对齐真实 haystack 3.6.0 ``haystack.components.validators.json_schema.JsonSchemaValidator`` 的用法：
- 输入 ``messages: list[ChatMessage]``、``json_schema: dict``（可在构造器给默认值）；
- 输出 ``{"validated": list[ChatMessage], "validation_error": list[ChatMessage]}`` 两个端口；
- 校验失败时生成一条带错误说明的 assistant 风格纠错消息（仿真实 ``default_error_template``）。

mini 的简化：不依赖 ``jsonschema`` 库，仅支持 type / required / properties / items / enum / minimum / maximum；
不做 ``_recursive_json_to_object`` 之类的 OpenAI function calling schema 兼容转换；``error_template`` 里
只替换 ``{failing_json}`` 与 ``{error_message}`` 两个占位符。
"""
from __future__ import annotations

import json
from typing import Any

from .component import component
from .datatypes import ChatMessage

_JSON_TYPES = {
    "object": dict,
    "array": list,
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "null": type(None),
}


def is_valid_json(s: str) -> bool:
    try:
        json.loads(s)
        return True
    except (ValueError, TypeError):
        return False


def _check(value: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    errors: list[str] = []
    expected = schema.get("type")
    if expected:
        py = _JSON_TYPES.get(expected)
        if py is not None:
            ok = isinstance(value, py)
            if expected in ("integer", "number") and isinstance(value, bool):
                ok = False
            if not ok:
                return [f"{path}: expected {expected}, got {type(value).__name__}"]
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: value {value!r} not in enum {schema['enum']}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: {value} < minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: {value} > maximum {schema['maximum']}")
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: missing required property '{key}'")
        props = schema.get("properties", {})
        for key, sub in props.items():
            if key in value:
                errors.extend(_check(value[key], sub, f"{path}.{key}"))
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    errors.append(f"{path}: additional property '{key}' not allowed")
    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            errors.extend(_check(item, schema["items"], f"{path}[{i}]"))
    return errors


@component
class JsonSchemaValidator:
    default_error_template = (
        "The following generated JSON does not conform to the provided schema.\n"
        "Generated JSON: {failing_json}\n"
        "Error details:\n- Message: {error_message}\n"
        "Please match the following schema:\n{json_schema}\n"
        "and provide the corrected JSON content ONLY. Please do not output anything else than the raw corrected JSON string."
    )

    def __init__(self, json_schema: dict[str, Any] | None = None, error_template: str | None = None) -> None:
        self.json_schema = json_schema
        self.error_template = error_template or self.default_error_template

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.validators.JsonSchemaValidator",
            "init_parameters": {"json_schema": self.json_schema, "error_template": self.error_template},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "JsonSchemaValidator":
        return cls(**data.get("init_parameters", {}))

    @component.output_types(validated=list[ChatMessage], validation_error=list[ChatMessage])
    def run(
        self,
        messages: list[ChatMessage],
        json_schema: dict[str, Any] | None = None,
        error_template: str | None = None,
    ) -> dict[str, Any]:
        schema = json_schema or self.json_schema
        if not schema:
            raise ValueError("JsonSchemaValidator requires a json_schema either at init or at run time.")
        template = error_template or self.error_template
        if not messages:
            raise ValueError("JsonSchemaValidator requires at least one message to validate.")
        # 与真实对齐：只校验**最后一条**消息的文本
        msg = messages[-1]
        text = msg.text
        if text is None:
            raise ValueError(f"The provided ChatMessage has no text. ChatMessage: {msg}")
        if not is_valid_json(text):
            return {
                "validation_error": [
                    ChatMessage.from_user(
                        f"The message '{text}' is not a valid JSON object. "
                        "Please provide only a valid JSON object in string format. "
                        "Don't use any markdown and don't add any comment."
                    )
                ]
            }
        data = json.loads(text)
        errs = _check(data, schema)
        if not errs:
            return {"validated": [msg]}
        err = "\n".join(errs)
        content = template.format(
            failing_json=text,
            error_message=err,
            json_schema=json.dumps(schema, ensure_ascii=False),
        )
        return {"validation_error": [ChatMessage.from_assistant(content)]}