"""retrievers.py —— RAG 组成 6（检索器）与 7（路由 / 融合 / 递归 / 自动合并）。

对应真实源码（llama-index-core 0.14.27）：
- llama_index/core/indices/base_retriever.py           —— BaseRetriever 契约
- llama_index/core/indices/vector_store/retrievers/retriever.py —— VectorIndexRetriever
- llama_index/core/indices/list/retrievers.py          —— SummaryIndexRetriever
- llama_index/core/indices/keyword_table/retrievers.py —— KeywordTableRetriever
- llama_index/core/retrievers/router_retriever.py      —— RouterRetriever / BaseSelector / LLMSingleSelector
- llama_index/core/retrievers/fusion_retriever.py      —— QueryFusionRetriever
- llama_index/core/retrievers/auto_merging_retriever.py —— AutoMergingRetriever
- llama_index/core/retrievers/recursive_retriever.py    —— RecursiveRetriever

mini 版简化：
- 真实检索器挂 CallbackManager / 事件回调 / 异步全套，mini 版只保留同步 retrieve + 一个
  asyncio.to_thread 包装的 aretrieve；
- 选择器真实版用 LLM 结构化输出 / 摘要选择器，mini 版只做正则解析数字；
- 融合检索器真实版支持相对分 / 距离分 / 权重，mini 版实现 RRF、relative_score、simple 三种。
"""
from __future__ import annotations

import asyncio
import re
from typing import Any, Optional

from .llms import LLM
from .observability import get_dispatcher
from .prompts import PromptTemplate
from .schema import NodeWithScore, QueryBundle, TextNode
from .stores import MetadataFilters
from .settings import Settings


class BaseRetriever:
    """检索器基类：把查询字符串包成 QueryBundle，委托子类 _retrieve。

    对应真实：llama_index/core/indices/base_retriever.py 的 BaseRetriever。
    """

    def __init__(self, filters: Optional[MetadataFilters] = None) -> None:
        self._filters = filters

    def retrieve(
        self,
        query: str | QueryBundle,
        filters: Optional[MetadataFilters] = None,
    ) -> list[NodeWithScore]:
        bundle = query if isinstance(query, QueryBundle) else QueryBundle(query_str=str(query))
        # 调用方传入的 filters 非 None 时覆盖自身 filters
        eff_filters = filters if filters is not None else self._filters
        # 可观测埋点（对应真实 CallbackManager：on_retrieve_start/end）
        with get_dispatcher().ctx(
            "retrieval", f"{type(self).__name__}.retrieve",
            query_chars=len(bundle.query_str),
        ):
            return self._retrieve(bundle, eff_filters)

    async def aretrieve(
        self,
        query: str | QueryBundle,
        filters: Optional[MetadataFilters] = None,
    ) -> list[NodeWithScore]:
        return await asyncio.to_thread(self.retrieve, query, filters)

    def _retrieve(
        self,
        query_bundle: QueryBundle,
        filters: Optional[MetadataFilters] = None,
    ) -> list[NodeWithScore]:
        raise NotImplementedError


class VectorIndexRetriever(BaseRetriever):
    """向量索引检索器：查询向量化 → 余弦相似度 top-k。

    对应真实：llama_index/core/indices/vector_store/retrievers/retriever.py。
    """

    def __init__(
        self,
        index: Any,
        similarity_top_k: int = 2,
        filters: Optional[MetadataFilters] = None,
        embed_model: Any = None,
        vector_store: Any = None,
    ) -> None:
        super().__init__(filters=filters)
        self._index = index
        self.similarity_top_k = similarity_top_k
        self._embed_model = embed_model
        self._vector_store = vector_store

    def _retrieve(
        self,
        query_bundle: QueryBundle,
        filters: Optional[MetadataFilters] = None,
    ) -> list[NodeWithScore]:
        embed_model = self._embed_model or self._index.embed_model
        vector_store = self._vector_store or self._index.vector_store
        query_embedding = embed_model.get_agg_embedding_from_queries(query_bundle.embedding_strs)
        results = vector_store.query(
            query_embedding,
            similarity_top_k=self.similarity_top_k,
            filters=filters,
        )
        # 向量库只存文本/元数据，血缘关系（PARENT/CHILD 等）需从 docstore 取回完整节点，
        # 对齐真实 retriever._insert_fetched_nodes_into_query_result 的回填口径。
        docstore = getattr(self._index, "docstore", None)
        if docstore is not None:
            for nws in results:
                full = docstore.get_node(nws.node.node_id)
                if full is not None:
                    nws.node = full
        return results


