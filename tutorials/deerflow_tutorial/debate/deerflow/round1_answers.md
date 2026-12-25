# DeerFlow 工程化教程 · Round 1 候选者答辩

> 答辩角色：Agent 算法工程师求职者（候选者）
> 核验基线：`bytedance/deer-flow@8466bb9ec06b518a254625ec0c9268ad8aea7ceb`（backend `2.3.0-dev`，`requires-python >=3.12`），真实源码位于本机 `D:\日常办公\harness-tutorial\_refs\deer-flow\backend`；教学内核 `mini_deerflow` 为纯 Python 离线复刻。
> 本轮实测（本机 Windows + PowerShell 7.6.4 + Python 3.13.16）：`python -m unittest discover -s tests -p "test_*.py"` → `Ran 123 tests ... OK`（0 失败 / 0 错误 / 0 跳过）；AST 统计 13 个测试文件、123 个 `test*` 方法、452 条 `assert*()`；`python demos\run_all.py --check` → `32/32 demos passed in 14.13s`；`python scripts\check_includes.py` → 222 个 include 全部可解析。
> 证据纪律：凡标"真实源码"的路径均已在 `_refs\deer-flow\backend` 定位到文件；未逐行核验的细节明确写"未核验"。DeepAgents 侧事实严格区分"本机已核验"与"按教程口径转述"。

---

## A. 面试题作答（Q1–Q15）

### Q1. 架构与单向依赖：为什么 harness 与 app 必须单向依赖？边界在代码里如何验证？

**结论**：harness 是可被多种宿主（CLI、FastAPI 网关、调度器、子代理内嵌）装配的可复用骨架，一旦反向 import app 的路由、鉴权或请求对象，就被绑死到某一种部署形态，独立测试、迁移和裁剪都不再可能；单向边界必须在装配期用有向边清单显式断言，而不是靠代码自觉。

**机制证据**：工程侧 `demos/demo_01_architecture_boundary.py` 产出的快照 `snapshots/demo_01_architecture_boundary.json` 中，`boundary_ok=true`，`dependency_edges` 五条边为 `app→gateway`、`gateway→runtime`、`runtime→tools`、`gateway→memory`、`runtime→sandbox`，全部由 app 侧指向 harness 内部，没有反向边；`config_errors` 记录"gateway.host 默认必须是回环地址；对外暴露需显式配置 ingress"。真实源码侧：`backend/app/gateway/app.py` L1190 是 `FastAPI(` 构造点（app 层装配网关）；`backend/packages/harness/deerflow/agents/__init__.py` L8–L15 的 `__all__` 只导出 `create_deerflow_agent`、`make_lead_agent`、`ThreadState`、`DeltaThreadState`、`SandboxState`、`RuntimeFeatures`、`Next`、`Prev`，包顶层不持有任何 app 对象。讲义对应 `word/content/01_p1.md` 第 1 章（L3）。

**失败路径与取舍**：把鉴权策略、渠道协议、HTTP 响应模型下沉到 harness，或在 harness 节点里直接读 `Request` 对象，都是边界泄漏；配置回环/默认 host 非回环应在装配期 fail-closed，而不是等到运行期才暴露。取舍上，单向依赖牺牲了一部分直接引用便利，换来骨架可独立单测与多宿主复用。

### Q2. ThreadState：字段如何分类？为什么不能全部用覆盖语义？

**结论**：线程状态按通道语义分三类——消息通道按 id 追加/覆盖、累积通道（artifacts、todos、viewed_images、tool_artifacts、delegations 等）合并去重裁剪、单值展示字段（title、summary_text）覆盖；全用覆盖会抹掉累积通道，全用追加会让标题、摘要这类展示字段重复堆积。

**机制证据**：快照 `snapshots/demo_02_thread_state.json` 的 `state_keys` 列出 15 个字段（active_skills、approval_decisions、artifacts、goal、messages、run_id、sandbox、thread_data、title、todos、trace、uploads、usage、user_id、viewed_images）；`message_roles=[system, human, ai, tool, ai]`，`reducer_result` 中 ids `a1/h1/h2`、roles `ai/human/human`，展示了按 id 归并而非整体覆盖。真实源码 `packages/harness/deerflow/agents/thread_state.py` L486 为 `class ThreadState(AgentState)`，L489 可见 `artifacts: Annotated[list[str], merge_artifacts]` 这类显式 reducer 标注。mini 侧 `mini_deerflow/graph.py` 提供 `append_list`、`merge_dict`、`replace` 三种归约函数，节点返回的是"补丁"而非全量状态；归一化在 reducer 层完成，节点不持有全量状态。

**失败路径与取舍**：reducer 必须处理空补丁、重复写入幂等、非法条目、缺省字段不清空等边界。`goal` 与 `todos` 是两条独立通道：todos 回答"还剩哪些步骤"（可多条、逐条勾选），goal 回答"这件事算不算完成"（一个线程同时刻一个 active 目标），清单增长不能误读为目标已达成。

### Q3. 检查点恢复：checkpoint 与消息历史有何不同？interrupt 时 `next` 指向哪里，为什么？fork 是什么语义？

**结论**：checkpoint 是某个 super-step 后的完整线程状态快照（含 `next`、`metadata`、`parent_id`、`step`），消息历史只是 messages 通道的一部分；中断节点尚未完成，`next` 仍指向当前节点，恢复要重跑当前节点并合并 resume 决策；fork 是从某个历史 checkpoint 复制到新 thread，不改动原链。

**机制证据**：快照 `snapshots/demo_04_checkpoint_resume.json` 的 `history` 共 4 条：`cp-000001`(next=prepare, step 0)、`cp-000002`(next=work, step 1)、`cp-000003`(next=finish, step 2)、`cp-000004`(next=null, status=done, step 3)；`resumed_state` 与正常完成态一致（log prepare/work/finish，step done）；`forked_checkpoint` 为 `cp-000008`，`parent_id=cp-000002`，`metadata.forked_from="t-resume/cp-000002"`，fork 复制到新 thread 后原链 `cp-000002` 不被改写。检查点记录 `next`、`metadata`、`parent_id`、`step` 等完整线程状态，区别于 messages 通道内的消息历史。真实源码 `packages/harness/deerflow/runtime/checkpoint_state.py` L116 附近为 `build_state_mutation_graph`；checkpoint channel mode 由 app config 冻结，客户端注入的 configurable 键不能重配进程（模式冻结后快照频率随行，未逐行核验 `checkpoint_mode.py` 细节）。

**失败路径与取舍**：若 `next` 指向后继节点，审批/澄清结果就无处消费。中断状态留在检查点，决策以 resume 载荷注入续跑；恢复语义与正常完成态对齐。取舍上，检查点粒度越细恢复越精确，但存储与重放成本越高。

### Q4. 中间件链：模型调用前到底发生了什么？顺序为什么敏感？

**结论**：默认链把目录/上传注入、沙箱、摘要、标题、待办、看图、澄清、用量、记忆、技能激活、工具输出预算等横切关注点从主循环解耦出来；agent 节点只保留"调模型—路由工具"骨架。顺序敏感是因为多条中间件对同一份请求有先后改写与拦截依赖。

