# 附录

## 附录 A　术语表

| 术语 | 解释 |
| Agent Harness | 包裹模型的工程外壳，提供工具、上下文、状态、权限、循环控制等能力 |
| Backend | DeepAgents 的文件存储抽象，决定虚拟路径映射到状态、磁盘还是组合存储 |
| CompositeBackend | 按路径最长前缀把请求路由到不同后端的组合后端 |
| StateBackend | 文件保存在 Agent 状态里的后端，测试常用 |
| FilesystemBackend | 文件保存在本地目录的后端，需做 root 越界防护 |
| FilesystemPermission | 文件权限规则：operations、paths、mode（allow/deny/interrupt/ask） |
| SummarizationMiddleware | 上下文摘要中间件，达到阈值时压缩旧消息并写历史文件 |
| ToolOutputSlimMiddleware | 大工具输出落盘为 artifact，只给模型头尾预览 |
| TodoListMiddleware | 提供 write_todos 的任务清单中间件，0.7.37 默认未启用 |
| SubAgentMiddleware | 提供 task 工具、管理 isolated/fork 子代理的中间件 |
| SkillsMiddleware | 发现 SKILL.md，向系统提示注入目录并支持 pinned 全文 |
| MemoryMiddleware | 读取 AGENTS.md 等记忆文件，剥离 HTML 注释后注入系统提示 |
| RubricMiddleware | 对最终答复按 rubric 评估，不通过时注入反馈驱动修订 |
| HumanInTheLoopMiddleware | 工具执行前中断等待人工审批的中间件 |
| interrupt_on | 审批配置，指定哪些工具调用需要人工决策 |
| checkpointer | LangGraph 检查点保存器，HITL 恢复与会话续跑依赖 |
| MCP | Model Context Protocol，用 JSON-RPC 暴露工具/资源/提示的协议 |
| ScriptedChatModel | 本工程离线假模型，按预设序列返回响应并记录请求 |
| Snapshot | 归一化后的预期输出文本，用于逐字回归比对 |

## 附录 B　常见报错排查表

| 现象 | 可能原因 | 处理方式 |
| 导入 deepagents 失败 | 未激活工程虚拟环境或依赖未安装 | 使用 `.venv\Scripts\python.exe`，在项目根目录确认版本 |
| demo 报 API Key 缺失 | 误把真实模型当脚本模型，或脚本被绕过 | 离线 demo 必须使用 `ScriptedChatModel`，检查 `_support.py` 导入 |
| 输出出现 LangSmith 403 噪音 | 环境变量默认开启追踪 | 显式赋值 `LANGSMITH_TRACING=false` 等三项，并重启子进程 |
| 快照比对失败 session id 不同 | 摘要中间件生成随机 session 文件名 | 确认 `run_all.py` 的 normalize 规则覆盖 `session_<32hex>` |
| 快照比对失败 modified_at 不同 | 文件修改时间变化 | normalize 替换时间戳字段，不要修改业务输出 |
| 中文输出乱码 | Windows 控制台编码非 UTF-8 | 设置 `PYTHONUTF8=1`、`PYTHONIOENCODING=utf-8` 并使用 utf-8 读取 |
| HITL 首次 invoke 没中断 | 未配置 `interrupt_on` 或工具名写错 | 检查工具名精确匹配，并确认 checkpointer 已传入 |
| HITL 恢复报错找不到检查点 | thread_id 不一致或 checkpointer 未配置 | 使用相同 config/thread_id，并传入同一个 checkpointer 实例 |
| Rubric 无限循环 | satisfied 分支未清理继续循环标志 | 确认继续标志在满足或达到上限时被设为 False |
| 规划闸门一直拦截写文件 | todos 中没有 in_progress | 先调用 write_todos 设置至少一个 in_progress 项 |
| MCP 测试超时 | 子进程未启动、Python 路径错误或 stdout 未按行输出 | 用 `sys.executable` 启动，确认 mock server 每行一个 JSON |
| pytest 在 demo 处失败 | 改了 demo 输出未更新快照或环境变量污染 | 先单跑脚本确认真实输出，再判断更新快照还是修 bug |

## 附录 C　命令速查

```powershell
Set-Location 'D:\日常办公\harness-tutorial\deepagents_tutorial'
& '.\.venv\Scripts\python.exe' --version
& '.\.venv\Scripts\python.exe' -m pytest tests -q
& '.\.venv\Scripts\python.exe' -m pytest tests/test_mini_core.py -q
& '.\.venv\Scripts\python.exe' -m pytest tests/test_mcp.py -q
& '.\.venv\Scripts\python.exe' demos\run_all.py
& '.\.venv\Scripts\python.exe' demos\run_all.py --check
& '.\.venv\Scripts\python.exe' demos\demo_01_assembly_trace.py
& '.\.venv\Scripts\python.exe' demos\demo_08_planning_todo.py
& '.\.venv\Scripts\python.exe' demos\demo_15_hitl_resume.py
& '.\.venv\Scripts\python.exe' demos\demo_16_mcp_tools.py
& '.\.venv\Scripts\python.exe' demos\capstone_long_task.py
& '.\.venv\Scripts\python.exe' word\build_word.py
```

