# DeerFlow 工程化教程 · Round 1 复核意见（面试官/审稿人）

> 复核人：资深 Agent 平台面试官兼教材审稿人（P0/P1 清零负责人）
> 复核日期：2026-12-25（本机 Windows + PowerShell 7.6.4 + Python 3.13.16）
> 复核对象：`debate\deerflow\round1_answers.md`（候选者答辩，Q1–Q15 + P0/P1/P2 逐条回应）与当前磁盘工程修复状态。
> 复核方式：实际读文件、跑只读命令、对照 `_refs\deer-flow\backend` 真实源码与兄弟工程 venv 内 deepagents 0.7.37 安装包逐条核验；未采信任何摘要。本轮未修改工程代码、正文、快照、测试与答辩文件。

## 本轮实测基线（命令输出留痕）

| 命令 | 实测结果 |
|---|---|
| `python -m unittest discover -s tests -p "test_*.py"` | `Ran 123 tests in 0.038s` / `OK`（0 失败 / 0 错误 / 0 跳过） |
| `python demos\run_all.py --check` | `32/32 demos passed in 12.16s` |
| `python scripts\check_includes.py` | `[OK] 8 个内容文件，222 个 include 全部可解析` |
| `python scripts\acceptance.py` | `demos=32, snapshots=32, test_files=13, methods=123, assertions=452, failures=[]`；`docx_kb=432.8, docx_h1=8, docx_h2=40, docx_tables=74, docx_paragraphs=1755, docx_chapters=31` |
| AST 统计 `tests/test_*.py` `assert*()` | 实测 **452** 条（与 acceptance.py `assertions=452` 一致） |
| 快照目录 | 33 个 JSON = 32 份 demo 快照 + `INDEX.json`（schema `deerflow-snapshot-index/v1`，count 32） |

---

## A. 候选者 Q1–Q15 逐题评分

评分口径：通过 = 结论成立、机制证据可回溯到快照字段或源码行、失败路径/取舍讲清，未发现补造的类名/字段/行号；通过（带保留）= 主体成立，但真实源码层细节被候选者显式标注"未核验"，需 Round 2 补读；不通过 = 结论错误、证据与快照/源码不符、或存在补造。

