# 第 11 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 11. MCP

- **传输（stdio / HTTP / socket）**：教学 `McpStdioClient` 用 `spawn` 启动子进程，stdio 三通道 pipe；协议 JSON-RPC 2.0 over stdio，行分隔 JSON。真实 PI 支持 stdio 与 HTTP 两种服务。（第19章 19.1、第17章 17.1）
- **配置与发现 / 按需暴露 / 资源**：
  - 真实：独立包 `packages/mcp`，内置 MCP 扩展读取 `mcp.json` 管理连接；`core/mcp-servers.ts` 只校验与保存配置；扩展可经 `registerMcpServer` 动态注册服务；资源工具 `list_mcp_resources / list_mcp_resource_templates / read_mcp_resource`。（第17章 17.1、18.3）
  - 教学：`McpServerConfig { command, args?, env?, cwd?, requestTimeoutMs? }`；发现流程 `initialize → tools/list → wrapMcpTool`；资源工具省略。（第19章 19.1）
  - 按需激活：`createToolSearchTool(catalog, activate)` 返回名为 `tool_search` 的工具，参数 `query`；执行时在目录中按名称与描述做**不区分大小写的子串匹配**，对每个命中工具调 `activate(match.tool)`（demo 中即 `agent.addTool(tool)` 追加到 `state.tools`），循环在下一次请求前比较工具声明，发现新增就写一条带 `toolsAdded` 的 system 消息；无匹配时返回可用工具清单，便于模型换关键词重试。（第18章 18.2）
  - 暴露方式（真实四种）：`direct`（直接声明给模型）、`deferred`（不声明，模型调 `tool_search` 命中后激活）、`codemode`（只允许脚本调用、不声明给模型）、`hidden`（已连接但不可达）。教学 `McpExposure` 仅实现 `direct/deferred/hidden`，codemode 不实现。（第17章 17.1、第19章 19.1）
- **会话池 / 超时 / 权限**：`requestTimeoutMs` 默认 `15000` ms；`#pending` 表按递增 id 保存 Promise 与定时器；连接关闭/进程退出/超时都清定时器并拒绝挂起请求；远程工具包装后 `executionMode:'sequential'`；工具名 `mcp__<server>__<tool>`；握手 `initialize`（协议版本 `2024-11-05`、clientInfo `mini_pi/1.0.0`）后发 `notifications/initialized` 通知。（第19章 19.1）
- **真实口径 vs 教学简化**：教学不支持 HTTP、OAuth、资源工具、codemode；远程 `isError` 与调用异常都收口为本地 `isError` 工具结果，不抛进循环。mock 服务 `examples/mcp/mock_mcp_server.mjs`（96 行）提供 `weather_lookup`、`reverse_text` 两工具，处理 `initialize / notifications/initialized / tools/list / tools/call`。（第18章 18.1、第19章 19.1、第17章 17.3）


<!-- ===== DeepAgents ===== -->
## 11. MCP

- 传输（stdio / HTTP / socket）：教学实现为 stdio——`subprocess.Popen` 启动服务器子进程，stdin 写请求、stdout 按行读响应、stderr 留日志；教程提及 HTTP/SSE 等为协议层面，未实现（第24、25章）。
- 配置与发现 / 按需暴露 / 资源：SDK 核心无内置 MCP 服务器管理器；CLI/deploy 在 `libs/code` 读取 MCP 配置、连接服务器、暴露工具；SDK 侧经 LangChain 工具接口接入，从 `create_deep_agent` 视角 MCP 工具与普通工具无本质区别（第24章「MCP 架构：SDK 边界、CLI 注册与协议要点」）。
- 会话池 / 超时 / 权限：教学 `MCPStdioClient(argv, timeout=10.0)`：自增请求 id、后台守护线程逐行读 stdout 入队列；`request` 在 deadline 内按 id 匹配响应，超时抛 `TimeoutError`，服务器关闭抛 `MCPError`，响应含 `error` 字段抛 `MCPError`；`notify` 发无 id 通知；`close` 关 stdin → `terminate` 等待 3s → 超时 `kill`；工具名前缀 `mcp__{server_name}__{tool}`（第25章「MCP 桥接实现」，mcp.py 全文 155 行）。MCP 工具同样需权限与审批，不因协议标准而天然可信（第24章）。
- 真实口径 vs 教学简化：生产还需处理工具清单运行中变化（`tools/listChanged` 防抖刷新）、并发调用带请求 id 与超时取消、stdio 子进程 stderr 持续排空、超时取消与资源清理；`examples/mcp_mock_server.py` 不到一百行实现握手、列表、调用（第24、25章）。
- 协议流程：启动服务器 → `initialize`（协商协议版本与能力）→ `notifications/initialized` → `tools/list`（name/description/inputSchema）→ `tools/call`（name/arguments）→ 服务器返回 `content` 数组，文本块拼接为文本结果，`isError` 表工具级错误；JSON-RPC error 对象须转为异常/错误结果，不能当正常文本吞掉（第24章）。教学 initialize 协议版本 `2025-06-18`，clientInfo `mini_deepagents/0.1`（第25章 mcp.py）。


