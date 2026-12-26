# -*- coding: utf-8 -*-
"""tests/test_10_real_parity.py

真实侧对照测试（仅在装有 llama-index-core 0.14.27 的 .venv 解释器下真跑；
默认解释器无第三方包时整文件 SKIP）。

覆盖：
  - DeterministicEmbedding(16)（真实侧）vs mini MockEmbedding(16) 逐位一致
  - 6 段 COST_CORPUS + SentenceSplitter(chunk_size=96, chunk_overlap=16) 建索引后，
    top3 检索分数 4 位小数一致
  - mini ``__all__`` 中具备真实对应的符号在真实侧模块均存在
  - ``llama_index.core.__version__ == "0.14.27"``；真实 ``Workflow.__module__ == "workflows.workflow"``

对应真实源码（llama-index-core 0.14.27，路径相对 ``llama-index-core/llama_index/core/``）：
  - base/embeddings/base.py / indices/vector_store/base.py / node_parser/text/sentence.py
  - 各模块路径见本文件 ``_REAL_MODULE`` 映射。

对应 mini 模块：``mini_llamaindex`` 顶层导出（§22）。
"""
from __future__ import annotations

import importlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mini_llamaindex import (  # noqa: E402
    Document,
    MockEmbedding,
    SentenceSplitter,
    VectorStoreIndex,
)
import mini_llamaindex  # noqa: E402


def _real_available() -> bool:
    try:
        import llama_index.core  # noqa: F401
        return True
    except Exception:
        return False


REAL = _real_available()