class SummaryIndexRetriever(BaseRetriever):
    """摘要（列表）索引检索器：返回索引内全部节点（按插入顺序，score=None）。

    对应真实：llama_index/core/indices/list/retrievers.py 的 ListIndexRetriever。
    """

    def __init__(self, index: Any, filters: Optional[MetadataFilters] = None) -> None:
        super().__init__(filters=filters)
        self._index = index

    def _retrieve(
        self,
        query_bundle: QueryBundle,
        filters: Optional[MetadataFilters] = None,
    ) -> list[NodeWithScore]:
        from .stores import _matches

        docstore = self._index.docstore
        results: list[NodeWithScore] = []
        for nid, text in self._index.index_struct.nodes_dict.items():
            node = docstore.get_node(nid) or TextNode(node_id=nid, text=text, metadata={})
            if not _matches(node, filters):
                continue
            results.append(NodeWithScore(node=node, score=None))
        return results


class KeywordTableRetriever(BaseRetriever):
    """关键词表检索器：查询关键词命中倒排表，按命中顺序取前 top_k。

    对应真实：llama_index/core/indices/keyword_table/retrievers.py。
    """

    def __init__(
        self,
        index: Any,
        similarity_top_k: int = 2,
        keyword_extract_fn: Any = None,
    ) -> None:
        super().__init__()
        self._index = index
        self.similarity_top_k = similarity_top_k
        self._keyword_extract_fn = keyword_extract_fn or getattr(
            index, "_keyword_extract_fn", None
        )

    def _retrieve(
        self,
        query_bundle: QueryBundle,
        filters: Optional[MetadataFilters] = None,
    ) -> list[NodeWithScore]:
        extract = self._keyword_extract_fn or (lambda t: [])
        keywords = extract(query_bundle.query_str)
        table = self._index.index_struct.table
        ordered: list[str] = []
        for kw in keywords:
            for nid in table.get(kw, []):
                if nid not in ordered:
                    ordered.append(nid)
        docstore = self._index.docstore
        results: list[NodeWithScore] = []
        for nid in ordered[: self.similarity_top_k]:
            text = self._index.index_struct.nodes_dict.get(nid, "")
            node = docstore.get_node(nid) or TextNode(node_id=nid, text=text, metadata={})
            results.append(NodeWithScore(node=node, score=None))
        return results


# ───────────────────────────── 路由检索器 ─────────────────────────────


class BaseSelector:
    """选择器基类：从候选项里选一个下标。

    对应真实：llama_index/core/selectors/base.py 的 BaseSelector。
    """

    def select(self, query_bundle: QueryBundle, choices: list[dict[str, Any]]) -> tuple[int, str]:
        raise NotImplementedError


class LLMSingleSelector(BaseSelector):
    """LLM 单选：拼编号选项 → 解析回复里的第一个整数。

    对应真实：llama_index/core/selectors/llm_selectors.py 的 LLMSingleSelector。
    mini 版简化：真实版用结构化选择器 / 多选分支，mini 版只解析首个合法数字。
    """

    def __init__(self, llm: LLM, prompt_template: Optional[PromptTemplate] = None) -> None:
        self._llm = llm
        self._prompt_template = prompt_template

    def select(self, query_bundle: QueryBundle, choices: list[dict[str, Any]]) -> tuple[int, str]:
        lines: list[str] = []
        for i, choice in enumerate(choices):
            name = choice.get("tool_name") or choice.get("name", "")
            desc = choice.get("tool_description") or choice.get("description", "")
            lines.append(f"{i + 1}. {name}: {desc}")
        prompt = "\n".join(lines) + "\nAnswer with the number:"
        response = self._llm.complete(prompt).text
        numbers = re.findall(r"\d+", response)
        n = len(choices)
        for raw in numbers:
            idx = int(raw)
            if 1 <= idx <= n:
                return idx - 1, response.strip()
        return 0, "parse_failed"