重新生成 Word 前确保 `word/content` 下 Markdown 修改完成，且 include 指向的源码行号仍然有效；行号越界时构建脚本会直接报错并给出总行数。

## 附录 D　16 个 demo 全解

| 编号 | 文件 | 验证机制 | 关键观察 |
| 01 | demo_01_assembly_trace.py | 装配与中间件钩子顺序 | 默认绑定工具中没有 write_todos；钩子顺序 before_agent 到 after_agent |
| 02 | demo_02_state_files.py | StateBackend 虚拟文件 | 结果里的 `files` 保存写入路径与内容 |
| 03 | demo_03_filesystem_backend.py | FilesystemBackend 磁盘读写 | CRUD、ls、glob、grep、edit、delete 全链路，时间戳归一化 |
| 04 | demo_04_composite_routing.py | CompositeBackend 前缀路由 | `/memories/` 路由到独立后端，默认后端看不到 |
| 05 | demo_05_permissions.py | 权限拒绝与放行 | `/secrets/token.txt` 被拒，`/notes/ok.md` 写入成功 |
| 06 | demo_06_summarization_offload.py | 上下文摘要与历史落盘 | 触发后历史写入 `/conversation_history/session_<ID>.md`，原始结果消息不变 |
| 07 | demo_07_tool_output_slimming.py | 大工具输出卸载 | 返回头尾 stub，artifact 文件保存在后端 |
| 08 | demo_08_planning_todo.py | 任务规划 | 真实挂 TodoListMiddleware 后出现 write_todos；mini 闸门先计划后写入 |
| 09 | demo_09_subagent_isolated.py | 隔离子代理 | 主请求 4 条消息，子请求 2 条，只回传结论 |
| 10 | demo_10_subagent_fork.py | fork 子代理 | 继承父消息与系统提示，出现 beta 警告 |
| 11 | demo_11_rubric_revision.py | Rubric 自评修订 | 评估序列 needs_revision→satisfied，模型调用 4 次 |
| 12 | demo_12_skills_disclosure.py | 技能渐进披露 | 后者覆盖前者，系统提示仅目录，pinned 全文注入 |
| 13 | demo_13_memory_inject.py | 记忆注入 | 两个 AGENTS.md 按顺序注入，HTML 注释被剥离 |
| 14 | demo_14_custom_middleware.py | 自定义中间件 | 扩展 audit 状态，注入预算提醒，拦截 /blocked 写入 |
| 15 | demo_15_hitl_resume.py | HITL 中断恢复 | approve 写入成功，reject 无文件且工具状态 error |
| 16 | demo_16_mcp_tools.py | MCP 工具接入 | stdio 握手、工具列表、动态 StructuredTool、真实 create_deep_agent 调用 |
| 综合 | capstone_long_task.py | 端到端 mini 案例 | 记忆、技能、规划、权限、子代理、卸载、Rubric 协同，两轮评估通过 |

## 附录 E　面试 50 题

### 架构与源码事实（1–10）

1. 问：DeepAgents 是什么？答：LangChain 生态中把文件系统、子代理、摘要、权限、技能、记忆、审批等 Harness 能力做成默认中间件栈的 Agent 框架。
2. 问：它自己实现 Loop 吗？答：不实现，最终调用 LangChain `create_agent`，底层 LangGraph 图执行。
3. 问：`create_deep_agent` 返回什么？答：调用 `create_agent(...)` 后 `.with_config({"recursion_limit": 9999})` 的图。
4. 问：默认有哪些工具？答：ls、read_file、write_file、edit_file、delete、glob、grep、task，没有 write_todos。
5. 问：为什么默认没有 write_todos？答：0.7.37 主栈未默认挂 `TodoListMiddleware`，由 profile 或用户自定义中间件显式加入。
6. 问：`DeepAgentState` 消息通道有什么特点？答：`messages` 使用 `DeltaChannel(snapshot_frequency=50)`，减少长对话复制成本。
7. 问：SDK 核心里有 MCP 管理器吗？答：没有，CLI/deploy 侧在 `libs/code` 处理服务器注册，SDK 通过工具接口接入。
8. 问：harness profile 是什么？答：按模型/场景定制基础提示词、额外中间件、排除项、工具描述覆盖的配置集合。
9. 问：哪些中间件不能被 profile 排除？答：`FilesystemMiddleware` 和 `SubAgentMiddleware` 等必需脚手架。
10. 问：`_apply_custom_middleware` 做什么？答：按 name 把自定义中间件替换到核心栈对应位置，或插入核心栈之后、尾部之前。

### 文件系统与权限（11–20）

