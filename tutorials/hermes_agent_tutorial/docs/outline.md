# 《Hermes Agent 工程化教程》大纲与每章摘要

先说明一下：这里的 **Hermes Agent** 指 Nous Research 的开源 agent 框架（MIT 协议），不是同名的 Hermes 开源模型系列。它的定位不是“编码终端”，而是**可长期运行、越用越懂你的通用 agent**——官方文档的原话是“the only agent with a built-in learning loop”。

## 先讲清“特色”：它和前面几份教程到底差在哪

| 特色 | 机制落点 | 为什么值得单独成章 |
|---|---|---|
| **学习闭环** | 有界记忆 `MEMORY.md`/`USER.md` + `memory` 工具；`session_search` 走 SQLite FTS5；任务后自写/自改 `SKILL.md`（`skill_manage`、`/learn`、后台复盘）；Curator 定期修剪、合并、归档技能；会话可导出 ShareGPT 轨迹 | 其他教程的内存/技能多为“你写好、它加载”，Hermes 是**运行时自己写、自己改、自己清理**，且有边界与锁 |
| **Gateway 常驻** | 长驻进程 + 25+ 消息平台适配器；统一会话路由、白名单与 DM 配对、斜杠命令、hook、cron 触发 | 交互入口不只在终端：同一个 agent 活在 Telegram、Slack、飞书、邮件里，会话跨平台隔离又共享人格与记忆 |
| **Cron 是一等公民** | 任务以 JSON 存储、可挂 skill 和脚本、每次起一个**全新无历史**的 `AIAgent`、结果投递到任意平台 | 不是“定时跑 shell”，而是“定时跑一次带技能的完整 agent 回合”，无人值守带来新的安全题 |
| **模型中立 + 多后端执行** | 三种 API 模式（chat_completions / codex_responses / anthropic_messages）收敛到同一内部消息格式；18+ provider、凭据池、主模型回退链；终端 7 种后端（local、Docker、SSH、Daytona、Modal、Singularity、Vercel Sandbox） | “换模型不改代码”和“换执行环境不改 agent”都被做成运行时解析，而不是 if-else 散落各处 |
| **为长驻与缓存设计** | Prompt 分 `stable → context → volatile` 三层且会话中冻结；记忆在会话开始注入快照；Anthropic 缓存断点；API 调用与工具执行可中断；迭代预算父子各自独立 | 这些约束都是为了“一直在线、随时插话、缓存不失效”，是长驻 agent 与一次性 CLI 的根本分野 |

依据：官方架构页、Agent Loop 页、记忆/技能/Curator 文档。

**规格**：沿用统一体例——**第零篇 4 节前置课 + 六篇 31 章 + 附录 A–E**，每章五段式，32 个案例。真实源码是 Python（`run_agent.py`、`agent/`、`tools/`、`gateway/`、`cron/`、`persistence/`、`acp_adapter/`、`plugins/`），所以 **`mini_hermes` 用 Python 3.12、零第三方依赖**（`sqlite3` 自带 FTS5、标准库 `threading` 模拟可中断调用），与 DeerFlow 同栈、与真实源码同语言，读到什么就能在 mini 里对着看。目录：`D:\日常办公\harness-tutorial\hermes_agent_tutorial`。

## Harness 组成 → 真实落点 → 教学映射

