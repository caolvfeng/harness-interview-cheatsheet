"""mini_hermes —— Hermes Agent 的零依赖教学内核（Python 3.12+，仅标准库）。

与真实源码的对应关系见各模块头部注释与讲义附录 B。导入本包不做任何 I/O。
"""
from .approval import ApprovalPolicy, DangerRule, Decision, HookBus, ToolPipeline, classify_command
from .callbacks import CALLBACK_KINDS, CallbackBus
from .compaction import CompactionResult, ContextCompressor
from .config import HermesConfig, HermesHome, ProfileManager
from .cron import CronFire, CronJob, CronScheduler, CronStore, inject_skills_prompt, next_run
from .curator import Curator, CuratorReport
from .entries import ACPServer, EntryResult, run_acp, run_batch, run_cli, run_gateway, run_library
from .execution import BACKENDS, ExecResult, ExecutionBackend, FakeContainerBackend, LocalBackend, TerminalTool
from .gateway import FakePlatform, GatewayReply, GatewayRunner, MessageEvent, PlatformAdapter
from .loop import AIAgent, AgentResult, IterationBudget
from .message import content_text, estimate_tokens, tool_pairs, validate_alternation
from .memory import (KeywordMemoryProvider, MemoryManager, MemoryProvider, MemoryStore, ProviderConflictError,
                     memory_tool)
from .persona import FILE_BOUNDARIES, PersonaBundle, load_context_files, load_persona, load_soul
from .plugins import PluginContext, PluginConflictError, PluginManager, PluginRecord
from .prompt import CachePlan, FrozenPrompt, PromptBuilder, PromptTiers, VolatileLayer
from .provider import (API_MODES, AuthError, CredentialPool, FallbackChain, LLMError, LLMResponse,
                       RateLimitError, RuntimeProvider, ScriptedModel, ServerError, from_wire, resolve_api_mode,
                       resolve_runtime_provider, to_wire)
from .registry import AGENT_LOOP_TOOLS, MissingRegistrationError, ToolEntry, ToolRegistry, ToolResult
from .session import SessionSearch, SessionStore
from .skills import SkillLinter, SkillLockError, SkillManager, SkillRegistry, draft_skill_from_transcript, parse_skill, render_skill
from .subagent import DelegationResult, delegate_task, delegate_tasks
from .trajectory import batch_export, save_trajectory, to_sharegpt, validate_sharegpt

__all__ = [n for n in dir() if not n.startswith("_")]
__version__ = "0.1.0"