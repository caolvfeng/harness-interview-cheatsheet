"""tests/test_cron.py —— 调度表达式、JSON 任务存储、调度器触发与技能注入。"""
from __future__ import annotations

import json
import unittest
from pathlib import Path
from tempfile import mkdtemp

from mini_hermes.cron import (
    CronJob, CronScheduler, CronStore, inject_skills_prompt, next_run,
)
from tests._helpers import FakeAgent


class TestNextRun(unittest.TestCase):
    def test_every_relative(self):
        self.assertEqual(next_run("every:30s", 1000.0), 1030.0)
        self.assertEqual(next_run("every:5m", 1000.0), 1300.0)
        self.assertEqual(next_run("every:2h", 1000.0), 8200.0)

    def test_invalid_expression(self):
        with self.assertRaises(ValueError):
            next_run("not a schedule", 1000.0)

    def test_cron_field_match(self):
        # 每分钟匹配一次；返回的时间戳必须晚于 after，且落在整分钟
        after = 1_700_000_000.0
        ts = next_run("* * * * *", after)
        self.assertGreater(ts, after)
        self.assertEqual(ts - int(ts), 0)

    def test_cron_fixed_hour(self):
        # 12:00 触发；断言返回时刻的小时/分钟符合表达式
        after = 1_700_000_000.0
        ts = next_run("0 12 * * *", after)
        from datetime import datetime, timezone
        dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        self.assertEqual((dt.hour, dt.minute), (12, 0))


class TestCronJob(unittest.TestCase):
    def test_roundtrip(self):
        job = CronJob(id="j1", name="周报", schedule="every:1h", prompt="汇总成本",
                      skills=["report"], deliver="local", enabled=False)
        data = job.to_dict()
        restored = CronJob.from_dict(data)
        self.assertEqual(restored.name, "周报")
        self.assertEqual(restored.skills, ["report"])
        self.assertFalse(restored.enabled)

    def test_from_dict_ignores_unknown_fields(self):
        job = CronJob.from_dict({"id": "x", "name": "n", "schedule": "every:1m", "prompt": "p",
                                 "unknown_field": 123})
        self.assertEqual(job.id, "x")
        self.assertFalse(hasattr(job, "unknown_field"))


class TestCronStore(unittest.TestCase):
    def setUp(self):
        self.path = Path(mkdtemp()) / "cron" / "jobs.json"

    def test_add_get_and_persist(self):
        store = CronStore(self.path)
        job = store.add(name="日报", schedule="every:1h", prompt="写日报", skills=["s"])
        self.assertEqual(store.get(job.id), job)
        # 重新加载后任务仍在
        reloaded = CronStore(self.path)
        self.assertEqual(len(reloaded.jobs), 1)
        self.assertEqual(reloaded.get(job.id).name, "日报")

    def test_save_writes_valid_json(self):
        store = CronStore(self.path)
        store.add(name="n", schedule="every:1m", prompt="p")
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(raw["version"], 1)
        self.assertEqual(len(raw["jobs"]), 1)


class TestScheduler(unittest.TestCase):
    def _store(self):
        return CronStore(Path(mkdtemp()) / "jobs.json")

    def test_add_job_sets_next_run(self):
        store = self._store()
        scheduler = CronScheduler(store, make_agent=lambda job: FakeAgent())
        job = scheduler.add_job(name="j", schedule="every:30s", prompt="p")
        self.assertIsNotNone(job.next_run)

    def test_tick_fires_due_jobs(self):
        store = self._store()
        now = [1_700_000_000.0]
        scheduler = CronScheduler(store, make_agent=lambda job: FakeAgent(reply="答复"), now=lambda: now[0])
        job = scheduler.add_job(name="j", schedule="every:30s", prompt="写周报")
        # 未到点
        self.assertEqual(scheduler.tick(), [])
        # 推进到过期
        now[0] = job.next_run + 1
        fired = scheduler.tick()
        self.assertEqual(len(fired), 1)
        self.assertEqual(fired[0].status, "ok")
        self.assertEqual(fired[0].delivered_to, "local")
        self.assertEqual(fired[0].history_len, 1)
        self.assertEqual(job.run_count, 1)
        self.assertGreater(job.next_run, now[0])

    def test_non_local_delivery(self):
        store = self._store()
        deliveries = []
        scheduler = CronScheduler(store, make_agent=lambda job: FakeAgent(),
                                  deliver=lambda target, text: deliveries.append((target, text)))
        job = scheduler.add_job(name="j", schedule="every:1m", prompt="p", deliver="telegram:chat1")
        scheduler.fire(job)
        self.assertEqual(deliveries, [("telegram:chat1", "cron 答复")])
        self.assertEqual(scheduler.deliveries[-1]["target"], "telegram:chat1")

    def test_fire_captures_agent_error(self):
        store = self._store()
        scheduler = CronScheduler(store, make_agent=lambda job: FakeAgent(fail=RuntimeError("崩了")))
        job = scheduler.add_job(name="j", schedule="every:1m", prompt="p")
        fire = scheduler.fire(job)
        self.assertEqual(fire.status, "error")
        self.assertIn("RuntimeError", fire.output)
        self.assertEqual(job.last_status, "error")

    def test_disabled_job_not_fired(self):
        store = self._store()
        scheduler = CronScheduler(store, make_agent=lambda job: FakeAgent())
        job = scheduler.add_job(name="j", schedule="every:1m", prompt="p")
        job.enabled = False
        store.save()
        self.assertEqual(scheduler.tick(), [])


class TestInjectSkills(unittest.TestCase):
    def test_empty_returns_prompt(self):
        self.assertEqual(inject_skills_prompt([], "做任务"), "做任务")

    def test_wraps_skill_bodies(self):
        out = inject_skills_prompt([("report", "正文 A"), ("csv", "正文 B")], "分析数据")
        self.assertIn('<skill name="report">', out)
        self.assertIn("正文 A", out)
        self.assertIn("分析数据", out)
        self.assertTrue(out.index("report") < out.index("分析数据"))


if __name__ == "__main__":
    unittest.main()