| 题号 | 评分 | 理由与核验证据 |
|---|---|---|
| Q1 架构单向依赖 | **通过** | 结论与快照一致：`snapshots/demo_01_architecture_boundary.json` `boundary_ok=true`、`config_errors=["gateway.host 默认必须是回环地址…"]`；五条有向边方向描述与教程口径一致。真实源码锚点 `backend/app/gateway/app.py`、`agents/__init__.py` 出口属工程既有映射，本轮复核未发现反向边断言被说成真实源码 import 扫描。 |
| Q2 ThreadState 分类与归约 | **通过** | 快照 `demo_02` 15 字段、`message_roles=[system,human,ai,tool,ai]` 与回答一致；通道三分（消息追加/累积合并/单值覆盖）分类正确；`goal` 与 `todos` 两条独立通道的辨析成立。 |
| Q3 检查点恢复 / interrupt / fork | **通过** | `demo_04` history 4 条、`forked_checkpoint cp-000008 / parent_id cp-000002` 与回答一致；"中断节点 `next` 仍指当前节点、恢复重跑当前节点、fork 不改原链"的语义正确。候选者对 `checkpoint_mode.py` 细节显式标"未逐行核验"，未补造。 |
| Q4 中间件链顺序 | **通过** | `demo_05` `first_iteration_middlewares` 实测顺序：ThreadData → Uploads → Sandbox → Summarization → Title → TodoList → ViewImage → Clarification → TokenUsage → Memory → SkillActivation → ToolOutputBudget，与回答逐条对齐；顺序敏感的反例（Clarification/Memory/Uploads 位置）成立。真实源码 `agents/lead_agent/agent.py` L486 `def build_middlewares(` 已在 `_refs` 定位核验。 |
| Q5 模型工厂与 fallback | **通过** | 真实源码锚点本轮逐条核验：`models/factory.py` L621 `def create_chat_model`；`models/fallbacks.py` L51 `class ModelFallback`、L149 `def resolve_model_fallbacks`。`retryable=false` 不沿链降级、校验期失败在装配期暴露的裁决规则正确；授权范围细节候选者已标"未逐行核验"。 |
| Q6 上下文压缩 | **通过** | `demo_08` 326→285、dropped 4 / kept 3、`truncated_info` 300/189/140 与回答一致；"压缩作用在模型视图、持久化历史不删、system 角色占位摘要"的机制正确。摘要占位字段名候选者已标未逐行核验，未补造。 |
| Q7 工具注册 / deferred / 签名哈希 | **通过** | 真实源码 `tools/tools.py` L163 `def get_available_tools(` 已核验；builtin/configured/mcp 三来源合并、同名冲突默认报错、deferred 仅经检索暴露、签名哈希判稳的结论正确。 |
| Q8 工具执行语义 / 幂等回执 / 审批拒绝缓存 | **通过** | 参数校验失败 `invalid_arguments` 不执行 handler、普通异常包装执行错误、幂等回执同 call_id 只执行一次、审批拒绝入回执缓存防绕过，机制与失败路径讲清；`subagents.py` L202–L209 越权码 `tool_not_allowed` 与本轮读码一致。 |
| Q9 沙箱租约 / 虚拟路径 / shell 边界 | **通过** | `demo_13` lease-0001 refcount 1→2、lease-0002 refcount 1、容量 2/2、路径穿越/只读根报错；`demo_14` exit 127、白名单 11 命令、`;` 元字符拦截与回答一致。真实源码文件已定位、行号候选者标未逐行核验，未补造。 |
| Q10 Skills 渐进披露 | **通过** | `demo_15` catalog 54 / full 132 / saved 78、activation `research-brief v1.2.0`、`allowed_tools=[web_search,read_file,write_file]` 一致；目录→view→activate 三段式与按需加载压 token/注意力/注入面的取舍成立。 |
| Q11 MCP 握手与会话池 | **通过** | 关键辨析正确且未混淆 mini 与真实层：真实源码 `mcp/session_pool.py` L106 `class StaleMCPBindingError`、L213 `class MCPSessionPool`、L556 `async def get_session(` 均已核验；四元组键 `(server_name, scope_key, owning_loop, ownership_domain)` 属真实源码口径，mini 池只按 `server_name` 成键——回答明确写出两者不可混。`demo_16` `-32600`/`-32602`、c2s 9 / s2c 8；`demo_17` 超时 2.0s vs 0.5s、`retryable=true` 一致。 |
| Q12 子代理预算 / 验收契约 | **通过（带保留）** | mini 侧锚点本轮全部读码核验：`subagents.py` L146–L159 准入先总数后并发、L159 `self.total_started += 1`、L160 `self.active.add`、L243 `self.active.discard`（finally）、L277–L291 契约检查（状态门/非空/长度/必需段落/turns 预算/completed 不带 error），与回答逐行对齐；`demo_19` `budget_exhausted turns=3`、两条 `rejected turns=0`；`demo_20` 六条违规、`max_turns_exhausted` 一致。**保留项**：真实源码 `acceptance_checks.py` 叶子判定用词 `checked/holds/UNVERIFIED` 词表、`status_contract.py` 中 `budget_exhausted` 与 `failed` 映射细则，候选者在 C.2 自曝未逐行读源码并显式标注"未核验"，未补造类名/字段。按评审纪律：显式标注 + 无补造不判不通过，但 Round 2 必须打开真实 `acceptance_checks.py` / `status_contract.py` 逐条对齐并补证据。 |
| Q13 事件存储与 SSE 续传 | **通过（带保留）** | mini 快照主张本轮核验一致：`demo_22` `count=8`；`demo_23` `parsed` 8 帧、`resumed_seqs=[4,5,6,7,8]`、`values_count=3`、`first_frame` 为 `id: 1 / event: run.created`。seq 严格连续、`after_seq` 取大于、`Last-Event-ID` 取大值裁剪、落后缓冲外抛 `StreamGap` 不补零重排的契约正确。**保留项**：真实层 `runtime/stream_bridge/base.py` 游标合并、`runtime/journal.py` 批刷缓冲与 `deerflow_loop_bound` 细节，候选者按教程对照表转述并标未核验，Round 2 需读真实源码补证据。 |
| Q14 HITL 审批 / 安全信任边界 | **通过** | `demo_25` `approval_counts={approved:1, denied:1}`、pending `apr-0001 / tc-mail-1`、denied `approval_denied retryable=false`、两路径 `interrupted→completed`；`demo_26` client dropped 7 / internal dropped 2 / redact 3 一致。fail-closed、`GraphBubbleUp` 向上不吞、身份以服务端认证身份为准、`internal_caller` 不能走 HTTP header 的边界讲清。真实源码 `approvals/middleware.py` L60/L253–L279、`protocol.py` L6、`runtime/user_context.py` L43 属工程既有映射，未发现与本轮读码冲突处。 |
| Q15 对比 DeepAgents 与求职表达 | **通过** | 兄弟工程 venv `deepagents==0.7.37` 本轮独立复核：`_version.py __version__="0.7.37"`（57 个 `.py`）；`graph.py` L12 `from langchain.agents import AgentState, create_agent`、L1024 `return create_agent(`；`TodoListMiddleware` 全包仅命中 `profiles/harness/_openai_codex.py` L19 导入、L77 实例化，不在默认主栈；"MCP" 全包仅 `middleware/skills.py` L180/L194 两处注释，无 MCP 客户端/传输代码。回答"不自研 loop / SDK 核心不含 MCP / 默认主栈无 TodoList"三条事实与安装包一致；九维对比、六维评分是教学判断而非基准排名的红线声明正确。`demo_29` 实测 `checkpoint_id=cp-000007`、`event_types` 34 条、usage input 707 / output 16，与回答一致。 |

