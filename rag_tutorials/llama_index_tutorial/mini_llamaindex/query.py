"""query.py —— RAG 组成 7（查询变换与子问题查询引擎）。

对应真实源码（llama-index-core 0.14.27）：
- llama_index/core/indices/query/query_transform/base.py      —— BaseQueryTransform / HyDEQueryTransform
- llama_index/core/query_engine/transform_query_engine.py    —— TransformQueryEngine
- llama_index/core/query_engine/sub_question_query_engine.py —— SubQuestionQueryEngine

mini 版简化：
- 真实查询变换挂 PromptMixin / 异步，mini 版只保留同步 transform；
- SubQuestionQueryEngine 真实版经 QuestionGenerator + QueryEngineTool 强类型协作，
  mini 版对工具对象做 duck typing（优先 tool.query_engine.query(sub_q)，其次 tool.call(sub_q)），
  因此本模块不 import tools.py（C 组负责）。
"""
from __future__ import annotations

from typing import Any, Optional

from .llms import LLM
from .prompts import HYDE_TEMPLATE
from .schema import NodeWithScore, QueryBundle
from .synthesize import Response


class BaseQueryTransform:
    """查询变换基类：把 QueryBundle 变成新的 QueryBundle。

    对应真实：llama_index/core/indices/query/query_transform/base.py。
    """

    def transform(self, query_bundle: QueryBundle, **extra: Any) -> QueryBundle:
        raise NotImplementedError


class HyDEQueryTransform(BaseQueryTransform):
    """Hypothetical Document Embeddings：先让 LLM 生成一段假设答案，用它参与检索。

    对应真实：llama_index/core/indices/query/query_transform/hyde.py。
    """

    def __init__(self, llm: LLM, include_original: bool = True) -> None:
        self._llm = llm
        self.include_original = include_original
        self.last_hypothetical_document: str = ""

    def transform(self, query_bundle: QueryBundle, **extra: Any) -> QueryBundle:
        query_str = query_bundle.query_str
        hypo = self._llm.complete(HYDE_TEMPLATE.format(query_str=query_str)).text.strip()
        self.last_hypothetical_document = hypo
        if self.include_original:
            embedding_strs = [hypo, query_str]
        else:
            embedding_strs = [hypo]
        return QueryBundle(query_str=query_str, embedding_strs=embedding_strs)


class TransformQueryEngine:
    """查询变换包装引擎：先变换查询，再交给底层查询引擎。

    对应真实：llama_index/core/query_engine/transform_query_engine.py。
    """

    def __init__(self, query_engine: Any, query_transform: BaseQueryTransform) -> None:
        self._query_engine = query_engine
        self._query_transform = query_transform

    def query(self, query_str: str) -> Response:
        bundle = self._query_transform.transform(QueryBundle(query_str=query_str))
        response = self._query_engine.query(bundle.query_str)
        response.metadata["query_transform"] = type(self._query_transform).__name__
        if hasattr(self._query_transform, "last_hypothetical_document"):
            response.metadata["hyde_document"] = self._query_transform.last_hypothetical_document
        return response


def _tool_name(tool: Any) -> str:
    metadata = getattr(tool, "metadata", None)
    if metadata is not None:
        return getattr(metadata, "name", "") or ""
    return getattr(tool, "name", "") or ""


def _tool_description(tool: Any) -> str:
    metadata = getattr(tool, "metadata", None)
    if metadata is not None:
        return getattr(metadata, "description", "") or ""
    return getattr(tool, "description", "") or ""


def _invoke_tool(tool: Any, sub_q: str) -> Response:
    """duck typing 调工具：优先绑定的 query_engine.query，其次 tool.call。"""
    query_engine = getattr(tool, "query_engine", None)
    if query_engine is not None and hasattr(query_engine, "query"):
        return query_engine.query(sub_q)
    if hasattr(tool, "call"):
        output = tool.call(sub_q)
        content = getattr(output, "content", str(output))
        return Response(response=str(content), source_nodes=[])
    raise TypeError("工具对象既无 query_engine.query 也无 call 方法")


class SubQuestionQueryEngine:
    """复杂问题拆解为若干子问题，分别交子查询引擎，再汇总成最终答案。

    对应真实：llama_index/core/query_engine/sub_question_query_engine.py。
    """

    def __init__(self, query_engine_tools: dict[str, Any], llm: LLM) -> None:
        self._tools = dict(query_engine_tools)
        self._llm = llm

    def _parse_sub_questions(self, query_str: str, response_text: str) -> list[tuple[str, str]]:
        if not self._tools:
            return []
        first_name = next(iter(self._tools.keys()))
        pairs: list[tuple[str, str]] = []
        for line in response_text.split("\n"):
            line = line.strip()
            if not line or "|" not in line:
                continue
            sub_q, tool_name = line.split("|", 1)
            sub_q = sub_q.strip()
            # 去掉行首序号，如 "1. 子问题"
            sub_q = sub_q.lstrip("0123456789.、 ").strip()
            tool_name = tool_name.strip()
            if not sub_q:
                continue
            if tool_name not in self._tools:
                tool_name = first_name
            pairs.append((sub_q, tool_name))
        if not pairs:
            pairs.append((query_str, first_name))
        return pairs

    def query(self, query_str: str) -> Response:
        tool_lines = [f"- {name}: {_tool_description(tool)}" for name, tool in self._tools.items()]
        prompt = (
            "Tools:\n" + "\n".join(tool_lines)
            + f"\nQuestion: {query_str}\n"
            + "Generate sub questions in the format: <sub question> | <tool name>, one per line:"
        )
        plan_text = self._llm.complete(prompt).text
        sub_pairs = self._parse_sub_questions(query_str, plan_text)

        sub_records: list[dict[str, str]] = []
        source_nodes: list[NodeWithScore] = []
        seen_ids: set[str] = set()

        for sub_q, tool_name in sub_pairs:
            tool = self._tools[tool_name]
            sub_response = _invoke_tool(tool, sub_q)
            sub_records.append(
                {"question": sub_q, "tool": tool_name, "answer": sub_response.response}
            )
            for nws in sub_response.source_nodes:
                if nws.node.node_id not in seen_ids:
                    seen_ids.add(nws.node.node_id)
                    source_nodes.append(nws)

        summary_lines = [f"Q: {r['question']}\nA: {r['answer']}" for r in sub_records]
        summary_prompt = (
            "Given the following sub questions and answers, summarize the final answer.\n"
            + "\n\n".join(summary_lines)
            + f"\nOriginal question: {query_str}\nFinal answer: "
        )
        final_text = self._llm.complete(summary_prompt).text

        return Response(
            response=final_text,
            source_nodes=source_nodes,
            metadata={"sub_questions": sub_records},
        )
