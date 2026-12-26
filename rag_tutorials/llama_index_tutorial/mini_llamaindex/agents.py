"""agents.py —— RAG 组成 11（代理 Agents）。

对应真实源码（llama-index-core 0.14.27）：
- llama_index/core/agent/react/output_parser.py        —— ReActOutputParser
- llama_index/core/agent/react/agent.py               —— ReActAgent（文本循环版）
- llama_index/core/agent/workflow/react_agent.py      —— ReActAgent（Workflow 版）
- llama_index/core/agent/workflow/function_agent.py   —— FunctionAgent
- llama_index/core/agent/workflow/multi_agent_workflow.py —— AgentWorkflow
- llama_index/core/llms/function_calling.py           —— FunctionCallingLLM 抽象（plan 契约）

mini 版简化：
- 真实 ReActAgent 是 Workflow 节点图，带工具错误重试、格式化器与多轮上下文；mini 版是
  同步文本循环：LLM 输出 → 解析 Action/Answer → 调工具 → 回填 Observation；
- 真实 FunctionAgent 要求 LLM 实现 FunctionCallingLLM 协议（结构化 tool_calls）；
  mini 版把协议抽象为 ``llm.plan(messages, tool_names) -> ("tool", name, args) | ("answer", text)``；
- 真实 AgentWorkflow 走 AgentContext 共享状态与 handoff 工具注册表；mini 版用
  ``transfer_to_<agent_name>`` 约定识别交接，状态挂在 ``self.state``。
"""
from __future__ import annotations

import json
import re
from typing import Any, Callable, Optional

from .llms import ChatMessage, ScriptedLLM
from .prompts import REACT_SYSTEM_TEMPLATE
from .tools import BaseTool


# ───────────────────────────── ReAct 解析 ─────────────────────────────


_ACTION_RE = re.compile(r"Action:\s*(.+?)(?:\n|$)")
_ACTION_INPUT_RE = re.compile(r"Action Input:\s*(.+?)(?:\n|$)")
_ANSWER_RE = re.compile(r"Answer:\s*(.+?)(?:\n|$)")


class ReActOutputParser:
    """解析 ReAct 协议输出（Thought / Action / Action Input / Answer）。

    真实对应：``agent/react/output_parser.py`` 的 OutputParser。
    """

    def parse(self, text: str, tool_names: list[str]) -> tuple[str, Any]:
        """返回 ``("tool", (tool_name, action_input_dict))`` 或 ``("response", text)``。"""
        action_match = _ACTION_RE.search(text)
        if action_match is not None:
            tool_name = action_match.group(1).strip()
            input_match = _ACTION_INPUT_RE.search(text)
            if input_match is not None:
                raw_input = input_match.group(1).strip()
                try:
                    args = json.loads(raw_input)
                    if not isinstance(args, dict):
                        args = {"input": raw_input}
                except json.JSONDecodeError:
                    # mini 版简化：解析失败回退成 {"input": raw}，不抛错。
                    args = {"input": raw_input}
            else:
                args = {}
            return ("tool", (tool_name, args))

        answer_match = _ANSWER_RE.search(text)
        if answer_match is not None:
            return ("response", answer_match.group(1).strip())
        return ("response", text)


# ───────────────────────────── ReAct 代理 ─────────────────────────────


class ReActAgent:
    """文本循环版 ReAct 代理（对齐 ``agent/react/agent.py``）。"""

    def __init__(self, tools: list[BaseTool], llm: Any, max_iterations: int = 5,
                 early_stopping_method: str = "force") -> None:
        self.tools = list(tools)
        self.llm = llm
        self.max_iterations = max_iterations
        self.early_stopping_method = early_stopping_method
        self.tool_names = [tool.metadata.name for tool in self.tools]
        self.trace: list[dict[str, Any]] = []
        self.last_iterations = 0

    def _system_prompt(self) -> str:
        tool_desc = "\n".join(f"- {tool.metadata.name}: {tool.metadata.description}"
                              for tool in self.tools)
        return REACT_SYSTEM_TEMPLATE.format(tool_desc=tool_desc,
                                            tool_names=", ".join(self.tool_names))

    def _find_tool(self, tool_name: str) -> Optional[BaseTool]:
        for tool in self.tools:
            if tool.metadata.name == tool_name:
                return tool
        return None

    def run(self, user_msg: str) -> str:
        messages: list[ChatMessage] = [
            ChatMessage(role="system", content=self._system_prompt()),
            ChatMessage(role="user", content=user_msg),
        ]
        last_text = ""

        for iteration in range(self.max_iterations):
            out = self.llm.chat(messages).message.content
            last_text = out
            parsed = ReActOutputParser().parse(out, self.tool_names)

            if parsed[0] == "response":
                self.last_iterations = iteration + 1
                self.trace.append({"response": parsed[1]})
                return parsed[1]

            _, (tool_name, args) = parsed
            tool = self._find_tool(tool_name)
            if tool is None:
                observation = f"Tool '{tool_name}' not found."
                raw_output: Any = None
            else:
                tool_output = tool.call(**args)
                observation = tool_output.content
                raw_output = tool_output.raw_output

            self.trace.append({
                "thought": out,
                "action": (tool_name, args),
                "observation": observation,
                "raw_output": raw_output,
            })
            messages.append(ChatMessage(role="assistant", content=out))
            messages.append(ChatMessage(role="user", content=f"Observation: {observation}"))

        self.last_iterations = self.max_iterations
        # 到达上限：force 口径返回最后一轮 LLM 文本（mini 版简化：真实侧走强制停止话术）。
        return last_text or "Agent stopped: max iterations reached."