### A 部分汇总

- 通过：13 题（Q1–Q11、Q14、Q15）；通过（带保留）：2 题（Q12、Q13）；不通过：0 题。
- 答辩证据纪律：候选者对未逐行核验的真实源码细节均显式标注"未核验"，本轮抽查的 mini 锚点、快照数值、真实源码行号均与磁盘一致，未发现补造类名/字段/行号。
- 候选者答案中唯一的硬性口径瑕疵：**断言总数多处仍写"450 条"，实测 AST 为 452**（见 B-P2-ANS）。该瑕疵存在于答辩文件本身，工程文档已是 452 口径，不构成工程缺陷。

---

## B. 初审问题逐条复核结论

### P0-01 测试数量写成 158，实测 123 —— **已关闭**

- 证据：全工程检索 `word/content/*.md`、`README.md`、`docs/*.md` 中的 `158`，唯一命中为 `03_p3.md` L425 的行号区间 `L149–L158`，与测试数量无关；无"158 测试/158 项"残留。
- 题干点名四处均为 123：`06_p6.md` L479（"123 项 unittest 全部通过"）、L502（"123 项单元测试全绿"）、L626（"123 项 unittest 全部通过"）、L632（"123 项测试"）；`README.md` L132 `123 个`、L134 `Ran 123 tests ... OK`；`07_appendix.md` L43 `Ran 123 tests ... OK`。
- 命令实测：`Ran 123 tests ... OK`。结论：事实错误已清零，无回归。

### P1-01 GoalState 源码定位文件标错 —— **已关闭**

- 证据（正文）：`02_p2.md` L427 当前术语卡为"真实 TypedDict `agents/goal_state.py` L23–L33；构造器 `build_goal_state` 在 `runtime/goal.py` L121–L134"。
- 证据（真实源码对照 `_refs\deer-flow\backend`）：
  - `packages/harness/deerflow/agents/goal_state.py` L23 `class GoalState(TypedDict):`，字段 L24–L33（objective/status/created_at/updated_at/continuation_count/max_continuations/no_progress_count/max_no_progress_continuations/last_evaluation/last_batch_wakeup_run_id），行号区间 L23–L33 吻合。
  - `packages/harness/deerflow/runtime/goal.py` L121 `def build_goal_state(`，函数体 L121–L134（L132 `return GoalState(`、L134 `status="active"`），吻合。
- 结论：术语卡契约与真实源码一致，未把构造器位置误标成状态结构定义位置。

### P1-02 demo_18 越权回执错误码未进快照 —— **已关闭**

