# -*- coding: utf-8 -*-
"""第 30 章 求职表达 —— 知识点卡、治理清单、自评打分表。

真实锚点：
- RBAC 四级 + 组织三级：``internal/types/tenant_member.go#L36-L48``；
- 审计日志 append-only：``internal/types/audit_log.go#L225-L250``；
- Wiki 不可变修订快照：``internal/types/wiki_page.go#L273-L278``；
- 租户隔离 + 凭据加密 + SSRF：``internal/utils/crypto.go#L16-L17``、
  ``internal/sandbox/url_guard.go#L181-L208``。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S


def main() -> None:
    print(S.section("30.1 知识点卡（按章节，一句话可被面试官追问）"))
    cards = [
        {"chapter": "领域模型", "card": "租户/知识库/文档/Chunk/会话/Wiki 页面的归属与存储分工"},
        {"chapter": "数据源同步", "card": "连接器注册、cursor 增量、去重与删除传播"},
        {"chapter": "摄取链路", "card": "parse/chunk/embed/index/publish 五阶段与任务状态重试"},
        {"chapter": "解析", "card": "md/html/表格/图片/OCR/错误兜底解析"},
        {"chapter": "分块", "card": "五种策略 + heading_path + parent_child"},
        {"chapter": "索引", "card": "写入/删除/过滤/三路检索/stats 与 BM25/向量/RRF 融合"},
        {"chapter": "模型层", "card": "provider 目录、模型注册、hash embedding、rerank、failover"},
        {"chapter": "查询链路", "card": "understand→retrieve→rerank→prompt→stream"},
        {"chapter": "引用可信", "card": "chunk:// 句柄、阈值拒答、引用准确率"},
        {"chapter": "Agent", "card": "ReAct 步数上限、无新证据停止、审批闸门、MCP 与技能"},
        {"chapter": "Wiki", "card": "实体/概念/关系抽取、互链页面、版本维护与冲突回滚"},
        {"chapter": "治理", "card": "RBAC、审计、加密、隔离、安全边界与可观测性"},
    ]
    for card in cards:
        print(S.kv("card", card))

    print(S.section("30.2 治理清单（面试可逐条举证）"))
    checklist = [
        {"item": "权限模型", "evidence": "租户四级 40/30/20/10 + 组织三级 3/2/1", "anchor": "tenant_member.go#L36-L48"},
        {"item": "审计留痕", "evidence": "append-only，访问拒绝也记录 actor/action/target/outcome", "anchor": "audit_log.go#L225-L250"},
        {"item": "Wiki 版本", "evidence": "用户可见字段变化才递增版本；历史版本 diffable/revertable", "anchor": "wiki_page.go#L273-L278"},
        {"item": "租户隔离", "evidence": "记忆/知识库按 tenant+subject 双键，跨租户 NotFound 不泄漏", "anchor": "memory.go#L32-L34"},
        {"item": "凭据加密", "evidence": "enc:v1: 前缀 + nonce 前置 + GCM tag 随密文落盘 + 占位符掩码展示；AAD 调用方传 nil", "anchor": "crypto.go#L16-L17,L81-L99"},
        {"item": "出向策略", "evidence": "私网/回环默认拒绝，link-local 即使 opt-in 也拒绝", "anchor": "url_guard.go#L181-L208"},
    ]
    for item in checklist:
        print(S.kv("item", item))

    print(S.section("30.3 自评打分（1–5 分，附证据指向，避免空泛自评）"))
    scores = [
        {"dimension": "RAG 链路理解", "score": 4, "evidence": "demo_08/09/10/11 全链路可讲"},
        {"dimension": "Agent 工程", "score": 3, "evidence": "demo_12/16/17/18；真实 LLM 决策循环待补"},
        {"dimension": "多租户治理", "score": 4, "evidence": "demo_20/21/25；RBAC 与加密可举证"},
        {"dimension": "可观测与评测", "score": 3, "evidence": "demo_22/26/27；真实 trace/离线评测待补"},
        {"dimension": "部署扩展", "score": 3, "evidence": "demo_24；组件注册表与 Compose 清单可讲"},
    ]
    for row in scores:
        print(S.kv("score", row))
    total = sum(r["score"] for r in scores)
    print(S.kv("total", {"sum": total, "max": 5 * len(scores)}))


if __name__ == "__main__":
    main()
