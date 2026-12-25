# Hermes Agent 真实源码定位表（锁定 commit 9286307440b6863055f4bba3e2e643b0f7beead5）

- 仓库：`NousResearch/hermes-agent`，分支 `main`，抓取时间 2026-12-24。
- 本机参考目录：`D:\日常办公\harness-tutorial\_refs\hermes-agent`（`word/build_word.py` 的 `REAL_SRC` 默认值，可用环境变量 `HERMES_SRC_ROOT` 覆盖）。
- 行号只对锁定 commit 有意义；文档（hermes-agent.nousresearch.com/docs）与源码口径不一致处以源码为准，讲义中标注“文档口径 / 源码口径”。
- 对 `agent/` 下 40+ 个 `turn_*.py` 这类“按职责拆得过细”的文件，表中只列主讲文件，其余在章节内点名。

| 章 | 主题 | 真实源码锚点（文件:行） | mini_hermes 模块 | 案例 |
|---|---|---|---|---|
| 0.1 | 仓库与双轨读法 | `pyproject.toml`、`run_agent.py:216`（class AIAgent）、`justfile` | 全包 | — |
| 0.2 | 同步循环、冻结快照与线程 | `agent/system_prompt.py:4-8`（三层拼接头注释）、`agent/iteration_budget.py:26`、`agent/turn_facade.py:45,263` | `prompt.py` `loop.py` | `prelude_frozen_prompt.py` |
| 0.3 | 统一消息格式与工具调用协议 | `agent/anthropic_message_convert.py`、`agent/codex_responses_adapter.py` | `message.py` | `prelude_message_alternation.py` |
| 0.4 | 源码地图与五大特色 | `gateway/run.py:3073`（GatewayRunner）、`cron/scheduler.py`、`agent/curator.py:210` | 全包 | — |
| 1 | 一个 AIAgent，五种入口 | `run_agent.py:216`、`agent/turn_facade.py:45,263`（run_conversation / chat） | `entries.py` | `demo_01_five_entries.py` |
| 2 | Gateway 消息平台层 | `gateway/platforms/event.py:104`（MessageEvent）、`gateway/run_inbound.py:1374`（_handle_message）、`gateway/authz_mixin.py:973`（pairing store 判定） | `gateway.py` | `demo_02_gateway_routing.py` |
| 3 | 会话持久化：SQLite + FTS5 | `persistence/sqlite/`、`persistence/sqlite/conversation/search.py`、`session_retention.py` | `session.py` | `demo_03_session_lineage.py` |
| 4 | Profile 隔离与插件系统 | `hermes_cli/plugins.py:288`（PluginManager）、`hermes_cli/plugins.py:1033`（discover_plugins） | `config.py` `plugins.py` | `demo_04_profiles_plugins.py` |
| 5 | ACP 与批处理入口 | `acp_adapter/session.py`、`acp_adapter/entry.py`、`batch_runner.py`、`agent/trajectory.py:93` | `entries.py` | `demo_05_acp_batch.py` |
| 6 | AIAgent 单轮生命周期 | `agent/conversation_loop.py:1802`（run_conversation）、`agent/conversation_loop.py:805`（_restore_or_build_system_prompt）、`agent/turn_*.py` | `loop.py` | `demo_06_turn_lifecycle.py` |
| 7 | 可中断调用、工具并发与预算 | `agent/iteration_budget.py:26,60`、`run_agent.py:253-266`（回调参数） | `loop.py` `callbacks.py` | `demo_07_interrupt_parallel_budget.py` |
| 8 | 多 Provider 与三种 API 模式 | `hermes_cli/config_defaults.py:748`（api_mode 三值）、`agent/agent_init.py:281`（_resolve_api_mode）、`agent/provider_registry.py`、`agent/credential_pool/`、`agent/anthropic_adapter.py`、`agent/codex_responses_adapter.py` | `provider.py` | `demo_08_three_api_modes.py` |
| 9 | 回退链与凭据刷新 | `hermes_cli/config_defaults.py`（fallback_providers）、`agent/agent_init_fallback.py`、`agent/auxiliary_fallback_recovery.py`、`agent/credential_pool/` | `provider.py` | `demo_09_fallback_refresh.py` |
| 10 | Prompt 三层组装与稳定性 | `agent/system_prompt.py:4-8,845-875`（_join_tier / 三层构建）、`agent/system_prompt.py:369`（_skills_prompt）、`agent/prompt_builder.py:220`（build_memory_guidance） | `prompt.py` `persona.py` | `demo_10_prompt_tiers.py` |
| 11 | 上下文压缩与缓存 | `agent/context_compressor.py`（4931 行）、`agent/turn_context_compaction.py`、`agent/context_engine/contract.py:182`（ContextEngine ABC）、`hermes_cli/config_defaults.py:569`（threshold 0.50）、`agent/prompt_caching.py:18`（PromptCachePlan） | `compaction.py` `prompt.py` | `demo_11_compress_cache.py` |
| 12 | 有界记忆：MEMORY.md 与 USER.md | `tools/memory_tool_store.py:269,280`（MemoryStore，2200/1375）、`tools/memory_tool.py:223`（memory_tool）、`hermes_cli/config_defaults.py:1256-1257` | `memory.py` | `demo_12_bounded_memory.py` |
| 13 | 跨会话检索 session_search | `tools/session_search_tool.py`、`persistence/sqlite/conversation/search.py`、`tools/session_search_tool.py:143`（_resolve_to_parent） | `session.py` | `demo_13_session_search.py` |
| 14 | 技能自写：SKILL.md 与 skill_manage | `tools/skill_manager_tool.py:896`（skill_manage）、`tools/skill_linter.py`、`tools/skill_lock.py`、`tools/skills_tool.py`、`agent/learn_prompt.py` | `skills.py` | `demo_14_skill_authoring.py` |
| 15 | 技能自进化与 Curator | `agent/curator.py:210`（apply_automatic_transitions）、`agent/curator.py:293`（CURATOR_REVIEW_PROMPT）、`agent/curator_backup.py:183`（snapshot_skills） | `curator.py` | `demo_15_curator_lifecycle.py` |
| 16 | 外部记忆提供者与用户建模 | `agent/memory_provider.py:131`（MemoryProvider ABC）、`agent/memory_manager.py:205`（MemoryManager）、`agent/context_engine/contract.py:182` | `memory.py` `plugins.py` | `demo_16_memory_provider.py` |
| 17 | 轨迹与训练数据闭环 | `agent/trajectory.py:57`（redact_trajectory_value）、`agent/trajectory.py:93`（save_trajectory）、`batch_runner.py` | `trajectory.py` | `demo_17_trajectory_export.py` |
| 18 | 工具注册表：导入即注册 | `tools/registry.py:129`（discover_builtin_tools）、`tools/registry.py:152`（ToolEntry）、`tools/registry.py:50`（_MAX_TOOL_ERROR_CHARS=2048）、`tools/calls.py:71`（_AGENT_LOOP_TOOLS） | `registry.py` | `demo_18_registry.py` |
| 19 | 终端工具与七种执行后端 | `tools/terminal_tool.py`、`terminal_backends/`（local.py、docker.py、ssh.py、daytona.py、modal.py、vercel_sandbox.py、singularity 相关） | `execution.py` | `demo_19_execution_backends.py` |
| 20 | 文件、搜索、Web、浏览器与代码执行 | `tools/browser_cdp_tool.py`、`tools/browser_supervisor.py`、`tools/code_execution_tool.py`、`tools/builtin/files/` | `execution.py` | `demo_20_web_browser.py` |
| 21 | 危险命令审批与工具钩子 | `tools/approval.py`（34 行薄门面）、`tools/approval_yolo.py`、`tools/approval_wrappers.py`、`tools/calls.py:259`（_pre_dispatch_guards） | `approval.py` | `demo_21_danger_approval.py` |
| 22 | MCP 动态接入与插件工具 | `tools/mcp_tool_agent.py`、`tools/mcp_tool_discovery.py`、`tools/mcp_oauth.py` | `registry.py` | `demo_22_mcp_dynamic.py` |
| 23 | 子代理 delegate_task | `tools/delegate_task_tool.py`、`tools/delegate_tool_tasks.py`、`agent/subagents/` | `subagent.py` | `demo_23_delegate_subagent.py` |
| 24 | Cron：一等公民的 agent 任务 | `cron/jobs.py`、`cron/scheduler.py`、`cron/job_definition.py`、`cron/occurrences.py`、`gateway/cron_fire.py` | `cron.py` | `demo_24_cron_job.py` |
| 25 | 无人值守下的安全边界 | `gateway/authz_mixin.py`、`tools/skill_lock.py`、`tools/approval_yolo.py`、`hermes_cli/config_defaults.py:1252-1254`（memory write approval） | `approval.py` `curator.py` `gateway.py` | `demo_25_unattended_safety.py` |
| 26 | SOUL.md、上下文文件与多平台表达 | `agent/prompt_builder.py:138,166,830`（_find_git_root / _find_hermes_md / 上下文文件）、`agent/display.py` | `persona.py` `prompt.py` | `demo_26_soul_persona.py` |
| 27 | 回调、可观测与排障 | `run_agent.py:253-266`（回调参数）、`agent/display.py` | `callbacks.py` | `demo_27_callbacks_trace.py` |
| 28 | 综合案例：一条会学习的每周任务 | 串联 `gateway/run.py`、`tools/memory_tool.py`、`tools/skill_manager_tool.py`、`agent/curator.py`、`cron/scheduler.py`、`tools/session_search_tool.py` | 全包 | `demo_28_learning_loop_capstone.py` |
| 29 | Hermes 特色的代价与设计取舍 | `tools/memory_tool_store.py:175,196,432`（超限/超长条目/添加溢出）、`agent/curator_backup.py`、`agent/system_prompt.py:4-8` | 全包 | `demo_29_tradeoffs.py` |
| 30 | 与其他 Harness 的区别 | `gateway/`（484 个 py）、`cron/`（72 个 py）、`terminal_backends/`（53 个 py） | 全包 | `demo_30_compare_harnesses.py` |
| 31 | 求职面试表达 | —（用 demo_28 事件链讲） | — | — |

