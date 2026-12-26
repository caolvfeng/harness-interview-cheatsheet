#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""demo_06_embeddings.py —— 第 6 章 Embedding：从文本到向量与批量边界

对应章节：第 6 章（BaseEmbedding / 批量 embedding / 余弦相似度 / MockEmbedding 常量坑）
真实源码：llama-index-core/llama_index/core/base/embeddings/base.py、embeddings/mock_embed_model.py
mini 模块：mini_llamaindex/embeddings.py
运行：.\\.venv\\Scripts\\python.exe demos\\demo_06_embeddings.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _support import section, kv, DeterministicEmbedding  # noqa: E402

from llama_index.core.embeddings import MockEmbedding as RealConstantMock  # noqa: E402
from llama_index.core.base.embeddings.base import similarity as real_similarity, SimilarityMode  # noqa: E402

from mini_llamaindex import MockEmbedding as MiniMockEmbedding, cosine_similarity  # noqa: E402

TEXT_A = "线束选型：铜价上涨带动低压线束单价上行。"
TEXT_B = "成本预测：动力电池包季度成本下调，毛利改善。"
TEXT_C = "包装物流：出口件改用可循环包装，返空运费另算。"


def main() -> None:
    section("1. 哈希袋词向量：同一文本两侧逐位一致")
    real_emb = DeterministicEmbedding(16)
    mini_emb = MiniMockEmbedding(16)
    va_real = real_emb.get_text_embedding(TEXT_A)
    va_mini = mini_emb.get_text_embedding(TEXT_A)
    kv("真实侧 前 4 维", [round(x, 4) for x in va_real[:4]])
    kv("mini 侧 前 4 维", [round(x, 4) for x in va_mini[:4]])
    kv("向量逐位相等", va_real == va_mini)

    section("2. 批量向量与查询向量边界")
    batch_real = real_emb.get_text_embedding_batch([TEXT_A, TEXT_B])
    batch_mini = mini_emb.get_text_embedding_batch([TEXT_A, TEXT_B])
    kv("真实侧 batch 长度", len(batch_real))
    kv("mini 侧 batch 长度", len(batch_mini))
    kv("batch 两侧逐位相等", batch_real == batch_mini)
    kv("真实侧 get_query==get_text", real_emb.get_query_embedding(TEXT_A) == real_emb.get_text_embedding(TEXT_A))
    kv("mini 侧 get_query==get_text", mini_emb.get_query_embedding(TEXT_A) == mini_emb.get_text_embedding(TEXT_A))

    section("3. 余弦相似度三对文本（两侧同算法）")
    pairs = [(TEXT_A, TEXT_A), (TEXT_A, TEXT_B), (TEXT_A, TEXT_C)]
    for i, (x, y) in enumerate(pairs):
        vx_r, vy_r = real_emb.get_text_embedding(x), real_emb.get_text_embedding(y)
        vx_m, vy_m = mini_emb.get_text_embedding(x), mini_emb.get_text_embedding(y)
        sr = round(real_similarity(vx_r, vy_r, mode=SimilarityMode.DEFAULT), 4)
        sm = round(cosine_similarity(vx_m, vy_m), 4)
        kv(f"对{i + 1} 真实侧 score", sr)
        kv(f"对{i + 1} mini 侧 score", sm)
        kv(f"对{i + 1} 两侧一致", sr == sm)

    section("4. 真实 MockEmbedding 常量向量坑（不分文本）")
    const = RealConstantMock(embed_dim=8)
    c1 = const.get_text_embedding("第一段完全不同的文本")
    c2 = const.get_text_embedding("第二段又一段不相干的文本")
    kv("真实 MockEmbedding 前 3 维", c1[:3])
    kv("两段不同文本向量相同", c1 == c2)
    kv("mini MockEmbedding 前 3 维（哈希袋词向量，非常量）", mini_emb.get_text_embedding(TEXT_A)[:3])

    section("5. 对照小结")
    same_vector = va_real == va_mini
    same_batch = batch_real == batch_mini
    same_cos = all(
        round(real_similarity(real_emb.get_text_embedding(x), real_emb.get_text_embedding(y),
                               mode=SimilarityMode.DEFAULT), 4)
        == round(cosine_similarity(mini_emb.get_text_embedding(x), mini_emb.get_text_embedding(y)), 4)
        for x, y in pairs
    )
    same_self = (round(real_similarity(va_real, va_real, mode=SimilarityMode.DEFAULT), 4) == 1.0
                 and round(cosine_similarity(va_mini, va_mini), 4) == 1.0)
    kv("断言1：同一文本两侧向量逐位相等", same_vector)
    kv("断言2：批量向量两侧逐位相等", same_batch)
    kv("断言3：三对余弦分数两侧一致到 4 位小数", same_cos)
    kv("断言4：自相似两侧都为 1.0", same_self)
    kv(
        "已知差异",
        "真实内置 MockEmbedding 对所有文本返回常量 [0.5]*dim（检索排序无意义）；mini 用哈希袋词向量替换了它，"
        "不同文本向量不同。真实 similarity 在 base/embeddings/base.py，内部用 numpy 计算；mini 用纯 Python 点积/范数，"
        "归一化后结果一致到 4 位小数。",
    )


if __name__ == "__main__":
    main()
