"""工作区变更账本、结构化对比与快照验收（demos 未就绪时自动跳过）。"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_deerflow.compare import compare_harnesses  # noqa: E402
from mini_deerflow.sandbox import VirtualSandbox  # noqa: E402
from mini_deerflow.workspace import WorkspaceChangeRecorder  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DEMO_DIR = ROOT / "demos"
SNAPSHOT_DIR = ROOT / "snapshots"


def _demo_files() -> list[Path]:
    if not DEMO_DIR.exists():
        return []
    return sorted(DEMO_DIR.glob("prelude_*.py")) + sorted(DEMO_DIR.glob("demo_*.py"))


class TestWorkspaceChangeRecorder(unittest.TestCase):
    def test_added_modified_deleted_and_artifacts(self):
        sb = VirtualSandbox("t1")
        sb.write_file("a.txt", "v1")
        sb.write_file("c.txt", "keep")
        sb.write_file("/mnt/user-data/outputs/b.md", "artifact body")

        recorder = WorkspaceChangeRecorder()
        recorder.begin("t1", sb)
        sb.write_file("a.txt", "v2")
        sb.delete("c.txt")
        sb.write_file("new.txt", "brand-new")
        ledger = recorder.finish(sb)

        kinds = {Path(c.path).name: c.kind for c in ledger.changes}
        self.assertEqual(kinds["a.txt"], "modified")
        self.assertEqual(kinds["c.txt"], "deleted")
        self.assertEqual(kinds["new.txt"], "added")
        self.assertIn("/mnt/user-data/outputs/b.md", ledger.artifacts)

        by_name = {Path(c.path).name: c for c in ledger.changes}
        self.assertIn("+", by_name["new.txt"].diff_preview)
        self.assertIn("-", by_name["a.txt"].diff_preview)
        self.assertIn("+", by_name["a.txt"].diff_preview)

    def test_fingerprint_stable_on_noop_changes(self):
        sb = VirtualSandbox("t1")
        sb.write_file("a.txt", "x")
        recorder1 = WorkspaceChangeRecorder()
        recorder1.begin("t1", sb)
        ledger1 = recorder1.finish(sb)

        recorder2 = WorkspaceChangeRecorder()
        recorder2.begin("t1", sb)
        ledger2 = recorder2.finish(sb)
        self.assertEqual(ledger1.fingerprint, ledger2.fingerprint)
        self.assertEqual(ledger1.changes, [])

        recorder3 = WorkspaceChangeRecorder()
        recorder3.begin("t1", sb)
        sb.write_file("b.txt", "y")
        ledger3 = recorder3.finish(sb)
        self.assertNotEqual(ledger1.fingerprint, ledger3.fingerprint)

    def test_ledger_summary_counts(self):
        sb = VirtualSandbox("t1")
        recorder = WorkspaceChangeRecorder()
        recorder.begin("t1", sb)
        sb.write_file("x.txt", "x")
        ledger = recorder.finish(sb)
        payload = ledger.to_dict()
        self.assertEqual(payload["summary"]["by_kind"]["added"], 1)
        self.assertTrue(payload["fingerprint"])

    def test_artifacts_collected_only_from_outputs_root(self):
        sb = VirtualSandbox("t1")
        recorder = WorkspaceChangeRecorder()
        recorder.begin("t1", sb)
        sb.write_file("/mnt/user-data/workspace/draft.md", "draft")
        sb.write_file("/mnt/user-data/outputs/report.md", "final")
        ledger = recorder.finish(sb)
        self.assertEqual(ledger.artifacts, ["/mnt/user-data/outputs/report.md"])


class TestCompareHarnesses(unittest.TestCase):
    def test_rows_and_baselines_present(self):
        result = compare_harnesses()
        self.assertGreaterEqual(len(result["rows"]), 8)
        self.assertIn("deerflow_baseline", result)
        self.assertIn("deepagents_baseline", result)
        self.assertTrue(result["choose_deerflow_when"])
        self.assertTrue(result["choose_deepagents_when"])
        dimensions = [r["dimension"] for r in result["rows"]]
        self.assertIn("定位", dimensions)


@unittest.skipUnless(len(_demo_files()) == 32, "demos 尚未写满 32 个，跳过快照验收")
class TestSnapshotAcceptance(unittest.TestCase):
    def test_snapshot_count_schema_and_payload(self):
        snapshots = sorted(p for p in SNAPSHOT_DIR.glob("*.json") if p.name != "INDEX.json")
        self.assertEqual(len(snapshots), 32)
        for path in snapshots:
            doc = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(doc["schema"], "deerflow-snapshot/v1")
            self.assertIn("payload", doc)
            self.assertTrue(doc["payload"] is not None)


if __name__ == "__main__":
    unittest.main()
