"""mini_llamaindex —— 零第三方依赖的 LlamaIndex 教学内核（Python 3.12+ 标准库）。

与真实 ``llama-index-core 0.14.27`` 一一对照，按 RAG 的 12 个组成（而非真实仓库的
module 名）组织，共 21 个模块：

| 组成 | 模块 |
|---|---|
| 1 数据模型 | ``schema`` |
| 2 提示词模板 | ``prompts`` |
| 3 LLM 抽象与脚本化模型 | ``llms`` |
| 4 Embedding | ``embeddings`` |
| 5 全局配置 | ``settings`` |
| 6 数据读取 | ``readers`` |
| 7 切分与解析 | ``splitters`` |
| 8 索引与存储 | ``stores`` / ``indices`` |
| 9 检索与路由 | ``retrievers`` |
| 10 后处理 | ``postprocessors`` |
| 11 查询变换与合成 | ``query`` / ``synthesize`` |
| 12 对话 / 工具 / 工作流 / 代理 / 可观测 / 评测 | ``memory`` / ``chat_engine`` / ``tools`` / ``workflow`` / ``agents`` / ``observability`` / ``evaluation`` |

用法：demo 只从顶层 ``mini_llamaindex`` 导入（见 ``docs/mini_api.md`` §22）。
"""
from __future__ import annotations

from .agents import (
    AgentWorkflow,
    FunctionAgent,
    ReActAgent,
    ReActOutputParser,
    ScriptedFunctionLLM,
)
from .chat_engine import (
    BaseChatEngine,
    CondenseQuestionChatEngine,
    ContextChatEngine,
    SimpleChatEngine,
)
from .embeddings import (
    BaseEmbedding,
    MockEmbedding,
    cosine_similarity,
    hashed_embedding,
)
from .evaluation import (
    FaithfulnessEvaluator,
    RelevancyEvaluator,
    RetrieverEvaluator,
)
from .indices import (
    IndexDict,
    KeywordTableIndex,
    SummaryIndex,
    VectorStoreIndex,
)
from .ingestion import (
    DocstoreStrategy,
    IngestionCache,
    IngestionPipeline,
)
from .llms import (
    ChatMessage,
    ChatResponse,
    CompletionResponse,
    LLM,
    MockLLM,
    ScriptedLLM,
    count_tokens,
)
from .memory import (
    ChatMemoryBuffer,
    ChatSummaryMemoryBuffer,
    SimpleChatStore,
    SimpleComposableMemory,
)
from .observability import (
    Dispatcher,
    EventHandler,
    InMemorySpanHandler,
    Span,
    get_dispatcher,
    reset_dispatcher,
)
from .postprocessors import (
    BaseNodePostprocessor,
    KeywordNodePostprocessor,
    LLMRerank,
    MetadataReplacementPostProcessor,
    SimilarityPostprocessor,
    apply_postprocessors,
)
from .prompts import PromptTemplate
from .query import (
    BaseQueryTransform,
    HyDEQueryTransform,
    SubQuestionQueryEngine,
    TransformQueryEngine,
)
from .readers import (
    BaseReader,
    SimpleDirectoryReader,
    StringIterableReader,
)
from .retrievers import (
    AutoMergingRetriever,
    BaseRetriever,
    KeywordTableRetriever,
    LLMSingleSelector,
    QueryFusionRetriever,
    RecursiveRetriever,
    RouterRetriever,
    SummaryIndexRetriever,
    VectorIndexRetriever,
)
from .schema import (
    BaseNode,
    Document,
    Node,
    NodeRelationship,
    NodeWithScore,
    QueryBundle,
    RelatedNodeInfo,
    TextNode,
)
from .settings import Settings
from .splitters import (
    HierarchicalNodeParser,
    SentenceSplitter,
    SentenceWindowNodeParser,
    get_leaf_nodes,
)
from .stores import (
    FilterOperator,
    MetadataFilter,
    MetadataFilters,
    SimpleDocumentStore,
    SimpleIndexStore,
    SimpleKVStore,
    SimpleVectorStore,
    StorageContext,
)
from .synthesize import (
    PromptHelper,
    Response,
    RetrieverQueryEngine,
    get_response_synthesizer,
)
from .tools import (
    BaseTool,
    FunctionTool,
    QueryEngineTool,
    RetrieverTool,
    ToolMetadata,
    ToolOutput,
)
from .workflow import (
    Context,
    Event,
    StartEvent,
    StopEvent,
    Workflow,
    WorkflowRuntimeError,
    step,
)

__version__ = "0.1.0"

__all__ = [
    # 1 schema
    "Document", "TextNode", "Node", "BaseNode", "NodeRelationship", "RelatedNodeInfo",
    "NodeWithScore", "QueryBundle",
    # 2 prompts
    "PromptTemplate",
    # 3 llms
    "ChatMessage", "CompletionResponse", "ChatResponse", "LLM", "ScriptedLLM", "MockLLM",
    "count_tokens",
    # 4 embeddings
    "BaseEmbedding", "MockEmbedding", "hashed_embedding", "cosine_similarity",
    # 5 settings
    "Settings",
    # 6 readers
    "BaseReader", "StringIterableReader", "SimpleDirectoryReader",
    # 7 splitters
    "SentenceSplitter", "SentenceWindowNodeParser", "HierarchicalNodeParser",
    "get_leaf_nodes",
    # 8 ingestion + stores + indices
    "IngestionPipeline", "IngestionCache", "DocstoreStrategy",
    "MetadataFilter", "MetadataFilters", "FilterOperator",
    "SimpleKVStore", "SimpleDocumentStore", "SimpleIndexStore", "SimpleVectorStore",
    "StorageContext",
    "IndexDict", "VectorStoreIndex", "SummaryIndex", "KeywordTableIndex",
    # 9 retrievers
    "BaseRetriever", "VectorIndexRetriever", "SummaryIndexRetriever",
    "KeywordTableRetriever", "RouterRetriever", "LLMSingleSelector",
    "QueryFusionRetriever", "AutoMergingRetriever", "RecursiveRetriever",
    # 10 postprocessors
    "BaseNodePostprocessor", "SimilarityPostprocessor", "KeywordNodePostprocessor",
    "MetadataReplacementPostProcessor", "LLMRerank", "apply_postprocessors",
    # 11 query + synthesize
    "BaseQueryTransform", "HyDEQueryTransform", "TransformQueryEngine",
    "SubQuestionQueryEngine", "Response", "PromptHelper", "get_response_synthesizer",
    "RetrieverQueryEngine",
    # 12 memory / chat_engine / tools / workflow / agents / observability / evaluation
    "ChatMemoryBuffer", "ChatSummaryMemoryBuffer", "SimpleComposableMemory", "SimpleChatStore",
    "BaseChatEngine", "SimpleChatEngine", "CondenseQuestionChatEngine", "ContextChatEngine",
    "ToolMetadata", "ToolOutput", "BaseTool", "FunctionTool", "QueryEngineTool", "RetrieverTool",
    "Event", "StartEvent", "StopEvent", "Context", "Workflow", "WorkflowRuntimeError", "step",
    "ReActAgent", "ReActOutputParser", "FunctionAgent", "AgentWorkflow", "ScriptedFunctionLLM",
    "Span", "EventHandler", "Dispatcher", "get_dispatcher", "reset_dispatcher",
    "InMemorySpanHandler",
    "FaithfulnessEvaluator", "RelevancyEvaluator", "RetrieverEvaluator",
]