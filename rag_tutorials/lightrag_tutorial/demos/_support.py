# -*- coding: utf-8 -*-
"""demos/_support.py —— 29 个 LightRAG 案例共用的运行环境、固定语料、快照工具与小工厂。

设计要点：
1. 只依赖标准库 + ``mini_lightrag``（零第三方依赖）。真实 HKUDS/LightRAG（v1.5.9，commit
   df498b73）是 Python 包但本教程未安装、未运行；对照阅读走真实源码锚点（讲义里的
   ``{{include:real:...}}``），本模块不探测真实源码是否存在。
2. 全部离线、全部确定性：无 random、无时间、无 uuid；集合迭代前先 ``sorted()``；
   ID 由 ``mini_lightrag`` 引擎内部计数器生成（chk-0001…），跨机、跨进程一致。
3. 输出归一化：绝对路径 / UUID / 32 位 hex / ISO 时间戳替换成占位符，
   保证 VM 与 Windows 两端快照逐字节一致。
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "outputs" / "_work"
EXPECTED = ROOT / "outputs" / "expected"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from mini_lightrag import (  # noqa: E402
    Config,
    LLMRole,
    QueryMode,
    QueryParam,
    RoleLLM,
    ScriptedLLM,
    chunk_document,
    create_engine,
)
from mini_lightrag.chunker import ChunkConfig  # noqa: E402

_UUID_RE = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
_HEX32_RE = re.compile(r"\b[0-9a-fA-F]{32}\b")
_TS_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?")


# ───────────────────────────── 输出与快照 ─────────────────────────────


def fresh_dir(name: str) -> Path:
    """清理并重建 ``outputs/_work/<name>`` 目录，返回路径（各 demo 用自己 stem 命名）。"""
    d = WORK / name
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True, exist_ok=True)
    return d


def dumps(obj: Any) -> str:
    """确定性 JSON 序列化：中文不转义、键排序、对象转字符串兜底。"""
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, default=str)


def section(title: str) -> str:
    """返回可直接 print 的小节标题行。"""
    return f"\n== {title} =="


def kv(key: str, value: Any) -> str:
    """返回可直接 print 的键值行（value 走 dumps，保证确定性）。"""
    return f"- {key}: {dumps(value)}"


def normalize(text: str) -> str:
    """把不确定的绝对路径 / UUID / hex / 时间戳替换为占位符后归一换行。"""
    out = text.replace("\r\n", "\n")
    for raw, tag in ((str(WORK), "<WORK>"), (str(EXPECTED), "<EXPECTED>"), (str(ROOT), "<ROOT>")):
        q = raw.replace("\\", "/")
        out = out.replace(q, tag).replace(raw, tag)
    out = _UUID_RE.sub("<UUID>", out)
    out = _HEX32_RE.sub("<HEX32>", out)
    out = _TS_RE.sub("<TS>", out)
    return out.rstrip() + "\n"


def snapshot_path(stem: str) -> Path:
    return EXPECTED / f"{stem}.txt"


# ───────────────────────────── 固定语料（4 篇虚构物流文档） ─────────────────────────────
#
# 语料一次定稿，29 个案例与讲义逐字引用。全部为虚构内容（星舟物流、云岭生鲜等均为
# 教学虚构实体），不涉及任何真实公司数据。四篇文档刻意埋入跨文档共享实体
# （星舟物流、冷藏车厢），供归并、合并描述、删除一致性与检索对比复用。

CORPUS: List[Dict[str, str]] = [
    {
        "doc_id": "doc-a",
        "text": "星舟物流是一家区域物流企业，总部设在南山。星舟物流在南山区建成智能分拨中心，分拨中心部署了自动分拣线。自动分拣线由星舟科技提供，每天可处理十二万件包裹。",
    },
    {
        "doc_id": "doc-b",
        "text": "星舟物流开通了华南冷链专线，连接广州与深圳。华南冷链专线使用冷藏车厢，温控范围为二到八摄氏度。华南冷链专线由运营部负责，运营部经理是陈思远。",
    },
    {
        "doc_id": "doc-c",
        "text": "云岭生鲜是星舟物流的长期客户。云岭生鲜与星舟物流签订年度配送合同，合同约定次日达时效。云岭生鲜委托星舟物流配送生鲜，配送过程要求全程温控。",
    },
    {
        "doc_id": "doc-d",
        "text": "星舟物流上线了智能调度系统，用于排班与路径规划。智能调度系统读取冷藏车厢的温度数据，并生成调度建议。智能调度系统由信息部运维。",
    },
]

# 每篇文档对应的“LLM 抽取产物”（ScriptedLLM 的 EXTRACT 角色脚本）。
# 形态与真实侧 JSON 抽取产物一致：{"entities": [...], "relations": [...]}。
EXTRACT_BY_DOC: Dict[str, str] = {
    "doc-a": json.dumps(
        {
            "entities": [
                {"name": "星舟物流", "type": "organization", "description": "区域物流企业，总部设在南山"},
                {"name": "南山分拨中心", "type": "facility", "description": "星舟物流在南山区的智能分拨中心"},
                {"name": "自动分拣线", "type": "system", "description": "部署在南山分拨中心，每天可处理十二万件包裹"},
                {"name": "星舟科技", "type": "organization", "description": "自动分拣线的提供方"},
            ],
            "relations": [
                {"src": "星舟物流", "tgt": "南山分拨中心", "keywords": ["运营", "分拨"], "description": "星舟物流运营南山分拨中心"},
                {"src": "南山分拨中心", "tgt": "自动分拣线", "keywords": ["部署", "分拣"], "description": "南山分拨中心部署自动分拣线"},
                {"src": "星舟科技", "tgt": "自动分拣线", "keywords": ["提供", "设备"], "description": "星舟科技提供自动分拣线"},
            ],
        },
        ensure_ascii=False,
    ),
    "doc-b": json.dumps(
        {
            "entities": [
                {"name": "华南冷链专线", "type": "route", "description": "连接广州与深圳的冷链运输线路"},
                {"name": "冷藏车厢", "type": "equipment", "description": "温控范围为二到八摄氏度的运输车厢"},
                {"name": "运营部", "type": "department", "description": "负责华南冷链专线的部门"},
                {"name": "陈思远", "type": "person", "description": "运营部经理"},
            ],
            "relations": [
                {"src": "星舟物流", "tgt": "华南冷链专线", "keywords": ["开通", "线路"], "description": "星舟物流开通华南冷链专线"},
                {"src": "华南冷链专线", "tgt": "冷藏车厢", "keywords": ["使用", "温控"], "description": "华南冷链专线使用冷藏车厢"},
                {"src": "陈思远", "tgt": "运营部", "keywords": ["任职", "经理"], "description": "陈思远是运营部经理"},
            ],
        },
        ensure_ascii=False,
    ),
    "doc-c": json.dumps(
        {
            "entities": [
                {"name": "云岭生鲜", "type": "organization", "description": "星舟物流的长期客户"},
                {"name": "年度配送合同", "type": "contract", "description": "云岭生鲜与星舟物流签订的年度配送合同"},
                {"name": "次日达时效", "type": "service_level", "description": "年度配送合同约定的送达时效"},
            ],
            "relations": [
                {"src": "星舟物流", "tgt": "云岭生鲜", "keywords": ["客户", "配送"], "description": "云岭生鲜委托星舟物流配送生鲜"},
                {"src": "年度配送合同", "tgt": "次日达时效", "keywords": ["约定", "时效"], "description": "年度配送合同约定次日达时效"},
            ],
        },
        ensure_ascii=False,
    ),
    "doc-d": json.dumps(
        {
            "entities": [
                {"name": "智能调度系统", "type": "system", "description": "用于排班与路径规划的调度系统"},
                {"name": "信息部", "type": "department", "description": "负责智能调度系统运维的部门"},
            ],
            "relations": [
                {"src": "星舟物流", "tgt": "智能调度系统", "keywords": ["上线", "系统"], "description": "星舟物流上线智能调度系统"},
                {"src": "智能调度系统", "tgt": "冷藏车厢", "keywords": ["读取", "温度数据"], "description": "智能调度系统读取冷藏车厢的温度数据"},
                {"src": "信息部", "tgt": "智能调度系统", "keywords": ["运维", "系统"], "description": "信息部运维智能调度系统"},
            ],
        },
        ensure_ascii=False,
    ),
}

# 默认双级关键词响应（KEYWORDS 角色脚本）与默认回答（QUERY 角色脚本）。
KEYWORDS_LINE = "high-level: 冷链, 分拣线, 调度系统\nlow-level: 星舟物流, 华南冷链专线, 冷藏车厢"
QUERY_ANSWER = "星舟物流开通华南冷链专线，使用冷藏车厢，并与云岭生鲜签订年度配送合同约定次日达时效。"


# ───────────────────────────── 小工厂 ─────────────────────────────


def count_chunks(
    docs: Sequence[Dict[str, str]] = CORPUS,
    strategy: str = "fix",
    chunk_size: int = 1200,
    chunk_overlap: int = 100,
) -> int:
    """按给定分块配置计算语料会被切成多少片段（供组装 EXTRACT 脚本长度用）。"""
    cfg = ChunkConfig(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    return sum(len(chunk_document(d["text"], strategy, cfg)) for d in docs)


def extract_script(
    docs: Sequence[Dict[str, str]] = CORPUS,
    strategy: str = "fix",
    chunk_size: int = 1200,
    chunk_overlap: int = 100,
    gleaning: int = 0,
) -> List[str]:
    """按“每篇文档每个片段一次主抽取 + gleaning 轮补抽”拼出 EXTRACT 脚本。

    ``gleaning`` 轮补抽的响应给空串（表示“无遗漏”），与真实侧 gleaning 产物可为空一致。
    """
    cfg = ChunkConfig(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    script: List[str] = []
    for d in docs:
        n = len(chunk_document(d["text"], strategy, cfg))
        body = EXTRACT_BY_DOC.get(d["doc_id"], json.dumps({"entities": [], "relations": []}, ensure_ascii=False))
        for _ in range(n):
            script.append(body)
            script.extend([""] * gleaning)
    return script


def make_llm(
    extract: Optional[Sequence[str]] = None,
    keywords: Optional[Sequence[str]] = None,
    query: Optional[Sequence[str]] = None,
    vlm: Optional[Sequence[str]] = None,
) -> RoleLLM:
    """构造四角色 ``RoleLLM``；未给的脚本按“够用即可”的默认量补齐。"""
    if extract is None:
        extract = extract_script(gleaning=0)
    if keywords is None:
        keywords = [KEYWORDS_LINE] * 30
    if query is None:
        query = [QUERY_ANSWER] * 30
    return RoleLLM(
        extract=ScriptedLLM({LLMRole.EXTRACT: list(extract)}),
        keywords=ScriptedLLM({LLMRole.KEYWORDS: list(keywords)}),
        query=ScriptedLLM({LLMRole.QUERY: list(query)}),
        vlm=ScriptedLLM({LLMRole.VLM: list(vlm or [])}),
    )


def build_engine(
    docs: Sequence[Dict[str, str]] = CORPUS,
    gleaning: int = 0,
    strategy: str = "fix",
    chunk_size: int = 1200,
    chunk_overlap: int = 100,
    llm: Optional[RoleLLM] = None,
    insert: bool = True,
):
    """构造 mini 引擎；``insert=True`` 时顺手把语料导进去，返回 ``(engine, stats)``。"""
    config = Config(gleaning=gleaning, chunk_strategy=strategy, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    engine = create_engine(config=config, llm=llm or make_llm(extract=extract_script(docs, strategy, chunk_size, chunk_overlap, gleaning)))
    stats = engine.insert(list(docs)) if insert else None
    return engine, stats


def stat_line(engine: Any) -> str:
    """把 ``engine.astats()`` 压成一行确定性键值串，便于快照逐字引用。"""
    s = engine.astats()
    return "- stats: " + dumps(s)


def context_kinds(result: Any) -> List[str]:
    """按顺序返回一次查询结果的上下文来源标签（``entity`` / ``relation`` / ``chunk``）。"""
    return [e.kind.value for e in result.context.contexts]