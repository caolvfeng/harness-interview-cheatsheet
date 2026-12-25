#!/usr/bin/env python3
"""demo_02_gateway_routing.py —— 第 2 章：Gateway 常驻消息平台层的路由全链路。

对应章节：第 2 章（Gateway：授权、配对、会话键、斜杠命令、会话锁与回传）、第 25 章（网关 hooks）。
真实源码：gateway/run.py（GatewayRunner、_handle_message、_handle_message_with_agent）、
gateway/run_inbound.py、gateway/authz_mixin.py（dm_policy: open/allowlist/disabled/pairing）、
gateway/platforms/event.py（MessageEvent）、gateway/platforms/base.py、gateway/hooks.py。
mini_hermes 模块：gateway.py。
"""
from __future__ import annotations

from _support import dumps, fresh_dir, kv, section

from mini_hermes import (AIAgent, FakePlatform, GatewayRunner, HermesConfig, HermesHome,
                         MessageEvent, ScriptedModel)

work = fresh_dir("demo_02_gateway_routing")
config = HermesConfig(profile="main")


def make_factory(home_name: str, replies: list[str]):
    """工厂：Gateway 按会话键取/建 AIAgent，模型用确定性脚本。"""
    def factory(**kwargs):
        home = HermesHome(work / home_name).ensure()
        model = ScriptedModel("scripted", [{"content": r} for r in replies])
        return AIAgent(model, home=home, config=config)
    return factory


def build_runner(home_name: str, *, allowlist: set[str] | None = None,
                 hooks: list | None = None, mirror_to: list[str] | None = None):
    telegram = FakePlatform("telegram")
    whatsapp = FakePlatform("whatsapp")
    runner = GatewayRunner(
        home=HermesHome(work / home_name).ensure(),
        platforms={"telegram": telegram, "whatsapp": whatsapp},
        make_agent=make_factory(home_name, ["已记录：本周 BOM 成本汇总。"]),
        config=config, allowlist=allowlist, hooks=hooks, mirror_to=mirror_to,
    )
    return runner, telegram, whatsapp


section("1. 白名单用户 DM：授权放行 → 会话键 → 跑一轮 → 适配器回传")
runner, tg, _ = build_runner("allowed", allowlist={"telegram:u_allow"})
ev = MessageEvent(platform="telegram", chat_id="c_100", user_id="u_allow", text="记录本周 BOM 成本")
reply = runner.handle(ev)
kv("status", reply.status)
kv("session_key", reply.session_key)
kv("回传正文", reply.reply)
kv("outbox 条数", len(tg.outbox))
kv("history_len", reply.detail.get("history_len"))

section("2. 会话键构成：profile + 平台 + 会话类型 + chat_id，thread_id 作为子键")
ev_thread = MessageEvent(platform="telegram", chat_id="c_100", user_id="u_allow",
                         text="跟帖", thread_id="thread_7")
kv("无 thread 键", GatewayRunner.session_key(ev))
kv("带 thread 键", GatewayRunner.session_key(ev_thread))

section("3. 陌生 DM：先走配对握手，终端侧 hermes pair 确认后才放行（配对码不落地快照）")
runner2, tg2, _ = build_runner("pairing")
ev_new = MessageEvent(platform="telegram", chat_id="c_200", user_id="u_new", text="你好")
pairing = runner2.handle(ev_new)
kv("首次 status", pairing.status)
kv("pending 已登记", ("telegram", "u_new") in runner2.pending_pairing)
kv("握手文案不含身份信息", "配对码" in pairing.reply)
# 终端侧拿到配对码后执行 hermes pair <code>：这里直接用内部登记的码完成确认
code = runner2.pending_pairing[("telegram", "u_new")]
confirmed = runner2.pair(code)
kv("pair 返回 (platform, user)", confirmed)
kv("已配对集合", dumps({k: sorted(v) for k, v in runner2.paired.items()}))
ev_after = MessageEvent(platform="telegram", chat_id="c_200", user_id="u_new", text="记录本周成本")
after = runner2.handle(ev_after)
kv("配对后 status", after.status)
kv("配对后回传", after.reply)

