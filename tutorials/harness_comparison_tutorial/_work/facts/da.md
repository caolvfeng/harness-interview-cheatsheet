# DeepAgents 事实卡（deepagents==0.7.37 · Python · LangChain 1.7.1 / LangGraph 1.3.5）

> 事实底座：取自教程全文 text_da.txt 与配套工程 README.md、requirements.txt。
> 两轨区分：「真实源码口径」指锁定的 deepagents 0.7.37 / langchain 1.7.1 / langgraph 1.3.5 行为；「教学内核口径」指纯 Python 复刻 mini_deepagents。教程未涉及的条目写「教程未涉及」，不以通用知识补。出处标注到章号 + 小节名。

## 0. 身份卡

- 样本名（写全名+简称）：DeepAgents（简称 DA）；教学内核为 mini_deepagents（纯 Python 复刻）。
- 仓库 / 组织：LangChain 生态；SDK 核心位于 `libs/deepagents`，CLI 与部署侧代码位于 `libs/code`（第1章「定位与 Harness 组成地图」、第24章「MCP 架构：SDK 边界」）。教程未给出 GitHub 仓库地址。
- 语言与形态（CLI / SDK / 平台…）：Python 3.13；形态为 SDK / 中间件栈框架——不是自研 Loop、不是 CLI、不是多租户平台。入口 `create_deep_agent(model=...)` 装配中间件栈后交给 LangChain `create_agent`（第1、4章）。
- 基线版本 / commit：deepagents==0.7.37、langchain==1.7.1、langgraph==1.3.5、pytest==9.2.0、python-docx>=1.1.0（前言「版本与事实基线」；前置课一「目录与依赖讲解」；requirements.txt）。教程未锁定 git commit。
- 一句话定位（≤40 字）：把文件系统、子代理、摘要压缩、权限、技能、记忆、审批等 Harness 能力打成默认中间件栈的 LangChain Agent 框架。
- 五大特色：
  1. 全部 Harness 能力以可组合、可替换、可排除的独立中间件/后端存在，可单独测试（第1章）。
  2. 不自研循环：复用 LangChain `create_agent` + LangGraph 图执行，自身只叠加中间件钩子（第4章「主循环：不自研 Loop」）。
  3. 文件后端三层抽象：StateBackend / FilesystemBackend / CompositeBackend，对模型呈现统一虚拟 `/` 路径（第6、7章）。
  4. 子代理默认 isolated 上下文隔离；fork 继承父上下文，0.7.37 中为 beta（第13、14章）。
  5. 内置摘要压缩、工具输出卸载、技能渐进披露、AGENTS.md 记忆注入、Rubric 自评修订、HITL 审批（第9、10、16、18、19、21章）。
- 核心代价 / 短板（教程「代价 / 取舍」表述）：
  1. 权限默认 allow，规则只是交互护栏而非安全边界；shell/execute 类动作不在文件权限规则覆盖面内（第8章「进阶追问与失败路径」）。
  2. 0.7.37 默认不挂 TodoListMiddleware，默认绑定工具没有 `write_todos`；规划需 profile 或自定义中间件显式启用（第11章）。
  3. fork 继承父历史导致 token 成本线性膨胀、父历史噪声污染子代理判断，且接口仍 beta（第14章）。
  4. 摘要为有损压缩，反复摘要会使早期需求逐层衰减；token 估算在教学版为 `len//4` 粗估（第9章）。
  5. 教学版未实现流式 token、异步并发、持久化 checkpointer、多模态、LangSmith 可观测、真实模型重试与降级、完整 MCP 资源/提示方法、完整 CLI（第28章「mini 与真实实现边界对照」）。
- 教程结构：第零篇 4 节前置课 + 六篇 30 章 + 附录 A–E；16 个 demo + 1 个 capstone 综合案例 + 17 份快照 + 63 项 pytest（5 个测试文件）；mini_deepagents 共 13 个模块、纯标准库、全部同步函数，与真实框架「钩子顺序与语义同构」，生产级能力未实现（前言；第26、28、29章；README）。
- 章节与验收：第 1–30 章统一五段式（本章目标与前置、术语卡、真实源码与教学源码逐段讲解、动手验证、自测题与答案）；demo 01 看装配与钩子，02–04 看状态文件/磁盘后端/组合路由，05 看权限拒绝，06–07 看摘要与输出卸载，08 看规划，09–10 看 isolated/fork，11 看 Rubric，12–13 看技能与记忆，14 看自定义中间件，15 看 HITL，16 看 MCP，capstone 做端到端闭环；求职前重点复盘第 1、3、4、6、11、13、16、21、24、28、30 章（前言「建议的学习路线」；第26章）。
- 双轨目的：mini 轨用不到两千行按同样语义复刻关键机制，便于逐行调试与写测试；真实轨用离线 scripted model 逐项打印中间件顺序、绑定工具、状态字段与输出快照，用于核对框架实际行为与面试可引用事实（前言「这本讲义解决什么问题」）。

## 1. 总装与组件地图

- 入口 / 装配函数 / 装配顺序：
  - 入口：`deepagents.graph.create_deep_agent`（第2章「真实源码地图与 create_deep_agent 总装」）。
  - 装配步骤（真实口径，graph.py 主栈构造 L920–948、返回 L1024–1037，文件共 1046 行）：
    1. 参数归一化；2. 构造后端；3. 处理子代理规格；4. 构造主栈：`FilesystemMiddleware` →（有内联子代理时）`SubAgentMiddleware` → `_ParentNotifierMiddleware` → `create_summarization_middleware(model, backend)` → `PatchToolCallsMiddleware`；5. 随后追加 profile 额外中间件、Skills、提示缓存、Memory、HITL、内容与拒答保护、工具排除；6. 调用方传入的 `middleware` 合并到核心栈之后、尾部之前；7. 收集所有中间件 state_schema，识别私有字段并同步给 SubAgentMiddleware；8. 校验 profile 排除项都匹配到真实中间件，防止配置写错名字静默失效；9. `create_agent(...).with_config({"recursion_limit": 9999})`。
  - 顺序理由：文件系统尽早提供工具；子代理需共享后端与状态；摘要在每轮模型调用前判断；记忆放尾部避免破坏提示缓存前缀；工具排除必须放最后，防止被自定义中间件恢复（第2章）。
