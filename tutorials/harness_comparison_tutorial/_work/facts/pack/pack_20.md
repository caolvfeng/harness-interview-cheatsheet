# 第 20 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 20. 扩展机制

- **扩展点（插件 / middleware / hooks / 扩展 API）**：扩展是默认导出 `function (pi: ExtensionAPI) => void | Promise<void>` 的模块；`ExtensionAPI` 四能力：`on(event, handler)` 订阅/拦截事件、`registerTool(tool)` 注册模型可调用工具、`registerCommand(name, options)` 注册斜杠命令、`appendEntry(customType, data?)` 持久化自定义状态。教学实现的事件子集：`tool_call / tool_result / tool_execution_end`。（第24章 24.1）
- **自修改边界（如有）**：扩展可注册工具/命令、拦截与改写工具调用结果、记录自定义条目；不能修改内核循环。真实 PI 扩展还支持 UI 交互、模型提供商注册、MCP 服务注册与更细粒度事件，教学保留最核心四件事。（第24章 24.1）
- **故障隔离 / 热加载**：`on` 处理器包一层 try/catch，异常写入 `diagnostics` 并返回 `undefined`；`loadExtensionFromFile` 动态 import 取 default 导出调用，加载失败返回 `{ok:false,error}` 并写 diagnostics，不抛给主流程；重名工具注册抛错。热加载用 `pathToFileURL(filePath).href + '?t=' + Date.now()` 时间戳查询参数绕过 ESM 模块缓存。`emit` 按注册顺序调用处理器，返回最后一个非 undefined 的结果，支持后注册扩展覆盖先前拦截/改写。（第24章 24.1）


<!-- ===== DeepAgents ===== -->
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


<!-- ===== DSH / Cordis ===== -->
## 20. 扩展机制

- **扩展点（插件 / middleware / hooks / 扩展 API）**：
  - **插件单元**：`Plugin` 可为 `PluginDefinition`（`id?/name?/disabled?/config?/inject?/provide?/apply(ctx, config)`）或插件函数；经 `ctx.plugin(plugin, config?)` 挂载（types.ts / context.ts，第 0.2 章 / 第 3 章）。
  - **服务接缝**：`provide(name, value)` 写根服务表并发 `service:provided`，重复 provide 同名抛错；`get/has` 沿 parent 链查找；`provide` 返回的 disposer 在 Fiber 卸载时删除服务并发 `service:disposed`（第 2 章）。
  - **事件 Hook**：`ctx.on(event, listener, prepend?)` 把监听器登记到 Fiber effect；五种分发语义可选（第 3 章 / 第 0.3 章）。
  - **Profile / Bundle**：`ProfileLoader.register(name, plugin)` 挂工厂；`mount(ctx, profile)` 按 entries 顺序 `ctx.plugin`，缺失工厂抛 `Profile 引用了未注册插件：${entry.plugin}`；entry 可覆盖 id、disabled、config（第 5 章）。
  - **注册表型扩展**：工具、子代理、技能、MCP server 均按名字 Map 注册、可动态增删；Shell/终端为独占型（第 4 章）。
- **自修改边界（如有）**：**Creator Mode**：Agent 可新增插件、调整配置或扩展工具；自修改本质是高风险写操作（第 26 章）。可逆性依赖 effect：新插件注册的监听器/服务/定时器都要登记，卸载时 Fiber 逆序回收；绕过 `ctx.effect` 自己 `setInterval` 或 `bus.on`，卸载后仍会运行，自修改就不可逆。开放自修改前至少需：代码审查/签名、低权限或容器运行、可写路径限制、网络出口控制、回滚与审计；教程未实现真正的 `cordis_*` 工具或沙箱编译，只用 ProfileLoader + createMiniDsh 示意配置驱动能力（第 26 章）。


<!-- ===== OpenCode ===== -->
## 20. 扩展机制

