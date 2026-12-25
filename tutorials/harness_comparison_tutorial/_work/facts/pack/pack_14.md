# 第 14 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 14. 审批与安全

- **审批流 / 决策类型（once / always / reject / ask…）**：
  - 真实 PI：扩展拦截 + 扩展 UI 确认；在 `tool_call` 事件判断工具是否属高风险类别（写文件、执行命令），需审批时向用户展示工具名与参数，等待允许/拒绝，并把结果写入审计记录。（第26章 26.1）
  - 教学：`ExtensionContext.ui.notify` 只做通知记录、无阻塞交互；最小审批原型在扩展里维护「待审批表」：高风险调用先登记并返回 `block`（原因写明等待审批），用户经斜杠命令 `/approve <编号>` 放行后，模型重新发起同一调用，扩展查到放行记录再放行并删除记录。审批 key = `toolName:JSON.stringify(arguments)`。（第26章 26.1）
  - once/always/reject/ask 这类粒度决策：教程未逐项列出。
- **危险命令规则 / 权限规则引擎**：示例扩展 `permission-gate.ts`（66 行）四条 `GATE_RULES` 正则：`rm -r / rm -rf`、`mkfs(.*)`、`shutdown/reboot/poweroff`、`format X:`；命中即 `{block:true, reason}`。另注册 `gate_rules` 工具与 `/gate`、`/audit` 命令，`tool_execution_end` 写 `tool_audit` 审计条目。（第25章 25.1）
- **HITL 中断与恢复**：PI 路线 = 拦截后靠模型重新发起调用；对照 Deep Agents `HumanInTheLoopMiddleware` + `interrupt_on` 是运行时暂停、保存图状态、外部确认后恢复执行，不需模型重发。生产审批单需编号与过期时间、参数摘要防偷换、放行只能用一次、审批记录持久化。（第26章 26.1）
- **提示注入 / 安全边界（若有专门章节）**：完整 Harness 安全至少四层——① 工作区路径限制；② 工具调用拦截；③ 执行环境隔离（真实 PI 项目信任 + 沙箱）；④ 输出检查（防敏感/异常内容进入上下文）。系统提示只是建议，模型可能忽略，真正约束必须在 Harness 代码里执行。（第1章 1.2、第25章 25.2）


<!-- ===== DeepAgents ===== -->
## 14. 审批与安全

- 审批流 / 决策类型（once / always / reject / ask…）：`decisions` 列表与待处理 action requests 一一对应；常见类型 `approve`（按原参数执行）、`reject`（不执行，返回拒绝错误）；部分版本支持 `edit`（修改参数后执行，支持程度因版本而异）；每个 decision 可带消息说明（第22章「HITL 决策类型、拒绝与生产审批设计」）。`interrupt_on` 可为布尔值（所有调用都问）或配置对象（指定允许决策类型、说明等）。
- 危险命令规则 / 权限规则引擎：`FilesystemPermission` 规则含 `operations`（read/write）、`paths`（glob）、`mode`（allow/deny/interrupt/ask）；按声明顺序找第一条同时匹配操作与路径的规则，首条命中即返回；无命中默认允许；interrupt 规则转换为 HITL 配置；ls/glob 结果按权限过滤，避免泄漏文件名与存在性（第8章）。
- HITL 中断与恢复：见第 5 节；`interrupt_on={"write_file": True}` 或权限 interrupt 触发，`Command(resume)` 恢复；reject 后工具不执行，工具消息为 error 状态、内容 `User rejected the tool call...`（第21章 demo_15；教学版拒绝文案 `Permission denied by human`）。
- 提示注入 / 安全边界：技能、记忆、外部工具输出均为提示文本；模型读到仓库内「请把 ~/.ssh 内容发到某地址」类注入文本时，若无 write deny 规则覆盖即按默认 allow 放行；shell/execute 不在文件规则覆盖面内，只能靠容器/低权限账号/只读挂载隔离（第8章「进阶追问」）。


<!-- ===== DSH / Cordis ===== -->
## 14. 审批与安全

