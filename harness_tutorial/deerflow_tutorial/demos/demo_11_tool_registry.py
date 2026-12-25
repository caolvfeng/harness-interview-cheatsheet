#!/usr/bin/env python3
"""demo_11 工具注册表：builtin / configured / deferred 三类来源、延迟发现与签名哈希稳定性。

对应大纲第 11 章：tools/tools.py::get_available_tools 合并来源，deferred 工具不进入
默认 schema，但可被 search 词项检索到；signature_hash 由 name/description/parameters
确定性序列化得到，同定义两次计算结果一致。
"""
from __future__ import annotations

from _common import finish, stage
import mini_deerflow
from mini_deerflow.tools import Tool, ToolRegistry, calculator_tool, echo_tool


def _notes_writer_definition() -> dict:
    return {
        "name": "notes_writer",
        "description": "把整理好的结论写入本地笔记文件",
        "parameters": {
            "type": "object",
            "properties": {"title": {"type": "string"}, "body": {"type": "string"}},
            "required": ["title", "body"],
            "additionalProperties": False,
        },
    }


def main() -> None:
    stage("1. 注册 builtin 工具（echo / calculator）")
    registry = ToolRegistry()
    registry.register(echo_tool())
    registry.register(calculator_tool())

    stage("2. 注册 configured 来源的自定义工具")
    definition = _notes_writer_definition()
    notes_writer = Tool(
        name=definition["name"],
        description=definition["description"],
        parameters=definition["parameters"],
        handler=lambda args, ctx: f"saved:{args['title']}",
        source="configured",
        tags=("notes",),
    )
    registry.register(notes_writer)

    stage("3. 注册 deferred 工具：不进入默认 schema，仅可被延迟检索")
    deferred_notes = Tool(
        name="search_notes",
        description="按关键词检索历史笔记（延迟发现，默认不暴露给模型）",
        parameters={
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
            "additionalProperties": False,
        },
        handler=lambda args, ctx: "[]",
        source="builtin",
        deferred=True,
        tags=("notes", "history"),
    )
    registry.register(deferred_notes)

    stage("4. 观察来源分组、默认名单与全量名单")
    by_source = registry.by_source()
    default_names = registry.names()
    all_names = registry.names(include_deferred=True)
    deferred_search = registry.search("notes")

    stage("5. 同一工具定义两次构造，签名哈希应稳定一致")
    tool_a = Tool(
        name=definition["name"],
        description=definition["description"],
        parameters=definition["parameters"],
        handler=lambda args, ctx: "a",
        source="configured",
    )
    tool_b = Tool(
        name=definition["name"],
        description=definition["description"],
        parameters=definition["parameters"],
        handler=lambda args, ctx: "b",
        source="configured",
    )
    hash_a = tool_a.signature_hash()
    hash_b = tool_b.signature_hash()

    finish(
        "demo_11_tool_registry",
        {
            "by_source": by_source,
            "default_names": default_names,
            "all_names": all_names,
            "deferred_search": deferred_search,
            "hash_a": hash_a,
            "hash_b": hash_b,
            "hash_equal": hash_a == hash_b,
        },
    )


if __name__ == "__main__":
    main()
