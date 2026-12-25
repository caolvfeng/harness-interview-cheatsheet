"""mini_hermes.cron —— Cron 一等公民：JSON 任务、全新无历史 AIAgent、技能注入与投递。

真实源码：cron/jobs.py、cron/scheduler.py、cron/job_definition.py、cron/occurrences.py、
gateway/cron_fire.py。讲义第 24、25 章逐段讲。
"""
from __future__ import annotations

import json
import re
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

FIELD_RANGES = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 6))  # min hour dom month dow(0=周日)


def _parse_field(expr: str, low: int, high: int) -> set[int]:
    vals: set[int] = set()
    for part in expr.split(","):
        part = part.strip()
        step = 1
        if "/" in part:
            part, step_s = part.split("/", 1)
            step = max(1, int(step_s))
        if part == "*":
            lo, hi = low, high
        elif "-" in part:
            a, b = part.split("-", 1)
            lo, hi = int(a), int(b)
        else:
            lo = hi = int(part)
        vals.update(range(max(low, lo), min(high, hi) + 1, step))
    return vals


_REL = re.compile(r"^every:(\d+)([smh])$")


def next_run(schedule: str, after: float) -> float:
    """支持 `every:30s|5m|2h` 与标准 5 段 cron（分 时 日 月 周）。"""
    m = _REL.match(schedule.strip())
    if m:
        mult = {"s": 1, "m": 60, "h": 3600}[m.group(2)]
        return after + int(m.group(1)) * mult
    fields = schedule.split()
    if len(fields) != 5:
        raise ValueError(f"无法解析的调度表达式: {schedule!r}")
    sets = [_parse_field(f, lo, hi) for f, (lo, hi) in zip(fields, FIELD_RANGES)]
    base = datetime.fromtimestamp(after, tz=timezone.utc).replace(second=0, microsecond=0) + timedelta(minutes=1)
    limit = base + timedelta(days=366)
    cur = base
    while cur < limit:
        if (cur.minute in sets[0] and cur.hour in sets[1] and cur.day in sets[2]
                and cur.month in sets[3] and (cur.weekday() + 1) % 7 in sets[4]):
            return cur.timestamp()
        cur += timedelta(minutes=1)
    raise ValueError(f"调度表达式一年内无解: {schedule!r}")


@dataclass
class CronJob:
    id: str
    name: str
    schedule: str
    prompt: str
    skills: list[str] = field(default_factory=list)
    deliver: str = "local"            # local | "platform:chat_id"
    enabled: bool = True
    next_run: float | None = None
    last_run: float | None = None
    last_status: str = ""
    run_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CronJob":
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in data.items() if k in known})


class CronStore:
    """jobs.json：任务定义是声明式的（调度、prompt、技能、投递目标），方便跨重启与人工编辑。"""

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.jobs: list[CronJob] = []
        if self.path.is_file():
            self.load()

    def load(self) -> "CronStore":
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.jobs = [CronJob.from_dict(j) for j in data.get("jobs", [])]
        return self

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"version": 1, "jobs": [j.to_dict() for j in self.jobs]}
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def add(self, **kwargs: Any) -> CronJob:
        job = CronJob(id=kwargs.pop("id", None) or f"job_{uuid.uuid4().hex[:6]}", **kwargs)
        self.jobs.append(job)
        self.save()
        return job

    def get(self, job_id: str) -> CronJob | None:
        return next((j for j in self.jobs if j.id == job_id), None)


@dataclass
class CronFire:
    job_id: str
    name: str
    fired_at: float
    session_id: str
    status: str
    output: str
    delivered_to: str
    history_len: int
    iterations: int
    next_run: float | None

    def one_line(self) -> str:
        return (f"{self.name}@{self.fired_at:.0f} status={self.status} fresh_session={self.session_id} "
                f"history={self.history_len} iters={self.iterations} deliver={self.delivered_to} next={self.next_run:.0f}")


class CronScheduler:
    """每次触发都新建一个**无历史** AIAgent；技能按名字注入；结果投递到 job.deliver。"""

    def __init__(self, store: CronStore, *, make_agent: Callable[..., Any], deliver: Callable[[str, str], None] | None = None,
                 now: Callable[[], float] = time.time):
        self.store = store
        self.make_agent = make_agent
        self.deliver_fn = deliver
        self.now = now
        self.fires: list[CronFire] = []
        self.deliveries: list[dict[str, str]] = []

    def add_job(self, *, name: str, schedule: str, prompt: str, skills: list[str] | None = None, deliver: str = "local") -> CronJob:
        job = self.store.add(name=name, schedule=schedule, prompt=prompt, skills=list(skills or []), deliver=deliver)
        job.next_run = next_run(schedule, self.now())
        self.store.save()
        return job

    def tick(self) -> list[CronFire]:
        now = self.now()
        fired: list[CronFire] = []
        for job in self.store.jobs:
            if job.enabled and job.next_run is not None and job.next_run <= now:
                fired.append(self.fire(job, now))
        return fired

    def fire(self, job: CronJob, now: float | None = None) -> CronFire:
        now = self.now() if now is None else now
        agent = self.make_agent(job=job)          # 全新 AIAgent：new instance, new session, 无历史
        status = "ok"
        try:
            output = agent.chat(job.prompt)
        except Exception as exc:
            output, status = f"{type(exc).__name__}: {exc}", "error"
        target = job.deliver
        if self.deliver_fn is not None and target != "local":
            self.deliver_fn(target, output)
        self.deliveries.append({"target": target, "text": output})
        job.last_run = now
        job.last_status = status
        job.run_count += 1
        job.next_run = next_run(job.schedule, now)
        self.store.save()
        fire = CronFire(job_id=job.id, name=job.name, fired_at=now, session_id=agent.session_id, status=status,
                        output=output, delivered_to=target, history_len=len(agent.messages),
                        iterations=agent.iteration_budget.used, next_run=job.next_run)
        self.fires.append(fire)
        return fire


def inject_skills_prompt(skill_bodies: list[tuple[str, str]], prompt: str) -> str:
    """把技能正文包成只读参考块塞在任务 prompt 前（cron 的技能注入，不是缓存前缀）。"""
    if not skill_bodies:
        return prompt
    blocks = [f'<skill name="{name}">\n{body}\n</skill>' for name, body in skill_bodies]
    return "\n\n".join(blocks) + "\n\n---\n\n" + prompt