- 扩展点（插件 / middleware / hooks / 扩展 API）：三种扩展点（第25章「三种扩展点与它们的权限面」）：① 注册表 `registry.register(Tool.make(...))`，namespace 分组、codemode 默认 true，模型经 `execute` 调用；② hook 插件：`installPlugin(hooks, {id, setup(ctx)})`，`ctx.on(domain, name, fn)` 绑定 owner=plugin.id，可在 shell.create.before/tool.execute.before/after/session.context 改流程；③ `registerMcp` 接入外部 MCP server。内置工具、插件工具、MCP 工具最后都归一成同一个 `ToolDef` 进 `ToolRegistry`，区别只在「谁来执行」和「默认进不进 Code Mode」。
- 插件模型与 Hook 五域：插件对象 `{id, setup(ctx)}`；`HookBus` 每条记录 `{domain, name, owner, fn}`，`calls[]` 记调用轨迹（domain/name/owner/input）。五域为 **aisdk、session、permission、shell、tool**；`session.context` hook 只允许删改提示词/过滤工具，不能新增工具——试图加 tool 会被丢弃并 emit `session.tools_dropped {tool, reason:'context_hook_added'}`。同名工具 `register` 后注册者覆盖内置实现；`unregister` 可移除。插件代码与主进程同权，审批规则管不到它直接调用的 fs/fetch（第5、25章）。
- 自修改边界（如有）：教程未涉及运行时改写自身代码；可扩展面包括注册自定义 agent（`.opencode/agents/*.md`，frontmatter `description/mode/model/permissions` JSON 一行，正文即 system）、注册自定义技能、同名覆盖内置工具实现。插件加载进主进程，信任边界外扩；审批规则管不住插件自身直接调用 fs/fetch。


<!-- ===== DeerFlow ===== -->
## 20. 扩展机制

- **扩展点（插件 / middleware / hooks / 扩展 API）**：
  - 中间件：`AgentMiddleware` 生命周期钩子 `before_agent/after_agent/before_model/after_model/wrap_tool_call/awrap_tool_call`；`custom_middlewares` 可注入链；`IsolatedMiddleware` 镜像内层身份以便 LangChain 工厂按类级身份计数（第 5、19 章）。
  - 装配观察者：`get_agent_build_extensions()`、`notify_agent_assembled(descriptor, resolved_extensions)`；零观察者快路径跳过 descriptor 计算（第 6 章）。
  - 扩展数据：`deerflow_extension_api.ExtensionData/TaskInfo`；`deerflow.extensions.get_loaded_extensions()`；扩展通知 `notify_task_start / lead_task_id / read_only_copy` 在扩展数据与任务信息就绪后挂载（第 18、29 章）。
  - 可插拔后端：模型工厂、记忆后端、沙箱 Provider、事件存储、检查点后端均可替换（第 7、13、22、27 章）。
  - 技能存储：`skill_storage` 由嵌入宿主提供请求级技能存储，以配置沙箱技能挂载为容器根（第 29 章）。
- **自修改边界**：教程未记载 Agent 自修改自身 loop 或自我改写代码的机制；技能进化受配置开关控制；子代理 `disallowed_tools` 默认含 `task`，限制向下再委派（第 11、19 章）。


<!-- ===== Codex CLI ===== -->
## 20. 扩展机制

- 扩展点（插件 / middleware / hooks / 扩展 API）：
  - MCP（stdio 外部服务器工具 / 资源）、Skills（SKILL.md 按需注入）、Hooks（生命周期拦截）、Code Mode（工具即代码沙箱）、多代理注册表；声明式配置 `config.toml / requirements.toml` 约束扩展。真实另有 plugins 面（`plugins/injection.rs:15`、`discoverable.rs:11`）。
