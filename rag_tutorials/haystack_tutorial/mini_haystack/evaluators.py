"""mini_haystack/evaluators.py —— 离线确定性评测组件（查得准不准）。

对齐真实 haystack 3.6.0：
- ``DocumentMRREvaluator(document_comparison_field="content", top_k=None)``：
  ``run(ground_truth_documents: list[list[Document]], retrieved_documents: list[list[Document]])``
  → ``{"score": float, "individual_scores": list[float]}``；第一个命中的相关文档排名倒数即该题得分；
- ``DocumentRecallEvaluator(mode=RecallMode.SINGLE_HIT|MULTI_HIT, document_comparison_field="content", top_k=None)``：
  同输入同输出；SINGLE_HIT：任一相关文档被检索到 = 1；MULTI_HIT：命中的唯一相关值数 / 相关值总数；
- ``AnswerExactMatchEvaluator``：``run(ground_truth_answers: list[str], predicted_answers: list[str])``
  → ``{"individual_scores": list[int], "score": float}``；逐字全等即 1（不做大小写/空白归一化）。

- ``FaithfulnessEvaluator(examples=None, progress_bar=True, raise_on_failure=True, chat_generator=None, *, max_workers=1)``：
  LLM-as-judge 的简化版：把 (question, contexts, predicted_answer) 序列化为 JSON 喂给 ``chat_generator.run(messages=...)``，
  解析回复 JSON 的 ``statements`` / ``statement_scores``，每题 score = 平均 statement 分；
  输出 ``{results, meta, score, individual_scores}``；校验文案与真实 LLMEvaluator 对齐。

mini 省略：LLMEvaluator 的通用 few-shot 模板与 ``run_async``、SASEvaluator（需 sentence-transformers）、
ContextRelevanceEvaluator（同构，留作习题）、DocumentMAP/NDCGEvaluator（与 MRR 同构，留作习题）。
"""
from __future__ import annotations

import json
import math
import re
from enum import Enum
from typing import Any

from .component import component
from .datatypes import Document


class RecallMode(str, Enum):
    SINGLE_HIT = "single_hit"
    MULTI_HIT = "multi_hit"

    def __str__(self) -> str:
        return self.value

    @staticmethod
    def from_str(string: str) -> "RecallMode":
        mapping = {e.value: e for e in RecallMode}
        if string not in mapping:
            raise ValueError(f"Unknown recall mode '{string}'. Supported modes are: {list(mapping.keys())}")
        return mapping[string]


def _validate_top_k(top_k: Any) -> None:
    if top_k is not None and (isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1):
        raise ValueError(f"top_k must be a positive integer or None, got {top_k!r}.")


def _comparison_value(doc: Document, field: str) -> Any:
    if field == "content":
        return doc.content
    if field == "id":
        return doc.id
    if field.startswith("meta."):
        value: Any = doc.meta
        for part in field[5:].split("."):
            if not isinstance(value, dict) or part not in value:
                return None
            value = value[part]
        return value
    raise ValueError(f"Unsupported document_comparison_field: '{field}'. Use 'content', 'id', or 'meta.<key>'.")


@component
class DocumentMRREvaluator:
    def __init__(self, document_comparison_field: str = "content", *, top_k: int | None = None) -> None:
        _validate_top_k(top_k)
        self.document_comparison_field = document_comparison_field
        self.top_k = top_k

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.evaluators.DocumentMRREvaluator",
            "init_parameters": {"document_comparison_field": self.document_comparison_field, "top_k": self.top_k},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DocumentMRREvaluator":
        return cls(**data.get("init_parameters", {}))

    @component.output_types(score=float, individual_scores=list[float])
    def run(self, ground_truth_documents: list[list[Document]], retrieved_documents: list[list[Document]]) -> dict[str, Any]:
        if len(ground_truth_documents) == 0 or len(retrieved_documents) == 0:
            raise ValueError("ground_truth_documents and retrieved_documents must be provided.")
        if len(ground_truth_documents) != len(retrieved_documents):
            raise ValueError("The length of ground_truth_documents and retrieved_documents must be the same.")
        individual_scores: list[float] = []
        for ground_truth, retrieved in zip(ground_truth_documents, retrieved_documents):
            reciprocal_rank = 0.0
            gt_values = []
            for doc in ground_truth:
                value = _comparison_value(doc, self.document_comparison_field)
                if value in ("", None):
                    continue
                gt_values.append(value)
            for rank, retrieved_document in enumerate(retrieved[: self.top_k]):
                rv = _comparison_value(retrieved_document, self.document_comparison_field)
                if rv is None:
                    continue
                if rv in gt_values:
                    reciprocal_rank = 1 / (rank + 1)
                    break
            individual_scores.append(reciprocal_rank)
        return {"score": sum(individual_scores) / len(ground_truth_documents), "individual_scores": individual_scores}


