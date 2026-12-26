# -*- coding: utf-8 -*-
"""第 20 章 配置与缓存 —— Config 默认值、校验、workspace 隔离、LLM 缓存命中。

演示机制
--------
1. ``Config.to_dict()`` 默认值一览；``Config.from_dict`` 对未知键与非法 overlap 的固定文案；
2. 两个 workspace 各建引擎，文档状态统计互不影响；
3. ``LLMCache`` 同 prompt 二次命中（hits / misses），缓存键派生与 sha256 前 12 位。

对应真实源码机制（HKUDS/LightRAG v1.5.9，commit df498b73）
-------------------------------------------------------
- 配置对象：``lightrag/config_anchor.py`` / ``config_shards.py`` / ``config_store.py``，
  默认值见 ``lightrag/lightrag.py`` dataclass 字段；
- 缓存开关：``lightrag/lightrag.py`` L1311-1314（enable_llm_cache 默认 True，
  env.example L263 示例行写 false 仅为示例值）；
- 缓存键：``lightrag/utils.py`` L1445-1457（``{mode}:{cache_type}:{hash}``，无 TTL）；
- workspace：``lightrag/namespace.py`` L6-25（命名空间隔离域）。

口径边界：mini 配置不读 ini / 环境变量；LLM 缓存在内存哈希表，不写盘；快照只记 mini 输出。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import CORPUS, extract_script, make_llm, section, kv  # noqa: E402
from mini_lightrag import (  # noqa: E402
    Config,
    LLMCache,
    ValidationError,
    create_engine,
    prompt_hash,
)


def main() -> None:
    print(section("20.1 Config 默认值一览"))
    print(kv("default_config", Config().to_dict()))

    print(section("20.2 from_dict 校验：未知键与非法 overlap"))
    try:
        Config.from_dict({"nonexistent_key": 1})
    except ValidationError as exc:
        print(kv("unknown_key_error", {"message": str(exc), "code": exc.code}))
    try:
        Config.from_dict({"chunk_size": 100, "chunk_overlap": 200})
    except ValidationError as exc:
        print(kv("overlap_error", {"message": str(exc), "code": exc.code}))
    ok = Config.from_dict({"workspace": "ws-x", "chunk_size": 800})
    print(kv("valid_config_workspace", ok.workspace))
    print(kv("valid_config_fields", {"chunk_size": ok.chunk_size, "chunk_overlap": ok.chunk_overlap, "gleaning": ok.gleaning}))

    print(section("20.3 workspace 隔离：两个引擎状态互不影响"))
    ws_a = create_engine(config=Config(workspace="ws-a"), llm=make_llm(extract=extract_script([CORPUS[0]])))
    ws_a.insert([{"doc_id": "doc-a", "text": CORPUS[0]["text"]}])
    ws_b = create_engine(config=Config(workspace="ws-b"), llm=make_llm(extract=extract_script([CORPUS[1]])))
    ws_b.insert([{"doc_id": "doc-b", "text": CORPUS[1]["text"]}])
    print(kv("ws_a_docstatus", ws_a.docstatus.summary()))
    print(kv("ws_b_docstatus", ws_b.docstatus.summary()))
    print(kv("isolation_ok", ws_a.docstatus.count() == 1 and ws_b.docstatus.count() == 1))
    print(kv("ws_a_ids", ws_a.docstatus.list_by_status("processed")))
    print(kv("ws_b_ids", ws_b.docstatus.list_by_status("processed")))

    print(section("20.4 LLM 缓存命中与键形态"))
    cache = LLMCache()
    prompt = "抽取实体：星舟物流开通华南冷链专线"
    miss_first = cache.get(prompt)
    cache.put(prompt, "cached-response")
    hit_second = cache.get(prompt)
    second_prompt = "抽取实体：云岭生鲜与年度配送合同"
    miss_second = cache.get(second_prompt)
    cache.put(second_prompt, "cached-response-2")
    hit_third = cache.get(second_prompt)
    print(kv("first_get", {"hit": miss_first}))
    print(kv("second_get", {"hit": hit_second}))
    print(kv("third_get", {"hit": hit_third}))
    print(kv("cache_snapshot", cache.snapshot()))
    digest = prompt_hash(prompt)
    print(kv("prompt_hash_prefix12", digest[:12]))
    digest2 = prompt_hash(second_prompt)
    print(kv("second_prompt_hash_prefix12", digest2[:12]))
    print(kv("real_cache_key_format", "{mode}:{cache_type}:{hash}（mini 存储键取 sha256 全量摘要）"))
    print(kv("cache_ttl", "真实侧 LLM 响应缓存无 TTL、无 expire；清理走 gc/clean 工具与清缓存接口"))
    print(kv("enable_llm_cache_default", "dataclass 默认 True；env.example 示例行 false 是示例值，非默认值"))


if __name__ == "__main__":
    main()