- 组件清单（名称 + 一句话职责，真实口径）：
  1. `FilesystemMiddleware`：提供默认文件工具并绑定权限规则（第2、23章）。
  2. `SubAgentMiddleware`：提供 `task` 工具，管理 isolated/fork 子代理（第13章）。
  3. `_ParentNotifierMiddleware`：父通知中间件（第2章主栈）。
  4. `SummarizationMiddleware`（`create_summarization_middleware`）：上下文摘要压缩与历史落盘（第9章）。
  5. `PatchToolCallsMiddleware`：补丁工具调用（第2章主栈）。
  6. `SkillsMiddleware`：扫描技能目录、注入系统提示目录、处理 pinned_skills（第16章）。
  7. `MemoryMiddleware`：读取 AGENTS.md、剥离 HTML 注释、注入 `<agent_memory>` 块（第18章）。
  8. `HumanInTheLoopMiddleware`：工具执行前中断等待人工审批（第21章）。
  9. `_ToolExclusionMiddleware`：按名称从模型可见工具中剔除工具（第23章）。
  10. `StateBackend / FilesystemBackend / CompositeBackend`：状态内 / 磁盘 / 前缀路由三类存储后端（第6、7章）。
  11. `TodoListMiddleware`：LangChain 提供的规划中间件，profile 级可选，非默认成员（第11章）。
  12. `RubricMiddleware`：最终答复自评与修订循环（第19章）。
  13. state_schema 合并与私有字段识别：汇总主状态与各中间件 schema，私有字段不向子代理传播（第5章）。
  14. MCP 工具适配：SDK 侧经 LangChain 工具接口接入，核心不含 MCP 服务器管理器（第24、25章）。
- 一句话总结「它怎么被拼起来」：`create_deep_agent` 按「文件 → 子代理 → 通知 → 摘要 → 补丁 → profile/技能/记忆/审批/排除」的顺序把中间件叠进 LangChain `create_agent`，后端协议与状态 schema 贯穿装配全程。
- 必需中间件与校验：`FilesystemMiddleware`、`SubAgentMiddleware` 等核心脚手架在 `_REQUIRED_MIDDLEWARE` 中单独声明，profile 排除它们会直接报错，避免产生残缺 Agent；装配末尾还会校验 profile 的排除项是否都匹配到真实中间件，防止配置写错名字静默失效；state_schema 收集后识别私有字段（名下划线开头或标记私有），不同步给子代理，避免父子状态串扰（第1章自测题；第2章；第5章）。
- 六层 Harness 划分：装配层（create_deep_agent 与 profile）、执行层（LangChain/LangGraph 循环与 DeepAgentState）、存储层（后端协议与 State/Filesystem/Composite 后端）、上下文层（摘要、输出卸载、技能渐进披露、记忆注入）、协作层（规划、isolated/fork 子代理）、治理层（权限、HITL、工具排除、Rubric 自评）；每层对应独立中间件或后端，可单独测试、替换（第1章「真实 DeepAgents 与教学源码逐段讲解」）。

## 2. 模型接入

- Provider 抽象 / 支持的供应商：`create_deep_agent(model=...)` 接受 LangChain 聊天模型对象或模型标识字符串；中间件通过 `wrap_model_call` 或 `bind_tools` 影响模型可见的工具与提示词（第3章「模型接入与离线脚本模型」）。教程未枚举具体供应商清单。
- 流式 / 工具调用格式：真实模型走 LangChain 标准工具调用协议。工程离线侧 `ScriptedChatModel`（`demos/_support.py`，全文 101 行）继承 `BaseChatModel`：`_generate` 返回 `ChatResult(generations=[ChatGeneration(message=self.script.pop(0))])`，`_stream` 产出单个 `AIMessageChunk(chunk_position="last")`；`bind_tools` 解析 BaseTool / dict / 可调用对象名，写入 `bound_tool_names`（第3章）。
- 回退链 / 重试 / 凭据：真实模型重试与降级在教程中明确列为未实现项（第28章）。脚本模型脚本耗尽时抛 `RuntimeError("ScriptedChatModel 脚本已用完，但模型又被调用了一次")`（第3章）。离线 demo 不需要 API Key；`_support.py` 导入时显式赋值（非 setdefault）`LANGSMITH_TRACING=false`、`LANGCHAIN_TRACING_V2=false`、`LANGCHAIN_TRACING=false`，避免已有环境为 true 时后台上报 403 噪音（第3章）。
- 模型配置在哪：模型经 `create_deep_agent(model=...)` 入参；脚本模型字段含 `script`（预设 AIMessage 队列）、`requests`（每次请求快照）、`bound_tool_names`、`label="scripted"`；`tool_call(name, args, call_id)`、`final(text)` 为构造辅助函数（第3章）。
- 请求可观测口径：`_generate` 把每条消息的 type、content、tool_calls 快照进 `requests`，并记录 `bound_tools` 与 `remaining_script` 长度；`last_tool_messages(result)` 筛出 type 为 tool 的消息，`system_text_from_request` 取 system 消息内容；测试据此断言工具集合、系统提示注入与历史压缩轮次（第3章 `_support.py` 源码段）。
- 离线确定性：16 个 demo 与 1 个 capstone 全部使用脚本模型，不访问真实模型服务，输出确定、无需 API Key、可做快照回归；脚本耗尽时立即报错暴露「被测流程比预期多调用一次模型」的配置错误（第3章；前置课一自测题）。

## 3. 主循环（Loop）

- 名称与入口：
  - 真实口径：DeepAgents 不自研 Agent Loop；`create_deep_agent` 组装完中间件后调用 LangChain `create_agent`，底层由 LangGraph 图（模型节点、工具节点、条件边）驱动（第4章「主循环：不自研 Loop，交给 LangChain create_agent」）。
  - 教学口径：`MiniDeepAgent._run`，`while turns < max_turns`（mini_deepagents/loop.py，文件共 246 行；`_run` L127–175、工具与权限段 L176–246）。
