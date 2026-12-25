# 第 10 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 10. 工具注册与执行管线

- **注册表 / 工具定义 schema**：
  - `AgentTool<TArgs>`：`name / label? / description / parameters: JsonSchemaObject / executionMode?: 'parallel'|'sequential' / execute(toolCallId, args, signal?, onUpdate?) => Promise<AgentToolResult>`；发给模型的 `ToolDefinition` 由 `toToolDefinition` 抽 `name/description/parameters`。（第16章 16.1、第15章 15.1）
  - Schema 子集：`type`（object/string/number/integer/boolean/array）、`description`、`properties`、`required`、`items`、`enum`、`additionalProperties?`；校验规则：参数必须 object；必填缺失报错；类型不匹配报错（number 同时接受 integer）；enum 不在列表报错；数组 `items` 逐个检查。（第16章 16.1）
- **执行管线（校验 → 权限 → 钩子 → 执行 → 结果包装）**：
  - `prepare`：中断检查 → 找工具（找不到转 `missingToolError` 错误结果）→ `validateToolArguments` → 扩展 `tool_call` 拦截（`block` 可阻断、可带 `terminate`）→ 宿主 `beforeToolCall` 叠加。（第3章 3.1 `prepareToolCall`、第4章 4.1）
  - `execute`：`performance.now()` 计时，捕获工具异常收口为 `isError` 结果，支持 `onUpdate` 进度回调（`tool_execution_update` 事件）。（第3章 3.1 `executePreparedToolCall`）
  - `finalize`：扩展 `tool_result` 先改写 content/isError，宿主 `afterToolCall` 再叠加；钩子自身抛错整体判失败。（第3章 3.1 `finalizeExecutedToolCall`、第4章 4.1）
- **错误包装 / 幂等 / 并发**：`createErrorToolResult(message)` 构造错误结果；`terminate` 标记在整批全部为真时结束循环。并发：`toolExecution` 可选 `parallel/sequential`；批内任一工具 `executionMode==='sequential'` 整批串行；并行用 `Promise.all` 按输入顺序返回，保证工具结果与 assistant 工具调用顺序配对。真实 PI 另有 `core/file-mutation-queue.ts` 把同一文件的并发写串行化；教学工程 `write/edit` 均为 `sequential`，天然串行，不设该队列。（第3章 3.1、3.2、第15章 15.1）
- **内置工具数量 / 名称**：教学默认四个：`read / write / edit / bash`。真实 PI 另有 `grep/find/ls` 等，但默认工具集刻意精简以减少工具声明 token 与选择难度。（第15章 15.1、自测题答案35）
- 补充：`write/edit/bash` 为 `sequential`（有副作用），`read` 为 `parallel`；`edit` 要求 `oldText` 逐字符唯一匹配，找不到或出现多次都失败；`write` 父目录自动创建。（第15章 15.1）
- 工具可见性筛选（`tool_filter.ts`，47 行）：`ToolFilter { include?: string[]; exclude?: string[] }`；`include` 为空或缺省表示全部候选，先按 include 过滤，再按 exclude 移除，exclude 优先级更高；通配符 `*` 匹配任意字符，其余字符按字面整串匹配（`patternToRegExp` 把 `*` 转 `.*`、其他正则元字符转义）。`hiddenToolNames` 返回被筛掉的工具名供日志说明。真实 PI 的 `--tools` / `--exclude-tools` 同语义；MCP 工具名统一 `mcp__<server>__<tool>`，可用 `mcp__*` 整类过滤。demo 12：`include=[read,write,edit]` 加 `exclude=[edit]`，可见工具为 read、write。（第16章 16.2、动手验证）


<!-- ===== DeepAgents ===== -->
## 10. 工具注册与执行管线