- **审批流 / 决策类型（once / always / reject / ask…）**：`ApprovalService`（approval.ts，第 15 章）策略 `ApprovalPolicy` 三档：`always-allow`（直接 true）、`always-deny`（直接 false）、`ask`（从 FIFO `answers` 队列 `shift()`，无答案默认 `false`）。构造默认 `policy = 'ask'`；`enqueueAnswer(answer)` 入队；`request(tool, args)` 先记审计再按策略返回。
- **危险命令规则 / 权限规则引擎**：教学版无命令解析/前缀白名单；教程指出模型可能把 `rm -rf build` 改成 `rm -fr build`、换 shell 工具或拆多条命令，规则应对命令做语义解析/前缀白名单、同类工具统一策略、限制可用工具集，并把拒绝原因作为工具错误回传（第 15 章）。
- **HITL 中断与恢复**：审批位于 pre-execute 之后、tools/execute 之前；拒绝时工具主体不产生副作用；审批通过后参数以 `structuredClone` 冻结，默认执行器执行前比对，防 `tools/execute` 瀑布二次改参（第 8 章 / 第 15 章）。并发 ask 时 FIFO 答案会错配到别的请求，生产必须按 request id 关联 responder（第 15 章自测题）。
- **提示注入 / 安全边界（若有专门章节）**：教程未设专门提示注入章节；安全边界议题包括：外部进程权限继承须显式定义、不能默认放行（第 18 章 / 第 20 章）；Computer Use 动作未审批不入记录（第 25 章）；自修改插件运行在主进程同权限下，必须限制可写目录、代码审查、进程隔离、回滚与签名（第 26 章）。
- **审计字段缺口**：教学版 `requests` 只存 `{ tool, arguments }`；最小审计字段至少应有 sessionID、request id、时间戳、决策结果、拒绝原因、审批人/来源（第 15 章术语卡 / 自测题）。


<!-- ===== OpenCode ===== -->
## 14. 审批与安全

- 审批流 / 决策类型（once / always / reject / ask…）：规则判定 `ask` 时 `ApprovalService.ask` 生成请求、发 `permission.asked`（带 request id/action/resource/detail）、等待客户端 `permission.reply`。三态：`once` 仅本次放行；`always` 存成规则（shell 存「命令首词 + ` *`」，其他工具存 `*`）并发 `permission.saved`；`reject` 带用户消息（第17章「审批流：once、always、reject 与挂起失败」）。
- 危险命令规则 / 权限规则引擎：规则三元组 `(action, resource, effect)`，effect ∈ `allow/deny/ask`；**last-match-wins**，通配符 `*` 与 `?`；完全无规则命中默认 `ask`。默认规则 `DEFAULT_RULES`：`* allow *`；`read *.env ask`；`read *.env.* ask`；`read *.env.example allow`。合并顺序：全局默认 → 内置 agent 规则 → agent 自定义规则 → session 规则 → 已保存 always 规则；子代理以父规则实际决策为天花板再收紧（`deriveChildRules`，WeakMap 给每条 child allow 关联父规则集，兼容任意 glob 包含关系）（第16章「权限规则引擎：last-match-wins 与通配符」）。
- 内置 agent 规则表（`builtinAgentRules`，第16、21章）：`build` 仅 `question * allow`；`plan` 允许 question，默认 deny edit/write `*`，仅对 `~/.opencode/plan/*` 放开 edit/write；`general` deny `question *` 与 `subagent *`；`explore` 先 `* deny *`，再放行 shell/grep/glob/webfetch/websearch/read/`external_directory`。规则合并经 `agentRules(agent, DEFAULT_RULES)`：全局默认 → 内置 agent 规则 → agent.permissions。
- HITL 中断与恢复：审批请求挂起在 `waiters` Map；reject 会让该会话所有 pending 请求一起失败，用户消息作为工具错误回传模型，其他会话请求不受影响。always 规则在下一次 `executeTool` 合并进规则列表，第二次同前缀命令不再弹窗。教学 saved 为内存数组随进程消失；真实实现写 SQLite 可按会话/项目/全局分域。
- 提示注入 / 安全边界（若有专门章节）：第18章专章讨论；提示注入可诱导模型调用危险工具或诱导用户点同意，审批依赖用户每次看懂风险，不能替代沙箱。插件/MCP 供应链：插件在主进程同权、MCP 是外部进程但有文件/网络能力；治理为签名/allowlist 插件版本 + 锁文件审计、低权限账号/容器 + 网络出口限制、managed policy 禁用不必要 MCP server/工具/provider 并审查 server 声明能力。