<!-- ===== DSH / Cordis ===== -->
## 11. MCP

- **传输（stdio / HTTP / socket）**：教学占位 `MCPClientService`（mcp.ts，第 23 章）只在进程内 Map 存 server 定义，**没有握手、超时、断线重连与清单刷新**。真实 MCP 传输：stdio、HTTP/SSE；协议为 JSON-RPC（第 23 章术语卡）。
- **配置与发现 / 按需暴露 / 资源**：
  - `MCPServerDefinition`（types.ts）：`name`、`tools: ToolDefinition[]`、`resources?: Array<{ uri: string; content: string }>`。
  - 方法：`connect(server)` 同名抛 `MCP Server 已连接：${name}`，返回移除函数；`listTools()` 返回 `{ server, name }[]`；`readResource(uri)` 按 uri 找 content，找不到抛 `MCP 资源不存在：${uri}`；`listServers()` 返回名称数组（mcp.ts，第 23 章）。
  - 教学版 MCP 工具**不会自动注册进模型工具列表**：需上层适配成 ToolDefinition 并注册、做权限过滤（第 23 章自测题）。
- **会话池 / 超时 / 权限**：教学版未实现连接生命周期、会话池、超时取消与资源权限控制；真实客户端至少要 initialize → initialized 通知 → tools/list / resources/list，带协议版本协商与超时；`tools/listChanged` 后防抖刷新；stdio 子进程退出清理其工具并标记错误；HTTP/SSE 断线重连与请求 id 匹配；资源按 uri 做权限控制，server 能力声明做供应链审查（第 23 章）。
- **真实口径 vs 教学简化**：RPCGateway 与 MCPClientService 是"接缝形状"占位，不是 ACP/Codex/Claude Code 真实实现（第 20 章）。真实 base 包 MCP/外部生态对接由各子代理与工具包承担（base 包 package.json）。


<!-- ===== OpenCode ===== -->
## 11. MCP

- 传输（stdio / HTTP / socket）：教学内核 `McpClient.connect` `spawn` 子进程，JSON-RPC 2.0 over stdio 按行通信；`protocolVersion: '2025-06-18'`，`clientInfo {name:'mini_opencode', version:'1.0.0'}`。握手序列：`initialize` → `notifications/initialized` → `tools/list` → `tools/call`；另 `resources/list` → `resources/read`（第14章「MCP：stdio 握手、工具发现与资源读取」）。
- 配置与发现 / 按需暴露 / 资源：server `instructions` 写入上下文源 `mcp:<server>:instructions`；工具注册为 `mcp_<server>_<tool>`，namespace `mcp_<server>`，默认 codemode=true 进 Code Mode 目录。资源按 URI 读取（如 `notes://guide`）；prompt 是 MCP 除工具/资源外的另一类能力（教程未展开 prompt 接入）。
- 会话池 / 超时 / 权限：教学内核无连接池、无超时配置、无 MCP 权限分域；权限靠 managed policy `deny({mcpServers})` 与工具快照过滤（第14、18章）。
- 握手与消息字段：`McpClient` 字段 `name/proc/nextId/buffer/pending/instructions/serverInfo/tools/log`；`nextId` 从 1 递增，`pending` Map 按 id 挂起请求/响应；stdout 按行累积 buffer 解析 JSON-RPC，stderr 只进 `log`。`initialize` 后取 `init.instructions` 与 `init.serverInfo`，发 `notifications/initialized` 再 `tools/list`；`callTool` 把 `result.content[].text` 拼成文本；`listResources/readResource` 对应 `resources/list`、`resources/read`；`close()` `proc.kill()`（第14章 mcp.ts）。
- 真实口径 vs 教学简化：真实 OpenCode 的 MCP 支持 local（stdio）与 remote（HTTP/SSE），工具列表变化会监听并防抖刷新注册表；教学内核仅 spawn stdio 假服务器（`scripts/fake_mcp_server.mjs`），不监听列表变化。真实工具名用 `mcp_<server>_<tool>` 或双下划线形式（第14章）。