- 证据（快照）：`snapshots/demo_18_subagent_delegate.json` `forbidden_case.rejected_tool_results[0]`：`call_id=call-echo-x`、`code=tool_not_allowed`、`ok=false`、`retryable=false`、`tool=echo`、`type=subagent.tool_result`。
- 证据（mini 源码）：`mini_deerflow/subagents.py` L203–L209 `ToolResult.fail({"code":"tool_not_allowed", …, "retryable": False})`；L218–L220 在失败且带 error 时把 `code`/`retryable` 挂到事件字典。
- 证据（测试）：`tests/test_subagents.py` L74 `self.assertEqual(tool_event["code"], "tool_not_allowed")`、L75 `self.assertFalse(tool_event["retryable"])`，两条新断言在位；断言总数 450→452 与本轮 AST 实测一致。
- 证据（正文/ include 范围）：`04_p4.md` L55 include `subagents.py#L170-L230`、L273 include `#L269-L291`、L89 观察点注明失败回执来自 `subagents.py` L202–L221；`check_includes.py` 222 条全可解析。
- 结论：错误码可由快照核对，观察点与源码行号同步。

### P1-03 INDEX.json 缺失与文档口径矛盾 —— **核心已关闭；残留降级为 P2-R2-01**

- 已关闭部分：
  - `Test-Path snapshots\INDEX.json` = True；`update_snapshots.py` 生成清单，schema `deerflow-snapshot-index/v1`，count 32。
  - 测试与验收均排除 INDEX：`tests/test_workspace_snapshots_compare.py` L105 `p.name != "INDEX.json"`；`scripts/acceptance.py` L40 `p.name != "INDEX.json"`；`acceptance.py` 实测 `snapshots=32`（不是 33）。
  - 正文已说明其为生成清单：`07_appendix.md` L42 "32（`INDEX.json` 不计入）"、L148 "`snapshots\INDEX.json` 是 `scripts\update_snapshots.py` 生成的清单…不计入 32 份快照"。
- 残留（降级 P2，非 P1）：
  - `README.md` L43 目录树仍写"32 份 JSON 快照 + INDEX.json"，未标注"由脚本生成、不随源码 zip 交付"。
  - `scripts/build_zip.py` L10 `INCLUDE_DIRS` 含 `snapshots`，L17 `EXCLUDE_PARTS` 仅排除 `__pycache__/.pytest_cache/.mypy_cache`，**未排除 `INDEX.json`**；当前 `zip_exists=false`（尚未打包），下次打包时 INDEX 会被一并打进源码 zip。
- 判定：原 P1 缺陷（文件不存在却被文档声称存在）已消除；剩余为"文档标注 + 打包排除"的一致性收尾，不影响教程正确性、测试与快照回归，列为 P2-R2-01。

### P1-04 DeepAgents 三条"已核实"事实缺核验出处 —— **已关闭**

- 证据（安装包，非 `_refs` 镜像）：`D:\日常办公\harness-tutorial\deepagents_tutorial\.venv\Lib\site-packages\deepagents`，`_version.py __version__="0.7.37"`，57 个 `.py`。
  - 不自研 loop：`graph.py` L12 `from langchain.agents import AgentState, create_agent`；L1024 `return create_agent(`。
  - SDK 核心不含 MCP：全包 `.py` 中 "MCP/mcp" 仅命中 `middleware/skills.py` L180（"generated MCP tool names"）、L194（"Linear MCP connection"）两处注释，无 MCP 客户端/服务器/传输代码。
  - 默认主栈无 TodoListMiddleware：全包检索 `TodoListMiddleware` 仅命中 `profiles/harness/_openai_codex.py` L19（导入）、L77（`middleware=[TodoListMiddleware()]`），不在 `graph.py` 默认主栈。
- 证据（正文溯源）：`06_p6.md` L367 记录复核日期 2026-12-24、证据路径（兄弟工程 venv 安装包，pip 元数据 0.7.37）、三条结论与行号，并注明"该证据是同机兄弟工程安装包，不是 `_refs` 源码镜像"；L378 术语卡同口径。
- 措辞复核：正文表述为"包内 `.py` 没有 MCP 客户端/服务器集成代码，仅 `middleware/skills.py` L180/L194 注释以 MCP 工具名为例"，已把"无 MCP 引用"收紧为"无集成代码、仅注释提及"，口径与安装包实测一致。
- 结论：三条断言可回溯到本机安装包，核验日期与来源已标注；残留建议（`_refs` 补 0.7.37 源码或 release note 链接）属可选项，不阻断本轮。

