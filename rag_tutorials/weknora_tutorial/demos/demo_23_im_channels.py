# -*- coding: utf-8 -*-
"""第 23 章 渠道适配 —— 九个 IM 渠道入站归一化、回复风格（Markdown/纯文本/卡片）、
ChannelRouter 的会话映射与分发。

真实锚点：
- 九个渠道适配器：``internal/im/``（wecom/feishu/wechat/dingtalk/qqbot/slack/
  telegram/mattermost/yunzhijia）；
- 入站消息字段归一化：``internal/im/types.go``；
- 渠道路由回链会话：``internal/web/api/routes_agent.go#L305-L309``；
- 渠道凭据加密存储：``internal/application/service/credentials.go``。
mini 模块：mini_weknora/channels.py。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _support as S
from mini_weknora import CHANNELS, ChannelAdapter, ChannelRouter, ValidationError


def main() -> None:
    fx = S.build_fixture()
    rag = S.make_rag_service(fx.store, fx.index, fx.embedder)

    print(S.section("23.1 渠道清单与回复风格"))
    print(S.kv("channels", list(CHANNELS)))
    adapters = {
        "wecom": ChannelAdapter("wecom", style="card"),
        "feishu": ChannelAdapter("feishu", style="markdown"),
        "wechat": ChannelAdapter("wechat", style="plain"),
    }
    for kind, adapter in adapters.items():
        print(S.kv(kind, {"style": adapter.style}))

    print(S.section("23.2 入站归一化（字段差异抹平）"))
    payloads = [
        {"channel": "wecom", "open_id": "u-1", "content": "审批权限如何划分"},
        {"channel": "feishu", "user_id": "u-2", "text": "报销时限是多久"},
        {"channel": "wechat", "open_id": "u-3", "text": "供应商准入条件"},
    ]
    for p in payloads:
        msg = adapters[p["channel"]].normalize_inbound(p)
        print(S.kv("inbound", {"channel": msg.channel, "user": msg.user_id, "text": msg.text}))

    print(S.section("23.3 回复格式化（同一答案三种风格）"))
    citations = [{"index": 1, "kb_id": fx.kb.id, "chunk_id": fx.chunks[0].id}]
    for kind, adapter in adapters.items():
        print(S.kv(kind, adapter.format_reply("审批权限按职级划分", citations)))

    print(S.section("23.4 Router 分发：同渠道+用户复用会话"))
    router = ChannelRouter(rag)
    for adapter in adapters.values():
        router.register(adapter)
    first = router.dispatch(fx.tenant.id, {"channel": "wecom", "open_id": "u-9", "text": "审批权限如何划分"})
    second = router.dispatch(fx.tenant.id, {"channel": "wecom", "open_id": "u-9", "text": "报销时限是多久"})
    print(S.kv("first_reply", first["reply"]))
    print(S.kv("second_reply", second["reply"]))

    print(S.section("23.5 边界：未注册渠道拒绝分发"))
    try:
        router.dispatch(fx.tenant.id, {"channel": "qqbot", "text": "x"})
    except ValidationError as exc:
        print(S.kv("error", {"message": str(exc)}))


if __name__ == "__main__":
    main()
