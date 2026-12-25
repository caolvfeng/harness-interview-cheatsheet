# DeerFlow 工程化教程 · Round 1 初审与出题

> 审稿角色：资深 Agent 平台面试官 + 教材审稿人（P0/P1 清零负责人）
> 审稿对象：`D:\日常办公\harness-tutorial\deerflow_tutorial`（真实基线 `bytedance/deer-flow@8466bb9ec06b518a254625ec0c9268ad8aea7ceb`，backend `2.3.0-dev`，`requires-python >=3.12`；对比基线 `deepagents==0.7.37`）
> 审稿方式：实际通读 8 份 `word/content/*.md`、抽查 mini/demos/tests/snapshots 与真实源码引用，并实际运行 `python demos\run_all.py --check`、`python -m unittest discover -s tests -p "test_*.py"`、`python scripts\check_includes.py`。
> 实测基线（本机 Windows + PowerShell 7.6.4 + Python 3.13.16）：`32/32 demos passed`；`Ran 123 tests ... OK`（0 失败/0 错误/0 跳过）；13 个测试文件、450 条 `assert*()` 调用；222 个 include 全部可解析；32 份快照、32 个 demo。
> 本轮只产出本文件；未改动工程内任何代码、正文、快照、测试或其它 debate 文件。

---

## A. 深度面试题（15 道，含期望答案要点）

> 题目指向机制、失败路径与取舍，不是常识题。每题标注证据出处（工程文件 / 真实源码）。期望答案要点 4–6 条，用于面试官判定深度。

### Q1. 架构与单向依赖：为什么 harness 与 app 必须单向依赖？边界在代码里如何验证？
- 证据：`word/content/01_p1.md` 第 1 章；`demos/demo_01_architecture_boundary.py`；`snapshots/demo_01_architecture_boundary.json`（`dependency_edges`、`boundary_ok=true`）；真实 `backend/app/gateway/app.py` L1190、`backend/packages/harness/deerflow/agents/__init__.py` L8–L50。
- 期望答案要点：
  1. harness 是可复用骨架，可能被 CLI、网关、调度器、子代理内嵌等多种宿主装配；一旦 harness 反向 import app 的路由/鉴权对象，就被绑死到 FastAPI 部署，无法独立测试与迁移。
  2. 出口收敛：`agents/__init__.py` 只暴露图工厂（`make_lead_agent`、`create_deerflow_agent`）与状态类型（`ThreadState`/`DeltaThreadState`/`SandboxState`），`__getattr__` 懒加载低层符号，不在包顶层持有 app 对象。
  3. 依赖方向：`app` 装配并调用 `deerflow`（harness），harness 不反向 import app；demo_01 用一张有向边清单（app→gateway、gateway→runtime、runtime→tools、gateway→memory、runtime→sandbox）断言这条边界。
  4. 失败路径：配置回环/默认 host 非回环要在装配期 fail-closed；demo_01 `config_errors` 记录"gateway.host 默认必须是回环地址；对外暴露需显式配置 ingress"。
  5. 反例识别：把鉴权策略、渠道协议、HTTP 响应模型下沉到 harness，或在 harness 里读 `Request` 对象，都是边界泄漏。

### Q2. ThreadState：字段如何分类？为什么不能全部用覆盖语义？
- 证据：`word/content/01_p1.md` 第 2 章；`snapshots/demo_02_thread_state.json`；真实 `runtime/../agents/thread_state.py` L486 起。
- 期望答案要点：
  1. 消息通道（`messages`）用追加/按 id 覆盖的 reducer；累积型（`artifacts`、`todos`、`viewed_images`、`tool_artifacts`、`delegations` 等）要合并/去重/裁剪；单值展示字段（`title`、`summary_text`）覆盖即可。
  2. 全用覆盖：节点只返回部分状态就会抹掉其它累积通道；全用追加：标题、摘要这类展示字段会重复堆积、无法替换。
  3. reducer 必须处理空补丁、重复写入幂等、非法条目、缺省字段不清空等边界。
  4. `goal` 与 `todos` 是两条独立通道：todos 回答"还剩哪些步骤"（可多条、逐条勾选），goal 回答"这件事算不算完成"（一个线程同时刻一个 active 目标），不能把清单增长误读为目标已达成。
  5. 归一化方向：状态合并在 reducer 层完成，节点返回的是"补丁"而不是全量状态。

