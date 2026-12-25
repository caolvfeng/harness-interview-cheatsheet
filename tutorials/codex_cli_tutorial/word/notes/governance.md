# 治理组 · 源码锚点笔记（config / approval / hooks / mcp）

> 基线：openai/codex commit `6d81c1ff938eb52a6984cbe0e7f5de7938a2c6c2`。
> 真实 Rust 源码只读对照，`mini_codex/` 为教学确定性复刻；行号均按该 commit 核对。

## 1. 模块对照表

| mini 模块 | 职责 | 真实源码锚点（codex-rs/...:行号） |
| --- | --- | --- |
| `config.ts` | TOML 子集解析、四层深合并、provenance、未知键告警、managed-only hook 解析 | `core/src/config/mod.rs:734`（`model`）、`:1026`（`cwd`）、`:1044`（`mcp_servers: Constrained<HashMap<...>>`）、`:1310`（`features`）；`config/src/config_layer_source.rs:9`（`ConfigLayerSource`：PackagedDefaults / Mdm / System / EnterpriseManaged / User / Project / SessionFlags）；`config/src/mcp_types.rs:232`（`McpServerConfig`）、`:244`（`enabled` 默认值）、`:405`（`command`）、`:407`（`args`）；`config/src/hook_config.rs:13`（`HooksFile`：description + hooks）、`:22`（`HooksToml`：事件扁平展开 + state）；`docs/config.md:11`（`allow_managed_hooks_only` 只在 `requirements.toml` 生效） |
| `approval.ts` | 策略 × 场景 → auto/ask/deny；请求登记；responder/异步结算；会话内 saved 复用 | `protocol/src/protocol.rs:1167`（`AskForApproval`：UnlessTrusted(untrusted) / OnRequest(on-failure 别名) / Granular / Never）、`:4743`（`ReviewDecision`：Approved / ApprovedForSession / Denied / Abort 等）；`core/src/tools/approvals.rs:549`（`check_approval_requirement`）、`:573`（`request_approval`）、`:587`（`request_approval_with_user_prompt`）、`:815`（`request_user_approval`）；`core/src/session/command_approval.rs`（命令审批与会话内记忆）；`protocol/src/environment.rs:179`（`has_full_access`：Never + 禁用权限档案才全放行） |
| `hooks.ts` | HookBus 注册/顺序执行、blocked 短路、modified* 合并、additionalContext 拼接、onlyManaged 跳过 | `hooks/src/engine/dispatcher.rs:174`（按配置顺序 `for` 遍历 handlers）、`:206`（`timeout_sec`）、`:228`（executor handlers 二次遍历）；`hooks/src/engine/command_runner.rs:30`（`tokio::time::timeout`）、`:237-243`（超时判定与 hook timed out）、`:297`（后台 spawn）、`:302`（`command.spawn()`）；`hooks/src/events/pre_tool_use.rs` / `post_tool_use.rs` / `user_prompt_submit.rs` / `stop.rs`（四类事件载荷）；`core/src/hook_runtime.rs:1`（hook 运行时接入 Session/Turn）；`protocol/src/hooks.rs:156`（`command` 配置字段） |
| `mcp.ts` | stdio JSON-RPC 握手、工具发现与注册、工具调用、资源读取、子进程生命周期 | `rmcp-client/src/rmcp_client.rs:876`（`initialize`）、`:907`（initialize result）、`:967`（`tools/list`）、`:1100`（`resources/list`）、`:1193`（`resources/read`）、`:1382`（`tools/call`）；`core/src/mcp.rs:561`（catalog 注册 MCP 服务器）、`:579`（overlay 注册）；`core/src/mcp_tool_call.rs:174`（`handle_mcp_tool_call`）、`:301`（开始通知）、`:871`（完成通知）；`core/src/tools/handlers/mcp.rs:57`（`LEGACY_MCP_TOOL_NAME_PREFIX = "mcp__"`）、`:187`（`tool_name`）、`:626`（`server.tool` 命名） |

## 2. 配置分层机制要点（config.ts ↔ config crate / mod.rs）

