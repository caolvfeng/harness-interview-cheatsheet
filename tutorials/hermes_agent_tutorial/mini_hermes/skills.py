"""mini_hermes.skills —— SKILL.md 渐进披露、skill_manage 与建议性 linter。

真实源码：tools/skills_tool.py、tools/skill_manager_tool.py（create / patch）、tools/skill_linter.py、
tools/skill_lock.py、tools/skills_guard.py、agent/learn_prompt.py（/learn）。
讲义第 14 章逐段讲；Curator 见 curator.py。
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SKILL_FILE = "SKILL.md"
SECRET_PATTERNS = [re.compile(r"sk-[A-Za-z0-9]{12,}"), re.compile(r"(?i)password\s*=\s*\S+"),
                   re.compile(r"(?i)api[_-]?key\s*[:=]\s*\S+")]
SCRIPT_REF = re.compile(r"`(scripts/[A-Za-z0-9_./-]+)`")


@dataclass
class Skill:
    name: str
    description: str
    body: str
    path: Path
    source: str = "agent"        # agent | bundled | hub
    front: dict[str, Any] = field(default_factory=dict)

    @property
    def pinned(self) -> bool:
        return bool(self.front.get("pinned"))

    @property
    def locked(self) -> bool:
        return bool(self.front.get("locked"))

    @property
    def updated_ts(self) -> float:
        return float(self.front.get("updated_ts") or self.path.stat().st_mtime)


def parse_skill(text: str) -> tuple[dict[str, Any], str]:
    """极简 YAML frontmatter 解析：只认 key: value 与 [a, b] 列表，零依赖。"""
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    front: dict[str, Any] = {}
    for line in parts[1].splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        key, value = key.strip(), value.strip()
        if value.startswith("[") and value.endswith("]"):
            front[key] = [v.strip().strip("'\"") for v in value[1:-1].split(",") if v.strip()]
        elif value.lower() in ("true", "false"):
            front[key] = value.lower() == "true"
        else:
            try:
                front[key] = float(value) if "." in value and value.replace(".", "").isdigit() else int(value)
            except ValueError:
                front[key] = value.strip("'\"")
    return front, parts[2].strip()


def render_skill(name: str, description: str, body: str, **front: Any) -> str:
    lines = ["---", f"name: {name}", f"description: {description}"]
    for k, v in front.items():
        lines.append(f"{k}: {v}")
    lines.append("---")
    lines.append("")
    lines.append(body.strip())
    lines.append("")
    return "\n".join(lines)


# ── 建议性 linter（只报问题，绝不阻止写入）────────────────────────────────
class SkillLinter:
    @staticmethod
    def lint(text: str, *, dir_name: str | None = None) -> list[dict[str, str]]:
        issues: list[dict[str, str]] = []
        if not text.startswith("---"):
            issues.append({"level": "error", "code": "E001", "message": "缺少 frontmatter（--- 开头）"})
            return issues
        front, body = parse_skill(text)
        name = front.get("name")
        desc = front.get("description")
        if not name:
            issues.append({"level": "error", "code": "E002", "message": "frontmatter 缺少 name"})
        elif dir_name and name != dir_name:
            issues.append({"level": "error", "code": "E003", "message": f"name={name} 与目录名 {dir_name} 不一致"})
        if not desc:
            issues.append({"level": "error", "code": "E002", "message": "frontmatter 缺少 description"})
        elif len(desc) > 120:
            issues.append({"level": "warn", "code": "W101", "message": f"description 过长（{len(desc)} > 120 字符），索引用它做路由会变模糊"})
        if len(body.splitlines()) > 300:
            issues.append({"level": "warn", "code": "W102", "message": "正文超过 300 行，建议把细节移到 references/"})
        for pat in SECRET_PATTERNS:
            if pat.search(text):
                issues.append({"level": "error", "code": "W103", "message": "疑似包含密钥/口令，写入前必须脱敏"})
                break
        if "## When to use" not in body and "## 何时使用" not in body:
            issues.append({"level": "warn", "code": "W105", "message": "建议保留 “## When to use” 小节，写明触发场景"})
        return issues


class SkillLockError(PermissionError):
    pass


class SkillRegistry:
    """扫描 <home>/skills/<name>/SKILL.md；索引只暴露 name + description（渐进披露第一层）。"""

    def __init__(self, skills_dir: Path | str):
        self.skills_dir = Path(skills_dir)
        self.skills: dict[str, Skill] = {}

    def scan(self) -> "SkillRegistry":
        self.skills = {}
        if not self.skills_dir.is_dir():
            return self
        for child in sorted(self.skills_dir.iterdir()):
            if not child.is_dir() or child.name.startswith("."):
                continue
            f = child / SKILL_FILE
            if not f.is_file():
                continue
            text = f.read_text(encoding="utf-8")
            front, body = parse_skill(text)
            src = "agent" if front.get("source", "agent") == "agent" else str(front.get("source"))
            name = str(front.get("name") or child.name)
            self.skills[name] = Skill(name=name, description=str(front.get("description") or ""), body=body,
                                      path=f, source=src, front=front)
        return self

    # 第一层：只给索引
    def index_block(self) -> str:
        if not self.skills:
            return ""
        lines = ["<available_skills>"]
        for s in self.skills.values():
            lines.append(f"- {s.name}: {s.description}")
        lines.append("</available_skills>")
        return "\n".join(lines)

    # 第二层：按需加载正文
    def load_body(self, name: str) -> str:
        s = self.skills.get(name)
        return s.body if s else ""

    # 第三层：按需读 references/
    def read_reference(self, name: str, rel: str) -> str:
        s = self.skills.get(name)
        if not s:
            raise KeyError(name)
        target = (s.path.parent / "references" / rel).resolve()
        if not str(target).startswith(str(s.path.parent.resolve())):
            raise PermissionError("references 路径越界")
        return target.read_text(encoding="utf-8")

    def match(self, query: str) -> list[str]:
        """按 name/description 的字符二元组重合度做路由（真实工程由模型看索引自己选）。"""
        def grams(t: str) -> set[str]:
            t = re.sub(r"\s+", "", t.lower())
            return {t[i:i + 2] for i in range(len(t) - 1)}
        q = grams(query)
        scored = []
        for s in self.skills.values():
            sc = len(q & grams(s.name + " " + s.description))
            if sc >= 2:
                scored.append((sc, s.name))
        return [n for _, n in sorted(scored, key=lambda x: (-x[0], x[1]))]


class SkillManager:
    """skill_manage 的 create / patch，带 lock 检查、建议性 lint 与 write_approval 挂起审批。"""

    def __init__(self, registry: SkillRegistry, *, write_approval: bool = False):
        self.registry = registry
        self.write_approval = write_approval
        self.pending: dict[str, dict[str, Any]] = {}
        self.audit: list[dict[str, Any]] = []
        self._seq = 0

    def _skill_dir(self, name: str) -> Path:
        return self.registry.skills_dir / name

    def _check_lock(self, name: str) -> None:
        s = self.registry.skills.get(name)
        if s and s.locked:
            raise SkillLockError(f"技能 {name} 已 lock：任何写入都拒绝（含 --yolo、cron、子代理与 curator）")

    def _stage_or_write(self, action: str, name: str, text: str, issues: list[dict[str, str]]) -> dict[str, Any]:
        errors = [i for i in issues if i["level"] == "error"]
        if errors:
            return {"success": False, "status": "lint_failed", "issues": issues,
                    "message": "linter 报错，未落盘（linter 是建议性的，但 error 级问题由调用方决定是否强制）"}
        if self.write_approval:
            self._seq += 1
            pid = f"pend_{self._seq:03d}"
            self.pending[pid] = {"id": pid, "action": action, "name": name, "text": text, "issues": issues, "ts": time.time()}
            self.audit.append({"action": action, "name": name, "result": "pending", "id": pid})
            return {"success": True, "status": "pending", "pending_id": pid, "issues": issues,
                    "message": "skills.write_approval=True：写入已挂起，等待人工批准"}
        return self._write(action, name, text, issues)

    def _write(self, action: str, name: str, text: str, issues: list[dict[str, str]]) -> dict[str, Any]:
        d = self._skill_dir(name)
        d.mkdir(parents=True, exist_ok=True)
        (d / SKILL_FILE).write_text(text, encoding="utf-8")
        self.registry.scan()
        self.audit.append({"action": action, "name": name, "result": "written"})
        return {"success": True, "status": "written", "name": name, "issues": issues,
                "path": str(d / SKILL_FILE).replace("\\", "/")}

    def approve(self, pending_id: str) -> dict[str, Any]:
        item = self.pending.pop(pending_id, None)
        if not item:
            return {"success": False, "error": f"没有待审批项 {pending_id}"}
        return self._write(item["action"], item["name"], item["text"], item["issues"])

    def reject(self, pending_id: str, reason: str = "") -> dict[str, Any]:
        item = self.pending.pop(pending_id, None)
        if not item:
            return {"success": False, "error": f"没有待审批项 {pending_id}"}
        self.audit.append({"action": item["action"], "name": item["name"], "result": f"rejected:{reason}"})
        return {"success": True, "status": "rejected", "pending_id": pending_id}

    # ── 对模型暴露的 skill_manage ─────────────────────────────────────────
    def skill_manage(self, action: str, name: str, *, content: str | None = None,
                     old_text: str | None = None, new_text: str | None = None, **front: Any) -> dict[str, Any]:
        if action == "create":
            self._check_lock(name)
            if not content:
                return {"success": False, "status": "lint_failed", "issues": [{"level": "error", "code": "E001", "message": "content 为空"}]}
            text = content if content.startswith("---") else render_skill(name, front.get("description", name), content)
            return self._stage_or_write("create", name, text, SkillLinter.lint(text, dir_name=name))
        if action == "patch":
            self._check_lock(name)
            s = self.registry.skills.get(name)
            if not s:
                return {"success": False, "status": "not_found", "message": f"技能 {name} 不存在"}
            if not old_text or old_text not in s.body:
                return {"success": False, "status": "not_found", "message": "patch 的 old_text 在正文中未找到"}
            if s.body.count(old_text) > 1:
                return {"success": False, "status": "ambiguous", "message": "old_text 在正文中出现多次，请扩大上下文"}
            new_body = s.body.replace(old_text, new_text or "", 1)
            text = render_skill(name, s.description, new_body, **{k: v for k, v in s.front.items() if k not in ("name", "description")})
            return self._stage_or_write("patch", name, text, SkillLinter.lint(text, dir_name=name))
        return {"success": False, "status": "bad_action", "message": f"未知 action: {action}（create / patch）"}


def draft_skill_from_transcript(name: str, description: str, transcript: list[dict[str, Any]]) -> str:
    """`/learn` 的核心：从一次成功对话里起草 SKILL.md。真实工程交给模型总结（agent/learn_prompt.py）。"""
    steps: list[str] = []
    for m in transcript:
        if m.get("role") == "assistant" and m.get("tool_calls"):
            for tc in m["tool_calls"]:
                steps.append(f"调用 `{tc['function']['name']}`：`{tc['function']['arguments'][:120]}`")
        elif m.get("role") == "assistant" and m.get("content"):
            steps.append(f"总结：{m['content'][:160]}")
    body = "## When to use\n" + description + "\n\n## Steps\n" + "\n".join(f"{i + 1}. {s}" for i, s in enumerate(steps[:8]))
    return render_skill(name, description, body, source="agent", created_by="learn", updated_ts=int(time.time()))