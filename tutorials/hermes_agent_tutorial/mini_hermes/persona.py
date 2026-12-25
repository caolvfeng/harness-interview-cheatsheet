"""mini_hermes.persona —— SOUL.md、AGENTS.md、.hermes.md 与五份“会变的文件”的边界。

真实源码：agent/prompt_builder.py（_find_git_root、_find_hermes_md、_scan_context_content、
context_files 进 context 层）、agent/system_prompt.py（_identity_parts 里的 SOUL.md）、
agent/agent_init.py（记忆注入）。讲义第 26 章逐段讲。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .prompt import PromptTiers

# 五份文件的边界表：谁写、何时变、进哪一层、是否会打破缓存前缀
FILE_BOUNDARIES: list[dict[str, str]] = [
    {"file": "SOUL.md", "writer": "用户手写", "changes": "很少变", "tier": "stable", "note": "身份与个性；会话中冻结"},
    {"file": "AGENTS.md", "writer": "仓库维护者", "changes": "随提交变", "tier": "context", "note": "项目约定；会话开始读一次"},
    {"file": ".hermes.md", "writer": "用户/项目", "changes": "偶发", "tier": "context", "note": "项目级 Hermes 专属规则；优先于 AGENTS.md 的同名文件"},
    {"file": "MEMORY.md", "writer": "agent 自己（memory 工具）", "changes": "运行时任意时刻", "tier": "volatile（会话快照）", "note": "有界 2200 字符；写完下个会话生效"},
    {"file": "USER.md", "writer": "agent 自己（memory 工具 target=user）", "changes": "运行时任意时刻", "tier": "volatile（会话快照）", "note": "有界 1375 字符；描述用户偏好"},
]


def load_soul(home: Any) -> str:
    p = Path(home.root) / "SOUL.md"
    return p.read_text(encoding="utf-8").strip() if p.is_file() else ""


def _find_git_root(start: Path) -> Path | None:
    cur = start.resolve()
    for cand in (cur, *cur.parents):
        if (cand / ".git").exists():
            return cand
    return None


def load_context_files(cwd: Path | str, *, max_chars: int = 4000) -> list[tuple[str, str]]:
    """按“cwd 向上到 git 根”收集 AGENTS.md；`.hermes.md` 优先并替代同目录的 AGENTS.md。"""
    cwd = Path(cwd).resolve()
    root = _find_git_root(cwd) or cwd
    chain: list[Path] = []
    cur = cwd
    while True:
        chain.append(cur)
        if cur == root or cur.parent == cur:
            break
        cur = cur.parent
    found: list[tuple[str, str]] = []
    for d in reversed(chain):           # 外层在前，内层更具体
        hermes = d / ".hermes.md"
        agents = d / "AGENTS.md"
        chosen = hermes if hermes.is_file() else (agents if agents.is_file() else None)
        if chosen is not None:
            text = chosen.read_text(encoding="utf-8")[:max_chars].strip()
            if text:
                found.append((chosen.name if d == cwd else f"{d.name}/{chosen.name}", text))
    return found


@dataclass
class PersonaBundle:
    soul: str = ""
    context_files: list[tuple[str, str]] = field(default_factory=list)

    def apply(self, tiers: PromptTiers) -> PromptTiers:
        if self.soul and f"# SOUL.md\n{self.soul}" not in tiers.stable:
            tiers.stable.insert(1, f"# SOUL.md\n{self.soul}")
        existing = set(tiers.context)
        for name, body in self.context_files:
            block = f"# {name}\n{body}"
            if block not in existing:
                tiers.context.append(block)
        return tiers


def load_persona(home: Any, cwd: Path | str) -> PersonaBundle:
    return PersonaBundle(soul=load_soul(home), context_files=load_context_files(cwd))