- **合并顺序**：`defaults → user → project → managed/requirements → session`，后层覆盖前层；`deepMerge` 对普通对象递归合并，数组与标量后者覆盖。真实 codex 的层来源见 `config_layer_source.rs:9`，`mod.rs` 用 `Constrained<T>` 包做类型与策略校验，教学版只做字段补齐与告警。
- **Provenance**：`loadConfig` 记录每个顶层键最终来自哪个 layer.name；真实实现在合并阶段保留每项配置的来源句柄，供 TUI/审计展示「这个 model 是哪份配置定的」。
- **键名映射**：TOML 用 snake_case（`approval_policy` / `mcp_servers` / `writable_roots` / `allow_managed_hooks_only`），TS 接口用 camelCase；解析后统一递归转 camelCase。
- **未知键**：不在 `KNOWN_KEYS` 集合内的顶层键进 `warnings`，不阻断加载。真实 codex 对未知字段走 `deny_unknown_fields`，教学版宽松告警。
- **managed-only hook**：`allowManagedHooksOnly=true` 时 `resolveHooks` 只保留 `source/name` 为 managed（含 requirements）的 hook，其余进 `ignored` 并标注原因。该约束只在 `requirements.toml` 生效（`docs/config.md:11`），写进普通 `config.toml` 不启用。
- **TOML 子集边界**：支持注释、`[section]`、`[section.sub]`、`[[hooks]]` 数组表、字符串/整数/布尔/字符串与整数数组、行尾注释；不支持内联表、多行字符串、日期，遇到即抛带行号错误。
- **真实结构差异**：真实 hook 配置是「事件 → matcher 组 → handler 列表」的嵌套结构（`hooks.rs:12` `HookEventsToml`、`hook_config.rs:22`）；教学版用扁平 `[[hooks]]`（`{event, command, enabled?}`）表达，便于在快照里直接看到每条 hook 的来源与托管标记。

## 3. 审批机制要点（approval.ts ↔ approvals.rs / protocol.rs）

- **模式判定** `approvalModeFor(policy, prompt, sandbox)`：
  - `untrusted`：除只读工具（`kind==='tool'` 且 `source==='read-only'`）外都 `ask`；
  - `on-failure`：`auto`（先执行，失败/越权再升级，重试由调用方处理）；
  - `on-request`：`ask`；
  - `never`：需要询问时直接 `deny`——注意 never 不是自动批准，而是拒绝升级询问（`protocol.rs:1187` 注释）。
  - 附加规则：`source==='sandbox-bypass'` 且沙箱不是 `danger-full-access` 时，untrusted/on-request 下也要 `ask`；`danger-full-access` 下命令类自动放行（对照 `environment.rs:179` 的全放行判定）。
- **请求生命周期**：`ask` 先判 auto/deny/saved；都不中则生成 `apr_xxx` 请求、广播 `approval_requested`；有 responder 立即结算，否则挂起等待 `resolve(requestId, decision)`。结算时记录 `decidedBy`：policy / saved / user / responder。
- **会话内复用**：`approved_for_session` 把命令前缀（前两词，不足取首词）或补丁/工具路径压入 `saved`；同类请求命中后 `decidedBy='saved'`，不再询问。真实 codex 的会话记忆与 execpolicy amendment 对应 `approvals.rs` 的 `proposed_execpolicy_amendment` 与 `ApprovedForSession`。
- **幂等**：`resolve` 找不到请求或请求已决定都返回 `false`；重复结算不二次写 saved、不重复广播。真实实现对已决请求同样做状态检查。
- **决策语义**：`denied` / `abort` 让工具回失败、模型换方案；`approved` 单次放行；`approved_for_session` 本次会话内同类免问。

## 4. Hooks 机制要点（hooks.ts ↔ hooks/engine）

- **注册与顺序**：`register` 按调用顺序入队；`run(event)` 只跑事件匹配的 hook，顺序与注册一致（对应 `dispatcher.rs:174` 的配置顺序遍历）。
- **短路**：任一 hook 返回 `blocked` 即停止后续同事件 hook，`calls` 里记录 `blocked=true` 与 reason。真实 dispatcher 在 handler 给出 blocking 结果时中断后续链。
- **结果合并**：`modifiedInput` / `modifiedArgs` / `modifiedOutput` 后值覆盖先值；`additionalContext` 逐段换行拼接。这些字段对应真实 hook 输出 schema（`hooks/schema/generated/pre-tool-use.*`）：改写输入/参数/输出、追加上下文。
- **内置规则替代外部进程**：真实 hook 是外部命令/子进程，stdin 传 JSON、stdout 回结构化结果，带 `timeout_sec`（`command_runner.rs:237-243`）；教学版 `createHookHandler` 用确定性内置规则代替：
  - `block-rm`：`pre_tool_use` 且参数含 `rm -rf` → blocked；
  - `audit`：任何事件只记录、放行；
  - `redact-secrets`：`post_tool_use` 把 `sk-xxxx` 打码成 `[REDACTED]` 并回写 `modifiedOutput`；
  - 其他命令名：通用放行。
