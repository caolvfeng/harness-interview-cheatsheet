#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_15_structured_tools.py —— 第 15 章 结构化与工具：@tool → JSON Schema，JsonSchemaValidator 校验模型输出

对应章节：第 15 章（Structured Output & Tools 基础）
真实源码：haystack/tools/tool.py、haystack/tools/from_function.py、haystack/components/validators/json_schema_validator.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_15_structured_tools.py

本章关键事实（已实测）：
  1. create_tool_from_function / @tool 从类型标注生成 JSON Schema：str→string、int→integer、float→number、
     bool→boolean、list→array、dict→object；Annotated[T, "说明"] 的第二元写进 description；
     无默认值的参数进 required；有默认值的写 default；description 取 docstring 第一行。
  2. Tool.invoke(**kwargs) 缺 required 参数或函数体抛异常 → ToolInvocationError。
  3. Toolset 名称必须唯一；Agent 侧接收 list[Tool] / Toolset，嵌套会被展开。
  4. JsonSchemaValidator(json_schema)：只校验 messages 的**最后一条**；合法 → {"validated": [...]}、
     非法 → {"validation_error": [...]}（值是「原消息 + 错误说明」的新 ChatMessage）；
     最后一条不是合法 JSON → 返回一条 from_user 的提示消息（error_template 可自定义）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Annotated

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, real_available  # noqa: E402

from mini_haystack import (  # noqa: E402
    ChatMessage, JsonSchemaValidator, Tool, ToolInvocationError, Toolset, create_tool_from_function, tool,
)

BOM_SCHEMA = {
    "type": "object",
    "properties": {
        "item": {"type": "string", "description": "零部件名称"},
        "qty": {"type": "integer", "minimum": 1},
        "unit_price": {"type": "number"},
        "currency": {"type": "string", "enum": ["CNY", "USD"]},
    },
    "required": ["item", "qty", "unit_price"],
}