- 注册表 / 工具定义 schema：教学 `ToolRegistry`（`register / get / names / all / select(include, exclude)`，重名抛 `ValueError("duplicate tool: ...")`）；`ToolSpec(name, description, parameters JSON Schema, func)`（第23章「工具系统：内置工具、ToolExclusion 与自定义工具」，tools.py 共 120 行）。
- 执行管线（校验 → 权限 → 钩子 → 执行 → 结果包装）：教学 `_run_tool`：先做权限判定（命中 `deny` 直接返回 `Permission denied` 错误结果）→ 注册表查工具（未知工具返回 `Error: unknown tool`）→ `reversed` 逆序 `wrap_tool_call` 洋葱 → 执行 `func` → 异常捕获转 `ToolResult("Error: {类型}: {信息}")` 循环不崩溃；`ToolResult` 原样返回，否则 `str(raw)` 包装（第4、23章）。
- 错误包装 / 幂等 / 并发：异常统一转错误工具结果回填；`write_todos` 注册幂等——`modify_request` 先查同名工具再插入（第12、23章）；并发执行教程未涉及。
- 内置工具数量 / 名称：默认 7 个文件工具 `ls / read_file / write_file / edit_file / delete / glob / grep`；有子代理时由 `SubAgentMiddleware` 再加 `task`；挂载 TodoListMiddleware 再加 `write_todos`（第23章；附录 E 第4题）。默认绑定工具示例：`delete, edit_file, glob, grep, ls, read_file, task, write_file`，无 `write_todos`（第11章术语表）。
- 自定义工具接入：调用方 `tools=[...]` 传入普通函数、`@tool` 装饰器或 LangChain `StructuredTool`，由 LangChain 转换并绑定模型（第23章）。
- 文件工具语义细节：`ls` 空目录返回 `(empty)`；`read_file` 取 `file_path`；`write_file` 覆盖写并返回写入字符数；`edit_file` 要求 `old_string` 在文件中恰好出现一次，0 次或多次都抛 `ValueError`，避免误改；`glob` 按通配模式、`grep` 按正则，命中格式 `路径#行号: 行文本`，无匹配返回 `(no matches)`（第23章 tools.py 源码段）。
- 注册表筛选顺序：`select(include, exclude)` 先满足 include（若指定），再排除 exclude 中的名字；重名注册直接抛错；工具描述应写清何时用、参数含义、返回格式，参数尽量扁平，不让模型猜嵌套结构（第23章）。


<!-- ===== DSH / Cordis ===== -->
## 10. 工具注册与执行管线

- **注册表 / 工具定义 schema**：
  - `ToolDefinition`（types.ts）：`name`、`description`、`inputSchema: Record<string, unknown>`、`execute(args: Record<string, unknown>, ctx?): MaybePromise<ToolResult>`。
  - `ToolResult`：`content: string`、`isError?`、`metadata?`。注册表为 `Map<string, ToolDefinition>`，同名快速失败（第 8 章）。
- **执行管线（校验 → 权限 → 钩子 → 执行 → 结果包装）**（tools.ts，第 8 章）：
  1. 查表：找不到工具返回 `工具不存在：${name}`（isError）；
  2. 构造 `payload { tool, args: call.arguments }`；
  3. `tools/pre-execute` waterfall：可改写参数、可置 `denied`/`reason` 拒绝；
  4. 权限/审批：若存在 `approval` 服务，`approval.request(tool, payload.args)`——审批必须看到 pre-execute 改写后的最终参数；拒绝返回 `用户拒绝审批`；通过则 `approvedArgs = structuredClone(payload.args)` 冻结快照；
  5. `tools/execute` waterfall：默认执行器比对参数快照、调 `tool.execute(args, ctx)`、捕获异常转 isError；
  6. `tools/post-execute` waterfall：可改写结果；
  7. 结果包装：缺 result 报 `工具未返回结果`；最终返回 post 处理后的 result。
- **错误包装 / 幂等 / 并发**：错误统一标准化为 `isError: true` + 文本 content；教程未涉及工具幂等声明与并发执行策略；工具逐条串行执行（Loop 内 `for...of`，第 9 章）。
- **内置工具数量 / 名称**：内置 5 个（builtins.ts，第 4 章）：`echo`（原样返回 text）、`read_file`（读虚拟 FS，错误 isError）、`write_file`（写虚拟 FS，回 `已写入 ${path}`）、`list_files`（按 prefix 列文件，空则 `空`）、`load_skill`（按 name 取 instructions，取不到 `技能不存在：${name}` isError）。`builtinToolsPlugin` inject `['tools','fs','skills']`。