- **onlyManaged**：`buildHookBus({onlyManaged:true})` 注册阶段就跳过非托管 hook，记入 `skipped`，不进入执行链。

## 5. MCP 机制要点（mcp.ts ↔ rmcp-client / mcp_tool_call）

- **握手序列**：`connect` spawn 本地子进程（Windows 无 shell）→ 发 `initialize`（protocolVersion / clientInfo / capabilities）→ 收 `serverInfo` 与 `instructions` → 发 `notifications/initialized` 通知 → `tools/list` 落盘工具表。对照 `rmcp_client.rs:876` 的 initialize 与 `:967` 的 tools/list。
- **帧格式**：一行一帧 JSON-RPC 2.0；有 id 的请求挂在 `pending` Map 里等待同 id 响应；通知无 id 不等待。超时用 `timeoutMs`（默认 3000），超时/子进程退出都会 reject 挂起请求。
- **工具命名**：教学版统一 `mcp__<server>__<tool>`；真实前缀见 `handlers/mcp.rs:57`，命名空间规则见 `:187`、`:626`。
- **注册进内核**：`registerMcpTools` 把每个 MCP 工具包成 `kind='mcp'` 的 `ToolSpec` 注册进 `ToolRegistry`；handler 内广播 `mcp_tool_call_begin`（callId/server/tool/arguments）→ `client.callTool` → `mcp_tool_call_end`（callId/ok），结果回填成 `mcp_tool_call` item（arguments + output）。事件对应 `mcp_tool_call.rs:301` 开始、`:871` 完成。
- **资源**：`listResources`（`resources/list`）、`readResource`（`resources/read`）；对照 `rmcp_client.rs:1100`、`:1193`。
- **生命周期**：`close()` kill 子进程、清定时器、移除监听器并 reject 剩余挂起请求；demo 与测试均在 `finally` 中关闭，避免挂起子进程。
- **错误语义**：工具调用失败在结果里带 `isError=true`；未知工具/未知资源由服务器回 JSON-RPC error，客户端按异常向上抛出（测试用 `assert.rejects` 覆盖）。

## 6. 交付物与验证命令

```powershell
# 案例快照（在 codex_cli_tutorial 下执行）
node demos/demo_19_config_layers.mjs
node scripts/snapshot_one.mjs demos/demo_19_config_layers.mjs
node scripts/snapshot_one.mjs demos/demo_20_approval_flow.mjs
node scripts/snapshot_one.mjs demos/demo_21_hooks.mjs
node scripts/snapshot_one.mjs demos/demo_22_mcp.mjs

# 测试（11 条断言）
node --test tests/approval-hooks-mcp.test.mjs
```

| 交付文件 | 说明 |
| --- | --- |
| `mini_codex/config.ts` | 类型、`DEFAULT_CONFIG`、`parseToml`、`deepMerge`、`loadConfig`、`resolveHooks` |
| `mini_codex/approval.ts` | `approvalModeFor`、`ApprovalService`（ask/resolve/saved/幂等） |
| `mini_codex/hooks.ts` | `HookDefinition`、`HookBus`、`createHookHandler`、`buildHookBus` |
| `mini_codex/mcp.ts` | `McpClient`、`mcpToolName`、`registerMcpTools`、`McpToolDef` |
| `scripts/fake_mcp_server.mjs` | 零依赖 stdio JSON-RPC 假服务器：initialize / tools / resources |
| `demos/demo_19_config_layers.mjs` | 四层合并、provenance、warnings、managed-only、坏 TOML |
| `demos/demo_20_approval_flow.mjs` | 策略模式表、responder 结算、saved 复用、异步 denied、never 拒绝 |
| `demos/demo_21_hooks.mjs` | 打码、PreToolUse 拦截、Prompt 拦截、onlyManaged 跳过 |
| `demos/demo_22_mcp.mjs` | 握手、发现工具、Loop 调用、资源读取、close 释放 |
| `tests/approval-hooks-mcp.test.mjs` | 11 条 node:test 断言（含 MCP 子进程 finally 关闭） |

## 7. 教学取舍与已知简化

- 不引入真实 toml crate、不做 `Constrained<T>` 类型校验、不解析内联表/多行字符串；
- hook 不 spawn 外部命令，用内置规则代替进程与超时；
- MCP 只实现 stdio 传输，不含 HTTP/Streamable HTTP、OAuth、elicitation、工具列表更新通知；
- 审批的权限档案（PermissionProfile）、execpolicy amendment、network/guardian 复核在教学版未展开，仅在 `source` 字段保留触发来源标识；
- 未改动脊梁文件与 `index.ts`；本组模块由 demo/测试直接按路径导入。