| Harness 组成 | 真实落点 | `mini_hermes` 模块 | 主案例 |
|---|---|---|---|
| 入口 | `cli.py`、`gateway/run.py`、`acp_adapter/`、`batch_runner.py`、API server | `entries.py` | demo_01、05 |
| 核心循环 | `run_agent.py`（`AIAgent` 门面）、`agent/conversation_loop.py`、`agent/turn_*.py` | `loop.py` | demo_06、07 |
| 消息与适配 | 内部 OpenAI 风格消息；三种 API 模式适配器 | `message.py`、`provider.py` | demo_08、09 |
| Prompt 与压缩 | `system_prompt.py`、`prompt_builder.py`、`prompt_caching.py`、`context_compressor.py`、`context_engine.py` | `prompt.py`、`compaction.py` | demo_10、11 |
| 记忆与检索 | `agent/memory_manager.py`、`memory_provider.py`、`plugins/memory/`、`session_search` | `memory.py`、`session.py` | demo_12、13、16 |
| 技能与 Curator | `skills/`、`skill_commands.py`、`skill_manage`、Curator | `skills.py`、`curator.py` | demo_14、15 |
| 轨迹 | `agent/trajectory.py`、`batch_runner.py` | `trajectory.py` | demo_17 |
| 工具系统 | `tools/registry.py`、`tools/schemas.py`、`tools/calls.py`、`tools/environments/` | `registry.py`、`execution.py` | demo_18–22 |
| 审批与插件 | `tools/approval.py`、`hermes_cli/plugins.py`、`gateway/hooks.py` | `approval.py`、`plugins.py` | demo_21、04 |
| 子代理 | `tools/delegate_task_tool.py`、`agent/subagents/` | `subagent.py` | demo_23 |
| Gateway 与 Cron | `gateway/`、`plugins/platforms/`、`cron/jobs.py`、`scheduler.py` | `gateway.py`、`cron.py` | demo_02、24 |
| 持久化与画像 | `persistence/sqlite/`、`SOUL.md`、`AGENTS.md`、`.hermes.md` | `session.py`、`persona.py` | demo_03、26 |
| 可观测 | 8 类回调、回调接口、usage 统计 | `callbacks.py` | demo_27 |

---

# 大纲与每章摘要

## 第零篇 前置课

**0.1 仓库与双轨读法**：目录地图（`run_agent.py`、`agent/`、`tools/`、`gateway/`、`persistence/`、`cron/`、`plugins/`）、锁 commit、pytest 运行方式；说明为什么教程是“真实 Python 选段 + 无依赖 `mini_hermes` 镜像”，以及先读文档再读代码的顺序。

**0.2 同步循环、冻结快照与线程**：只讲读源码必需的：同步 `run_conversation` 与后台线程的分工、`threading.Event` 做中断、消息历史是纯 list of dict；配案例 `prelude_frozen_prompt.py`：把系统提示词做成一会话一冻结，演示“中途往 prompt 加东西会让缓存失效”。

**0.3 统一消息格式与工具调用协议**：内部统一 OpenAI 风格 `role/content/tool_calls/tool_call_id`；严格角色交替规则（assistant→tool→tool→assistant，不允许连续两条 assistant/user）；推理内容放 `reasoning`。案例 `prelude_message_alternation.py` 校验合法/非法序列。

**0.4 源码地图、Harness 组成总图与五大特色定位**：把五大特色挂到组成图上，画出“Gateway 收到消息 → 授权 → 会话键 → 带历史 AIAgent → 工具循环 → 回传平台”和“Cron 触发 → 新 AIAgent → 投递”两条主链路，之后每章回到图中定位。

## 第一篇 入口、常驻与状态

**1 一个 AIAgent，五种入口**：CLI、Gateway、ACP、Batch Runner、API Server/Python 库如何共用 `AIAgent`；平台差异只在入口点；同步核心为何反而利于嵌入；`chat()` 与 `run_conversation()` 的返回差异。案例 `demo_01_five_entries.py` 用同一脚本化内核分别经四种入口调用，比对产生的事件与历史。

**2 Gateway 消息平台层**：`MessageEvent` → `GatewayRunner._handle_message()` → 授权 → 解析会话键 → 带历史建 `AIAgent` → 适配器回传；DM 配对与白名单；斜杠命令、hook、mirror、status 锁；25+ 平台适配器如何靠统一抽象接入。案例 `demo_02_gateway_routing.py` 模拟两个平台同一用户，验证会话隔离、未授权拒收与配对流程。