class RouterRetriever(BaseRetriever):
    """路由检索器：先用选择器挑一个子检索器，再委托它检索。

    对应真实：llama_index/core/retrievers/router_retriever.py。
    """

    def __init__(
        self,
        selector: BaseSelector,
        retriever_dict: dict[str, BaseRetriever],
        default_retriever: Optional[str] = None,
    ) -> None:
        super().__init__()
        self._selector = selector
        self._retriever_dict = dict(retriever_dict)
        self._default_retriever = default_retriever
        self.last_selection: tuple[Optional[str], str] = (None, "")

    def _retrieve(
        self,
        query_bundle: QueryBundle,
        filters: Optional[MetadataFilters] = None,
    ) -> list[NodeWithScore]:
        choices: list[dict[str, Any]] = []
        keys = sorted(self._retriever_dict.keys())
        for key in keys:
            r = self._retriever_dict[key]
            choices.append(
                {
                    "index": len(choices),
                    "tool_name": key,
                    "tool_description": getattr(r, "description", key),
                }
            )
        idx, reason = self._selector.select(query_bundle, choices)
        chosen_key = keys[idx] if 0 <= idx < len(keys) else None
        if chosen_key is None:
            chosen_key = self._default_retriever or keys[0]
        self.last_selection = (chosen_key, reason)
        retriever = self._retriever_dict[chosen_key]
        if hasattr(retriever, "_retrieve"):
            return retriever._retrieve(query_bundle, filters)
        return retriever.retrieve(query_bundle, filters)


# ───────────────────────────── 融合检索器 ─────────────────────────────


class QueryFusionRetriever(BaseRetriever):
    """多路检索结果融合：RRF / 相对分 / 简单排序。

    对应真实：llama_index/core/retrievers/fusion_retriever.py。
    mini 版简化：真实版支持检索器权重、异步并发、距离分融合，mini 版同步合并。
    """

    def __init__(
        self,
        retrievers: list[BaseRetriever],
        mode: str = "reciprocal_rerank",
        similarity_top_k: int = 2,
        num_queries: int = 1,
        llm: Optional[LLM] = None,
        query_gen_prompt: str = "{query}\nGenerate {num_queries} alternative questions, one per line:",
    ) -> None:
        super().__init__()
        self._retrievers = list(retrievers)
        self.mode = mode
        self.similarity_top_k = similarity_top_k
        self.num_queries = num_queries
        self._llm = llm
        self._query_gen_prompt = query_gen_prompt
        self.last_queries: list[str] = []
        self.last_retrieved_counts: dict[str, int] = {}

    def _expand_queries(self, query_str: str) -> list[str]:
        queries = [query_str]
        llm = self._llm or Settings.llm
        if self.num_queries > 1 and llm is not None:
            prompt = self._query_gen_prompt.format(num_queries=self.num_queries - 1, query=query_str)
            response = llm.complete(prompt).text
            expanded = [q.strip() for q in response.split("\n") if q.strip()]
            queries.extend(expanded[: self.num_queries - 1])
        return queries

    def _retrieve(
        self,
        query_bundle: QueryBundle,
        filters: Optional[MetadataFilters] = None,
    ) -> list[NodeWithScore]:
        queries = self._expand_queries(query_bundle.query_str)
        self.last_queries = queries

        node_map: dict[str, NodeWithScore] = {}
        accum: dict[str, float] = {}
        self.last_retrieved_counts = {}

        # 每个 (retriever, query) 构成一个结果集，对齐真实 fusion_retriever 的 results[(query, retriever)]
        result_sets: list[tuple[str, list[NodeWithScore]]] = []
        for retriever in self._retrievers:
            count = 0
            for q in queries:
                results = retriever._retrieve(QueryBundle(query_str=q), filters)
                count += len(results)
                for nws in results:
                    node_map[nws.node.node_id] = nws
                result_sets.append((getattr(retriever, "__class__", retriever).__name__, results))
            self.last_retrieved_counts[getattr(retriever, "__class__", retriever).__name__] = count

        if self.mode == "reciprocal_rerank":
            # RRF：rank 从 0 起（对齐真实 `enumerate(...)`），贡献 1/(rank + 60)
            for _name, results in result_sets:
                ranked = sorted(results, key=lambda nws: (-(nws.score or 0.0), nws.node.node_id))
                for rank, nws in enumerate(ranked, start=0):
                    nid = nws.node.node_id
                    accum[nid] = accum.get(nid, 0.0) + 1.0 / (rank + 60.0)
        elif self.mode in ("relative_score", "dist_based_score"):
            # 相对分融合：每个结果集内先 MinMax 归一化，再按 1/num_queries 缩放后累加
            # （对齐真实 `_relative_score_fusion`；mini 不设 retriever 权重，权重恒为 1）
            for _name, results in result_sets:
                if not results:
                    continue
                scores = [nws.score or 0.0 for nws in results]
                min_score, max_score = min(scores), max(scores)
                for nws in results:
                    s = nws.score or 0.0
                    if max_score == min_score:
                        scaled = 1.0 if max_score > 0 else 0.0
                    else:
                        scaled = (s - min_score) / (max_score - min_score)
                    nid = nws.node.node_id
                    accum[nid] = accum.get(nid, 0.0) + scaled / max(len(queries), 1)
        else:
            # simple：直接累加原始分数（None 记 0）
            for _name, results in result_sets:
                for nws in results:
                    nid = nws.node.node_id
                    accum[nid] = accum.get(nid, 0.0) + (nws.score if nws.score is not None else 0.0)

        ordered = sorted(accum.items(), key=lambda kv: (-kv[1], kv[0]))
        fused: list[NodeWithScore] = []
        for nid, total in ordered[: self.similarity_top_k]:
            node = node_map[nid].node
            fused.append(NodeWithScore(node=node, score=round(total, 4)))
        return fused


