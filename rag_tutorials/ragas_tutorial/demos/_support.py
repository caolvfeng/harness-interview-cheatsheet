# -*- coding: utf-8 -*-
"""demos/_support.py —— 25 个 RAGAS 案例共用的运行环境、固定语料、快照工具与小工厂。

设计要点：
1. 只依赖标准库 + ``mini_ragas``（零第三方依赖）。真实 vibrantlabsai/ragas（v0.4.4，commit
   8c63f10d）是 Python 包但本教程未安装、未运行；对照阅读走真实源码锚点（讲义里的
   ``{{include:real:...}}``），本模块不探测真实源码是否存在。
2. 全部离线、全部确定性：无 random、无时间、无网络；集合迭代前先 ``sorted()``；
   浮点统一 ``round6``（只留 6 位小数）。
3. 输出归一化：绝对路径 / run_id（12 位 hex）/ UUID / 32 位 hex / ISO 时间戳替换成占位符，
   保证 VM 与 Windows 两端快照逐字节一致。
4. 固定语料为 4 篇虚构物流文档（星舟物流 / 华南冷链专线 / 冷藏车厢 / 分拣线 / 调度系统），
   评测样本 4 条单轮 + 1 条多轮（含工具调用与参考主题），跨 25 个案例逐字复用。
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

from mini_ragas import (  # noqa: E402
    AIMessage,
    EvaluationDataset,
    HashEmbedding,
    HumanMessage,
    KnowledgeGraph,
    MultiTurnSample,
    ScriptedJudge,
    SingleTurnSample,
    ToolMessage,
)

_UUID_RE = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
_HEX32_RE = re.compile(r"\b[0-9a-fA-F]{32}\b")
_RUNID_RE = re.compile(r"('?run_id'?\s*[:=]\s*'?)[0-9a-f]{12}\b")
_TS_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?")


# ───────────────────────────── 输出与快照 ─────────────────────────────


def fresh_dir(name: str) -> Path:
    """清理并重建 ``outputs/_work/<name>`` 目录，返回路径（各 demo 用自己 stem 命名）。"""
    d = WORK / name
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True, exist_ok=True)
    return d


def display_path(path: Path) -> str:
    """把 ``outputs/_work`` 下的路径显示为 ``<WORK>/...`` 占位（正斜杠，跨平台一致）。"""
    return "<WORK>/" + Path(path).relative_to(WORK).as_posix()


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
    """把不确定的绝对路径 / run_id / UUID / hex / 时间戳替换为占位符后归一换行。"""
    out = text.replace("\r\n", "\n")
    for raw, tag in ((str(WORK), "<WORK>"), (str(EXPECTED), "<EXPECTED>"), (str(ROOT), "<ROOT>")):
        q = raw.replace("\\", "/")
        out = out.replace(q, tag).replace(raw, tag)
    out = _UUID_RE.sub("<UUID>", out)
    out = _RUNID_RE.sub(r"\1<RUNID>", out)
    out = _HEX32_RE.sub("<HEX32>", out)
    out = _TS_RE.sub("<TS>", out)
    return out.rstrip() + "\n"


def snapshot_path(stem: str) -> Path:
    return EXPECTED / f"{stem}.txt"


# ───────────────────────────── 固定语料（4 篇虚构物流文档） ─────────────────────────────
#
# 语料一次定稿，25 个案例与讲义逐字引用。全部为教学虚构内容（星舟物流、云岭生鲜等均为
# 虚构实体），不涉及任何真实公司数据。

CORPUS: List[Dict[str, Any]] = [
    {
        "doc_id": "doc-a",
        "text": "星舟物流是一家区域物流企业，总部设在南山。星舟物流在南山区建成智能分拨中心，分拨中心部署了自动分拣线。自动分拣线由星舟科技提供，每天可处理十二万件包裹。",
        "entities": ["星舟物流", "南山分拨中心", "自动分拣线", "星舟科技"],
        "themes": ["分拨与自动化"],
    },
    {
        "doc_id": "doc-b",
        "text": "星舟物流开通了华南冷链专线，连接广州与深圳。华南冷链专线使用冷藏车厢，温控范围为二到八摄氏度。华南冷链专线由运营部负责，运营部经理是陈思远。",
        "entities": ["星舟物流", "华南冷链专线", "冷藏车厢", "运营部", "陈思远"],
        "themes": ["冷链运输"],
    },
    {
        "doc_id": "doc-c",
        "text": "云岭生鲜是星舟物流的长期客户。云岭生鲜与星舟物流签订年度配送合同，合同约定次日达时效。",
        "entities": ["云岭生鲜", "星舟物流", "年度配送合同", "次日达时效"],
        "themes": ["客户与合同"],
    },
    {
        "doc_id": "doc-d",
        "text": "星舟物流上线了智能调度系统，用于排班与路径规划。智能调度系统读取冷藏车厢的温度数据。智能调度系统由信息部运维。",
        "entities": ["星舟物流", "智能调度系统", "冷藏车厢", "信息部"],
        "themes": ["调度系统"],
    },
]

DOC_TEXT: Dict[str, str] = {d["doc_id"]: d["text"] for d in CORPUS}


# ───────────────────────────── 固定评测样本（4 单轮 + 1 多轮） ─────────────────────────────
#
# 四条单轮样本刻意覆盖四种典型质量：①好答案（全支持）、②完整答案、③多出一句无依据的
# 说法（"冷藏车厢每月消毒一次"）、④答非所问（拿另一篇文档的"运营部经理是陈思远"来答
# 智能调度系统运维方）。第 3、4 条供 Faithfulness / AnswerCorrectness / 失败聚类复用。

EVAL_ROWS: List[Dict[str, Any]] = [
    {
        "user_input": "星舟物流的华南冷链专线连接哪两座城市？",
        "retrieved_contexts": [DOC_TEXT["doc-b"]],
        "reference_contexts": [DOC_TEXT["doc-b"]],
        "response": "华南冷链专线连接广州与深圳。",
        "reference": "华南冷链专线连接广州与深圳。",
        "persona_name": "persona-1",
    },
    {
        "user_input": "自动分拣线每天能处理多少件包裹？",
        "retrieved_contexts": [DOC_TEXT["doc-a"]],
        "reference_contexts": [DOC_TEXT["doc-a"]],
        "response": "自动分拣线每天可处理十二万件包裹。",
        "reference": "自动分拣线每天可处理十二万件包裹。",
        "persona_name": "persona-1",
    },
    {
        "user_input": "冷藏车厢的温控范围是多少？",
        "retrieved_contexts": [DOC_TEXT["doc-b"]],
        "reference_contexts": [DOC_TEXT["doc-b"]],
        "response": "冷藏车厢的温控范围是二到八摄氏度。冷藏车厢每月消毒一次。",
        "reference": "冷藏车厢的温控范围为二到八摄氏度。",
        "persona_name": "persona-2",
    },
    {
        "user_input": "智能调度系统由哪个部门运维？",
        "retrieved_contexts": [DOC_TEXT["doc-d"]],
        "reference_contexts": [DOC_TEXT["doc-d"]],
        "response": "运营部经理是陈思远。",
        "reference": "智能调度系统由信息部运维。",
        "persona_name": "persona-2",
    },
]


def multi_turn_sample() -> MultiTurnSample:
    """构造固定的多轮样本（含 1 次工具调用 + 参考主题）。每次返回新对象。"""
    return MultiTurnSample(
        user_input=[
            HumanMessage("查一下广州到深圳的冷链运单状态"),
            AIMessage("", tool_calls=[{"name": "query_shipment", "args": {"route": "广州-深圳"}, "id": "call_1"}]),
            ToolMessage("运单 TS-1024 在途", "call_1"),
            HumanMessage("温控是否正常？"),
            AIMessage("温控范围二到八摄氏度，当前 4 摄氏度，正常。"),
        ],
        reference_tool_calls=[{"name": "query_shipment", "args": {"route": "广州-深圳"}}],
        reference_topics=["冷链", "温控"],
        reference="运单在途，温控正常。",
    )


def make_dataset(rows: Optional[Sequence[Dict[str, Any]]] = None) -> EvaluationDataset:
    """构造单轮评测数据集；缺省用固定 4 条 EVAL_ROWS。"""
    return EvaluationDataset.from_list(list(rows if rows is not None else EVAL_ROWS))


def make_multi_turn_dataset() -> EvaluationDataset:
    """构造只含 1 条多轮样本的数据集。"""
    return EvaluationDataset([multi_turn_sample()])


def make_embeddings(dim: int = 64) -> HashEmbedding:
    """固定维度的哈希嵌入器（25 个案例统一 64 维，保证余弦数值可复现）。"""
    return HashEmbedding(dim=dim)


def scripted(responses: Sequence[str], role: str = "default") -> ScriptedJudge:
    """把响应列表包装成单角色 ``ScriptedJudge``。"""
    return ScriptedJudge({role: list(responses)})


def make_judge(n: int = 24, response: str = "relevant", role: str = "default") -> ScriptedJudge:
    """生成 n 条相同响应的 judge（给不需要逐条区分脚本的案例用）。"""
    return ScriptedJudge({role: [response] * n})


# ───────────────────────────── 默认 judge 脚本 ─────────────────────────────
#
# AnswerRelevancy 用 (role="answer_relevancy", key="0"/"1"/"2") 取 strictness=3 条反向问题，
# key 是 strictness 的下标、不是样本下标：同一个 key 桶按样本顺序出队，所以每个 key 桶里
# 放 4 条分别对应 4 条样本原问题的反向问题；ContextPrecision / NoiseSensitivity 用
# (role, key=str(context 下标)) 取 "relevant"/"irrelevant"，每条样本只有 1 段上下文，故 key
# 固定为 "0"。

REVERSE_QUESTIONS: Dict[str, List[str]] = {
    "0": [
        "华南冷链专线连接哪两座城市？",
        "自动分拣线每天能处理多少件包裹？",
        "冷藏车厢的温控范围是多少？",
        "智能调度系统由哪个部门运维？",
    ],
    "1": [
        "星舟物流的华南冷链专线连接哪两座城市？",
        "星舟物流的自动分拣线每天可处理多少件包裹？",
        "华南冷链专线的冷藏车厢温控范围是多少？",
        "哪个部门负责运维智能调度系统？",
    ],
    "2": [
        "华南冷链专线连接了广州与哪座城市？",
        "自动分拣线每天可以处理多少件包裹？",
        "冷藏车厢的温控范围为几度到几度？",
        "智能调度系统由哪一个部门运维？",
    ],
}


def default_judge() -> ScriptedJudge:
    """默认 judge：覆盖 AnswerRelevancy（strictness=3）与 ContextPrecision/NoiseSensitivity 的相关性判定。"""
    script: Dict[Any, List[str]] = {}
    for key, questions in REVERSE_QUESTIONS.items():
        script[("answer_relevancy", key)] = list(questions)
    script[("context_precision", "0")] = ["relevant"] * 8
    script[("noise_sensitivity", "0")] = ["relevant"] * 8
    script[("goal_accuracy", "goal")] = ["yes"] * 8
    script[("aspect_critic", "default")] = ["pass"] * 8
    return ScriptedJudge(script)


def make_graph(docs: Optional[Sequence[Dict[str, Any]]] = None) -> KnowledgeGraph:
    """由固定 4 篇文档构造知识图谱（文档节点 + 实体节点连边）。"""
    return KnowledgeGraph.from_documents(list(docs if docs is not None else CORPUS))


def agg_line(result: Any, digits: int = 6) -> str:
    """把 ``EvaluationResult.aggregate()`` 压成一行确定性键值串。"""
    agg = result.aggregate()
    rounded = {
        k: (None if isinstance(v, float) and v != v else round(v, digits))
        for k, v in sorted(agg.items())
    }
    return "- aggregate: " + dumps(rounded)