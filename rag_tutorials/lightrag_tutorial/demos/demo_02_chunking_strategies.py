# -*- coding: utf-8 -*-
"""第 2 章 文档分块：Fix / Recursive / Vector / Paragraph 四种策略与文档状态枚举。

演示机制
--------
1. ``chunker.chunk_document`` 在同一篇文档、``chunk_size=60 / chunk_overlap=10`` 下的
   块数与首块正文；四种策略在 mini 内的分发口径见 ``chunker.py``；
2. ``ChunkConfig`` 不变量校验：``overlap >= chunk_size`` 抛固定文案 ``ValidationError``；
3. 文档状态枚举：mini 4 成员对照真实侧 8 成员（含 parsing / analyzing / deleting 等）。

真实源码锚点（HKUDS/LightRAG v1.5.9，commit df498b73，仅做锚点对照）
--------------------------------------------------------------------
- 分块器注册表：``lightrag/chunker/registry.py``；``fix`` / ``recursive_character`` /
  ``semantic_vector`` / ``paragraph_semantic``；
- 默认分块参数：``lightrag/lightrag.py`` 的 CHUNK_SIZE=1200 / CHUNK_OVERLAP_SIZE=100；
  P 策略独立 DEFAULT_CHUNK_P_SIZE=2000（``lightrag/constants.py``）；
- 文档状态枚举：``lightrag/base.py`` DocStatus 8 成员。

口径说明：mini ``vector`` 策略退化为按词项滑窗，不接真实 embedding 边界切分；
token 为字符近似估算，不接 tiktoken。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_lightrag import DocStatus, ValidationError, list_statuses
from mini_lightrag.chunker import ChunkConfig, chunk_document
from mini_lightrag import STRATEGIES

# 真实侧 DocStatus 8 成员（侦察清单实测，硬编码；mini 只镜像其中 4 个）
REAL_DOC_STATUS = [
    "pending", "parsing", "analyzing", "processing",
    "preprocessed(deprecated)", "processed", "failed", "deleting",
]


def main() -> None:
    text = S.CORPUS[0]["text"]
    cfg = ChunkConfig(chunk_size=60, chunk_overlap=10)

    print(S.section("2.1 四种分块策略对比（chunk_size=60, overlap=10，同一篇文档）"))
    print(S.kv("doc_id", S.CORPUS[0]["doc_id"]))
    print(S.kv("doc_text", text))
    for strategy in STRATEGIES:
        chunks = chunk_document(text, strategy, cfg)
        first = chunks[0]
        print(S.kv(strategy, {
            "chunk_count": len(chunks),
            "first_chunk_tokens": first.tokens,
            "first_chunk_content": first.content,
        }))

    print(S.section("2.2 配置不变量：overlap >= chunk_size 的固定报错"))
    try:
        bad = ChunkConfig(chunk_size=10, chunk_overlap=10)
        bad.validate()
    except ValidationError as exc:
        print(S.kv("error_type", type(exc).__name__))
        print(S.kv("error_message", exc.message))

    print(S.section("2.3 真实侧分块默认参数（侦察清单实测）"))
    print(S.kv("chunk_size_default", 1200))
    print(S.kv("chunk_overlap_default", 100))
    print(S.kv("paragraph_size_default", 2000))
    print(S.kv("min_chunk_token_size", 64))
    print(S.kv("note", "MIN_CHUNK_TOKEN_SIZE=64 只约束配置入口；chunker 函数本体只做 overlap/size 不变量校验"))

    print(S.section("2.4 文档状态枚举：mini 成员 vs 真实侧 8 成员"))
    print(S.kv("mini_doc_status", list_statuses()))
    print(S.kv("mini_member_count", len(list(DocStatus))))
    print(S.kv("real_doc_status", REAL_DOC_STATUS))
    print(S.kv("real_member_count", len(REAL_DOC_STATUS)))
    print(S.kv("real_note", "真实侧 preprocessed 已废弃由 analyzing 替代；deleting 只用于删除恢复，不参与摄入"))


if __name__ == "__main__":
    main()
