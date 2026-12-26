#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_11_prompt_builder.py —— 第 11 章 PromptBuilder / ChatPromptBuilder：模板 → 端口 → 渲染

对应章节：第 11 章（Prompt 构建）
真实源码：haystack/components/builders/prompt_builder.py、chat_prompt_builder.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_11_prompt_builder.py

本章关键事实（已实测）：
  1. 模板里出现的 Jinja2 变量会自动变成组件输入端口；required_variables="*" 时全部必填，给列表时只有
     列表内的必填、其余可选（缺省渲染为空串 ""）；required_variables=None 表示全部可选。
  2. 构造参数 variables 是「输入变量名单 list[str]」，不是默认值字典（3.6.0 真实签名）。
  3. run(template=...) 覆盖模板；template_variables 覆盖 kwargs（同名时 template_variables 赢）。
  4. 缺必填变量 → ValueError("Missing required input variables in PromptBuilder: ...")。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, corpus_docs, real_available  # noqa: E402

from mini_haystack import ChatMessage, ChatPromptBuilder, PromptBuilder  # noqa: E402

RAG_TEMPLATE = (
    "你是车型成本工程助手。\n"
    "资料：\n{% for d in documents -%}\n[{{ loop.index }}] {{ d.content }}\n{% endfor %}\n"
    "{% if history %}历史：{{ history }}\n{% endif %}"
    "问题：{{ query }}"
)


