"""demo 公共入口：统一 sys.path、输出格式与快照落盘。"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mini_deerflow.snapshot import snapshot  # noqa: E402


def stage(title: str) -> None:
    print(f"\n=== {title} ===")


def finish(name: str, payload: Any) -> None:
    path = snapshot(name, payload)
    print(f"[snapshot] snapshots/{path.name}")
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))


def run_cli(main_fn) -> None:
    main_fn()