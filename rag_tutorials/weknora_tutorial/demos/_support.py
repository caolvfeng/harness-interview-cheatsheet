# -*- coding: utf-8 -*-
"""demos/_support.py —— 32 个 WeKnora 案例共用的运行环境、制度文档语料、快照工具与小工厂。

设计要点：
1. 只依赖标准库 + ``mini_weknora``（零第三方依赖）。真实 WeKnora 服务端是 Go（commit
   97f5362a，v0.9.3），没有可 import 的 Python 运行侧；对照阅读走真实源码锚点
   （讲义里的 ``{{include:real:...}}``），本模块不探测真实源码是否存在。
2. 全部离线、全部确定性：无 random、无时间、无 uuid；集合迭代前先 ``sorted()``；
   ID 由 ``mini_weknora.store`` 内部计数器生成，跨机、跨进程一致。
3. 输出归一化：UUID / 32 位 hex / ISO 时间戳 / 绝对路径替换成占位符，
   保证 VM 与 Windows 两端快照逐字节一致。
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from dataclasses import dataclass, field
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

from mini_weknora import (  # noqa: E402
    HashEmbedding,
    HybridIndex,
    IndexRecord,
    MemoryStore,
    ModelRegistry,
    ModelRouter,
    RagService,
    RetrievalConfig,
    ScriptedChatModel,
    parse_document,
    chunk_document,
)
from mini_weknora.chunker import ChunkConfig  # noqa: E402

_UUID_RE = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
_HEX32_RE = re.compile(r"\b[0-9a-fA-F]{32}\b")
_TS_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?")


# ───────────────────────────── 输出与快照 ─────────────────────────────


def fresh_dir(name: str) -> Path:
    """清理并重建 ``outputs/_work/<name>`` 目录，返回路径。"""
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


# ───────────────────────────── 固定语料（6 篇企业制度文档） ─────────────────────────────
#
# 语料一次定稿，32 个 demo 与讲义逐字引用。每篇 300–600 字中文 Markdown，含
# ``#``/``##`` 标题、至少 1 张管道表格、至少 2 个列表；埋入部门、系统名、制度术语
# （报销时限、审批权限、三单匹配、准入评级、里程碑等），供 Wiki 抽取与检索演示复用。
# 注意：正文不要出现孤立的 O/l/I/S/B/Z 等单字母 token（会被 docreader 的演示 OCR
# 词表误纠正）。

POLICY_CORPUS: List[Dict[str, Any]] = [
    {
        "key": "travel_expense",
        "name": "差旅费报销制度.md",
        "title": "差旅费报销制度",
        "dept": "财务部",
        "text": """# 差旅费报销制度

## 适用范围
本制度适用于财务部、采购部、研发部全体员工因公务发生的差旅费用报销。销售外勤与第三方服务商代垫费用，另按双方合同约定处理。

## 出差申请与审批权限
- 员工出差前须在费控系统提交出差申请，注明目的地、公务事由与预计天数。
- 交通与住宿费用标准按城市分级执行，超出标准部分原则上由个人承担。
- 审批权限：部门经理审批单次不超过 3000 元的报销；超过 3000 元须分管副总复核。

| 费用类别 | 一线城市标准 | 其他城市标准 | 报销时限 |
| --- | --- | --- | --- |
| 市内交通 | 80 元/天 | 50 元/天 | 返程后 7 个工作日内 |
| 住宿 | 350 元/晚 | 260 元/晚 | 返程后 7 个工作日内 |
| 餐补 | 60 元/天 | 50 元/天 | 随交通住宿一并申报 |

## 报销材料与流程
1. 申请人在费控系统上传票据，系统自动校验发票真伪与金额。
2. 报销时限：自出差返程之日起 7 个工作日内提交；逾期须书面说明原因并经部门经理确认。
3. 财务复核通过后，费用在 5 个工作日内打入员工工资账户。

## 禁止事项
- 不得将私人消费混入差旅票据，不得拆分单据规避审批权限。
- 交通费、住宿费、餐补须与出差申请单一致，三单匹配后方可入账。""",
    },
    {
        "key": "procurement",
        "name": "采购管理办法.md",
        "title": "采购管理办法",
        "dept": "采购部",
        "text": """# 采购管理办法

