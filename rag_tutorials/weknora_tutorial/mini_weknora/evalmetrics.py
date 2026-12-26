"""评测指标：检索、引用、忠实度、拒答、BLEU/ROUGE、Wiki 质量、Agent 工具成功率。

真实源码锚点
------------
- 真实评测入口：``internal/types/evaluation.go``；端到端抽检与报告由服务侧生成。
- 检索指标对应真实 RAG 链路的离线评估；BLEU/ROUGE 在真实侧使用第三方 NLP 库。

mini 简化点
-----------
- 全部确定性、只依赖标准库；``bleu`` 为简化 n-gram 精度，``rouge_l`` 为 LCS F1，
  **不是真实第三方库实现**，仅用于教学演示指标形态与计算口径。
"""

from __future__ import annotations

from typing import Any, Dict, List, Sequence, Set

from .embedding import tokenize


def _as_set(values: Sequence[str]) -> Set[str]:
    return set(values)


def recall_at_k(relevant: Set[str], retrieved: Sequence[str], k: int) -> float:
    """召回率：top-k 命中的相关条目数 / 相关条目总数。"""
    if not relevant:
        return 0.0
    top = list(retrieved)[:k]
    return len(relevant & set(top)) / len(relevant)


def mrr(relevant: Set[str], retrieved: Sequence[str]) -> float:
    """平均倒数排名：第一个命中相关条目的 1/rank，无命中为 0。"""
    for rank, item in enumerate(retrieved, start=1):
        if item in relevant:
            return 1.0 / rank
    return 0.0


def citation_accuracy(predicted: Sequence[Dict[str, Any]], gold_chunk_ids: Set[str]) -> float:
    """引用准确率：预测引用中属于 gold 证据集合的比例。"""
    if not predicted:
        return 0.0
    correct = sum(1 for c in predicted if c.get("chunk_id") in gold_chunk_ids)
    return correct / len(predicted)


def faithfulness_proxy(answer: str, evidence: Sequence[str]) -> float:
    """忠实度代理指标：答案词项被证据覆盖的比例（非 NLI 判断）。"""
    answer_tokens = tokenize(answer)
    if not answer_tokens:
        return 0.0
    evidence_tokens = set(tokenize(" ".join(evidence)))
    covered = sum(1 for t in answer_tokens if t in evidence_tokens)
    return covered / len(answer_tokens)


def refusal_accuracy(predicted_refusal: Sequence[bool], gold_refusal: Sequence[bool]) -> float:
    """拒答准确率：预测拒答与标注拒答一致的比例。"""
    if not predicted_refusal:
        return 0.0
    correct = sum(1 for p, g in zip(predicted_refusal, gold_refusal) if p == g)
    return correct / len(predicted_refusal)


def _ngrams(tokens: Sequence[str], n: int) -> List[tuple[str, ...]]:
    return [tuple(tokens[i:i + n]) for i in range(max(len(tokens) - n + 1, 0))]


def bleu(reference: str, candidate: str, max_ngram: int = 2) -> float:
    """简化 BLEU：1~max_ngram 精度几何平均（不做长度惩罚的完整 WER 近似）。"""
    ref = tokenize(reference)
    cand = tokenize(candidate)
    if not cand:
        return 0.0
    precisions: List[float] = []
    for n in range(1, max_ngram + 1):
        ref_grams = _ngrams(ref, n)
        cand_grams = _ngrams(cand, n)
        if not cand_grams:
            precisions.append(0.0)
            continue
        from collections import Counter
        ref_counter = Counter(ref_grams)
        cand_counter = Counter(cand_grams)
        matches = sum(min(count, ref_counter.get(gram, 0)) for gram, count in cand_counter.items())
        precisions.append(matches / len(cand_grams))
    if any(p == 0.0 for p in precisions):
        return 0.0
    score = 1.0
    for p in precisions:
        score *= p
    return score ** (1.0 / len(precisions))


def _lcs(a: Sequence[str], b: Sequence[str]) -> int:
    dp = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i, x in enumerate(a, start=1):
        for j, y in enumerate(b, start=1):
            dp[i][j] = dp[i - 1][j - 1] + 1 if x == y else max(dp[i - 1][j], dp[i][j - 1])
    return dp[len(a)][len(b)]


def rouge_l(reference: str, candidate: str) -> float:
    """简化 ROUGE-L：LCS 的 F1。"""
    ref = tokenize(reference)
    cand = tokenize(candidate)
    if not ref or not cand:
        return 0.0
    lcs = _lcs(ref, cand)
    if lcs == 0:
        return 0.0
    precision = lcs / len(cand)
    recall = lcs / len(ref)
    return 2 * precision * recall / (precision + recall)


def wiki_coverage(gold_concepts: Sequence[str], wiki_pages: Sequence[Dict[str, Any]]) -> float:
    """Wiki 覆盖率：gold 概念出现在 Wiki 标题或正文中的比例。"""
    if not gold_concepts:
        return 0.0
    corpus = " ".join(p.get("title", "") + " " + p.get("markdown", "") for p in wiki_pages)
    covered = sum(1 for concept in gold_concepts if concept in corpus)
    return covered / len(gold_concepts)


def wiki_accuracy(facts: Sequence[str], source_text: str) -> float:
    """Wiki 事实准确率：事实能在来源文本中找到词项支撑的比例。"""
    if not facts:
        return 0.0
    supported = sum(1 for fact in facts if fact in source_text)
    return supported / len(facts)


def agent_tool_success(tool_results: Sequence[bool]) -> float:
    """Agent 工具成功率：成功工具调用数 / 工具调用总数。"""
    if not tool_results:
        return 0.0
    return sum(1 for ok in tool_results if ok) / len(tool_results)