### Q3. 检查点恢复：checkpoint 与消息历史有何不同？interrupt 时 `next` 指向哪里，为什么？fork 是什么语义？
- 证据：`word/content/01_p1.md` 第 4 章；`snapshots/demo_04_checkpoint_resume.json`（`history` 4 条、`resumed_state`、`forked_checkpoint`）；真实 `runtime/checkpoint_state.py` L116、`runtime/checkpoint_mode.py`。
- 期望答案要点：
  1. checkpoint 是某个 super-step 后的完整线程状态快照（含 `next`、`metadata`、`parent_id`、`step`），消息历史只是 messages 通道的一部分；恢复从 checkpoint 的 `next` 继续，而不是重放全部消息。
  2. 节点返回 `__interrupt__` 时该节点尚未完成，`next` 仍指向当前节点；恢复要重跑当前节点并合并 resume 决策。若 `next` 指向后继节点，审批/澄清结果就无处消费。
  3. fork 是从某个历史 checkpoint 复制到新 thread（demo_04 `forked_checkpoint.parent_id=cp-000002`、`metadata.forked_from`），不改动原链。
  4. 恢复语义：`resumed_state` 与正常完成态一致；中断状态留在检查点，决策（如审批）以 resume 载荷注入续跑。
  5. 真实层：checkpoint channel mode 由 app config 冻结，客户端注入的 configurable 键不能重配进程；模式冻结后快照频率随行。

### Q4. 中间件链：模型调用前到底发生了什么？顺序为什么敏感？
- 证据：`word/content/01_p1.md` 第 5 章；`snapshots/demo_05_middleware_chain.json`（`first_iteration_middlewares` 12 个、`second_iteration_count=12`）；`mini_deerflow/agent.py` L133–L304、`default_middlewares()` L290–L304；真实 `agents/lead_agent/agent.py` L584–L640、L486。
- 期望答案要点：
  1. 默认链顺序（mini）：ThreadData → Uploads → Sandbox → Summarization → Title → TodoList → ViewImage → Clarification → TokenUsage → Memory → SkillActivation → ToolOutputBudget；另有 LoopDetectionMiddleware 不进默认链。
  2. 横切关注点从主循环解耦：目录/上传注入、上下文预算、记忆、技能激活、观测都做成可排序、可开关、可单测的中间件，agent 节点只保留"调模型—路由工具"骨架。
  3. 顺序耦合失败：Clarification 在工具之后就无法在模型发起澄清前拦截；Summarization 在 Memory 之后会把刚注入的记忆摘要掉；Uploads 放在 SkillActivation 之后会污染技能提示。
  4. 中间件分两类：有的在模型前改写请求（pre_process），有的包裹工具调用前后；trace 记录每条中间件命中明细（demo_05 `memory_hits`、`uploads_count`）。
  5. 代价：顺序敏感、存在隐式状态耦合，所以需要 assembly descriptor 与 trace 作为可观测手段。

### Q5. 模型工厂与 fallback：多供应商如何解析？降级授权与 retryable 如何裁决？
- 证据：`word/content/02_p2.md` 第 7 章；`snapshots/demo_07_model_factory.json`（`attempts`、`fallback_output`、`validation_errors`、`non_retryable_error`）；真实 `models/factory.py` L621 `create_chat_model`、`models/fallbacks.py` L51 `ModelFallback`、L149 `resolve_model_fallbacks`。
- 期望答案要点：
  1. 工厂按名称解析 provider/模型/参数，带 schema 与凭据合法性校验；fallback 链在配置层解析成有序 `ModelFallback` 序列。
  2. 重试裁决：瞬时/可重试错误（如 `rate_limited`）沿链降级到下一个模型；非可重试错误（如 `auth_failed`，`retryable=false`）直接上抛，不沿链重试。
  3. demo_07：primary `rate_limited` 后 fallback 应答成功；`non_retryable_error.code=auth_failed, retryable=false`。
  4. 校验期失败在装配期暴露：未知 fallback 模型、可疑凭据环境变量名进入 `validation_errors`（demo_07 两条）。
  5. 真实层：fallback 解析带授权范围判定；mini 用 `ScriptedChatModel`/`FallbackChatModel` 保证离线确定性，不接真实供应商。

### Q6. 上下文工程：预算超了怎么压？摘要消息为什么用 system 角色占位？工具输出如何裁剪？
- 证据：`word/content/02_p2.md` 第 8 章；`snapshots/demo_08_context_compaction.json`（`before_tokens=326`、`after_tokens=285`、`dropped=4`、`kept=3`、`truncated_info`）；真实 `runtime/context_compaction.py` L68–L110、`agents/middlewares/summarization_middleware.py` L129–L200。
- 期望答案要点：
  1. 压缩作用在"模型视图"：持久化历史消息不删，进入 `model_messages` 的才被压缩；预算内 no-op，超预算才摘要较早消息。
  2. 摘要以 `SystemMessage`（`metadata.kind=compaction_summary`）占位，注明"原始内容不在上下文中，需要时重新查询"；用 system 角色因为它是运行时注入的上下文元信息，不是用户/助手历史发言。
  3. 工具输出按头尾预算裁剪，元数据记录 `truncated` 与原始字符数（demo_08 `original_chars=300`、`kept_chars=189`、`omitted_chars=140`）。
  4. 失败风险：只裁剪最新回合、或把已卸载内容当仍在上下文，会让模型凭摘要补全细节；生产还可考虑工具结果卸载、历史落盘按需召回。
  5. 计数口径：压缩报告进状态可观测，kept_roles 保留 system/ai/tool/human 四类。

