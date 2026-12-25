# 第 21 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 21. 文档口径 vs 源码口径（冲突清单）

- **流式事件分类数**：`llm.ts` 文件头注释写「合并为 5 类」，但 `ProviderEvent` 联合、TABLE 4 与正文「六种事件」均列 6 类：`start / text_delta / thinking_delta / toolcall_end / done / error`。裁定：以代码联合与正文 6 类为准。（第2章 2.2）
- **规划/子智能体是否内置**：真实 PI README 明确跳过 plan mode 与 sub-agents；教程第9、11章据此写「内核无内置，靠提示与扩展/包」，不要写成「PI 自带 TodoList/SubAgent」。（第9章 9.1、第11章 11.1）
- **压缩默认预留**：`reserveTokens` 默认 `16384`（注明与真实 PI 一致）；demo 10 的 `reserveTokens:20`、`keepRecentMessages:2` 是演示覆盖值，`keepRecentMessages` 缺省为 `4`，不可把演示值当默认值。（第6章 6.1、demo 10）
- **MCP 暴露方式数量**：真实四种 `direct/deferred/codemode/hidden`；教学 `McpExposure` 类型只有 `direct/deferred/hidden`，codemode 明确不实现。（第17章 17.1、第19章 19.1）
- **AgentMessage 类型**：教学 `AgentMessage = Message`（四角色同构）；真实 PI 的 AgentMessage 可含扩展自定义条目，靠 `convertToLlm` 在调用 LLM 前过滤。（第5章 5.1、第3章 3.1）
- **read 工具的图片文案 vs 实现**：`read` 工具 description 文案写「图片以附件形式返回」，但教学工程按 23.2 边界未实现图片/附件块，工具结果只有文本块；附件处理属于真实 PI 的 `tool-result-images.ts` / `image-*` 模块，教学不复刻。（第15章 15.1、第23章 23.2）
- **会话持久化格式**：真实 PI 会话格式版本 3、JSONL 会话树（`session-manager.ts` 2066 行）；教学无版本号、无落盘。（第13章 13.1、13.2）
- **外围模块归属**：设置合并、模型 registry/resolver/runtime、auth-storage/runtime-credentials、usage-totals、cache-stats、telemetry、diagnostics、timings、crash-log、evals、package-manager、file-processor/image-*、tool-result-images 均为真实 PI 模块；教学仅留对应抽象或完全不复刻。（第2、8、12、23、28章各小节）
- **v2 复刻范围**：教学 v2 在 v1 基础上新增 compaction、memory、tool_filter、mcp 四个模块，外加 planning 规划扩展示例；真实 PI 三层包为 `packages/ai`（pi-ai）、`packages/agent`（pi-agent）、`packages/coding-agent`（宿主），教学把三层语义压进 `src/mini_pi` 单包，RPC 单独放 `src/rpc`。（第29章 29.1、自测题答案1）
- **关键源码行数（教学工程，便于核对）**：llm.ts 222、agent_loop.ts 648、events.ts 36、agent.ts 232、messages.ts 161、compaction.ts 159、default_tools.ts 150、tools.ts 114、tool_filter.ts 47、memory.ts 88、resources.ts 161、extensions.ts 167、mcp.ts 296、jsonl.ts 54、protocol.ts 57、rpc_server.ts 180、client.ts 273、transport.ts 180、gateway.ts 162、main.ts 81；mock_mcp_server.mjs 96、planning.ts 85、permission-gate.ts 66。真实 PI 对照：agent-session.ts 4673 行、session-manager.ts 2066 行。（各章源码头注、第4章 4.2、第13章 13.1）


<!-- ===== DeepAgents ===== -->
## 21. 文档口径 vs 源码口径（冲突清单）

