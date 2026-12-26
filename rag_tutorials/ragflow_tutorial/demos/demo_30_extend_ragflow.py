# -*- coding: utf-8 -*-
"""第 30 章 二次开发 —— 四个扩展点：自定义 parser / 自定义 chunk 方法 / 自定义 DocEngine / 自定义 Agent 工具。

真实锚点：internal/parser（解析器与分块）、internal/engine（后端抽象）、internal/agent 与 internal/mcp（工具注册）；
commit 229eb4dc。mini 对应位置：chunker 模板族、DocEngine 抽象、ToolRegistry。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_ragflow import (
    AgenticRAG, Chunk, MemoryDB, MemoryDocEngine, ScriptedModel,
    chunk_document, estimate_tokens, parse_document,
)


def parse_figure_only(doc, parsed) -> list[Chunk]:
    """扩展点 1：自定义 parser，只把 figure 块解析为分块（真实侧对应 internal/parser 新解析器）。"""
    chunks: list[Chunk] = []
    for seq, block in enumerate((b for b in parsed.blocks if b.type == "figure"), start=1):
        chunks.append(Chunk(
            id=f"chunk-fig-{seq:04d}", doc_id=doc.id, kb_id=doc.kb_id,
            content=block.text, doc_name=doc.name, page_num=block.page_no,
            tokens=estimate_tokens(block.text), metadata={"parser": "figure_only"},
        ))
    return chunks


def chunk_with_prefix(doc, parsed, prefix: str = "【补充说明】") -> list[Chunk]:
    """扩展点 2：包装 chunk_document，在 naive 结果上叠加前缀后处理（真实侧对应 splitter 后处理）。"""
    base = chunk_document(doc, parsed, method="naive")
    for chunk in base:
        chunk.content = prefix + chunk.content
        chunk.metadata["chunk_method"] = "naive_prefixed"
    return base


class CountingEngine(MemoryDocEngine):
    """扩展点 3：自定义 DocEngine，索引/检索计数 + 委派 MemoryDocEngine。"""

    def __init__(self) -> None:
        super().__init__()
        self.indexed = 0
        self.searches = 0

    def index_chunks(self, chunks: list[Chunk]) -> None:
        self.indexed += len(chunks)
        super().index_chunks(chunks)

    def search(self, query, kb_ids=None, top_k=8, mode="hybrid", **kwargs):
        self.searches += 1
        return super().search(query, kb_ids=kb_ids, top_k=top_k, mode=mode, **kwargs)

    def counters(self) -> dict:
        return {"indexed": self.indexed, "searches": self.searches, "count": self.count()}


def _quote_delta(args: dict) -> dict:
    old, new = float(args["old"]), float(args["new"])
    return {"old": old, "new": new, "delta_pct": round((old - new) / old * 100, 4)}


def demo_parser() -> None:
    print(S.section("30.1 自定义 parser 模板：figure_only"))
    db = MemoryDB()
    tenant = db.create_tenant("成本工程部")
    kb = db.create_knowledgebase(tenant.id, "图示知识库")
    content = "# 线束截面说明\n[图 1: 低压线束截面图]\n端子压接高度按工艺文件控制在合格范围内。\n"
    doc = db.add_document(kb.id, tenant.id, "线束图示.pdf", content)
    parsed = parse_document(content)
    print(S.kv("blocks", [{"type": b.type, "text": b.text} for b in parsed.blocks]))
    print(S.kv("custom_chunks", [S.chunk_brief(c) for c in parse_figure_only(doc, parsed)]))


def demo_chunker() -> None:
    print(S.section("30.2 自定义 chunk 方法：naive + 前缀后处理"))
    db = MemoryDB()
    tenant = db.create_tenant("成本工程部")
    kb = db.create_knowledgebase(tenant.id, "前缀知识库")
    content = "线束单价随铜价按季度调整，年降条款另在合同附件约定。"
    doc = db.add_document(kb.id, tenant.id, "说明.txt", content)
    chunks = chunk_with_prefix(doc, parse_document(content))
    print(S.kv("chunks", [S.chunk_brief(c) for c in chunks]))


def demo_engine() -> None:
    print(S.section("30.3 自定义 DocEngine：CountingEngine 计数 + 委派"))
    fx = S.build_fixture()
    engine = CountingEngine()
    engine.index_chunks(fx.chunks)
    engine.search("铜价 线束", [fx.kb.id], top_k=3)
    engine.search("铝合金 轻量化", [fx.kb.id], top_k=3)
    print(S.kv("counters", engine.counters()))


def demo_agent_tool() -> None:
    print(S.section("30.4 自定义 Agent 工具：quote_delta 降幅计算"))
    fx = S.build_fixture()
    agent = AgenticRAG(fx.db, fx.engine, ScriptedModel(default="降幅已核算完成。"), [fx.kb.id])
    agent.registry.register(
        "quote_delta", _quote_delta, description="按新旧报价计算降幅百分比",
        scopes=("read",), required=("old", "new"),
    )
    plan = [
        {"tool": "quote_delta", "args": {"old": 12.50, "new": 11.87}, "stop": False},
        {"tool": "think", "args": {"thought": "降幅已核算，准备作答"}, "stop": True},
    ]
    result = agent.run("HX-101 报价降幅是多少？", scopes=("search", "read"), plan=plan)
    print(S.kv("steps", result.steps))
    print(S.kv("used_tools", result.used_tools))
    print(S.kv("evidence", [{"tool": e["tool"], "result": e["result"]} for e in result.evidence]))
    print(S.kv("answer", result.answer))


def main() -> None:
    demo_parser()
    demo_chunker()
    demo_engine()
    demo_agent_tool()


if __name__ == "__main__":
    main()
