# 工具路由与执行环境组 · 源码锚点笔记（tool_router / patch / shell / execpolicy / sandbox / network）

> 基线：openai/codex commit `6d81c1ff938eb52a6984cbe0e7f5de7938a2c6c2`。
> 真实 Rust 源码只读对照，mini_codex 为教学确定性复刻；行号均按该 commit 核对。

## 1. 模块对照表

| mini 模块 | 职责 | 真实源码锚点（codex-rs/...:行号） |
| --- | --- | --- |
| `tool_router.ts` | 单调用分派、批量并发、轨迹留痕、输出截断、四个内置工具注册 | `core/src/tools/router.rs:106`（`ToolRouter` 结构：registry + model_visible_specs）、`:303`（`build_tool_call`：模型响应项 → `ToolCall`）、`:419`（`dispatch_tool_call_with_state` 分发入口）；`core/src/tools/parallel.rs:138`（`handle_tool_call`）、`:220`（`supports_parallel` 判定）、`:325`（`tokio::spawn` 派发任务）、`:347-359`（并行取读锁 / 互斥取写锁）、`:439-461`（`select!` 取消与超时回收）；`core/src/tools/orchestrator.rs:1`（协调审批、沙箱、失败重试）、`:57`（`run_attempt` 单次尝试）、`:113`（`run` 编排入口） |
| `patch.ts` | 补丁语法解析、Add/Update/Delete hunk、原子化落盘、changes 摘要 | `apply-patch/src/parser.rs:4-22`（Lark 语法：begin/add/delete/update/end）、`:37-45`（五个标记常量）、`:141`（`parse_patch` 入口）；`apply-patch/src/lib.rs:136`（`ApplyPatchFileChange`：Add/Delete/Update）、`:76`（`ApplyPatchError` 错误分类）；`apply-patch/src/file_update.rs`（上下文定位与新内容推导）；`core/src/tools/handlers/apply_patch.rs:124`（hunks → protocol changes）、`:137`（事件携带 changes） |
| `shell.ts` | 确定性虚拟 shell、一次性/持久会话、超时、输出截断、写准入、curl 网络准入 | `core/src/unified_exec/process_manager.rs:1`（一次性/持久会话与进程管理总装）；`core/src/unified_exec/process.rs:25`（`OutputBuffers`：pending + transcript 双缓冲）；`core/src/unified_exec/output.rs:11`（`CapturedStream`：text + omitted_bytes）、`:35`（`render`：按截断策略出文本）、`:61`（截断告警与 token 计数）；`core/src/unified_exec/mod.rs:77`（输出上限 1 MiB）、`:78`（token 上限 = 字节/4）；`core/src/exec.rs:61`（默认超时 10s）、`:68`（超时退出码 124，沿用 Unix `timeout` 惯例）；`core/src/tools/handlers/unified_exec.rs:22`（`ExecCommandHandler`，session_id 对应终端进程） |
| `execpolicy.ts` | Starlark 风格规则解析、最长前缀匹配、复合命令取最严、默认 prompt | `execpolicy/src/parser.rs:55`（`PolicyParser::parse`：解析策略文本）、`:63`（`AstModule::parse` Starlark AST）；`execpolicy-rules/src/decision.rs:9`（`Decision`：Allow/Prompt/PromptUser/Forbidden）、`:22`（`Decision::parse` 字符串映射）；`execpolicy-rules/src/rule.rs:55`（`PrefixPattern::matches_prefix` 前缀匹配）、`:77`（`RuleMatch`：PrefixRuleMatch/HeuristicsRuleMatch）；`core/src/exec_policy.rs:1`（策略接入命令执行与审批流程） |
| `sandbox.ts` | 三档沙箱策略展开、路径前缀判定、三平台规则渲染 | `sandboxing/src/manager.rs:53`（`get_platform_sandbox`：按 OS 选 Seatbelt/Linux seccomp/Windows token）、`:91`（`SandboxCommand`：program/args/cwd/env）；`sandboxing/src/seatbelt.rs:64`（基础 SBPL 策略文件）、`:417`（file-read* / file-write* 权限类别）、`:433`（`subpath` 匹配）；`sandboxing/src/bwrap.rs:31`（bwrap 程序名）、`:98-105`（探针 argv：`--ro-bind / /`）；`sandboxing/src/linux.rs:1`（bubblewrap 与 Legacy Landlock 双模式）、`:154`（`LegacyLandlock` 枚举）、`:347`（`--use-legacy-landlock` argv）；`sandboxing/src/windows.rs:39`（`WindowsToken`）、`:51`（`SandboxBackend::prepare` 落盘受限 token/AppContainer 策略） |
| `network.ts` | full/none/restricted 三档、域名通配匹配、拒绝优先、决策留痕 | `network-policy-types/src/lib.rs:41`（`NetworkDomainPermission`：None/Allow/Deny）、`:38`（序：None < Allow < Deny，拒绝优先）、`:89`（`effective_entries` 同模式去重与优先级归并）；`network-proxy/src/domain_matcher.rs:35-39`（精确 / `*.domain` 子域 / `**.domain` 裸域规则语义）、`:60`（`is_match` 逐条判定）；`core/src/tools/network_approval.rs:1`（工具层网络审批上下文）；`core/src/tools/orchestrator.rs:67`（执行前先 `begin_network_approval`，结束后转 deferred） |

