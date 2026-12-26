# -*- coding: utf-8 -*-
"""第 3 章 实体关系抽取：JSON 抽取容错、坏 JSON 报错、gleaning 二轮补抽。

演示机制
--------
1. ``extract.parse_extraction_json`` 对正常 JSON、```json 围栏、尾逗号、单引号的容忍；
   不可识别文本抛固定文案 ``ExtractionError``；
2. ``extract.extract_entities_relations`` 在 gleaning=0 与 gleaning=1 下的 EXTRACT 调用
   次数与产物数；gleaning 脚本返回空串时产物数不增加（对照真实侧 gleaning 仅 >0 追加
   一轮，空补抽不产生新实体 / 关系）。

真实源码锚点（HKUDS/LightRAG v1.5.9，commit df498b73，仅做锚点对照）
--------------------------------------------------------------------
- 抽取产物解析：``lightrag/operate.py`` 的 ``_process_json_extraction_result``，用
  ``tolerant_load_json_dict`` 剥围栏 / 修残缺对象；不可恢复返回空 dict + warning，
  不会再调一次 LLM 返工；
- gleaning 轮次：``lightrag/constants.py`` DEFAULT_MAX_GLEANING=1，``operate.py`` 仅判
  ``>0``，最多追加一轮 glean。

口径说明：mini 的单引号容错走 ``ast.literal_eval``，尾逗号在 json 解析前统一剥除；
解析失败即上抛，不做静默丢弃。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_lightrag import LLMRole, RoleLLM, ScriptedLLM, Chunk
from mini_lightrag.errors import ExtractionError
from mini_lightrag.extract import extract_entities_relations, parse_extraction_json

ENTITY_BODY = {
    "entities": [
        {"name": "星舟物流", "type": "organization", "description": "区域物流企业，总部设在南山"}
    ],
    "relations": [
        {"src": "星舟物流", "tgt": "自动分拣线", "keywords": ["提供", "设备"],
         "description": "星舟物流提供自动分拣线"}
    ],
}


def _probe(label: str, text: str) -> None:
    try:
        parsed = parse_extraction_json(text, source_id="chk-0001")
        names = [e["name"] for e in parsed["entities"]]
        print(S.kv(f"{label}.entities", names))
        print(S.kv(f"{label}.relations", len(parsed["relations"])))
    except ExtractionError as exc:
        print(S.kv(f"{label}.error_type", type(exc).__name__))
        print(S.kv(f"{label}.error_message", exc.message))


def main() -> None:
    body = json.dumps(ENTITY_BODY, ensure_ascii=False)

    print(S.section("3.1 JSON 容错：正常 / 围栏 / 尾逗号 / 单引号 / 坏文本"))
    _probe("正常 JSON", body)
    _probe("围栏 JSON", f"```json\n{body}\n```")
    _probe("尾逗号", '{"entities": [{"name": "星舟物流",},], "relations": [{"src": "星舟物流", "tgt": "自动分拣线",},],}')
    _probe("单引号", "{'entities': [{'name': '星舟物流', 'type': 'organization', 'description': '区域物流企业'}], 'relations': [{'src': '星舟物流', 'tgt': '自动分拣线', 'keywords': ['提供'], 'description': '星舟物流提供自动分拣线'}]}")
    _probe("坏文本", "抱歉，我无法抽取该文本中的实体与关系。")

    # gleaning 对照：同一片段，gleaning=0 / 1 各跑一次；gleaning 响应给空串。
    chunk = Chunk(id="chk-0001", content=S.CORPUS[0]["text"], tokens=80, doc_id="doc-a", chunk_order=0)

    print(S.section("3.2 gleaning 对照：EXTRACT 调用次数与产物数"))
    for gleaning in (0, 1):
        script = [body] + [""] * gleaning
        llm = RoleLLM(extract=ScriptedLLM({LLMRole.EXTRACT: script}))
        entities, relations = extract_entities_relations([chunk], llm, gleaning=gleaning)
        extract_calls = llm.routes[LLMRole.EXTRACT.value]
        print(S.kv(f"gleaning={gleaning}", {
            "extract_calls": extract_calls,
            "entities": len(entities),
            "relations": len(relations),
            "entity_names": sorted(e["name"] for e in entities),
        }))

    print(S.section("3.3 真实侧口径"))
    print(S.kv("gleaning_note", "真实侧 gleaning 仅判 >0：0 关闭二轮补抽，>0 也只追加一轮；空补抽不产生新产物"))
    print(S.kv("repair_note", "真实侧坏 JSON 本地修复，不可恢复返回空 dict + warning，不触发二次模型修复"))


if __name__ == "__main__":
    main()
