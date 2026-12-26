"""evaluation.py —— RAG 组成 12（评测 Evaluation）。

对应真实源码（llama-index-core 0.14.27）：
- llama_index/core/evaluation/faithfulness.py               —— FaithfulnessEvaluator
- llama_index/core/evaluation/relevancy.py                 —— RelevancyEvaluator
- llama_index/core/evaluation/retrieval/retriever_eval.py   —— RetrieverEvaluator

mini 版简化：
- 真实评测器用结构化输出/规则解析 YES/NO 并带通过阈值；mini 版直接匹配大写 YES/NO；
- 真实 Faithfulness/Relevancy 评测器返回 EvaluationResult（含 score / feedback / 上下文）；
  mini 版返回等价 dict；
- 真实 RetrieverEvaluator 支持 context_recall、context_precision 等指标并与数据集解耦；
  mini 版只实现 hit_rate 与 mrr，id 匹配取 ``node_id`` 或 ``ref_doc_id``。
"""
from __future__ import annotations

from typing import Any, Optional

from .synthesize import Response


class FaithfulnessEvaluator:
    """忠实度评测：答案是否完全由检索上下文支持。

    真实对应：``evaluation/faithfulness.py`` 的 FaithfulnessEvaluator。
    """

    def __init__(self, llm: Any) -> None:
        self.llm = llm

    def evaluate_response(self, query: str, response: Response) -> dict[str, Any]:
        context = "\n".join(node.node.text for node in response.source_nodes)
        prompt = (
            "判断下面的答案是否完全由给定上下文支持。只输出 YES 或 NO。\n"
            f"问题：{query}\n上下文：{context}\n答案：{response.response}\nAnswer:"
        )
        verdict = self.llm.complete(prompt).text.strip().upper()
        passing = verdict.startswith("YES")
        return {
            "passing": passing,
            "score": 1.0 if passing else 0.0,
            "feedback": "答案由上下文支持" if passing else "答案包含上下文之外的内容",
            "query": query,
        }


class RelevancyEvaluator:
    """相关性评测：答案是否真正回答了问题。

    真实对应：``evaluation/relevancy.py`` 的 RelevancyEvaluator。
    """

    def __init__(self, llm: Any) -> None:
        self.llm = llm

    def evaluate_response(self, query: str, response: Response) -> dict[str, Any]:
        prompt = (
            "判断下面的答案是否回答了问题。只输出 YES 或 NO。\n"
            f"问题：{query}\n答案：{response.response}\nAnswer:"
        )
        verdict = self.llm.complete(prompt).text.strip().upper()
        passing = verdict.startswith("YES")
        return {
            "passing": passing,
            "score": 1.0 if passing else 0.0,
            "feedback": "答案回答了问题" if passing else "答案没有回答问题",
            "query": query,
        }


class RetrieverEvaluator:
    """检索器评测：hit_rate 与 MRR。

    真实对应：``evaluation/retrieval/retriever_eval.py`` 的 RetrieverEvaluator。
    """

    def __init__(self, retriever: Any, metrics: Optional[list[str]] = None) -> None:
        self.retriever = retriever
        self.metrics = list(metrics or ("hit_rate", "mrr"))

    @staticmethod
    def _retrieved_ids(nodes: list[Any]) -> list[set[str]]:
        """逐个节点收集可用于匹配的 id（node_id 与 ref_doc_id）。"""
        ids_per_node: list[set[str]] = []
        for node_with_score in nodes:
            node = node_with_score.node
            ids = {node.node_id}
            ref_doc_id = getattr(node, "ref_doc_id", None)
            if ref_doc_id:
                ids.add(ref_doc_id)
            ids_per_node.append(ids)
        return ids_per_node

    def evaluate_queries(self, queries: list[dict[str, Any]]) -> dict[str, Any]:
        """对一组评测样本打分。

        Args:
            queries: ``[{"query": str, "expected_ids": [node_id/ref_doc_id, ...]}]``。

        Returns:
            ``{"metrics": {"hit_rate": ..., "mrr": ...}, "individual_results": [...]}``。
        """
        individual: list[dict[str, Any]] = []
        hit_sum = 0.0
        mrr_sum = 0.0

        for item in queries:
            query_str = item["query"]
            expected = set(item["expected_ids"])
            nodes = self.retriever.retrieve(query_str)
            retrieved_ids = self._retrieved_ids(nodes)

            hit = 0.0
            mrr = 0.0
            for rank, ids in enumerate(retrieved_ids, start=1):
                if ids & expected:
                    hit = 1.0
                    if mrr == 0.0:
                        mrr = 1.0 / rank
                    break

            hit_sum += hit
            mrr_sum += mrr
            individual.append({"query": query_str, "hit_rate": hit, "mrr": mrr})

        total = len(queries) or 1
        return {
            "metrics": {
                "hit_rate": hit_sum / total,
                "mrr": mrr_sum / total,
            },
            "individual_results": individual,
        }
