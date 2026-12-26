"""mini_haystack —— 零依赖教学内核：用约 2500 行纯 Python 复刻 Haystack 3.6.0 的 Harness 骨架。

模块地图（与真实 haystack 3.6.0 包结构对照）：

    mini_haystack.errors        <-> haystack.core.errors（PipelineError 等）
    mini_haystack.datatypes     <-> haystack.dataclasses（Document / ChatMessage / GeneratedAnswer / StreamingChunk）
    mini_haystack.component     <-> haystack.core.component（@component、Sockets、Variadic）
    mini_haystack.serialization <-> haystack.core.serialization（default_to_dict / default_from_dict）
    mini_haystack.yaml_lite     <-> （真实用 PyYAML；mini 自带块状子集 dumper）
    mini_haystack.pipeline      <-> haystack.core.pipeline.Pipeline（connect / run / to_dict / dumps）
    mini_haystack.document_store<-> haystack.document_stores.in_memory.InMemoryDocumentStore
    mini_haystack.converters    <-> haystack.components.converters.txt.TextFileToDocument
    mini_haystack.preprocessors <-> haystack.components.preprocessors（DocumentCleaner / DocumentSplitter）
    mini_haystack.embedders     <-> haystack.components.embedders.mock_*（确定性嵌入）
    mini_haystack.retrievers    <-> haystack.components.retrievers.in_memory.* + DocumentWriter
    mini_haystack.joiners       <-> haystack.components.joiners.DocumentJoiner
    mini_haystack.rankers       <-> haystack.components.rankers.LostInTheMiddleRanker
    mini_haystack.builders      <-> haystack.components.builders（PromptBuilder / ChatPromptBuilder / AnswerBuilder）
    mini_haystack.generators    <-> haystack.components.generators.chat.MockChatGenerator
    mini_haystack.routers       <-> haystack.components.routers（MetadataRouter / ConditionalRouter）
    mini_haystack.evaluators    <-> haystack.components.evaluators（MRR / Recall / AnswerExactMatch）
    mini_haystack.validators    <-> haystack.components.validators.JsonSchemaValidator
    mini_haystack.tools         <-> haystack.tools（Tool / @tool / Toolset）
    mini_haystack.agents        <-> haystack.components.agents.Agent（简化循环）
    mini_haystack.tracing       <-> haystack.tracing（Tracer / LoggingTracer）
"""
from .agents import Agent, AgentMaxStepsError
from .builders import AnswerBuilder, ChatPromptBuilder, PromptBuilder
from .component import (
    EMPTY,
    GreedyVariadic,
    InputSocket,
    OutputSocket,
    Sockets,
    Variadic,
    component,
    types_are_compatible,
)
from .converters import TextFileToDocument
from .datatypes import (
    ChatMessage,
    ChatRole,
    Document,
    GeneratedAnswer,
    Secret,
    StreamingChunk,
    TextContent,
    ToolCall,
    ToolCallResult,
    replace_document,
)
from .document_store import (
    DuplicatePolicy,
    FilterPolicy,
    InMemoryDocumentStore,
    apply_filter_policy,
    document_matches_filter,
    expit,
)
from .embedders import MockDocumentEmbedder, MockTextEmbedder, _deterministic_embedding
from .errors import (
    ComponentError,
    DeserializationError,
    DocumentStoreError,
    DuplicateDocumentError,
    FilterError,
    MiniHaystackError,
    PipelineConnectError,
    PipelineError,
    PipelineMaxComponentRuns,
    PipelineRuntimeError,
    SerializationError,
)
from .evaluators import AnswerExactMatchEvaluator, DocumentMRREvaluator, FaithfulnessEvaluator, DocumentRecallEvaluator, RecallMode
from .generators import MockChatGenerator
from .joiners import JoinMode, DocumentJoiner
from .pipeline import Pipeline
from .super_component import SuperComponent
from .preprocessors import DocumentCleaner, DocumentSplitter
from .rankers import LostInTheMiddleRanker
from .retrievers import DocumentWriter, InMemoryBM25Retriever, InMemoryEmbeddingRetriever
from .routers import ConditionalRouter, MetadataRouter, NoRouteSelectedException, RouteConditionException
from .serialization import (
    component_from_dict,
    component_to_dict,
    default_from_dict,
    default_to_dict,
    deserialize_documents,
)
from .tools import Tool, ToolInvocationError, Toolset, create_tool_from_function, tool
from .tracing import LoggingTracer, Span, Tracer
from .validators import JsonSchemaValidator, is_valid_json
from .yaml_lite import dump_yaml, load_yaml

__all__ = [
    "Agent", "AgentMaxStepsError", "AnswerBuilder", "ChatPromptBuilder", "PromptBuilder",
    "EMPTY", "GreedyVariadic", "InputSocket", "OutputSocket", "Sockets", "Variadic", "component",
    "types_are_compatible", "TextFileToDocument", "ChatMessage", "ChatRole", "Document",
    "GeneratedAnswer", "Secret", "StreamingChunk", "TextContent", "ToolCall", "ToolCallResult",
    "replace_document", "DuplicatePolicy", "FilterPolicy", "InMemoryDocumentStore",
    "apply_filter_policy", "document_matches_filter", "expit", "MockDocumentEmbedder",
    "MockTextEmbedder", "ComponentError", "DeserializationError", "DocumentStoreError",
    "DuplicateDocumentError", "FilterError", "MiniHaystackError", "PipelineConnectError",
    "PipelineError", "PipelineMaxComponentRuns", "PipelineRuntimeError", "SerializationError",
    "AnswerExactMatchEvaluator", "DocumentMRREvaluator", "DocumentRecallEvaluator", "FaithfulnessEvaluator", "RecallMode",
    "MockChatGenerator", "JoinMode", "DocumentJoiner", "Pipeline", "SuperComponent", "DocumentCleaner",
    "DocumentSplitter", "LostInTheMiddleRanker", "DocumentWriter", "InMemoryBM25Retriever",
    "InMemoryEmbeddingRetriever", "ConditionalRouter", "MetadataRouter",
    "NoRouteSelectedException", "RouteConditionException", "component_from_dict",
    "component_to_dict", "default_from_dict", "default_to_dict", "deserialize_documents",
    "Tool", "ToolInvocationError", "Toolset", "create_tool_from_function", "tool",
    "LoggingTracer", "Span", "Tracer", "JsonSchemaValidator", "is_valid_json",
    "dump_yaml", "load_yaml",
]

__version__ = "0.1.0"