## 适用范围
本办法规范采购部牵头的物料、外协加工与服务采购流程，使用合同管理系统登记订单与交付节点。质量部、财务部在各自职责范围内参与报价评审与付款复核。

## 采购方式与报价评审
- 单笔金额低于 1 万元可由采购部询比价后直接下单。
- 单笔金额 1 万元至 20 万元须取得不少于三家报价，由采购部组织报价评审。
- 单笔金额超过 20 万元须进入招标流程，采购部、质量部、财务部联合评审。

| 采购档位 | 金额区间 | 报价要求 | 审批权限 |
| --- | --- | --- | --- |
| 小额采购 | 1 万元以下 | 单一来源询比价 | 采购经理 |
| 常规采购 | 1 万元至 20 万元 | 不少于三家报价 | 采购总监 |
| 招标采购 | 20 万元以上 | 招标文件与评标记录 | 分管副总 |

## 三单匹配与付款
1. 采购订单、入库单、发票在合同管理系统中逐项核对，完成三单匹配后提交付款。
2. 报价评审须留存报价单、比价记录与中标理由，归档保存不少于三年。
3. 紧急采购可先放行，但须在 5 个工作日内补齐报价与审批材料。""",
    },
    {
        "key": "info_security",
        "name": "信息安全管理制度.md",
        "title": "信息安全管理制度",
        "dept": "信息安全部",
        "text": """# 信息安全管理制度

## 适用范围
本制度面向全体员工与接入 OA 系统的外包人员，覆盖账号权限、数据分级与外部传输管理。信息安全部负责策略发布与审计，各部门负责人落实本部门数据安全责任。

## 账号与权限
- 员工入职后由部门负责人在 OA 系统申请账号，按最小权限原则开通系统角色。
- 账号权限每季度复核一次，转岗、离职当日回收多余权限。
- 严禁共用账号或把账号借予他人，外部人员账号须标注有效期并到期自动停用。

| 数据级别 | 典型内容 | 存储要求 | 对外传输审批权限 |
| --- | --- | --- | --- |
| 公开级 | 公开宣传资料 | 共享目录 | 部门经理 |
| 内部级 | 流程文档、会议纪要 | 内网访问 | 部门经理 |
| 机密级 | 报价、客户清单 | 加密存储 | 信息安全部负责人 |

## 数据分级与传输
1. 机密级数据不得以个人网盘、私人邮箱或即时通讯工具外发。
2. 外部传输须通过审批权限对应的流程留痕，接收方与用途记入审计日志。
3. 发现泄露事件须在 1 小时内上报信息安全部，配合溯源与止损。""",
    },
    {
        "key": "attendance_leave",
        "name": "考勤与休假管理制度.md",
        "title": "考勤与休假管理制度",
        "dept": "人力资源部",
        "text": """# 考勤与休假管理制度

## 适用范围
本制度由人力资源部发布，适用于全体正式员工；实习生、外包人员参照执行。考勤数据以考勤系统记录为准，请假与加班审批在 OA 系统中流转。

## 考勤规则
- 标准工作时间为周一至周五，迟到、早退按考勤系统记录计入月度出勤。
- 加班须提前在 OA 系统申请，经部门经理确认后计入加班时长。
- 调休优先用于冲抵加班，剩余加班按制度结算。

| 假期类型 | 天数规则 | 审批权限 | 证明材料 |
| --- | --- | --- | --- |
| 年假 | 按工龄 5 至 15 天 | 部门经理 | 无 |
| 事假 | 按需申请，不计薪 | 部门经理 | 无 |
| 病假 | 凭病历申请 | 部门经理 | 医院证明 |
| 婚假 | 按法定天数 | 人力资源部 | 结婚证 |

## 请假流程
1. 员工在 OA 系统提交请假申请，注明假期类型、起止日期与交接安排。
2. 审批权限按假期类型与天数分级，跨部门长假须分管副总复核。
3. 考勤系统每月结算出勤与假期余额，异常记录由人力资源部核对更正。""",
    },
    {
        "key": "supplier",
        "name": "供应商准入与考核办法.md",
        "title": "供应商准入与考核办法",
        "dept": "采购部",
        "text": """# 供应商准入与考核办法