**3 会话持久化：SQLite + FTS5**：会话表与消息存储；压缩产生的**父/子会话血缘**；按平台隔离；原子写入与并发竞争处理；`/resume` 恢复；FTS5 索引在何时建立。案例 `demo_03_session_lineage.py` 用 `sqlite3` 建最小表，验证压缩后血缘链与重启恢复。

**4 Profile 隔离与插件系统**：`hermes -p <name>` 与独立 `HERMES_HOME`（配置、记忆、会话、gateway PID）；插件三种发现来源（用户级、项目级、pip entry point）；插件注册工具/hook/CLI 命令的上下文 API；记忆提供者与上下文引擎“单选”的约束。案例 `demo_04_profiles_plugins.py` 起两个 profile 并加载一个假插件，验证目录互不可见、插件工具被注册。

**5 ACP 与批处理入口**：ACP 通过 stdio/JSON-RPC 把 agent 暴露给 VS Code/Zed/JetBrains；`batch_runner.py` 的批量轨迹生成；Python 库直接调用与回调注入；各入口共享同一 provider 解析与工具注册。案例 `demo_05_acp_batch.py` 起一个最小 JSON-RPC stdio 服务端，完成一次 ACP 风格回合并批量跑 3 条任务。

## 第二篇 核心循环与模型接入

**6 AIAgent 单轮生命周期**：`run_conversation` 九步：追加用户消息 → 复用缓存 prompt → 50% 预检压缩 → 按模式构建 API 消息 → 注入临时层（预算警告/上下文压力）→ 缓存标记 → 可中断 API 调用 → 有工具调用则执行并回环 → 文本则持久化后返回；每轮结束写 session 与刷记忆。案例 `demo_06_turn_lifecycle.py` 用脚本化模型跑出“两次工具调用 + 一次压缩 + 最终回答”，逐事件断言步骤顺序。

**7 可中断调用、工具并发与预算**：`_interruptible_api_call` 在后台线程发请求、主线程监听中断，中断后丢弃部分响应、不污染历史；单个工具主线程执行、多个工具 `ThreadPoolExecutor` 并发但**按原调用顺序回填**；`clarify` 等交互工具强制串行；`IterationBudget` 默认 500，子代理独立预算可与父相加超限。案例 `demo_07_interrupt_parallel_budget.py` 演示中途打断、三个并发工具乱序完成但有序回填、预算耗尽后输出摘要。

**8 多 Provider 与三种 API 模式**：`chat_completions`、`codex_responses`、`anthropic_messages` 各用什么客户端与消息结构；模式解析优先级（显式参数 → provider 检测 → base URL 启发式 → 默认）；18+ provider、别名与凭据池；`runtime_provider.resolve_runtime_provider` 供所有入口复用。案例 `demo_08_three_api_modes.py` 用三种适配器把同一内部消息转成各自格式并还原成统一响应。

**9 回退链与凭据刷新**：主模型遇 429/5xx/401/403 时按 `fallback_providers` 顺序尝试；401/403 先刷新凭据再切换；成功后用新 provider 继续原对话；视觉、压缩、标题生成等辅助任务有各自独立回退链。案例 `demo_09_fallback_refresh.py` 脚本化一次 429、一次 401 刷新后成功，核对切换次数与最终 provider。

**10 Prompt 三层组装与稳定性**：`stable`（身份、工具指引、技能索引）→ `context`（AGENTS.md、`.hermes.md` 等上下文文件）→ `volatile`（记忆、用户画像、时间）；`SOUL.md` 提供个性；记忆以会话开始时的冻结快照注入；`prompt_caching.py` 为 Anthropic 打缓存断点；临时层只在请求时拼接、不写回系统 prompt。案例 `demo_10_prompt_tiers.py` 渲染三层并断言：会话中改写 `MEMORY.md` 不会改变本轮 prompt，下一会话才生效。

**11 上下文压缩与缓存**：预检阈值 50%、Gateway 轮间自动压缩阈值 85%；压缩前先把记忆刷盘；中间轮次做有损摘要、保留最后 N 条（默认 20）、工具调用与结果成对不拆；生成子会话血缘；压缩失败与辅助模型回退。案例 `demo_11_compress_cache.py` 构造 60 条历史，验证摘要边界不拆工具对、父会话仍可查、缓存断点落在稳定前缀。