## 口径对照（文档 vs 锁定源码，讲义中遇到冲突以此为准）

| 主题 | 文档口径 | 锁定源码口径 | 处理 |
|---|---|---|---|
| 记忆工具动作 | add / replace / remove | `tools/memory_tool.py:108` 的 `_STORE_ACTIONS` 还包含 `patch` 与批量 `operations` | 讲义写“文档三动作 + 源码新增 patch/批量”，mini 版实现了 add/replace/patch/remove |
| `agent.max_turns` 默认 | “默认 500” | `hermes_cli/config.py:1546` `resolve_turn_limit(raw, default=TURN_LIMIT_UNLIMITED)`：未配置为不限；`agent/AGENTS.md:15` 写 “default 500, shared with subagents” | 讲义标“文档/AGENTS.md 口径 500，源码 resolve_turn_limit 未配置即不限”；mini 版为教学取 500 |
| 上下文引擎 | “context_engine.py” | 实际是包 `agent/context_engine/`（`contract.py:182` ContextEngine ABC） | 讲义写 `agent/context_engine/contract.py` |
| `skill_commands.py` | 独立文件 | 不存在同名文件；技能命令在 `hermes_cli/cli_commands_mixin.py`、`tools/skills_tool.py` 等处 | 附真实路径 |
| 压缩阈值 | “预检 50%、Gateway 轮间 85%” | `hermes_cli/config_defaults.py:569` `"threshold": 0.50` 确认；85% 为 Gateway hygiene 侧配置（`gateway/run.py:121-334` 一带），以源码注释为准 | 讲义分别引用 |
| 回调数量 | “8 类回调” | `run_agent.py:253-266` 实际有 20+ 个回调形参 | 讲义说明“按职责归并为 8 类” |
| 终端后端 | 7 种：local / docker / ssh / daytona / modal / singularity / vercel sandbox | `terminal_backends/backends.py` 的 `_ENV_BUILDERS` 内建为 local、docker、modal、daytona、vercel_sandbox、ssh、device；singularity 属插件目录注册后端 | 第 19 章写“内建 7 个（含 device）+ 插件注册”，大纲的 singularity 归为插件口径 |
| `delegation.max_iterations` 默认 | “默认 50” | `agent/subagents/config.py` `_get_max_iterations()` 走 `resolve_turn_limit`，未配置/0/-1 为不限 | 第 23 章两写；mini 教学镜像取 50 |
| 审批模块 | `tools/approval.py`、`approval_yolo.py`、`approval_wrappers.py` | 三者均为薄 shim，真实流程在 `approval/` 包（`approval/gate.py`、`approval/yolo.py`、`approval/write_approval.py`） | 第 21、25 章写“门面在 tools/，实现看 approval/ 包” |
| runtime provider | “`agent/runtime_provider.py` 的 `resolve_runtime_provider`” | 该文件**不存在**；实时解析在 `agent/agent_init.py:281` `_resolve_api_mode()`，provider 注册表在 `agent/provider_registry.py`，凭据池在 `agent/credential_pool/` | 第 8 章按真实文件锚定；`resolve_runtime_provider` 只作为 mini 教学函数名出现 |