11. 问：StateBackend 文件存哪里？答：Agent 状态里的 `files` 字段，随 invoke 结果返回。
12. 问：FilesystemBackend 如何防越界？答：路径规范化并在 root 下解析，检查结果等于 root 或位于其子路径。
13. 问：CompositeBackend 路由规则？答：按最长路径前缀匹配，把请求交给对应后端。
14. 问：CompositeBackend 的使用场景？答：记忆持久化到磁盘、artifact 放临时目录、默认走内存等分路径存储。
15. 问：权限规则如何匹配？答：按声明顺序找第一条同时匹配操作和路径 glob 的规则，首条命中即返回，无命中默认允许。
16. 问：allow、deny、interrupt 区别？答：放行、直接拒绝返回错误、暂停等待人工审批。
17. 问：为什么 deny 规则通常写在 allow 前面？答：首条命中原则，宽泛 deny 放前面会挡住后面的具体 allow。
18. 问：为什么 ls/glob 结果也要按权限过滤？答：避免模型通过文件名和存在性泄漏敏感信息。
19. 问：edit_file 为什么要唯一匹配？答：防止 `old_string` 出现多次时改错位置，0 次或多次都应报错。
20. 问：权限检查为什么集中在中间件/循环层？答：所有工具调用走统一入口，便于审计，避免工具内部实现遗漏。

### 上下文与规划（21–30）

21. 问：摘要触发条件？答：模型有上下文上限时默认 `("fraction",0.85)` 触发、`("fraction",0.10)` 保留；无上限时默认 170000 tokens 触发、保留 6 条消息。
22. 问：摘要后历史写到哪里？答：`/conversation_history/session_<32位随机hex>.md`。
23. 问：摘要会修改本次结果消息吗？答：不会，压缩进入下一次模型请求，`result["messages"]` 保持原消息。
24. 问：摘要和长期记忆的区别？答：摘要压缩当前会话历史，记忆是跨请求稳定的项目约定或外部长期存储。
25. 问：为什么大工具输出要卸载？答：节省上下文和成本，保留头尾预览和 artifact 路径供按需回读。
26. 问：工具输出卸载对错误结果怎么处理？答：错误结果不卸载，原样返回让模型立即处理。
27. 问：TodoListMiddleware 的作用？答：提供 `write_todos` 工具并在状态维护任务清单。
28. 问：如何强制模型先规划再写文件？答：自定义中间件在 `wrap_tool_call` 检查副作用工具前是否存在 `in_progress` todo，没有就拦截。
29. 问：硬计划闸门有什么风险？答：卡住简单任务、诱导形式化填 todo，需按场景开关。
30. 问：mini 版摘要默认结构？答：目标、已完成、关键事实、下一步。

### 子代理、技能与记忆（31–40）

31. 问：子代理默认模式？答：isolated，只看到自身系统提示与委派描述。
32. 问：fork 模式代价？答：继承父历史导致 token 成本上升、噪声污染、当前仍 beta。
33. 问：子代理结果如何回父代理？答：作为 task 工具结果文本进入父消息历史，不回传完整子对话。
34. 问：父代理怎么写好委派描述？答：包含目标、输入或文件路径、输出格式和约束。
35. 问：什么是技能渐进披露？答：系统提示只放技能目录和路径，模型需要时用 read_file 读 `SKILL.md` 全文。
36. 问：多来源技能谁覆盖谁？答：后声明的 source 覆盖先声明中的同名技能。
37. 问：pinned_skills 作用？答：强制关键技能全文进入上下文并去重。
38. 问：技能能替代权限系统吗？答：不能，技能是提示文本，安全靠运行时权限、沙箱和审批。
39. 问：Memory 中间件如何处理 HTML 注释？答：正则剥离 `<!-- ... -->` 后注入系统提示。
40. 问：记忆和摘要如何分工？答：记忆提供稳定项目约定，摘要处理会话历史压缩，会话历史文件用于回查。

### 审批、扩展、MCP 与工程能力（41–50）

41. 问：HITL 中断流程？答：interrupt_on 触发，首次 invoke 返回 `__interrupt__`，同 thread_id 用 `Command(resume={"decisions":[...]})` 恢复。
42. 问：为什么 HITL 需要 checkpointer？答：中断点状态要保存下来供恢复，InMemorySaver 仅限进程内演示。
43. 问：reject 之后工具会执行吗？答：不会，返回拒绝错误工具消息，模型下一轮基于拒绝继续。
44. 问：Rubric 中间件做什么？答：对最终答复按 rubric 评估，needs_revision 注入反馈继续修订，max_iterations 防止无限循环。
45. 问：如何写自定义中间件？答：继承 `AgentMiddleware`，按需实现 before_agent、wrap_model_call、wrap_tool_call、after_agent，可声明 state_schema。
46. 问：wrap_tool_call 如何短路？答：不调用 handler，直接返回带正确 tool_call_id 的 ToolMessage。
47. 问：MCP 基本交互流程？答：启动服务器→initialize→notifications/initialized→tools/list→tools/call。
48. 问：MCP 工具如何接入 SDK？答：客户端调用并适配为 LangChain StructuredTool 后传给 `create_deep_agent(tools=...)`。
49. 问：离线 demo 为什么用脚本模型？答：去掉 LLM 随机性，精确断言请求里的工具、提示和历史，支持快照回归。
50. 问：你从这个工程获得的核心工程能力是什么？答：能以中间件视角拆解 Agent Harness，能写可运行复刻、测试与快照，能讲清真实源码事实、边界和取舍。