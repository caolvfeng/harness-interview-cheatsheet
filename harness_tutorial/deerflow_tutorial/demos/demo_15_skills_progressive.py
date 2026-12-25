#!/usr/bin/env python3
"""demo_15 Skills：发现、frontmatter、渐进式披露与斜杠命令激活。

先静态观察 SkillCatalog：catalog 仅 name+description（token 小），view 才读正文，
activate 才把完整指令与允许工具纳入本次 run；再由 LeadAgent 处理 /research-brief
斜杠命令，观察 active_skills 与 SkillActivationMiddleware 的 trace detail。
"""
from __future__ import annotations

from _common import finish, stage
import mini_deerflow
from mini_deerflow.agent import build_lead_agent
from mini_deerflow.models import ScriptedChatModel
from mini_deerflow.sandbox import LocalVirtualSandboxProvider
from mini_deerflow.skills import SkillCatalog, seed_default_skills


def main() -> None:
    provider = LocalVirtualSandboxProvider(seed=seed_default_skills)
    sandbox = provider.acquire("t-skills").sandbox
    catalog = SkillCatalog(sandbox)

    stage("1. 渐进式 token 预算：catalog vs full body")
    stats = catalog.stats()

    stage("2. catalog prompt 片段（常驻上下文）")
    catalog_prompt = catalog.prompt_section()

    stage("3. 按需 view 单个技能，读取其 allowed_tools")
    brief = catalog.view("research-brief")
    viewed = {"name": brief.name, "allowed_tools": list(brief.allowed_tools)}

    stage("4. 显式 activate 技能")
    activation = catalog.activate("research-brief")

    stage("5. LeadAgent 运行：斜杠命令激活技能并写入 active_skills")
    model = ScriptedChatModel(
        [
            {
                "content": "已按研究简报模板整理：结论 3 条、证据 3 条、待核验 2 条，已写入 outputs。",
                "usage": {"input_tokens": 24, "output_tokens": 12},
            }
        ],
        name="scripted-lead",
    )
    agent = build_lead_agent(model=model, sandbox_provider=provider)
    result = agent.run("t-skills", "/research-brief 请整理结论")

    agent_active_skills = list(result.state.get("active_skills") or [])
    skill_trace_detail = next(
        (entry["detail"] for entry in result.trace if entry["middleware"] == "SkillActivationMiddleware"),
        None,
    )

    finish(
        "demo_15_skills_progressive",
        {
            "stats": stats,
            "catalog_prompt": catalog_prompt,
            "viewed": viewed,
            "activation": activation,
            "agent_active_skills": agent_active_skills,
            "skill_trace_detail": skill_trace_detail,
        },
    )


if __name__ == "__main__":
    main()
