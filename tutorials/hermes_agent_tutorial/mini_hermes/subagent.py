"""mini_hermes.subagent —— delegate_task：隔离子代理、独立预算、task_id 贯穿与顺序回填。

真实源码：tools/delegate_task_tool.py、tools/delegate_tool_tasks.py、agent/subagents/、
agent/iteration_budget.py（子代理预算独立，父子相加可超过父上限）。
讲义第 23 章逐段讲。
"""
from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any


@dataclass
class DelegationResult:
    task_id: str
    task: str
    output: str
    status: str            # ok | budget_exhausted | error
    iterations: int
    budget: int
    session_id: str
    child_history_len: int
    inherited_messages: int = 0   # 恒为 0：子代理从不继承父对话历史

    def one_line(self) -> str:
        return f"{self.task_id} status={self.status} iters={self.iterations}/{self.budget} child_msgs={self.child_history_len}"


def delegate_task(parent: Any, task: str, *, max_iterations: int | None = None, label: str = "") -> DelegationResult:
    """起一个隔离子代理：只拿到任务文本，不拿父对话历史；预算独立。"""
    task_id = f"task_{uuid.uuid4().hex[:6]}"
    child = parent.spawn_child(task, max_iterations=max_iterations, label=label or task_id)
    try:
        child.chat(task)
        status = "budget_exhausted" if getattr(child, "budget_exhausted", False) else "ok"
        output = getattr(child, "final_text", "") or ""
    except Exception as exc:  # 子代理失败不拖垮父代理，错误作为一条工具结果回填
        status, output = "error", f"{type(exc).__name__}: {exc}"
    return DelegationResult(
        task_id=task_id, task=task, output=output, status=status,
        iterations=child.iteration_budget.used, budget=child.iteration_budget.max_total,
        session_id=child.session_id, child_history_len=len(child.messages),
    )


def delegate_tasks(parent: Any, tasks: list[str], *, max_iterations: int | None = None, parallel: bool = True,
                   max_workers: int = 4) -> list[DelegationResult]:
    """多个子任务并发执行，但结果严格按原调用顺序回填（第 7、23 章同一原则）。"""
    if not parallel or len(tasks) <= 1:
        return [delegate_task(parent, t, max_iterations=max_iterations) for t in tasks]
    with ThreadPoolExecutor(max_workers=min(max_workers, len(tasks))) as pool:
        futures = [pool.submit(delegate_task, parent, t, max_iterations=max_iterations) for t in tasks]
        return [f.result() for f in futures]