# mini 符号 -> 真实侧模块路径（具备真实对应）。
_REAL_MODULE: dict[str, str] = {
    # 组成 1 schema
    "Document": "llama_index.core.schema",
    "TextNode": "llama_index.core.schema",
    "Node": "llama_index.core.schema",
    "BaseNode": "llama_index.core.schema",
    "NodeRelationship": "llama_index.core.schema",
    "RelatedNodeInfo": "llama_index.core.schema",
    "NodeWithScore": "llama_index.core.schema",
    "QueryBundle": "llama_index.core.schema",
    # 组成 3 prompts / llms
    "PromptTemplate": "llama_index.core.prompts",
    "ChatMessage": "llama_index.core.base.llms.types",
    "CompletionResponse": "llama_index.core.base.llms.types",
    "ChatResponse": "llama_index.core.base.llms.types",
    "LLM": "llama_index.core.llms.llm",
    # 组成 4–5 embeddings / settings / readers
    "BaseEmbedding": "llama_index.core.base.embeddings.base",
    "Settings": "llama_index.core.settings",
    "BaseReader": "llama_index.core.readers.base",
    "StringIterableReader": "llama_index.core.readers",
    "SimpleDirectoryReader": "llama_index.core.readers",
    # 组成 2 splitters / ingestion
    "SentenceSplitter": "llama_index.core.node_parser",
    "SentenceWindowNodeParser": "llama_index.core.node_parser",
    "HierarchicalNodeParser": "llama_index.core.node_parser",
    "get_leaf_nodes": "llama_index.core.node_parser",
    "IngestionPipeline": "llama_index.core.ingestion",
    "DocstoreStrategy": "llama_index.core.ingestion",
    # 组成 4 stores / filters
    "MetadataFilter": "llama_index.core.vector_stores.types",
    "MetadataFilters": "llama_index.core.vector_stores.types",
    "FilterOperator": "llama_index.core.vector_stores.types",
    "SimpleKVStore": "llama_index.core.storage.kvstore.simple_kvstore",
    "SimpleDocumentStore": "llama_index.core.storage.docstore.simple_docstore",
    "SimpleIndexStore": "llama_index.core.storage.index_store.simple_index_store",
    "SimpleVectorStore": "llama_index.core.vector_stores.simple",
    "StorageContext": "llama_index.core.storage.storage_context",
    # 组成 4 indices
    "IndexDict": "llama_index.core.indices.vector_store.base",
    "VectorStoreIndex": "llama_index.core.indices.vector_store.base",
    "SummaryIndex": "llama_index.core.indices.list.base",
    "KeywordTableIndex": "llama_index.core.indices.keyword_table.base",
    # 组成 6 retrievers
    "BaseRetriever": "llama_index.core.indices.base_retriever",
    "VectorIndexRetriever": "llama_index.core.indices.vector_store.retrievers.retriever",
    "SummaryIndexRetriever": "llama_index.core.indices.list.retrievers",
    "KeywordTableRetriever": (
        "llama_index.core.indices.keyword_table.retrievers",
        "KeywordTableSimpleRetriever",
    ),
    "RouterRetriever": "llama_index.core.retrievers",
    "QueryFusionRetriever": "llama_index.core.retrievers",
    "AutoMergingRetriever": "llama_index.core.retrievers",
    "RecursiveRetriever": "llama_index.core.retrievers",
    "LLMSingleSelector": "llama_index.core.selectors",
    # 组成 8 postprocessors
    "SimilarityPostprocessor": "llama_index.core.postprocessor",
    "KeywordNodePostprocessor": "llama_index.core.postprocessor",
    "MetadataReplacementPostProcessor": "llama_index.core.postprocessor",
    "LLMRerank": "llama_index.core.postprocessor",
    # 组成 7 query transform / engines
    "HyDEQueryTransform": "llama_index.core.indices.query.query_transform",
    "TransformQueryEngine": "llama_index.core.query_engine.transform_query_engine",
    "SubQuestionQueryEngine": "llama_index.core.query_engine.sub_question_query_engine",
    # 组成 9 synthesize
    "Response": "llama_index.core.base.response.schema",
    "PromptHelper": "llama_index.core.indices.prompt_helper",
    "get_response_synthesizer": "llama_index.core.response_synthesizers",
    "RetrieverQueryEngine": "llama_index.core.query_engine.retriever_query_engine",
    # 组成 10 memory / chat engine
    "ChatMemoryBuffer": "llama_index.core.memory.chat_memory_buffer",
    "ChatSummaryMemoryBuffer": "llama_index.core.memory",
    "SimpleComposableMemory": "llama_index.core.memory",
    "SimpleChatStore": "llama_index.core.storage.chat_store",
    "BaseChatEngine": "llama_index.core.chat_engine.types",
    "SimpleChatEngine": "llama_index.core.chat_engine",
    "CondenseQuestionChatEngine": "llama_index.core.chat_engine",
    "ContextChatEngine": "llama_index.core.chat_engine",
    # 组成 11 tools
    "ToolMetadata": "llama_index.core.tools.types",
    "ToolOutput": "llama_index.core.tools.types",
    "BaseTool": "llama_index.core.tools.types",
    "FunctionTool": "llama_index.core.tools.function_tool",
    "QueryEngineTool": "llama_index.core.tools",
    "RetrieverTool": "llama_index.core.tools",
    # 组成 12 workflow / agents
    "Event": "llama_index.core.workflow",
    "StartEvent": "llama_index.core.workflow",
    "StopEvent": "llama_index.core.workflow",
    "Context": "llama_index.core.workflow",
    "Workflow": "llama_index.core.workflow",
    "ReActAgent": "llama_index.core.agent.workflow.react_agent",
    "ReActOutputParser": "llama_index.core.agent.react.output_parser",
    "FunctionAgent": "llama_index.core.agent.workflow.function_agent",
    "AgentWorkflow": "llama_index.core.agent.workflow.multi_agent_workflow",
    # 组成 12 evaluation
    "FaithfulnessEvaluator": "llama_index.core.evaluation",
    "RelevancyEvaluator": "llama_index.core.evaluation",
    "RetrieverEvaluator": "llama_index.core.evaluation",
}