### Q7. 工具注册：三类来源如何合并？deferred 工具与签名哈希解决什么？
- 证据：`word/content/03_p3.md` 第 11 章；`snapshots/demo_11_tool_registry.json`（`by_source`、`default_names`、`deferred_search`、`hash_a=hash_b=06097e760be7`）；真实 `tools/tools.py` L163 `get_available_tools`。
- 期望答案要点：
  1. 三类来源：内置（builtin）、配置（configured）、MCP；每条记录来源、参数 schema、是否 deferred、是否需审批、描述与 handler；注册表按名去重，重复注册默认报错，显式 `replace=True` 才覆盖。
  2. deferred 工具不进默认 schema，只通过检索暴露（demo_11 `search_notes`），降低上下文占用与提示注入面。
  3. 签名哈希用于判断工具集是否变化（demo_11 `hash_equal=true`），支撑装配 descriptor 稳定性判断。
  4. 来源保留在元数据里，用于排障与分组；MCP 工具名带 server 前缀 `mcp__<server>__<tool>`。
  5. 失败路径：同名冲突不替换、延迟工具被误当默认工具，都是装配期要暴露的问题。

### Q8. 工具执行语义：参数校验失败与 handler 异常有何不同？幂等回执与审批拒绝缓存解决什么？
- 证据：`word/content/03_p3.md` 第 12 章；`snapshots/demo_12_tool_semantics.json`（`cases` 错误码、`receipt_ids=[apr-1, idem-1]`、`approval_denial_cached=true`）；真实 `agents/middlewares/tool_error_handling_middleware.py`、`tool_receipt_middleware.py`；`mini_deerflow/tools.py` L203。
- 期望答案要点：
  1. 参数校验失败是 `invalid_arguments`（缺必填、类型不符、多余字段），不执行 handler；handler 的 `ToolError` 保留原错误码，普通异常统一包装为执行错误（如 `division_by_zero`、`tool_not_found`）。
  2. 两类都转成工具失败结果回模型，不让图崩溃；区分 retryable：可重试错误允许 fallback/换参，不可重试直接暴露避免死循环。
  3. 幂等回执：同一 call_id 重复提交只执行一次并返回首次结果（demo_12 `idem-1` 第二次 `cached=true`），避免重复扣费、重复写文件。
  4. 审批拒绝同样要写入回执缓存：否则同 call_id 后续补一个 approved 就能绕过首次拒绝（mini 曾暴露该缺口并已修复，`apr-1` 第二次 `cached=true`）。
  5. 审批语义绑定"具体这次 action fingerprint"（工具名+参数+call_id），通过后想再执行同参数必须用新 call_id 重新走审批。

### Q9. 沙箱：Provider/租约如何工作？虚拟路径与 shell 边界各防什么？
- 证据：`word/content/03_p3.md` 第 13、14 章；`snapshots/demo_13_sandbox_lease.json`（`acquire_log`、`capacity_error 2/2`、`traversal_error`、`readonly_error`）、`snapshots/demo_14_virtual_shell.json`（`history_count=9`、`security_error`、允许命令白名单）；真实 `sandbox/sandbox_provider.py`、`lease.py`、`command_scope.py`、`path_patterns.py`。
- 期望答案要点：
  1. Provider 按 thread 获取/复用沙箱实例并管容量；租约是对外引用计数句柄：acquire refcount+1、release -1，归 0 才真正释放；同一 thread 多 run 并行共享沙箱但互不销毁。
  2. 容量上限命中抛 `SandboxCapacityError`（demo_13 `沙箱池已满：2/2`）；已存在 thread 的租约复用不占新容量。
  3. 路径层：规范化折叠 `..` 后判定是否落在挂载根内（`/mnt/user-data/{workspace,uploads,outputs}`、`/mnt/skills`），越界抛 `SandboxPathError`；只读根（`/mnt/skills`）拒绝写入。
  4. shell 层：禁止 `;`、`|`、反引号、`$(...)`、`&>` 等串联/替换/重定向元字符，命令在白名单内（demo_14 `allowed: cat, cd, echo, grep, head, ls, mkdir, pwd, rm, wc, write`）；未知命令 exit 127。
  5. 失败路径：审批中断时不能 release 租约——恢复还要用同一沙箱与文件；纯字符串黑名单不够，生产隔离靠容器/虚拟机 + 最小挂载 + 受限网络 + 资源限额。

### Q10. Skills 渐进披露：分几步？为什么不把全部 SKILL.md 塞进上下文？
- 证据：`word/content/03_p3.md` 第 15 章；`snapshots/demo_15_skills_progressive.json`（`catalog_prompt`、`viewed`、`activation`、`stats: catalog_tokens 54 / full_body 132 / saved 78`）；真实 `skills/parser.py`、`catalog.py`。
- 期望答案要点：
  1. 三段：发现阶段只把 name+description 放进目录（`skills_catalog`）；需要时 `view` 读 SKILL.md 全文；`activate` 后才把规则纳入上下文并开放对应 `allowed-tools`。
  2. 收益：token 成本、注意力稀释、提示注入面都随文本量下降；按需加载把上下文留给当前任务（demo_15 目录 54 token vs 全文 132 token，省 78）。
  3. `allowed-tools` 是技能级工具白名单；frontmatter 解析名称、版本、描述与允许工具。
  4. 斜杠命令（如 `/research-brief`）激活对应技能，写入 `active_skills`（demo_15 `agent_active_skills=[research-brief]`）。
  5. 失败路径：技能投影未完成时工具看到的技能视图不完整；装配层在技能加载异常时记录并上抛，不静默装出一个缺技能的 agent。