### P1-05 MCP 未初始化错误码分层不清 —— **已关闭**

- 证据（正文）：
  - `03_p3.md` L537 术语卡：client 守卫 `-32600`（未握手直接调 tools/list 或 tools/call）、server 侧 `-32002`（handle 收到未初始化会话请求）、`-32602` 未知工具、`-32001` 超时。
  - `03_p3.md` L599 观察点：client 守卫抛 `-32600`（demo_16 快照 `protocol_error.code=-32600`）；绕过客户端直达未初始化 server，`handle` 返回 `-32002 Server not initialized`（`mcp.py` L99）。
  - `07_appendix.md` L198（附录 D 第 14 题）同两层区分：mini client 守卫 `-32600`（demo_16 实测）vs 到达未初始化 server `-32002`；未知工具 `-32602`、未知方法 `-32601`。
- 证据（mini 源码锚点）：`mcp.py` L30 `-32001`、L35/L85 `-32600`、L99 `-32002`、L116 `-32602`、L128 `-32601`、L196–197/L201–202 client 守卫；快照 `demo_16` `protocol_error.code=-32600` 与 client 路径一致。
- 结论：client 守卫与 server 未初始化两条路径已分层写明，未再混用。

### P2-01 README 业务模块数 19 vs 20 个 `.py` —— **已关闭**

