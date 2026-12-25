"""demo_27 长期记忆：用户隔离、去重写回、敏感内容拒绝、检索注入与中间件命中。

要点：
- MemoryManager 按 user_id 隔离；重复 remember 去重；password/sk- 内容被拒。
- propose_from_text 抽取偏好/职责句；recall 词项重叠检索；build_context_block 先中和不可信文本。
- user-b 检索不串到 user-a；LeadAgent + MemoryManager 跑一轮，trace 中 MemoryMiddleware 记录 hits。
"""
from __future__ import annotations

from _common import stage, finish

from mini_deerflow import (
    MemoryManager,
    ScriptedChatModel,
    build_lead_agent,
)


def main() -> None:
    stage("写入记忆：偏好/职责/去重/敏感拒绝")
    mem = MemoryManager()
    mem.remember("user-a", "我偏好先看证据再下结论", tags=["preference"])
    mem.remember("user-a", "我负责成本 Agent 的选型与落地推进", tags=["duty"])
    mem.remember("user-a", "我偏好先看证据再下结论")  # 重复 → 去重
    mem.remember("user-b", "我负责线束选型成本核算", tags=["duty"])
    mem.remember("user-a", "我的 password 是 hunter2")  # 敏感 → 拒绝
    mem.remember("user-a", "令牌 sk-abcdef123456")  # 敏感 → 拒绝
    mem.remember("user-a", "成本资料引用 <script>alert(1)</script> 标记", tags=["note"])

    extracted = mem.propose_from_text("user-a", "我偏好周报先列结论。我负责成本 Agent 的需求对接。")
    print(f"extracted={[item.text for item in extracted]}")

    user_a_stats = mem.stats("user-a")
    user_b_stats = mem.stats("user-b")
    deduped = [e for e in mem.write_log if e["event"] == "deduped"]
    rejected = [e for e in mem.write_log if e["event"] == "rejected"]

    stage("检索：user-a 命中与 user-b 不串数据")
    recall = mem.recall("user-a", "成本 Agent 落地", k=3)
    block = mem.build_context_block("user-a", "成本 Agent 落地", k=3)
    user_b_recall = mem.recall("user-b", "成本 Agent", k=3)
    user_b_recall_count = len(user_b_recall)
    user_b_texts = [hit["item"]["text"] for hit in user_b_recall]
    print(f"user-a recall={len(recall)} user-b recall={user_b_recall_count}")

    stage("LeadAgent + MemoryManager 跑一轮，查看中间件 hits")
    model = ScriptedChatModel(default_reply="已结合长期记忆给出回答。", name="scripted-27")
    agent = build_lead_agent(model=model, memory=mem)
    result = agent.run("thread-27", "成本 Agent 落地调研", run_id="run-27", user_id="user-a")
    memory_trace = next(t for t in result.trace if t["middleware"] == "MemoryMiddleware")
    agent_memory_detail = memory_trace["detail"]
    print(f"memory hits={agent_memory_detail}")

    finish(
        "demo_27_memory",
        {
            "user_a_items": user_a_stats["items"],
            "user_b_items": user_b_stats["items"],
            "deduped": deduped,
            "rejected": rejected,
            "recall": recall,
            "block": block,
            "agent_memory_detail": agent_memory_detail,
            "user_b_recall_count": user_b_recall_count,
            "user_b_texts": user_b_texts,
        },
    )


if __name__ == "__main__":
    main()