### Q11. MCP：协议握手边界是什么？会话池为什么按 server+scope+loop+ownership 成键？
- 证据：`word/content/03_p3.md` 第 16、17 章；`snapshots/demo_16_mcp_stdio.json`（`protocol_error`、`unknown_tool_error`、`transport_counts c2s 9 / s2c 8`）、`snapshots/demo_17_mcp_session_pool.json`（`events`、`timeout_result retryable=true`、`final_sessions`）；真实 `mcp/client.py` L32、`tools.py`、`session_pool.py` L106 `StaleMCPBindingError`、L213 `MCPSessionPool`、L556 `get_session`；`mini_deerflow/mcp.py` L28–L128、L160–L206、L265。
- 期望答案要点：
  1. 握手：先发 `initialize`（protocolVersion、capabilities、clientInfo），回 serverInfo/capabilities，再发 `notifications/initialized`；之后才能 `tools/list`、`tools/call`、`resources/list`。
  2. JSON-RPC 错误码（mini 实测）：`-32600` 协议/无效请求，`-32002` server 未初始化，`-32602` 未知工具，`-32601` 未知方法，`-32001` 超时；注意区分 client 守卫抛 `-32600` 与 server 未初始化返 `-32002` 两条路径（详见 B-P1-05）。
  3. 会话池键含 `(server_name, scope_key, owning_loop, ownership_domain)`，防止跨用户串会话、跨 loop 复用连接；池内 inflight 合并并发 acquire、OrderedDict LRU、idle 超时淘汰、binding fingerprint 防 ABA。
  4. 不每次新建 stdio：进程启动与握手昂贵，部分 server 保存会话态；池化复用 + 淘汰兼顾性能与隔离。
  5. 长任务/超时：超时错误 `retryable=true`（demo_17 `tools/call slow_task 需要 2.0s，超过 timeout=0.5s`）；MCP 工具再被适配成 Harness 统一 Tool，命名带 server 前缀。

### Q12. 子代理：预算限制哪些维度？验收契约为什么不能只靠 LLM 自评？
- 证据：`word/content/04_p4.md` 第 18、19、20 章；`snapshots/demo_18_subagent_delegate.json`、`demo_19_subagent_budget.json`（`max_concurrent=1/max_total=2/default_max_turns=3`）、`demo_20_subagent_contract.json`（`good_contract`/`bad_contract` 六条违规）；真实 `subagents/config.py`、`capacity.py`、`turn_budget.py`、`acceptance_checks.py`、`status_contract.py` L69–L88。
- 期望答案要点：
  1. 预算维度：并发数 `max_concurrent`、总数 `max_total`、单个 `max_turns`、超时 `timeout`、取消令牌、token/模型消耗；超预算返回明确状态（`rejected`/`budget_exhausted`/`timeout`/`cancelled`），不静默截断。
  2. 准入先总数后并发，错误码分别 `max_total_exceeded`、`max_concurrent_exceeded`，被拒结果 `status=rejected`、`turns=0`；`total_started` 只在准入通过后递增，`active` 槽位在 finally 释放。
  3. `max_turns` 不能直传 `recursion_limit`：后者数超步，中间件 before_model/after_model 钩子也编译成节点，一个模型回合付多个超步；直传会把预算除以中间件链深度，加一条中间件再被砍一刀。
  4. 验收契约：确定性检查（必需段落、非空、长度、JSON 合法、CSV 列、文件存在、测试锚定）；不可代码判定的项记 `checked=False`/UNVERIFIED，绝不静默判通过。
  5. 用词隔离：叶子判定只用 `checked`/`holds`，`satisfied`/`verified`/`passed` 强正面词留给运行时硬门；`budget_exhausted` 且无可用输出不能进父上下文（demo_20 `bad_contract` 六条违规）。
  6. 父子隔离：父状态只保留相关性与结构化结果，不被子代理中间消息污染；委派用 `execution_id`↔`tool_call_id` 关联，子代理事件带独立 namespace。