@component
class DocumentRecallEvaluator:
    def __init__(self, mode: RecallMode | str = RecallMode.SINGLE_HIT, document_comparison_field: str = "content", *, top_k: int | None = None) -> None:
        _validate_top_k(top_k)
        if isinstance(mode, str):
            mode = RecallMode.from_str(mode)
        self.mode = mode
        self.document_comparison_field = document_comparison_field
        self.top_k = top_k

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": "mini_haystack.evaluators.DocumentRecallEvaluator",
            "init_parameters": {
                "mode": self.mode.value,
                "document_comparison_field": self.document_comparison_field,
                "top_k": self.top_k,
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DocumentRecallEvaluator":
        return cls(**data.get("init_parameters", {}))

    def _values(self, documents: list[Document]) -> set:
        out = set()
        for doc in documents:
            v = _comparison_value(doc, self.document_comparison_field)
            if v in ("", None):
                continue
            out.add(v if isinstance(v, (str, int, float, bool, tuple)) else str(v))
        return out

    @component.output_types(score=float, individual_scores=list[float])
    def run(self, ground_truth_documents: list[list[Document]], retrieved_documents: list[list[Document]]) -> dict[str, Any]:
        if len(ground_truth_documents) == 0 or len(retrieved_documents) == 0:
            raise ValueError("ground_truth_documents and retrieved_documents must be provided.")
        if len(ground_truth_documents) != len(retrieved_documents):
            raise ValueError("The length of ground_truth_documents and retrieved_documents must be the same.")
        individual_scores: list[float] = []
        for ground_truth, retrieved in zip(ground_truth_documents, retrieved_documents):
            truths = self._values(ground_truth)
            hits = self._values(retrieved[: self.top_k])
            if not truths or not hits:
                individual_scores.append(0.0)
            elif self.mode is RecallMode.SINGLE_HIT:
                individual_scores.append(1.0 if truths & hits else 0.0)
            else:
                individual_scores.append(len(truths & hits) / len(truths))
        return {"score": sum(individual_scores) / len(ground_truth_documents), "individual_scores": individual_scores}


def _normalize_answer(text: str) -> str:
    # 与真实对齐：完全相等才算命中（不做大小写/空白归一化）
    return text


@component
class AnswerExactMatchEvaluator:
    @component.output_types(individual_scores=list[int], score=float)
    def run(self, ground_truth_answers: list[str], predicted_answers: list[str]) -> dict[str, Any]:
        if len(ground_truth_answers) == 0 or len(predicted_answers) == 0:
            raise ValueError("ground_truth_answers and predicted_answers must be provided.")
        if len(ground_truth_answers) != len(predicted_answers):
            raise ValueError("The length of ground_truth_answers and predicted_answers must be the same.")
        individual_scores = [1 if truth == predicted else 0 for truth, predicted in zip(ground_truth_answers, predicted_answers)]
        return {"individual_scores": individual_scores, "score": sum(individual_scores) / len(predicted_answers)}

@component
class FaithfulnessEvaluator:
    """LLM-as-judge 忠实度评测（简化版）：逐题问 chat_generator，解析 statements / statement_scores。

    与真实 3.6.0 的 FaithfulnessEvaluator 对齐的契约：
    - 输入 questions / contexts(嵌套 list) / predicted_answers 三个等长非空列表；
    - 输出 {individual_scores, score, results, meta}；每题结果含 statements / statement_scores / score / status；
    - 空 statements → 该题 0 分；statement_scores 非列表或与 statements 不等长 → 默认 ValueError，
      raise_on_failure=False 时记为 status="error"、score=nan 并从均值中剔除；
    - 回复缺键 → ValueError("Missing expected keys in JSON: [...]. Got keys: [...]")。
    简化：不拼 few-shot examples、不做 max_workers 并发、不调用 run_async。
    """

    def __init__(
        self,
        examples: list[dict[str, Any]] | None = None,
        progress_bar: bool = True,
        raise_on_failure: bool = True,
        chat_generator: Any = None,
        *,
        max_workers: int = 1,
    ) -> None:
        if isinstance(max_workers, bool) or not isinstance(max_workers, int) or max_workers < 1:
            raise ValueError("max_workers must be at least 1.")
        if chat_generator is None:
            raise ValueError("FaithfulnessEvaluator requires a chat_generator in mini_haystack (no default OpenAI client).")
        self.examples = examples or []
        self.progress_bar = progress_bar
        self.raise_on_failure = raise_on_failure
        self.chat_generator = chat_generator
        self.max_workers = max_workers
        self.instructions = (
            "Your task is to judge the faithfulness or groundedness of statements based on context information. "
            "Return JSON with keys 'statements' and 'statement_scores'."
        )

    @component.output_types(individual_scores=list[float], score=float, results=list[dict[str, Any]], meta=list[dict[str, Any]])
    def run(self, **inputs: Any) -> dict[str, Any]:
        from .datatypes import ChatMessage

        expected = ["questions", "contexts", "predicted_answers"]
        received = dict(inputs)
        for param in expected:
            if param not in received:
                raise ValueError(f"LLM evaluator expected input parameter '{param}' but received only {received.keys()}.")
        if not all(isinstance(v, list) for v in received.values()):
            raise ValueError(
                "LLM evaluator expects all input values to be lists but received "
                f"{[type(v) for v in received.values()]}."
            )
        lengths = [len(received[p]) for p in expected]
        if len(set(lengths)) != 1:
            raise ValueError(
                f"LLM evaluator expects all input lists to have the same length but received {list(received.values())} "
                f"with lengths {lengths}."
            )
        if lengths[0] == 0:
            raise ValueError(f"LLM evaluator expects non-empty input lists but received empty lists for {expected}.")

        results: list[dict[str, Any]] = []
        metas: list[dict[str, Any]] = []
        for q, ctx, ans in zip(received["questions"], received["contexts"], received["predicted_answers"]):
            payload = {"questions": q, "contexts": ctx, "predicted_answers": ans}
            messages = [
                ChatMessage.from_system(self.instructions),
                ChatMessage.from_user(json.dumps(payload, ensure_ascii=False, sort_keys=True)),
            ]
            try:
                out = self.chat_generator.run(messages=messages)
                reply = out["replies"][0]
                meta = dict(reply.meta or {})
                data = json.loads(reply.text or "")
            except Exception as e:  # 生成或 JSON 解析失败
                if self.raise_on_failure:
                    raise ValueError(f"Error while generating response for prompt: {payload}. Error: {e}") from e
                results.append({"statements": [], "statement_scores": [], "score": float("nan"), "status": "error"})
                metas.append({})
                continue
            missing = [k for k in ("statements", "statement_scores") if k not in data]
            if missing:
                raise ValueError(f"Missing expected keys in JSON: {missing}. Got keys: {list(data.keys())}")
            statements, scores = data["statements"], data["statement_scores"]
            if not (isinstance(statements, list) and isinstance(scores, list)):
                raise ValueError(
                    "FaithfulnessEvaluator expected `statements` and `statement_scores` to be lists, but received "
                    f"{type(statements).__name__} and {type(scores).__name__}."
                )
            if len(statements) != len(scores):
                raise ValueError(
                    "FaithfulnessEvaluator expected one score per statement, but received "
                    f"{len(statements)} statements and {len(scores)} scores."
                )
            res = {
                "statements": statements,
                "statement_scores": scores,
                "score": (sum(scores) / len(scores)) if statements else 0,
                "status": "evaluated",
            }
            results.append(res)
            metas.append(meta)

        individual_scores = [res["score"] for res in results]
        valid = [s for s in individual_scores if not (isinstance(s, float) and math.isnan(s))]
        score = (sum(valid) / len(valid)) if valid else float("nan")
        return {"results": results, "meta": metas, "score": score, "individual_scores": individual_scores}
