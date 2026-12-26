# -*- coding: utf-8 -*-
"""第 14 章 Wiki 维护 —— 来源更新追加版本、冲突检测（正反关键词）、版本回滚、图谱浏览。

真实锚点：
- 页面更新与字段：``internal/types/wiki_page.go#L345-L373``；
- 版本记录：``internal/types/wiki_page.go#L375-L388``；
- 回滚仓储：``internal/application/service/wiki_recovery.go#L20-L40``；
- 页面历史/差异：``internal/types/wiki_page.go#L706-L737``；前端 diff ``frontend/src/utils/wikiRevisionDiff.ts#L1-L30``。
mini 模块：mini_weknora/wiki.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import WikiBuilder, WikiMaintainer


def main() -> None:
    fx = S.build_fixture()
    wiki = WikiBuilder(fx.store).build_wiki(fx.tenant.id, fx.kb.id)
    maintainer = WikiMaintainer(fx.store)
    page = wiki["pages"][0]

    print(S.section("14.1 来源更新：追加事实并生成新版本"))
    updated = maintainer.update_from_sources(
        page["id"], ["补充：紧急采购可先放行，5 个工作日内补齐材料"], note="source-update")
    print(S.kv("page", {"id": updated.id, "version": updated.version,
                        "markdown": updated.markdown}))
    versions = fx.store.list_wiki_versions(page["id"])
    print(S.kv("version_count", len(versions)))
    history = sorted(({"version": v.version, "note": v.note} for v in versions),
                     key=lambda v: v["version"])
    print(S.kv("version_history", history))

    print(S.section("14.2 冲突检测：新事实与页面既有结论正反冲突"))
    page_md = "## 禁止事项\n- 禁止拆分单据规避审批权限。"
    conflicts = maintainer.detect_conflicts(page_md, ["允许拆分单据规避审批权限"])
    print(S.kv("conflicts", conflicts))
    no_conflict = maintainer.detect_conflicts(page_md, ["交通住宿须与出差申请单一致"])
    print(S.kv("no_conflict", no_conflict))

    print(S.section("14.3 版本回滚：回到 v1"))
    rolled = maintainer.rollback(page["id"], version=1)
    print(S.kv("rolled_back", {"version": rolled.version, "markdown": rolled.markdown}))

    print(S.section("14.4 图谱浏览（维护视角）"))
    graph = maintainer.wiki_graph(fx.tenant.id, fx.kb.id)
    nodes = sorted(n["title"] for n in graph["nodes"])
    edges = sorted((e["subject"], e["relation"], e["object"]) for e in graph["edges"])
    print(S.kv("node_titles", nodes))
    print(S.kv("edges", edges))

    print(S.section("14.5 口径边界"))
    print(S.kv("note", "mini 冲突检测只识别固定反义词对；版本为不可变快照，回滚生成新版本记录，见 wiki_page.go#L375-L388"))


if __name__ == "__main__":
    main()
