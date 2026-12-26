#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_25_generation_e2e_eval.py —— 第 25 章 生成侧与端到端评测：精确匹配、忠实度、关键词覆盖

对应章节：第 25 章（端到端评测）
真实源码：haystack/components/evaluators/{answer_exact_match.py,faithfulness.py,llm_evaluator.py}
运行：.\\.venv\\Scripts\\python.exe demos\\demo_25_generation_e2e_eval.py

本章关键事实（实测 3.6.0）：
  1. 端到端 RAG 评测 = 检索指标（Recall/MRR） + 生成指标（EM / 关键词覆盖 / 忠实度）一起看，
     只跑 AnswerExactMatch 会把「答得对但换了说法」判成 0 分——它逐字比较，不做归一化。
  2. FaithfulnessEvaluator 是 LLM-as-judge：chat_generator 收到含 questions/contexts/predicted_answers
     的消息，必须回一个 JSON：{"statements": [...], "statement_scores": [0/1, ...]}；
     每题 score = statement_scores 均值；空 statements → 0；缺键 → ValueError("Missing expected keys in JSON: ...")。
  3. 输入校验：questions/contexts/predicted_answers 必须等长非空列表，否则 ValueError。
  4. raise_on_failure=False 时某题失败记 status="error"、score=nan，并从总分均值中剔除。
  5. 3.6.0 还有 ContextRelevanceEvaluator（回复键为 relevant_statements/statement_scores）、SASEvaluator（需
     sentence-transformers）、DocumentMAP/NDCGEvaluator（文档级）——离线 demo 只用 mock 回复演示 Faithfulness。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, real_available, build_mini_store, build_real_store, r6  # noqa: E402

from mini_haystack import (  # noqa: E402
    AnswerExactMatchEvaluator, ChatMessage, ChatPromptBuilder, Document, DocumentRecallEvaluator, FaithfulnessEvaluator,
    InMemoryBM25Retriever, MockChatGenerator, Pipeline, component,
)

QA = [
    ("铜价 线束 报价", "铜价上涨带动线束报价上调。", "doc::d_harness"),
    ("铝件 调价", "铝件按季度调价。", "doc::d_alum"),
    ("BOM 成本 测算", "BOM 成本 = 材料 + 工时 + 制造费用。", "doc::d_bom"),
    ("包装 物流", "无法回答。", "doc::d_logi"),
]

TEMPLATE = [ChatMessage.from_user("问：{{ query }}\n{% for d in documents -%}\n[{{ loop.index }}] {{ d.content }}\n{%- endfor %}")]


def answer_rule(messages, tools=None) -> ChatMessage:
    question_line = "\n".join(m.text or "" for m in messages).splitlines()[0]
    if "铜价" in question_line:
        return ChatMessage.from_assistant("铜价上涨带动线束报价上调。")
    if "铝件" in question_line:
        return ChatMessage.from_assistant("铝件季度调价机制：每季度复核。")
    if "BOM" in question_line:
        return ChatMessage.from_assistant("BOM 成本 = 材料 + 工时 + 制造费用。")
    return ChatMessage.from_assistant("无法回答。")


@component
class KeywordCoverageEvaluator:
    """自定义生成评测组件：参考答案的关键词（去空格/标点后的 2~4 字词片段）在预测答案里的覆盖率。"""

    @component.output_types(score=float, individual_scores=list[float])
    def run(self, reference_answers: list[str], predicted_answers: list[str], keywords: list[list[str]] | None = None) -> dict:
        if len(reference_answers) != len(predicted_answers) or not reference_answers:
            raise ValueError("reference_answers and predicted_answers must be non-empty and of the same length.")
        scores = []
        for i, (ref, pred) in enumerate(zip(reference_answers, predicted_answers)):
            terms = (keywords[i] if keywords else None) or [t for t in ref.replace("=", " ").replace("。", "").split() if t]
            hit = sum(1 for t in terms if t in pred)
            scores.append(hit / len(terms) if terms else 0.0)
        return {"score": sum(scores) / len(scores), "individual_scores": scores}


def build_mini_e2e():
    store, _n = build_mini_store(with_embeddings=True)
    p = Pipeline()
    p.add_component("bm25", InMemoryBM25Retriever(store, top_k=3))
    p.add_component("prompt", ChatPromptBuilder(template=TEMPLATE, required_variables=["query", "documents"]))
    p.add_component("gen", MockChatGenerator(response_fn=answer_rule))
    p.connect("bm25.documents", "prompt.documents")
    p.connect("prompt.prompt", "gen.messages")
    return p


def run_e2e(p):
    preds, retrieved = [], []
    for q, _, _ in QA:
        res = p.run({"bm25": {"query": q}, "prompt": {"query": q}}, include_outputs_from={"bm25"})
        preds.append(res["gen"]["replies"][0].text)
        retrieved.append(res["bm25"]["documents"])
    return preds, retrieved


