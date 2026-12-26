# -*- coding: utf-8 -*-
"""第 19 章 长期记忆 —— 记忆写入（pending）→ 审批（approved/rejected）→ 召回注入，
并对比长期记忆与知识库的区别。

真实锚点：
- 记忆服务错误与隔离：``internal/application/service/memory/service.go#L17-L34``；
- 条目状态 active/superseded/archived/pending：``internal/types/memory.go#L45-L55``；
- 写入模式 explicit_only/auto：``internal/types/memory.go#L58-L65``；
- 召回预算与条目上限：``internal/types/memory.go#L68-L76``；
- 仓储双键隔离：``internal/application/repository/memory.go#L32-L34``。
mini 模块：mini_weknora/agent.py（MemoryService）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import MemoryService


def main() -> None:
    fx = S.build_fixture()
    mem = MemoryService()

    print(S.section("19.1 写入三条记忆（初始均为 pending）"))
    m1 = mem.propose(fx.tenant.id, "contributor", "偏好中文回答，引用制度条款编号")
    m2 = mem.propose(fx.tenant.id, "contributor", "常用差旅标准作为回答参照")
    m3 = mem.propose(fx.tenant.id, "viewer", "仅查看，不参与审批")
    print(S.kv("items", [{"id": m["id"], "subject": m["subject"], "status": m["status"]}
                         for m in mem.store.all()]))

    print(S.section("19.2 审批：一条批准、一条拒绝、一条保留 pending"))
    mem.approve(m1["id"])
    mem.reject(m2["id"])
    print(S.kv("statuses", {m["id"]: m["status"] for m in mem.store.all()}))

    print(S.section("19.3 召回：仅 approved 且关键词命中的条目进入召回集合"))
    recalled = mem.recall(fx.tenant.id, "contributor")
    print(S.kv("recalled", [{"id": m["id"], "content": m["content"]} for m in recalled]))
    pending_recall = mem.recall(fx.tenant.id, "viewer")
    print(S.kv("pending_not_recalled", [{"id": m["id"], "status": m["status"]} for m in pending_recall]))
    content_recall = mem.recall(fx.tenant.id, "中文")
    print(S.kv("content_keyword_recall", [{"id": m["id"]} for m in content_recall]))

    print(S.section("19.4 跨租户隔离：他租户记忆不可召回"))
    other_tenant = fx.store.list_tenants()[1].id
    print(S.kv("cross_tenant_recalled", mem.recall(other_tenant, "contributor")))

    print(S.section("19.5 长期记忆 vs 知识库"))
    comparison = [
        {"dimension": "内容", "memory": "用户/主体偏好、习惯、上下文", "kb": "制度文档、条款、案例"},
        {"dimension": "生命周期", "memory": "pending/approved/rejected，可被新记忆取代", "kb": "文档版本与 chunk 生命周期"},
        {"dimension": "召回条件", "memory": "审批通过 + 关键词命中主体/内容", "kb": "检索打分 + 过滤 + 重排"},
        {"dimension": "用途", "memory": "注入对话个性化", "kb": "作为回答证据与引用来源"},
    ]
    for row in comparison:
        print(S.kv("row", row))
    print(S.kv("kb_chunk_count", len(fx.chunks)))
    print(S.kv("note", "mini 记忆为租户 + approved + 子串匹配，无记忆向量化；真实侧召回预算与条目上限见 memory.go#L68-L76"))


if __name__ == "__main__":
    main()