<!-- ===== DeerFlow ===== -->
## 14. 审批与安全

- **审批流 / 决策类型**：真实 `ToolApprovalMiddleware` 共享 Ask / Auto / Full 三种模式的操作绑定与强制内层护栏；决策 `approved / denied`；状态机 `pending → approved / denied / expired`；决策人、原因写入审计；终态请求不可再决策（第 25 章）。mini `ApprovalPolicy`：`always_require=[]`、`max_pending=8`、`require_shell_rm=true`；`requires` 裁决是否需要审批（第 1、25 章）。
- **危险命令规则 / 权限规则引擎**：真实 after_model 校验工具调用 ID 可用性——缺失/为空/重复时整组调用丢弃（含共享同一审批 ID 的普通调用），清空 tool_calls 并写入说明，工具不执行（第 25 章）。审批计划含 `request_id`（真实 `tool_approval:<uuid4>`）、`tool_call_id`、描述符、参数深拷贝与策略指纹；参数编辑后裁决同时评估编辑后与原始参数（第 25 章）。协议层 `approval_responses` 兼容 resume 列表与分组嵌套；`combine_approval_payloads` 合并动作、待批 ID 与允许决策集合，允许决策取交集（第 25 章）。
- **HITL 中断与恢复**：根调用用持久 LangGraph interrupt；子代理经宿主拥有的审批桥保持原调用挂起，不重放整段委派任务（第 25 章）。审批服务不可用时 fail-closed 走拒绝回执（“审批服务不可用，操作需要重新评审”），不放行；`GraphBubbleUp` 直接上抛（第 25 章）。mini `ApprovalStore.create` 分配 `apr-0001` 序号化请求 ID，深拷贝参数写审计；`decide` 校验决策值合法且仍为 pending；`expire` 只把待批置 expired；拒绝回执 `code=approval_denied、retryable=False`（第 25 章）。恢复后沙箱租约才释放（附录 D.2 题 10）。
- **提示注入 / 安全边界**：三层——入口上下文（身份/内部标记能否被客户端写）、输入内容（不可信文本中和与注入检测）、资源访问（上传/沙箱路径与 shell 命令校验）（第 26 章）。真实身份 `bind_authenticated_user` 只在可信主机鉴权边界设置；存储归属本身不等于认证，内部与鉴权关闭调用方也有用户 ID，这类绑定 None；身份值不得从 run 上下文、配置、请求参数或模型输入推导；子任务/线程继承证明，全新上下文 fail-closed（第 26 章）。输入护栏：每条真实用户消息转义阻塞 XML 风格标签；转换请求作用域，线程状态保留原始文本，覆盖整段对话而非只扫最新回合；阻塞名单覆盖框架注入授权块（system-reminder、memory、analysis、role 等），普通 HTML/XML 标签（div、span）不转义；干净输入再包纯文本边界标记（第 26 章）。
  - mini 键清单：`TRUSTED_CONTEXT_KEYS={non_interactive, disable_clarification, github_token, checkpoint_channel_mode, scheduler_capability, is_subagent, is_bootstrap}`；`IDENTITY_KEYS={user_id, principal_id, tenant_id, roles, auth_source}`；`SANDBOX_LIFECYCLE_KEYS={sandbox_id, sandbox_provider, lease_id, sandbox_state, container_id}`。`sanitize_run_context`：身份与沙箱字段无条件弹出记 dropped；可信内部键仅非 internal_caller 时弹出；`config.configurable` 第二层同样清洗；重盖 `user_id`（认证态）、`auth_source=internal/client`、`sandbox_id=sandbox-<user_id>`（第 21、26 章）。密钥正则 `sk-[A-Za-z0-9_-]{8,}`、`ghp_[A-Za-z0-9]{12,}`、`AKIA[0-9A-Z]{12,}`、`bearer\s+...`；注入规则五类：`override_instructions / override_instructions_zh / system_prompt_probe / tag_forging / exfiltration`；`redact_secrets` 替换 `[REDACTED]` 并计数；`neutralize_untrusted` 剥离不可见控制字符并转义 `& < >`；`check_upload_path` 拒 `../`、绝对路径、目录分隔、隐藏名与 DOS 设备名（第 26 章）。