**机制证据**：快照 `snapshots/demo_05_middleware_chain.json` 的 `first_iteration_middlewares` 共 12 个，顺序为 ThreadData → Uploads → Sandbox → Summarization → Title → TodoList → ViewImage → Clarification → TokenUsage → Memory → SkillActivation → ToolOutputBudget；`second_iteration_count=12`，`memory_hits=1`，`uploads_count=1`。mini 侧 `mini_deerflow/agent.py` L290–L304 `default_middlewares()` 按此顺序返回，12 个中间件类定义在 L133–L278；`LoopDetectionMiddleware`（L278）不进默认链。真实源码 `agents/lead_agent/agent.py` L486 为 `build_middlewares(` 装配点。

**失败路径与取舍**：Clarification 排在工具之后就无法在模型发起澄清前拦截；Summarization 排在 Memory 之后会把刚注入的记忆摘要掉；Uploads 放在 SkillActivation 之后会污染技能提示。中间件分模型前改写请求与包裹工具调用前后两类，trace 记录每条命中明细。代价是顺序耦合与隐式状态依赖，所以需要 assembly descriptor 与 trace 作为可观测手段。

### Q5. 模型工厂与 fallback：多供应商如何解析？降级授权与 retryable 如何裁决？

**结论**：工厂按名称解析 provider/模型/参数，带 schema 与凭据合法性校验；fallback 链在配置层解析成有序序列。瞬时/可重试错误沿链降级到下一个模型；非可重试错误（如 `auth_failed`，`retryable=false`）直接上抛，不沿链重试；校验期失败在装配期暴露。

**机制证据**：快照 `snapshots/demo_07_model_factory.json` 的 `attempts`：primary `rate_limited`（ok=false）→ fallback（ok=true），`fallback_output="fallback 应答"`；`non_retryable_error={code:"auth_failed", message:"凭据无效", retryable:false}`；`validation_errors` 两条：`bad-fallback: fallback 未注册 ghost-model`、`openai-x: 可疑的凭据环境变量名 MY_SECRET_TOKEN`。mini 侧 `mini_deerflow/models.py` 含 `ScriptedChatModel`、`FallbackChatModel`、`ModelSpec`；真实源码 `models/factory.py` L621 `create_chat_model`、`models/fallbacks.py` L51 `class ModelFallback`、L149 `resolve_model_fallbacks(`，三处锚点均已定位。

**失败路径与取舍**：未知 fallback 模型、可疑凭据环境变量名进入 `validation_errors`，在装配期而非首轮调用时暴露。mini 用脚本化模型保证离线确定性，不接真实供应商；真实层 fallback 解析带授权范围判定（授权范围细节未逐行核验）。取舍：沿链重试提高可用性，但必须用 retryable 标记避免对确定性错误做无效重试。

### Q6. 上下文工程：预算超了怎么压？摘要消息为什么用 system 角色占位？工具输出如何裁剪？

**结论**：压缩作用在"模型视图"，持久化历史消息不删，只有进入 `model_messages` 的才被压缩；预算内 no-op，超预算才摘要较早消息；摘要以 `SystemMessage`（`metadata.kind=compaction_summary`）占位；工具输出按头尾预算裁剪并记录元数据。

**机制证据**：快照 `snapshots/demo_08_context_compaction.json`：`before_tokens=326`、`after_tokens=285`、`dropped_messages=4`、`kept_messages=3`、`kept_roles=[system, ai, tool, human]`；`truncated_info` 为 `original_chars=300`、`kept_chars=189`、`omitted_chars=140`、`truncated=true`；摘要文本注明"原始内容不在上下文中；需要时请重新查询"。mini 侧 `mini_deerflow/context.py` 含 `ContextBudget`、`ContextCompactor.compact`、`clip_tool_message`、`truncate_tool_output`。真实源码 `runtime/context_compaction.py`、`agents/middlewares/summarization_middleware.py` L129–L200（文件已定位，摘要占位角色的字段名未逐行核验）。

**失败路径与取舍**：用 system 角色是因为注入的是运行时上下文元信息，不是用户/助手历史发言。风险：只裁最新回合、或把已卸载内容当仍在上下文，会让模型凭摘要补全细节；生产还可考虑工具结果卸载、历史落盘按需召回。压缩报告进状态可观测，kept_roles 保留四类角色。

### Q7. 工具注册：三类来源如何合并？deferred 工具与签名哈希解决什么？

**结论**：内置（builtin）、配置（configured）、MCP 三类来源合并，每条记录来源、参数 schema、是否 deferred、是否需审批、描述与 handler；注册表按名去重，重复注册默认报错，显式 `replace=True` 才覆盖；deferred 工具不进默认 schema，只经检索暴露；签名哈希判断工具集是否变化，支撑装配 descriptor 稳定性判断。

**机制证据**：快照 `snapshots/demo_11_tool_registry.json`：`by_source.builtin=[calculator, echo, search_notes]`、`configured=[notes_writer]`，`default_names=[calculator, echo, notes_writer]`；`deferred_search` 为 `search_notes`（score 1，"延迟发现，默认不暴露给模型"）；`hash_a=hash_b=06097e760be7`，`hash_equal=true`。另一快照 `demo_06_lead_assembly.json` 中 deferred 的 `notes_search` 来源标记为 `mcp`，签名哈希 `7ec2d690cc86`。MCP 工具命名带 server 前缀，见 `demo_16` 适配器 `mcp__notes__notes_search`。mini 侧 `mini_deerflow/tools.py` L137 `register(tool, *, replace=False)`：L138–L139 同名且未显式 `replace=True` 时 `raise ValueError("工具重复注册：…")`。真实源码 `tools/tools.py` L163 `get_available_tools(`。

**失败路径与取舍**：每条注册记录保留来源、参数 schema、是否 deferred、是否需审批、描述与 handler，来源元数据用于排障与分组。同名冲突不替换、延迟工具被误当默认工具，都是装配期要暴露的问题；deferred 工具只经关键词检索（demo_11 `search_notes` score 1）按需暴露，降低上下文占用与提示注入面，代价是多一次检索往返。

### Q8. 工具执行语义：参数校验失败与 handler 异常有何不同？幂等回执与审批拒绝缓存解决什么？

**结论**：参数校验失败是 `invalid_arguments`（缺必填、类型不符、多余字段），不执行 handler；handler 的 `ToolError` 保留原错误码，普通异常统一包装为执行错误。两类都转成工具失败结果回模型，不让图崩溃；幂等回执让同一 call_id 重复提交只执行一次并返回首次结果；审批拒绝同样写入回执缓存，防止后续补 approved 绕过首次拒绝。