### Q13. 事件存储与 SSE：seq 契约是什么？断线如何续传？落后到缓冲外会发生什么？
- 证据：`word/content/05_p5.md` 第 22、23 章；`snapshots/demo_22_run_event_store.json`（`count=8`、`replay_after_2` 6 条、`gap_error`、`types`）、`demo_23_stream_bridge.json`（`parsed` 8 帧、`resumed_seqs=[4,5,6,7,8]`、`values_count=3`）；真实 `runtime/events/store/base.py` L83–L130、`runtime/stream_bridge/base.py` L20–L118、`runtime/journal.py` L326–L360。
- 期望答案要点：
  1. seq 契约：run 内严格连续递增、不跳号重号；`after_seq` 取"大于"游标；断档显式抛错（demo_22 `ValueError: 事件 seq 必须连续：期望 2，得到 3`），不补零重排。
  2. 隔离副本：`put`/`put_batch`/列表返回的嵌套内容与元数据都与存储脱钩，修改外部对象不污染已存记录；`put_if_absent` 是崩溃恢复可重试的幂等原语，返回 `(record, created)`。
  3. SSE 帧：`id`/`event`/`data` 三行，`id` 即事件 seq，对应 `Last-Event-ID` 续传；`stream` 游标取 `after_seq` 与解析后的 `Last-Event-ID` 较大值，再按 `limit` 裁剪。
  4. 缓冲外：`StreamGap` 显式给出请求游标与最早/最新可用边界，调用方重载持久状态后从尾部继续；不补发残缺历史伪装完整回放。
  5. 心跳：间隔在构造期校验（布尔先于数值判断，非有限/非正/超上限都拦）；值快照（当前 turn 状态）尾部淘汰，事件流不可丢、值流可淘汰，两类保留策略分开。
  6. 采集层：journal 是 LangChain 回调处理器，带批刷缓冲与 loop 边界标记（`deerflow_loop_bound`、`run_inline`）；mini 无 category 分离与批量/幂等原语，差异在对照表明确。

### Q14. HITL 审批与安全信任边界：审批为什么 fail-closed？身份上下文为什么不能信客户端？
- 证据：`word/content/05_p5.md` 第 25、26 章；`snapshots/demo_25_approval_hitl.json`（approved/denied 两路径、`approval_counts={approved:1, denied:1}`、pending 字段）、`demo_26_security_boundary.json`（`client_sanitized.dropped` 7 项、`internal_sanitized.dropped` 2 项、`injection_rules`、`redact_count=3`、`upload_checks`）；真实 `approvals/middleware.py` L60–L100、L253–L279、`protocol.py` L1–L15、`runtime/user_context.py` L43–L73、`agents/middlewares/input_sanitization_middleware.py` L1–L20。
- 期望答案要点：
  1. 审批链路：模型发起调用 → 工具节点策略检查 → 产出 pending 请求 → 图挂起（`interrupted`）→ 人工批准/拒绝 → resume 注入决策表 → approved 才执行、denied 返不可重试错误。
  2. fail-closed：审批服务不可用时走拒绝回执而非放行；`GraphBubbleUp`（interrupt 冒泡）必须向上传播不能被吞，其余异常收敛为拒绝回执。
  3. 拒绝回执 `code=approval_denied, retryable=false`：拒绝是确定性策略决定，重试不改变裁决，模型须发起新调用重新审批；终态请求（approved/denied/expired）不可再决策，决策人与原因入审计。
  4. 身份不可推导：`user_id`/`roles`/`non_interactive` 都在客户端可影响链路，服务端以已认证身份为准，无条件清除客户端身份键后重盖；`internal_caller` 只能进程内受信通道传入，不能做成 HTTP header。
  5. 输入护栏：阻塞标签在每条真实用户消息中转义，覆盖整段对话而非只扫最新一回合（线程状态保留原文，转换是请求作用域）；框架授权块名单与普通 HTML 标签区分。
  6. 分层防御：入口上下文清洗（身份/沙箱生命周期/内部键）、输入中和（标签转义、控制字符剥离、注入规则命中）、资源校验（上传路径、沙箱挂载、shell 元字符）三层分开；密钥按前缀脱敏计数。

### Q15. 对比 DeepAgents 与求职表达：哪些是已核实事实？哪些是红线？
- 证据：`word/content/06_p6.md` 第 30、31 章；`snapshots/demo_30_compare_deepagents.json`（`baseline`、`rows` 9 行、`scores` 六维、`verdict`）；`mini_deerflow/compare.py` L10–L91。
- 期望答案要点：
  1. 已核实基线（教程口径）：DeepAgents `0.7.37`，`create_deep_agent` 组装中间件栈后交 LangChain `create_agent` + LangGraph，本身不自研 loop；SDK 核心不内置 MCP；默认主栈无 `write_todos`；FilesystemBackend/StateBackend 偏虚拟文件系统，命令执行隔离取决于外接后端。
  2. 对比九维：定位、执行底座、装配边界、沙箱与工具执行、子代理、MCP、服务面与渠道、学习曲线与可裁剪性、求职叙事；评分是 1–5 教学判断，不是基准测试/性能排名。
  3. 选型不排名：要开箱线程/运行 API、SSE、渠道、调度、隔离沙箱、多 MCP 托管选 DeerFlow；已有服务端、要最小依赖与可裁剪中间件栈选 DeepAgents。
  4. 求职红线：不把 DeerFlow 说成自研 LangGraph；不把 MCP 说成普通 RPC；不把审批说成一个 `if`；不夸大 mini 与生产等价；未读源码的类名/方法名不写进对比表。
  5. 作品证据可回溯：综合案例 `cp-000007`、34 条事件、usage 707 input / 16 output；数字必须与快照一致（注意本工程实测为 123 个 unittest，不是 158，见 B-P0-01）。
  6. 表达结构：定位 → 链路 → 取舍 → 证据；每个机制配一条取舍（隔离强度 vs 运维成本、检查点粒度 vs 重放成本、中断粒度 vs 交互次数）。