1. **Loop 是否自研**：常见误解为「DeepAgents 自己实现模型循环」。源码口径：`create_deep_agent` 组装中间件栈后调用 LangChain `create_agent`，底层 LangGraph 图执行；教程裁定以源码为准（前言「版本与事实基线」；第4章）。
2. **默认是否有 write_todos**：直觉常以为框架自带规划工具。源码口径：0.7.37 主栈无 `TodoListMiddleware`，默认工具无 `write_todos`，仅 profile 或调用方自定义中间件加入；裁定以源码为准（第11章）。
3. **MCP 是否在 SDK 核心**：仓库 `libs/code` 大量 MCP 代码易被误读为「DeepAgents 自带 MCP」。源码口径：`libs/deepagents` 核心无 MCP 服务器管理器，CLI/deploy 在 `libs/code` 注册 MCP 服务器，SDK 经普通工具接入；裁定以源码为准（第24章）。
4. **摘要是否删改本次结果**：易误解摘要会删改 `result["messages"]`。源码口径：压缩只作用于下一次模型请求，本次调用返回的仍是原始完整消息；`_summarization_event` 保留原始消息供回放（第9章）。
5. **权限求值顺序**：DeepAgents 为首条命中（first-match-wins），父 deny 排在子 allow 之前先命中；不要与 OpenCode 的 last-match-wins 语义混讲（第13章「进阶追问」）。
6. **子代理是否继承父权限/审批**：易误以为父 `interrupt_on` 与权限自动被子代理继承。源码口径：子代理须在自己规格显式配置 `interrupt_on`；教学版构造子代理未传 `permissions=`，空规则表兜底 allow（第13、14章）。
7. **摘要实现差异**：教学版规则摘要并直接替换状态消息；真实版调用摘要模型、保留回放事件；回放细节不能从 mini 迁移到生产（第28章边界表）。
8. **真实源码规模**：`libs/deepagents` 核心包 57 个 Python 文件、约 3.15 万行；root + backends + middleware 三层约 2.7 万行；全仓含测试与示例共 145 个 `.py`、约 9.8 万行；`graph.py` 共 1046 行，`filesystem.py` 3952 行（前置课四「源码地图讲解」；第1、2章）。


<!-- ===== DSH / Cordis ===== -->
## 21. 文档口径 vs 源码口径（冲突清单）

> 以下逐条列教程明确标出的"文档/旧说法 vs 本版源码"差异；裁定以教程当前源码为准。

1. **审批参数口径（第 8 章 tools.ts）**：旧版 execute 误传原始 `call.arguments` 给 approval 与 `tools/execute`，出现"审批的是 A、执行的是 B"；本版已改为把 `payload.args`（pre-execute 改写后的最终参数）传给审批与执行管线。**裁定：以源码 `execute` 当前实现为准。**
2. **连续压缩旧摘要口径（第 14 章 memory.ts）**：旧实现 `compact` 只筛 user 消息，上一轮"历史摘要："system 消息被丢弃，信息逐轮衰减；本版把已有摘要消息并入新摘要。**裁定：以本版 `compact` 为准。**
3. **retained 字段（第 14 章）**：`compact` 返回 `retained`（最后两条消息），但 AgentLoop 目前只消费 `summary`；文档若把 retained 描述为"已回灌上下文"属夸大。**裁定：retained 为教学演示字段，未接线。**
4. **ProfileLoader 事务性（第 5 章）**：文档直觉上"挂载失败应回滚"；源码当前实现**没有事务回滚**——中途某条 entry 失败，已 push 进局部 disposers 的插件仍激活，调用方拿不到返回数组就无法统一卸载；生产应 try/catch 逆序 dispose 已挂项后再抛错。
5. **路径校验口径（第 13 章 sandbox.ts）**：早期只做 `path.startsWith(root)`，可被 `/workspace-other/a`、`/workspace/../etc/passwd` 绕过；本版已用 `posix.resolve`/`posix.relative` 修复；但符号链接 realpath、大小写不敏感 FS 仍未覆盖。**裁定：策略层修复已落地，OS 级隔离未做。**
6. **FS 枚举校验（第 11 章 fs.ts）**：`list(prefix)` 教学版未做沙箱读检查，read-only 模式仍可枚举；文档若称"枚举同样受沙箱约束"不成立。生产需在 list/glob 层复用读权限检查。
7. **Plan 闸门（第 16 章 planning.ts）**：教程概念上有"计划闸门"，源码中 PlanningService 与 ToolRegistry **未接线**，未批准 Plan 不会拦截工具；真实 DSH 闸门在 pre-execute 检查已批准计划。**裁定：教学版闸门为概念占位。**
8. **Job 终态（第 17 章 jobs.ts）**：源码 `cancel` 可把已 done 任务直接改成 cancelled，历史被改写；生产应拒绝取消终态任务或只记录取消请求。
9. **外部运行时占位（第 20 / 23 章）**：RPCGateway、MCPClientService 只是接缝形状（method/params、ok/result/error），不是 ACP/Codex/Claude Code/真实 MCP 的实现；文档不得把占位当成完整桥接。
10. **RPC 同名方法覆盖（第 24 章 rpc.ts）**：`RPCGateway.register` 对同名方法**直接 set 覆盖、不报错**；后注册者静默替换先注册者，生产应禁止或显式版本化。
11. **Skill 完整性（第 22 章）**：教学版缺目录块、frontmatter 校验、发现路径、加载去重/pinned、policy 屏蔽；文档若按"完整渐进披露"描述需打折扣。
12. **Loop 兜底（第 9 章 loop.ts）**：工具异常已在默认执行器标准化为 isError；若自定义执行器替换默认执行器又抛错，Loop 当前不再外层 catch，属生产加固点。
13. **真实 DSH 版本边界（第 0.1 章）**：教程未在正文锁定 commit；真实包为 rc 系列且 Node 版本要求高于本机 Node 22；mini_dsh `engines.node >=22.6.0`，零依赖可离线。**裁定：版本差异以 reference_packages 与 package.json 声明为准。**


