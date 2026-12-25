"""mini_deerflow：纯 Python 离线复刻 DeerFlow 关键 Harness 机制的教学内核。

不依赖 LangGraph / LangChain / 第三方库（除文档构建的 python-docx）。
"""
from __future__ import annotations

from .agent import AgentAssembly, AgentConfig, AgentRunResult, LeadAgent, Middleware, build_lead_agent, default_middlewares, sum_usage
from .approvals import ApprovalManager, ApprovalPolicy, ApprovalRequest, ApprovalStatus, ApprovalStore
from .compare import COMPARISON_ROWS, compare_harnesses
from .config import AppConfig
from .context import CompactionReport, ContextBudget, ContextCompactor, truncate_tool_output
from .graph import END, START, Checkpoint, InMemoryCheckpointer, StateGraph
from .http import GatewayApp, HTTPResponse, HTTPRequest
from .mcp import (
    FakeMCPServer,
    FakeStdioTransport,
    MCPClient,
    MCPError,
    MCPProtocolError,
    MCPSessionPool,
    MCPTimeoutError,
    MCPToolAdapter,
    build_notes_server,
)
from .memory import MemoryItem, MemoryManager, MemoryStore
from .messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolCall,
    ToolMessage,
    add_messages,
    estimate_tokens,
    total_tokens,
)
from .models import FallbackChatModel, ModelError, ModelRegistry, ModelSpec, ScriptedChatModel
from .runtime import InMemoryRunEventStore, RunContext, RunEvent, RunEventStore, RunManager, RunRecord, RunStatus, StreamBridge
from .sandbox import (
    LocalVirtualSandboxProvider,
    SandboxCapacityError,
    SandboxLease,
    SandboxPathError,
    ShellSecurityError,
    VirtualPathMapper,
    VirtualSandbox,
    VirtualShell,
)
from .security import (
    SanitizedContext,
    check_upload_path,
    detect_prompt_injection,
    neutralize_untrusted,
    redact_secrets,
    sanitize_run_context,
)
from .skills import Skill, SkillCatalog, SkillValidationError, parse_skill, seed_default_skills
from .snapshot import SnapshotMismatch, load_snapshot, list_snapshots, snapshot
from .subagents import CancelToken, ContractReport, SubagentBudget, SubagentExecutor, SubagentResult, SubagentSpec, check_contract
from .tools import (
    Tool,
    ToolError,
    ToolNotFoundError,
    ToolRegistry,
    ToolResult,
    ToolValidationError,
    calculator_tool,
    echo_tool,
)
from .workspace import ChangeLedger, FileChange, WorkspaceChangeRecorder

__all__ = [
    "AIMessage",
    "AgentConfig",
    "AgentRunResult",
    "AppConfig",
    "ApprovalManager",
    "ApprovalPolicy",
    "ApprovalStore",
    "BaseMessage",
    "CancelToken",
    "COMPARISON_ROWS",
    "ContextBudget",
    "ContextCompactor",
    "END",
    "FakeMCPServer",
    "FakeStdioTransport",
    "FallbackChatModel",
    "GatewayApp",
    "HTTPResponse",
    "HumanMessage",
    "InMemoryCheckpointer",
    "InMemoryRunEventStore",
    "LeadAgent",
    "LocalVirtualSandboxProvider",
    "MCPClient",
    "MCPSessionPool",
    "MCPToolAdapter",
    "MemoryManager",
    "MemoryStore",
    "Middleware",
    "ModelError",
    "ModelRegistry",
    "ModelSpec",
    "RunEvent",
    "RunManager",
    "RunStatus",
    "START",
    "SandboxPathError",
    "ScriptedChatModel",
    "ShellSecurityError",
    "SkillCatalog",
    "StateGraph",
    "StreamBridge",
    "SubagentBudget",
    "SubagentExecutor",
    "SubagentSpec",
    "SystemMessage",
    "Tool",
    "ToolCall",
    "ToolError",
    "ToolMessage",
    "ToolRegistry",
    "ToolResult",
    "VirtualSandbox",
    "VirtualShell",
    "WorkspaceChangeRecorder",
    "add_messages",
    "build_lead_agent",
    "build_notes_server",
    "calculator_tool",
    "check_contract",
    "check_upload_path",
    "compare_harnesses",
    "default_middlewares",
    "detect_prompt_injection",
    "echo_tool",
    "estimate_tokens",
    "list_snapshots",
    "load_snapshot",
    "neutralize_untrusted",
    "parse_skill",
    "redact_secrets",
    "sanitize_run_context",
    "seed_default_skills",
    "snapshot",
    "truncate_tool_output",
]