---

## B. 初审问题清单（P0 / P1 / P2）

> 分级标准：P0 = 必须修（事实错误、命令不可运行、核心要求缺失、明显代码 bug）；P1 = 应修（契约不一致、深度不足、关键边界未讲、测试缺口）；P2 = 可选优化。
> 所有"实测"数字来自本轮本机实际运行；行号以当前工程文件为准。

### P0（必须修）

#### P0-01 求职材料中测试数量写成 158，实测为 123（四处，事实错误）
- **位置**：`word/content/06_p6.md` L479、L502、L626、L632。
- **证据**：
  - L479："32 个 demo 配确定性快照，**158 项 unittest** 全部通过"。
  - L502（90 秒介绍）："配 32 个可离线运行的 demo 和确定性快照，**158 项单元测试**全绿"。
  - L626（简历 bullet）："32 个离线 demo、32 份确定性快照，**158 项 unittest** 全部通过"。
  - L632（讲述顺序）："纯 Python 内核 + 32 个离线 demo + **158 项测试**"。
  - 实测：`python -m unittest discover -s tests -p "test_*.py"` → `Ran 123 tests ... OK`；AST 统计 13 个测试文件、123 个 `test*` 方法、450 条 `assert*()`。
  - 工程内其它文件均为 123：`README.md` L132/L134、`word/content/07_appendix.md` L37/L43、附录 D 第 30 题 L252。
- **影响**：该数字出现在 90 秒项目自述与简历 bullet，属于求职材料的可核验事实；面试背调或让候选人本地跑测试时立刻穿帮，直接动摇整本教程的可信度。
- **修复要求**：四处统一改为"123 个 unittest / 123 项测试"；如要引用断言数，用"450 条 assert"。改完重跑 `python -m unittest discover -s tests -p "test_*.py"` 与 `python scripts\check_includes.py` 复核。

### P1（应修）

#### P1-01 `GoalState` 源码定位文件标错（术语卡契约不一致）
- **位置**：`word/content/02_p2.md` L427（术语卡）。
- **证据**：术语卡写 `GoalState` 位于 `runtime/goal.py` L121–L134。真实源码：`GoalState` TypedDict 定义在 `backend/packages/harness/deerflow/agents/goal_state.py` L23–L33（字段 `objective/status/created_at/updated_at/continuation_count/max_continuations/no_progress_count/max_no_progress_continuations/last_evaluation/last_batch_wakeup_run_id`）；`runtime/goal.py` L121–L134 是 `build_goal_state` 构造器（返回 `GoalState`）。
- **影响**：读者按术语卡路径翻到 `goal.py` L121 读到的是构造函数而非状态结构，源码核对对不上；属于字段契约级定位错误。
- **修复要求**：术语卡改为 `agents/goal_state.py` L23–L33；`build_goal_state` 的定位单独标到 `runtime/goal.py` L121 起。

#### P1-02 demo_18 越权回执的错误码未进入快照，观察点无法用快照核对
- **位置**：`word/content/04_p4.md` L89（第 18 章观察点 3）。
- **证据**：观察点写"越权用例白名单仅 `calculator`，模型先调 `echo`；…`rejected_tool_results` 里 `echo` 调用 `ok=false`、`call_id=call-echo-x`，错误码路径为 `tool_not_allowed`"。快照 `snapshots/demo_18_subagent_delegate.json` L8–L15 的 `rejected_tool_results` 条目只有 `call_id/ok/tool/type`，**不含 code 字段**；`tool_not_allowed` 存在于 `mini_deerflow/subagents.py` L205 的 `ToolResult.fail({"code": "tool_not_allowed", ...})`，未被序列化进快照。
- **影响**：观察点声称"用快照证据"验证错误码，但快照里看不到该码；读者无法在 demo_18 输出中核对 `tool_not_allowed`，属于快照—正文契约缺口。
- **修复要求**：二选一——(a) 在快照/回执条目里序列化 `code`（及 `retryable`），让观察点可由快照核对；(b) 把观察点表述改为"快照暴露 `ok=false`，错误码 `tool_not_allowed` 见 `mini_deerflow/subagents.py` L205"，不再声称快照可验证该码。

