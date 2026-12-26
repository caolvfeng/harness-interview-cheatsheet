# -*- coding: utf-8 -*-
"""errors.py 异常族、entities.py 枚举、领域对象默认值与主键生成。"""
import unittest

from mini_ragflow.entities import (
    FIXED_TIME,
    Chunk,
    Conversation,
    Document,
    Knowledgebase,
    Message,
    ModelConfig,
    ParserType,
    Task,
    TaskStatus,
    Tenant,
    new_id,
    parser_type_value,
)
from mini_ragflow.errors import (
    ConfigError,
    NotFoundError,
    ParseError,
    PermissionDeniedError,
    RagFlowError,
    RetrievalError,
    SecurityError,
    TaskStateError,
    ValidationError,
    WorkflowError,
)


class TestErrorHierarchy(unittest.TestCase):
    SUBCLASSES = [
        (ValidationError, "validation_error"),
        (NotFoundError, "not_found"),
        (PermissionDeniedError, "permission_denied"),
        (TaskStateError, "task_state_error"),
        (ParseError, "parse_error"),
        (RetrievalError, "retrieval_error"),
        (SecurityError, "security_error"),
        (WorkflowError, "workflow_error"),
        (ConfigError, "config_error"),
    ]

    def test_root_is_exception(self):
        self.assertTrue(issubclass(RagFlowError, Exception))

    def test_nine_subclasses_inherit_root(self):
        for cls, _ in self.SUBCLASSES:
            self.assertTrue(issubclass(cls, RagFlowError), cls.__name__)
            self.assertIsNot(cls, RagFlowError)

    def test_subclass_code_values(self):
        for cls, code in self.SUBCLASSES:
            self.assertEqual(cls.code, code)
            self.assertEqual(cls("x").code, code)

    def test_root_default_code(self):
        self.assertEqual(RagFlowError.code, "ragflow_error")

    def test_root_message_and_custom_code(self):
        err = RagFlowError("boom", code="custom")
        self.assertEqual(err.message, "boom")
        self.assertEqual(str(err), "boom")
        self.assertEqual(err.code, "custom")

    def test_all_errors_are_catchable_as_root(self):
        for cls, _ in self.SUBCLASSES:
            err = cls("msg")
            self.assertIsInstance(err, RagFlowError)
            with self.assertRaises(RagFlowError):
                raise err


class TestTaskStatus(unittest.TestCase):
    def test_five_values(self):
        self.assertEqual(TaskStatus.UNSTART.value, "0")
        self.assertEqual(TaskStatus.RUNNING.value, "1")
        self.assertEqual(TaskStatus.CANCEL.value, "2")
        self.assertEqual(TaskStatus.DONE.value, "3")
        self.assertEqual(TaskStatus.FAIL.value, "4")

    def test_enum_order(self):
        members = list(TaskStatus)
        self.assertEqual(
            members,
            [TaskStatus.UNSTART, TaskStatus.RUNNING, TaskStatus.CANCEL,
             TaskStatus.DONE, TaskStatus.FAIL],
        )

    def test_member_count_and_value_type(self):
        self.assertEqual(len(list(TaskStatus)), 5)
        self.assertIsInstance(TaskStatus.UNSTART.value, str)


class TestParserType(unittest.TestCase):
    REQUIRED = {"naive", "qa", "manual", "table", "paper", "book", "laws", "one"}
    EXTRA = {"presentation", "picture", "audio", "email"}

    def test_required_values_present(self):
        values = {m.value for m in ParserType}
        self.assertTrue(self.REQUIRED.issubset(values))

    def test_extra_values_present(self):
        values = {m.value for m in ParserType}
        self.assertTrue(self.EXTRA.issubset(values))

    def test_parser_type_value_valid(self):
        self.assertEqual(parser_type_value("qa"), "qa")
        self.assertEqual(parser_type_value("naive"), "naive")

    def test_parser_type_value_invalid_raises(self):
        with self.assertRaises(ValidationError) as ctx:
            parser_type_value("not_a_parser")
        self.assertIn("unknown parser type", str(ctx.exception))
        self.assertIn("not_a_parser", str(ctx.exception))

    def test_presentation_not_present_spelling(self):
        values = {m.value for m in ParserType}
        self.assertIn("presentation", values)
        self.assertNotIn("present", values)


class TestNewId(unittest.TestCase):
    def test_format_and_zero_padding(self):
        self.assertEqual(new_id("kb", 1), "kb-0001")
        self.assertEqual(new_id("doc", 12), "doc-0012")
        self.assertEqual(new_id("task", 1234), "task-1234")

    def test_all_prefixes(self):
        self.assertEqual(new_id("chunk", 1), "chunk-0001")
        self.assertEqual(new_id("conv", 1), "conv-0001")
        self.assertEqual(new_id("msg", 1), "msg-0001")