**机制证据**：快照 `snapshots/demo_12_tool_semantics.json` 的 `cases`：missing_required/type_mismatch/extra_field 均 `invalid_arguments`，另含 `division_by_zero`、`tool_not_found`、`approval_required` 两条；`receipt_ids=[apr-1, idem-1]`；`idem-1` 第二次 `cached=true`，`apr-1` 第二次 `cached=true`，`approval_denial_cached=true`。mini 侧 `mini_deerflow/tools.py` L26 `ToolValidationError`（code `invalid_arguments`，不执行 handler）、L31 `ToolNotFoundError`（code `tool_not_found`）、L203 审批门错误码 `"approval_required" if approval is None else "approval_denied"`、L205 `retryable=False`、L235 普通异常包装为 `tool_execution_failed`、L273 `division_by_zero`；子代理越权码 `tool_not_allowed` 见 `mini_deerflow/subagents.py` L203–L209。真实源码 `agents/middlewares/tool_error_handling_middleware.py`、`tool_receipt_middleware.py`（均已定位）。

**失败路径与取舍**：审批语义绑定"具体这次 action fingerprint"（工具名+参数+call_id），通过后再执行同参数必须用新 call_id 重新审批。区分 retryable：可重试允许 fallback/换参，不可重试直接暴露避免死循环。

### Q9. 沙箱：Provider/租约如何工作？虚拟路径与 shell 边界各防什么？

**结论**：Provider 按 thread 获取/复用沙箱实例并管容量；租约是对外引用计数句柄：acquire refcount+1、release -1，归 0 才真正释放；同 thread 多 run 并行共享沙箱但互不销毁。路径层折叠 `..` 后判定是否落在挂载根内；shell 层禁止串联/替换/重定向元字符并在白名单内执行。

**机制证据**：快照 `snapshots/demo_13_sandbox_lease.json`：`acquire_log` 中 `lease-0001` 首次 refcount 1（reused=false）、第二次 refcount 2（reused=true），`lease-0002` refcount 1；`capacity_error` 为 `SandboxCapacityError` "沙箱池已满：2/2"；`traversal_error` 为 `SandboxPathError` "路径越界或未挂载：../../etc/passwd"；`readonly_error` 为 `SandboxPathError` "只读挂载，禁止写入：/mnt/skills/evil.md"；`released_after_first_decrement=false`、`sandbox_released=true`。挂载根为 `/mnt/user-data/{workspace,uploads,outputs}` 与只读根 `/mnt/skills`。`demo_14_virtual_shell.json`：`history_count=9`，未知命令 `frobnicate payload` exit 127，白名单 `cat, cd, echo, grep, head, ls, mkdir, pwd, rm, wc, write`，`security_error` 为 `ShellSecurityError` "命令包含被禁止的 shell 元字符：;"；被禁元字符含 `;`、`|`、反引号、`$(...)`、`&>`。真实源码 `sandbox/sandbox_provider.py`、`lease.py`、`command_scope.py`、`path_patterns.py`（文件已定位，行号未逐行核验）。

**失败路径与取舍**：已存在 thread 的租约复用不占新容量；同 thread 多 run 并行共享同一沙箱但互不销毁，只有 refcount 归 0 才真正释放。审批中断时不能 release 租约——恢复还要用同一沙箱与文件；纯字符串黑名单不够，生产隔离靠容器/虚拟机 + 最小挂载 + 受限网络 + 资源限额。

### Q10. Skills 渐进披露：分几步？为什么不把全部 SKILL.md 塞进上下文？

**结论**：三段渐进：发现阶段只把 name+description 放进目录（`skills_catalog`）；需要时 `view` 读 SKILL.md 全文；`activate` 后才把规则纳入上下文并开放对应 `allowed-tools`。按需加载把 token 成本、注意力稀释、提示注入面都随文本量压下来。

**机制证据**：快照 `snapshots/demo_15_skills_progressive.json`：`catalog_prompt` 仅含 data-audit、research-brief 两条；`viewed` 为 research-brief；`activation` 为 name `research-brief`、version `1.2.0`、`allowed_tools=[web_search, read_file, write_file]`，instructions 为三条研究简报规则；`agent_active_skills=[research-brief]`；`stats` 为 `catalog_tokens=54`、`full_body_tokens=132`、`saved_tokens=78`（目录 54 token vs 全文 132 token，省 78）。frontmatter 解析名称、版本、描述与允许工具；斜杠命令（如 `/research-brief`）激活对应技能并写入 `active_skills`。真实源码 `skills/parser.py`、`skills/catalog.py`（文件已定位）。

**失败路径与取舍**：技能投影未完成时工具看到的技能视图不完整；装配层在技能加载异常时记录并上抛，不静默装出一个缺技能的 agent。三段式（目录 → view → activate）让 token 成本、注意力稀释、提示注入面都随文本量下降：demo_15 目录仅 54 token，而两份技能全文合计 132 token，按需加载省 78 token；代价是多一次目录检索与按需读取。

### Q11. MCP：协议握手边界是什么？会话池为什么按 server+scope+loop+ownership 成键？

**结论**：握手先发 `initialize`（protocolVersion、capabilities、clientInfo），回 serverInfo/capabilities，再发 `notifications/initialized`，之后才能 `tools/list`、`tools/call`、`resources/list`。会话池成键含 `(server_name, scope_key, owning_loop, ownership_domain)`，防止跨用户串会话、跨 loop 复用连接；不每次新建 stdio，是因为进程启动与握手昂贵且部分 server 保存会话态。

**机制证据**：快照 `demo_16_mcp_stdio.json`：`protocol_error.code=-32600`、message "调用 tools/list 前必须先 initialize"；`unknown_tool_error.code=-32602` "Unknown tool: no_such_tool"；`transport_counts.c2s=9/s2c=8`；`server_info.name=notes`、version 0.2.0；适配器名 `mcp__notes__notes_search`。`demo_17_mcp_session_pool.json`：`events` 为 created/reused(refcount 2)/reused(refcount 1)/evicted/created/reused；`final_sessions` 一条（initialized=true，refcount 1）；`timeout_result={code:"mcp_timeout", message:"tools/call slow_task 需要 2.0s，超过 timeout=0.5s", retryable:true}`；`registered_tools` 四个。握手帧顺序为 `initialize` 交换 protocolVersion/capabilities/clientInfo → 回 serverInfo/capabilities → `notifications/initialized` → 才可 `tools/list`、`tools/call`、`resources/list`。mini 侧 `mini_deerflow/mcp.py`：L30 `-32001` 超时、L35 `-32600`、L85 `-32600 Invalid Request`、L99 `-32002 Server not initialized`、L116 `-32602`、L128 `-32601`；L196–L197/L201–L202 为 client 守卫；L217 限定名 `mcp__{server}__{tool}`；L265 `class MCPSessionPool`。真实源码 `mcp/client.py` L32、`mcp/session_pool.py` L106 `StaleMCPBindingError`、L213 `MCPSessionPool`（docstring 明确四元组键）、L556 `get_session(`。注意：mini 池当前只按 `server_name` 成键（`mcp.py` L295 `acquire(server_name)`），四元组键是真实源码口径，两者不可混为一谈。