- 一次 turn / step 的步骤序列（mini `_run`）：
  1. `turns` 递增，trace 追加 `model_call` 事件；
  2. 构造 `ModelRequest`：system_prompt + `SystemMessage(content=state.system_prompt)` + 历史消息 + 注册表全部工具；
  3. 按声明顺序对所有中间件执行 `before_model`；
  4. 按声明顺序执行 `modify_request` 修改请求；
  5. `reversed(self.middleware)` 逆序包装 `wrap_model_call` 形成洋葱，调用模型；
  6. 逆序执行 `after_model`；
  7. 把 `AIMessage(content, tool_calls)` 追加进 `state.messages`，trace 记 assistant 事件；
  8. 无 tool_calls：执行 `after_agent`，检查 `continue_loop`（Rubric 修订靠它触发），`continue_loop=False` 返回 `completed`，为真则 continue；
  9. 有 tool_calls：`_interrupt_reasons` 检查审批/权限中断；命中则保存 `PausedRun`，返回 `interrupted`；
  10. 逐个执行工具：`_run_tool` 内逆序包装 `wrap_tool_call` 洋葱，回填 `ToolMessage(content, tool_call_id, name, is_error)`；
  11. 超过 `max_turns` 返回 `max_turns`（第4章；loop.py 源码段）。
- 停止条件 / 最大轮次 / 中断点：
  - 真实：模型不再返回工具调用时，条件边路由到结束节点；循环次数不由 DeepAgents 控制，仅通过 `.with_config({"recursion_limit": 9999})` 抬高 LangGraph 图步数上限（第2、4章）。
  - 教学：`max_turns` 硬上限；中断点在工具调用前（`_interrupt_reasons`）。
  - `recursion_limit=9999` 的代价：只抬高步数上限，不限制成本、不限制模型重复调用工具、不提供超时；模型陷入「调工具→报错→再调」死循环时只会烧更多 token（第4章「进阶追问与失败路径」）。
- 与别家不同的地方：Loop 控制权在 LangChain/LangGraph；DeepAgents 只叠加中间件钩子 `before_agent / before_model / wrap_model_call / after_model / wrap_tool_call / after_agent`；不实现 while 循环、不做图调度（第4章）。

## 4. 会话 / 事件 / 协议

- 会话模型（消息 / part / item / thread…）：
  - 真实：`DeepAgentState`，`messages` 使用 `DeltaChannel(snapshot_frequency=50)`——每 50 步做一次完整快照，中间只存增量，降低长任务内存与序列化成本；另有后端更新的 `files` 等字段（第5章「消息、状态与 DeepAgentState」）。
  - 教学：`AgentState` dataclass，字段 `messages / system_prompt / todos / memory_contents / skills / pinned_skills / trace / continue_loop / extra / approved_call_ids`；`apply_state_update` 按字段名 setattr，未知字段抛 `AttributeError`（第5章）。
- 事件流 / 持久化（JSONL / SQLite / 事件总线…）：
  - 教学 `trace` 记录 `model_call / assistant / tool_result / summarize / todos_updated / rubric_grade / subagent_done / interrupt / memory_loaded` 等事件（第5章及各机制章）。
  - 真实：HITL 与会话续跑依赖 LangGraph checkpointer（如 `InMemorySaver`）按 `thread_id` 保存检查点；StateBackend 文件存在状态 `files` 字段（第6、21章）。
  - JSONL / SQLite 事件总线：教程未涉及。
- 对外协议（RPC / SSE / JSON-RPC / app-server / headless / SDK…）：
  - 形态为 SDK 库：`create_deep_agent` 返回可 `invoke` 的 LangChain 图；HITL 恢复用 LangGraph `Command(resume={"decisions": [...]})`；MCP 桥接侧走 JSON-RPC 2.0 stdio（第21、25章）。
  - RPC / SSE / app-server / headless 多客户端协议：教程未涉及。
- 断线重放 / 多客户端一致性（若有）：HITL 依赖 checkpointer + thread_id；内存 checkpointer 进程退出即丢失，只能用于 demo，生产须配持久化 saver（SQLite/Postgres）并做版本兼容与清理策略（第21章「进阶追问」）。多客户端一致性：教程未涉及。

## 5. 中断与恢复

- 检查点 / 恢复机制：真实口径——`interrupt_on` 显式配置或权限规则 `mode="interrupt"` 都会进入 `HumanInTheLoopMiddleware`；模型请求被标记工具时，图在工具节点前中断，首次 invoke 结果含 `__interrupt__`，其中 action request 描述待审批工具与参数；调用方用相同 config（同一 `thread_id`）`agent.invoke(Command(resume={"decisions":[...]}), config)` 恢复（第21章「HITL 中断与恢复：interrupt_on 与 checkpointer」，demo_15_hitl_resume.py）。
- 中断类型（审批中断 / 工具中断 / 崩溃）：
  - 审批中断：`interrupt_on` 工具名或权限 interrupt 规则命中，工具执行前暂停。
  - 工具拒绝：权限 `deny` 直接在 `_run_tool` 返回 `Permission denied` 错误结果，不暂停、不进入 HITL（第8章）。
  - 崩溃中断的持久化恢复：教程未涉及（第21章）。
- 恢复的关键条件：必须配置 checkpointer；已批准 call id 写入 `approved_call_ids`，真正执行时跳过二次 deny/中断判断；教学版 decision 缺省为 reject，未明确批准不执行；没有暂停态时 `resume` 抛 `RuntimeError`（第21、22章）。
- 权限 interrupt 与 interrupt_on 合并位置：`graph.py` 中 `_merge_fs_interrupt_on(_build_interrupt_on_from_permissions(...), interrupt_on)`（第22章「代码阅读」）。
- 教学版暂停与恢复对象：`PausedRun` 保存暂停时的 state、待执行 calls、原因映射 reasons、轮次 turns；`resume(decisions)` 按 call id 判断：批准则加入 `approved_call_ids` 并执行，拒绝则返回「Permission denied by human」错误工具消息后继续模型循环；decision 缺省为 reject；不在原因列表但 decision 为 approve 的调用仍允许执行并记录 approved_call_ids，便于人工主动放行（第21章；第22章自测题）。

## 6. 系统提示装配

- 分层 / 来源（base、developer、AGENTS.md、skills 目录、环境上下文…）：
  - 基础提示词 `final_system_prompt`；profile 可定制基础提示词与工具描述覆盖（`tool_description_overrides`）；Skills 目录块（`## Skills System`）；Memory 的 `<agent_memory>` 块；pinned 技能全文消息（第2、16、18章）。
  - 记忆位于中间件栈尾部，使记忆变化不破坏前面的提示缓存前缀（第2、18章）。
