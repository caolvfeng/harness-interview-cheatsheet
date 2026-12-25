#!/usr/bin/env python3
"""demo_13_session_search.py —— 第 13 章：SQLite + FTS5 跨会话检索与压缩血缘。

对应章节：第 13 章（跨会话检索 session_search）。
真实源码：tools/session_search_tool.py、persistence/sqlite/conversation/search.py、
tools/session_search_tool.py:143（_resolve_to_parent）。
mini_hermes 模块：session.py。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes import message as M
from mini_hermes.session import SessionSearch, SessionStore

work = fresh_dir("demo_13_session_search")
store = SessionStore(work / "sessions.db")


def seed(sid: str, user_text: str, reply: str) -> None:
    store.append(sid, M.user(user_text))
    store.append(sid, M.assistant(reply))


section("1. 写入三条会话：两条独立 + 一条压缩子会话")
sid_a = store.create_session(title="线束成本对比", platform="cli")
seed(sid_a, "BOM 线束 单价 对比 方案A 方案B", "已给出 方案A 与 方案B 的单价对比")
sid_b = store.create_session(title="供应商报价", platform="gateway")
seed(sid_b, "供应商 线束 报价 清单 华东区", "已整理华东区供应商报价清单")
child_id = store.create_child_session(sid_a, "[上下文摘要] 早前关于 线束 单价 对比 的对话已折叠")
store.append(child_id, M.assistant("子会话继续：按最新单价更新对比表"))

kv("会话数", len(store.list_sessions()))
kv("A 消息数", store.count(sid_a))
kv("B 消息数", store.count(sid_b))

section("2. FTS5 召回：按关键词命中历史会话，带出处片段")
search = SessionSearch(store)
hit = search.search("线束 单价", limit=5)
kv("命中条数", len(hit["hits"]))
for h in hit["hits"]:
    kv("hit", dumps({"citation": h["citation"], "title": h["title"], "snippet": h["snippet"]}))
kv("summary", hit["summary"])

section("3. 排除当前会话：自己的历史不参与召回")
self_hit = search.search("线束", limit=5, exclude_session=sid_a)
kv("排除 A 后命中条数", len(self_hit["hits"]))
kv("排除后不含 A", all(h["session_id"] != sid_a for h in self_hit["hits"]))

section("4. 不相关查询：空命中有兜底文案")
none_hit = search.search("电池 热管理", limit=5)
kv("命中条数", len(none_hit["hits"]))
kv("兜底文案", none_hit["summary"])

section("5. 血缘：压缩子会话沿 parent_id 回溯到根会话")
lineage = store.lineage(child_id)
kv("chain", lineage["chain"])
kv("root", lineage["root"])
kv("children of A", store.lineage(sid_a)["children"])
kv("depth", lineage["depth"])

section("6. 会话恢复：load 按 seq 还原消息序列")
restored = store.load(sid_a)
kv("恢复条数", len(restored))
kv("首条角色", restored[0]["role"])
kv("tool_text 封装", search.tool_text("报价", limit=3)[:120])

section("结论")
kv("一句话", "有文本的 user/assistant/tool 消息进 FTS5 索引，召回结果带 [session:seq] 出处；压缩产生的子会话靠 parent_id 串联，父会话仍完整可查")