<!-- ===== OpenCode ===== -->
## 10. 工具注册与执行管线

- 注册表 / 工具定义 schema：`ToolDef` 六字段：`name / description / input / namespace / codemode / execute`；`Tool.make(def)` 即返回定义。注册表为 `Map<name, ToolDef>`，`register` 同名后者胜出，`unregister` 可移除（第11章「工具注册表、每步快照与 per-model 过滤」）。
- 执行管线（校验 → 权限 → 钩子 → 执行 → 结果包装），`executeTool`（tools.ts，第12章「工具执行管线：快照、权限、Hook 与结果」）：
  1. 快照查找：工具不在当前快照 → `stage='snapshot'`，isError；
  2. 权限评估：`resourceFor` 把参数映射成资源（shell/bash→command；read/write/edit/patch→path；webfetch/websearch→url/query；skill→name；subagent/task→agent；question→prompt；兜底 `*`）；`evaluate` 命中 deny → `stage='permission'`；命中 ask → `ctx.ask` 挂起；
  3. `tool.execute.before` hook：可改 input，`payload.reject` 短路 → `stage='before_hook'`；hook 改了 input 则按新资源复评权限（堵 TOCTOU，可能问两次）；
  4. 执行 `tool.execute`；返回 `{__error}` 或抛异常 → isError；
  5. `tool.execute.after` hook 改输出；结果字符串化写回 `tool_result` part，`stage='ok'`。
- 错误包装 / 幂等 / 并发：`__error`/异常统一转 isError 工具结果，作为下一轮上下文而非崩溃循环；同轮多调用 `Promise.all` 并发，写回顺序确定但副作用不保证有序（教学版无锁，写/读并发可能半写）；无幂等键机制（第12章）。
- 内置工具数量 / 名称：注册表共 **18** 个——14 个原生 `read/write/edit/patch/glob/grep/shell/webfetch/websearch/question/skill/todo/subagent/execute`，4 个 Code Mode 工具 `worktree_create/worktree_list/worktree_remove/session_rename`（第11章；demo_11 快照 `registrySize=18`）。MCP 工具注册名 `mcp_<server>_<tool>`，namespace `mcp_<server>`，默认 `codemode=true`。
- 快照过滤与 per-model 裁剪：`snapshot` 先被规则以资源 `*` `evaluate=deny` 剔掉，再 `policy.toolAllowed` 检查、websearch 开关，最后过 `perModelFilter`。`perModelFilter`：GPT patch 模型（model 串含 `gpt`、不含 `oss`/`gpt-4`）剔除 `edit/write`；其他模型剔除 `patch`。`ToolDef.namespace` 把工具分组（builtin/skill/mcp/通用工具各自归属）；`codemode` 标记该工具是否进 Code Mode 目录（第11章）。
- 管线阶段枚举：`stage ∈ snapshot / permission / before_hook / execute / after_hook / ok`；`resourceFor` 兜底资源 `*`；before hook 改 input 后按新资源复评权限，避免同一工具旧参数放行、新参数越权的 TOCTOU 缺口（第12章）。


<!-- ===== DeerFlow ===== -->
## 10. 工具注册与执行管线

- **注册表 / 工具定义 schema**：真实 `get_available_tools` 三来源合并——配置化工具（`resolve_variable`）+ 内置工具（按能力开关）+ MCP 工具（缓存发现）；`cfg.name` 与 `loaded.name` 不一致告警、以 `loaded.name` 绑定（issue #1803）（第 11 章）。内置工具集：状态查询、上传清单、子代理工具、视觉工具、CUA 工具等，按调度能力、后台任务可用性、上传工具开关、技能进化配置、子代理开关、视觉支持、CUA 开关条件追加（第 11 章术语卡）。
  - mini `ToolRegistry`：`names/schemas(include_deferred)、by_source`；`search(query, limit=5)` 词项重叠打分（name/description/tags）；`signature_hash` SHA-256 截断 12 位；`source ∈ builtin/configured/mcp`；重名注册抛错；deferred 工具不入默认 schema，运行时由工具搜索工具提升（第 11 章）。mini 内置示例工具 `calculator`、`echo`（builtin）；`write_file` 为 builtin（第 9、11 章）。
