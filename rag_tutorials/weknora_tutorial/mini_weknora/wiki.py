"""Wiki 生成与维护：实体/概念/关系抽取、互链页面、版本回滚、图谱。

真实源码锚点
------------
- Wiki 生成：``internal/types/extract_graph.go``（实体/关系抽取）、Wiki 配置
  ``internal/types/knowledgebase.go`` 的 ``WikiConfig``；Wiki 页面同步为
  ``ChunkTypeWikiPage``（``internal/types/chunk.go#L39``）。
- 维护 / 回滚 / 版本：``internal/types/artifact_versions.go``、wiki 恢复仓储
  ``internal/application/repository/wiki_recovery.go``。

mini 简化点
-----------
- 实体抽取用标题词与词表词，不接 NER 模型；关系为同块共现。
- 版本写 store；冲突检测比对页面与新事实的标题/结论是否一致；回滚按版本号。
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from .entities import Chunk, WikiPage
from .errors import NotFoundError, ValidationError
from .store import MemoryStore

_CAPITALIZED = re.compile(r"[A-Z][A-Za-z0-9]+")
_STOP = {"The", "A", "An", "And", "Or", "Of", "In", "For", "To"}


def _entities_from_chunk(chunk: Chunk) -> List[str]:
    found: List[str] = []
    found.extend(t for t in chunk.heading_path if t)
    for match in _CAPITALIZED.findall(chunk.content):
        if match not in _STOP and match not in found:
            found.append(match)
    return found


class WikiBuilder:
    """从知识库 chunk 生成互链 Wiki。"""

    def __init__(self, store: MemoryStore, retriever: Any = None) -> None:
        self.store = store
        self.retriever = retriever

    def build_wiki(self, tenant_id: str, kb_id: str) -> Dict[str, Any]:
        chunks = self.store.list_chunks(tenant_id, kb_id)
        if not chunks:
            raise NotFoundError(f"no chunks in kb {kb_id} for wiki generation")
        entity_to_chunks: Dict[str, List[Chunk]] = {}
        relations: List[Dict[str, str]] = []
        for chunk in chunks:
            ents = _entities_from_chunk(chunk)
            for ent in ents:
                entity_to_chunks.setdefault(ent, []).append(chunk)
            for a, b in zip(ents, ents[1:]):
                relations.append({"subject": a, "relation": "related_to", "object": b})

        pages: List[WikiPage] = []
        toc: List[Dict[str, str]] = []
        seq = 0
        for ent, ent_chunks in entity_to_chunks.items():
            seq += 1
            page_id = f"wiki-{seq}"
            body = "\n".join(f"- {c.content}" for c in ent_chunks)
            links = sorted({other for rel in relations for other in (rel["subject"], rel["object"]) if other != ent})
            linked = "\n".join(f"- [[{l}]]" for l in links)
            markdown = f"# {ent}\n\n{body}\n\n## 相关条目\n{linked}"
            page = WikiPage(
                id=page_id,
                tenant_id=tenant_id,
                kb_id=kb_id,
                title=ent,
                markdown=markdown,
                entities=list(entity_to_chunks.keys()),
                relations=relations,
                version=1,
            )
            self.store.add_wiki_page(page)
            self.store.save_wiki_version(page_id, markdown, note="initial")
            pages.append(page)
            toc.append({"id": page_id, "title": ent})

        graph = {"nodes": [{"id": e, "chunks": len(cs)} for e, cs in entity_to_chunks.items()], "edges": relations}
        return {"pages": [self._page_dict(p) for p in pages], "graph": graph, "toc": toc}

    @staticmethod
    def _page_dict(page: WikiPage) -> Dict[str, Any]:
        return {
            "id": page.id,
            "title": page.title,
            "markdown": page.markdown,
            "entities": page.entities,
            "relations": page.relations,
            "version": page.version,
        }


class WikiMaintainer:
    """Wiki 维护：来源更新、冲突检测、版本回滚、图谱浏览。"""

    def __init__(self, store: MemoryStore) -> None:
        self.store = store

    def update_from_sources(self, page_id: str, facts: List[str], note: str = "updated") -> WikiPage:
        page = self.store.wiki_pages.get(page_id)
        if page is None:
            raise NotFoundError(f"wiki page {page_id} not found")
        addition = "\n".join(f"- {fact}" for fact in facts)
        new_markdown = f"{page.markdown}\n\n## 更新\n{addition}"
        self.store.save_wiki_version(page_id, new_markdown, note=note)
        page.markdown = new_markdown
        page.version += 1
        return page

    def detect_conflicts(self, page_md: str, new_facts: List[str]) -> List[str]:
        """检测新事实与页面已陈述内容冲突（词表级：同一主题正反关键词）。"""
        conflicts: List[str] = []
        for fact in new_facts:
            for existing in page_md.splitlines():
                if fact and fact in existing:
                    continue
                if self._opposite(fact, existing):
                    conflicts.append(fact)
        return conflicts

    @staticmethod
    def _opposite(a: str, b: str) -> bool:
        opposites = {"禁止": "允许", "允许": "禁止", "开始": "结束", "结束": "开始"}
        for x, y in opposites.items():
            if x in a and y in b:
                return True
        return False

    def rollback(self, page_id: str, version: int) -> WikiPage:
        versions = self.store.list_wiki_versions(page_id)
        target = next((v for v in versions if v.version == version), None)
        if target is None:
            raise NotFoundError(f"version {version} of page {page_id} not found")
        page = self.store.wiki_pages.get(page_id)
        if page is None:
            raise NotFoundError(f"wiki page {page_id} not found")
        page.markdown = target.markdown
        page.version = version
        self.store.save_wiki_version(page_id, target.markdown, note=f"rollback to v{version}")
        return page

    def wiki_graph(self, tenant_id: str, kb_id: str) -> Dict[str, Any]:
        pages = self.store.list_wiki_pages(tenant_id, kb_id)
        nodes = [{"id": p.id, "title": p.title} for p in pages]
        edges: List[Dict[str, str]] = []
        for p in pages:
            for rel in p.relations:
                edges.append({"subject": rel["subject"], "relation": rel["relation"], "object": rel["object"]})
        return {"nodes": nodes, "edges": edges}