## 2. 工具路由与并发机制要点（tool_router.ts ↔ router.rs / parallel.rs / orchestrator.rs）

- **单调用主干**：`ToolRouter.execute` 先查注册表 → 解析 JSON 参数 → 调处理器 → 捕获异常 → 超长截断，任一步失败收敛为 `toolError`，对应 `router.rs:419` 的分发入口与 `parallel.rs:138` 的单次包装。教学版不抛未声明异常，模型始终拿到可理解的失败文本。
- **并发模型**：`executeBatch` 用 `Promise.all` 同时派发，结果按调用序号对齐。真实 codex 在 `parallel.rs:325` 为每个调用 `tokio::spawn`，并在 `:347-359` 按 `supports_parallel` 决定取共享读锁（并行）还是排他写锁（互斥）；教学版不做读写互斥，轨迹里保留 `order` 批次序号与 `note`。
- **轨迹**：`trace` 记录 callId / toolName / ok / ms / order / note。真实实现在 `parallel.rs:297-307` 的 `record_result_ready` 记录就绪时刻，并有 `ToolCallTimingGuard`（`:562`）区分派发耗时与处理器耗时；教学版用确定性固定阶梯耗时，不读真实时钟。
- **编排层**：`orchestrator.rs` 在处理器外面包了一层审批 → 沙箱 → 失败重试协调（`run_attempt` :57）；教学版把这层协调下放到 `deps.checkWriteFor` 与工具处理器内部，`registerBuiltinTools` 只负责把四个内置 spec 绑到对应处理器。

## 3. apply_patch 机制要点（patch.ts ↔ apply-patch）

- **语法子集**：`*** Begin Patch` / `*** Add File:` / `*** Update File:` / `*** Delete File:` / `*** End Patch`；Add 正文为 `+` 行；Update 正文为 `@@` 定位行、` ` 上下文、`-` 删除、`+` 新增。语法与 `parser.rs:4-22` 的 Lark 文法一致，教学版省略了 `*** Move to:` 与 `*** End of File`。
- **原子性**：`applyPatch` 先在 `files` 副本上完成全部 hunk 定位与替换，任一 op 上下文不匹配、目标缺失或被 `check` 拒绝，直接返回失败且原 fs 不变；全部成功后才一次性提交副本。对照真实 `file_update.rs` 的 `derive_new_contents_from_chunks` 与 `lib.rs:136` 的变更分类。
- **回传契约**：成功返回 `FileChange[]`（path / kind / added / removed）与 A/M/D 摘要文本；工具层处理器在 `apply_patch.rs:124` 把 hunks 转成 protocol changes，事件在 `:137` 携带同一组 changes。
- **失败路径**：上下文不匹配（`update-file: context not found`）、删除不存在文件（`delete-file: not found`）、沙箱拒绝写（`sandbox denied write: <path>`）三类，教学版与真实错误分类一一对应，只是错误文案做了教学简化。

