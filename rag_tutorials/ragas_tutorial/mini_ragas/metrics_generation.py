"""生成侧指标：Faithfulness / Answer Relevancy / Answer Correctness。

真实侧 ``_faithfulness.py``、``_answer_relevance.py``、``_answer_correctness.py``：
claims 支持率、反向问题 + 余弦均值（strictness=3）、tp/fp/fn 的 F-beta + 语义相似
（weights=(0.75,0.25)，P2-2/P2-3）。mini 为规则化近似，非真实 LLM 判定：claim 按句
读拆分、支持判定按 token 重合阈值、反向问题由 ScriptedJudge 提供、语义走 HashEmbedding
余弦；weights[1]==0 时不使用 embedding（P2-12）。
"""

from __future__ import annotations

from typing import List, Optional

from . import config
from .errors import ValidationError
from .judge import HashEmbedding, ScriptedJudge, cosine
from .metrics_base import MetricOutputType, SingleTurnMetric
from .result import MetricResult
from .schema import Sample
from .utils import split_claims, split_sentences, token_overlap_ratio, tokenize


class Faithfulness(SingleTurnMetric):
    """忠实度：回答 claim 被检索上下文支持的比例。

    不接收 reference（P2-13）；拆分不出 claim 时返回 NaN，不是 0 分。
    """

    name = "faithfulness"
    required_columns = ("response", "retrieved_contexts")
    output_type = MetricOutputType.CONTINUOUS

    def __init__(self, threshold: float = config.DEFAULT_OVERLAP_THRESHOLD) -> None:
        self.threshold = threshold

    def _score(self, sample: Sample) -> MetricResult:
        claims = split_claims(sample.response)
        context_tokens = [tokenize(ctx) for ctx in sample.retrieved_contexts or []]
        if not claims:
            return MetricResult(name=self.name, score=float("nan"), reason="response has no claims")
        supported, supported_claims, unsupported = 0, [], []
        for claim in claims:
            claim_tokens = tokenize(claim)
            hit = any(token_overlap_ratio(claim_tokens, c) >= self.threshold for c in context_tokens)
            if hit:
                supported += 1
                supported_claims.append(claim)
            else:
                unsupported.append(claim)
        return MetricResult(
            name=self.name,
            score=round(supported / len(claims), 6),
            reason=f"{supported}/{len(claims)} claims supported by contexts",
            metadata={"supported_claims": supported_claims, "unsupported_claims": unsupported},
        )


class AnswerRelevancy(SingleTurnMetric):
    """回答相关性：反向生成问题与原问题的余弦相似度均值。

    全部反向问题被判 noncommittal 时分数乘 0（P2-14）；仅问题全空才返回 NaN。

    Args:
        strictness: 反向问题条数，默认 3（真实侧口径，不是 5）。
        judge: 脚本化问题生成器；embeddings 缺省 HashEmbedding。
    """

    name = "answer_relevancy"
    required_columns = ("user_input", "response")
    output_type = MetricOutputType.CONTINUOUS

    def __init__(
        self,
        strictness: int = config.DEFAULT_STRICTNESS,
        judge: Optional[ScriptedJudge] = None,
        embeddings: Optional[HashEmbedding] = None,
    ) -> None:
        if strictness <= 0:
            raise ValidationError("strictness must be positive")
        self.strictness = strictness
        self.judge = judge
        self.embeddings = embeddings or HashEmbedding()

    def _reverse_questions(self, sample: Sample) -> List[str]:
        """取 strictness 条反向问题；judge 缺省时回退回答句子。"""
        if self.judge is not None:
            questions = [
                self.judge.generate(role="answer_relevancy", key=str(i), prompt=sample.response or "")
                for i in range(self.strictness)
            ]
        else:
            questions = split_sentences(sample.response or "")[: self.strictness]
        return [q for q in questions if q and q.strip()]

    @staticmethod
    def _is_noncommittal(text: str) -> bool:
        """判定文本是否含糊（命中 noncommittal 词表）。"""
        lowered = text.lower()
        return any(word in lowered for word in config.NONCOMMITTAL_WORDS)

    def _score(self, sample: Sample) -> MetricResult:
        questions = self._reverse_questions(sample)
        if not questions:
            return MetricResult(name=self.name, score=float("nan"), reason="no reverse questions")
        original = self.embeddings.embed_query(sample.user_input or "")
        similarities = [cosine(original, self.embeddings.embed_query(q)) for q in questions]
        all_noncommittal = all(self._is_noncommittal(q) for q in questions)
        score = sum(similarities) / len(similarities)
        if all_noncommittal:
            score *= 0.0
        return MetricResult(
            name=self.name,
            score=round(score, 6),
            reason=f"mean cosine over {len(questions)} reverse questions",
            metadata={
                "questions": questions,
                "similarities": [round(s, 6) for s in similarities],
                "all_noncommittal": all_noncommittal,
            },
        )


class AnswerCorrectness(SingleTurnMetric):
    """回答正确性：事实性（tp/fp/fn）与语义相似按权重加权。

    weights=(factuality, semantic_similarity)，顺序不可对调；weights[1]==0 时不建
    embedding（P2-12）。
    """

    name = "answer_correctness"
    required_columns = ("reference", "response")
    output_type = MetricOutputType.CONTINUOUS

    def __init__(
        self,
        weights: tuple[float, float] = config.DEFAULT_WEIGHTS,
        judge: Optional[ScriptedJudge] = None,
        embeddings: Optional[HashEmbedding] = None,
        threshold: float = config.DEFAULT_OVERLAP_THRESHOLD,
    ) -> None:
        if len(weights) != 2:
            raise ValidationError("weights must be a (factuality, semantic) pair")
        self.weights = (float(weights[0]), float(weights[1]))
        self.judge = judge
        self.threshold = threshold
        self.embeddings: Optional[HashEmbedding] = None
        if self.weights[1] > 0:
            self.embeddings = embeddings or HashEmbedding()

    def _claim_counts(self, reference: str, response: str) -> tuple[int, int, int]:
        """tp/fp/fn：reference claim 在 response 命中为 tp，其余 response 为 fp，漏答为 fn。"""
        ref_claims = split_claims(reference)
        resp_tokens = [tokenize(c) for c in split_claims(response)]
        tp = 0
        for claim in ref_claims:
            if any(token_overlap_ratio(tokenize(claim), r) >= self.threshold for r in resp_tokens):
                tp += 1
        return tp, len(resp_tokens) - tp, len(ref_claims) - tp

    @staticmethod
    def _factuality(tp: int, fp: int, fn: int) -> float:
        """事实性 F1（tp/fp/fn 口径；全空返回 0）。"""
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        if precision + recall == 0.0:
            return 0.0
        return 2 * precision * recall / (precision + recall)

    def _score(self, sample: Sample) -> MetricResult:
        reference, response = sample.reference or "", sample.response or ""
        tp, fp, fn = self._claim_counts(reference, response)
        factuality = self._factuality(tp, fp, fn)
        semantic = (
            cosine(self.embeddings.embed_query(reference), self.embeddings.embed_query(response))
            if self.embeddings is not None else 0.0
        )
        score = self.weights[0] * factuality + self.weights[1] * semantic
        return MetricResult(
            name=self.name,
            score=round(score, 6),
            reason=f"tp={tp}, fp={fp}, fn={fn}; factuality={round(factuality, 6)}",
            metadata={
                "tp": tp, "fp": fp, "fn": fn,
                "factuality": round(factuality, 6),
                "semantic": round(semantic, 6),
                "weights": list(self.weights),
            },
        )