- Hooks 细节（第 21 章）：
  - 事件：教学 `pre_tool_use / post_tool_use / user_prompt_submit / stop`；真实另有 `session_start / compact / interrupt`。
  - 按注册顺序执行，blocked 短路后续钩子；`modifiedInput / modifiedArgs / modifiedOutput` 后值覆盖，`additionalContext` 换行拼接；`onlyManaged` 注册阶段跳过非托管 hook。hookCalls 逐条留痕 hookId / event / blocked / reason；被忽略 hook 标注原因（如 `managed-hooks-only: non-managed hook ignored`）（第 19、21 章）。
  - 真实锚点：`dispatcher.rs:174` enumerate、`:206` timeout_sec、`:228` executor；`command_runner.rs:346` match timeout、`:237` 起点、`:243` timed out、`:297` spawn、`:302` `command.spawn()`；`pre_tool_use.rs:25` 载荷；`hook_runtime.rs:218`；`hooks.rs:156` command。
  - 教学简化：不真实 spawn 外部进程，hook command 映射到内置行为（block-rm / audit / redact-secrets / 通用放行）。
- Code Mode 细节（第 23 章）：
  - 唯一 execute 工具（kind code_mode）；`node:vm` 同进程隔离；注入 tools 代理、`search(keyword)`（只做名字过滤、不触发调用）、no-op console。
  - `budgetTokens=1000`、`maxResultChars=500`、`timeoutMs=1000`；demo 45 个确定性工具（docs_001..045），listed 31、hidden 14、truncated=true；目录顺序截断无语义检索；返回值 String 化截 500 字符；`vm.Script` timeout 只管同步，await 悬挂靠外层 Promise.race 回 `code mode timeout`；跨 realm 异常取 message；install 幂等。
  - 真实：独立 gRPC 沙箱进程，`grpc_session/mod.rs:103 / :118` 惰性连 http/https/unix；`tool_catalog.rs:12` Catalog revision、`:26` 内容相等复用旧快照、`:60` accepted；`tools/src/code_mode.rs:43` augment。
- 自修改边界（如有）：教程未涉及内核自修改；Code Mode 嵌套是同一线程内的工具编排，深度由工具调用次数而非代理层级决定，与多代理递归派生不同（第 23、25 章）。


<!-- ===== Hermes Agent ===== -->
## 20. 扩展机制

- **扩展点（插件 / middleware / hooks / 扩展 API）**：
  - 插件三来源（mini）：user（`home/plugins/<name>/plugin.py`）、project（`<project>/.hermes/plugins/<name>/plugin.py`）、entry_point；真实另有 bundled；优先级 project > user > bundled（真实）。（第 4 章 4.2）
  - `PluginContext` 注册面：`register_tool / register_hook / register_command / select_memory_provider / select_context_engine`；插件拿不到 agent 历史、模型或内部状态。（第 4 章 4.3）
  - 单选约束：`select_memory_provider`、`select_context_engine` 各自只能被一个插件选择，二次选择抛 `PluginConflictError`；坏插件 try/except 记 `PluginRecord.error`、`loaded=False`，不拖垮主程序与其他插件。（第 4 章 4.3）
  - 插件工具打 `plugin:<name>` 工具集，登记到 profile 作用域覆盖层（`_scoped_tools`），读取先覆盖层后全局；可按启用集合与平台开关，卸载重载时摘除恢复。（第 22 章 22.3）
  - 钩子：`pre_tool_call` 可 deny/rewrite，`post_tool_call` 只读观察；额外事件挂 `extra_hooks`。（第 21 章、第 22 章）
  - 真实 `PluginManager`（`hermes_cli/plugins.py` L288–319；`discover_plugins` L1033）：`scope_key/home_path/_saw_home/_discovery_lock=RLock`。（附录 B 第 4 章）
- **自修改边界（如有）**：agent 可自写/自改 SKILL.md、MEMORY.md/USER.md，但受 write_approval 挂起、linter 建议性报错、lock 拒绝、Curator 修剪约束；不可改内部循环、配置与他人锁定技能；技能 lock 后 agent 不能自解锁。（第 12、14、15、25 章）
