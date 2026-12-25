#!/usr/bin/env python3
"""demo_03_session_lineage.py —— 第 3/13 章：SQLite 会话持久化、FTS5 跨会话检索与压缩血缘。

对应章节：第 3 章（会话持久化与血缘）、第 13 章（session_search 工具与带出处召回）。
真实源码：persistence/sqlite/（会话表、消息表、search.py）、tools/session_search_tool.py、
session_retention.py。mini_hermes 模块：session.py。

说明：FTS5 默认 unicode61 分词器对 CJK 不分词，下面的可检索关键词用 ASCII 标记（BOM / wire），
便于在离线环境稳定复现命中；真实工程可换 jieba/icu 分词器。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes import message as M
from mini_hermes.session import SessionSearch, SessionStore

work = fresh_dir("demo_03_session_lineage")
store = SessionStore(work / "db" / "sessions.db")

section("1. 建会话并逐条追加消息（user / assistant 交替落库）")
parent = store.create_session(session_id="s_demo_parent", title="成本汇总", platform="cli")
store.append(parent, M.user("汇总华东区 BOM wire cost"))
store.append(parent, M.assistant("华东区线束合计 12.4 万元（BOM wire）"))
store.append(parent, M.user("再看华南区 BOM wire cost"))
store.append(parent, M.assistant("华南区线束合计 9.8 万元（BOM wire）"))
kv("parent 会话消息数", store.count(parent))
loaded = store.load(parent)
kv("回放角色序列", [m["role"] for m in loaded])
kv("回放首条正文", loaded[0]["content"])

section("2. FTS5 检索：只索引有文本的 user/assistant/tool 消息")
hits = store.search("BOM", limit=5)
kv("命中条数", len(hits))
for h in hits:
    kv(f"命中 {h['citation']}", h["snippet"])
kv("检索标题", hits[0]["title"])

section("3. 压缩产生子会话：父子靠 parent_id 串联，父会话完整保留")
summary = "压缩摘要：保留华东区 12.4 万元、华南区 9.8 万元两条合计（BOM wire）"
child = store.create_child_session(parent, summary)
kv("child 会话 id", child)
kv("parent 消息数（未被删改）", store.count(parent))
kv("child 消息数", store.count(child))
lineage = store.lineage(child)
kv("血缘 chain", dumps(lineage["chain"]))
kv("root", lineage["root"])
kv("depth", lineage["depth"])
kv("parent 的 children", dumps(store.lineage(parent)["children"]))

section("4. SessionSearch 工具：召回 → 片段 → 带出处摘要，可排除当前会话")
searcher = SessionSearch(store)
result = searcher.search("wire", limit=5, exclude_session=child)
kv("命中条数", len(result["hits"]))
kv("truncated", result["truncated"])
kv("摘要", result["summary"])
kv("排除当前会话后 child 自身不命中", all(h["session_id"] != child for h in result["hits"]))

section("5. 跨会话检索：子会话摘要也可被后续问题召回")
child_hits = store.search("BOM", limit=5)
kv("“BOM”命中会话数", len({h["session_id"] for h in child_hits}))
kv("命中 citation", dumps([h["citation"] for h in child_hits]))

section("结论")
kv("一句话", "消息按 session_id + seq 落 SQLite，FTS5 只索引有文本的内容；压缩不删历史而是另起子会话，血缘沿 parent_id 回溯，检索结果带会话与序号出处可回溯")
