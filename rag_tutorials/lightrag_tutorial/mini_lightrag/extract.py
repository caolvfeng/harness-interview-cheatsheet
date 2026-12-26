"""实体关系抽取。

真实源码锚点
------------
- 真实 LightRAG 在 ``lightrag/operate.py`` 的 ``extract_entities_relations``
  链路中调用 EXTRACT 角色 LLM，解析实体 / 关系记录，失败后进入修复重试；
  gleaning（二轮补抽）对应真实侧 ``enable_gleaning`` 与多轮抽取配置。

mini 简化点
-----------
- LLM 响应来自 ``ScriptedLLM``：脚本可以是 JSON 对象，也可以是 prompt 模板里的
  竖线分隔记录；解析器同时容忍 ```json 围栏、尾逗号、单引号。
- gleaning 按轮次再调一次 EXTRACT 角色补抽；解析失败抛固定文案的
  ``ExtractionError``，不做静默丢弃。
"""

from __future__ import annotations

import ast
import json
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .errors import ExtractionError
from .llm import LLMRole, RoleLLM
from .prompts import EXTRACTION_PROMPT, TUPLE_DELIMITER, render

#: 候选实体类型（对应真实侧 ``ENTITY_TYPES`` 配置）。
ENTITY_TYPES: List[str] = [
    "organization",
    "person",
    "location",
    "product",
    "event",
    "concept",
    "technology",
]

#: gleaning 默认轮次（对应真实侧 gleaning 次数配置）。
EXTRACTION_GLEANING_DEFAULT: int = 1

_FENCE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)


def _strip_fence(text: str) -> str:
    match = _FENCE.search(text)
    return match.group(1) if match else text


def _strip_trailing_commas(text: str) -> str:
    return re.sub(r",(\s*[}\]])", r"\1", text)


def _loads_lenient(text: str) -> Dict[str, Any]:
    """先 json.loads，失败再 ast.literal_eval（容忍单引号）；都失败抛 ExtractionError。"""
    cleaned = _strip_trailing_commas(text.strip())
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        try:
            data = ast.literal_eval(cleaned)
        except (ValueError, SyntaxError) as exc:
            raise ExtractionError(f"invalid extraction json: {exc}") from exc
    if not isinstance(data, dict):
        raise ExtractionError("invalid extraction json: top level must be an object")
    return data


def parse_pipe_records(text: str, source_id: str) -> Dict[str, List[Dict[str, Any]]]:
    """解析竖线分隔记录格式（prompt 模板格式的教学镜像）。"""
    entities: List[Dict[str, Any]] = []
    relations: List[Dict[str, Any]] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = [p.strip() for p in line.split(TUPLE_DELIMITER)]
        if parts[0] == "ENTITY" and len(parts) >= 4:
            entities.append(
                {
                    "name": parts[1],
                    "type": parts[2],
                    "description": parts[3],
                    "source_id": source_id,
                }
            )
        elif parts[0] == "RELATION" and len(parts) >= 5:
            relations.append(
                {
                    "src": parts[1],
                    "tgt": parts[2],
                    "keywords": [k.strip() for k in parts[3].split(",") if k.strip()],
                    "description": parts[4],
                    "source_id": source_id,
                }
            )
    return {"entities": entities, "relations": relations}


