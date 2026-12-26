# -*- coding: utf-8 -*-
"""第 13 章 Wiki 生成 —— 从知识库 chunk 抽取实体/概念/关系，生成相互链接的 Markdown
页面、目录与图谱节点/边。

真实锚点：
- Wiki 页面结构：``internal/types/wiki_page.go#L136-L167``；
- 页面实体与关系字段：``internal/types/wiki_page.go#L214-L250``；
- 抽取提示词：``internal/agent/prompts_wiki.go#L169-L200``；
- Wiki 入库批次：``internal/application/service/wiki_ingest.go#L574-L610``。
mini 模块：mini_weknora/wiki.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import WikiBuilder


def main() -> None:
    fx = S.build_fixture()
    wiki = WikiBuilder(fx.store).build_wiki(fx.tenant.id, fx.kb.id)

    print(S.section("13.1 Wiki 目录与页面计数"))
    print(S.kv("toc", wiki["toc"]))
    print(S.kv("page_count", len(wiki["pages"])))

    print(S.section("13.2 页面 Markdown（标题 + 正文 + [[互链]]）"))
    for page in wiki["pages"][:4]:
        print(S.kv("page", {"id": page["id"], "title": page["title"],
                            "version": page["version"], "markdown": page["markdown"]}))

    print(S.section("13.3 图谱：节点与关系边"))
    print(S.kv("nodes", wiki["graph"]["nodes"]))
    print(S.kv("edges", wiki["graph"]["edges"]))

    print(S.section("13.4 实体与关系沉淀在页面元数据"))
    sample = wiki["pages"][0]
    print(S.kv("entities", sample["entities"]))
    print(S.kv("relations", sample["relations"]))

    print(S.section("13.5 页面标题清单（排序后输出，保证确定性）"))
    titles = sorted(p["title"] for p in wiki["pages"])
    print(S.kv("titles", titles))

    print(S.section("13.6 图谱边去重排序与计数"))
    edges = sorted(
        (e["subject"], e["relation"], e["object"]) for e in wiki["graph"]["edges"]
    )
    print(S.kv("edge_count", len(wiki["graph"]["edges"])))
    print(S.kv("edges", edges))

    print(S.section("13.7 口径边界"))
    print(S.kv("note", "mini 实体/关系来自 heading_path 与同块共现，规则化抽取；真实侧由 LLM 抽取，见 prompts_wiki.go#L169-L200"))


if __name__ == "__main__":
    main()