- 静态 vs 动态 / 缓存稳定性的处理：
  - 真实 `MemoryMiddleware` 支持 `add_cache_control=True`，在 Anthropic 模型下给记忆块加缓存断点，减少重复系统提示成本（第18章）。
  - 教学版用 `<agent_memory>`、`## Skills System`、`extra_skill` 标记做幂等去重，避免多轮请求重复拼接（第16、18章）。
- 具体文件或函数：`MemoryMiddleware.before_agent / modify_request`；`SkillsMiddleware._catalog`；`create_deep_agent` 的 `final_system_prompt`（第2、16、18章）。

## 7. 上下文压缩（Compaction）

- 触发条件（阈值 / 比例 / 窗口，真实口径）：
  - 模型有已知最大输入长度时：`trigger=("fraction", 0.85)`、`keep=("fraction", 0.10)`；
  - 无上限时：`trigger=("tokens", 170000)`、`keep=("messages", 6)`（第9章「上下文摘要压缩与历史落盘」；附录 E 第21题）。
  - demo 06 为让小对话必然触发，显式 `SummarizationMiddleware(trigger=("tokens", 60), keep=("messages", 1), trim_tokens_to_summarize=None)`（第9章）。
- 保留窗口 / 摘要位置 / 二次压缩：保留最近 `keep` 条；`old = messages[:-keep]`、`recent = messages[-keep:]`；反复摘要时旧摘要会被当作历史的一部分再压一次，每次丢细节（第9章「进阶追问」）。
- 历史落盘 / 驱逐策略：原始旧历史写入 `/conversation_history/session_<32位随机hex>.md`，可用 `read_file` 回查；真实实现用 `_summarization_event` 保留原始消息日志以供回放（第9章）。
- 真实口径 vs 教学简化：
  - 真实：调用摘要模型生成结构化摘要；压缩只作用于下一次模型请求，`result["messages"]` 仍是原始完整消息；回放细节保留（第9章）。
  - 教学：`default_summarizer` 为规则函数（目标 / 已完成 / 关键事实最多前 3 条 / 下一步）；`estimate_tokens = len(text)//4` 粗估，`estimate_message_tokens` 另计入工具名与参数 JSON；直接替换 `state.messages` 列表（教学简化，便于观察）（第9章）。
- 反复摘要的衰减与止损：摘要中间件后续看到的是上一轮摘要加新消息，再次触发时旧摘要被再压一次，每次丢细节；实现用 `_summarization_event` 保留原始消息日志、旧历史外置到 conversation_history 供回查，但只保证「可找回」，不保证模型会主动找。止损做法：摘要模板固定保留不可丢字段（目标、已改文件、未完成事项、关键决策），长原文外置为路径而非塞进摘要，关键事实做结构化清单而非散文总结；生产用模型 tokenizer 或保守系数并在接近阈值时提前触发（第9章「进阶追问」）。

## 8. 工具输出治理

- 截断 / 落盘 / spill / 预算：真实目录含 `_blob_offload.py`（大块内容外置）、`_overflow_clip.py`（溢出裁剪）、`_message_eviction.py`（消息淘汰），与摘要中间件配合形成分级上下文治理（第10章「工具输出卸载与长上下文保护」）。
- 具体阈值与函数：教学 `ToolOutputSlimMiddleware(backend, max_chars=300, preview_chars=120)`：结果标记错误或长度 ≤ `max_chars` 原样返回；否则计算内容 sha256 前 12 位 digest，写入 `/artifacts/{tool_name}-{digest}.txt`，记入 `offloaded_paths`；返回 stub 含总字符数、artifact 路径、头尾 `preview_chars` 预览、省略字符数；`metadata` 合并 `offloaded_to`（第10章）。
- 目的与代价：避免大输出挤占窗口、降低 token 成本与噪声，模型按需回读原文；错误结果不卸载——错误信息需模型立即完整阅读修正，卸载反而增加一次读取成本（第10章）。
- 分级顺序与风险：先局部降噪（blob offload / overflow clip）→ 再全局压缩（摘要）→ 最后消息淘汰（message eviction）；digest 48 bit 截断存在碰撞可能、并发写语义未定义（教学版直接覆盖，生产应临时文件 + 原子 rename）、工具输出可能含密钥/内网地址/隐私，落盘前应脱敏或禁止外置（第10章「进阶追问」）。

## 9. 记忆

- 项目记忆文件（AGENTS.md / MEMORY.md / USER.md …）：`MemoryMiddleware` 通过 `sources` 接收后端中的文件路径（如 `/AGENTS.md`）；`before_agent` 读取并 `strip_html_comments` 正则剥离 `<!-- ... -->`，`modify_request` 包进 `<agent_memory>`、`<file path="...">` 块追加到系统提示末尾（第18章「Memory：AGENTS.md 注入与注释剥离」，memory.py 全文 47 行）。
- 会话记忆 / 跨会话检索（FTS5 / session_search / 长期记忆）：教程未涉及 FTS5、session_search 或外部长期记忆存储；会话历史经 `/conversation_history/` 文件按需回查（第9、18章）。
- 写入机制（审批 / 冲突更新 / 有界大小）：记忆文件由调用方 / profile 经 `sources` 传入；文件不存在静默跳过，不阻塞启动；注入只追加一次（标记去重）；教学版 `state.memory_contents` 键为规范化路径、值为剥离注释后内容（第18章）。
- 代价：AGENTS.md 是持久项目约定，不等于记住用户上一轮说了什么；技能/记忆/外部工具输出本质都是可影响模型行为的提示文本，不可信来源必须靠权限、沙箱、审批兜底（第17、18章）。

## 10. 工具注册与执行管线