## 4. Unified Exec 机制要点（shell.ts ↔ unified_exec / exec.rs）

- **统一执行路径**：一次性命令与持久会话都走 `VirtualShell.run`；`sessionId` 存在 `sessions` Map 里，跨命令共享 cwd 与命令历史。真实 codex 的 `process_manager.rs` 维护终端进程表，`session_id` 即终端进程号（`unified_exec.rs:22`）。
- **确定性**：耗时用固定阶梯（每段 +10ms），不读真实时钟；`sleep N` 在 `N×1000 > timeoutMs` 时返回 `exitCode 124`、`timedOut=true`、`durationMs=timeoutMs`、空输出，退出码沿用 `exec.rs:68` 的 Unix 惯例。
- **输出截断**：超过 `maxOutputChars` 时用 `truncateMiddle` 保留头尾并置 `truncated=true`。真实 `output.rs:35` 的 `render` 按 `TruncationPolicy` 出文本，`output.rs:61` 附截断告警与原始 token 计数；上限常量见 `mod.rs:77-78`（1 MiB / 字节÷4）。
- **准入**：重定向写入、`touch`、`mkdir`、`rm` 都先过 `checkWrite`；被拒退出码 1，输出含 `sandbox denied write`。`curl` 先过 `NetworkProxy.request`，被拒退出码 7（网络不可达惯例），输出 `network blocked: <host>`。
- **内置命令**：`ls / cat / echo / pwd / cd / mkdir / touch / rm / grep / wc / sleep / curl`，外加 `handlers` 注册表注入的自定义命令；支持 `&&` 与 `;` 串联，`&&` 遇失败短路。

## 5. execpolicy 机制要点（execpolicy.ts ↔ execpolicy / execpolicy-rules）

- **教学解析器**：`prefix_rule(name=..., pattern=[...], decision="allow|prompt|forbidden", justification=...)`，支持 `#` 注释、多行调用、字符串数组；解析失败抛带行号的 `Error`。真实实现用 Starlark 解释器求值（`parser.rs:63`），builtin 规则函数由 `policy_builtins` 注册；教学版去掉了解释器依赖，只保留同一类声明形态。
- **匹配语义**：单段按最长前缀匹配（更具体的前缀优先），规则未命中默认 `prompt`。对应 `rule.rs:55` 的 `PrefixPattern::matches_prefix` 与 `rule.rs:77` 的 `RuleMatch`。
- **复合命令**：`splitCommand` 按 `; && || |` 拆段，逐段决策后整体取最严（`forbidden > prompt > allow`）。真实 `core/src/exec_policy.rs` 在命令进入执行前完成策略判定，`prompt` 决策再交审批层（`AskForApproval`）处理；`forbidden` 直接拦截。
- **默认策略**：`DEFAULT_POLICY_TEXT` 放行了 `ls / cat / npm test / git status|diff|log`，禁止 `rm -rf`，是对真实默认放行集合的教学改写；真实默认策略还包含解释器、包管理器前缀与危险命令启发式（见 `core/src/exec_policy.rs` 的 `BANNED_PREFIX_SUGGESTIONS`）。

## 6. 沙箱后端机制要点（sandbox.ts ↔ sandboxing）

