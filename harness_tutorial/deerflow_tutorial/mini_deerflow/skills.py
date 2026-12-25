"""Skills：发现、frontmatter 校验、渐进式加载与激活。

真实 DeerFlow 的 skills/ 包覆盖 catalog/parser/frontmatter/projection/installer/security_scanner。
离线实现保留最关键的三层渐进披露：
1) catalog：只暴露 name + description（常驻 prompt，token 小）
2) view：按需读取 SKILL.md 正文
3) activate：激活后把完整指令与允许工具加入本次 run
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .messages import estimate_tokens
from .sandbox import VirtualSandbox

SKILL_ROOT = "/mnt/skills"
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,63}$")


class SkillValidationError(ValueError):
    pass


@dataclass
class Skill:
    name: str
    description: str
    body: str
    allowed_tools: list[str] = field(default_factory=list)
    version: str = "1.0.0"
    path: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def catalog_entry(self) -> dict[str, str]:
        return {"name": self.name, "description": self.description}

    def token_cost(self) -> dict[str, int]:
        return {
            "catalog": estimate_tokens(self.name + " " + self.description),
            "full": estimate_tokens(self.body),
        }


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """解析最小 YAML frontmatter：支持 scalar 与 [a, b] / 逗号列表。"""
    if not text.startswith("---\n") and not text.startswith("---\r\n"):
        raise SkillValidationError("SKILL.md 必须以 --- frontmatter 开头")
    lines = text.splitlines()
    end = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end = idx
            break
    if end is None:
        raise SkillValidationError("frontmatter 缺少结束分隔符 ---")
    meta: dict[str, Any] = {}
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            raise SkillValidationError(f"无法解析 frontmatter 行：{line!r}")
        key, raw = line.split(":", 1)
        key, value = key.strip(), raw.strip()
        if value.startswith("[") and value.endswith("]"):
            inner = value[1:-1].strip()
            meta[key] = [item.strip().strip("'\"") for item in inner.split(",") if item.strip()] if inner else []
        elif value.lower() in ("true", "false"):
            meta[key] = value.lower() == "true"
        else:
            meta[key] = value.strip("'\"")
    body = "\n".join(lines[end + 1:]).lstrip("\n")
    return meta, body


def parse_skill(text: str, *, path: str = "") -> Skill:
    meta, body = parse_frontmatter(text)
    name = str(meta.get("name") or "")
    description = str(meta.get("description") or "").strip()
    if not NAME_RE.match(name):
        raise SkillValidationError(f"非法 skill 名称：{name!r}（要求小写字母/数字/连字符，2–64 位）")
    if not description:
        raise SkillValidationError(f"skill {name} 缺少 description")
    if not body.strip():
        raise SkillValidationError(f"skill {name} 正文为空")
    allowed_raw = meta.get("allowed-tools", meta.get("allowed_tools", []))
    if isinstance(allowed_raw, str):
        allowed = [item.strip() for item in allowed_raw.split(",") if item.strip()]
    else:
        allowed = list(allowed_raw or [])
    return Skill(
        name=name,
        description=description,
        body=body,
        allowed_tools=allowed,
        version=str(meta.get("version", "1.0.0")),
        path=path,
        metadata={k: v for k, v in meta.items() if k not in {"name", "description"}},
    )


class SkillCatalog:
    """从虚拟 /mnt/skills 读取技能；构造时只解析 frontmatter，不加载正文到 catalog 提示。"""

    def __init__(self, sandbox: VirtualSandbox) -> None:
        self.sandbox = sandbox
        self._skills: dict[str, Skill] = {}
        self._active: list[str] = []
        self.diagnostics: list[dict[str, str]] = []
        self.discover()

    def discover(self) -> None:
        self._skills.clear()
        self.diagnostics.clear()
        prefix = SKILL_ROOT + "/"
        paths = sorted(
            p for p in self.sandbox.files
            if p.startswith(prefix) and p.endswith("/SKILL.md") and p.count("/") == prefix.count("/") + 1
        )
        for path in paths:
            try:
                skill = parse_skill(self.sandbox.read_file(path), path=path)
                if skill.name in self._skills:
                    raise SkillValidationError(f"skill 重名：{skill.name}")
                self._skills[skill.name] = skill
            except SkillValidationError as exc:
                self.diagnostics.append({"path": path, "error": str(exc)})

    def names(self) -> list[str]:
        return sorted(self._skills)

    def catalog(self) -> list[dict[str, str]]:
        return [self._skills[n].catalog_entry() for n in self.names()]

    def prompt_section(self) -> str:
        lines = ["<skills_catalog>"]
        for name in self.names():
            skill = self._skills[name]
            lines.append(f"- {skill.name}: {skill.description}")
        lines.append("</skills_catalog>")
        return "\n".join(lines)

    def view(self, name: str) -> Skill:
        if name not in self._skills:
            raise KeyError(f"skill 不存在：{name}")
        return self._skills[name]

    def activate(self, name: str) -> dict[str, Any]:
        skill = self.view(name)
        if name not in self._active:
            self._active.append(name)
        return {
            "name": skill.name,
            "instructions": skill.body,
            "allowed_tools": list(skill.allowed_tools),
            "version": skill.version,
        }

    def handle_slash(self, command: str) -> dict[str, Any] | None:
        if not command.startswith("/"):
            return None
        name = command[1:].split()[0] if len(command) > 1 else ""
        if name not in self._skills:
            return None
        return self.activate(name)

    @property
    def active(self) -> list[str]:
        return list(self._active)

    def stats(self) -> dict[str, Any]:
        catalog_tokens = sum(s.token_cost()["catalog"] for s in self._skills.values())
        full_tokens = sum(s.token_cost()["full"] for s in self._skills.values())
        return {
            "total": len(self._skills),
            "names": self.names(),
            "active": self.active,
            "catalog_tokens": catalog_tokens,
            "full_body_tokens": full_tokens,
            "saved_tokens": max(0, full_tokens - catalog_tokens),
            "diagnostics": list(self.diagnostics),
        }


def seed_default_skills(sandbox: VirtualSandbox) -> None:
    """给演示沙箱写入两份技能：research-brief 与 data-audit。"""
    skills = {
        "research-brief": """---
name: research-brief
description: 把零散检索结果整理成含结论、证据与待核验项的研究简报
version: 1.2.0
allowed-tools: [web_search, read_file, write_file]
---
# Research Brief

1. 先写三条以内的核心结论，每条必须附来源路径或 URL。
2. 区分「已核验」与「待核验」，不要把公司宣称写成事实。
3. 输出到 `/mnt/user-data/outputs/brief.md`，并在结尾列出未决问题。
""",
        "data-audit": """---
name: data-audit
description: 检查 CSV/JSON 数据的缺失值、重复行与口径一致性
version: 1.0.0
allowed-tools: [read_file, calculator]
---
# Data Audit

1. 先报告行数、列名与缺失率。
2. 对重复主键单独列出，不得静默去重。
3. 所有计算给出公式，便于复核。
""",
    }
    for name, content in skills.items():
        sandbox.write_file(f"{SKILL_ROOT}/{name}/SKILL.md", content, provision=True)
    sandbox.write_file(
        f"{SKILL_ROOT}/research-brief/references/checklist.md",
        "- 结论是否有来源？\n- 是否区分事实与推测？\n",
        provision=True,
    )