## 适用范围
本办法规范供应商门户中的准入评级、年度考核与退出流程，由采购部牵头，质量部、财务部参与评价。入库供应商统一在供应商门户建档，合同与考核记录随档案留存。零散物料供应商与一次性服务商参照本办法的简化流程执行。

## 准入评级
- 新供应商须提交资质、产能、质量体系与财务状况材料，经联合评审后准入。
- 准入评级分为 A、B、C 三档，A 档可进入优先采购名单，C 档仅限小额试用。
- 资质材料过期或现场审核不通过的供应商，暂缓准入。

| 考核维度 | 权重 | 合格线 | 考核周期 |
| --- | --- | --- | --- |
| 交付准时率 | 35% | 90% | 每季度 |
| 质量合格率 | 35% | 98% | 每季度 |
| 价格竞争力 | 20% | 报价处于合理区间 | 每半年 |
| 配合度 | 10% | 无重大投诉 | 每半年 |

## 考核与退出
1. 年度考核不合格的供应商列入观察名单，限期整改。
2. 连续两个考核周期不达标，或发生重大质量事故，移入黑名单并终止合作。
3. 供应商续签合同前，须复核准入评级与近一年考核结果。""",
    },
    {
        "key": "rd_project",
        "name": "研发项目立项管理办法.md",
        "title": "研发项目立项管理办法",
        "dept": "研发部",
        "text": """# 研发项目立项管理办法

## 适用范围
本办法规范研发部新项目从立项评审、预算批复到里程碑验收的全过程，立项材料在 OA 系统归档。产品、质量与财务部门按职责参与评审与节点检查。

## 立项评审
- 项目发起人在 OA 系统提交立项申请，说明目标、范围、资源需求与预期收益。
- 立项评审须明确项目预算、关键里程碑与验收标准，经技术与业务负责人共同确认。
- 未通过评审的项目可补充材料后复议，重复申报须注明调整内容。

| 项目档位 | 预算区间 | 评审组织 | 审批权限 |
| --- | --- | --- | --- |
| 小型改进 | 10 万元以下 | 部门内评审 | 研发经理 |
| 中型项目 | 10 万元至 100 万元 | 跨部门评审 | 研发总监 |
| 重大项目 | 100 万元以上 | 立项委员会 | 分管副总 |

