# -*- coding: utf-8 -*-
"""第 18 章 多轮状态：演示 Conversation 的 variables 与 messages 两类状态——
role / 内容 / reference 引用保存、append_message 增长、同租户多会话隔离，
以及跨租户读取知识库 / 文档时被 PermissionDeniedError 拒绝。

真实锚点：internal/entity/conversation_history.go（commit 229eb4dc，会话历史编解码）
与 internal/entity/api_for_conversation.go（会话 API 实体）；多轮上下文在
internal/service 对话服务中组装进 prompt。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S

from mini_ragflow import MemoryDB, Message, RagFlowError, PermissionDeniedError


def _message_brief(msg: Message) -> dict:
    return {"role": msg.role, "content": msg.content, "reference": msg.reference}


def _capture(fn) -> dict:
    try:
        fn()
        return {"raised": None}
    except RagFlowError as exc:
        return {"raised": type(exc).__name__, "message": str(exc)}


def main() -> None:
    db = MemoryDB()
    t1 = db.create_tenant("成本工程部")
    kb1 = db.create_knowledgebase(t1.id, "线束成本库")
    doc = db.add_document(kb1.id, t1.id, "d_harness",
                          "线束选型：铜价每上涨 10%，低压线束单价大约上涨 4% 到 6%。")

    conv_a = db.create_conversation(t1.id, [kb1.id], dialog_id="dialog-a")
    conv_b = db.create_conversation(t1.id, [kb1.id], dialog_id="dialog-b")

    print(S.section("会话变量 variables 写入与回读"))
    conv_a.variables["topic"] = "线束成本联动"
    conv_a.variables["round"] = 1
    print(S.kv("conv_a_variables", db.get_conversation(conv_a.id).variables))
    print(S.kv("conv_b_variables", db.get_conversation(conv_b.id).variables))

    print(S.section("消息追加：role / 内容 / reference 引用保存"))
    db.append_message(conv_a.id, Message(role="user", content="铜价上涨如何影响线束单价？"))
    db.append_message(conv_a.id, Message(
        role="assistant",
        content="铜价每涨 10%，低压线束单价约涨 4%–6%。",
        reference=[{"chunk_id": "chunk-0001", "doc_name": "d_harness"}]))
    db.append_message(conv_b.id, Message(role="user", content="铝合金件的轻量化收益如何？"))
    print(S.kv("conv_a_messages", [_message_brief(m) for m in db.get_conversation(conv_a.id).messages]))
    print(S.kv("conv_b_messages", [_message_brief(m) for m in db.get_conversation(conv_b.id).messages]))

    print(S.section("多会话隔离：A 的消息不出现在 B"))
    print(S.kv("conv_a_msg_count", len(db.get_conversation(conv_a.id).messages)))
    print(S.kv("conv_b_msg_count", len(db.get_conversation(conv_b.id).messages)))

    print(S.section("继续追加：消息数增长，引用随 assistant 消息保留"))
    db.append_message(conv_a.id, Message(role="user", content="那季度调价条款怎么评审？"))
    conv_a_latest = db.get_conversation(conv_a.id)
    print(S.kv("conv_a_msg_count_after", len(conv_a_latest.messages)))
    print(S.kv("last_assistant_reference", conv_a_latest.messages[1].reference))

    print(S.section("跨租户读取被拒"))
    t2 = db.create_tenant("外部供应商")
    db.create_knowledgebase(t2.id, "外部资料库")
    print(S.kv("cross_tenant_kb", _capture(lambda: db.get_knowledgebase(kb1.id, t2.id))))
    print(S.kv("cross_tenant_doc", _capture(lambda: db.get_document(doc.id, t2.id))))
    print(S.kv("permission_denied_type", PermissionDeniedError.__name__))


if __name__ == "__main__":
    main()