## 第三篇 学习闭环（本教程的“戏眼”）

**12 有界记忆：MEMORY.md 与 USER.md**：两份文件存 `~/.hermes/memories/`，上限分别 2,200 与 1,375 字符（约 800/500 token）；`memory` 工具只有 add / replace / remove（`old_text` 子串匹配），**没有 read**——因为内容已在系统 prompt 里；周期性提醒与“上下文丢失前刷盘”；什么值得记（稳定偏好、环境事实）什么不该记（一次性任务细节、日志）。案例 `demo_12_bounded_memory.py` 验证写满拒绝、替换子串匹配、超限时不静默丢数据。

**13 跨会话检索 session_search**：会话库 FTS5 全文检索 + LLM 摘要；什么时候该搜历史而不是靠记忆；压缩后的子会话是否可被检索；检索结果如何截断后再进上下文；检索与“记忆”的分工：记忆放关键事实，历史按需搜。案例 `demo_13_session_search.py` 在三次会话里埋事实，新会话不靠记忆靠检索找回并生成带出处摘要。

**14 技能自写：SKILL.md 与 skill_manage**：技能是 `~/.hermes/skills/` 下的 `SKILL.md`（agentskills.io 格式）；渐进披露：先只给名称+描述的索引，需要时加载正文，再按需读 `references/`；`skill_manage` 的 create/patch 与**建议性 linter**；`skills.write_approval` 把每次写入挂起待审；`/learn` 从目录、URL 或口述流程生成技能；Hub 安装过扫描器，命中危险即拦截。案例 `demo_14_skill_authoring.py` 复杂任务后自动起草技能、lint 报错、审批通过后落盘并在下一会话被索引命中。

**15 技能自进化与 Curator**：任务后的后台复盘如何建议改技能；Curator 用辅助模型定期审查 agent 自写技能：`active → stale → archived`、合并重叠、修剪过期，归档可恢复、**从不自动删除**，每次真实运行前自动 tar.gz 备份；捆绑与 Hub 技能不受影响；**pin**（不归档）与 **lock**（任何写入都拒绝，包括 `--yolo`、cron、子代理与 curator）的区别。案例 `demo_15_curator_lifecycle.py` 演示过期归档、合并重叠、锁定技能写入被拒与备份文件存在。

**16 外部记忆提供者与用户建模**：`MemoryProvider` 抽象与 `plugins/memory/`；外部提供者与内置记忆**并行**、同时只激活一个；Honcho 式辩证用户建模的定位（加深对“你是谁”的模型，而非替代 MEMORY.md）；上下文引擎插件（`ContextEngine` ABC）与默认压缩引擎的替换关系。案例 `demo_16_memory_provider.py` 挂一个假提供者，验证检索召回注入位置与内置记忆互不覆盖。

**17 轨迹与训练数据闭环**：从会话生成 ShareGPT 格式轨迹（`agent/trajectory.py`）、`batch_runner.py` 批量产出；为什么一个 harness 要内建训练数据导出；哪些字段进轨迹（消息、工具调用、推理）；导出前的脱敏与体积控制。案例 `demo_17_trajectory_export.py` 把 demo_12 的会话导出为 ShareGPT JSON 并校验结构、轮次与角色序列合法。

## 第四篇 工具、执行后端与沙箱边界

**18 工具注册表：导入即注册**：`tools/registry.py` 无依赖，各工具文件导入时调用 `register()`；`discover_builtin_tools()` 按 `_TOOL_MODULES` 导入，漏登记会被 `just check` 拦住；注册表负责 schema 收集、分发、可用性 `check_fn` 与错误包装；**四个 agent 级拦截工具**（`todo`、`memory`、`session_search`、`delegate_task`）为何不走注册表。案例 `demo_18_registry.py` 验证导入注册、缺登记检测、check_fn 关闭工具、错误统一包装。

