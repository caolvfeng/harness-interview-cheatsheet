# -*- coding: utf-8 -*-
"""第 11 章 多轮与改写：指代词追问拼回上一轮主题、无历史不改写、两轮消息增长与变量记录。

演示 ``DialogService.rewrite``：当前问题含「它/这个/那个/上述/呢」等指代词且历史
存在上一轮 user 问题时，把上一轮问题词拼回当前问题；无历史或无指代词时保持原样；
两轮对话后 conversation.messages 增长，variables 记录最近一轮主题。

真实锚点：internal/service/chat_pipeline.go: refine_multiturn（commit 229eb4dc）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S  # noqa: E402
from mini_ragflow import DialogService, Message, ScriptedModel  # noqa: E402


def main() -> None:
    fx = S.build_fixture()
    model = ScriptedModel(
        rules=[("铜价", "线束随铜价联动 [ID:0]"), ("报价", "报价按季度评审 [ID:0]")],
        default="兜底答复 [ID:0]",
    )
    svc = DialogService(fx.db, fx.engine, model, kb_ids=[fx.kb.id])

    # ── 1. 改写规则：无历史 / 无指代词 / 带指代词 ───────────────────────
    print(S.section("rewrite 改写规则"))
    bare = svc.rewrite("它怎么调价", [])
    print(S.kv("no_history", bare))

    history = [Message(role="user", content="线束选型和铜价联动"),
               Message(role="assistant", content="线束随铜价联动 [ID:0]")]
    pronoun = svc.rewrite("它的报价多久调整一次", history)
    print(S.kv("pronoun_with_history", pronoun))

    plain = svc.rewrite("供应商年降条款怎么对齐", history)
    print(S.kv("plain_with_history", plain))

    # ── 2. 第一轮对话：消息数与变量记录 ─────────────────────────────────
    conv = svc.create_conversation(fx.tenant.id, [fx.kb.id])
    print(S.section("第一轮 ask"))
    ans1 = svc.ask(conv.id, "线束选型和铜价联动")
    conv.variables["last_question"] = ans1.question
    conv.variables["last_topic"] = "线束"
    print(S.kv("messages", [{"role": m.role, "content": m.content} for m in conv.messages]))
    print(S.kv("message_count", len(conv.messages)))
    print(S.kv("variables", conv.variables))

    # ── 3. 第二轮追问：指代词被改写，消息再追加两条 ─────────────────────
    print(S.section("第二轮追问 ask"))
    ans2 = svc.ask(conv.id, "它的报价多久调整一次")
    conv.variables["last_question"] = ans2.question
    print(S.kv("rewritten_query", ans2.rewritten_query))
    print(S.kv("text", ans2.text))
    print(S.kv("message_count", len(conv.messages)))
    print(S.kv("variables", conv.variables))
    print(S.kv("messages_grew_by_two", len(conv.messages) == 4))


if __name__ == "__main__":
    main()