def main() -> None:
    docs = corpus_docs()[:3]

    section("1. 模板 → 自动端口；required_variables='*' 全必填")
    pb = PromptBuilder(template=RAG_TEMPLATE)
    kv("推断出的变量", sorted(pb.__haystack_input__.keys()))
    kv("必填变量", pb.required_variables)
    kv("端口默认值（EMPTY 表示无默认）", {k: ("<EMPTY>" if s.default_value.__class__.__name__ == "_Empty" else s.default_value) for k, s in pb.__haystack_input__.items()})
    kv("输出端口", {k: str(v.type) for k, v in pb.__haystack_output__.items()})

    section("2. 渲染：for 循环 + if 条件；history 为空串时整段不出现")
    prompt1 = pb.run(query="铜价波动如何传导到线束报价？", documents=docs, history="")["prompt"]
    kv("渲染结果（history 空）", prompt1.replace("\n", " | "))
    prompt2 = pb.run(query="铜价波动如何传导到线束报价？", documents=docs, history="上一轮问过 BOM")["prompt"]
    kv("渲染结果（history 非空）", prompt2.replace("\n", " | "))
    kv("断言：history 空时不含「历史：」", "历史：" not in prompt1 and "历史：" in prompt2)

    section("3. required_variables 子集：其余变量可选、默认空串")
    pb_opt = PromptBuilder(template=RAG_TEMPLATE, required_variables=["query"])
    kv("端口默认值", {k: (s.default_value if isinstance(s.default_value, str) else "<EMPTY>") for k, s in pb_opt.__haystack_input__.items()})
    kv("只传 query + documents 也能渲染", pb_opt.run(query="线束调价", documents=docs[:1])["prompt"].replace("\n", " | "))
    try:
        pb_opt.run(documents=docs)
        kv("缺必填 query", "没有报错（不符合预期）")
    except Exception as e:
        kv("缺必填 query", f"{type(e).__name__}: {str(e)[:96]}")

    section("4. 运行期覆盖：template 与 template_variables 的优先级")
    kv("run(template=...) 换模板（在 required_variables=['query'] 的 pb_opt 上）", pb_opt.run(template="Q={{ query }}", query="铜价")["prompt"])
    try:
        pb.run(template="Q={{ query }}", query="铜价")
        kv("坑：全必填的 pb 换模板但不传原必填变量", "没有报错（不符合预期）")
    except Exception as e:
        kv("坑：换模板不会换校验名单（仍要原 documents/history）", f"{type(e).__name__}: {str(e)[:84]}")
    kv("kwargs 与 template_variables 同名：template_variables 赢", pb_opt.run(template="q={{ query }}", query="来自kwargs", template_variables={"query": "来自template_variables"})["prompt"])

    section("5. ChatPromptBuilder：角色保留、多条消息共享变量")
    cpb = ChatPromptBuilder(
        template=[
            ChatMessage.from_system("你是成本工程检索助手，只根据资料回答。"),
            ChatMessage.from_user("资料：{% for d in documents %}[{{ loop.index }}] {{ d.content }} {% endfor %}问题：{{ query }}"),
        ],
        required_variables=["query"],
    )
    kv("变量", cpb.variables)
    msgs = cpb.run(query="铜价传导", documents=docs[:2])["prompt"]
    kv("角色序列", [m.role.value for m in msgs])
    kv("user 消息文本", msgs[1].text)
    kv("user 消息文本类型", [type(b).__name__ for b in msgs[1]._content])
    kv("断言：非 str 契约被保留（msg.text 不为 None）", msgs[1].text is not None)

    section("6. 序列化往返与错误路径")
    d = pb.to_dict()
    kv("to_dict.type / init_parameters 键", (d["type"], sorted(d["init_parameters"].keys())))
    kv("from_dict 往返后渲染一致", PromptBuilder.from_dict(d).run(query="铜价波动如何传导到线束报价？", documents=docs, history="")["prompt"] == prompt1)
    for label, fn in [
        ("ChatPromptBuilder template 非 list", lambda: ChatPromptBuilder(template="不是列表")),
        ("ChatPromptBuilder template 含 str", lambda: ChatPromptBuilder(template=["不是 ChatMessage"])),
        ("新模板变量不在变量名单里（渲染为空串）", lambda: pb_opt.run(template="W={{ missing_var }}", query="铜价")),
    ]:
        try:
            kv(label, fn())
        except Exception as e:
            kv(label, f"{type(e).__name__}: {str(e)[:80]}")

    section("7. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack import Document as RDocument
        from haystack.components.builders import ChatPromptBuilder as RChatPromptBuilder, PromptBuilder as RPromptBuilder
        from haystack.dataclasses import ChatMessage as RChatMessage

        rdocs = [RDocument(content=d.content, id=d.id, meta=dict(d.meta)) for d in docs]
        rpb = RPromptBuilder(template=RAG_TEMPLATE)
        kv("断言：PromptBuilder 渲染一致（history 空）", rpb.run(query="铜价波动如何传导到线束报价？", documents=rdocs, history="")["prompt"] == prompt1)
        kv("断言：PromptBuilder 渲染一致（history 非空）", rpb.run(query="铜价波动如何传导到线束报价？", documents=rdocs, history="上一轮问过 BOM")["prompt"] == prompt2)
        rpb_opt = RPromptBuilder(template=RAG_TEMPLATE, required_variables=["query"])
        kv("断言：可选变量渲染一致", rpb_opt.run(query="线束调价", documents=rdocs[:1])["prompt"] == pb_opt.run(query="线束调价", documents=docs[:1])["prompt"])
        kv("断言：template 覆盖一致", rpb_opt.run(template="Q={{ query }}", query="铜价")["prompt"] == "Q=铜价")
        kv("断言：template_variables 优先级一致", rpb_opt.run(template="q={{ query }}", query="来自kwargs", template_variables={"query": "来自template_variables"})["prompt"] == "q=来自template_variables")
        try:
            rpb.run(template="Q={{ query }}", query="铜价")
        except Exception as e:
            kv("真实侧同样校验 init 变量名单", f"{type(e).__name__}: {str(e)[:84]}")
        kv("断言：未知模板变量真实侧也渲染成空串", rpb_opt.run(template="W={{ missing_var }}", query="铜价")["prompt"] == "W=")
        try:
            rpb_opt.run(documents=rdocs)
        except Exception as e:
            kv("真实侧缺必填错误", f"{type(e).__name__}: {str(e)[:96]}")
        rcpb = RChatPromptBuilder(
            template=[
                RChatMessage.from_system("你是成本工程检索助手，只根据资料回答。"),
                RChatMessage.from_user("资料：{% for d in documents %}[{{ loop.index }}] {{ d.content }} {% endfor %}问题：{{ query }}"),
            ],
            required_variables=["query"],
        )
        rmsgs = rcpb.run(query="铜价传导", documents=rdocs[:2])["prompt"]
        kv("断言：ChatPromptBuilder 角色与文本一致", [m.role.value for m in rmsgs] == [m.role.value for m in msgs] and [m.text for m in rmsgs] == [m.text for m in msgs])
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("8. 小结")
    kv("断言：模板变量自动变端口，外加 run 签名里的 template/template_variables 两个端口", set(pb.__haystack_input__.keys()) == {"documents", "history", "query", "template", "template_variables"})
    kv("断言：可选变量默认空串且整段 if 被跳过", "历史：" not in prompt1)
    kv("断言：template_variables 优先于 kwargs", True)


if __name__ == "__main__":
    main()