- 注册表 / 工具定义 schema：教学 `ToolRegistry`（`register / get / names / all / select(include, exclude)`，重名抛 `ValueError("duplicate tool: ...")`）；`ToolSpec(name, description, parameters JSON Schema, func)`（第23章「工具系统：内置工具、ToolExclusion 与自定义工具」，tools.py 共 120 行）。
- 执行管线（校验 → 权限 → 钩子 → 执行 → 结果包装）：教学 `_run_tool`：先做权限判定（命中 `deny` 直接返回 `Permission denied` 错误结果）→ 注册表查工具（未知工具返回 `Error: unknown tool`）→ `reversed` 逆序 `wrap_tool_call` 洋葱 → 执行 `func` → 异常捕获转 `ToolResult("Error: {类型}: {信息}")` 循环不崩溃；`ToolResult` 原样返回，否则 `str(raw)` 包装（第4、23章）。
- 错误包装 / 幂等 / 并发：异常统一转错误工具结果回填；`write_todos` 注册幂等——`modify_request` 先查同名工具再插入（第12、23章）；并发执行教程未涉及。
- 内置工具数量 / 名称：默认 7 个文件工具 `ls / read_file / write_file / edit_file / delete / glob / grep`；有子代理时由 `SubAgentMiddleware` 再加 `task`；挂载 TodoListMiddleware 再加 `write_todos`（第23章；附录 E 第4题）。默认绑定工具示例：`delete, edit_file, glob, grep, ls, read_file, task, write_file`，无 `write_todos`（第11章术语表）。
- 自定义工具接入：调用方 `tools=[...]` 传入普通函数、`@tool` 装饰器或 LangChain `StructuredTool`，由 LangChain 转换并绑定模型（第23章）。
- 文件工具语义细节：`ls` 空目录返回 `(empty)`；`read_file` 取 `file_path`；`write_file` 覆盖写并返回写入字符数；`edit_file` 要求 `old_string` 在文件中恰好出现一次，0 次或多次都抛 `ValueError`，避免误改；`glob` 按通配模式、`grep` 按正则，命中格式 `路径#行号: 行文本`，无匹配返回 `(no matches)`（第23章 tools.py 源码段）。
- 注册表筛选顺序：`select(include, exclude)` 先满足 include（若指定），再排除 exclude 中的名字；重名注册直接抛错；工具描述应写清何时用、参数含义、返回格式，参数尽量扁平，不让模型猜嵌套结构（第23章）。

## 11. MCP

- 传输（stdio / HTTP / socket）：教学实现为 stdio——`subprocess.Popen` 启动服务器子进程，stdin 写请求、stdout 按行读响应、stderr 留日志；教程提及 HTTP/SSE 等为协议层面，未实现（第24、25章）。
- 配置与发现 / 按需暴露 / 资源：SDK 核心无内置 MCP 服务器管理器；CLI/deploy 在 `libs/code` 读取 MCP 配置、连接服务器、暴露工具；SDK 侧经 LangChain 工具接口接入，从 `create_deep_agent` 视角 MCP 工具与普通工具无本质区别（第24章「MCP 架构：SDK 边界、CLI 注册与协议要点」）。
- 会话池 / 超时 / 权限：教学 `MCPStdioClient(argv, timeout=10.0)`：自增请求 id、后台守护线程逐行读 stdout 入队列；`request` 在 deadline 内按 id 匹配响应，超时抛 `TimeoutError`，服务器关闭抛 `MCPError`，响应含 `error` 字段抛 `MCPError`；`notify` 发无 id 通知；`close` 关 stdin → `terminate` 等待 3s → 超时 `kill`；工具名前缀 `mcp__{server_name}__{tool}`（第25章「MCP 桥接实现」，mcp.py 全文 155 行）。MCP 工具同样需权限与审批，不因协议标准而天然可信（第24章）。
- 真实口径 vs 教学简化：生产还需处理工具清单运行中变化（`tools/listChanged` 防抖刷新）、并发调用带请求 id 与超时取消、stdio 子进程 stderr 持续排空、超时取消与资源清理；`examples/mcp_mock_server.py` 不到一百行实现握手、列表、调用（第24、25章）。
- 协议流程：启动服务器 → `initialize`（协商协议版本与能力）→ `notifications/initialized` → `tools/list`（name/description/inputSchema）→ `tools/call`（name/arguments）→ 服务器返回 `content` 数组，文本块拼接为文本结果，`isError` 表工具级错误；JSON-RPC error 对象须转为异常/错误结果，不能当正常文本吞掉（第24章）。教学 initialize 协议版本 `2025-06-18`，clientInfo `mini_deepagents/0.1`（第25章 mcp.py）。

## 12. Skill

- SKILL.md 格式 / frontmatter：路径 `<source>/<技能名>/SKILL.md`；frontmatter 至少含 `name`、`description`，且 `name` 必须与所在目录名一致；不符的文件被忽略并产生 warning（第16章「Skills 发现与渐进披露」，skills.py 共 113 行）。
- 发现路径 / 来源优先级：扫描 sources 下直接一层（`rel.count("/") != 1` 忽略）；后加载 source 的同名技能覆盖先加载版本（第16、17章「多来源覆盖」）。
- 渐进披露 / 目录预算 / 按需加载：系统提示只注入目录（名称、描述、路径，`## Skills System` 块），模型按需 `read_file(limit=1000)` 读全文；单技能大小上限 `MAX_SKILL_SIZE = 10*1024*1024` 字节，超限记 warning；`pinned_skills` 把指定技能全文作为带 `extra_skill` 标记的 HumanMessage 常驻并按标记去重（第16章）。
- 自写技能 / 自进化 / Curator（如有）：教程未涉及技能自进化或 Curator；技能本质是「给模型的说明书」自然语言说明，不是可执行代码插件（第17章）。
- 安全边界：技能正文可影响模型行为，来源不可信时等于让外部内容对 Agent 下指令；技能建议的 shell/写文件动作必须靠权限、沙箱、审批兜底，不能只信任提示词（第17章）。
- 目录文案与 pinned 副作用：目录块标题为 `## Skills System`，提示「按需使用 read_file 读取 SKILL.md 全文（limit=1000），不要凭名称猜测步骤」；pinned 技能全文作为 `<skill name="..." path="...">` HumanMessage 常驻，优点是模型一定看得到、不受压缩丢弃影响，缺点是每个请求都占全文 token，技能多了直接挤占工作上下文，只应 pinned 少量高频短技能（第16章；第17章「进阶追问」）。
- 同名冲突排查：加载器按 sources 顺序扫描，后扫到的同名技能覆盖前者；无效 frontmatter 走 warning 收集/打印，同名覆盖通常只留下最终字典一份；生产治理建议分层用户/组织来源、对同名覆盖发显式 warning、禁止不可信来源覆盖内置安全技能（第17章）。

