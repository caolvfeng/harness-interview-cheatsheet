"""mini_hermes.config —— profile 隔离的 HERMES_HOME 与集中默认值。

对应真实源码：hermes_constants.py（路径解析）、hermes_cli/config_defaults.py（默认值）、
agent/agent_init.py（把配置装进 AIAgent）。真实工程里三者分散在多个 8000+ 行文件里，
mini 版把它们收敛成一个文件，方便对照讲义第 4、10、11 章。
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path


@dataclass
class HermesConfig:
    """一次运行的全部可调参数（真实工程里来自 cli-config.yaml + 环境变量 + CLI 参数）。"""

    profile: str = "main"
    # ── 循环与预算（第 7 章）────────────────────────────────────────────
    max_turns: int = 500          # agent.max_turns，即 IterationBudget 的上限
    # ── 上下文压缩（第 11 章）──────────────────────────────────────────
    preflight_compact_ratio: float = 0.50   # 每轮开头的预检阈值
    hygiene_compact_ratio: float = 0.85     # Gateway 轮间的卫生压缩阈值
    keep_last_messages: int = 20            # 压缩时至少保留的尾部消息数
    context_window: int = 8000              # 演示用的上下文窗口（token）
    # ── 记忆（第 12 章）────────────────────────────────────────────────
    memory_char_limit: int = 2200
    user_char_limit: int = 1375
    # ── 模型与回退（第 8、9 章）────────────────────────────────────────
    api_mode: str | None = None             # 显式指定；None 走解析优先级
    fallback_providers: list[str] = field(default_factory=list)
    # ── 技能与 Curator（第 14、15、25 章）──────────────────────────────
    skills_write_approval: bool = False
    curator_enabled: bool = True
    curator_consolidate: bool = True
    stale_after_days: int = 30
    archive_after_days: int = 90
    # ── 无人值守（第 25 章）────────────────────────────────────────────
    yolo: bool = False
    # ── 子代理（第 23 章）──────────────────────────────────────────────
    delegation_max_iterations: int = 50

    def with_(self, **changes) -> "HermesConfig":
        return replace(self, **changes)


class HermesHome:
    """单个 profile 的 HERMES_HOME。所有落盘路径都由它派生，绝不越过 profile 边界。"""

    def __init__(self, root: Path | str, profile: str = "main"):
        self.root = Path(root)
        self.profile = profile

    # ── 目录 ────────────────────────────────────────────────────────────
    @property
    def memories_dir(self) -> Path:
        return self.root / "memories"

    @property
    def memory_path(self) -> Path:
        return self.memories_dir / "MEMORY.md"

    @property
    def user_path(self) -> Path:
        return self.memories_dir / "USER.md"

    @property
    def sessions_db(self) -> Path:
        return self.root / "sessions.db"

    @property
    def skills_dir(self) -> Path:
        return self.root / "skills"

    @property
    def backups_dir(self) -> Path:
        return self.skills_dir / ".curator_backups"

    @property
    def archive_dir(self) -> Path:
        return self.skills_dir / ".archive"

    @property
    def plugins_dir(self) -> Path:
        return self.root / "plugins"

    @property
    def cron_dir(self) -> Path:
        return self.root / "cron"

    @property
    def cron_jobs_path(self) -> Path:
        return self.cron_dir / "jobs.json"

    @property
    def soul_path(self) -> Path:
        return self.root / "SOUL.md"

    @property
    def gateway_pid(self) -> Path:
        return self.root / "gateway.pid"

    def ensure(self) -> "HermesHome":
        for d in (self.root, self.memories_dir, self.skills_dir, self.plugins_dir, self.cron_dir):
            d.mkdir(parents=True, exist_ok=True)
        return self

    def __repr__(self) -> str:  # pragma: no cover - 仅调试
        return f"HermesHome(profile={self.profile!r}, root={str(self.root)!r})"


class ProfileManager:
    """`hermes -p <name>` 的实现：每个 profile 一个独立 HERMES_HOME。

    真实工程中 profile 由环境变量 HERMES_HOME 切换，配置、记忆、会话、gateway PID
    全部落在该目录内，因此两个 profile 之间在文件系统层面互不可见（第 4、25 章）。
    """

    def __init__(self, root: Path | str):
        self.root = Path(root)

    def home(self, profile: str = "main") -> HermesHome:
        if profile in ("", "main", "default"):
            return HermesHome(self.root, "main")
        return HermesHome(self.root / "profiles" / profile, profile)

    def list_profiles(self) -> list[str]:
        names = ["main"]
        pdir = self.root / "profiles"
        if pdir.is_dir():
            names += sorted(p.name for p in pdir.iterdir() if p.is_dir())
        return names