**失败路径与取舍**：四元组键把不同用户 scope、不同事件循环、不同归属域的连接隔离开，防止跨用户串会话、跨 loop 复用已失效连接；池内 inflight 合并并发 acquire、OrderedDict LRU 淘汰、idle 超时淘汰、binding fingerprint 防 ABA（真实层细节未逐行核验）。超时错误 `retryable=true`，可沿工具/模型层重试；MCP 工具再被适配成 Harness 统一 Tool，命名带 server 前缀。

### Q12. 子代理：预算限制哪些维度？验收契约为什么不能只靠 LLM 自评？

**结论**：预算维度包括并发数 `max_concurrent`、总数 `max_total`、单个 `max_turns`、超时 `timeout`、取消令牌、token/模型消耗；mini 超预算返回明确教学状态字面量（`rejected`/`budget_exhausted`/`timeout`/`cancelled`，见 `mini_deerflow/subagents.py` L6 状态机注释），不静默截断；真实源码不设 `budget_exhausted` 这一状态枚举，预算触顶按"有无可用部分产出"拆成 `completed`（带 `stop_reason`）或 `failed`（带 `stop_reason`）。验收契约先走确定性检查（必需段落、非空、长度、JSON 合法、CSV 列、文件存在、测试锚定），不可代码判定的项记 `checked=False`/UNVERIFIED，绝不静默判通过。

**机制证据**：快照 `demo_19_subagent_budget.json`：`max_concurrent_exceeded` 与 `max_total_exceeded` 两条 `status=rejected, turns=0`；`max_turns_exhausted` → `status=budget_exhausted, turns=3`；另有 cancelled、timeout；预算基线 `max_concurrent=1/max_total=2/default_max_turns=3`。`demo_20_subagent_contract.json`：`bad_contract` 六条违规（status=budget_exhausted 不可进父上下文、output 为空、长度 0<10、缺必需段落 结论/证据/待核验），`good_contract.ok=true`；`bad_result.status=budget_exhausted`、error `max_turns_exhausted`；基线 `max_concurrent=1/max_total=4`。mini 侧 `mini_deerflow/subagents.py` L146–L159 准入先总数后并发、L159 `total_started += 1`、L160 `active.add`、L243 `active.discard`（finally 释放）、L278–L289 契约检查、L231 `budget_exhausted`。

真实源码补证（`packages/harness/deerflow/`，commit `8466bb9`）：
- **叶子词表（`subagents/acceptance_checks.py`）**：L291–L295 `AcceptanceLeaf(TypedDict)` 字段为 `criterion/family/checked:bool/holds:bool/detail`，`holds` 注释明示"checked AND 条件成立；unchecked 时恒 False"；L299–L304 `AcceptanceVerdict` 字段 `leaves/unchecked:list[str]/all_hold`。L56–L57 词表分层：叶子布尔只允许 `checked`/`holds`，`satisfied`/`verified`/`passed` 这类强正面词留给运行时硬门，禁止叶子使用。L53–L54 与 L2360 不可代码判定的族 `undecidable` 一律 `checked=False, holds=False`，detail 为 "not deterministically checkable"；L27/L39 路径越界或大小无法探测时降级 UNVERIFIED，不假设跨沙箱可达。L2369–L2370 汇总：`unchecked` 收集未 checked 条目，`all_hold=all(checked and holds)`。渲染层 L2477–L2482：未 checked 标 `UNVERIFIED`，holds 标 `holds`，否则 `does not hold`；L2489–L2498 按 holds/does_not_hold/unverified 三类计数。测试摘要归类 `summarize_test_output` L2187 返回 `Literal["passed","failed","unverified"]`，L2212–L2214 仅在命中正向形态且非零用例时才 `passed`，否则 `unverified`；持久化回读侧 L2426 `validate_acceptance_verdict` 做结构校验，不信任外部dict。
- **状态与预算映射（`subagents/status_contract.py` + `subagents/executor.py`）**：`status_contract.py` L69–L88 状态枚举仅 `completed/failed/cancelled/timed_out/polling_timed_out`，L93 停因枚举 `token_capped/turn_capped/loop_capped/model_length_capped/model_stream_interrupted`，L118 只有 `completed` 属结果承载状态。全仓 grep `budget_exhausted` 仅命中 `community/e2b_sandbox` 的沙箱额度统计，子代理状态通道无此字面量。`executor.py` L2289–L2298：`GraphRecursionError`（turn 预算触顶）路由到 additive `stop_reason` 通道而非新状态值；L2310 停因取守卫原因或默认 `turn_capped`；L2339–L2346 有可用部分产出 → `COMPLETED` + `stop_reason`，L2347–L2353 无可用产出 → `FAILED` + `stop_reason`。`config.py`/`capacity.py`/`turn_budget.py` 文件已定位，本轮未逐行读其阈值判定细节。

**失败路径与取舍**：`max_turns` 不能直传 `recursion_limit`：后者数超步，中间件钩子也编译成节点，直传会把预算除以中间件链深度。`budget_exhausted` 且无可用输出不能进父上下文；父子隔离，父状态只保留相关性与结构化结果，委派用 `execution_id`↔`tool_call_id` 关联，子代理事件带独立 namespace。

### Q13. 事件存储与 SSE：seq 契约是什么？断线如何续传？落后到缓冲外会发生什么？

**结论**：run 内 seq 严格连续递增、不跳号重号；`after_seq` 取"大于"游标（`seq > after_seq`）；断档显式抛错，不补零重排。SSE 帧 `id`/`event`/`data` 三行，`id` 即事件 seq，对应 `Last-Event-ID` 续传。游标分两层：mini 侧 `runtime.py` L297 把 `after_seq` 与解析后的 `Last-Event-ID` 取 `max()` 作起始游标、L299–L300 按 `limit` 裁剪；真实源码把两者分开——SSE 桥接层只认 `Last-Event-ID` 游标，`after_seq` 是事件存储层 REST 分页游标，两层不做 `max()` 合并。订阅方落后到保留缓冲之外，桥接层抛 `StreamGap`，给出请求游标与最早/最新可用边界，不补发残缺历史伪装完整回放。

**机制证据**：快照 `demo_22_run_event_store.json`：`count=8`，`replay_after_2` 共 6 条，`gap_error="ValueError: 事件 seq 必须连续：期望 2，得到 3"`；`types` 八条。`demo_23_stream_bridge.json`：`parsed` 8 帧，`resumed_seqs=[4,5,6,7,8]`，`values_count=3`，`first_frame` 为 `id: 1\nevent: run.created\ndata: {...}`。mini 侧 `mini_deerflow/runtime.py` L97–L100 校验 seq 连续（期望 `current`、得到 `event.seq` 不符即抛 `ValueError`）、L104–L105 `list(after_seq)` 取 `seq > after_seq`、L281–L287 `parse_last_event_id` 解析 SSE 头、L293–L300 游标取大与 limit 裁剪。