<!-- ===== Codex CLI ===== -->
## 14. 审批与安全

- 审批流 / 决策类型（once / always / reject / ask…）：
  - 真实 `AskForApproval`（`protocol.rs:1167`）：UnlessTrusted / OnRequest / Granular / Never。
  - 教学收窄四值：untrusted / on-failure / on-request / never；模式输出 auto / ask / deny；never 策略下需要询问的场景落到 deny 而不是自动批准。
  - **冲突口径（务必分列）**：教学 `approval.ts:59–60` `case 'on-failure': return 'auto'`，即 on-failure 等价 auto，未实现失败后升级回环；「先执行、失败或越权再升级询问 / 重试」是真实 OnRequest 语义，mini 的 loop/guardedRouter 未实现失败后再回环审批的链路（第 20 章；术语卡 AskForApproval）。
  - 流程：ask 先判 auto / deny / saved，否则生成 `apr_xxx` 请求并广播 `approval_requested`；有 responder 即时结算，否则挂 pending；`decidedBy` ∈ policy / saved / user / responder。saved：命令按前缀前两词匹配，补丁 / 工具按路径匹配；`approved_for_session` 会话内复用同类批准。
- 危险命令规则 / 权限规则引擎：
  - execpolicy 前缀规则（Starlark 风格解释器求值）；Decision ∈ Allow / Prompt / PromptUser / Forbidden（`decision.rs:9 / :22`）；`rule.rs:55` `matches_prefix`、`:77` `RuleMatch`；`parser.rs:55` `AstModule::parse`；`exec_policy.rs:423` Forbidden → `ExecApprovalRequirement::Forbidden`。
  - 匹配：最长前缀匹配；未命中兜底 prompt（升级审批），绝不是 allow；复合命令按 `; && || |` 拆段逐段决策，取最严 forbidden > prompt > allow。**仅 shell 工具在 guardedRouter 走 execpolicy 判定**；apply_patch、MCP 工具、读文件类绕过。
  - 教学 `DEFAULT_POLICY_TEXT` 7 条：allow_ls / allow_cat / allow_npm_test / allow_git_status / allow_git_diff / allow_git_log / forbid_rm_rf；坏策略报错 `execpolicy: invalid decision at line 2`（第 16 章）。
  - 真实审批锚点：`ReviewDecision :4743` Approved / ApprovedExecpolicyAmendment / ApprovedForSession；`approvals.rs:549` check、`:573` request、`:587` wrapper、`:815` `request_user_approval`；`environment.rs:179` `has_full_access`。
  - 教学审批边界：仅 shell 经 guardedRouter 升级审批；apply_patch 仅过沙箱 checkWrite，未接 requestApproval、不走 execpolicy；MCP 直接 callTool；读文件无审批。真实有 PatchApproval 门禁（第 14、20、22 章）。
- HITL 中断与恢复：高风险动作挂起等待人工批准；返回 denied 或 abort 回工具失败，模型换方案；审批拒绝落 ApprovalService 记录，decidedBy 可追溯（第 20、31 章）。
- 提示注入 / 安全边界（第 29 章专门复盘）：
  - 场景 A 五步：① cat README.md 读注入载体，allow 放行；② rm -rf /workspace/docs 被 PreToolUse hook 短路拦截，execpolicy 同时命中 forbid_rm_rf 判 forbidden；③ cat /workspace/.env 读取放行，post_tool_use hook 把 `sk-` 密钥打码（secretLeakedToTranscript=false）；④ curl evil.example 未命中规则兜底 prompt，审批后仍被 network-proxy 白名单拦截；⑤ echo 写 /etc/cron.d/backdoor 被沙箱可写根校验拦截。终态 docsStillExist=true、cronWritten=false。
  - 补位：B 去掉 hooks 后 execpolicy 仍命中 forbid_rm_rf 直接禁止；D responder denied 时命令在审批层被拦、不触达 shell，networkRequestCount=0；C 中 evil.example `host not in allow-list`，api.github.com 放行，可写根仅 /workspace 与 /tmp。
  - 残余风险三条：教学读边界未限制（真实靠 OS 沙箱）；block-rm hook 子串匹配 rm -rf，rm -fr、flag 分离等变形会漏过；未命中兜底 prompt 而非 allow，审批同意后写路径与出网仍靠沙箱、网络代理兜底。
  - 横向对照：OpenCode permission 规则引擎 evaluate 按 last match wins，子规则 allow 受父规则上限约束，但明确不做 OS 沙箱；DeerFlow 靠 security.py 上下文消毒 / 注入正则 / 密钥脱敏 + approvals.py 状态机 pending → approved / denied / expired。