- **策略展开**：`read-only` → 无可写根、网络 `none`；`workspace-write` → 可写根 `[cwd, /tmp]`、网络 `restricted`；`danger-full-access` → `allowedAll=true`、可写根 `['/']`、网络 `full`。真实 `manager.rs:53` 按 OS 选后端，`SandboxCommand`（`:91`）携带 program/args/cwd/env。
- **路径判定**：`checkWrite/checkRead` 先归一化折叠 `..` 与重复斜杠，再用 `isWithin` 做前缀匹配；只读模式拒绝一切写。真实后端在 `seatbelt.rs:433` 用 `subpath` 做路径包含判定，语义与前缀一致。
- **三平台规则渲染**：
  - macOS：`seatbelt` SBPL S-表达式，`(deny default)` + `(allow file-read*)` + 逐可写根 `(allow file-write* (subpath "..."))`；基础策略文件见 `seatbelt.rs:64`，权限类别见 `:417`。
  - Linux：`bwrap` argv（`--ro-bind / /` + 可写目录 `--bind`）+ landlock 写限制；探针 argv 见 `bwrap.rs:98-105`，Legacy Landlock 兼容模式见 `linux.rs:154,347`。
  - Windows：受限令牌 + AppContainer + ACL 描述；后端入口见 `windows.rs:39,51`。
- **模式差异**：只读策略不生成写允许项并拒绝出站网络；工作区写仅放行可写根；全盘放开不做路径限制。`platformSummaries` 只给上层暴露机制名，规则明细按需 `renderPlatformProfile`。

## 7. 网络策略机制要点（network.ts ↔ network-proxy / network-policy-types）

- **三档策略**：`full` 直连全通（`proxied=false`）、`none` 全断、`restricted` 走白名单 + 拒绝清单。真实 `network-policy-types/src/lib.rs:41` 的 `NetworkDomainPermission` 序为 `None < Allow < Deny`（`:38`），即 Deny 优先于 Allow。
- **域名匹配**：精确条目直接相等；`*.example.com` 匹配任意一级子域但不匹配裸域 `example.com`（apex），裸域需写精确条目。语义对照 `domain_matcher.rs:35-39`，逐条判定见 `:60`。
- **决策留痕**：`NetworkProxy.request` 每次都记入 `requests`（seq / host / allowed / reason）。真实代理还做 MITM、凭证注入、AWS SigV4、JWT 等（`network-proxy` 多个模块），教学版只保留策略决策主干。
- **工具层衔接**：shell 的 `curl` 在发起到网络前先调 `proxy.request`；真实链路在 `orchestrator.rs:67` 先 `begin_network_approval`，执行结束再把未决审批转 deferred（`finish_deferred_network_approval`），审批上下文由 `core/src/tools/network_approval.rs` 维护。

## 8. 案例与测试映射

| 案例 | 覆盖模块 | 快照 |
| --- | --- | --- |
| `demos/demo_13_tool_router_parallel.mjs` | tool_router.ts：批量并发、顺序对齐、未知工具/非法参数、超长截断、loop 顺序执行对照 | `outputs/expected/13_tool_router_parallel.json` |
| `demos/demo_14_apply_patch.mjs` | patch.ts：Add/Update/Delete、上下文不匹配、删除缺失、越权拒绝与原子回滚、loop 端到端 | `outputs/expected/14_apply_patch.json` |
| `demos/demo_15_unified_exec.mjs` | shell.ts：ls/cat/重定向/超时 124/截断/会话 cwd 共享、loop + createShellHandler | `outputs/expected/15_unified_exec.json` |
| `demos/demo_16_execpolicy.mjs` | execpolicy.ts：规则解析、最长前缀、复合最严、默认 prompt、坏策略行号报错 | `outputs/expected/16_execpolicy.json` |
| `demos/demo_17_sandbox.mjs` | sandbox.ts：三档策略、写矩阵、`..` 逃逸折叠、三平台规则、越权写入被拒 | `outputs/expected/17_sandbox.json` |
| `demos/demo_18_network_policy.mjs` | network.ts：域名匹配、full/none/restricted、拒绝优先、requests 留痕、curl 准入 | `outputs/expected/18_network_policy.json` |

测试：`tests/exec-sandbox.test.mjs`（10 条断言）覆盖补丁解析与错误、原子性与 check 拒绝、最长前缀/复合最严/默认 prompt、三档沙箱写判定与逃逸、三平台规则差异、域名匹配与代理留痕、shell 超时/截断/重定向/会话、未知工具与非法参数、批量顺序保持、四个内置工具注册与快照。