真实源码补证（`packages/harness/deerflow/`，commit `8466bb9`）：
- **seq 契约与隔离（`runtime/events/store/base.py`）**：L83 `RunEventStore` ABC，docstring L88 承诺"同一 thread 内 seq 严格递增"，L95–L97 承诺可变输入与返回记录（含嵌套 content/metadata）与存储态隔离。L101–L116 `put` 返回脱钩快照；L118–L124 `put_batch` 供 RunJournal 刷缓冲使用；L127–L139 `put_if_absent` 签名返回 `(record, created)` 元组。L170/L177、L263/L270–L271、L284/L290–L295：`after_seq` 为排他前向游标（`seq > after_seq`），与 `before_seq` 同框时窗口为 `after_seq < seq < before_seq`，配合 `limit` 分页。
- **桥接游标与 Gap（`runtime/stream_bridge/`）**：`base.py` L21–L34 `StreamEvent`（`id/event/data`，`id` 单调递增作 SSE `id` 支撑 Last-Event-ID）；L37–L50 `StreamGap` 三字段 `requested_event_id/earliest_available_event_id/latest_available_event_id`。内存实现 `memory.py` L97–L126 `_resolve_start_offset`：L101–L104 空游标或恰为已驱逐尾 id 回到保留起点；L115–L116 游标低于水位线判 `StreamGap`；L117–L119 用 `seq - start_offset` 定位并校验 id 一致后返回下一偏移；L121–L126 未命中保留缓冲时回退最早保留事件。Redis 实现 `redis.py` L813–L828 `_resolve_start_stream_id` 同构解析游标，L850–L861 `subscribe` 只接收 `last_event_id`。HTTP 层 `app/gateway/services.py` L3848 从 `Last-Event-ID` 头取游标、L3877 仅把 `last_event_id` 传入 `bridge.subscribe`；`after_seq` 仅出现在 REST 消息分页（`app/gateway/routers/runs.py` L104/L109/L122、`pagination.py` L6–L12）。
- **Journal 批刷与 loop 边界（`runtime/journal.py`）**：L326 `class RunJournal(BaseCallbackHandler)`；L333 `deerflow_loop_bound = True`（子代理可在另一线程的常驻 loop 跑，隔离上下文拷贝器不继承本处理器）；L339 `run_inline = True`（回调只改内存态或排异步 IO，串行化并行工具调用的变更）；L349 `flush_threshold: int = 20`、L351 `progress_flush_interval: float = 5.0`、L372/L374 落字段、L381 `self._buffer: list[dict]`。L1272–L1278 `_put` 追加缓冲并在达到阈值 `_flush_sync`；L1280–L1301 `_flush_sync` 拷贝缓冲、清空后启动写任务，失败批次回灌缓冲；L1823 `flush()` 在 worker finally 块强制排空；L1903–L1914 `_flush_locked` 按阈值分批排空，隔离/未知结局批次拒绝落定。

**失败路径与取舍**：`put`/`put_batch`/列表返回的嵌套内容与元数据都与存储脱钩（store/base.py L95–L97、L114–L115、L182–L183）。`put_if_absent` 是终态回执的持久化幂等原语：L127–L139 签名返回 `(record, created)`，L140–L146 说明检查与写必须和同 thread 普通写入串行，worker 崩溃后恢复路径可安全重试；L138 可选 `lifecycle_guard` 在存储删除同一变更栅栏内求值，判否抛 `RunEventLifecycleRejected` 不写库。mini 无 category 分离与批量/幂等原语，这一差异按教程对照表口径。心跳间隔在构造期校验：`stream_bridge/base.py` L86–L89 `_validate_heartbeat_interval` 先判布尔、再判数值与有限性、再判上下界，非法即 `ValueError`。值快照尾部淘汰、事件流不可丢、值流可淘汰为 mini 演示口径；真实层内存/Redis 保留缓冲边界见 `memory.py` L147–L151 与 `redis.py` L830–L848 快照读，未逐行核对各后端淘汰策略。

### Q14. HITL 审批与安全信任边界：审批为什么 fail-closed？身份上下文为什么不能信客户端？

**结论**：审批链路为模型发起调用 → 工具节点策略检查 → 产出 pending 请求 → 图挂起（`interrupted`）→ 人工批准/拒绝 → resume 注入决策表 → approved 才执行、denied 返不可重试错误。审批服务不可用时走拒绝回执而非放行；`GraphBubbleUp`（interrupt 冒泡）必须向上传播不能被吞，其余异常收敛为拒绝回执。身份上下文以服务端已认证身份为准，无条件清除客户端身份键后重盖。

**机制证据**：快照 `demo_25_approval_hitl.json`：`approved.approval_counts={approved:1, denied:1}`，`pending_request.status=pending`（request_id `apr-0001`、tool_call_id `tc-mail-1`）；`denied.tool_message.content={"code":"approval_denied", "message":"用户拒绝执行工具 send_email", "retryable":false}`，`is_error=true`；两路径 `run_status=interrupted` → `resume_status=completed`。`demo_26_security_boundary.json`：`client_sanitized.dropped` 7 项、`internal_sanitized.dropped` 2 项；`injection_rules` 四组（中英 override/system_probe、exfiltration、普通请求无命中）；`neutralized` 为 `&lt;project&gt;...`；`redact_count=3`；`sandbox_errors` 三条（路径穿越、只读根、shell 元字符）；`upload_checks` 五条。真实源码 `approvals/middleware.py` L60 `ToolApprovalMiddleware`、L253–L279 `awrap_tool_call`（`GraphBubbleUp: raise`，其余 `except Exception` 返回 denial）；`approvals/protocol.py` L6 `approval_responses`；`runtime/user_context.py` L43 `CurrentUser`；`agents/middlewares/input_sanitization_middleware.py`。mini 侧 `mini_deerflow/security.py` 含 `sanitize_run_context`、`detect_prompt_injection`、`neutralize_untrusted`、`redact_secrets`、`check_upload_path`。

**失败路径与取舍**：拒绝回执 `code=approval_denied, retryable=false`：拒绝是确定性策略决定，重试不改变裁决；终态请求（approved/denied/expired）不可再决策，决策人与原因入审计。`internal_caller` 只能进程内受信通道传入，不能做成 HTTP header。输入护栏覆盖整段对话而非只扫最新一回合，线程状态保留原文，转换是请求作用域；密钥按前缀脱敏计数。

### Q15. 对比 DeepAgents 与求职表达：哪些是已核实事实？哪些是红线？

**结论**：本机已核验基线为 deepagents `0.7.37`，`create_deep_agent` 组装中间件栈后交 LangChain `create_agent` + LangGraph，本身不自研 loop；SDK 核心不内置 MCP；默认主栈无 `write_todos`/TodoListMiddleware；FilesystemBackend/StateBackend 偏虚拟文件系统，命令执行隔离取决于外接后端。对比九维、六维评分是 1–5 教学判断，不是基准测试/性能排名。

