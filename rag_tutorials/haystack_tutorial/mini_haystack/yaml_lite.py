"""mini_haystack/yaml_lite.py —— 零依赖的 YAML 子集读写器，专门服务 ``Pipeline.dumps()/loads()``。

真实 haystack 的 ``dumps()`` 走 ``YamlMarshaller``（依赖 PyYAML），输出块状 YAML。
mini 侧没有第三方依赖，这里实现覆盖管线字典所需的 YAML 子集：
- 块状 mapping / sequence（缩进 2 空格）；
- 标量：str / int / float / bool / None（字符串必要时用双引号 + JSON 转义）；
- 行内空容器 ``{}`` 与 ``[]``；
- 不支持锚点、多文档、复杂多行标量（``|``/``>``），遇到即报错。
"""
from __future__ import annotations

import json
import re
from typing import Any

from .errors import DeserializationError

_PLAIN_SAFE = re.compile(r"^[A-Za-z0-9_./@+\- ]+$")
_RESERVED = {"true", "false", "null", "yes", "no", "on", "off", "~"}


def _scalar_dump(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, str):
        if (
            value
            and _PLAIN_SAFE.match(value)
            and value.strip() == value
            and "\n" not in value
            and value.lower() not in _RESERVED
            and not value[0].isdigit()
            and ":" not in value
        ):
            return value
        return json.dumps(value, ensure_ascii=False)
    raise DeserializationError(f"Unsupported scalar for YAML dump: {type(value).__name__}")


def _dump_value(value: Any, indent: int) -> list[str]:
    pad = " " * indent
    lines: list[str] = []
    if isinstance(value, dict):
        if not value:
            lines.append(f"{pad}{{}}")
            return lines
        for key, item in value.items():
            if not isinstance(key, str):
                raise DeserializationError("YAML keys must be strings.")
            key_text = _scalar_dump(key)
            if isinstance(item, dict) and item:
                lines.append(f"{pad}{key_text}:")
                lines.extend(_dump_value(item, indent + 2))
            elif isinstance(item, list) and item:
                lines.append(f"{pad}{key_text}:")
                lines.extend(_dump_value(item, indent + 2))
            elif isinstance(item, dict):
                lines.append(f"{pad}{key_text}: {{}}")
            elif isinstance(item, list):
                lines.append(f"{pad}{key_text}: []")
            else:
                lines.append(f"{pad}{key_text}: {_scalar_dump(item)}")
        return lines
    if isinstance(value, list):
        if not value:
            lines.append(f"{pad}[]")
            return lines
        for item in value:
            if isinstance(item, dict) and item:
                first = True
                for key, sub in item.items():
                    key_text = _scalar_dump(key)
                    prefix = f"{pad}- " if first else f"{pad}  "
                    first = False
                    if isinstance(sub, (dict, list)) and sub:
                        lines.append(f"{prefix}{key_text}:")
                        lines.extend(_dump_value(sub, indent + 4))
                    elif isinstance(sub, dict):
                        lines.append(f"{prefix}{key_text}: {{}}")
                    elif isinstance(sub, list):
                        lines.append(f"{prefix}{key_text}: []")
                    else:
                        lines.append(f"{prefix}{key_text}: {_scalar_dump(sub)}")
            elif isinstance(item, list) and item:
                lines.append(f"{pad}-")
                lines.extend(_dump_value(item, indent + 2))
            elif isinstance(item, dict):
                lines.append(f"{pad}- {{}}")
            elif isinstance(item, list):
                lines.append(f"{pad}- []")
            else:
                lines.append(f"{pad}- {_scalar_dump(item)}")
        return lines
    lines.append(f"{pad}{_scalar_dump(value)}")
    return lines


def dump_yaml(data: Any) -> str:
    return "\n".join(_dump_value(data, 0)) + "\n"


_INT = re.compile(r"^[+-]?(0|[1-9][0-9]*)$")
_FLOAT = re.compile(r"^[+-]?([0-9]+\.[0-9]*|\.[0-9]+|[0-9]+)([eE][+-]?[0-9]+)?$")


def _parse_scalar(text: str) -> Any:
    text = text.strip()
    if text == "{}":
        return {}
    if text == "[]":
        return []
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        return json.loads(text)
    if len(text) >= 2 and text[0] == "'" and text[-1] == "'":
        return text[1:-1].replace("''", "'")
    low = text.lower()
    if low in ("null", "~"):
        return None
    if low == "true":
        return True
    if low == "false":
        return False
    if _INT.match(text):
        return int(text)
    if _FLOAT.match(text) and any(ch in text for ch in ".eE"):
        return float(text)
    if not text.startswith("{{") and text.startswith(("{", "[")):
        return json.loads(text)
    return text


class _Lines:
    def __init__(self, text: str) -> None:
        self.lines = [
            (len(raw) - len(raw.lstrip(" ")), raw.strip())
            for raw in text.splitlines()
            if raw.strip() and not raw.strip().startswith("#")
        ]
        self.pos = 0

    def peek(self):
        return self.lines[self.pos] if self.pos < len(self.lines) else None


def _parse_block(lines: _Lines, indent: int) -> Any:
    item = lines.peek()
    if item is None:
        return None
    _, text = item
    if text.startswith("- ") or text == "-":
        return _parse_sequence(lines, indent)
    return _parse_mapping(lines, indent)


def _parse_sequence(lines: _Lines, indent: int) -> list[Any]:
    out: list[Any] = []
    while True:
        item = lines.peek()
        if item is None or item[0] != indent or not (item[1].startswith("- ") or item[1] == "-"):
            break
        _, text = item
        lines.pos += 1
        rest = text[1:].strip()
        if rest == "":
            out.append(_parse_block(lines, indent + 2))
            continue
        if rest.startswith("{}"):
            out.append({})
            continue
        if rest.startswith("[]"):
            out.append([])
            continue
        if ":" in rest and not (rest[0] in "\"'" and rest.endswith(("'", '"'))):
            # 列表项本身是个 inline mapping 开始：把 "- key: value" 当作 indent+2 的 mapping 首行
            lines.lines.insert(lines.pos, (indent + 2, rest))
            out.append(_parse_mapping(lines, indent + 2))
            continue
        out.append(_parse_scalar(rest))
    return out


def _parse_mapping(lines: _Lines, indent: int) -> dict[str, Any]:
    out: dict[str, Any] = {}
    while True:
        item = lines.peek()
        if item is None or item[0] < indent:
            break
        if item[0] > indent:
            raise DeserializationError(f"Unexpected indentation at line: {item[1]}")
        if item[1].startswith("- ") or item[1] == "-":
            break
        line_indent, text = item
        if line_indent != indent:
            break
        lines.pos += 1
        if ":" not in text:
            raise DeserializationError(f"Expected 'key: value' but got: {text}")
        raw_key, _, raw_value = text.partition(":")
        key = _parse_scalar(raw_key)
        if not isinstance(key, str):
            key = str(key)
        value_text = raw_value.strip()
        if value_text == "":
            nxt = lines.peek()
            if nxt is not None and nxt[0] > indent:
                out[key] = _parse_block(lines, nxt[0])
            else:
                out[key] = None
        else:
            out[key] = _parse_scalar(value_text)
    return out


def load_yaml(text: str) -> Any:
    lines = _Lines(text)
    if not lines.lines:
        raise DeserializationError("Empty YAML document.")
    result = _parse_block(lines, lines.lines[0][0])
    if lines.pos != len(lines.lines):
        raise DeserializationError(f"Trailing content in YAML: {lines.lines[lines.pos][1]}")
    return result