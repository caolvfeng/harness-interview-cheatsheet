# -*- coding: utf-8 -*-
"""第 8 章 对话服务：建会话、ask 命中回答、低分拒答、历史追加、流式拼接。

演示 ``DialogService.ask`` 命中检索后返回 text/citations/refused/hits/rewritten_query；
分数低于阈值时走 ``REFUSAL_TEXT`` 拒答；每轮把 question/answer 追加进
conversation.messages；``stream_answer`` 逐段拼接结果与完整回答一致。

真实锚点：internal/service/chat_channel.go: NewChatChannelService（commit 229eb4dc）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S  # noqa: E402
from mini_ragflow import DialogService, REFUSAL_TEXT, ScriptedModel  # noqa: E402


def main() -> None:
    fx = S.build_fixture()
    model = ScriptedModel(
        rules=[("铜价", "线束单价随铜价联动调整 [ID:0]"), ("报价", "报价差异来自良率假设 [ID:0]")],
        default="兜底答复 [ID:0]",
    )
    svc = DialogService(fx.db, fx.engine, model, kb_ids=[fx.kb.id])

    # ── 1. 命中回答：answer 字段与引用 ──────────────────────────────────
    conv = svc.create_conversation(fx.tenant.id, [fx.kb.id])
    print(S.section("ask 命中回答"))
    ans = svc.ask(conv.id, "铜价如何影响线束单价", top_k=5, similarity_threshold=0.15)
    print(S.kv("question", ans.question))
    print(S.kv("text", ans.text))
    print(S.kv("refused", ans.refused))
    print(S.kv("hits", ans.hits))
    print(S.kv("rewritten_query", ans.rewritten_query))
    citations = [
        {"chunk_id": c.chunk_id, "doc_name": c.doc_name, "page_num": c.page_num,
         "score": round(c.score, 4)}
        for c in ans.citations
    ]
    print(S.kv("citations", citations))

    print(S.section("会话历史追加"))
    print(S.kv("messages", [{"role": m.role, "content": m.content} for m in conv.messages]))
    print(S.kv("message_count", len(conv.messages)))

    # ── 2. 低分拒答：调高阈值，无关问题命中分不足阈值 ────────────────────
    print(S.section("低分拒答"))
    refuse = svc.ask(conv.id, "量子纠缠 超导", top_k=5, similarity_threshold=0.5)
    print(S.kv("refused", refuse.refused))
    print(S.kv("text_is_refusal", refuse.text == REFUSAL_TEXT))
    print(S.kv("text", refuse.text))
    print(S.kv("citations_empty", refuse.citations == []))
    print(S.kv("hits", refuse.hits))
    print(S.kv("message_count_after_refusal", len(conv.messages)))

    # ── 3. 流式拼接：stream_answer 拼接 == 完整回答 ──────────────────────
    print(S.section("stream_answer 拼接"))
    conv2 = svc.create_conversation(fx.tenant.id, [fx.kb.id])
    streamed = "".join(svc.stream_answer(conv2.id, "铜价如何影响线束单价", top_k=5,
                                         similarity_threshold=0.15))
    full = svc.ask(conv2.id, "铜价如何影响线束单价", top_k=5, similarity_threshold=0.15)
    print(S.kv("streamed", streamed))
    print(S.kv("full", full.text))
    print(S.kv("stream_equal_full", streamed == full.text))


if __name__ == "__main__":
    main()
