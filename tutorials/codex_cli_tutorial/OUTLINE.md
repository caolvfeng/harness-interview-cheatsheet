# Codex CLI 工程化教程 · 构建规格（OUTLINE）

> 本文件是教程的单一事实来源（single source of truth）。所有代码、案例、测试、讲义章节与评审都以本文件为准。

## 0. 基线与定位

- 真实源码基线：`openai/codex` 仓库（本地 clone 于 `D:\日常办公\harness-tutorial\_refs\codex`），锁定 commit `6d81c1ff938eb52a6984cbe0e7f5de7938a2c6c2`（2026-12-24 15:18:55 +0000，`Omit extension metrics when the session has no active exporter (#70565)`）。讲义与 README 中凡引用真实源码，必须写出 `codex-rs/...` 相对路径与行号，并可回溯到该 commit。
- 教学内核：`mini_codex/`，TypeScript，Node 22（v22.23.2）原生类型剥离直接运行，**零第三方依赖**，不执行 `npm install`。只使用可擦除语法（`erasableSyntaxOnly`）：禁止 `enum`、`namespace`、参数属性、`abstract class`；类型导入一律 `import type`；相对导入必须带 `.ts`/`.mjs` 扩展名。
- 真实 Rust 源码只做精读对照：教程不在本地编译 codex-rs，只读源码、引行号、讲机制。
- 定位：面向 Agent 算法工程师 / Agent 产品经理求职的机制级、项目驱动、可验收学习材料。读者默认是「理工科本科 + 会一门语言」的转行者，不从零教编程，但每个新术语第一次出现必须先用一句话讲清。
- 交付：35 节（第零篇 4 节 + 六篇 31 章）+ 附录 A–E；32 个可离线运行的案例（prelude 2 + demo_01..30）；12+ 个测试文件 / 90+ 条断言；32 份快照；Word 讲义；源码 zip；README。

## 1. 目录结构

```
codex_cli_tutorial/
├── mini_codex/                 # 教学内核（TypeScript，零依赖）
├── demos/                      # 32 个案例：prelude_*.mjs + demo_01..30_*.mjs + run_all.mjs
├── scripts/                    # fake_mcp_server.mjs、snapshot_one.mjs
├── tests/                      # node --test 测试（*.test.mjs）
├── outputs/expected/           # 32 份快照（JSON，2 空格缩进 + 末尾换行）
├── outputs/spill/              # demo 输出的落盘样例（可选）
├── word/
│   ├── build_word.py           # Word 构建脚本（python-docx）
│   └── chapters/*.json         # 35 节五段式章节数据（Prelude 4 + ch01..ch31）
├── package.json / tsconfig.json / README.md / requirements_docx.txt
├── Codex_CLI_工程化教程_基于真实codex与mini_codex源码.docx
└── Codex_CLI教程_源码.zip
```

## 2. Harness 组成 → 真实 crate → mini 模块 → 章节 → 案例

