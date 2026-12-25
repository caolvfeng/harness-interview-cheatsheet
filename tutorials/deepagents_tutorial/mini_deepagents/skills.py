"""Agent Skills：从后端加载 SKILL.md，按来源覆盖并提供渐进披露。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any

from .backend import Backend, normalize_path
from .middleware import AgentState, Middleware, ModelRequest
from .types import HumanMessage

FRONTMATTER = re.compile(r"^---\n(.*?)\n---\n(.*)$", re.S)
MAX_SKILL_SIZE = 10 * 1024 * 1024


@dataclass
class Skill:
    name: str
    description: str
    path: str
    body: str
    source: str


def parse_skill_md(text: str, path: str, source: str = "") -> dict[str, Any] | None:
    match = FRONTMATTER.match(text)
    if not match:
        return None
    meta: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" not in line or line.startswith((" ", "\t")):
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip('"').strip("'")
    if "name" not in meta or "description" not in meta:
        return None
    directory = PurePosixPath(path).parent.name
    if meta["name"] != directory:
        return None
    return {
        "name": meta["name"],
        "description": meta["description"],
        "path": normalize_path(path),
        "body": match.group(2).strip(),
        "source": source,
    }


def load_skills(backend: Backend, sources: list[str]) -> tuple[list[Skill], list[str]]:
    """扫描 sources 下的 `<source>/<skill-name>/SKILL.md`，后者覆盖前者。"""
    skills: dict[str, Skill] = {}
    warnings: list[str] = []
    for source in sources:
        prefix = normalize_path(source).rstrip("/") + "/"
        for path in backend.list_files():
            if not path.startswith(prefix) or not path.endswith("/SKILL.md"):
                continue
            rel = path[len(prefix) :]
            if rel.count("/") != 1:
                continue
            try:
                text = backend.read(path)
            except Exception as exc:
                warnings.append(f"{path}: {exc}")
                continue
            if len(text.encode("utf-8")) > MAX_SKILL_SIZE:
                warnings.append(f"{path}: file too large")
                continue
            parsed = parse_skill_md(text, path, source)
            if parsed is None:
                warnings.append(f"{path}: invalid frontmatter or name/directory mismatch")
                continue
            skills[parsed["name"]] = Skill(**parsed)
    return list(skills.values()), warnings


class SkillsMiddleware(Middleware):
    name = "SkillsMiddleware"

    def __init__(self, backend: Backend, sources: list[str]) -> None:
        self.backend = backend
        self.sources = sources
        self.skills: list[Skill] = []
        self.warnings: list[str] = []

    def before_agent(self, state: AgentState) -> dict[str, Any] | None:
        self.skills, self.warnings = load_skills(self.backend, self.sources)
        return None

    def _catalog(self) -> str:
        lines = ["## Skills System", "按需使用 read_file 读取 SKILL.md 全文（limit=1000），不要凭名称猜测步骤。", "Available Skills:"]
        for skill in self.skills:
            lines.append(f"- {skill.name}: {skill.description} (path: {skill.path})")
        if self.warnings:
            lines.append("Load warnings:")
            lines.extend(f"- {w}" for w in self.warnings)
        return "\n".join(lines)

    def modify_request(self, state: AgentState, request: ModelRequest) -> ModelRequest:
        prompt = request.system_prompt or ""
        if "## Skills System" not in prompt:
            prompt = (prompt + "\n\n" + self._catalog()).strip()
        request.system_prompt = prompt
        # pinned_skills：把指定技能全文作为 HumanMessage 追加，保证模型一定看到
        for name in state.pinned_skills:
            skill = next((s for s in self.skills if s.name == name), None)
            if skill and not any(getattr(m, "extra_skill", None) == name for m in request.messages):
                message = HumanMessage(content=f'<skill name="{skill.name}" path="{skill.path}">\n{skill.body}\n</skill>')
                setattr(message, "extra_skill", name)
                request.messages = [*request.messages, message]
        return request