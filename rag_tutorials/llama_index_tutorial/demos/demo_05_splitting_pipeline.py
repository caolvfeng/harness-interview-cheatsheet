#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_05_splitting_pipeline.py —— 第 5 章 切分与摄取管线：SentenceSplitter 与 IngestionPipeline

对应章节：第 5 章（NodeParser / SentenceSplitter / 去重 / IngestionCache / docstore upsert）
真实源码：llama-index-core/llama_index/core/node_parser/text/sentence.py、ingestion/pipeline.py
mini 模块：mini_llamaindex/splitters.py、ingestion.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_05_splitting_pipeline.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, corpus_documents  # noqa: E402

from llama_index.core.schema import Document as RealDocument  # noqa: E402
from llama_index.core.node_parser import SentenceSplitter as RealSplitter  # noqa: E402
from llama_index.core.storage.docstore import SimpleDocumentStore as RealDocStore  # noqa: E402
from llama_index.core.ingestion import (  # noqa: E402
    IngestionPipeline as RealPipeline,
    IngestionCache as RealCache,
    DocstoreStrategy as RealStrategy,
)

from mini_llamaindex import (  # noqa: E402
    Document as MiniDocument,
    SentenceSplitter as MiniSplitter,
    SimpleDocumentStore as MiniDocStore,
    IngestionPipeline as MiniPipeline,
    IngestionCache as MiniCache,
    DocstoreStrategy as MiniStrategy,
    count_tokens,
)

LONG_TEXTS = [
    {"id": "d_harness", "text": "线束选型段落：铜价每上涨 10%，低压线束单价大约上涨 4% 到 6%，采购通常按季度调价，连接端子规格与护套材质一并确认。补充：低压线束分主线与支线，主线截面积按载流余量选取，支线兼顾传感器与灯组供电，端子压接高度需抽检。"},
    {"id": "d_alum", "text": "材料选型段落：铝合金冲压件比钢板件轻 30% 左右，但材料单价高 20%，综合成本要看轻量化收益。补充：钣金件回弹与冲压工艺窗口需同步评估，表面处理方式影响防腐等级，点焊与螺栓连接并存。"},
]


def _real_docs():
    return [RealDocument(text=x["text"], doc_id=x["id"], metadata={"cat": x["id"]}) for x in LONG_TEXTS]


def _mini_docs():
    return [MiniDocument(text=x["text"], node_id=x["id"], metadata={"cat": x["id"]}) for x in LONG_TEXTS]


def _describe(nodes, token_fn):
    rows = []
    for i, n in enumerate(nodes):
        rows.append({
            "idx": i,
            "ref": n.ref_doc_id,
            "prev": n.prev_node.node_id if n.prev_node else None,
            "next": n.next_node.node_id if n.next_node else None,
            "tokens": token_fn(n.text),
        })
    return rows


