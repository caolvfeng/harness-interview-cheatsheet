# -*- coding: utf-8 -*-
"""第 11 章 RAG 问答模式 —— 会话与消息落库、追问改写、多轮上下文拼装、逐轮回答。

真实锚点：
- 会话结构：``internal/types/session.go#L89-L115``；
- 消息结构与角色：``internal/types/message.go#L473-L520``；
- 历史加载：``internal/application/service/chat_pipeline/load_history.go#L32-L45``；
- 历史合并：``internal/application/service/chat_pipeline/merge_history.go#L22-L40``。
mini 模块：mini_weknora/{dialog,retrieval}.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S


def main() -> None:
    fx = S.build_fixture()
    rag = S.make_rag_service(fx.store, fx.index, fx.embedder)
    sess = rag.create_session(fx.tenant.id, fx.contributor.id, [fx.kb.id], "多轮咨询")

    print(S.section("11.1 第一轮：明确问题"))
    first = rag.ask(fx.tenant.id, sess.id, "住宿费标准是多少")
    print(S.kv("answer", first["answer"]))
    print(S.kv("refused", first["refused"]))

    print(S.section("11.2 追问改写（结合历史消解省略）"))
    followup = rag.rewrite_followup("那餐补呢", [
        {"role": "user", "content": "住宿费标准是多少"},
        {"role": "assistant", "content": first["answer"]},
    ])
    print(S.kv("rewritten", followup))

    print(S.section("11.3 第二轮：带多轮上下文回答"))
    second = rag.ask(fx.tenant.id, sess.id, "那餐补呢")
    print(S.kv("answer", second["answer"]))
    print(S.kv("citations", second["citations"]))
    print(S.kv("used_chunks", second["used_chunks"]))
    print(S.kv("query_plan", second["query_plan"]))

    print(S.section("11.4 第三轮：继续追问时限"))
    third = rag.ask(fx.tenant.id, sess.id, "报销时限呢")
    print(S.kv("answer", third["answer"]))
    print(S.kv("citations", third["citations"]))
    print(S.kv("used_chunks", third["used_chunks"]))

    print(S.section("11.5 会话历史消息（user/assistant 落库）"))
    history = fx.store.list_messages(fx.tenant.id, sess.id)
    print(S.kv("session", {"id": sess.id, "title": sess.session.title, "message_count": len(history)}))
    print(S.kv("messages", [
        {"role": m.role, "content": m.content, "citation_count": len(m.citations)}
        for m in history
    ]))
    print(S.kv("turn_summary", {"rounds": 3, "assistant_messages": sum(1 for m in history if m.role == "assistant")}))
    print(S.kv("note", "mini 改写仅命中固定代词表才结合历史；历史加载/合并见 load_history.go#L32-L45"))


if __name__ == "__main__":
    main()