<!-- ===== OpenCode ===== -->
## 21. 文档口径 vs 源码口径（冲突清单）

- RPC 组数：真实 protocol **18 组 endpoint**；教学内核只注册 **17 个方法**（runtime 注释「18 组接口里的最小子集」），demo_03 `endpointGroups` 为 7 组、`methodCount=17`（第3章、0.4）。
- 内置工具计数：第11章正文列 **14 个原生工具**（含 `execute`）+ 4 个 Code Mode 工具，demo_11 `registrySize=18`；第13章叙述称 `nativeToolList` 13 个（把 `execute` 除外的口径）。以注册表快照 18 个、14+4 为教学内核口径。
- MCP 传输：真实支持 local stdio + remote HTTP/SSE；教学内核仅 spawn stdio 子进程，无防抖刷新（第14章）。
- 持久化：真实 SQLite（`session_v2/message/part`，WAL）；教学内核内存 Map + 可选 JSON journal（第6、8章）。
- 权限持久化：真实 always 规则写 SQLite、可分会话/项目/全局域；教学 `saved` 是内存数组，进程消失即失效；WeakMap 关联的子规则天花板不可序列化，持久化需重新 derive（第16章）。
- 模型目录：真实 models.dev 社区目录（缓存 60 分钟刷新 + 网络）；教学 `MODELS_SNAPSHOT` 内嵌 4 provider 6 模型，三级回退里「网络」在教学版被跳过（network:skipped）（第15章）。
- Code Mode 执行器：真实基于 acorn 解释器（`packages/codemode`）；教学用 Node `vm` 模块，`vm.timeout` 只约束同步执行，await 挂起靠外层 `Promise.race` 同时限拒绝（第13章）。
- 技能发现：真实目录含 `skills/`、`.claude/`、`.agents/`；教学正则 `/(\/skills?\/|\/\.claude\/|\/\.agents\/)/`，两者口径一致（第23章）。
- 子代理深度：真实 depth 默认 1；教学 `options.subagentDepth ?? 1`，口径一致（第22章）。
- 前端框架：真实 TUI SolidJS+OpenTUI、Web React/Solid；教学仅事件流 + 教学渲染器，无真实 UI 框架（第27章）。
- Claude 桥接：真实 `plugin/provider/claude-agent` 把 OpenCode 工具经进程内 MCP server 暴露为 `mcp__opencode__<name>`；教学 `buildClaudeAgentEnvelope`/`runClaudeAgentBridge` 模拟外部 agent 回调工具，`allowedTools` 前缀 `mcp__opencode__`（第15章）。


<!-- ===== DeerFlow ===== -->
## 21. 文档口径 vs 源码口径（冲突清单）