- 证据：`README.md` L22 "纯 Python 离线教学内核（19 个业务模块 + `__init__.py`，共 20 个 .py）"，与目录树 L23–L41 一致；`mini_deerflow\` 实测 20 个 `.py`（`__init__.py` + 19 业务模块）。

### P2-02 大纲测试数量过时 —— **已关闭**

- 证据：`docs/outline.md` L75 "测试：13 个文件 / 123 用例 / 452 断言"；`README.md` L133 断言 452；`07_appendix.md` L37/L44/L252 均为 452。与 acceptance.py `assertions=452` 一致。

### P2-03 章节规格"高频追问 10 条"与正文 12 条不符 —— **已关闭**

- 证据：`docs/chapter_specs.md` L89 "高频追问 12 条与答法"；正文 `06_p6.md` L588–L622 共 12 问，规格与成稿一致。

### P2-04 WorkspaceFileChange 归属文件/起点行号 —— **已关闭**

- 证据（正文）：`06_p6.md` L154 "真实 `workspace_changes/types.py` L64–L81；构造调用在 `workspace_changes/diff.py` L59–L78"。
- 证据（真实源码）：`types.py` L63 `@dataclass(frozen=True)`、L64 `class WorkspaceFileChange:`、字段体至 L81 `symlink_target_after: str | None = None`；`diff.py` L59 `changes.append(`、L60 `WorkspaceFileChange(`、L78 闭合，构造调用区间 L59–L78 吻合。类体起点 L64（装饰器在 L63）口径正确。

### P2-05 demo_21 事件字段名 `events_types` 不一致 —— **已关闭**

- 证据：`snapshots/demo_21_scheduler_noninteractive.json` L12 字段名 `event_types`；demo 脚本 `demos/demo_21_scheduler_noninteractive.py` 使用 `event_types`；全包检索 `events_types` 无命中。

### B 部分新发现问题

| 编号 | 级别 | 文件:行号 | 证据 | 影响 | 要求 |
|---|---|---|---|---|---|
| P2-ANS | P2（答辩文件口径，非工程缺陷） | `debate/deerflow/round1_answers.md` L5、L143、L145、L146、L207、L209、L256 | 答辩多处写"450 条 `assert*()`/450 断言"；本轮 AST 实测与 acceptance.py 均为 **452**，工程文档已同步 452 | 答辩自述数字与工程现状不符，若进入面试稿会被追问；不影响教程工程 | Round 2 答辩答案把断言口径刷新为 452（13 文件 / 123 方法 / 452 断言），并核对 `run_all`/`check_includes` 数字 |
| P2-R2-01 | P2 | `README.md` L43；`scripts/build_zip.py` L10、L17 | 目录树未标注 INDEX 为生成产物；打包脚本未排除 INDEX | 下次 `build_zip.py` 会把生成清单一并交付；文档/目录/脚本口径不完全一致 | 二选一：① README L43 给 INDEX.json 加注"（`update_snapshots.py` 生成，不随源码 zip 交付）"；② `build_zip.py` 排除规则加入 `INDEX.json`，并在验收脚本注释注明 |

---

## C. 清零判定与 Round 2 待修清单

### C.1 P0 / P1 清零判定

- **P0：0 条，已清零。** 唯一 P0（测试数量 158）已修复，本轮全工程无 158 测试数残留，123 tests OK。
- **P1：5 条全部已关闭**（P1-01/02/04/05 直接关闭；P1-03 核心缺陷关闭，残留降级为 P2-R2-01）。
- 本轮复核未发现新的 P0（事实错误 / 命令不可运行 / 核心要求缺失 / 明显代码 bug）或新的 P1（契约不一致 / 深度不足 / 关键边界未讲 / 测试缺口）。
- 工程可运行性：32/32 demo、123 tests OK、222 include 全可解析、acceptance `failures=[]`、docx 重建成功（432.8 KB / 8 H1 / 40 H2 / 74 表 / 1755 段 / 31 章）。

### C.2 Round 2 必须修 / 必须补的事项

**P2-R2-01（工程一致性收尾，建议 Round 2 前修）**
- 文件:行号：`README.md` L43；`scripts/build_zip.py` L10、L17。
- 要求：README 目录树标注 `INDEX.json` 为脚本生成、不随源码 zip 交付；打包脚本排除 `INDEX.json`（或在验收/打包注释中明确 INDEX 为允许入库的生成产物）。修完重跑 `python scripts\acceptance.py` 确认 `failures=[]`、`snapshots=32`。

**P2-R2-02（答辩口径刷新，候选者侧）**
- 文件:行号：`round1_answers.md` L5、L143、L145、L146、L207、L209、L256。
- 要求：断言总数 450 → 452；同步核对 13 文件 / 123 方法 / 32 demo / 32 快照 / 222 include。

**P2-R2-03（候选者知识补读，深度项，进 Round 2 答辩）**
- Q12：打开真实源码 `acceptance_checks.py` 与 `status_contract.py`，补叶子判定用词（`checked`/`holds`/UNVERIFIED 词表）与 `budget_exhausted`/`failed` 状态映射细则，给出文件:行号证据；不得再以"按教程对照表转述"作答。
- Q13：打开真实源码 `runtime/stream_bridge/base.py`（游标合并：`after_seq` 与 `Last-Event-ID` 取大值、`limit` 裁剪）与 `runtime/journal.py`（批刷缓冲、`deerflow_loop_bound` 标记），逐条对齐 mini 与真实层差异并给行号。
- 说明：两项属候选者真实源码层深度缺口，教程正文未声称对应细节；本轮未发现教程侧的 P1 深度缺陷。

### C.3 是否接受答辩进入下一轮

**接受进入 Round 2。** 理由：工程 P0/P1 已清零，命令全绿；15 题答辩中 13 题通过、2 题带保留通过，证据可回溯、无补造；Q12/Q13 的"未核验"均已显式标注且未编造，按评审纪律不阻断，仅要求 Round 2 补真实源码证据。Round 2 重点复核 P2-R2-01 收尾与 P2-R2-03 两处源码补读。

---

## D. Round 1 综合判定

1. **教程工程状态：通过。** 架构、状态/检查点、中间件、模型 fallback、上下文、工具、沙箱、技能、MCP、子代理、事件流、审批与安全边界、对比求职各板块均可运行；快照数值、测试断言、include 指令、docx 结构与验收脚本口径一致。
2. **初审问题清零：P0=0、P1=0（P1-03 残留降级 P2）。** 未发现把 mini 行为说成真实源码行为、或反之的新混淆；DeepAgents 事实已在兄弟工程 0.7.37 安装包复核并标注来源与日期。
3. **候选者答辩：通过，准予 Round 2。** 证据纪律良好（未核验处主动标注、未补造）；主要不足是两处真实源码层细节未读（Q12 验收契约词表/状态映射、Q13 流桥游标/日志批刷），以及答辩断言总数 450 未刷新为 452。
4. **Round 2 准入条件：** 完成 P2-R2-01 工程收尾；候选者按 P2-R2-02 刷新口径、按 P2-R2-03 补真实源码行号证据；复核时重点再查 mini 与真实层表述是否仍有混称。