def main() -> None:
    section("1. SentenceSplitter 切块（chunk_size=64, chunk_overlap=8）")
    real_sp = RealSplitter(chunk_size=64, chunk_overlap=8)
    mini_sp = MiniSplitter(chunk_size=64, chunk_overlap=8)
    real_nodes = real_sp.get_nodes_from_documents(_real_docs())
    mini_nodes = mini_sp.get_nodes_from_documents(_mini_docs())
    real_rows = _describe(real_nodes, lambda t: len(t))
    mini_rows = _describe(mini_nodes, count_tokens)
    kv("真实侧块数", len(real_rows))
    for r in real_rows:
        kv(f"真实侧 块{r['idx']}", f"ref={r['ref']} 字符数={r['tokens']} prev={'无' if r['prev'] is None else '有'} next={'无' if r['next'] is None else '有'}")
    kv("mini 侧块数", len(mini_rows))
    for r in mini_rows:
        kv(f"mini 侧 块{r['idx']}", f"ref={r['ref']} token 数={r['tokens']} prev={'无' if r['prev'] is None else '有'} next={'无' if r['next'] is None else '有'}")

    section("2. IngestionPipeline：第一次 / 第二次运行同一批文档")
    real_docs = [RealDocument(text=x["text"], doc_id=x["id"], metadata={"cat": x["cat"]}) for x in corpus_documents()]
    real_ds = RealDocStore()
    real_pipe = RealPipeline(transformations=[real_sp], cache=RealCache(), docstore=real_ds)
    real_out1 = real_pipe.run(documents=real_docs)
    real_n_after1 = len(real_ds.docs)
    real_out2 = real_pipe.run(documents=real_docs)
    real_n_after2 = len(real_ds.docs)
    kv("真实侧 第一次产出节点数", len(real_out1))
    kv("真实侧 第一次后 docstore 节点数", real_n_after1)
    kv("真实侧 第二次产出节点数（重复跳过）", len(real_out2))
    kv("真实侧 第二次后 docstore 节点数", real_n_after2)

    mini_docs = [MiniDocument(text=x["text"], node_id=x["id"], metadata={"cat": x["cat"]}) for x in corpus_documents()]
    mini_ds = MiniDocStore()
    mini_pipe = MiniPipeline(transformations=[mini_sp], cache=MiniCache(), docstore=mini_ds)
    mini_out1 = mini_pipe.run(mini_docs)
    mini_n_after1 = len(mini_ds.docs)
    mini_out2 = mini_pipe.run(mini_docs)
    mini_n_after2 = len(mini_ds.docs)
    mini_report2 = mini_pipe.last_report
    kv("mini 侧 第一次产出节点数", len(mini_out1))
    kv("mini 侧 第一次后 docstore 节点数", mini_n_after1)
    kv("mini 侧 第二次产出节点数（重复跳过）", len(mini_out2))
    kv("mini 侧 第二次后 docstore 节点数", mini_n_after2)
    kv("mini 侧 第二次 duplicates_skipped", mini_report2["duplicates_skipped"])
    kv("mini 侧 第二次 nodes_out", mini_report2["nodes_out"])
    kv("mini 侧 第二次 cache_hits", mini_report2["cache_hits"])

    section("3. DocstoreStrategy 口径对照")
    kv("真实侧策略取值", [m.value for m in RealStrategy])
    kv("mini 侧策略取值", [m.value for m in MiniStrategy])
    kv("真实侧是否有 UPDATE 策略", hasattr(RealStrategy, "UPDATE"))
    kv("mini 侧是否有 UPDATE 策略", hasattr(MiniStrategy, "UPDATE"))

    section("4. 对照小结")
    real_refs = {r["ref"] for r in real_rows}
    mini_refs = {r["ref"] for r in mini_rows}
    same_source = real_refs == mini_refs == {"d_alum", "d_harness"}
    same_boundary = (real_rows[0]["prev"] is None and real_rows[-1]["next"] is None
                     and mini_rows[0]["prev"] is None and mini_rows[-1]["next"] is None)
    same_dedup_count = real_n_after1 == real_n_after2 and mini_n_after1 == mini_n_after2
    same_second_empty = len(real_out2) == 0 and len(mini_out2) == 0
    kv("真实侧第二次是否跳过重复（out2=0）", len(real_out2) == 0)
    kv("mini 侧第二次是否跳过重复（out2=0）", len(mini_out2) == 0)
    kv("断言1：每块 SOURCE 指向的文档两侧一致", same_source)
    kv("断言2：首块无前驱、末块无后继的拓扑两侧一致", same_boundary)
    kv("断言3：第二次运行后两侧 docstore 节点数都不增加", same_dedup_count)
    kv("断言4：第二次运行两侧产出节点数都为 0（按内容哈希去重生效）", same_second_empty)
    kv(
        "已知差异",
        "真实与 mini 分词器/切块算法不同，块数与每块 token 数不做相等断言；策略枚举口径不同：真实为 "
        "upserts/duplicates_only/upserts_and_delete（无 UPDATE），mini 为 upserts/duplicates_only/update"
        "（mini 把 UPDATE 独立成策略：先按 doc_id/内容哈希找到旧记录，删旧节点再重算）。两侧 UPSERTS/"
        "DUPLICATES_ONLY 遇到已处理文档都按内容哈希跳过，第二次运行均不重复产出；真实管线无 vector_store "
        "时 upsert 回退 duplicates_only。mini 去重键为文档整体 md5(text) 哈希，真实 doc_hash 口径为 "
        "sha256(text+metadata)，哈希值本身不做相等断言。",
    )


if __name__ == "__main__":
    main()