# ───────────────────────────── Function 代理 ─────────────────────────────


class ScriptedFunctionLLM(ScriptedLLM):
    """脚本化 function-calling LLM：``planner`` 决定本轮调工具还是直接回答。

    真实对应：``demos/_support.ScriptedFunctionCallingLLM`` 的 mini 轨道版本。
    planner(messages, tool_names) 返回：
      ``("tool", "<工具名>", {参数...})`` 或 ``("answer", "最终回答")``。
    """

    def __init__(self, planner: Callable[[list[ChatMessage], list[str]], tuple]) -> None:
        super().__init__(handler=lambda prompt: "")
        self._planner = planner
        self.plan_calls: list[dict[str, Any]] = []

    def plan(self, messages: list[ChatMessage], tool_names: list[str]) -> tuple:
        decision = self._planner(messages, list(tool_names))
        self.plan_calls.append({"n_messages": len(messages), "tools": list(tool_names)})
        return decision


class FunctionAgent:
    """function-calling 代理（对齐 ``agent/workflow/function_agent.py``）。"""

    def __init__(self, tools: list[BaseTool], llm: Any, name: str = "agent",
                 description: str = "", can_handoff_to: Optional[list[str]] = None) -> None:
        self.tools = list(tools)
        self.llm = llm
        self.name = name
        self.description = description
        self.can_handoff_to = list(can_handoff_to or [])
        self.tool_names = [tool.metadata.name for tool in self.tools]

    def plan(self, messages: list[ChatMessage], tool_names: list[str]) -> tuple:
        """委托给 LLM 的 ``plan`` 方法；LLM 未实现时抛 TypeError。"""
        planner = getattr(self.llm, "plan", None)
        if planner is None:
            raise TypeError("LLM must implement plan()")
        return planner(messages, tool_names)

    def _find_tool(self, tool_name: str) -> Optional[BaseTool]:
        for tool in self.tools:
            if tool.metadata.name == tool_name:
                return tool
        return tool

    def run(self, user_msg: str) -> str:
        messages: list[ChatMessage] = [ChatMessage(role="user", content=user_msg)]
        for _ in range(10):
            decision = self.plan(messages, self.tool_names)
            if decision[0] == "answer":
                return decision[1]
            _, tool_name, args = decision
            tool = self._find_tool(tool_name)
            output = tool.call(**args) if tool else None
            messages.append(ChatMessage(role="assistant", content=f"tool:{tool_name}"))
            messages.append(ChatMessage(role="tool", content=output.content if output else ""))
        return "Agent stopped: max turns reached."


# ───────────────────────────── 多代理编排 ─────────────────────────────


class AgentWorkflow:
    """多智能体编排（对齐 ``agent/workflow/multi_agent_workflow.py`` 的 AgentWorkflow）。

    交接工具名约定为 ``transfer_to_<agent_name>``；跨轮状态挂在 ``self.state``。
    """

    def __init__(self, agents: list[FunctionAgent], root_agent: Optional[str] = None) -> None:
        self.agents: dict[str, FunctionAgent] = {agent.name: agent for agent in agents}
        self.root_agent = root_agent or next(iter(self.agents))
        self.state: dict[str, Any] = {"handoffs": []}
        self.handoffs: list[tuple[str, str]] = self.state["handoffs"]

    def run(self, user_msg: str) -> str:
        current = self.root_agent
        messages: list[ChatMessage] = [ChatMessage(role="user", content=user_msg)]

        for _ in range(10):
            agent = self.agents[current]
            decision = agent.plan(messages, agent.tool_names)

            if decision[0] == "answer":
                return decision[1]

            _, tool_name, args = decision

            if tool_name.startswith("transfer_to_"):
                target = tool_name[len("transfer_to_"):]
                if target in self.agents:
                    self.handoffs.append((current, target))
                    current = target
                messages.append(ChatMessage(role="assistant", content=f"handoff:{tool_name}"))
                continue

            tool = agent._find_tool(tool_name)
            output = tool.call(**args) if tool else None
            messages.append(ChatMessage(role="assistant", content=f"tool:{tool_name}"))
            messages.append(ChatMessage(role="tool", content=output.content if output else ""))

        return "AgentWorkflow stopped: max turns reached."