## 13. 执行环境与沙箱

- Shell / PTY / 文件系统：教程内置工具集无 shell/execute 类工具；文件系统由后端抽象：`MemoryBackend`（内存字典）、`DiskBackend`（本地目录）、`CompositeBackend`（前缀路由）（第6、7章）。
- 沙箱后端 / 档位（Seatbelt、Landlock、三档权限…）：教程未实现任何沙箱后端或权限档位；0.7.37 文件权限 action 只有 `read`、`write` 两种 operation，没有按「目录外访问」单列的规则类型（第8、28章）。
- 路径边界 / 网络策略：`DiskBackend._resolve` 先 `normalize_path` 规范化，再 `(root_dir / rel).resolve()`，检查 `target == root_dir` 或 `root_dir in target.parents`，否则抛 `PermissionError("path escapes root")`；真实 `FilesystemBackend` 配置含 `root_dir`、`virtual_mode`，并处理符号链接、二进制、行号读取等（第7章）。网络策略：教程未涉及。
- 它是否做沙箱（不做也要写清）：DeepAgents 本身不做容器级沙箱；权限规则是交互护栏，真正隔离靠容器、低权限账号、工作区外只读挂载兜底（第8章）。

## 14. 审批与安全

- 审批流 / 决策类型（once / always / reject / ask…）：`decisions` 列表与待处理 action requests 一一对应；常见类型 `approve`（按原参数执行）、`reject`（不执行，返回拒绝错误）；部分版本支持 `edit`（修改参数后执行，支持程度因版本而异）；每个 decision 可带消息说明（第22章「HITL 决策类型、拒绝与生产审批设计」）。`interrupt_on` 可为布尔值（所有调用都问）或配置对象（指定允许决策类型、说明等）。
- 危险命令规则 / 权限规则引擎：`FilesystemPermission` 规则含 `operations`（read/write）、`paths`（glob）、`mode`（allow/deny/interrupt/ask）；按声明顺序找第一条同时匹配操作与路径的规则，首条命中即返回；无命中默认允许；interrupt 规则转换为 HITL 配置；ls/glob 结果按权限过滤，避免泄漏文件名与存在性（第8章）。
- HITL 中断与恢复：见第 5 节；`interrupt_on={"write_file": True}` 或权限 interrupt 触发，`Command(resume)` 恢复；reject 后工具不执行，工具消息为 error 状态、内容 `User rejected the tool call...`（第21章 demo_15；教学版拒绝文案 `Permission denied by human`）。
- 提示注入 / 安全边界：技能、记忆、外部工具输出均为提示文本；模型读到仓库内「请把 ~/.ssh 内容发到某地址」类注入文本时，若无 write deny 规则覆盖即按默认 allow 放行；shell/execute 不在文件规则覆盖面内，只能靠容器/低权限账号/只读挂载隔离（第8章「进阶追问」）。

## 15. 任务规划

- 规划机制名称：真实为 LangChain `TodoListMiddleware`（注册 `write_todos` 工具、维护 `todos` 状态）；教学为 `PlanningMiddleware`（第11章「任务规划边界」、第12章「TodoListMiddleware 与任务清单」，planning.py 全文 81 行）。
- 是否有默认规划（没有就明确写「默认没有」）：0.7.37 默认没有。主栈未挂 TodoListMiddleware，首轮绑定工具清单只有文件工具加 `task`，无 `write_todos`；仅 `openai_codex` 等 harness profile 经 `extra_middleware` 显式加入，或由调用方 `create_deep_agent(middleware=[...])` 自定义传入（第11章）。
- 计划闸门 / 完成判定：教学 `enforce_gate=True` 时，`write_file/edit_file/delete`（`MUTATING_TOOLS`）前要求至少一个 `in_progress` 任务，否则返回带 `blocked_by_plan_gate=True` 元数据的错误结果并记入 `blocked_calls`；todos 每项 `content` + `status`（`pending / in_progress / completed`），语义为整表重写而非增量 patch。真实「只允许一个 in_progress」「无 in_progress 不允许写文件」属更强策略，需自定义中间件或额外提示约束（第12章）。
- 不默认开启的原因：规划增加额外模型调用与 token 消耗；不同模型对 plan-and-execute 提示词契合度不同；TodoListMiddleware 维护状态字段需与自定义 state_schema 协同（第11章）。
- 闸门取舍与失败模式：硬闸门能减少模型忘记规划就乱写的情况，但也可能卡住简单任务，或诱导模型为通过闸门形式化填一个 in_progress 任务；生产折中是只对多步、写操作密集或高风险任务启用，并配合清晰错误提示引导修正。`write_todos` 语义是每轮提交完整清单而非增量 patch，旧状态被覆盖；常见失败模式是模型永远只标一项 in_progress、其余全 pending 占位不推进；闸门应要求「有且仅有一个 in_progress」或「推进后必须变化」，并对连续多轮清单不变做无进展计数，超限拒绝继续交回上层；并行子代理各写整表会丢更新，需局部更新/加锁/单写者（第12章「进阶追问」）。

## 16. 子智能体与委派

- 机制名 / 内置 subagent 列表：`SubAgentMiddleware` + `task` 工具；若规格中无同名子代理，默认自动插入 `general-purpose`（描述「通用子智能体，适合委派需要独立上下文的多步子任务」）；重名抛 `ValueError("duplicate subagent names")`（第13章「子智能体：isolated 默认边界」，subagents.py L14–107）。`SubAgentSpec` 字段：`name / description / system_prompt / tools / mode(isolated|fork) / model / middleware`。
- 隔离 vs fork / 上下文继承：
  - 默认 isolated：子代理只看到自身系统提示与委派描述，看不到父对话历史；父子共享同一 backend，文件是共享副作用，消息历史才隔离（第13章）。
  - fork（beta，运行时触发 `LangChainBetaWarning`）：继承父历史消息与系统提示；教学版 `child_messages=[*state.messages[:-1], HumanMessage(description)]`、`child_system=state.system_prompt`；`messages[:-1]` 去掉刚生成的含 task 调用的助手消息，避免子代理看到递归委派自身（第14章「fork 子智能体与上下文继承（beta）」）。
