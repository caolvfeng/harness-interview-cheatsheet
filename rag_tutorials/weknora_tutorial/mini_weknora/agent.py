"""Agent 层：工具注册、ReAct 编排、审批闸门、沙箱、MCP、技能、长期记忆。

真实源码锚点
------------
- ReAct 循环：``internal/agent/act.go``（Thought/Action/Observation，并行工具调用、
  截断回答后拒绝带参工具）；Agent 配置见 ``internal/types/custom_agent.go``。
- 审批 / 人审：``internal/types/ask_user.go``、agent grant 见 ``internal/types/agent_grant.go``。
- 沙箱后端：``internal/localsandbox/`` 与租户沙箱配置（Docker/E2B/Cube）。
- MCP：``internal/mcp/``、``internal/mcpserver/``；技能：``internal/types/tenant_skill.go``。
- 长期记忆：``internal/types/audit_log.go`` 中的 memory 审计动作 + 记忆仓储。

mini 简化点
-----------
- 不接真实 LLM 决策：``ScriptedBrain`` 按关键词产出确定性 Thought/Action。
- 沙箱只在 local 后端真实执行白名单命令；docker/e2b/cube 为声明式占位。
- MCP 客户端/服务端是内存注册表，不走真实 JSON-RPC over stdio/http。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence

from .errors import NotFoundError, PermissionDeniedError, ValidationError
from .security import check_command

SANDBOX_BACKENDS: tuple[str, ...] = ("local", "docker", "e2b", "cube")
SKILL_SOURCES: tuple[str, ...] = ("zip", "git", "clawhub")


# ---------------------------------------------------------------------------
# 工具
# ---------------------------------------------------------------------------


@dataclass
class Tool:
    """可被 Agent 调用的工具声明。"""

    name: str
    description: str
    parameters_schema: Dict[str, Any] = field(default_factory=dict)
    handler: Optional[Callable[..., Any]] = None
    requires_approval: bool = False


class ToolRegistry:
    """工具注册表：schema 校验后再调用 handler。"""

    def __init__(self) -> None:
        self._tools: Dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValidationError(f"tool {tool.name} already registered")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool:
        tool = self._tools.get(name)
        if tool is None:
            raise NotFoundError(f"tool {name} not found")
        return tool

    def list_specs(self) -> List[Dict[str, Any]]:
        return [
            {"name": t.name, "description": t.description, "parameters_schema": t.parameters_schema}
            for t in self._tools.values()
        ]

    def call(self, name: str, args: Dict[str, Any]) -> Any:
        tool = self.get(name)
        self._validate(tool, args)
        if tool.handler is None:
            raise ValidationError(f"tool {name} has no handler")
        return tool.handler(**args)

    @staticmethod
    def _validate(tool: Tool, args: Dict[str, Any]) -> None:
        schema = tool.parameters_schema or {}
        required = schema.get("required", [])
        for key in required:
            if key not in args:
                raise ValidationError(f"tool {tool.name} missing required argument: {key}")
        props = schema.get("properties", {})
        for key, value in args.items():
            spec = props.get(key)
            if spec is None:
                continue
            if spec.get("type") == "string" and not isinstance(value, str):
                raise ValidationError(f"argument {key} of tool {tool.name} must be string")
            if spec.get("type") == "number" and not isinstance(value, (int, float)):
                raise ValidationError(f"argument {key} of tool {tool.name} must be number")


# ---------------------------------------------------------------------------
# 决策与编排
# ---------------------------------------------------------------------------


@dataclass
class ToolCall:
    action: str
    args: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentStep:
    thought: str
    action: Optional[str] = None
    args: Dict[str, Any] = field(default_factory=dict)
    observation: str = ""


@dataclass
class AgentRun:
    """一次 Agent 运行的结果。

    ``status`` 取值：
    - ``completed``：brain 给出 final 收口；
    - ``max_steps``：达到 ``max_steps`` 仍未收口；
    - ``no_new_evidence``：开启 ``stop_on_no_new_evidence`` 后连续两轮观察无新证据，提前收口；
    - ``pending_approval``：需要审批的工具挂起，等待人审；
    - ``failed``：预留（工具连续失败等终止态）。
    """

    answer: str = ""
    steps: List[AgentStep] = field(default_factory=list)
    used_tools: List[str] = field(default_factory=list)
    status: str = "completed"
    pending_tool: Optional[str] = None


class ScriptedBrain:
    """确定性决策器。

    兼容默认行为：不传 ``plan`` / ``repeat_last`` / ``reject_tool`` 时，按关键词
    映射工具，拿到观察后即收口（单步），与既有快照一致。

    可脚本化多步能力：
    - ``plan``：action 名序列，逐轮消费一个；耗尽后收口。
    - ``repeat_last``：plan 耗尽后把最后一个 action 再重复 N 次，用于演示
      「连续无新证据 → stop_on_no_new_evidence 提前收口」。
    - ``reject_tool``：首轮先调用该工具名（通常未注册 / 被拒），观察里给出错误后继续，
      演示「工具失败不中断循环」分支。
    - ``rules``：可选 ``(关键词, action 名)`` 列表，补充默认关键词映射。
    """

    def __init__(
        self,
        rules: Optional[List[tuple[str, str]]] = None,
        plan: Optional[List[str]] = None,
        repeat_last: int = 0,
        reject_tool: Optional[str] = None,
    ) -> None:
        self.rules = list(rules or [])
        self._plan = list(plan or [])
        self.repeat_last = repeat_last
        self.reject_tool = reject_tool
        self._round = 0
        self._last_action: Optional[str] = None

    @staticmethod
    def _call(action_name: str, question: str) -> ToolCall:
        if action_name == "run_command":
            return ToolCall(action_name, {"cmd": question})
        return ToolCall(action_name, {"query": question})

    def decide(self, question: str, observations: List[str]) -> Dict[str, Any]:
        self._round += 1

        # 首轮先打一个不存在 / 被拒的工具，演示失败观察分支。
        if self.reject_tool and self._round == 1:
            self._last_action = self.reject_tool
            return {
                "thought": f"尝试调用 {self.reject_tool}（演示不存在 / 被拒工具分支）。",
                "action": ToolCall(self.reject_tool, {"query": question}),
            }

        # 脚本化计划：逐轮消费 action。
        if self._plan:
            action_name = self._plan.pop(0)
            self._last_action = action_name
            return {
                "thought": f"按计划第 {self._round} 步调用 {action_name}。",
                "action": self._call(action_name, question),
            }

        # 计划耗尽后重复最后动作 N 次，用于触发无新证据收口。
        if self.repeat_last > 0 and self._last_action:
            self.repeat_last -= 1
            return {
                "thought": f"重复上一动作 {self._last_action}（演示无新证据收口）。",
                "action": self._call(self._last_action, question),
            }

        # 默认关键词分支（向后兼容）：已有观察即收口。
        if observations:
            return {"thought": "已有足够证据，收口回答。", "final": observations[-1]}

        q = question.lower()
        for keyword, action in self.rules:
            if keyword in q:
                self._last_action = action
                return {"thought": f"命中规则 {keyword}，调用 {action}。", "action": self._call(action, question)}
        if any(k in q for k in ("知识库", "检索", "查询文档", "kb_search")):
            return {"thought": "需要在知识库中检索证据。", "action": ToolCall("kb_search", {"query": question})}
        if any(k in q for k in ("网页", "联网搜索", "web_search")):
            return {"thought": "知识库不足，需要联网搜索。", "action": ToolCall("web_search", {"query": question})}
        if any(k in q for k in ("执行命令", "运行命令", "sandbox")):
            return {"thought": "在沙箱中执行受限命令。", "action": ToolCall("run_command", {"cmd": question})}
        return {"thought": "没有可用工具，直接给出兜底回答。", "final": "未取得可回答问题的证据。"}


class ApprovalGate:
    """人审闸门：需要审批的工具先挂起，审批后继续，未批则拒绝。"""

    def __init__(self) -> None:
        self._pending: Dict[str, Dict[str, Any]] = {}
        self._decisions: Dict[str, str] = {}

    def request(self, tool_name: str, args: Dict[str, Any]) -> str:
        approval_id = f"approval-{len(self._pending) + 1}"
        self._pending[approval_id] = {"tool": tool_name, "args": args}
        self._decisions[approval_id] = "pending"
        return approval_id

    def approve(self, approval_id: str) -> None:
        self._require_pending(approval_id)
        self._decisions[approval_id] = "approved"

    def reject(self, approval_id: str) -> None:
        self._require_pending(approval_id)
        self._decisions[approval_id] = "rejected"

    def state(self, approval_id: str) -> str:
        return self._decisions.get(approval_id, "unknown")

    def _require_pending(self, approval_id: str) -> None:
        if approval_id not in self._pending:
            raise NotFoundError(f"approval {approval_id} not found")


class ReActAgent:
    """ReAct 编排：brain 决策 → 闸门审批 → 工具调用 → 观察，循环到收口或步数上限。

    终止状态见 :class:`AgentRun.status`；``stop_on_no_new_evidence`` 开启时，
    新一轮观察与上一轮完全相同即判定无新证据，以 ``no_new_evidence`` 提前收口。
    """

    def __init__(
        self,
        registry: ToolRegistry,
        brain: Optional[ScriptedBrain] = None,
        max_steps: int = 8,
        stop_on_no_new_evidence: bool = True,
        approval_gate: Optional[ApprovalGate] = None,
    ) -> None:
        self.registry = registry
        self.brain = brain or ScriptedBrain()
        self.max_steps = max_steps
        self.stop_on_no_new_evidence = stop_on_no_new_evidence
        self.gate = approval_gate or ApprovalGate()

    def run(self, question: str) -> AgentRun:
        run = AgentRun()
        observations: List[str] = []
        prev_observation: Optional[str] = None
        for _ in range(self.max_steps):
            decision = self.brain.decide(question, observations)
            if "final" in decision:
                run.answer = str(decision["final"])
                run.steps.append(AgentStep(thought=decision["thought"]))
                break
            call: ToolCall = decision["action"]
            step = AgentStep(thought=decision["thought"], action=call.action, args=call.args)
            try:
                tool = self.registry.get(call.action)
                approval_id: Optional[str] = None
                if tool.requires_approval:
                    approval_id = self.gate.request(call.action, call.args)
                    if self.gate.state(approval_id) != "approved":
                        run.pending_tool = call.action
                        run.status = "pending_approval"
                        step.observation = f"pending approval {approval_id}"
                        run.steps.append(step)
                        return run
                observation = str(self.registry.call(call.action, call.args))
            except Exception as exc:  # noqa: BLE001 - 失败进观察，继续循环
                observation = f"tool failed: {exc}"
            step.observation = observation
            observations.append(observation)
            run.steps.append(step)
            if call.action not in run.used_tools:
                run.used_tools.append(call.action)

            # 无新证据：连续两轮观察相同，提前收口。
            if self.stop_on_no_new_evidence and observation == prev_observation:
                run.status = "no_new_evidence"
                run.answer = observation
                break
            prev_observation = observation
        else:
            run.status = "max_steps"
        return run


# ---------------------------------------------------------------------------
# 沙箱
# ---------------------------------------------------------------------------


class Sandbox:
    """命令执行沙箱（教学占位）。

    local 后端只做命令白名单校验与策略判定：**不 spawn 子进程、不实际计时**，
    命令在内存里按白名单返回确定性 stub 输出；其余后端（docker/e2b/cube）同为
    声明式占位。``timeout`` / ``network`` 字段仅为契约保留，不做真实超时中断
    或网络隔离。
    """

    def __init__(
        self,
        backend: str = "local",
        allowlist: Sequence[str] = ("ls", "cat", "echo"),
        timeout: float = 5.0,
        network: str = "deny",
    ) -> None:
        if backend not in SANDBOX_BACKENDS:
            raise ValidationError(f"unknown sandbox backend: {backend}")
        self.backend = backend
        self.allowlist = list(allowlist)
        self.timeout = timeout
        if network != "deny":
            raise ValidationError("mini sandbox only allows network=deny")

    def run(self, cmd: str) -> str:
        check_command(cmd, self.allowlist)
        if self.backend != "local":
            return f"[{self.backend} sandbox] command accepted: {cmd}"
        head = cmd.strip().split()[0]
        if head == "echo":
            return cmd.strip()[len("echo"):].strip()
        if head == "ls":
            return "."
        if head == "cat":
            return "[sandbox] cat output stub"
        return "[sandbox] ok"


# ---------------------------------------------------------------------------
# MCP
# ---------------------------------------------------------------------------


class MCPServer:
    """内存 MCP 服务端：登记可暴露给 Agent 的工具。"""

    def __init__(self, name: str) -> None:
        self.name = name
        self._tools: Dict[str, Tool] = {}

    def register_tool(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def list_tools(self) -> List[Dict[str, Any]]:
        return [{"name": t.name, "description": t.description} for t in self._tools.values()]

    def call(self, name: str, args: Dict[str, Any]) -> Any:
        tool = self._tools.get(name)
        if tool is None:
            raise NotFoundError(f"mcp tool {name} not found")
        return tool.handler(**args) if tool.handler else None


class MCPClient:
    """MCP 客户端：对接一个 :class:`MCPServer`，接口对齐真实 MCP list_tools/call。"""

    def __init__(self, server: MCPServer) -> None:
        self.server = server

    def list_tools(self) -> List[Dict[str, Any]]:
        return self.server.list_tools()

    def call(self, name: str, args: Dict[str, Any]) -> Any:
        return self.server.call(name, args)


# ---------------------------------------------------------------------------
# 技能目录
# ---------------------------------------------------------------------------


class SkillCatalog:
    """技能安装目录：来源限定 zip/git/clawhub，记录技能名与来源。"""

    def __init__(self) -> None:
        self._skills: Dict[str, Dict[str, str]] = {}

    def install(self, source: str, name: str) -> str:
        if source not in SKILL_SOURCES:
            raise ValidationError(f"unsupported skill source: {source}")
        self._skills[name] = {"source": source}
        return name

    def list(self) -> List[Dict[str, str]]:
        return [{"name": name, **meta} for name, meta in self._skills.items()]


# ---------------------------------------------------------------------------
# 长期记忆
# ---------------------------------------------------------------------------


class MemoryStore:
    """内存记忆表（pending/approved/rejected）。"""

    def __init__(self) -> None:
        self._items: List[Dict[str, Any]] = []
        self._seq = 0

    def add(self, tenant_id: str, subject: str, content: str) -> Dict[str, Any]:
        self._seq += 1
        item = {"id": f"mem-{self._seq}", "tenant_id": tenant_id, "subject": subject, "content": content, "status": "pending"}
        self._items.append(item)
        return item

    def all(self) -> List[Dict[str, Any]]:
        return list(self._items)

    def by_status(self, status: str) -> List[Dict[str, Any]]:
        return [m for m in self._items if m["status"] == status]


class MemoryService:
    """记忆写入 → 审批 → 召回；approved 后才进入可召回集合。"""

    def __init__(self, store: Optional[MemoryStore] = None) -> None:
        self.store = store or MemoryStore()

    def propose(self, tenant_id: str, subject: str, content: str) -> Dict[str, Any]:
        return self.store.add(tenant_id, subject, content)

    def approve(self, memory_id: str) -> None:
        self._set_status(memory_id, "approved")

    def reject(self, memory_id: str) -> None:
        self._set_status(memory_id, "rejected")

    def recall(self, tenant_id: str, keyword: str) -> List[Dict[str, Any]]:
        return [
            m for m in self.store.all()
            if m["tenant_id"] == tenant_id and m["status"] == "approved"
            and keyword in m["subject"] + m["content"]
        ]

    def _set_status(self, memory_id: str, status: str) -> None:
        for item in self.store.all():
            if item["id"] == memory_id:
                item["status"] = status
                return
        raise NotFoundError(f"memory {memory_id} not found")