#### P1-03 `snapshots/INDEX.json` 在工程内不存在，但 README 与附录多处声称随工程存在
- **位置**：`README.md` L43、L82；`word/content/07_appendix.md` L22、L42、L148。
- **证据**：`Test-Path snapshots\INDEX.json` = `False`；`snapshots\` 下仅 32 份 demo 快照。该文件由 `scripts\update_snapshots.py` 生成（`scripts\acceptance.py` L40 显式排除它），`README.md` L43 目录树写"32 份 JSON 快照 + INDEX.json"，L82 写"逐 demo 刷新并生成 snapshots\INDEX.json"；附录 C L148 虽说明它是生成清单，但 README 目录结构与交付物清单未标注"不随工程交付"。
- **影响**：按 README 验收清单找 INDEX.json 会找不到；fresh checkout 状态下文档与目录不符。
- **修复要求**：明确标注"INDEX.json 为本地运行 `update_snapshots.py` 后生成、不随工程/源码 zip 交付"；或在验收脚本中补齐其生成与校验，使文档、目录、脚本三者一致。

#### P1-04 DeepAgents 三条"已核实"事实在本环境无本地源码可回查，缺核验出处
- **位置**：`word/content/06_p6.md` L367、L378、L408、L461、L469、L613、L628（第 30 章与第 31 章）。
- **证据**：教程把"不自研 loop、SDK 核心不含 MCP、默认无 `write_todos`"标为已核实事实；`_refs\` 下只有 `deer-flow`/`codex`/`hermes-agent`，**无 deepagents 源码或发布包**，本机无法对照 `0.7.37` 回查这三条断言。教程 L382 虽声明"未读源码的 API 不写入对比表"，但未附核验出处（pip 包源码、CHANGELOG 或 release note 链接）。
- **影响**：若 0.7.37 实际已内置 MCP 或默认挂 `write_todos`，对比表构成对外事实错误；求职场合被 DeepAgents 使用者追问出处时无据可依。
- **修复要求**：补充核验证据（落地 deepagents 0.7.37 源码/wheel 到 refs 或给出可追溯版本说明链接）；在证据到位前，把三条事实的措辞降级为"按 0.7.37 发布包待核验"，并在对比表标注核验日期与来源。

#### P1-05 MCP 未初始化错误码口径分层不清：client 守卫与 server 未初始化被混为一谈
- **位置**：`word/content/03_p3.md` L537（术语卡）、L599（观察点 5）；`word/content/07_appendix.md` L198（附录 D 第 14 题）。
- **证据**：
  - 源码 `mini_deerflow/mcp.py`：L196–L197 `MCPClient.list_tools` 在 `_initialized=False` 时抛 `MCPProtocolError(-32600, "调用 tools/list 前必须先 initialize")`（client 侧守卫）；L98–L99 server `handle` 在未初始化分支返 `-32002 "Server not initialized"`（server 侧）；L85 `-32600 "Invalid Request"`；L116 `-32602`；L128 `-32601`；L30 `-32001` 超时。
  - 快照 `demo_16_mcp_stdio.json` L23–L26：`protocol_error.code=-32600`、message="调用 tools/list 前必须先 initialize"（即 client 守卫路径，未走到 server `-32002` 分支）。
  - 03_p3 L599 观察点与快照一致（-32600）；但 L537 术语卡把 `-32002` 笼统列为"未初始化"，附录 D L198 写"未初始化调用是协议错误（mini 用 -32002）"，未区分 client 守卫(-32600) 与 server 未初始化(-32002) 两条路径。
- **影响**：答题/讲解时容易把两条错误路径讲反；错误码表与实测快照不能直接对照。
- **修复要求**：术语卡与附录 D 分层写明：client 未握手即调工具 → client 守卫抛 `-32600`；请求到达 server 但 server 未初始化 → `-32002`；并注明 demo_16 实际 exercising 的是前者。

### P2（可选优化）

#### P2-01 README 业务模块数"约 19"与实际 20 个 `.py` 不一致
- **位置**：`README.md` L22（"约 19 个模块"），目录树 L23–L41 列 19 个业务模块文件。
- **证据**：`Get-ChildItem mini_deerflow -Filter *.py` = 20 个（19 个业务模块 + `__init__.py`）。
- **影响**：计数口径小瑕疵；不影响运行。
- **修复要求**：改为"19 个业务模块 + `__init__.py`"，或直接写 20 个 `.py`。

#### P2-02 大纲交付规格中测试数量过时
- **位置**：`docs/outline.md` L75（"测试：12+ 文件，90+ 断言"）。
- **证据**：实测 13 个测试文件、123 个用例、450 条 assert；README L131–L133 与附录 A L37/L45 已是新口径。
- **影响**：交接/复盘时旧规格与验收数据脱节。
- **修复要求**：大纲规格更新为 13 文件 / 123 用例 / 450 断言，与 README、附录 A 对齐。

#### P2-03 章节规格中"高频追问 10 条"与正文 12 条不符
- **位置**：`docs/chapter_specs.md` L89。
- **证据**：规格写"高频追问 10 条"；正文 `06_p6.md` L586 为"12 条高频追问与答法"（L588–L622 共 12 问）。
- **影响**：写作交接规格与成稿不一致。
- **修复要求**：规格改为 12 条。

#### P2-04 `WorkspaceFileChange` 归属文件标为 diff.py，真实 dataclass 在 types.py
- **位置**：`word/content/06_p6.md` L154（第 28 章术语卡）。
- **证据**：术语卡写"真实 `workspace_changes/diff.py` L59–L75"。真实 `WorkspaceFileChange` dataclass 定义在 `workspace_changes/types.py` L63–L81；`diff.py` L59–L78 是 `compare_snapshots` 内的构造调用。
- **影响**：源码定位文件归属小瑕疵；`WorkspaceSnapshot`（types.py L56–L60）定位正确，可一并核对。
- **修复要求**：改为 `types.py` L63–L81；若指构造调用，则注明 diff.py L59–L78。

#### P2-05 demo_21 快照事件字段名 `events_types` 与其它快照 `event_types` 不一致
- **位置**：`snapshots/demo_21_scheduler_noninteractive.json` L12（`events_types`）；对照 `demo_25`/`demo_29` 等使用 `event_types`。
- **证据**：demo_21 payload 字段名为 `events_types`；附录 C L137 该条目字段清单也未列此事件序列字段。
- **影响**：快照 schema 命名不统一，后续解析脚本若按 `event_types` 取值会漏掉该 demo 的事件序列。
- **修复要求**：统一为 `event_types`（同步 demo 脚本、快照与附录 C 清单）。

### 已核对一致、本轮未列问题的要点（备查）
- 可运行性：`run_all.py --check` 32/32 通过（20.76s）；unittest 123 OK；`check_includes.py` 222 个 include 全可解析；`build_zip.py`/`acceptance.py`/`update_snapshots.py`/`check_includes.py` 均存在；`requirements_docx.txt` = `python-docx==1.2.0`；成品 docx 441,770 字节（README 称 400–500 KB）。
- 快照数值已逐条核对吻合：demo_06 `8202fd228a09a42b`、demo_11 `06097e760be7`、demo_08 before 326/after 285/dropped 4/kept 3、demo_19 `max_concurrent=1/max_total=2/default_max_turns=3`、demo_20 `max_concurrent=1/max_total=4`、demo_17 timeout 2.0s vs 0.5s/retryable true、demo_29 `cp-000007`/34 事件/usage 707·16、demo_27 用户分桶与 3 条命中、demo_28 指纹 `223d0347c6a5709e`/`4f53cda18c2baa0c`。
- 真实源码锚点已抽查存在且行号大体吻合：`create_chat_model` factory.py L621、`ModelFallback` fallbacks.py L51、`resolve_model_fallbacks` L149、`get_available_tools` tools.py L163、`StaleMCPBindingError` session_pool.py L106、`MCPSessionPool` L213、`get_session` L556、`RunManager` manager.py L404、FastAPI 构造 app.py L1190、`MemoryManager` manager.py L132、`search` manager.py L351、workspace limits types.py L18–L25、`RunJournal` journal.py L326、`CurrentUser` user_context.py L43、`ToolApprovalMiddleware` middleware.py L60、`approval_responses` protocol.py L6、thread_runs `create_run` L1382、app.py 路由挂载 L1519。
- 篇章完整性：8 份内容文件、40 个二级标题（4 前置课 + 31 章 + 附录 A–E）与 README L137 一致；附录 D 30 题；五段式（目标/术语卡/源码讲解/动手验证/自测题）在第 0–30 章齐备；未发现 TODO/占位/失效命令。

---

## C. 给候选者的作答要求

1. **作答文件**：在 `debate\deerflow\` 下新建 `round1_answers.md`（本轮不创建；由候选者后续生成）。不要修改工程代码、正文、快照、测试或本 `round1_questions.md`。
2. **需要回答的题号**：A 部分 Q1–Q15 全部作答；B 部分逐条回应 P0-01、P1-01～P1-05、P2-01～P2-05，标明"认同 / 部分认同 / 不认同"。
3. **作答格式**：
   - 每题按"结论 → 机制证据 → 失败路径/取舍"组织；引用证据时给出精确文件与行号（如 `mini_deerflow/subagents.py` L205、`snapshots/demo_18_subagent_delegate.json` L8–L15）。
   - 数字、错误码、状态名必须与快照或真实源码一致；引用真实源码时注明锁定 commit `8466bb9ec06b518a254625ec0c9268ad8aea7ceb`。
   - 对 B 类问题：认同则给出修复落点（文件:行号 + 改法）；部分认同/不认同则给出你实际核验到的反证（文件:行号 + 实测输出），可指出题干本身的误判或证据不足处。
4. **证据纪律**：
   - 凡断言"真实源码如此"，必须能在 `_refs\deer-flow\backend` 对应文件定位到；定位不到的写"未核验"，不要补造类名、字段或行号。
   - 对 P1-04（DeepAgents 事实）与 P1-05（MCP 错误码），候选者应明确区分"本机已核验"与"仅按教程口径转述"。
5. **验收口径**：回答需可被第二轮审稿逐条回溯到工程文件或快照；空泛结论、无证据的机制描述、把 mini 行为说成真实生产行为的回答，按未通过处理。