| 章 | 篇 | 主题 | 真实源码锚点（crate / 文件） | mini 模块（主） | 案例 |
| --- | --- | --- | --- | --- | --- |
| 0.1 | 第零篇 | 运行环境、工程结构、学习方法、基线 commit | 仓库根 `codex-rs/Cargo.toml`、`README.md` | `package.json` / `tsconfig.json` | — |
| 0.2 | 第零篇 | TypeScript 最小语法与「结构体/接口」直觉 | `protocol/src/items.rs`（`#[serde(tag="type")]`） | `util.ts` | `prelude_ts_types.mjs` |
| 0.3 | 第零篇 | JSONL、事件流与 id 命名直觉 | `rollout/src/recorder.rs`（JSONL 追加） | `protocol.ts` | `prelude_jsonl_events.mjs` |
| 0.4 | 第零篇 | Codex 仓库地图与 Harness 组成总图 | `codex-rs/`（core/protocol/tools/exec/tui/app-server/...） | `index.ts`、`runtime.ts` | — |
| 1 | 一篇 | Op/Event 协议：提交队列与事件流 | `protocol/src/protocol.rs`（`Op`、`EventMsg`） | `protocol.ts` | `demo_01_protocol_queue.mjs` |
| 2 | 一篇 | Thread / Turn / Item 数据模型 | `protocol/src/items.rs`（`TurnItem`）、`core/src/state/*` | `thread.ts` | `demo_02_thread_turn_item.mjs` |
| 3 | 一篇 | Agent Loop：一轮 turn 的完整生命周期 | `core/src/tasks/regular.rs`、`core/src/session/turn.rs`、`core/src/tasks/mod.rs` | `loop.ts` | `demo_03_agent_loop.mjs` |
| 4 | 一篇 | ThreadManager：多线程、提交与并发 | `core/src/thread_manager.rs`、`core/src/thread_manager/*` | `thread_manager.ts` | `demo_04_thread_manager.mjs` |
| 5 | 一篇 | Rollout：JSONL 会话记录、恢复与 fork | `rollout/src/recorder.rs`、`core/src/rollout/*` | `rollout.ts` | `demo_05_rollout_resume.mjs` |
| 6 | 一篇 | 模型客户端：Responses 流式事件与 Provider | `core/src/client.rs`、`codex-api`、`model-provider*` | `model.ts` | `demo_06_model_stream.mjs` |
| 7 | 二篇 | 系统指令装配：base/developer/用户指令与模型消息 | `core/src/context/*`、`prompts/src/model_messages.rs` | `context.ts` | `demo_07_instructions.mjs` |
| 8 | 二篇 | AGENTS.md 与项目指令发现 | `core/src/agents_md.rs`、`core/src/agents_md_tests.rs` | `agents_md.ts` | `demo_08_agents_md.mjs` |
| 9 | 二篇 | 环境上下文：cwd、shell、审批策略与沙箱摘要 | `core/src/context/environment_context.rs`、`core/src/environment_selection.rs` | `environment.ts` | `demo_09_environment_context.mjs` |
| 10 | 二篇 | Token 预算与 auto-compaction 窗口 | `core/src/state/auto_compact_window.rs`、`core/src/session/context_window.rs` | `tokens.ts` | `demo_10_token_budget.mjs` |
| 11 | 二篇 | Compaction：摘要、替换历史与二次压缩 | `core/src/compact.rs`、`core/src/session/async_compaction.rs`、`core/src/session/compaction_replacement.rs` | `compact.ts` | `demo_11_compaction.mjs` |
| 12 | 三篇 | 工具注册表、ToolSpec 与 JSON Schema | `tools/src/tool_spec.rs`、`core/src/tools/spec_plan.rs`、`core/src/tools/registry.rs` | `tools.ts` | `demo_12_tool_registry.mjs` |
| 13 | 三篇 | 工具路由、并行执行与结果回传 | `core/src/tools/router.rs`、`core/src/tools/parallel.rs`、`core/src/tools/orchestrator.rs` | `tool_router.ts` | `demo_13_tool_router_parallel.mjs` |
| 14 | 三篇 | apply_patch：补丁语法、解析与写入 | `apply-patch/src/lib.rs`、`apply-patch/src/parser.rs`、`core/src/tools/handlers/apply_patch.rs` | `patch.ts` | `demo_14_apply_patch.mjs` |
| 15 | 三篇 | Shell 与 Unified Exec：一次性/持久进程与输出截断 | `core/src/unified_exec/process_manager.rs`、`core/src/exec.rs`、`utils/output-truncation` | `shell.ts` | `demo_15_unified_exec.mjs` |
| 16 | 三篇 | execpolicy：Starlark 风格命令规则与决策 | `execpolicy/src/*`、`core/src/exec_policy.rs` | `execpolicy.ts` | `demo_16_execpolicy.mjs` |
| 17 | 三篇 | 沙箱后端：Seatbelt / Landlock+bwrap / Windows | `sandboxing/src/manager.rs`、`sandboxing/src/seatbelt.rs`、`linux-sandbox`、`windows-sandbox-rs` | `sandbox.ts` | `demo_17_sandbox.mjs` |
| 18 | 三篇 | 网络策略与 network-proxy | `network-proxy/src/*`、`network-policy-types`、`core/src/tools/network_approval.rs` | `network.ts` | `demo_18_network_policy.mjs` |
| 19 | 四篇 | 配置分层：config.toml、requirements.toml 与 managed config | `core/src/config/mod.rs`、`config/src/*`、`docs/config.md` | `config.ts` | `demo_19_config_layers.mjs` |
| 20 | 四篇 | 审批流与权限档案：AskForApproval / PermissionProfile | `protocol/src/approvals.rs`、`protocol/src/permissions.rs`、`core/src/tools/approvals.rs` | `approval.ts` | `demo_20_approval_flow.mjs` |
| 21 | 四篇 | Hooks 生命周期：PreToolUse / PostToolUse / UserPromptSubmit / Stop | `hooks/src/*`、`core/src/hook_runtime.rs` | `hooks.ts` | `demo_21_hooks.mjs` |
| 22 | 四篇 | MCP：stdio/HTTP 客户端、工具发现与调用 | `rmcp-client/src/rmcp_client.rs`、`codex-mcp`、`core/src/mcp.rs`、`core/src/mcp_tool_call.rs` | `mcp.ts` | `demo_22_mcp.mjs` |
| 23 | 四篇 | Code Mode：工具即代码、目录与嵌套调用 | `code-mode/src/*`、`tools/src/code_mode.rs`、`core/src/tools/code_mode/*` | `codemode.ts` | `demo_23_codemode.mjs` |
| 24 | 四篇 | Skills 与插件：SKILL.md 发现、选择、按需注入 | `skills/src/lib.rs`、`skills/src/parser.rs`、`core/src/plugins/*` | `skills.ts` | `demo_24_skills.mjs` |
| 25 | 四篇 | 多代理与委派：agent registry、subagent 与消息板 | `core/src/agent/registry.rs`、`core/src/agent/control.rs`、`core/src/tools/handlers/multi_agents.rs` | `agents.ts` | `demo_25_subagent.mjs` |
| 26 | 五篇 | app-server：JSON-RPC 双向协议与 thread/turn 方法 | `app-server/src/message_processor.rs`、`app-server-protocol/src/protocol/v2/*` | `app_server.ts` | `demo_26_app_server.mjs` |
| 27 | 五篇 | exec 无头模式与 SDK/CI 集成 | `exec/src/lib.rs`、`exec/src/event_processor_with_jsonl_output.rs` | `exec_headless.ts` | `demo_27_exec_headless.mjs` |
| 28 | 五篇 | TUI 与多前端：同一线程的事件投影 | `tui/src/app_server_session.rs`、`tui/src/chatwidget/*` | `tui_projection.ts` | `demo_28_tui_projection.mjs` |
| 29 | 六篇 | 安全复盘：一次提示注入的全链路回放，对照 OpenCode / DeerFlow | 综合：`execpolicy` + `sandboxing` + `approvals` + `hooks` + `network-proxy`；对照 `opencode_tutorial`、`_refs/deer-flow` | `runtime.ts` 全链路 | `demo_29_security_review.mjs` |
| 30 | 六篇 | Codex 与其他 Harness 的区别：OpenCode / DeepAgents / DeerFlow / DSH | 架构对照表，数据来自本仓库 demo 输出 | `runtime.ts` | `demo_30_compare_harness.mjs` |
| 31 | 六篇 | 求职面试表达：用 Codex 讲清 Harness 机制 | 复用 demo_29 / demo_30 轨迹 | — | 复用 demo_29/30 快照 |