# mini 专用、真实侧无对应（离线脚本/观测桩/协议抽象），不参与存在性对照。
_EXEMPT = {
    "ScriptedLLM", "MockLLM", "count_tokens", "MockEmbedding", "hashed_embedding",
    "cosine_similarity", "IngestionCache", "BaseNodePostprocessor", "BaseQueryTransform",
    "ScriptedFunctionLLM", "step", "WorkflowRuntimeError", "Span", "EventHandler",
    "Dispatcher", "get_dispatcher", "reset_dispatcher", "InMemorySpanHandler",
    "apply_postprocessors",
}


@unittest.skipUnless(REAL, "需要 .venv 里的 llama-index-core")
class TestRealParity(unittest.TestCase):

    def test_real_version(self):
        import llama_index.core as core
        self.assertEqual(core.__version__, "0.14.27")

    def test_real_workflow_module(self):
        from llama_index.core.workflow import Workflow
        self.assertEqual(Workflow.__module__, "workflows.workflow")

    def test_embedding_bitwise_equal(self):
        from demos._support import DeterministicEmbedding

        real_emb = DeterministicEmbedding(16)
        mini_emb = MockEmbedding(16)
        texts = [
            "线束选型：铜价每上涨 10%，低压线束单价上浮 4% 到 6%。",
            "铝合金冲压件比钢板件轻 30%，材料单价高约 20%。",
            "比价前先对齐料号、税费与年降条款。",
            "线束 铜价 调价",
        ]
        for text in texts:
            self.assertEqual(
                real_emb.get_text_embedding(text),
                mini_emb.get_text_embedding(text),
                f"向量不一致：{text}",
            )

    def test_top3_scores_parity(self):
        from demos._support import COST_CORPUS, DeterministicEmbedding
        from llama_index.core import Document as RDocument, VectorStoreIndex as RIndex
        from llama_index.core.node_parser import SentenceSplitter as RSplitter

        docs = [
            {"text": x["text"], "metadata": {"id": x["id"], "cat": x["cat"]}}
            for x in COST_CORPUS
        ]
        # 真实侧索引
        real_docs = [RDocument(text=x["text"], metadata=x["metadata"]) for x in docs]
        real_index = RIndex.from_documents(
            real_docs,
            transformations=[RSplitter(chunk_size=96, chunk_overlap=16)],
            embed_model=DeterministicEmbedding(16),
        )
        real_hits = real_index.as_retriever(similarity_top_k=3).retrieve("线束 铜价 调价")

        # mini 侧索引
        mini_docs = [Document(text=x["text"], metadata=x["metadata"]) for x in docs]
        mini_index = VectorStoreIndex.from_documents(
            mini_docs,
            transformations=[SentenceSplitter(chunk_size=96, chunk_overlap=16)],
            embed_model=MockEmbedding(16),
        )
        mini_hits = mini_index.as_retriever(similarity_top_k=3).retrieve("线束 铜价 调价")

        self.assertEqual(len(real_hits), len(mini_hits))
        for real_hit, mini_hit in zip(real_hits, mini_hits):
            self.assertAlmostEqual(real_hit.score, mini_hit.score, places=4)

    def test_minimal_symbols_exist_on_real_side(self):
        missing: list[str] = []
        for name in mini_llamaindex.__all__:
            if name in _EXEMPT:
                continue
            entry = _REAL_MODULE.get(name)
            if entry is None:
                missing.append(f"{name}: 未登记真实模块")
                continue
            if isinstance(entry, tuple):
                module_path, real_attr = entry
            else:
                module_path, real_attr = entry, name
            try:
                module = importlib.import_module(module_path)
                if not hasattr(module, real_attr):
                    missing.append(f"{name}: {module_path} 无此属性 {real_attr}")
            except Exception as exc:  # noqa: BLE001
                missing.append(f"{name}: {module_path} 导入失败 {exc!r}")
        self.assertEqual(missing, [])

    def test_all_all_names_classified(self):
        """__all__ 中每个名字要么已登记真实模块，要么列入豁免清单。"""
        unclassified = [
            name for name in mini_llamaindex.__all__
            if name not in _REAL_MODULE and name not in _EXEMPT
        ]
        self.assertEqual(unclassified, [])


if __name__ == "__main__":
    unittest.main()
