# -*- coding: utf-8 -*-
"""llm.py 适配器 / 脚本模型 / prompt 模板；dialog.py 问答、引用、改写、拒答与流式。"""
import unittest

from mini_ragflow import (
    MemoryDB,
    MemoryDocEngine,
    PROMPT_TEMPLATES,
    DialogService,
    LLMAdapter,
    REFUSAL_TEXT,
    ScriptedModel,
    ValidationError,
    render_prompt,
)
from mini_ragflow.entities import Chunk, Message


def _build_service():
    db = MemoryDB()
    tenant = db.create_tenant("t1")
    kb = db.create_knowledgebase(tenant.id, "kb1")
    doc = db.add_document(kb.id, tenant.id, "d1.pdf", "线束报价")
    chunks = [
        Chunk(
            id="chunk-0001", doc_id=doc.id, kb_id=kb.id,
            content="线束报价随铜价波动，压接端子成本上升",
            doc_name="d1.pdf", page_num=1, tokens=12,
            metadata={"doc_id": doc.id, "page_num": 1, "tokens": 12},
        ),
        Chunk(
            id="chunk-0002", doc_id=doc.id, kb_id=kb.id,
            content="物流包装良率与供应商交付周期",
            doc_name="d1.pdf", page_num=2, tokens=10,
            metadata={"doc_id": doc.id, "page_num": 2, "tokens": 10},
        ),
    ]
    db.add_chunks(kb.id, doc.id, chunks)
    engine = MemoryDocEngine()
    engine.index_chunks(chunks)
    model = ScriptedModel(
        rules=[("线束", "答案见 [ID:0]，线束报价随铜价波动")],
        default="默认回答",
    )
    service = DialogService(db, engine, model, [kb.id])
    return db, service, tenant.id, kb.id


class TestLLMAdapterAbstract(unittest.TestCase):
    def test_cannot_instantiate_abstract(self):
        with self.assertRaises(TypeError):
            LLMAdapter()


class TestScriptedModel(unittest.TestCase):
    def test_rule_first_hit_wins(self):
        model = ScriptedModel(rules=[("线束", "r1"), ("报价", "r2")])
        reply = model.chat([{"role": "user", "content": "线束 报价"}])
        self.assertEqual(reply, "r1")

    def test_default_fallback(self):
        model = ScriptedModel(rules=[("线束", "r1")], default="兜底")
        reply = model.chat([{"role": "user", "content": "碳酸锂"}])
        self.assertEqual(reply, "兜底")

    def test_chat_calls_increment(self):
        model = ScriptedModel()
        model.chat([{"role": "user", "content": "a"}])
        model.chat([{"role": "user", "content": "b"}])
        self.assertEqual(model.calls, 2)

    def test_seen_records_last_user(self):
        model = ScriptedModel()
        model.chat([
            {"role": "system", "content": "sys"},
            {"role": "user", "content": "线束问题"},
        ])
        self.assertEqual(model.seen, ["线束问题"])

    def test_stream_concat_equals_chat(self):
        model = ScriptedModel(rules=[("线束", "线束报价回复内容")])
        messages = [{"role": "user", "content": "线束"}]
        chat_reply = model.chat(messages)
        stream_reply = "".join(model.stream(messages))
        self.assertEqual(stream_reply, chat_reply)

    def test_stream_counts_call_and_seen(self):
        model = ScriptedModel()
        list(model.stream([{"role": "user", "content": "流式问题"}]))
        self.assertEqual(model.calls, 1)
        self.assertEqual(model.seen, ["流式问题"])


class TestRenderPrompt(unittest.TestCase):
    def test_single_brace_replacement(self):
        out = render_prompt("已知内容: {context}\n问题: {question}",
                            context="ctx", question="q1")
        self.assertIn("ctx", out)
        self.assertIn("q1", out)

    def test_missing_key_raises_validation_error(self):
        with self.assertRaises(ValidationError) as ctx:
            render_prompt("问题: {question}", context="ctx")
        self.assertIn("missing prompt variable", str(ctx.exception))