**19 终端工具与七种执行后端**：`terminal_tool.py` 编排 local、Docker、SSH、Daytona、Modal、Singularity、Vercel Sandbox；`process_registry.py` 管后台进程与输出截取；环境变量与凭据文件如何按需透传；Daytona/Modal 的无服务器持久化（空闲休眠）含义；后端差异对安全与成本的影响。案例 `demo_19_execution_backends.py` 用两个假后端（本地+容器）跑同一命令，比对 cwd、挂载、环境透传与结果。

**20 文件、搜索、Web、浏览器与代码执行**：`file_tools`（读/写/补丁/搜索）；`web_tools`（搜索与正文抽取）；浏览器会话、Chromium 启动与常驻 CDP supervisor（处理对话框、frame）；`execute_code` 的代码沙箱定位；这些工具的输出如何被截断后再回填。案例 `demo_20_web_browser.py` 用假 CDP 与假搜索验证多步浏览器操作、对话框拦截与结果截断。

**21 危险命令审批与工具钩子**：`tools/approval.py` 的危险命令检测 → 审批回调 → 执行；`pre_tool_call` / `post_tool_call` 插件 hook 的顺序；`clarify`、`sudo` 等终端回调；`check_fn` 门控让可选子系统不成为硬依赖。案例 `demo_21_danger_approval.py` 用规则表验证危险命令被拦、hook 可改写参数/拒绝、审批拒绝时不执行且结果仍按序回填。

**22 MCP 动态接入与插件工具**：`tools/mcp/` 客户端；MCP 服务端工具动态注册进注册表；工具名冲突与可用性检查；插件通过上下文 API 注册的工具与内置工具的差异（生命周期、启用方式、按平台开关）；MCP 断线后的工具清单处理。案例 `demo_22_mcp_dynamic.py` 用假 MCP 服务端完成握手、列工具、调用、断线，验证注册表动态增删。

**23 子代理 delegate_task**：以隔离上下文起子 agent，不复用父对话历史；独立迭代预算（`delegation.max_iterations`）；`task_id` 贯穿追踪；结果回填为一条工具结果；何时该并行委派、何时父代理直接做；子代理能否再委派与边界。案例 `demo_23_delegate_subagent.py` 父代理委派两个子任务，验证隔离历史、各自预算与顺序回填。

## 第五篇 长驻与无人值守

**24 Cron：一等公民的 agent 任务**：任务存 `jobs.json`，支持多种调度格式，可附带技能与脚本；每次触发**新建无历史 `AIAgent`**、把技能注入上下文、执行 prompt、投递到任意平台、更新状态与 `next_run`；为什么不是 shell 定时；失败重试与投递失败的处理边界。案例 `demo_24_cron_job.py` 假时钟推进两次触发，验证无历史、技能注入、投递目标与 next_run 更新。

**25 无人值守下的安全边界**：cron、gateway、子代理三条无人路径上“没人可问审批”怎么办；`skills.write_approval` 与 curator lock 在无人值守时的作用；allowlist/DM 配对防陌生人触发；`--yolo` 的代价；profile 隔离把爆炸半径限制在单个 HERMES_HOME；审批、锁定、沙箱三者各管什么（对照 Codex 的 OS 沙箱：Hermes 把隔离交给可插拔执行后端）。案例 `demo_25_unattended_safety.py` 同一恶意流程在交互、cron、加锁三种配置下跑出不同结局。

**26 SOUL.md、上下文文件与多平台表达**：`SOUL.md` 放身份与个性；`AGENTS.md`、`.hermes.md` 放仓库/项目约定；三者与 `MEMORY.md`/`USER.md` 的边界（谁写、何时变、是否进缓存前缀）；`display.py` 把同一事件渲染成 CLI spinner 与聊天进度消息；平台差异止于入口与展示层。案例 `demo_26_soul_persona.py` 对比同一回合在 CLI 与聊天平台两套渲染器的输出。