### 2.1 mini_codex 模块清单（共 33 个模块文件 + 统一出口 index.ts）

核心脊梁：
`util.ts`、`protocol.ts`、`thread.ts`、`model.ts`、`tools.ts`、`loop.ts`、`thread_manager.ts`、`runtime.ts`、`index.ts`

分工模块（子任务负责）：
- 上下文组：`context.ts`、`agents_md.ts`、`environment.ts`、`tokens.ts`、`compact.ts`
- 执行环境组：`tool_router.ts`、`patch.ts`、`shell.ts`、`execpolicy.ts`、`sandbox.ts`、`network.ts`
- 治理组：`config.ts`、`approval.ts`、`hooks.ts`、`mcp.ts`
- 扩展组：`rollout.ts`、`codemode.ts`、`skills.ts`、`agents.ts`
- 界面组：`app_server.ts`、`exec_headless.ts`、`tui_projection.ts`

### 2.2 mini_codex 核心约定（所有模块必须遵守）

1. **确定性**：不读真实时钟、不读随机数、不依赖真实网络。时间用 `now()`，id 用 `nextId(prefix)`，测试/案例入口先调用 `resetIdCounter()`。文件系统用虚拟文件系统（`VirtualFS` 或模块内的 plain object），不写真实磁盘（rollout 落盘用可选的临时路径参数，并在 demo 结束时清理）。
2. **可序列化**：所有对外返回的对象能被 `JSON.stringify`（不要返回函数、Map、Set、undefined 字段尽量省略或给 null/空值）。
3. **零依赖**：只用 `node:` 内置模块（`node:fs`、`node:path`、`node:vm`、`node:child_process`、`node:url`、`node:test`、`node:assert/strict`）。禁止 `npm install`。
4. **可擦除语法**：见 §0。类成员不要用参数属性（`constructor(private x)` 禁止），显式声明字段并赋值。
5. **错误处理**：对外函数不抛未声明异常；用返回值 `{ ok: false, error: '...' }` 或明确约定抛错的函数（如 `assert*`）。
6. **导出一致**：每个模块用 `export class X` / `export function f` / `export const C`，类型用 `export type` / `export interface`。相对导入 `from './util.ts'`。
7. **demo 约定**：
   - 文件顶部一行中文注释 `// 第 N 章：...`；
   - `export const name = '07_instructions'`（snapshot 文件名 = name + '.json'）；
   - `export async function run()` 返回纯 JSON 对象；内部先 `resetIdCounter()`；
   - 输出包含 `lesson: '...'` 一句话结论字段（与 OpenCode 教程一致）；
   - 不得写入真实工作区文件（临时文件放 `outputs/`，跑完删）。