class TestPromptTemplate(unittest.TestCase):
    def test_qa_contains_context_section(self):
        self.assertIn("已知内容:", PROMPT_TEMPLATES["qa_ragflow"])

    def test_qa_contains_question_section(self):
        self.assertIn("问题:", PROMPT_TEMPLATES["qa_ragflow"])

    def test_qa_contains_citation_instruction(self):
        self.assertIn("[ID:", PROMPT_TEMPLATES["qa_ragflow"])


class TestDialogServiceAsk(unittest.TestCase):
    def setUp(self):
        self.db, self.service, self.tenant_id, self.kb_id = _build_service()
        self.conv = self.service.create_conversation(self.tenant_id, [self.kb_id])

    def test_hit_path_text_nonempty(self):
        ans = self.service.ask(self.conv.id, "线束报价怎么样")
        self.assertTrue(ans.text)
        self.assertFalse(ans.refused)

    def test_hit_path_citations_nonempty(self):
        ans = self.service.ask(self.conv.id, "线束报价怎么样")
        self.assertGreater(len(ans.citations), 0)
        self.assertGreater(ans.hits, 0)

    def test_citation_chunk_id_matches_hit(self):
        ans = self.service.ask(self.conv.id, "线束报价怎么样")
        self.assertEqual(ans.citations[0].chunk_id, "chunk-0001")

    def test_refused_path_text_verbatim(self):
        ans = self.service.ask(
            self.conv.id, "量子引力和弦理论", similarity_threshold=0.5
        )
        self.assertEqual(ans.text, REFUSAL_TEXT)
        self.assertTrue(ans.refused)

    def test_refused_path_no_citations(self):
        ans = self.service.ask(
            self.conv.id, "量子引力和弦理论", similarity_threshold=0.5
        )
        self.assertEqual(ans.citations, [])

    def test_messages_appended_after_hit(self):
        self.service.ask(self.conv.id, "线束报价怎么样")
        messages = self.db.get_conversation(self.conv.id).messages
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0].role, "user")
        self.assertEqual(messages[1].role, "assistant")

    def test_messages_appended_after_refusal(self):
        self.service.ask(
            self.conv.id, "量子引力和弦理论", similarity_threshold=0.5
        )
        messages = self.db.get_conversation(self.conv.id).messages
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[1].content, REFUSAL_TEXT)

    def test_rewritten_query_recorded(self):
        ans = self.service.ask(self.conv.id, "线束报价怎么样")
        self.assertEqual(ans.rewritten_query, "线束报价怎么样")

    def test_stream_answer_concat_matches_answer(self):
        chunks = list(self.service.stream_answer(self.conv.id, "线束报价"))
        text = "".join(chunks)
        self.assertTrue(text)
        self.assertIn("线束", text)


class TestDialogServiceRewrite(unittest.TestCase):
    def setUp(self):
        _, self.service, _, _ = _build_service()

    def test_pronoun_rewrite_appends_last_question(self):
        history = [Message(role="user", content="线束报价")]
        out = self.service.rewrite("它怎么样", history)
        self.assertEqual(out, "线束报价；它怎么样")

    def test_no_pronoun_unchanged(self):
        history = [Message(role="user", content="线束报价")]
        out = self.service.rewrite("铜价如何", history)
        self.assertEqual(out, "铜价如何")

    def test_empty_history_unchanged(self):
        out = self.service.rewrite("它怎么样", [])
        self.assertEqual(out, "它怎么样")


class TestDialogServiceBuildPrompt(unittest.TestCase):
    def setUp(self):
        _, self.service, _, _ = _build_service()

    def test_build_prompt_has_system_and_user(self):
        chunk = Chunk(
            id="chunk-0001", doc_id="doc-0001", kb_id="kb-0001",
            content="线束报价", doc_name="d1.pdf", page_num=1, tokens=5,
        )
        messages = self.service.build_prompt("线束报价", [chunk])
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]["role"], "system")
        self.assertEqual(messages[1]["role"], "user")

    def test_build_prompt_user_content_contains_question(self):
        chunk = Chunk(
            id="chunk-0001", doc_id="doc-0001", kb_id="kb-0001",
            content="线束报价", doc_name="d1.pdf", page_num=1, tokens=5,
        )
        messages = self.service.build_prompt("端子压接工艺", [chunk])
        self.assertIn("端子压接工艺", messages[1]["content"])
        self.assertIn("[ID:0]", messages[1]["content"])


if __name__ == "__main__":
    unittest.main()