# ───────────────────────────── 自动合并检索器 ─────────────────────────────


class AutoMergingRetriever(BaseRetriever):
    """叶子节点命中比例超阈值时，向上合并到父节点返回。

    对应真实：llama_index/core/retrievers/auto_merging_retriever.py。
    mini 版简化：真实版会沿层级递归向上合并多级，mini 版只做一层父子合并。
    """

    def __init__(
        self,
        vector_retriever: BaseRetriever,
        storage_context: Any,
        simple_ratio_thresh: float = 0.5,
    ) -> None:
        super().__init__()
        self._vector_retriever = vector_retriever
        self._storage_context = storage_context
        self.simple_ratio_thresh = simple_ratio_thresh
        self.last_merges: list[tuple[str, int, int]] = []

    def _retrieve(
        self,
        query_bundle: QueryBundle,
        filters: Optional[MetadataFilters] = None,
    ) -> list[NodeWithScore]:
        children = self._vector_retriever.retrieve(query_bundle, filters)
        groups: dict[str, list[NodeWithScore]] = {}
        order: list[str] = []
        for nws in children:
            parent = nws.node.parent_node
            parent_id = parent.node_id if parent is not None else None
            if parent_id is None:
                continue
            groups.setdefault(parent_id, [])
            if parent_id not in order:
                order.append(parent_id)
            groups[parent_id].append(nws)

        merged: list[NodeWithScore] = []
        used: set[str] = set()
        self.last_merges = []
        for parent_id in order:
            group = groups[parent_id]
            parent = self._storage_context.docstore.get_node(parent_id)
            if parent is None:
                merged.extend(group)
                continue
            total_children = len(parent.child_nodes)
            ratio = len(group) / total_children if total_children else 0.0
            if ratio > self.simple_ratio_thresh:
                self.last_merges.append((parent_id, len(group), total_children))
                merged.append(NodeWithScore(node=parent, score=None))
                used.update(n.node.node_id for n in group)
            else:
                merged.extend(group)

        # 未被合并的无父节点子节点保持原顺序
        for nws in children:
            if nws.node.node_id not in used and nws.node.parent_node is None:
                merged.append(nws)
        return merged


# ───────────────────────────── 递归检索器 ─────────────────────────────


class RecursiveRetriever(BaseRetriever):
    """按节点 metadata["ref"] 递归进入子检索器展开结果。

    对应真实：llama_index/core/retrievers/recursive_retriever.py。
    mini 版简化：真实版支持摘要节点 / 子查询递归，mini 版按 ref key 直连检索器。
    """

    def __init__(self, root_id: str, retriever_dict: dict[str, BaseRetriever], max_depth: int = 3) -> None:
        super().__init__()
        self._root_id = root_id
        self._retriever_dict = dict(retriever_dict)
        self.max_depth = max_depth

    def _expand(
        self,
        retriever_id: str,
        bundle: QueryBundle,
        depth: int,
        filters: Optional[MetadataFilters],
    ) -> list[NodeWithScore]:
        retriever = self._retriever_dict[retriever_id]
        results = retriever._retrieve(bundle, filters)
        out: list[NodeWithScore] = []
        for nws in results:
            ref = nws.node.metadata.get("ref") if nws.node.metadata else None
            if depth < self.max_depth and ref and ref in self._retriever_dict:
                out.extend(self._expand(ref, QueryBundle(query_str=nws.node.text), depth + 1, filters))
            out.append(nws)
        return out

    def _retrieve(
        self,
        query_bundle: QueryBundle,
        filters: Optional[MetadataFilters] = None,
    ) -> list[NodeWithScore]:
        return self._expand(self._root_id, query_bundle, 0, filters)