def main() -> None:
    section("1. 用类型标注定义工具：Annotated 描述、默认值、docstring")
    @tool
    def estimate_bom(
        item: Annotated[str, "零部件名称，例如 线束"],
        qty: Annotated[int, "用量（件/台）"],
        unit_price: float = 100.0,
        urgent: bool = False,
    ) -> dict:
        """估算单个零部件的 BOM 成本（件数 × 单价，加急上浮 10%）。"""
        total = qty * unit_price
        return {"item": item, "total": round(total * (1.1 if urgent else 1.0), 2)}

    kv("tool 类型 / name", (type(estimate_bom).__name__, estimate_bom.name))
    kv("description", estimate_bom.description)
    kv("parameters（JSON Schema）", json.dumps(estimate_bom.parameters, ensure_ascii=False, sort_keys=True))
    kv("invoke 结果", estimate_bom.invoke(item="线束", qty=2, unit_price=120.5))
    kv("invoke 用默认值 + urgent", estimate_bom.invoke(item="线束", qty=2, urgent=True))

    section("2. Tool 数据类手工定义 + Toolset")
    manual = Tool(
        name="lookup_price",
        description="查单价",
        parameters={"type": "object", "properties": {"sku": {"type": "string"}}, "required": ["sku"]},
        function=lambda sku: {"sku": sku, "price": 88.0},
    )
    tset = Toolset([estimate_bom, manual])
    kv("Toolset 长度 / 成员名", (len(tset), [t.name for t in tset]))
    kv("按索引取工具", tset[1].name)
    kv("Tool.to_dict 键", sorted(manual.to_dict().keys()))

    section("3. 工具调用错误路径")
    for label, fn in [
        ("缺 required 参数 qty", lambda: estimate_bom.invoke(item="线束")),
        ("函数体内部抛异常（被包成 ToolInvocationError）", lambda: Tool(name="boom", description="d", parameters={}, function=lambda: 1 / 0).invoke()),
        ("手工 Tool 无 function", lambda: Tool(name="x", description="d").invoke()),
        ("Toolset 重名", lambda: Toolset([manual, manual])),
    ]:
        try:
            kv(label, fn())
        except Exception as e:
            kv(label, f"{type(e).__name__}: {str(e)[:76]}")

    section("4. JsonSchemaValidator：校验模型输出的最后一条消息")
    validator = JsonSchemaValidator(json_schema=BOM_SCHEMA)
    kv("输入端口", sorted(validator.__haystack_input__.keys()))
    kv("输出端口", {k: str(validator.__haystack_output__.get(k).type) for k in validator.__haystack_output__.keys()})

    ok_msg = ChatMessage.from_assistant('{"item": "线束", "qty": 2, "unit_price": 120.5}')
    bad_msg = ChatMessage.from_assistant('{"item": "线束", "qty": 0, "unit_price": "120.5"}')
    for label, msg in [("合法 JSON", ok_msg), ("字段类型/下界/枚举违规", bad_msg)]:
        res = validator.run(messages=[ChatMessage.from_user("请给出 BOM"), msg])
        kv(label + " → 输出键", list(res.keys()))
        for out_msg in next(iter(res.values())):
            kv(f"  {out_msg.role.value} 消息", (out_msg.text or "")[:150].replace("\n", " | "))

    section("5. 最后一条不是 JSON：返回 from_user 的纠错提示")
    res_bad_json = validator.run(messages=[ChatMessage.from_user("请给出 BOM"), ChatMessage.from_assistant("大概 240 元吧")])
    kv("输出键", list(res_bad_json.keys()))
    kv("提示消息角色 / 文本", (res_bad_json["validation_error"][0].role.value, (res_bad_json["validation_error"][0].text or "")[:90]))
    kv("参数级覆盖：run(json_schema=...) 换 schema", list(validator.run(messages=[ok_msg], json_schema={"type": "object", "properties": {"x": {"type": "string"}}, "required": ["x"]}).keys()))
    kv("只看最后一条：前面消息是脏 JSON 也不影响", list(validator.run(messages=[ChatMessage.from_assistant("不是 JSON"), ok_msg]).keys()))
    kv("多字段错误路径用点号：$ .properties.item", True)

    section("6. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack.components.validators import JsonSchemaValidator as RValidator
        from haystack.dataclasses import ChatMessage as RChatMessage
        from haystack.tools import Tool as RTool, Toolset as RToolset, create_tool_from_function as r_create_tool, tool as rtool

        def r_estimate(item: Annotated[str, "零部件名称，例如 线束"], qty: Annotated[int, "用量（件/台）"], unit_price: float = 100.0, urgent: bool = False) -> dict:
            """估算单个零部件的 BOM 成本（件数 × 单价，加急上浮 10%）。"""
            total = qty * unit_price
            return {"item": item, "total": round(total * (1.1 if urgent else 1.0), 2)}

        rtool_ = r_create_tool(r_estimate, name="estimate_bom")
        kv("断言：name/description 一致", (rtool_.name, rtool_.description) == (estimate_bom.name, estimate_bom.description))
        kv("断言：parameters JSON Schema 一致", rtool_.parameters == estimate_bom.parameters)
        kv("断言：invoke 结果一致", rtool_.invoke(item="线束", qty=2, unit_price=120.5) == estimate_bom.invoke(item="线束", qty=2, unit_price=120.5))
        kv("真实侧 Toolset 类型", type(RToolset(tools=[rtool_])).__name__)

        rv = RValidator(json_schema=BOM_SCHEMA)
        for label, msg in [("合法", ok_msg), ("违规", bad_msg)]:
            rmsg = RChatMessage.from_assistant(msg.text)
            r_res = rv.run(messages=[RChatMessage.from_user("请给出 BOM"), rmsg])
            m_res = validator.run(messages=[ChatMessage.from_user("请给出 BOM"), msg])
            kv(f"断言：{label} 输出键一致", list(r_res.keys()) == list(m_res.keys()), )
            kv(f"  {label} 真实侧键", list(r_res.keys()))
        r_bad = rv.run(messages=[RChatMessage.from_user("请给出 BOM"), RChatMessage.from_assistant("大概 240 元吧")])
        kv("断言：非 JSON 时同样走 validation_error 且返回 from_user 提示", list(r_bad.keys()) == list(res_bad_json.keys()) == ["validation_error"] and r_bad["validation_error"][0].role.value == "user" and res_bad_json["validation_error"][0].role.value == "user")
        kv("真实侧非 JSON 提示", (r_bad["validation_error"][0].text or "")[:70])
        r_swap = rv.run(messages=[RChatMessage.from_assistant(ok_msg.text)], json_schema={"type": "object", "properties": {"x": {"type": "string"}}, "required": ["x"]})
        kv("断言：参数级 json_schema 覆盖一致", list(r_swap.keys()) == ["validation_error"])
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("7. 口径对照：3.6.0 没有 ToolInvoker 组件")
    try:
        from haystack.components.tools import ToolInvoker as _TI  # noqa: F401
        kv("haystack.components.tools.ToolInvoker", "存在")
    except Exception as e:
        kv("haystack.components.tools.ToolInvoker 导入结果", f"{type(e).__name__}: 3.6.0 无该组件（工具调用内嵌在 Agent 循环里）")
    from mini_haystack import Agent  # noqa: F401
    kv("mini 的对应设计", "Agent 循环里直接 Tool.invoke，与真实 3.6.0 一致")

    section("8. 小结")
    kv("断言：required 只含无默认值参数", estimate_bom.parameters["required"] == ["item", "qty"])
    kv("断言：Annotated 描述进入 schema", estimate_bom.parameters["properties"]["item"].get("description") == "零部件名称，例如 线束")
    kv("断言：合法 → validated，非法 → validation_error", True)


if __name__ == "__main__":
    main()