## 里程碑与验收
1. 项目按里程碑分解任务，每个节点更新进度、风险与预算执行情况。
2. 验收标准须在立项时固化，交付物与测试记录通过评审后方可结项。
3. 项目结项后归档立项书、里程碑记录与复盘报告，供后续项目参考。""",
    },
]


def corpus_items() -> List[Dict[str, Any]]:
    """返回语料副本（深拷贝式字典列表），避免 demo 间互相改动。"""
    return [dict(x) for x in POLICY_CORPUS]


def corpus_names() -> List[str]:
    """语料在知识库里的文档名（也是 doc key 对应的文件名）。"""
    return [x["name"] for x in POLICY_CORPUS]


def policy_text(key: str) -> str:
    """按 key 取单篇语料原文。"""
    for item in POLICY_CORPUS:
        if item["key"] == key:
            return item["text"]
    raise KeyError(f"corpus key not found: {key}")


# ───────────────────────────── 小工厂：建库、摄取、分块、入库 ─────────────────────────────


@dataclass
class StoreFixture:
    """``make_store()`` 的结果：两个租户 + 四类角色用户 + 成员关系。"""

    store: MemoryStore
    tenant_a: Any
    tenant_b: Any
    owner: Any
    admin: Any
    contributor: Any
    viewer: Any
    members: Dict[str, Any] = field(default_factory=dict)


def make_store(
    tenant_names: Sequence[str] = ("制度一部", "制度二部"),
) -> StoreFixture:
    """建 2 个租户与 owner/admin/contributor/viewer 四个用户并落成员关系。

    第一个租户内配齐四级角色；owner 同时加入第二个租户便于演示跨租户隔离。
    """
    store = MemoryStore()
    tenant_a = store.create_tenant(tenant_names[0], "演示主租户")
    tenant_b = store.create_tenant(tenant_names[1], "演示对照租户")
    owner = store.create_user("Owner", org_role="admin")
    admin = store.create_user("Admin", org_role="editor")
    contributor = store.create_user("Contributor", org_role="editor")
    viewer = store.create_user("Viewer", org_role="viewer")
    members = {
        "owner": store.add_member(tenant_a.id, owner.id, "owner"),
        "admin": store.add_member(tenant_a.id, admin.id, "admin"),
        "contributor": store.add_member(tenant_a.id, contributor.id, "contributor"),
        "viewer": store.add_member(tenant_a.id, viewer.id, "viewer"),
    }
    store.add_member(tenant_b.id, owner.id, "owner")
    return StoreFixture(
        store=store, tenant_a=tenant_a, tenant_b=tenant_b,
        owner=owner, admin=admin, contributor=contributor, viewer=viewer,
        members=members,
    )


def make_index() -> HybridIndex:
    return HybridIndex()


def make_embedder() -> HashEmbedding:
    return HashEmbedding()


def make_scripted_model(name: str = "scripted-chat") -> ScriptedChatModel:
    """确定性脚本聊天模型：吃 prompt 证据拼装回答，不接真实 LLM。"""
    return ScriptedChatModel(name=name)


def make_rag_service(
    store: MemoryStore,
    index: HybridIndex,
    embedder: HashEmbedding,
    config: Optional[RetrievalConfig] = None,
    model: Any = None,
) -> RagService:
    """装配标准 RAG 编排：注册脚本聊天模型 → ModelRouter → RagService。"""
    reg = ModelRegistry()
    reg.register(
        "chat", "scripted", provider="generic", model_id="scripted-1",
        model_obj=model or make_scripted_model(),
    )
    router = ModelRouter(reg)
    return RagService(store, index, embedder, config or RetrievalConfig(), router)


def make_kb(
    store: MemoryStore,
    tenant_id: str,
    name: str,
    kb_type: str = "document",
    creator_id: str = "",
    description: str = "",
):
    """在指定租户下建知识库；type 对齐真实 document/faq/wiki。"""
    return store.create_kb(
        tenant_id, name, kb_type, description=description, creator_id=creator_id,
    )


def ingest_policy(
    store: MemoryStore,
    kb: Any,
    key: str,
    *,
    index: Optional[HybridIndex] = None,
    embedder: Optional[HashEmbedding] = None,
    chunk_config: Optional[ChunkConfig] = None,
    source_type: str = "upload",
) -> Dict[str, Any]:
    """走 docreader → chunker → embedding → index 全链路摄取单篇制度文档。

    与 ``tasks.run_ingest`` 阶段对齐；chunk id 由 ``chunker`` 进程内全局递增分配
    （跨文档/跨摄取唯一），本函数不再二次重编号。

    返回 fixture 字典：``knowledge / kb / chunks / index / embedder / parsed / stages``。
    """
    index = index or make_index()
    embedder = embedder or make_embedder()
    chunk_config = chunk_config or ChunkConfig(strategy="heading")

    item = next(x for x in POLICY_CORPUS if x["key"] == key)
    knowledge = store.create_knowledge(
        kb.tenant_id, kb.id, item["name"], source_type=source_type, source_ref=key,
    )
    parsed = parse_document(item["name"], item["text"])
    chunks = chunk_document(
        parsed, chunk_config, kb.tenant_id, kb.id, knowledge.id,
    )
    records = []
    for chunk in chunks:
        vector = embedder.embed(chunk.index_text)
        records.append({
            "id": chunk.id,
            "kb_id": kb.id,
            "tenant_id": kb.tenant_id,
            "vector": vector,
            "text": chunk.content,
            "metadata": {"knowledge_id": knowledge.id, "heading_path": chunk.heading_path},
            "parent_id": chunk.parent_id,
        })
    index.add([IndexRecord(**r) for r in records])
    for chunk in chunks:
        store.add_chunk(chunk)
    return {
        "knowledge": knowledge,
        "kb": kb,
        "chunks": chunks,
        "index": index,
        "embedder": embedder,
        "parsed": parsed,
        "stages": ["parse", "chunk", "embed", "index", "publish"],
    }


@dataclass
class Fixture:
    """一次「建租户 → 建知识库 → 摄取全部语料 → 入索引」的完整结果。"""

    store: MemoryStore
    tenant: Any
    kb: Any
    index: HybridIndex
    embedder: HashEmbedding
    docs: Dict[str, Any]
    chunks: List[Any] = field(default_factory=list)
    owner: Any = None
    admin: Any = None
    contributor: Any = None
    viewer: Any = None

    def chunks_of(self, key: str) -> List[Any]:
        doc = self.docs[key]
        return [c for c in self.chunks if c.knowledge_id == doc.id]

    def chunk_ids(self, key: str) -> List[str]:
        return [c.id for c in self.chunks_of(key)]

    def doc_of(self, key: str):
        return self.docs[key]


def build_fixture(
    *,
    tenant_name: str = "制度一部",
    kb_name: str = "制度知识库",
    items: Optional[Sequence[Dict[str, Any]]] = None,
    chunk_config: Optional[ChunkConfig] = None,
) -> Fixture:
    """一键搭建演示用知识库：1 租户 + 1 知识库 + 全部制度文档。"""
    fx = make_store(tenant_names=(tenant_name, "对照租户"))
    index = make_index()
    embedder = make_embedder()
    kb = make_kb(fx.store, fx.tenant_a.id, kb_name, creator_id=fx.contributor.id)
    docs: Dict[str, Any] = {}
    all_chunks: List[Any] = []
    for item in (items if items is not None else POLICY_CORPUS):
        result = ingest_policy(
            fx.store, kb, item["key"], index=index, embedder=embedder,
            chunk_config=chunk_config,
        )
        docs[item["key"]] = result["knowledge"]
        all_chunks.extend(result["chunks"])
    return Fixture(
        store=fx.store, tenant=fx.tenant_a, kb=kb, index=index,
        embedder=embedder, docs=docs, chunks=all_chunks,
        owner=fx.owner, admin=fx.admin, contributor=fx.contributor, viewer=fx.viewer,
    )


# ───────────────────────────── 快照友好摘要 ─────────────────────────────


def chunks_brief(chunks: Sequence[Any]) -> List[Dict[str, Any]]:
    """Chunk 的快照友好摘要（不含 64 维向量）。"""
    out: List[Dict[str, Any]] = []
    for c in chunks:
        out.append({
            "id": c.id,
            "knowledge_id": c.knowledge_id,
            "kind": c.kind,
            "heading_path": list(c.heading_path),
            "parent_id": c.parent_id,
            "tokens": c.tokens,
            "content": c.content,
        })
    return out


def hits_brief(hits: Sequence[Any]) -> List[Dict[str, Any]]:
    """检索命中（RetrievedChunk 或索引命中 dict）→ 快照友好列表。"""
    out: List[Dict[str, Any]] = []
    for h in hits:
        if isinstance(h, dict):
            out.append({
                "id": h.get("id") or h.get("chunk_id"),
                "kb_id": h.get("kb_id"),
                "knowledge_id": h.get("knowledge_id") or (h.get("metadata") or {}).get("knowledge_id", ""),
                "score": round(float(h.get("score", 0.0)), 6),
                "parent_id": h.get("parent_id", ""),
                "text": h.get("text", ""),
            })
        else:
            out.append({
                "id": getattr(h, "chunk_id", None),
                "kb_id": getattr(h, "kb_id", ""),
                "knowledge_id": getattr(h, "knowledge_id", ""),
                "score": round(float(getattr(h, "score", 0.0)), 6),
                "parent_id": getattr(h, "parent_id", ""),
                "text": getattr(h, "text", ""),
            })
    return out


__all__ = [
    "ROOT", "WORK", "EXPECTED", "fresh_dir", "dumps", "section", "kv",
    "normalize", "snapshot_path", "POLICY_CORPUS", "corpus_items", "corpus_names",
    "policy_text", "StoreFixture", "make_store", "make_index", "make_embedder",
    "make_kb", "ingest_policy", "Fixture", "build_fixture", "chunks_brief", "hits_brief",
    "make_scripted_model", "make_rag_service",
]
