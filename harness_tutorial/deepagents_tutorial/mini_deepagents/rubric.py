"""Rubric 自评与修订中间件。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .middleware import AgentState, Middleware
from .types import HumanMessage, Message


@dataclass
class GraderVerdict:
    verdict: str  # satisfied | needs_revision | failed
    feedback: str = ""
    criteria: list[dict[str, Any]] = field(default_factory=list)


class RubricMiddleware(Middleware):
    """Agent 即将结束时调用 grader；needs_revision 时注入反馈并继续循环。"""

    name = "RubricMiddleware"

    def __init__(
        self,
        rubric: str,
        grader: Callable[[str, list[Message]], GraderVerdict],
        max_iterations: int = 2,
    ) -> None:
        self.rubric = rubric
        self.grader = grader
        self.max_iterations = max_iterations
        self.evaluations: list[dict[str, Any]] = []

    def after_agent(self, state: AgentState, final_message: Message) -> None:
        iteration = int(state.extra.get("rubric_iteration", 0))
        if iteration >= self.max_iterations:
            state.extra["rubric_result"] = "max_iterations_reached"
            state.continue_loop = False
            return
        verdict = self.grader(self.rubric, state.messages)
        iteration += 1
        state.extra["rubric_iteration"] = iteration
        state.extra.setdefault("rubric_history", []).append(
            {"iteration": iteration, "verdict": verdict.verdict, "feedback": verdict.feedback}
        )
        state.trace.append({"event": "rubric_grade", "iteration": iteration, "verdict": verdict.verdict})
        if verdict.verdict == "needs_revision":
            state.extra["rubric_result"] = "needs_revision"
            state.messages.append(
                HumanMessage(content=f"[Rubric feedback] {verdict.feedback}\n请根据以上反馈修订并重新给出最终答复。")
            )
            state.continue_loop = True
        elif verdict.verdict == "satisfied":
            state.extra["rubric_result"] = "satisfied"
            state.continue_loop = False
        else:
            state.extra["rubric_result"] = "failed"
            state.continue_loop = False