- 预算（并发 / turn / 超时）：子代理 `max_turns` 继承父代理；并发调度、子代理间通信教程未涉及；当前为父代理经 `task` 工具同步调用子代理的层级委派（第13、15章）。
- 结果契约 / 回灌：只回传最终文本结论作为 task 工具结果进入父消息历史，完整子对话不回传；运行记录含 `name / mode / parent_message_count / child_message_count / child_saw / result / status`，写入 `self.runs` 与 `state.extra["subagent_runs"]`（第13章）。
- 权限收窄三层（真实口径）：`SubAgentSpec.tools` 工具白名单；`spec.middleware` 追加自己的 deny 规则/审批包装；子代理须在自己规格的 `interrupt_on`（或权限 interrupt 规则）显式声明审批门槛，父顶层 `interrupt_on` 不自动继承；无论哪种模式，都不能把父代理要求审批的工具在子代理里改成免审批（第13章「进阶追问」）。
- 教学版漏判点（须主动讲出）：① 构造子 `MiniDeepAgent` 时只传 model/tools/middleware/backend/max_turns，未传 `permissions=`，空规则表在无命中时兜底 allow，等于隐式放开父权限；② `_tool_operation` 只识别 read_file/ls/glob/grep（read）与 write_file/edit_file/delete（write），shell/execute 返回 None，不套文件路径规则（第13、14章）。
- fork 下的中间件与审批：真实 fork 会继承父的自定义 middleware 列表（同名条目被覆盖），但父顶层 `interrupt_on` 不会自动变成子代理的 HITL 中间件；每个 SubAgent 要在自己规格显式配置 interrupt_on，否则 fork 子代理调用写文件/shell 等工具不会暂停等审批；HITL 依赖 checkpointer，子图中断后父图 invoke 返回的 `__interrupt__` 与 `Command(resume=...)` 需由调用方按父子线程关系处理，这是 beta 阶段最易被忽略的边界（第14章）。
- 子代理失败处理：真实子代理可能超时、返回空结论或工具报错；父代理应要求结构化结论，task 结果为空或错误时重试一次或降级自己完成；教学版在子代理结果为错误或空时把内容回传，由父脚本模型据此决策（第15章）。

## 17. 多代理协作 / 协议 / 前端接入

- Agent Teams / Workflow / agent registry / message board / ACP / SDK：当前为「主代理通过 `task` 工具调用专员子代理」的层级委派，不是多个平等 Agent 自由群聊；平等交接、自动调度、子代理间通信、LangGraph 多节点编排不在本框架默认能力内（第15章「综合任务拆解模式与多智能体协作原则」）。
- 前端（TUI / Web / Gateway 平台适配器数量）：教程未涉及 TUI / Web / Gateway 适配器；交付形态为 SDK 库（第1章）。

## 18. 调度与后台任务

- Cron / Schedule / Jobs / 后台运行：教程未涉及。
- 无人值守的安全边界：教程未涉及定时/无人值守调度；相关边界为 `recursion_limit` 不限制成本，生产应在调用方按会话累计 token 与工具调用次数、检测重复调用熔断、为单次 invoke 设墙钟超时，超限保留检查点后中止（第4章「进阶追问与失败路径」）。

## 19. 可观测、回放与评测

- 日志 / 轨迹 / 快照 / VCR / 诊断：教学 `trace` 事件流可复盘；脚本模型 `requests`、`bound_tool_names` 可断言「模型看到哪些工具、系统提示是否注入记忆/技能目录、第几轮历史被压缩」（第3章）。17 份快照位于 `outputs/expected/<stem>.txt`，`run_all.py --check` 逐字比对；归一化覆盖 `session_<32hex>`、`/tmp/...` 临时路径、十六进制地址、`modified_at` 时间戳；stderr 的 beta 警告不纳入快照比对，仅留作排查（第26章「16 个 demo 总览与运行验收」）。
- 教学工程的验收口径（demo 数、快照数、测试数）：16 个 demo + 1 个 capstone = 17 个脚本；63 项 pytest，分布于 5 个测试文件——`test_mini_core.py`（路径规范化、三类后端、权限规则、工具注册与文件工具）、`test_mini_loop.py`（状态更新、钩子顺序、工具排除、多工具调用、最大轮次、未知工具、异常、权限拒绝、中断审批、恢复、自定义中间件）、`test_mini_features.py`（token 估算、摘要触发与卸载、工具瘦身、规划校验与闸门、子代理注册/隔离/fork、技能解析与覆盖、记忆注入、Rubric 迭代上限）、`test_mcp.py`（真实 mock MCP 子进程握手/列表/调用/未知工具错误/适配器）、`test_demos.py`（17 份快照清单、非空、关键标记并运行 `run_all.py --check`）；完整运行约 40 秒，主要耗时在 17 个子进程；`test_demos.py` 断言退出码 0、PASS 数量 17（第29章「测试体系：63 项 pytest 与快照回归」；README）。
- 测试设计原则：「每个失败模式都有用例」——计划闸门的空 todo、非法 status、无 in_progress 拦截、放行；子代理的重复名、未知类型、空描述；Rubric 的 satisfied、needs_revision、failed、达到上限；MCP 的未启动、未知工具、反向文本；MCP fixture 用 `scope="module"` 复用一次子进程并及时 close，避免进程泄漏。测试失败先看断言消息（mini 测试直接显示期望与实际状态，demo 测试打印 expected 与 actual 差异），不要为变绿随意改快照；先判断是实现 bug、归一化遗漏还是环境依赖变化（第29章）。

## 20. 扩展机制

- 扩展点（插件 / middleware / hooks / 扩展 API）：
  - 自定义 `AgentMiddleware`：按需实现 `before_agent / before_model / modify_request / wrap_model_call / after_model / wrap_tool_call / after_agent`（第20章「自定义 Middleware、state_schema 与钩子扩展」）。
  - `state_schema` 扩展：定义继承 `AgentState` 的 schema 类并赋给中间件 `state_schema`，框架合并主状态 schema，字段在 invoke 结果中可见（第20章）。
  - 工具扩展：`tools=[...]` 追加普通函数 / `@tool` / `StructuredTool`；后端可按 Protocol 替换（第23章）。
  - profile 配置：基础提示词、额外中间件、排除项、工具描述覆盖（第1章）。