def main() -> None:
    p = build_mini_e2e()
    preds, retrieved = run_e2e(p)

    section("1. 端到端跑 4 条 query：检索 top3 + 生成答案")
    for (q, gt, _), pred, docs in zip(QA, preds, retrieved):
        kv(f"Q={q}", {"top3": [d.id for d in docs], "pred": pred, "gt": gt})

    section("2. 生成侧：AnswerExactMatch（逐字） vs 自定义关键词覆盖")
    gts = [gt for _, gt, _ in QA]
    aem = AnswerExactMatchEvaluator().run(ground_truth_answers=gts, predicted_answers=preds)
    kw = KeywordCoverageEvaluator().run(
        reference_answers=gts,
        predicted_answers=preds,
        keywords=[["铜价", "线束", "上调"], ["铝件", "季度", "调价"], ["材料", "工时", "制造费用"], ["无法回答"]],
    )
    kv("AEM individual / score", (aem["individual_scores"], r6(aem["score"])))
    kv("关键词覆盖 individual / score", ([r6(x) for x in kw["individual_scores"]], r6(kw["score"])))
    kv("诊断：第 2 题 AEM=0 但覆盖=1（换了说法/多了字）", (aem["individual_scores"][1], kw["individual_scores"][1]))

    section("3. 检索侧：Recall(MULTI_HIT) 看端到端检索是否把答案文档带进来")
    rec = DocumentRecallEvaluator(mode="multi_hit", document_comparison_field="id").run(
        ground_truth_documents=[[Document(content="x", id=gt_id)] for _, _, gt_id in QA],
        retrieved_documents=retrieved,
    )
    kv("Recall(MULTI_HIT) individual / score", ([r6(x) for x in rec["individual_scores"]], r6(rec["score"])))

    section("4. FaithfulnessEvaluator：mock 裁判 JSON 回复（mini 与真实同契约）")
    judge_replies = [
        json.dumps({"statements": ["铜价上涨", "线束报价上调"], "statement_scores": [1, 1]}, ensure_ascii=False),
        json.dumps({"statements": ["铝件季度调价", "每季度复核"], "statement_scores": [1, 0]}, ensure_ascii=False),
        json.dumps({"statements": ["BOM 含材料"], "statement_scores": [1]}, ensure_ascii=False),
        json.dumps({"statements": [], "statement_scores": []}, ensure_ascii=False),
    ]
    contexts = [[d.content for d in docs] for docs in retrieved]
    f_eval = FaithfulnessEvaluator(chat_generator=MockChatGenerator(responses=judge_replies), progress_bar=False)
    fres = f_eval.run(questions=[q for q, _, _ in QA], contexts=contexts, predicted_answers=preds)
    kv("输出键", sorted(fres.keys()))
    kv("每题 status / score", [(r["status"], r6(r["score"])) for r in fres["results"]])
    kv("individual_scores / 总分", ([r6(x) for x in fres["individual_scores"]], r6(fres["score"])))
    kv("meta[0] 键", sorted(fres["meta"][0].keys()))

    section("5. Faithfulness 错误路径：缺键 / 不等长 / 非列表 / raise_on_failure=False")
    for label, fn in [
        ("回复 JSON 缺 statement_scores", lambda: FaithfulnessEvaluator(chat_generator=MockChatGenerator(responses=[json.dumps({"statements": ["a"]}, ensure_ascii=False)]), progress_bar=False).run(questions=["q"], contexts=[["c"]], predicted_answers=["a"])),
        ("statements 与 scores 不等长", lambda: FaithfulnessEvaluator(chat_generator=MockChatGenerator(responses=[json.dumps({"statements": ["a", "b"], "statement_scores": [1]})]), progress_bar=False).run(questions=["q"], contexts=[["c"]], predicted_answers=["a"])),
        ("statement_scores 非列表", lambda: FaithfulnessEvaluator(chat_generator=MockChatGenerator(responses=[json.dumps({"statements": ["a"], "statement_scores": 1})]), progress_bar=False).run(questions=["q"], contexts=[["c"]], predicted_answers=["a"])),
        ("缺 predicted_answers 输入", lambda: FaithfulnessEvaluator(chat_generator=MockChatGenerator(), progress_bar=False).run(questions=["q"], contexts=[["c"]])),
        ("三个列表长度不一致", lambda: FaithfulnessEvaluator(chat_generator=MockChatGenerator(), progress_bar=False).run(questions=["q", "q2"], contexts=[["c"]], predicted_answers=["a", "b"],)),
        ("空列表", lambda: FaithfulnessEvaluator(chat_generator=MockChatGenerator(), progress_bar=False).run(questions=[], contexts=[], predicted_answers=[])),
        ("chat_generator=None（mini 无默认 OpenAI 客户端）", lambda: FaithfulnessEvaluator()),
    ]:
        try:
            kv(label, fn())
        except Exception as e:
            kv(label, f"{type(e).__name__}: {str(e)[:74]}")

    soft = FaithfulnessEvaluator(chat_generator=MockChatGenerator(responses=["not-json", judge_replies[0]]), progress_bar=False, raise_on_failure=False)
    soft_res = soft.run(questions=["q1", "q2"], contexts=[["c1"], ["c2"]], predicted_answers=["a1", "a2"])
    kv("raise_on_failure=False：失败题 status / score", (soft_res["results"][0]["status"], str(soft_res["results"][0]["score"])))
    kv("失败题被剔除后的总分", (r6(soft_res["score"]), r6(soft_res["individual_scores"][1])))

    section("6. 真实侧对照（haystack 3.6.0）")
    if real_available():
        from haystack import Pipeline as RPipeline, Document as RDocument
        from haystack.components.builders import ChatPromptBuilder as RChatPromptBuilder
        from haystack.components.evaluators import AnswerExactMatchEvaluator as RAEM, DocumentRecallEvaluator as RRecall, FaithfulnessEvaluator as RFaith
        from haystack.components.generators.chat import MockChatGenerator as RMockGen
        from haystack.components.retrievers.in_memory import InMemoryBM25Retriever as RBM25
        from haystack.dataclasses import ChatMessage as RChatMessage

        def r_answer_rule(messages, tools=None):
            question_line = "\n".join(m.text or "" for m in messages).splitlines()[0]
            if "铜价" in question_line:
                return RChatMessage.from_assistant("铜价上涨带动线束报价上调。")
            if "铝件" in question_line:
                return RChatMessage.from_assistant("铝件季度调价机制：每季度复核。")
            if "BOM" in question_line:
                return RChatMessage.from_assistant("BOM 成本 = 材料 + 工时 + 制造费用。")
            return RChatMessage.from_assistant("无法回答。")

        rstore, _rn = build_real_store(dim=16)
        rp = RPipeline()
        rp.add_component("bm25", RBM25(document_store=rstore, top_k=3))
        rp.add_component("prompt", RChatPromptBuilder(template=[RChatMessage.from_user("问：{{ query }}\n{% for d in documents -%}\n[{{ loop.index }}] {{ d.content }}\n{%- endfor %}")], required_variables=["query", "documents"]))
        rp.add_component("gen", RMockGen(response_fn=r_answer_rule))
        rp.connect("bm25.documents", "prompt.documents")
        rp.connect("prompt.prompt", "gen.messages")
        rpreds, rretrieved = [], []
        for q, _, _ in QA:
            rr = rp.run({"bm25": {"query": q}, "prompt": {"query": q}}, include_outputs_from={"bm25"})
            rpreds.append(rr["gen"]["replies"][0].text)
            rretrieved.append(rr["bm25"]["documents"])
        kv("断言：端到端预测答案与 mini 一致", rpreds == preds)
        kv("断言：检索文档 id 与 mini 一致", [[d.id for d in ds] for ds in rretrieved] == [[d.id for d in ds] for ds in retrieved])
        raem = RAEM().run(ground_truth_answers=gts, predicted_answers=rpreds)
        kv("断言：AEM 一致", raem == aem)
        rrec = RRecall(mode="multi_hit", document_comparison_field="id").run(
            ground_truth_documents=[[RDocument(content="x", id=gt_id)] for _, _, gt_id in QA],
            retrieved_documents=rretrieved,
        )
        kv("断言：Recall(MULTI_HIT) 一致", rrec == rec)
        rctx = [[d.content for d in ds] for ds in rretrieved]
        rf = RFaith(chat_generator=RMockGen(responses=judge_replies), progress_bar=False).run(questions=[q for q, _, _ in QA], contexts=rctx, predicted_answers=rpreds)
        kv("断言：Faithfulness individual_scores 一致", [float(x) for x in rf["individual_scores"]] == [float(x) for x in fres["individual_scores"]])
        kv("真实侧每题 status/score", [(r["status"], r6(float(r["score"]))) for r in rf["results"]])
    else:
        kv("真实侧", "未安装 haystack-ai")

    section("7. 小结")
    kv("断言：AEM 把换了说法的正确答案判 0（第 2 题）", aem["individual_scores"] == [1, 0, 1, 1])
    kv("断言：关键词覆盖能救回换了说法的答案", kw["individual_scores"][1] == 1.0 and r6(kw["score"]) == 1.0)
    kv("断言：Faithfulness 总分 = (1 + 0.5 + 1 + 0)/4 = 0.625", r6(fres["score"]) == 0.625)
    kv("断言：空 statements 的题目记 0 分", fres["results"][3]["score"] == 0 and fres["results"][3]["status"] == "evaluated")
    kv("断言：raise_on_failure=False 时失败题被剔除出均分", r6(soft_res["score"]) == 1.0)


if __name__ == "__main__":
    main()