<!-- ===== DeerFlow ===== -->
## 11. MCP

- **传输**：真实 `build_server_params` 支持 stdio（`command` 必填，`args/cwd/env`）与 sse/http（`url` 必填，`personal_public_network` 挂 httpx 工厂，`headers` 经 `illegal_header_value_reason` 校验）；`stdio_binding_fingerprint` 不含密钥取指纹（第 16 章）。MCP 是 JSON-RPC 2.0 协议，可用 stdio、SSE、HTTP 等多种传输，再被适配成 Harness Tool；不要把 MCP 说成普通 RPC（附录 D.2 题 14、第 31 章题 2）。
- **配置与发现 / 按需暴露 / 资源**：握手 `initialize`（protocolVersion/capabilities/clientInfo）→ 服务端返 serverInfo 与 capabilities → `notifications/initialized`；之后 `tools/list`、`tools/call`；通知无 id 无响应；resources 与 tools 两类对象（第 16 章）。结果转换：宿主路径→`/mnt/user-data/` 虚拟路径翻译，文件本身不复制；`ResourceLink` 永不转 URL file 块；http(s) 图片链接保留图片块；其余链接降级短文本占位 + resource_links；未解析路径不泄露 `file://` URI；`data:/blob:` URI 丢弃（第 16 章）。
- **会话池 / 超时 / 权限**：真实 `MCPSessionPool`：`MAX_SESSIONS=256`；`SESSION_CLOSE_TIMEOUT=_MCP_DISCONNECT_CLEANUP_TIMEOUT_SECONDS`；条目键 `(server_name, scope_key, owning_loop, ownership_domain)`；`_inflight` 在途创建合并；`threading.Lock`；`_active_calls` 按 owner 身份计数；`_teardown_tasks` 强引用回收任务；`_bindings`、`_retired` 退役标志；`get_session` 校验绑定不符抛 `StaleMCPBindingError`；指纹防 remove/re-add ABA；容量满先淘汰空闲受害者（第 17 章）。
  - mini `MCPSessionPool`：`max_sessions=4、ttl_ticks=3`；`register_server`；`tick(n)`；`_evict_expired`：refcount=0 且 `clock-last_used_tick>ttl_ticks`；`acquire` 复用 refcount；`register_into` 返限定名（第 17 章）。`FakeStdioTransport` exchange timeout 5.0s，按 `estimated_latency_s` 判超时；错误码 `-32600` 未握手调用、`-32002` 未初始化会话、`-32602` 未知工具、`-32001` 超时；`MCPToolAdapter` 限定名 `mcp__<server>__<tool>`；handler 错误 `mcp_timeout`(retryable)、`mcp_error`（仅 -32001/-32000 retryable）、`mcp_tool_error`(retryable=false)；文本块聚合（第 16 章）。
- **真实口径 vs 教学简化**：真实有 OAuth、用户级配置、长任务、跨 loop 归属与 LRU 空闲淘汰；mini 为进程内字典 + tick 过期模型，无 OAuth 与跨进程会话（第 17、30 章）。


<!-- ===== Codex CLI ===== -->
## 11. MCP

