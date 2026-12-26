# -*- coding: utf-8 -*-
"""第 2 章 数据源与连接器 —— 列出 11 个落地连接器目录，演示 FakeConnector 的
cursor 增量、按 id 去重、签名比对判更新、deleted 标记传播删除，以及断点续传游标。

真实锚点：
- Connector 接口六方法：``internal/datasource/connector.go#L11-L51``；
- 注册表 Register/Get/List：``internal/datasource/connector.go#L187-L210``；
- 类型常量 20 个：``internal/types/datasource.go#L21-L47``；
- SyncCursor/SyncResult：``internal/types/datasource.go#L408-L452``；
- 落地目录：``internal/datasource/connector/``（11 个）。
mini 模块：mini_weknora/datasource.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import CONNECTORS, ConnectorConfig, FakeConnector, SyncEngine


def main() -> None:
    fx = S.make_store()
    kb = S.make_kb(fx.store, fx.tenant_a.id, "同步知识库", creator_id=fx.contributor.id)
    engine = SyncEngine(fx.store)

    print(S.section("2.1 连接器清单（mini 镜像 11 个落地目录）"))
    print(S.kv("connectors", list(CONNECTORS)))
    print(S.kv("connector_count", len(CONNECTORS)))

    # 首次同步：3 条条目，最后一条标记 deleted；未建档的删除条目计入 skipped。
    cfg1 = ConnectorConfig("feishu", "飞书制度库", {"total": 3}, cursor="")
    r1 = engine.sync_once(fx.tenant_a.id, kb.id, cfg1)
    print(S.section("2.2 首次同步（空 cursor）"))
    print(S.kv("config", {"kind": cfg1.kind, "name": cfg1.name, "cursor": cfg1.cursor}))
    print(S.kv("result", {"added": r1.added, "updated": r1.updated,
                          "skipped": r1.skipped, "deleted": r1.deleted,
                          "new_cursor": r1.new_cursor}))

    # 去重：全量重拉但不重置游标语义，已存在且签名不变的条目全部跳过。
    cfg2 = ConnectorConfig("feishu", "飞书制度库", {"total": 3}, cursor=r1.new_cursor)
    r2 = engine.sync_once(fx.tenant_a.id, kb.id, cfg2)
    print(S.section("2.3 断点续传：按游标增量（since=cursor）"))
    print(S.kv("since_cursor", cfg2.cursor))
    print(S.kv("result", {"added": r2.added, "updated": r2.updated,
                          "skipped": r2.skipped, "deleted": r2.deleted,
                          "new_cursor": r2.new_cursor}))

    # 去重证明：空游标全量再拉一次，已存在条目签名不变 → skipped，不重复建档。
    cfg3 = ConnectorConfig("feishu", "飞书制度库", {"total": 3}, cursor="")
    r3 = engine.sync_once(fx.tenant_a.id, kb.id, cfg3)
    print(S.section("2.4 去重：全量重拉（签名不变）"))
    print(S.kv("result", {"added": r3.added, "updated": r3.updated,
                          "skipped": r3.skipped, "deleted": r3.deleted}))

    # 删除传播：预先建档一条 source_ref=feishu-3，连接器把它标记 deleted → 传播删除。
    fx.store.create_knowledge(fx.tenant_a.id, kb.id, "待删除条目",
                              source_type="feishu", source_ref="feishu-3")
    cfg4 = ConnectorConfig("feishu", "飞书制度库", {"total": 3}, cursor="")
    r4 = engine.sync_once(fx.tenant_a.id, kb.id, cfg4)
    print(S.section("2.5 删除传播：deleted 标记落到已有文档"))
    target = fx.store.list_knowledge(fx.tenant_a.id, kb.id)
    print(S.kv("result", {"added": r4.added, "updated": r4.updated,
                           "skipped": r4.skipped, "deleted": r4.deleted}))
    print(S.kv("knowledge_deleted", [
        {"id": k.id, "source_ref": k.source_ref, "deleted": k.deleted} for k in target
    ]))

    print(S.section("2.6 FakeConnector 条目与游标语义"))
    connector = FakeConnector(ConnectorConfig("notion", "Notion 制度空间", {"total": 2}))
    print(S.kv("all_entries", [{"id": e["id"], "signature": e["signature"],
                                "deleted": e["deleted"]} for e in connector.list_all()]))
    print(S.kv("since_1", [e["id"] for e in connector.since("1")]))


if __name__ == "__main__":
    main()