**机制证据**：快照 `demo_30_compare_deepagents.json`：`baseline` 记录 `deepagents==0.7.37`、runtime `LangChain create_agent + LangGraph`；deerflow 侧 commit `8466bb9ec06b518a254625ec0c9268ad8aea7ceb`、backend `2.3.0-dev`、Python `>=3.12`；`rows` 九行（定位/执行底座/装配边界/沙箱与工具执行/子代理/MCP/服务面与渠道/学习曲线与可裁剪性/求职叙事）；`scores` 六维（MCP 托管、子代理运行时、学习曲线、嵌入轻量性、平台服务、沙箱隔离）；`verdict` 场景化选型不排名。mini 侧 `mini_deerflow/compare.py` L10–L91 为对比表与基线。本机额外核验（非 `_refs` 镜像）：兄弟工程 `deepagents_tutorial\.venv\Lib\site-packages\deepagents`，`_version.py` `__version__="0.7.37"`；`graph.py` L12 导入 `create_agent`、L1024 调用、L1028 传 `middleware=deepagent_middleware`；`TodoListMiddleware` 仅 `profiles/harness/_openai_codex.py` L19 导入、L77 实例化；包内 `.py` 仅 `middleware/skills.py` L180/L194 注释提及 MCP，无 MCP 客户端/传输代码。

**失败路径与取舍（红线）**：不把 DeerFlow 说成自研 LangGraph；不把 MCP 说成普通 RPC；不把审批说成一个 `if`；不夸大 mini 与生产等价；未读源码的类名/方法名不写进对比表。作品证据可回溯：综合案例 `cp-000007`、34 条事件、usage 707 input / 16 output（快照 `demo_29` 实测一致）。表达结构：定位 → 链路 → 取舍 → 证据，每个机制配一条取舍（隔离强度 vs 运维成本、检查点粒度 vs 重放成本、中断粒度 vs 交互次数）。

---

## B. 对初审问题清单的回应

> 核验口径：以下结论均基于本轮当前工程文件实测。题干中"初审时状态"与"当前磁盘状态"不一致处，已给出实际命令输出或源码行作为反证。

### P0-01 求职材料中测试数量写成 158，实测为 123（四处，事实错误）

**结论：不认同（题干所述事实错误在当前工程已不存在，疑似已修复）。**

**核验证据**：
- 实测命令：`python -m unittest discover -s tests -p "test_*.py"` → `Ran 123 tests in 0.151s` / `OK`；AST 统计 13 个测试文件、123 个 `test*` 方法、452 条 `assert*()`。
- 全工程检索 `158`：`Select-String -Path "word/content/*.md","README.md","docs/*.md" -Pattern "158"` 唯一命中为 `word/content/03_p3.md` L427 的行号区间 `L149–L158`，与测试数量无关。
- 题干点名的四处当前文本均为 123：`word/content/06_p6.md` L479（"123 项 unittest 全部通过"）、L502（"123 项单元测试全绿"）、L626（"123 项 unittest 全部通过"）、L632（"123 项测试"）；与 `README.md` L131（"123 个" test method）、L132（"452 条"断言）、L133（`Ran 123 tests ... OK`）、`word/content/07_appendix.md` L37（"13 个测试文件、123 个 test method、452 条 assert*"）、L44（断言数量 452）一致。
- 若后续回归该问题，修复落点仍按题干口径：四处统一写"123 个 unittest / 123 项测试"，引用断言数用"452 条 assert"，改完重跑 unittest 与 `check_includes.py` 复核。

### P1-01 `GoalState` 源码定位文件标错（术语卡契约不一致）

**结论：不认同（当前已修复）。**

**核验证据**：
- `word/content/02_p2.md` L427 当前术语卡为："真实 TypedDict `agents/goal_state.py` L23–L33；构造器 `build_goal_state` 在 `runtime/goal.py` L121–L134"，与题干要求的改法一致。
- 真实源码核验：`packages/harness/deerflow/agents/goal_state.py` L23 `class GoalState(TypedDict)`，字段 `objective/status/created_at/updated_at/continuation_count/max_continuations/no_progress_count/max_no_progress_continuations/last_evaluation/last_batch_wakeup_run_id`（L23–L33，共 47 行文件）。`runtime/goal.py` L121–L134 为构造器（文件存在；构造器函数名未逐行复核）。
- 残留提醒：题干原口径把 `runtime/goal.py` L121–L134 当成状态结构定义位置，这一归位在当前术语卡中已纠正。

### P1-02 demo_18 越权回执的错误码未进入快照，观察点无法用快照核对

**结论：不认同（当前快照已序列化 `code`/`retryable`，题干所述缺口已闭合）。**

**核验证据**：
- 当前快照 `snapshots/demo_18_subagent_delegate.json`（3421 字节）`forbidden_case.rejected_tool_results[0]` 为：`call_id=call-echo-x`、`code=tool_not_allowed`、`retryable=false`、`ok=false`、`tool=echo`、`type=subagent.tool_result`，错误码可由快照核对。
- 源码链路：`mini_deerflow/subagents.py` L203–L209 用 `ToolResult.fail({"code":"tool_not_allowed", ..., "retryable": False})`；L217–L219 在失败且带 error 时把 `code`/`retryable` 挂到事件字典；`mini_deerflow/tools.py` L47–L49 `ToolResult.fail` 保留 dict 载荷。
- 正文 `word/content/04_p4.md` L89 观察点仍写"错误码路径为 `tool_not_allowed`"，当前与快照一致，无需再改表述。
- 反证命令：`Get-Content snapshots\demo_18_subagent_delegate.json -Raw | ConvertFrom-Json` 可直接读出 `code=tool_not_allowed`。

### P1-03 `snapshots/INDEX.json` 在工程内不存在，但 README 与附录多处声称随工程存在

**结论：部分认同（文件当前已生成；残留问题是文档未标注它为"生成产物、不交付"）。**