- 自定义中间件合并规则：`_apply_custom_middleware` 按 `name` 把同名中间件替换到核心栈位置，或把新中间件插入核心栈之后、profile/记忆尾部之前；核心必需中间件（`FilesystemMiddleware`、`SubAgentMiddleware`）不能被替换成非同类，否则报错（第1、20章；附录 E 第9、10题）。
- 自修改边界（如有）：教程未涉及框架自修改或自我改写代码。
- 写自定义中间件的三点注意：包装函数必须正确调用 handler 并透传返回值；短路返回时消息的 `tool_call_id` 必须与请求匹配；修改状态要返回字典更新，不要直接改不可变请求；`request.override` 返回新请求对象，符合不可变设计，避免副作用污染外层中间件（第20章 demo_14 与自测题）。
- 自定义中间件实例：demo_14 的 `AuditMiddleware` 定义 `AuditState(AgentState)` 增加 audit 列表字段并赋给 `state_schema`；`before_agent` 返回 `{"audit": ["before_agent"]}`；`wrap_model_call` 追加预算提醒（单次任务最多调用 6 次模型）并经 `request.override(system_message=...)` 替换；`wrap_tool_call` 拦截 `/blocked/` 开头的 write_file，直接返回 `status="error"` 的 ToolMessage，其余透传 handler（第20章 demo_14 源码段）。

## 21. 文档口径 vs 源码口径（冲突清单）

1. **Loop 是否自研**：常见误解为「DeepAgents 自己实现模型循环」。源码口径：`create_deep_agent` 组装中间件栈后调用 LangChain `create_agent`，底层 LangGraph 图执行；教程裁定以源码为准（前言「版本与事实基线」；第4章）。
2. **默认是否有 write_todos**：直觉常以为框架自带规划工具。源码口径：0.7.37 主栈无 `TodoListMiddleware`，默认工具无 `write_todos`，仅 profile 或调用方自定义中间件加入；裁定以源码为准（第11章）。
3. **MCP 是否在 SDK 核心**：仓库 `libs/code` 大量 MCP 代码易被误读为「DeepAgents 自带 MCP」。源码口径：`libs/deepagents` 核心无 MCP 服务器管理器，CLI/deploy 在 `libs/code` 注册 MCP 服务器，SDK 经普通工具接入；裁定以源码为准（第24章）。
4. **摘要是否删改本次结果**：易误解摘要会删改 `result["messages"]`。源码口径：压缩只作用于下一次模型请求，本次调用返回的仍是原始完整消息；`_summarization_event` 保留原始消息供回放（第9章）。
5. **权限求值顺序**：DeepAgents 为首条命中（first-match-wins），父 deny 排在子 allow 之前先命中；不要与 OpenCode 的 last-match-wins 语义混讲（第13章「进阶追问」）。
6. **子代理是否继承父权限/审批**：易误以为父 `interrupt_on` 与权限自动被子代理继承。源码口径：子代理须在自己规格显式配置 `interrupt_on`；教学版构造子代理未传 `permissions=`，空规则表兜底 allow（第13、14章）。
7. **摘要实现差异**：教学版规则摘要并直接替换状态消息；真实版调用摘要模型、保留回放事件；回放细节不能从 mini 迁移到生产（第28章边界表）。
8. **真实源码规模**：`libs/deepagents` 核心包 57 个 Python 文件、约 3.15 万行；root + backends + middleware 三层约 2.7 万行；全仓含测试与示例共 145 个 `.py`、约 9.8 万行；`graph.py` 共 1046 行，`filesystem.py` 3952 行（前置课四「源码地图讲解」；第1、2章）。

## 22. 可引用的数字与金句（每条 ≤30 字，尽量附章号）

- `recursion_limit = 9999`（第2、4章）。
- `DeltaChannel(snapshot_frequency=50)`（第5章）。
- 摘要默认：fraction 0.85 触发 / 0.10 保留；无上限 170000 tokens / 留 6 条（第9章）。
- demo 06：trigger tokens 60、keep messages 1（第9章）。
- 工具输出卸载：max_chars 300、preview_chars 120、sha256 前 12 位（第10章）。
- 技能大小上限 `MAX_SKILL_SIZE = 10 MiB`（第16章）。
- MCP 客户端超时 10.0s；close 等待 3s 后 kill（第25章）。
- 16 demo + 1 capstone + 17 快照 + 63 pytest + 5 测试文件（前言；第26、29章）。
- mini 13 模块；loop.py 246 行、backend.py 216 行（前置课四）。
- 真实核心 57 文件 / 约 3.15 万行；全仓 145 `.py` / 约 9.8 万行（前置课四）。
- 委派经验：子任务预计 3 次以上工具调用才值得开子代理（第15章）。
- 规划步骤经验：主代理先列 3–7 个步骤再识别可委派项（第15章）。
- demo 11：Rubric 两轮评估，模型共调用 4 次（第19章；附录 D）。
- 依赖：deepagents 0.7.37 / langchain 1.7.1 / langgraph 1.3.5 / pytest 9.2.0（前言；requirements.txt）。
- 「把通用 Agent 的 Harness 能力做成可组合、可替换、可排除的默认栈」（第1章）。
- 「权限规则是交互护栏，不是安全边界」（第8章）。
- 「技能不是代码插件，而是给模型的说明书」（第17章）。
- 父子共享同一 backend：文件是共享副作用，消息历史才隔离（第13、14章）。

## 23. 一句话对照钩子（给写作章用）

- 装配：一切能力以中间件挂进 LangChain `create_agent`，自身不写循环、不做图调度。
- 存储：State / Filesystem / Composite 三层后端，虚拟 `/` 路径与真实磁盘隔离，按最长前缀路由。
- 上下文：摘要压缩 + blob 卸载 + 消息淘汰分级治理，原始历史外置到 conversation_history 可回查。
- 规划：默认不带 todo 工具，规划是 profile / 可选中间件能力，闸门可把软约束变硬约束。
- 子代理：默认 isolated 干净上下文委派、只回传结论；fork 继承父历史，0.7.37 仍 beta。
- 治理：权限首条命中、默认 allow；HITL 靠 checkpointer + `Command(resume)` 中断恢复。
