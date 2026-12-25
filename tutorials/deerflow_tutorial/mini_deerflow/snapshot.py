"""确定性快照：所有 demo 用同一入口写入 / 校验 snapshots/*.json。"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .graph import to_jsonable

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT_DIR = PROJECT_ROOT / "snapshots"


class SnapshotMismatch(AssertionError):
    pass


def snapshot_path(name: str) -> Path:
    return SNAPSHOT_DIR / f"{name}.json"


def snapshot(name: str, payload: Any, *, update: bool | None = None) -> Path:
    """与快照比对；缺失、update=True 或环境变量 DEERFLOW_UPDATE_SNAPSHOTS=1 时写入。"""
    path = snapshot_path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    document = {"schema": "deerflow-snapshot/v1", "demo": name, "payload": to_jsonable(payload)}
    rendered = json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if update is None:
        update = os.environ.get("DEERFLOW_UPDATE_SNAPSHOTS") == "1"
    if update or not path.exists():
        path.write_text(rendered, encoding="utf-8")
        return path
    expected = path.read_text(encoding="utf-8")
    if expected != rendered:
        try:
            exp_obj = json.loads(expected)
            cur_obj = json.loads(rendered)
            exp_payload = exp_obj.get("payload", exp_obj)
            cur_payload = cur_obj.get("payload", cur_obj)
            exp_text = json.dumps(exp_payload, ensure_ascii=False, indent=2, sort_keys=True)
            cur_text = json.dumps(cur_payload, ensure_ascii=False, indent=2, sort_keys=True)
            diff = "\n".join(
                line
                for line in (
                    f"- {line}" for line in exp_text.splitlines()
                )
                if line not in cur_text.splitlines()
            )
            diff += "\n" + "\n".join(
                f"+ {line}" for line in cur_text.splitlines() if line not in exp_text.splitlines()
            )
        except Exception:
            diff = "（无法解析 JSON 差异）"
        raise SnapshotMismatch(f"快照不一致：{path}\n{diff[:1200]}")
    return path


def load_snapshot(name: str) -> dict[str, Any]:
    return json.loads(snapshot_path(name).read_text(encoding="utf-8"))


def list_snapshots() -> list[str]:
    if not SNAPSHOT_DIR.exists():
        return []
    return sorted(p.stem for p in SNAPSHOT_DIR.glob("*.json"))