1. **桥接续传游标**：教程/教学口径容易把 `Last-Event-ID` 与 `after_seq` 当成同一游标；真实源码口径桥接层只认 `Last-Event-ID`，`after_seq` 属存储层 REST 分页，两层不做取大值合并；mini 为教学在桥接入口把两者取大值合并——写对照表时以真实分层为准（0.3、第 23 章、第 31 章题 7）。
2. **沙箱 `max_active` 口径**：mini Provider 类默认 `max_active=8`，而 `AppConfig` 配置口径为 4（demo_13 显式设 2）；两处数值不同，写作须标明是类默认还是配置值（第 1、13 章）。
3. **turn 预算 vs recursion_limit**：文档/口语易把 `max_turns` 说成图递归上限；源码口径 `max_turns` 是操作员写的代理级“思考+行动”回合策略，须经 `turn_budget.py` 按实际装配链节点数换算成 `recursion_limit`；直接透传会被中间件链深度除一次（子代理链编译七到八个循环节点，`max_turns=150` 实际只买到约 18 回合）（第 19 章）。
4. **检查点模式可否被客户端重配**：文档可能暗示客户端 configurable 键可设 checkpoint 模式；源码口径模式进程启动后冻结，未冻结时 app config 决定、客户端键被忽略；冻结后内部注入键或 app config 必须匹配，违例 fail-closed；快照节奏随行冻结、不可客户端注入（0.2、第 4、29 章）。
5. **MCP 是否等于普通 RPC**：教程裁定 MCP 是面向模型工具发现与调用的 JSON-RPC 2.0 协议层（握手、工具列表、参数 schema、调用、错误回执、会话池），不能描述成“又一个 RPC 框架”（附录 D.2 题 14、第 31 章题 2）。
6. **记忆检索是否向量召回**：mini 用词项重叠打分；真实后端才可插拔向量检索（DeerMem 等支持 query 相关排序）；不能把教学内核说成向量记忆（第 27、31 章）。
7. **图引擎归属**：真实 DeerFlow 是 LangGraph 之上的 Harness + FastAPI Gateway，不是自研图引擎；mini 自实现极简 StateGraph 只是离线教学手段，二者不可混写（附录 E.1、附录 D.1 题 1）。
8. **审批服务故障取向**：口径易错为“审批不可用时放行”；源码口径 fail-closed：审批服务异常统一走拒绝回执，工具不执行（第 25 章）。
9. **版本号性质**：`2.3.0-dev` 是仓库源码声明版本，不代表 PyPI 已发布 2.3.0；教程引用的是锁定 commit 源码，不是发行版 API 文档（附录 B）。
10. **对比侧 DeepAgents 事实边界**：“SDK 核心不含 MCP”不等于完全不能用 MCP（注册在 CLI/deploy 侧，SDK 经 LangChain 工具接入）；“默认没有 write_todos”不等于不支持规划（待办中间件需特定 profile 或显式挂载）；沙箱对比须区分“虚拟文件系统后端”与“命令执行隔离”（第 30 章）。


<!-- ===== Codex CLI ===== -->
## 21. 文档口径 vs 源码口径（冲突清单）

1. **on-failure 审批语义**：教学 `approval.ts:59–60` 把 on-failure 直接映射 auto；真实 OnRequest 语义为先执行、失败 / 越权再升级询问。教程裁定：两套口径分列，面试不要混背（第 20 章；术语卡 AskForApproval）。
2. **断言条数**：README 写「100+ 条」、OUTLINE 写「90+ 条」，附录 D 分文件计数合计 115。裁定：以附录 D 115 为准。
3. **批次并发归属**：教学提供 `executeBatch` Promise.all 批次与 supports_parallel 概念，但未接入 loop；loop 逐个 await，审批挂起阻塞同轮后续。真实 `parallel.rs` 才有 tokio::spawn + 读写锁并发。勿把教学批次并发说成 loop 并发执行（第 13 章）。
4. **MCP 审批 / 策略**：教学 MCP 处理器直接 callTool，无审批门禁、不走 execpolicy；真实有审批门禁。勿把本地工具那套门禁套到教学 MCP 调用上（第 22 章）。
5. **app-server 审批能力**：`capabilities.approvals=true` 仅能力宣告，教学无入站审批 resolve 方法；真实 v2 有 ExecApproval / PatchApproval 回传请求（第 26 章）。
6. **沙箱强度**：教学为 checkWrite / checkRead 路径判定；真实为 OS 内核强制隔离（Seatbelt / Landlock+bwrap / Windows 受限令牌）（第 17 章）。
7. **Code Mode 隔离**：教学 node:vm 同进程；真实独立 gRPC 沙箱进程（第 23 章）。
8. **压缩配对保留**：教学按数组切片折叠，不识别挂起工具调用；真实有成对保留与 pending 保护规则（第 11 章）。
9. **网络通配符**：教学 `*.domain` 只匹配一级子域；真实另支持 `**.domain`、`?` 单字节、IP 字面量（第 18 章）。
10. **配置热重载**：教学在 createMiniCodex 加载后固定，会话内不热更新；真实维护配置层栈并支持重新加载与分层合并（第 19 章）。
11. **子代理消息板**：教学只内存追加、不投递不唤醒；真实 `in_memory.rs` 按会话保存 + `control.rs:145` send_input 投递线程（第 25 章）。
12. **输出截断预算**：教学 demo 80 字符预算；真实 1 MiB 字节上限 + 字节/4 token 折算（第 13、15 章）。
13. **Op 变体数量**：教学六变体；真实几十个（含审批、代理通信、实时会话、动态工具系列）（第 1 章）。
14. **角色模型继承**：教学模型缺省继承父线程；真实 `role.rs` overrides 可覆盖沙箱 / 审批 / 指令；教学未收窄真实 Granular 等审批变体（第 20、25 章）。


