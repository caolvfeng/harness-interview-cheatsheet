# -*- coding: utf-8 -*-
"""第 8 章 双级关键词抽取：high-level / low-level 解析与兜底规则。

演示机制
--------
1. ``keywords.extract_keywords`` 解析 ``high-level:`` / ``low-level:`` 两行响应；
2. LLM 响应为空时走 ``fallback_keywords`` 规则兜底；
3. 两级关键词的检索分工：local 用 low-level 查实体，global 用 high-level 查关系。

真实源码锚点（HKUDS/LightRAG v1.5.9，commit df498b73，仅做锚点对照）
--------------------------------------------------------------------
- 关键词抽取：``lightrag/operate.py`` 查询前调用 KEYWORDS 角色；响应 JSON 键为
  ``high_level_keywords`` / ``low_level_keywords``（下划线）；
- 检索分工：local 缺 low-level 时用 high-level 顶替，global 缺 high-level 时用
  low-level 顶替（``lightrag/operate.py`` 兜底分支）。

口径说明：mini 响应按前缀行解析；真实侧容忍 markdown 围栏 / think 标签 /
json_repair 多对象回复，mini 不复制该容错链。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_lightrag import LLMRole, RoleLLM, ScriptedLLM, extract_keywords
from mini_lightrag.keywords import HL_KEYWORDS, LL_KEYWORDS


def main() -> None:
    question = "华南冷链专线使用什么车型与温控设备"

    print(S.section("8.1 LLM 脚本响应：双级关键词解析"))
    llm = RoleLLM(keywords=ScriptedLLM({LLMRole.KEYWORDS: [S.KEYWORDS_LINE]}))
    result = extract_keywords(question, llm)
    print(S.kv("query", question))
    print(S.kv("source", result.source))
    print(S.kv(HL_KEYWORDS, result.high_level))
    print(S.kv(LL_KEYWORDS, result.low_level))

    print(S.section("8.2 空脚本：规则兜底分词"))
    fallback = extract_keywords(question, RoleLLM(keywords=ScriptedLLM({LLMRole.KEYWORDS: []})))
    print(S.kv("source", fallback.source))
    print(S.kv("high_level", fallback.high_level))
    print(S.kv("low_level", fallback.low_level))

    print(S.section("8.3 真实侧关键词协议口径"))
    print(S.kv("json_keys", ["high_level_keywords", "low_level_keywords"]))
    print(S.kv("per_list_limit", 64))
    print(S.kv("tolerance", "容忍 markdown 围栏 / think 标签 / json_repair 多对象回复，取首个含关键词的对象"))

    print(S.section("8.4 检索分工口径"))
    print(S.kv("local_path", "local / hybrid / mix：low-level 关键词 → 种子实体 → 一跳邻居 → 实体 / 关系 + 相关片段"))
    print(S.kv("global_path", "global：high-level 关键词 → 关系主题 → 关系描述"))
    print(S.kv("fallback_rule", "清单为空时跨清单兜底：实体查询缺 low 用 high 顶替，关系查询缺 high 用 low 顶替"))


if __name__ == "__main__":
    main()