8. **注释**：源码行内注释用中文，解释"为什么"而不是"是什么"。

## 3. 快照与测试

- 快照：`outputs/expected/<name>.json`，由 `node demos/run_all.mjs` 写入、`--check` 逐字节比对。单个案例可用 `node scripts/snapshot_one.mjs demos/demo_XX.mjs` 生成/刷新自己的快照。
- 断言：`node --test tests/*.test.mjs`，每个测试文件 6–10 条断言，用 `node:test` 的 `test()` 与 `node:assert/strict`。测试文件命名见各子任务说明。

## 4. 五段式章节（word/chapters/*.json）

每节一个 JSON 文件（UTF-8，无 BOM）。Prelude 为 `prelude_01.json`..`prelude_04.json`，正文章为 `ch01.json`..`ch31.json`。字段：

```json
{
  "part": "第一篇 架构底座与运行脊柱",
  "title": "1 Op/Event 协议：提交队列与事件流",
  "demo": "demo_01_protocol_queue.mjs",
  "refs": [["protocol.ts", ["SubmissionQueue", "EventLog"]]],
  "points": ["本章目标与前置 1", "..."],
  "terms": [["术语", "一句话定义 + 在本教程哪个模块出现"], "..."],
  "real": "真实源码对应：codex-rs/protocol/src/protocol.rs:703（Op）、:1545（EventMsg）……",
  "realRefs": [["codex-rs/protocol/src/protocol.rs", 703, 760, "Op 提交操作与注释"]],
  "explain": ["结合 mini 源码的逐段讲解，2–4 段，每段 150–300 字", "..."],
  "verify": "动手验证：具体命令 + 预期观察 + 改一个参数后的变化",
  "quiz": [["问题", "答案（150–250 字，可含追问点）"], "..."]
}
```

要求：
- `points` 4–5 条（第一条交代本章目标与前置：前置章编号）。
- `terms` 3–4 个术语卡。
- `real` 必须给出 `codex-rs/...:行号`，行号需真实核对（在 `_refs/codex` 中 grep 确认）。
- `realRefs` 1–3 条，`[路径, 起始行, 结束行, 说明]`，build_word.py 会把该段 Rust 源码贴进讲义（每段 ≤ 45 行）。
- `refs` 指向 `mini_codex/` 内文件与导出符号（build_word.py 自动截取符号源码）；符号名必须与源码一致。
- `explain` 2–4 段：先讲 mini 实现怎么跑（结合 demo 输出快照里的字段/数字），再对照真实 codex 为什么这么设计、代价是什么。
- `verify` 给出一条可执行命令与可观察结果。
- `quiz` 2–3 题，答案要有因果与边界（面试官会挑"是否说清失败路径与取舍"）。
- 每节正文（points+real+explain+quiz 答案）合计 ≥ 1800 汉字；第 29/30/31 章 ≥ 2200 字。

## 5. 验收命令（最终必须全绿）

```powershell
node demos/run_all.mjs --list      # 32 个案例
node demos/run_all.mjs --check     # 32/32 一致
node --test tests/*.test.mjs       # 12+ 文件，90+ 断言全过
python word/build_word.py          # 生成 docx
```