<!-- ===== Hermes Agent ===== -->
## 21. 文档口径 vs 源码口径（冲突清单）

> 依据 `docs/source_map.md`「口径对照」表与附录 B TABLE 44；文档与源码冲突时以锁定源码为准，教程两写。

1. **记忆工具动作**：文档口径 `add/replace/remove`；锁定源码 `tools/memory_tool.py:108` 的 `_STORE_ACTIONS` 还含 `patch`（条目内子串替换）与批量 `operations`（全有或全无）。裁定：写「文档三动作 + 源码 patch/批量」；mini 实现 `add/replace/patch/remove`。
2. **`agent.max_turns` 默认**：文档/`agent/AGENTS.md:15` 写 "default 500"；锁定源码 `hermes_cli/config.py:1546` `resolve_turn_limit(raw, default=TURN_LIMIT_UNLIMITED)` 未配置即不限。裁定：两写；mini 为教学取 500。
3. **上下文引擎**：文档称 `context_engine.py`；源码实际是包 `agent/context_engine/`（`contract.py:182` `ContextEngine` ABC）。裁定：写真实包路径。
4. **`skill_commands.py`**：文档称独立文件；源码不存在同名文件，技能命令散在 `hermes_cli/cli_commands_mixin.py`、`tools/skills_tool.py` 等处。裁定：附真实路径。
5. **压缩阈值**：文档称预检 50%、Gateway 轮间 85%；`config_defaults.py:569` `"threshold": 0.50` 确认；85% 属 Gateway hygiene 侧配置（`gateway/run.py` L121–334 一带）。裁定：分别引用，不混为一个阈值。
6. **回调数量**：文档称「8 类回调」；`run_agent.py:253–266` 实际有 20+ 个回调形参。裁定：说明「按职责归并为 8 类」，平台/展示专用形参不计入。
7. **终端后端**：文档/大纲并列 7 种 local/docker/ssh/daytona/modal/singularity/vercel sandbox；`terminal_backends/backends.py` 的 `_ENV_BUILDERS` 内建为 local、docker、modal、daytona、vercel_sandbox、ssh、**device**；singularity 属插件目录注册后端。裁定：写「内建 7 个（含 device）+ 插件注册」。
8. **`delegation.max_iterations`**：文档口径默认 50；`agent/subagents/config.py` `_get_max_iterations()` 走 `resolve_turn_limit`，未配置/0/-1/unlimited 为不限。裁定：两写；mini 取 50。
9. **审批模块**：文档列 `tools/approval.py`、`approval_yolo.py`、`approval_wrappers.py`；三者均为薄 shim，真实流程在 `approval/` 包（`gate.py`、`yolo.py`、`write_approval.py`）。裁定：写「门面在 tools/，实现看 approval/ 包」。
10. **runtime provider**：文档称 `agent/runtime_provider.py` 的 `resolve_runtime_provider`；该文件不存在；实时解析在 `agent/agent_init.py:281` `_resolve_api_mode()`，注册表 `agent/provider_registry.py`，凭据池 `agent/credential_pool/`。裁定：按真实文件锚定；`resolve_runtime_provider` 只作为 mini 教学函数名出现。