section("4. 陌生群聊：未授权直接拒绝，不进入模型循环")
runner3, tg3, _ = build_runner("denied")
ev_group = MessageEvent(platform="telegram", chat_id="g_9", user_id="u_stranger",
                        text="在群里 @ 了机器人", chat_type="group")
denied = runner3.handle(ev_group)
kv("status", denied.status)
kv("reply", denied.reply)
kv("群消息未建 agent", len(runner3.agents) == 0)

section("5. pre_gateway_message hooks：rewrite 改写正文 / drop 静默丢弃")
def hook_rewrite(ev: MessageEvent):
    if "请改写" in ev.text:
        return {"action": "rewrite", "text": "改写后的正文：本周线束成本口径"}
    return None

def hook_drop(ev: MessageEvent):
    if "丢弃" in ev.text:
        return {"action": "drop", "by": "spam-filter"}
    return None

runner4, tg4, _ = build_runner("hooks", allowlist={"telegram:u_hook"},
                               hooks=[hook_rewrite, hook_drop])
rewritten = runner4.handle(MessageEvent(platform="telegram", chat_id="c_300", user_id="u_hook",
                                        text="请改写这条消息"))
kv("rewrite 后 status", rewritten.status)
kv("改写后 agent 收到的正文", runner4.agents[rewritten.session_key].messages[0]["content"])
dropped = runner4.handle(MessageEvent(platform="telegram", chat_id="c_300", user_id="u_hook",
                                     text="这条要丢弃"))
kv("drop 后 status", dropped.status)
kv("drop 由 hook", dropped.detail.get("by"))

section("6. 镜像：主平台答复同时转发到 mirror_to 所列平台")
runner5, tg5, wa5 = build_runner("mirror", allowlist={"telegram:u_mirror"}, mirror_to=["whatsapp"])
runner5.handle(MessageEvent(platform="telegram", chat_id="c_400", user_id="u_mirror", text="记录成本"))
kv("telegram 回传条数", len(tg5.outbox))
kv("whatsapp 镜像条数", len(wa5.outbox))
kv("镜像正文前缀", wa5.outbox[0]["text"].split("] ")[0] + "]")

section("7. 斜杠命令：/help / /status / /new 不进入模型循环")
runner6, tg6, _ = build_runner("commands", allowlist={"telegram:u_cmd"})
runner6.handle(MessageEvent(platform="telegram", chat_id="c_500", user_id="u_cmd", text="先聊一句"))
help_reply = runner6.handle(MessageEvent(platform="telegram", chat_id="c_500", user_id="u_cmd", text="/help"))
status_reply = runner6.handle(MessageEvent(platform="telegram", chat_id="c_500", user_id="u_cmd", text="/status"))
new_reply = runner6.handle(MessageEvent(platform="telegram", chat_id="c_500", user_id="u_cmd", text="/new"))
kv("/help status", help_reply.status)
kv("/help 正文", help_reply.reply)
kv("/status 正文", status_reply.reply)
kv("/new 后会话已重建", new_reply.status == "command" and len(runner6.agents) == 0)

section("8. 路由统计：received / replied / denied / pairing / hooked / commands")
kv("主链路 stats", dumps(runner.stats))
kv("配对场景 stats", dumps(runner2.stats))
kv("拒绝场景 stats", dumps(runner3.stats))
kv("hooks 场景 stats", dumps(runner4.stats))

section("结论")
kv("一句话", "Gateway 只做平台适配与路由：授权与配对拦在模型之外，会话键隔离上下文，hooks 可改写/丢弃入站消息，斜杠命令与镜像都是常驻层能力，内核 AIAgent 不感知平台来源")