**核验证据**：
- 当前实测：`Test-Path snapshots\INDEX.json` = `True`；`snapshots\` 下共 33 个 JSON（32 份 demo 快照 + `INDEX.json`），INDEX schema `deerflow-snapshot-index/v1`，count 32，entries 含 demo/snapshot/schema/bytes。
- 生成链路：`scripts/update_snapshots.py` 末尾写 INDEX；`scripts/acceptance.py` L40 显式排除 `INDEX.json`；`scripts/build_zip.py` 的 `INCLUDE_DIRS` 含 `snapshots`，未排除 INDEX（即打包时若 INDEX 存在会被一起进 zip）。
- 文档现状：`README.md` L43 目录树写"32 份 JSON 快照 + INDEX.json"；L82 写"逐 demo 刷新并生成 snapshots\INDEX.json"；`word/content/07_appendix.md` L22、L42（"INDEX.json 不计入"）、L148（"生成的清单…不计入 32 份快照"）。附录已说明 INDEX 是生成清单，但 README 目录树未标注"由 `update_snapshots.py` 生成、不随源码 zip 交付"。
- 修复落点（残留）：① `README.md` L43 目录树给 INDEX.json 加注"（生成产物，不交付）"；② 或在 `scripts/build_zip.py` 与 `acceptance.py` 中显式排除 `INDEX.json`，使文档、目录、脚本三者口径一致。

### P1-04 DeepAgents 三条"已核实"事实在本环境无本地源码可回查，缺核验出处

**结论：部分认同（题干"本机无包可回查"的前提与当前事实不符；三条断言已在兄弟工程 venv 安装包核验，仅证据路径非 `_refs` 镜像，措辞需收紧）。**

**核验证据（本机已核验，路径 `deepagents_tutorial\.venv\Lib\site-packages\deepagents`，版本 `_version.py` `__version__="0.7.37"`）**：
1. 不自研 loop：`graph.py` L12 `from langchain.agents import AgentState, create_agent`；L1024 `return create_agent(`；L1028 `middleware=deepagent_middleware`。
2. SDK 核心不含 MCP：全包 `.py` 仅 `middleware/skills.py` L180、L194 两处注释出现 "MCP"（"generated MCP tool names"、"Linear MCP connection"），无 MCP client/transport 代码。
3. 默认主栈无 `write_todos`/TodoListMiddleware：全包检索 `TodoListMiddleware` 仅命中 `profiles/harness/_openai_codex.py` L19（导入）、L77（`middleware=[TodoListMiddleware()]`），不在 `graph.py` 默认主栈。
- 教程 `word/content/06_p6.md` L367 已记录复核日期 2026-12-24 与证据路径（"同机兄弟工程安装包，不是 `_refs` 源码镜像"）；L378、L408、L461、L469、L613、L628 同口径。
- 与题干分歧点：题干称"`_refs` 下无 deepagents 源码或发布包，本机无法对照回查"——`_refs` 目录确无 deepagents，但兄弟工程 venv 安装包可回查；题干建议"补充核验证据或降级为待核验"，前半句已被教程 L367 满足，后半句仅需在对比表标注核验日期与来源。
- 残留风险（建议组织者跟进）：① "包内 `.py` 无 MCP 引用"措辞应收紧为"无 MCP 集成代码，仅注释提及"；② 证据来自 wheel/site-packages 而非源码镜像，若面试背调要求源码级定位，建议在 `_refs` 补一份 0.7.37 源码或 release note 链接。

### P1-05 MCP 未初始化错误码口径分层不清：client 守卫与 server 未初始化被混为一谈

**结论：不认同（当前术语卡、观察点、附录 D 均已分层写明）。**

**核验证据**：
- `word/content/03_p3.md` L537 术语卡："client 守卫 `-32600`（未握手直接调 tools/list 或 tools/call）、server 侧 `-32002`（handle 收到未初始化会话请求）、`-32602` 未知工具、`-32001` 超时"；L599 观察点：demo_16 快照 `protocol_error.code=-32600`（client 守卫路径），绕过客户端直达未初始化 server 才返 `-32002 Server not initialized`（`mcp.py` L99）。
- `word/content/07_appendix.md` L198（附录 D 第 14 题）同样分两层：mini client 守卫抛 `-32600`（demo_16 实测），请求到达未初始化 server 返 `-32002`；未知工具 `-32602`、未知方法 `-32601`。
- 源码锚点：`mini_deerflow/mcp.py` L196–L197（`list_tools` 守卫）、L201–L202（`call_tool` 守卫）、L98–L99（server `if not self.initialized: return self._err(req_id, -32002, "Server not initialized")`）、L85（`-32600 Invalid Request`）、L116（`-32602`）、L128（`-32601`）、L30（`-32001`）。
- 快照 `demo_16_mcp_stdio.json` `protocol_error.code=-32600`、message "调用 tools/list 前必须先 initialize"，与 client 守卫路径一致。

### P2-01 README 业务模块数"约 19"与实际 20 个 `.py` 不一致

**结论：不认同（当前口径已修正为 19 业务模块 + `__init__.py`）。**

**核验证据**：`README.md` L22 当前写"纯 Python 离线教学内核（19 个业务模块 + `__init__.py`，共 20 个 .py）"；实测 `mini_deerflow\` 共 20 个 `.py`（`__init__.py` + 19 业务模块：agent/approvals/compare/config/context/graph/http/mcp/memory/messages/models/runtime/sandbox/security/skills/snapshot/subagents/tools/workspace）。计数口径已与目录树 L23–L41 一致。

### P2-02 大纲交付规格中测试数量过时

**结论：不认同（当前大纲已是 13 文件 / 123 用例 / 452 断言）。**

**核验证据**：`docs/outline.md` L75 当前写"测试：13 个文件 / 123 用例 / 452 断言，`unittest` 零外部依赖"；与 `README.md` L131–L133、附录 A L37/L44 口径一致。实测 13 文件 / 123 方法 / 452 断言。

### P2-03 章节规格中"高频追问 10 条"与正文 12 条不符

**结论：不认同（当前规格已写 12 条）。**

**核验证据**：`docs/chapter_specs.md` L89 当前写"高频追问 12 条与答法"；正文 `word/content/06_p6.md` L586–L622 共 12 问（L588–L622），规格与成稿一致。

### P2-04 `WorkspaceFileChange` 归属文件标为 diff.py，真实 dataclass 在 types.py

**结论：部分认同（归属已修正；起点行号差 1 行）。**

**核验证据**：
- `word/content/06_p6.md` L154 当前写："真实 `workspace_changes/types.py` L64–L81；构造调用在 `workspace_changes/diff.py` L59–L78；mini `FileChange` L20–L35"。
- 真实源码核验：`packages/harness/deerflow/workspace_changes/types.py` L63 为 `@dataclass(frozen=True)` 装饰器、L64 为 `class WorkspaceFileChange:`，字段 path/root/status/binary/sensitive/size_before/size_after/sha256_before/sha256_after/diff；`diff.py` L59–L78 为 `compare_snapshots` 内的构造调用。题干"L63–L81"把装饰器行算进类体，实际类体起点为 L64，建议术语卡统一为 L64–L81（当前文档已是此口径）。
- `WorkspaceSnapshot` 定位未在本轮复核；`types.py` 共 117 行。

### P2-05 demo_21 快照事件字段名 `events_types` 与其它快照 `event_types` 不一致

**结论：不认同（当前已统一为 `event_types`）。**

**核验证据**：
- 当前快照 `snapshots/demo_21_scheduler_noninteractive.json` L12 字段名为 `event_types`；demo 脚本 `demos/demo_21_scheduler_noninteractive.py` L100/L102/L146 均用 `event_types`。
- 对照快照 `demo_03`、`demo_20`、`demo_25`、`demo_29`、`prelude_02` 均为 `event_types`；全包检索 `events_types` 无命中。schema 命名已统一。

---

## C. 答辩自评

### C.1 需由组织者跟进的项（按优先级）

**P1 残留（当前未完全闭合）**：
1. **P1-03 文档交付口径**：`README.md` L43 目录树仍把 `INDEX.json` 列在快照目录下，未标注"由 `scripts/update_snapshots.py` 生成、不随源码 zip 交付"；`scripts/build_zip.py` 也未排除 INDEX.json。建议二选一：目录树加注生成产物标记，或打包/验收脚本显式排除。
2. **P1-04 DeepAgents 证据链**：三条断言已在兄弟工程 venv 安装包（deepagents 0.7.37）核验，但证据非 `_refs` 源码镜像；建议对比表标注核验日期与来源，并把"无 MCP 引用"收紧为"无 MCP 集成代码，仅注释提及"。

**P2 留档项**：
3. **P2-04 行号微调**：`WorkspaceFileChange` 类体起点以 `types.py` L64 为准（装饰器在 L63），术语卡当前已是 L64–L81，无需再改，仅留档说明。

**P0 项**：P0-01 测试数量 123 在当前工程已全部对齐，未发现新的 P0 事实错误。

### C.2 本轮答辩中最薄弱的两题

1. **Q12 子代理验收契约的真实源码词表（Round 2 已补证）**：mini 侧 `subagents.py` L278–L289 的确定性检查（状态门、非空、长度、必需段落、completed 不带 error）已核验；真实源码已补读 `acceptance_checks.py`：叶子词表 `checked`/`holds`（L291–L295）、强正面词禁用（L56–L57）、`undecidable` 族（L2360）、`unchecked`/`all_hold` 汇总（L2369–L2370）、渲染标记（L2477–L2482）、测试摘要 `passed/failed/unverified`（L2187/L2212–L2214）；状态映射已核 `status_contract.py` L69–L88/L93/L118 与 `executor.py` L2289–L2353，确认真实层无 `budget_exhausted` 状态字面量。残留未核验：`subagents/config.py`/`capacity.py`/`turn_budget.py` 的阈值判定函数体未逐行读。
2. **Q13 事件存储与 SSE 桥接的真实层细节（Round 2 已补证）**：真实源码已对齐 `events/store/base.py`（seq 严格递增 L88、`put_batch` L118–L124、`put_if_absent` L127–L139、`after_seq` 排他窗口 L170/L263/L284）、`stream_bridge/base.py`（`StreamEvent` L21–L34、`StreamGap` L37–L50、心跳校验 L86–L89）、`memory.py` L97–L126 游标解析、`services.py` L3848/L3877 仅传 Last-Event-ID、`journal.py` L326/L333/L339/L349/L351/L1272–L1301/L1823/L1903–L1914 批刷与 loop 边界。原"after_seq 与 Last-Event-ID 取大值"系 mini `runtime.py` L297 口径，真实层两层分立，已在结论中更正。残留未核验：各后端内存/Redis 保留缓冲的淘汰策略未逐行核对。

### C.3 本轮新发现、需登记备查的事实核对结果

- 实测数字与题干/快照一致：32 demos（prelude 2 + demo_01..30）、32 份快照（外加生成的 INDEX.json）、13 测试文件、123 用例、452 断言、222 个 include；demo_29 为 `cp-000007`、34 条事件、usage 707/16；demo_26 客户端 dropped 7、内部 dropped 2、redact_count 3；demo_08 326→285、dropped 4/kept 3；demo_15 目录 54 / 全文 132 / 省 78；demo_19 `max_concurrent=1/max_total=2/default_max_turns=3`；demo_20 `max_concurrent=1/max_total=4`；demo_17 超时 2.0s vs 0.5s、`retryable=true`；demo_16 c2s 9 / s2c 8。
- 未在本轮定位到行号的真实源码锚点，均已在对应题目标注"未核验"；未补造类名、字段或行号。
- 本轮未修改工程代码、正文、快照、测试或 `round1_questions.md`；仅运行了只读校验命令与 demo 校验模式。

---

## D. Round 2 补证记录（2026-12-25）

### D.1 断言口径刷新（P2-R2-02）

- 实测复核：`python scripts/acceptance.py` → `"assertions": 452`、`"tests_ran": 123`、`"tests_ok": true`、`"failures": []`；AST 正则 `assert\w*\(` 统计 13 个 `tests/test_*.py` 共 452 条。工程侧 `docs/outline.md` L75、`README.md` L132、`word/content/07_appendix.md` L37/L44 均已是 452，本答辩旧稿 7 处"450"已全部替换为 452（按 Round 1 原稿行号：L5 抬头基线、L143 P0-01 实测行、L145 P0-01 四处对照行、L146 P0-01 修复落点、L207 P2-02 结论、L209 P2-02 证据行、L256 C.3 事实行）；全文检索 `450` 已为 0 命中。

### D.2 Q12 真实源码补证（P2-R2-03）

- 已核 `subagents/acceptance_checks.py`：`AcceptanceLeaf` L291–L295、`AcceptanceVerdict` L299–L304；词表分层 L56–L57；不可判定降级 L27/L39/L53–L54；`undecidable` 族 L2360；汇总 L2369–L2370；渲染标记 L2477–L2482、计数 L2489–L2498；`summarize_test_output` L2187/L2212–L2214；回读校验 L2426。
- 已核 `subagents/status_contract.py` L69–L88 状态枚举、L93 停因枚举、L118 结果承载集合；`subagents/executor.py` L2289–L2298 预算触顶路由、L2310 停因、L2339–L2346 有产出 completed、L2347–L2353 无产出 failed。全仓 grep 确认 `budget_exhausted` 仅命中 e2b 沙箱额度统计，子代理状态通道无此字面量。

### D.3 Q13 真实源码补证（P2-R2-03）

- 已核 `runtime/events/store/base.py` L88 seq 严格递增、L95–L97 隔离、L118–L124 `put_batch`、L127–L139 `put_if_absent`、L170/L263/L284 排他游标；`runtime/stream_bridge/base.py` L21–L34 `StreamEvent`、L37–L50 `StreamGap`、L86–L89 心跳校验；`runtime/stream_bridge/memory.py` L97–L126 偏移解析；`app/gateway/services.py` L3848/L3877 Last-Event-ID 单游标；`runtime/journal.py` L326/L333/L339/L349/L351/L372/L374/L381/L1272–L1278/L1280–L1301/L1823/L1903–L1914。
- 口径更正：原结论"流游标取 after_seq 与 Last-Event-ID 较大值"为 mini `mini_deerflow/runtime.py` L297 口径；真实层桥接只认 Last-Event-ID，`after_seq` 属存储层 REST 分页游标，两层不做 max 合并。

### D.4 仍保留的"未核验"项（本轮未补读，未编造）

| 位置 | 未核验内容 |
|---|---|
| Q3 | `runtime/checkpoint_mode.py` 模式冻结后快照频率细节；`checkpoint_state.py` L116 构造器函数名未逐行复核 |
| Q5 | 真实层 fallback 解析的授权范围判定细节 |
| Q6 | `summarization_middleware.py` L129–L200 摘要占位消息的字段名 |
| Q9 | `sandbox/sandbox_provider.py`/`lease.py`/`command_scope.py`/`path_patterns.py` 逐行行号 |
| Q11 | MCP 会话池 inflight 合并、LRU 淘汰、idle 超时、binding fingerprint 防 ABA 的真实层实现细节 |
| P1-01 | 已解除：Round 1 复核已确认 `runtime/goal.py` L121 `def build_goal_state(` 存在 |
| Q12 | `subagents/config.py`/`capacity.py`/`turn_budget.py` 阈值判定函数体 |
| Q13 | 各后端（内存/Redis/DB）保留缓冲的淘汰策略逐行实现 |