- **执行管线**（mini，第 12 章）：回执缓存 → 取工具（`tool_not_found`）→ 审批检查（`approval_required/approval_denied`，retryable=false，入回执）→ `validate_arguments`（`invalid_arguments`，入回执）→ handler。真实 `ToolErrorHandlingMiddleware.wrap_tool_call/awrap_tool_call`：GraphBubbleUp（interrupt/pause/resume）穿透上抛；其余异常→错误 ToolMessage。`ToolReceiptMiddleware`：回执键运行时拥有、总是覆盖（防工具伪造证据）；`render_mode` always/delegation_only；盖章失败只告警不阻断（第 12 章）。
- **错误包装 / 幂等 / 并发**：`ToolResult {ok, content, error{code/message/retryable/details}, meta}`；ToolError 原样包装；未预期异常→`tool_execution_failed`；同 call_id 重复调用返首次结果，后补 approved 不能绕过首次拒绝（第 12 章）。错误码：`invalid_arguments/tool_not_found/division_by_zero/approval_required/approval_denied/tool_execution_failed`（第 12 章）。
- **内置工具数量 / 名称**：真实内置工具数量教程未逐一枚举；mini 默认名单 `calculator、echo`，deferred 示例 `notes_search`（source=mcp）（第 11 章 demo_06/11）。


<!-- ===== Codex CLI ===== -->
## 10. 工具注册与执行管线

- 注册表 / 工具定义 schema：
  - `ToolSpec(name / description / inputSchema JSON Schema / kind)`；注册表为规格表 + 处理器表 + 顺序数组，方法 `register / unregister / has / handler / spec / snapshot(filter)`。
  - `parseArguments`：空串 → `{}`；坏 JSON → `undefined`；数组 → `undefined`，由路由层转成工具错误。
  - 内置工具数量 / 名称：4 个——`shell`、`apply_patch`、`update_plan`、`view_image`（第 12、30 章）。
- apply_patch 补丁格式与写入（第 14 章）：
  - 补丁以 `Begin Patch` 开头、`End Patch` 收尾；变更块分 `Add File / Update File / Delete File`；Add 用加号行，Update 用空格上下文行 / 减号删行 / 加号增行，`@@` 为可选定位标记。`parsePatch` 只做语法校验并带行号；`applyPatch` 在副本文件表（copy-on-write）上算完全部改动后整体原子提交，任一失败放弃副本、原文件系统不变。
  - 失败分类：context not found / not found / file exists / sandbox denied write。教学版仅过沙箱 checkWrite，未接 requestApproval，也不走 execpolicy；真实有 PatchApproval 门禁。
  - 真实锚点：`parser.rs:37-45` 九个标记常量（Begin / End / Add / Delete / Update / MoveTo / EOF / ChangeContext / EmptyChangeContext）、`:141` `parse_patch` 宽松模式；`lib.rs:76` `ApplyPatchError`、`:136` `ApplyPatchFileChange`；`handlers/apply_patch.rs:124` hunks 转协议 changes、`:137` `PatchApplyUpdatedEvent`。
- 执行管线（校验 → 权限 → 钩子 → 执行 → 结果包装）：
  - 教学 `execute` 主干：按名取处理器（取不到返回未知工具错误）→ 解析参数 JSON（解析不出对象返回参数非法错误）→ try/catch 包住处理器（抛错转工具错误）→ 头尾截断输出 → 记轨迹。
  - `ToolContext` 注入全部副作用入口：threadId / turnId / callId / cwd / fs / sandbox / approvalPolicy / emit / requestApproval / services；处理器不 import 全局单例，可被单测直接驱动。`ToolOutcome(success / output / itemType / item / data)`，output 是回传模型的 function_call_output 正文，item 决定在线程里记成哪种 Item。
  - 钩子位置：工具执行前后跑 `pre_tool_use / post_tool_use`（第 21 章）；权限/策略位置：shell 经 guardedRouter 先过 execpolicy，prompt 再升级审批；apply_patch 仅过沙箱 checkWrite（第 14、16、20、29 章）。
