# -*- coding: utf-8 -*-
"""第 7 章 模型与嵌入 —— 31 家 provider 目录、chat/embedding/rerank 三类注册、
哈希嵌入与余弦相似度、词法重排打分、ModelRouter 切换与失败回退。

真实锚点：
- 模型类型 5 类：``internal/types/model.go#L14-L22``；
- 31 家 provider catalog：``internal/models/catalog/data/models.generated.json#L2``；
- Provider 定义与鉴权：``internal/models/providers/definition.go#L11-L30``；
- Embedder 接口：``internal/models/embedding/embedder.go#L18-L36``；
- Reranker 接口：``internal/models/rerank/reranker.go#L27-L38``。
mini 模块：mini_weknora/{catalog,embedding}.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import (
    MODEL_KINDS,
    PROVIDERS,
    PROVIDER_COUNT,
    HashEmbedding,
    LexicalReranker,
    ModelRegistry,
    ModelRouter,
    ScriptedChatModel,
    cosine,
)


def main() -> None:
    print(S.section("7.1 Provider 目录（31 家，顺序对齐 builtin.go）"))
    print(S.kv("provider_count", PROVIDER_COUNT))
    print(S.kv("model_kinds", list(MODEL_KINDS)))
    print(S.kv("providers", [{"id": p["id"], "name": p["name"], "kinds": p["kinds"]}
                            for p in PROVIDERS]))

    print(S.section("7.2 模型注册表：按 kind 登记 chat / embedding / rerank"))
    reg = ModelRegistry()
    reg.register("chat", "scripted-chat", provider="generic", model_id="scripted-1",
                  model_obj=ScriptedChatModel())
    reg.register("embedding", "hash-embed", provider="generic", model_id="hash-1",
                  model_obj=HashEmbedding())
    reg.register("rerank", "lexical-rerank", provider="jina", model_id="lex-1",
                  model_obj=LexicalReranker())
    print(S.kv("registered", [{"kind": e["kind"], "name": e["name"], "provider": e["provider"]}
                               for e in reg.list()]))
    print(S.kv("by_kind_chat", reg.list(kind="chat")))

    print(S.section("7.3 哈希嵌入与余弦相似度（确定性词袋分桶）"))
    embedder = HashEmbedding()
    v1 = embedder.embed("住宿费标准 350 元每晚")
    v2 = embedder.embed("住宿费用标准 350 元每晚")
    v3 = embedder.embed("供应商准入评级 A 档")
    print(S.kv("dim", len(v1)))
    print(S.kv("cosine_similar", {"similar": round(cosine(v1, v2), 6),
                                  "unrelated": round(cosine(v1, v3), 6)}))

    print(S.section("7.4 词法重排：覆盖率 + 首现位置加权"))
    reranker = LexicalReranker()
    docs = ["供应商准入评级分为 A、B、C 三档", "住宿费一线城市 350 元每晚", "出差申请在费控系统提交"]
    scored = reranker.rerank("供应商准入评级", docs)
    print(S.kv("rerank", [{"score": round(score, 6), "index": idx, "text": docs[idx]}
                          for score, idx in scored]))

    print(S.section("7.5 ModelRouter：按 kind 选择 + 失败回退链"))
    router = ModelRouter(reg, failover={"chat": ["scripted-chat", "missing-chat"]})
    answer = router.call("chat", "报销标准", ["住宿费 350 元每晚"])
    print(S.kv("answer", answer))
    print(S.kv("usage", {f"{k[0]}:{k[1]}": v for k, v in router.usage.items()}))


if __name__ == "__main__":
    main()