class TestEntityDefaults(unittest.TestCase):
    def test_knowledgebase_defaults(self):
        kb = Knowledgebase(id="kb-0001", tenant_id="tenant-0001", name="成本库")
        self.assertEqual(kb.description, "")
        self.assertEqual(kb.chunk_method, "naive")
        self.assertEqual(kb.parser_config, {})
        self.assertEqual(kb.embedding_model, "bge-m3@local")
        self.assertEqual(kb.doc_num, 0)
        self.assertEqual(kb.chunk_num, 0)
        self.assertEqual(kb.token_num, 0)
        self.assertEqual(kb.create_time, FIXED_TIME)

    def test_document_defaults(self):
        doc = Document(id="doc-0001", kb_id="kb-0001", tenant_id="tenant-0001", name="a.pdf")
        self.assertEqual(doc.type, "pdf")
        self.assertEqual(doc.size, 0)
        self.assertEqual(doc.location, "")
        self.assertEqual(doc.parser_id, "naive")
        self.assertEqual(doc.parser_config, {})
        self.assertEqual(doc.status, TaskStatus.UNSTART.value)
        self.assertEqual(doc.chunk_count, 0)
        self.assertEqual(doc.token_count, 0)
        self.assertEqual(doc.progress, 0.0)
        self.assertEqual(doc.progress_msg, "")
        self.assertEqual(doc.run, "0")
        self.assertEqual(doc.create_time, FIXED_TIME)

    def test_task_defaults(self):
        task = Task(id="task-0001", doc_id="doc-0001")
        self.assertEqual(task.task_type, "")
        self.assertEqual(task.from_page, 0)
        self.assertEqual(task.to_page, 100000000)
        self.assertEqual(task.priority, 0)
        self.assertEqual(task.progress, 0.0)
        self.assertEqual(task.progress_msg, "")
        self.assertEqual(task.retry_count, 0)
        self.assertIsNone(task.begin_at)
        self.assertEqual(task.digest, "")
        self.assertEqual(task.chunk_ids, [])
        self.assertEqual(task.status, TaskStatus.UNSTART.value)

    def test_chunk_defaults(self):
        chunk = Chunk(id="chunk-0001", doc_id="doc-0001", kb_id="kb-0001", content="正文")
        self.assertEqual(chunk.content_with_weight, "")
        self.assertEqual(chunk.doc_name, "")
        self.assertEqual(chunk.page_num, 0)
        self.assertEqual(chunk.positions, [])
        self.assertEqual(chunk.tokens, 0)
        self.assertEqual(chunk.weight, 0.0)
        self.assertEqual(chunk.vector, [])
        self.assertEqual(chunk.metadata, {})
        self.assertEqual(chunk.title_path, "")
        self.assertTrue(chunk.available)

    def test_message_defaults(self):
        msg = Message(role="user", content="你好")
        self.assertEqual(msg.reference, [])

    def test_conversation_defaults(self):
        conv = Conversation(id="conv-0001", tenant_id="tenant-0001")
        self.assertEqual(conv.kb_ids, [])
        self.assertEqual(conv.dialog_id, "default")
        self.assertEqual(conv.messages, [])
        self.assertEqual(conv.variables, {})
        self.assertEqual(conv.create_time, FIXED_TIME)

    def test_model_config_defaults(self):
        cfg = ModelConfig(model_id="model-0001", provider="local", model_name="bge-m3")
        self.assertEqual(cfg.kind, "chat")
        self.assertEqual(cfg.api_key, "")
        self.assertEqual(cfg.base_url, "")
        self.assertEqual(cfg.version, "v1")
        self.assertTrue(cfg.enabled)

    def test_tenant_default(self):
        tenant = Tenant(id="tenant-0001", name="byd", api_key="sk-x")
        self.assertEqual(tenant.created_at, FIXED_TIME)

    def test_mutable_defaults_not_shared(self):
        kb1 = Knowledgebase(id="kb-0001", tenant_id="t", name="a")
        kb2 = Knowledgebase(id="kb-0002", tenant_id="t", name="b")
        self.assertIsNot(kb1.parser_config, kb2.parser_config)
        t1 = Task(id="task-0001", doc_id="d")
        t2 = Task(id="task-0002", doc_id="d")
        self.assertIsNot(t1.chunk_ids, t2.chunk_ids)


class TestModelMasked(unittest.TestCase):
    def test_masked_long_key(self):
        cfg = ModelConfig(model_id="m", provider="p", model_name="n", api_key="sk-abcdef1234")
        self.assertEqual(cfg.masked(), "sk-****1234")

    def test_masked_short_key_pads(self):
        cfg = ModelConfig(model_id="m", provider="p", model_name="n", api_key="ab")
        self.assertEqual(cfg.masked(), "sk-******ab")

    def test_masked_empty_key(self):
        cfg = ModelConfig(model_id="m", provider="p", model_name="n")
        self.assertEqual(cfg.masked(), "sk-********")


if __name__ == "__main__":
    unittest.main()