- 错误包装 / 幂等 / 并发：
  - 错误统一 `toolError` 不抛异常，success=false、output 为可理解错误文本，结果回填模型后由模型换方案；拒绝只挡本次动作，不自动重试。
  - 并发：`executeBatch` 用 `Promise.all` 并发，结果按序号对齐，轨迹记批次序号；**`executeBatch` 未接入 loop**。loop 主链路（`loop.ts:256`）对一轮 toolCalls 用 for 循环逐个 await，前一个回填后才派发下一个；审批 Promise 未决会阻塞同轮后续调用（第 13 章）。
  - 工具幂等承诺：教程未涉及。
- 真实口径：`tools/src/tool_spec.rs:21` 枚举 Function / Namespace / ToolSearch / WebSearch / Freeform；`registry.rs:444` `RegisteredTool`、`:482` IndexMap；`spec_plan.rs:139` exposure Direct / Deferred / ModelOnly；`router.rs:106` ToolRouter、`:303` `build_tool_call`、`:419` `dispatch_tool_call_with_state`；`parallel.rs:138` `handle_tool_call`、`:220` `supports_parallel`、`:325` `tokio::spawn`、`:347` 共享读锁 / 排他写锁分支、`:439` `select!` 取消与超时回收；`orchestrator.rs:45` ToolOrchestrator、`:57` `run_attempt`、`:113` `run` 编排入口（第 12、13 章）。


<!-- ===== Hermes Agent ===== -->
## 10. 工具注册与执行管线

- **注册表 / 工具定义 schema**：
  - `ToolRegistry` 进程内单例；register-at-import；`ToolEntry` 字段 `名称/toolset/schema/handler/check_fn/check_fn_ttl/超时`。（第 18 章 18.1）
  - 工具文件导入即调 `register(registry)`；`discover_builtin_tools` 遍历 `_TOOL_MODULES` 元组，单模块失败记 warning 跳过；同名同工具集重复登记静默覆盖；少登记一个抛 `MissingRegistrationError`；真实静态脚本 `scripts/check_tool_discovery.py`（被 `just check` 调用）扫描漏登记模块。（第 18 章 18.1、18.3）
- **执行管线（校验 → 权限 → 钩子 → 执行 → 结果包装）**：
  - 管线顺序：存在性检查 → `check_fn` 门控 → pre hook（pass/deny/rewrite）→ 审批门控（仅 `APPROVAL_TOOLS` 且含 command）→ 注册表分发 → post hook（只读观察）→ 结果包装。（第 21 章 21.1、第 18 章 18.3）
  - 分发边界：任何 handler 异常都被包装成 `ToolResult`，不炸循环；`TypeError` 参数错误与其余异常分别归类，统一压成错误文本再走有界截断；成功与失败都写进 `dispatch_log`。（第 18 章 18.3）
- **错误包装 / 幂等 / 并发**：错误体有界（2048/8192，见第 8 节）；多工具 `ThreadPoolExecutor(max_workers=min(4, n))` 并发、按原序回填；交互工具串行。（第 7、18 章）
- **内置工具数量 / 名称（若教程有）**：
  - 四个 agent 级拦截工具（不走注册表，循环内联执行，注册表即便收到也只回 stub 错误）：`_AGENT_LOOP_TOOLS = {"todo_list", "memory", "session_search", "delegate_task"}`（`tools/calls.py` L69–80）；另有 `_READ_SEARCH_TOOLS = {"read_file", "search_files"}`。（第 18 章 18.4、附录 A）
  - 可用性门控 `check_fn`：返回 False 的工具对模型不可见；真实 TTL 30 秒（`_CHECK_FN_TTL_SECONDS`）+ 60 秒抖动宽限（最近成功过的探测在宽限内临时失败沿用上次结论）+ 探测线程 10 秒超时；mini 仅保留「TTL 缓存 + 异常判不可用」主干；可 `invalidate_checks()`。（第 18 章 18.2）