def parse_extraction_json(text: str, source_id: str = "") -> Dict[str, List[Dict[str, Any]]]:
    """解析 LLM 抽取产物，返回 ``{"entities": [...], "relations": [...]}``。

    容忍：```json 围栏、尾逗号、单引号；JSON 对象优先，竖线记录兜底。
    失败抛 ``ExtractionError("invalid extraction json: <reason>")``。
    """
    if not text or not text.strip():
        raise ExtractionError("invalid extraction json: empty response")
    fenced = _strip_fence(text)
    try:
        data = _loads_lenient(fenced)
    except ExtractionError:
        # 竖线记录格式兜底；无任何可识别记录则视为非法抽取产物。
        records = parse_pipe_records(text, source_id)
        if not records["entities"] and not records["relations"]:
            raise ExtractionError("invalid extraction json: unrecognized record format")
        return records
    entities = data.get("entities", data.get("entity", []))
    relations = data.get("relations", data.get("relation", []))
    if not isinstance(entities, list) or not isinstance(relations, list):
        raise ExtractionError("invalid extraction json: entities/relations must be lists")
    normalized_entities: List[Dict[str, Any]] = []
    for ent in entities:
        if not isinstance(ent, dict):
            continue
        normalized_entities.append(
            {
                "name": str(ent.get("name", "")).strip(),
                "type": str(ent.get("type", "UNKNOWN")).strip(),
                "description": str(ent.get("description", "")).strip(),
                "source_id": str(ent.get("source_id", source_id)),
            }
        )
    normalized_relations: List[Dict[str, Any]] = []
    for rel in relations:
        if not isinstance(rel, dict):
            continue
        keywords = rel.get("keywords", [])
        if isinstance(keywords, str):
            keywords = [k.strip() for k in keywords.split(",") if k.strip()]
        normalized_relations.append(
            {
                "src": str(rel.get("src", "")).strip(),
                "tgt": str(rel.get("tgt", "")).strip(),
                "keywords": [str(k) for k in keywords],
                "description": str(rel.get("description", "")).strip(),
                "weight": float(rel.get("weight", 1.0)),
                "source_id": str(rel.get("source_id", source_id)),
            }
        )
    return {"entities": normalized_entities, "relations": normalized_relations}


def normalize_entity_record(record: Dict[str, Any], source_id: str) -> Dict[str, Any]:
    """补齐实体记录缺省字段（教学规整，供归并前统一口径）。"""
    return {
        "name": str(record.get("name", "")).strip(),
        "type": str(record.get("type", "UNKNOWN")).strip(),
        "description": str(record.get("description", "")).strip(),
        "source_id": str(record.get("source_id", source_id)),
    }


def extract_entities_relations(
    chunks: Sequence[Any],
    llm: RoleLLM,
    gleaning: int = EXTRACTION_GLEANING_DEFAULT,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """逐片段调用 EXTRACT 角色 LLM 抽取实体关系，含 gleaning 补抽。

    对应真实侧 ``operate.extract_entities_relations``：每个片段一次主抽取，
    gleaning 再补抽 ``gleaning`` 轮；所有产物汇总后交给 ``merge`` 归并。

    Args:
        chunks: ``Chunk`` 序列（需有 ``id`` 与 ``content``）。
        llm: 角色化 LLM（EXTRACT 角色）。
        gleaning: 补抽轮次，0 表示只做主抽取。

    Returns:
        ``(entities, relations)``：实体 / 关系字典列表，未做名称归并。
    """
    if gleaning < 0:
        raise ExtractionError("invalid extraction json: gleaning must be non-negative")
    entities: List[Dict[str, Any]] = []
    relations: List[Dict[str, Any]] = []

    for chunk in chunks:
        prompt = render(
            EXTRACTION_PROMPT,
            entity_types=", ".join(ENTITY_TYPES),
            tuple_delimiter=TUPLE_DELIMITER,
            record_delimiter="##",
            input_text=chunk.content,
        )
        response = llm.complete(LLMRole.EXTRACT, prompt)
        parsed = parse_extraction_json(response, source_id=chunk.id)
        entities.extend(parsed["entities"])
        relations.extend(parsed["relations"])

        for _ in range(gleaning):
            glean_prompt = f"以下抽取结果可能遗漏实体与关系，请补充遗漏项。\n文本：{chunk.content}"
            glean_response = llm.complete(LLMRole.EXTRACT, glean_prompt)
            if glean_response.strip():
                gleaned = parse_extraction_json(glean_response, source_id=chunk.id)
                entities.extend(gleaned["entities"])
                relations.extend(gleaned["relations"])

    return entities, relations
