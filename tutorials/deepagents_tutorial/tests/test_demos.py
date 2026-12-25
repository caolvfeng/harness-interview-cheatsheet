from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXPECTED = ROOT / "outputs" / "expected"


def test_expected_snapshot_inventory():
    assert EXPECTED.exists()
    files = sorted(EXPECTED.glob("*.txt"))
    assert len(files) == 17
    stems = {path.stem for path in files}
    assert "demo_01_assembly_trace" in stems
    assert "demo_16_mcp_tools" in stems
    assert "capstone_long_task" in stems


def test_expected_snapshots_non_empty_and_normalized():
    for path in sorted(EXPECTED.glob("*.txt")):
        text = path.read_text(encoding="utf-8")
        assert text.strip(), f"{path.name} 为空"
        assert "session_" not in text or "session_<ID>" in text or "session_s" in text or "session-" in text


def test_all_demos_match_expected_snapshots():
    proc = subprocess.run(
        [sys.executable, str(ROOT / "demos" / "run_all.py"), "--check"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=600,
    )
    assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr
    assert proc.stdout.count("[PASS]") == 17


def test_key_snapshot_markers():
    assert "无 write_todos" in (EXPECTED / "demo_08_planning_todo.txt").read_text(encoding="utf-8") or "write_todos" in (EXPECTED / "demo_08_planning_todo.txt").read_text(encoding="utf-8")
    assert "是否中断： True" in (EXPECTED / "demo_15_hitl_resume.txt").read_text(encoding="utf-8")
    assert "permission denied" in (EXPECTED / "demo_05_permissions.txt").read_text(encoding="utf-8").lower()
    assert "mcp__mock__weather_lookup" in (EXPECTED / "demo_16_mcp_tools.txt").read_text(encoding="utf-8")
    assert "needs_revision" in (EXPECTED / "demo_11_rubric_revision.txt").read_text(encoding="utf-8")