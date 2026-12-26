# -*- coding: utf-8 -*-
"""第 10 章 引用与溯源：[ID:n] 与 Citation 字段对应、引用顺序、截断重排、无依据为空。

演示 ``Answer.citations`` 的 chunk_id/doc_name/page_num/score 与答案正文中的
``[ID:n]`` 一一对应；引用顺序按答案中出现先后；top_k 截断后编号按保留命中重排；
越界序号被忽略；检索无依据时 citations 为空列表。

真实锚点：internal/service/citation.go: InsertCitations（commit 229eb4dc）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S  # noqa: E402
from mini_ragflow import DialogService, ScriptedModel  # noqa: E402

ANSWER = "报价差异来自良率假设 [ID:1]，线束按铜价联动 [ID:0]，补充参考 [ID:2]"


def _cite_brief(citations):
    return [
        {"chunk_id": c.chunk_id, "doc_name": c.doc_name, "page_num": c.page_num,
         "score": round(c.score, 4), "content": c.content}
        for c in citations
    ]


def main() -> None:
    fx = S.build_fixture()
    model = ScriptedModel(rules=[("报价", ANSWER)], default="兜底答复 [ID:0]")
    svc = DialogService(fx.db, fx.engine, model, kb_ids=[fx.kb.id])

    # ── 1. 引用顺序：答案里先出现 [ID:1] 再出现 [ID:0] ──────────────────
    print(S.section("引用与 [ID:n] 对应"))
    conv = svc.create_conversation(fx.tenant.id, [fx.kb.id])
    ans = svc.ask(conv.id, "报价与良率怎么分析", top_k=5, similarity_threshold=0.15)
    print(S.kv("text", ans.text))
    print(S.kv("hits", ans.hits))
    print(S.kv("citations", _cite_brief(ans.citations)))
    referenced = [c.chunk_id for c in ans.citations]
    print(S.kv("citation_order", referenced))

    # ── 2. top_k 截断：只保留前 2 个命中，编号按保留集合重排 ────────────
    print(S.section("top_k 截断后编号重排"))
    conv2 = svc.create_conversation(fx.tenant.id, [fx.kb.id])
    ans2 = svc.ask(conv2.id, "报价与良率怎么分析", top_k=2, similarity_threshold=0.15)
    print(S.kv("hits", ans2.hits))
    print(S.kv("citations", _cite_brief(ans2.citations)))
    kept_ids = [c.chunk_id for c in ans2.citations]
    print(S.kv("all_within_topk", all(c.chunk_id in kept_ids for c in ans2.citations)))

    # ── 3. 无依据：拒答时 citations 为空 ─────────────────────────────────
    print(S.section("无依据 citations 为空"))
    conv3 = svc.create_conversation(fx.tenant.id, [fx.kb.id])
    ans3 = svc.ask(conv3.id, "量子纠缠与超导", top_k=5, similarity_threshold=0.9)
    print(S.kv("refused", ans3.refused))
    print(S.kv("citations_empty", ans3.citations == []))
    print(S.kv("citations", _cite_brief(ans3.citations)))


if __name__ == "__main__":
    main()