**27 回调、可观测与排障**：8 类回调（工具进度、思考、推理、澄清、步进、流式增量、工具生成、状态）分别在何时触发、谁消费；一次“卡住的回合”按 API 等待、工具执行、压缩、审批四类定位；迭代预算与回退次数如何进统计；会话库与轨迹作为事后证据。案例 `demo_27_callbacks_trace.py` 录制完整回调序列，定位脚本化注入的慢工具与一次回退。

## 第六篇 综合、对照与求职

**28 综合案例：一条会学习的每周任务**：Gateway 收到请求 → 沙箱后端执行 → 中途写 `MEMORY.md` → 任务后复盘生成 `SKILL.md` → 审批通过 → Curator 次日归档旧版 → 下周 Cron 无历史触发但索引命中技能 → `session_search` 找回上周数据出处。案例 `demo_28_learning_loop_capstone.py` 输出跨“两次会话 + 一次 cron”的可回放事件链与最终技能/记忆快照。

**29 Hermes 特色的代价与设计取舍**：逐条拆“学习闭环为什么难”：有界记忆会在写满时丢信息，所以要靠检索补；自写技能会退化，所以要 Curator + pin/lock + 备份；长驻进程有多平台并发与状态一致性成本；缓存友好要求 prompt 会话中冻结，和“随时注入新知识”天然冲突，于是 memory 用快照、临时信息走临时层。这是面试里最能体现深度的一章。

**30 与其他 Harness 的区别**：vs OpenCode / Codex CLI（编码终端、OS 级沙箱、单机一次性回合）；vs DeerFlow（研究平台、图运行时、子代理编排）；vs DeepAgents（嵌入库）；vs OpenClaw（gateway-first 与 agent-first 的分野：Hermes 是“给学习型 agent 包一层 gateway”，OpenClaw 反过来）；总结为一张维度表：定位、常驻形态、记忆/技能是否自演化、执行隔离来源、扩展机制、自动化。案例 `demo_30_compare_harnesses.py` 用“每周整理 + 跨平台”同一任务跑 `mini_hermes` 与简化的一次性编码 agent，输出能力差异清单。

**31 求职面试表达**：30 秒/3 分钟/10 分钟三档；高频追问：为什么记忆必须有字数上限、skill_manage 的 linter 与 write_approval 各自防什么、Curator 误归档怎么恢复、无人值守时审批缺口谁来补、同步循环怎么做到可中断、25 个平台如何共享一个核心、Prompt 稳定性与记忆更新如何不矛盾；用 demo_28 的事件链讲“我实现了可运行的学习闭环”。

---

## 附录

- **A 术语表**：AIAgent、MessageEvent、session key、lineage、frozen snapshot、toolset、check_fn、Curator、pin/lock、stale/archived、profile、ACP、ShareGPT 轨迹等。
- **B 真实源码定位表**：每章对应 `hermes-agent` 文件/符号 + `mini_hermes` 模块。
- **C 案例索引**：32 个案例（prelude 2 + demo_01–30）与章节映射。
- **D 命令速查与测试清单**：`python demos/run_all.py --check`、`python -m unittest discover tests`、单案例运行；测试数与断言数按实测写。
- **E 学习进度与去重记录模板**。

## 需要你确认

1. 基线按 `NousResearch/hermes-agent` 的 `main` 并锁定 commit，文档与源码冲突时以锁定源码为准、讲义标注“文档口径/源码口径”，确认否？
2. `mini_hermes` 用 **Python 3.12 零第三方依赖**（与真实源码同语言，`sqlite3` 自带 FTS5），确认否？
3. 规模沿用 4 节前置 + 31 章 + 32 案例；特色重点放在**第三篇 6 章学习闭环 + 第 29、30 章**，是否合意？
4. 当前 DeerFlow 与 Codex CLI 两个后台构建任务还在跑，Hermes 确认后是**现在并行开工**，还是排在 Codex CLI 之后？
