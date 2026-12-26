# -*- coding: utf-8 -*-
"""第 5 章 分块与知识建模 —— 五种策略 fixed/heading/parent_child/faq/table 对比，
打印 heading_path、metadata、FAQ 对与父子块关系。

真实锚点：
- ChunkingConfig：``internal/types/knowledgebase.go#L268-L310``；
- 分块策略常量：``internal/infrastructure/chunker/strategy.go#L18-L23``；
- 默认块大小 512 / 重叠 80：``internal/infrastructure/chunker/splitter.go#L83-L107``；
- FAQ 块 metadata：``internal/types/faq.go#L17-L27``。
mini 模块：mini_weknora/chunker.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import (
    ChunkConfig,
    STRATEGIES,
    ValidationError,
    chunk_document,
    faq_pairs_from_md,
    heading_path,
    make_parent_child,
    parse_document,
)

DOC = """# 报销常见问题

## 报销时限
出差返程后 7 个工作日内提交报销，逾期须说明原因。

## 标准问答
Q: 住宿费标准是多少
A: 一线城市 350 元/晚，其他城市 260 元/晚。
Q: 餐补按什么标准
A: 一线城市 60 元/天，其他城市 50 元/天。

| 费用类别 | 一线城市 | 其他城市 |
| --- | --- | --- |
| 市内交通 | 80 元/天 | 50 元/天 |
| 住宿 | 350 元/晚 | 260 元/晚 |
"""


def run_strategy(strategy: str) -> list:
    cfg = ChunkConfig(strategy=strategy, chunk_size=120, overlap=20, parent_size=300)
    parsed = parse_document("faq.md", DOC)
    chunks = chunk_document(parsed, cfg, "tenant-1", "kb-1", "doc-1")
    return S.chunks_brief(chunks)


def main() -> None:
    print(S.section("5.1 支持的分块策略"))
    print(S.kv("strategies", list(STRATEGIES)))

    for strategy in ("fixed", "heading", "parent_child", "faq", "table"):
        print(S.section(f"5.2 策略 {strategy}"))
        briefs = run_strategy(strategy)
        print(S.kv("chunk_count", len(briefs)))
        print(S.kv("chunks", briefs))

    print(S.section("5.3 heading_path 累积标题层级"))
    print(S.kv("path", heading_path(DOC.splitlines())))

    print(S.section("5.4 FAQ 对抽取"))
    print(S.kv("pairs", faq_pairs_from_md(DOC)))

    print(S.section("5.5 父子块聚合（make_parent_child）"))
    children = [{"content": f"第 {i} 段正文内容，用于演示父子聚合。"} for i in range(1, 5)]
    parents, kids = make_parent_child(children, chunk_size=120, parent_size=30)
    print(S.kv("parent_count", len(parents)))
    print(S.kv("child_parent_ids", [c["parent_id"] for c in kids]))

    print(S.section("5.6 配置校验：overlap 不得大于等于 chunk_size"))
    try:
        ChunkConfig(strategy="fixed", chunk_size=100, overlap=100)
    except ValidationError as exc:
        print(S.kv("overlap_invalid", {"message": str(exc)}))


if __name__ == "__main__":
    main()