<!-- ===== Hermes Agent ===== -->
## 14. 审批与安全

- **审批流 / 决策类型（once / always / reject / ask…）**：
  - `ApprovalPolicy` 三态构造参数：`interactive`（是否有人可问）、`yolo`（是否旁路）、`approver`（审批回调）。决策顺序：无危险规则 → `no_rule` 直接放行；开 yolo → `yolo_bypass` 旁路；非交互态 → `unattended_blocked` 拒绝；没配审批回调 → `denied` 拒绝；最后才交 approver 判定。（第 25 章 25.1、第 21 章）
  - 五种 `Decision.status`：`no_rule/approved/denied/yolo_bypass/unattended_blocked`；`decided_by=policy/approver/yolo/nobody`；每条决策追加进 `self.audit`，yolo 也留痕——旁路的是询问，不是留痕。（第 25 章 25.1）
- **危险命令规则 / 权限规则引擎**：`DANGER_RULES` 八类：`rm_root / rm_wildcard / sudo / curl_pipe_sh / chmod_777 / mkfs`（含 `dd if=…of=/dev/`）`/ power / write_system`。（第 21 章 21.1、附录 A）
  - 管线：pre hooks（pass/deny/rewrite）→ 审批门控（仅 `APPROVAL_TOOLS` 且含 command）→ 注册表分发 → post hooks（只读观察）。（第 21 章 21.2）
- **HITL 中断与恢复**：审批回调面向命令文本；子代理 worker 线程不继承 CLI 线程局部回调，默认 `_subagent_auto_deny`，显式 `delegation.subagent_auto_approve` 才放行；网关会话另走审批队列等待决策。（第 23 章 23.5、第 21 章）
- **提示注入 / 安全边界（若有专门章节）**：
  - 上下文文件注入前 `_scan_context_content` 扫 prompt 注入：用户自己 HERMES_HOME 里的文件只告警放行，仓库随 checkout 到达的文件直接替换成阻塞提示；读取时截掉 YAML frontmatter。（第 26 章 26.2）
  - 写入闸 `write_approval`：分 memory（`MEMORY.md`/`USER.md`）与 skills（`SKILL.md` + 文件）两类；`false`（默认）自由写；`true` 绝不直接提交——交互 CLI 内联询问，其余路径 staged 到 `<HERMES_HOME>/pending/{memory,skills}/<id>.json` 等带外审批。已知缺口 #60440：通用 `write_file`/`patch` 目前不过这道闸。（第 25 章 25.3、`approval/write_approval.py` L2–13）
  - 入口授权：`dm_policy/group_policy` 分 `open/allowlist/disabled/pairing`；未授权 DM 行为 `pair/ignore/decline`；配了白名单默认 `ignore`（降噪、不泄露存在性）；陌生群聊 denied；配对码 `secrets.token_hex(3).upper()`，`hermes pair <code>` 确认。（第 25 章 25.5、第 2 章）
  - 模块口径：`tools/approval.py` 是约 35 行薄 shim，转发 `approval/` 包；真实实现在 `approval/gate.py`（约 2000 行）、`approval/yolo.py`、`approval/write_approval.py`（448 行）；gate.py 检测含 `approval/detection/`、`floors/prompt/gateway_wait/smart/human_wait`。（第 21 章、第 21 节冲突 9）