- 传输（stdio / HTTP / socket）：教学仅 stdio 传输；一行一帧 JSON-RPC 2.0，`onStdout` 按换行切帧并在 buffer 保留不完整行。握手 `initialize → notifications/initialized → tools/list`；方法 `callTool / listResources / readResource`；close 清定时器 / 监听器 / 子进程。教学超时 `timeoutMs=3000`（第 22 章）。
- 配置与发现 / 按需暴露 / 资源：工具名 `mcp__<server>__<tool>`、kind=mcp；配置为 `mcp_servers` 表（真实 `config/mod.rs:1044` `Constrained<HashMap<..., McpServerConfig>>`；`mcp_types.rs:232` McpServerConfig、`:244` enabled 默认值、`:405` command、`:407` args，含认证流、environment_id、required 启动失败行为）。
- 会话池 / 超时 / 权限：教学 pending Map 保存请求编号对应的 resolve / reject / 定时器，超时、关闭、子进程退出时统一结束；**教学 MCP 处理器（mcp.ts:224-237）直接 callTool，既不询问审批也不执行 execpolicy**。
- 真实口径 vs 教学简化：真实 `rmcp_client.rs:876` initialize、`:967` tools/list、`:1100` resources/list、`:1193` resources/read、`:1382` tools/call；`mcp.rs:561` catalog、`:579` overlay；`mcp_tool_call.rs:174 / :301 / :871`；`handlers/mcp.rs:57` mcp__ 前缀、`:187 / :626`。真实在 MCP 工具调用前有审批门禁与命令策略判定；教学省略 HTTP 传输、OAuth、elicitation、工具列表更新通知（第 22 章；README 已知简化）。


<!-- ===== Hermes Agent ===== -->
## 11. MCP

- **传输（stdio / HTTP / socket）**：教程未明确列 MCP 传输类型；真实 `tools/mcp/` 目录下 `transport.py` 管配置与传输，`connection.py` 管连接。（第 22 章 22.1）
- **配置与发现 / 按需暴露 / 资源**：
  - `MCPManager`（`tools/mcp/manager.py` 1208 行）按 profile 管理 MCP 服务端：发现、状态、探测、注册与摘除；`handlers.py` 桥接调用，`runtime.py` 生命周期，`policy.py` 策略。（第 22 章 22.1）
  - 握手后流程：连接服务端 → 列出 `(tool_name, description, schema)` → 登记进注册表 → 调用时桥接转发到远端 → 断线/重连按服务端键摘除旧清单、重铺新清单。MCP 工具归 `mcp-*` 工具集，摘除归属检查对 `mcp-*` 豁免。（第 22 章 22.1）
  - 服务端可按配置 `enabled: false` 跳过而不断线；教程未涉及 MCP 资源（resources）、prompts 原语。（第 22 章 22.3）
- **会话池 / 超时 / 权限**：教程未涉及专门 MCP 会话池与超时配置；远端 MCP 服务探测不可用时，工具在 schema 层被 check_fn 门控掉，不 advertised 给模型；探测抛异常按不可用处理，不拖垮其余工具。（第 22 章 22.5）
- **真实口径 vs 教学简化**：
  - 断线摘除：mini `unregister(name)` 先清 check_fn 缓存再从工具表移除；真实工程区分归属——插件只能摘除自己作用域内工具，跨 profile 插件模块不能摘除全局工具；断线时「缓存里有、线上服务端没列」的幽灵工具一并摘除记日志。（第 22 章 22.2）
  - 名冲突：mini 重复名直接抛 `ValueError("工具名重复注册")`；真实区分两种情形：同工具集内重连（MCP 刷新）允许；跨工具集影子覆盖默认拒绝，覆盖内置需 `override=True` 且插件命名空间被操作者显式 opt-in（`allow_tool_override`）；归属按 handler 定义模块穿透识别，防回调链/partial/包装层洗白。（第 22 章 22.4）
  - 风险提示：MCP schema 与描述来自远端、本地不可控，恶意/被注入服务端可在描述里诱导模型调用敏感动作；服务端应在可信边界内接入，远端工具仍走统一审批、钩子管线与 check_fn 门控。（第 22 章 22.6）
