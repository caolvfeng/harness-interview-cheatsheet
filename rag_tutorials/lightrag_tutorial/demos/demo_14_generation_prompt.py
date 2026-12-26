# -*- coding: utf-8 -*-
"""第 14 章 生成 prompt：模板注册、变量校验、五模式渲染与空脚本兜底回答。

演示机制（mini_lightrag）
-------------------------
- ``PROMPT_REGISTRY``：模板名 → 模板字符串；``required_variables`` 列出每个模板占位符；
- ``render`` 缺变量抛 ``ValidationError("missing prompt variable: <name>")`` 固定文案；
- 五种模式生成模板渲染后的 prompt 首行对照；
- QUERY 角色脚本返回空串时，兜底回答 ``基于 N 条证据回答：<query>``。

真实源码锚点（HKUDS/LightRAG v1.5.9，commit df498b73）
------------------------------------------------------
- 模板集中在 ``lightrag/prompt.py``（抽取 / 关键词 / naive / local / global / hybrid / mix
  生成模板）；
- 变量绑定与上下文拼接待在 ``lightrag/operate.py`` 完成；流式输出由 ``lightrag/lightrag.py``
  查询链路按 token 流回传。

口径边界
--------
mini 模板为真实侧占位符风格的教学镜像；不接外部 prompt 文件，不做真实流式回传。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _support import build_engine, extract_script, kv, section
from mini_lightrag import (
    GLOBAL_GENERATION_PROMPT,
    HYBRID_GENERATION_PROMPT,
    LOCAL_GENERATION_PROMPT,
    MIX_GENERATION_PROMPT,
    NAIVE_GENERATION_PROMPT,
    PROMPT_REGISTRY,
    LLMRole,
    QueryParam,
    RoleLLM,
    ScriptedLLM,
    ValidationError,
    render,
    required_variables,
)

QUERY = "冷链专线的温控范围是多少？"
BLOCK = "[chunk] chk-0002: 华南冷链专线使用冷藏车厢，温控二到八摄氏度"


def main() -> None:
    print(section("14.1 模板注册表与所需变量"))
    print(kv("registry_size", len(PROMPT_REGISTRY)))
    for name in sorted(PROMPT_REGISTRY):
        print(kv(name, {"variables": required_variables(PROMPT_REGISTRY[name])}))

    print(section("14.2 缺变量渲染：固定校验文案"))
    try:
        render(NAIVE_GENERATION_PROMPT, query=QUERY)
    except ValidationError as exc:
        print(kv("error_type", type(exc).__name__))
        print(kv("error_message", str(exc)))
        print(kv("status", exc.status))

    print(section("14.3 五模式生成模板渲染首行对照"))
    rendered = {
        "naive": render(NAIVE_GENERATION_PROMPT, chunk_context=BLOCK, query=QUERY),
        "local": render(LOCAL_GENERATION_PROMPT, context_data=BLOCK, query=QUERY),
        "global": render(GLOBAL_GENERATION_PROMPT, relation_context=BLOCK, query=QUERY),
        "hybrid": render(HYBRID_GENERATION_PROMPT, local_context=BLOCK, global_context=BLOCK, query=QUERY),
        "mix": render(MIX_GENERATION_PROMPT, local_context=BLOCK, global_context=BLOCK, chunk_context=BLOCK, query=QUERY),
    }
    for mode, prompt in sorted(rendered.items()):
        print(kv(mode, prompt.splitlines()[0]))

    print(section("14.4 QUERY 脚本为空：兜底回答文案"))
    llm = RoleLLM(
        extract=ScriptedLLM({LLMRole.EXTRACT: extract_script()}),
        keywords=ScriptedLLM({LLMRole.KEYWORDS: [""]}),
        query=ScriptedLLM({LLMRole.QUERY: [""]}),
        vlm=ScriptedLLM({LLMRole.VLM: []}),
    )
    engine, _ = build_engine(llm=llm)
    result = engine.query(QUERY, QueryParam(mode="local", top_k=10))
    print(kv("insufficient", result.insufficient))
    print(kv("answer", result.answer))
    print(kv("evidence_count", len(result.context.contexts)))


if __name__ == "__main__":
    main()
