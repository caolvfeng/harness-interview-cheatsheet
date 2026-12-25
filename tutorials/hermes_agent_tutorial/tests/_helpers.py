"""tests/_helpers.py —— 测试共享路径引导与构造器。

只负责：把工程根目录塞进 sys.path、提供临时 HERMES_HOME 与脚本化 agent 构造器。
不修改 mini_hermes/、demos/、outputs/。
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

# 工程根目录（tests/ 的上一级），保证 `import mini_hermes` 可被解析
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# tests/ 自身目录也加入，便于 `from _helpers import ...`
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from mini_hermes import HermesConfig, HermesHome, ScriptedModel  # noqa: E402
from mini_hermes.loop import AIAgent  # noqa: E402


def mk_home(prefix: str = "hermes_test") -> HermesHome:
    """在系统临时目录里建一个全新的 HERMES_HOME（每用例独立，避免污染工程目录）。"""
    root = Path(tempfile.mkdtemp(prefix=prefix + "_")) / "home"
    return HermesHome(root).ensure()


def cleanup_home(home: HermesHome) -> None:
    if home.root.exists():
        shutil.rmtree(home.root, ignore_errors=True)


def make_scripted_model(script: list[dict[str, Any]], provider: str = "scripted",
                        api_mode: str | None = None) -> ScriptedModel:
    return ScriptedModel(provider, list(script), api_mode=api_mode)


def make_agent(home: HermesHome, replies: list[str] | None = None, *,
               registry: Any = None, config: HermesConfig | None = None,
               model: ScriptedModel | None = None, **agent_kwargs: Any) -> AIAgent:
    """用脚本化模型构造一个 AIAgent；replies 是纯文本答复序列，model 可传入自定义脚本。"""
    cfg = config or HermesConfig(max_turns=10)
    if model is None:
        script = [{"content": r} for r in (replies or ["默认答复"])]
        model = make_scripted_model(script)
    return AIAgent(model, home=home, config=cfg, registry=registry, **agent_kwargs)


class FakeAgent:
    """Cron / 子代理测试用的最小 agent 替身：记录 chat 入参，可注入异常。"""

    def __init__(self, reply: str = "cron 答复", *, fail: Exception | None = None,
                 history_len: int = 0, used: int = 1):
        self.session_id = "acp_fake"
        self.messages: list[dict[str, Any]] = []
        self.iteration_budget = type("B", (), {"used": used, "max_total": 10})()
        self.reply = reply
        self.fail = fail
        self.chat_calls: list[str] = []
        self.history_len = history_len

    def chat(self, prompt: str) -> str:
        self.chat_calls.append(prompt)
        if self.fail is not None:
            raise self.fail
        self.messages.append({"role": "assistant", "content": self.reply})
        return self.reply
