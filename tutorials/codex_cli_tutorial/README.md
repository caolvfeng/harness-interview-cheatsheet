# Codex CLI 工程化教程（基于真实 openai/codex 源码 · 可运行 mini_codex 源码）

面向 Agent 算法工程师 / Agent 产品经理求职的机制级、项目驱动、可验收学习材料：用零依赖的 TypeScript 教学内核 `mini_codex` 逐层实现 Codex CLI 的 Harness 组成，并与真实 `openai/codex`（Rust，commit `6d81c1ff938eb52a6984cbe0e7f5de7938a2c6c2`）逐文件、逐行号对照精读。

## 交付物

| 产物 | 路径 | 说明 |
| --- | --- | --- |
| Word 讲义 | `Codex_CLI_工程化教程_基于真实codex与mini_codex源码.docx` | 第零篇 4 节前置课 + 六篇 31 章 + 附录 A–E，每节五段式 |
| 源码包 | `Codex_CLI教程_源码.zip` | `mini_codex/`、`demos/`、`tests/`、`scripts/`、`outputs/`、`word/`、`README.md` 等 |
| 讲义数据 | `word/chapters/*.json` | 35 节章节 JSON（五段式字段：points/terms/real/realRefs/explain/verify/quiz） |
| 讲义构建 | `word/build_word.py` | 读取章节 JSON、抽取真实源码与 mini 源码、生成 docx（依赖 `python-docx`） |
| 规格书 | `OUTLINE.md` | 单一事实来源：Harness 组成 → 真实 crate → mini 模块 → 章节 → 案例的映射 |

## 运行环境

- Node.js >= 22.6（开发时使用 v22.23.2），原生类型剥离直接运行 `.ts`，**零第三方依赖**，无需 `npm install`
- 构建 Word：Python 3（3.13 已验证）+ `python-docx`，见 `requirements_docx.txt`
- 真实源码只读基线：`../_refs/codex`（`openai/codex` @ `6d81c1ff938eb52a6984cbe0e7f5de7938a2c6c2`）；不在本地编译 Rust，只读源码、引行号、讲机制

## 验收命令

```powershell
node demos/run_all.mjs --list      # 列出 32 个案例（prelude 2 + demo_01..demo_30）
node demos/run_all.mjs --check     # 32 个案例逐字节比对快照：期望 32/32
node --test tests/*.test.mjs       # 12 个测试文件、100+ 条断言全绿
node scripts/check_chapters.mjs    # 35 节章节自检：字段、篇幅、符号、行号锚点
python word/build_word.py          # 生成 Word 讲义
python scripts/pack_zip.py         # 打包源码 zip（32 案例快照 + 测试 + 章节 JSON + 构建脚本）
```

单案例刷新快照：`node scripts/snapshot_one.mjs demos/demo_03_agent_loop.mjs`；全量重写快照：`node demos/run_all.mjs --update`。

## 目录结构

```text
codex_cli_tutorial/
├── mini_codex/                 # 教学内核：33 个 TypeScript 模块 + index.ts（统一出口）
├── demos/                      # 32 个案例：prelude_*.mjs + demo_01..30_*.mjs + run_all.mjs
├── scripts/                    # fake_mcp_server.mjs、snapshot_one.mjs、smoke_spine.mjs、check_chapters.mjs、pack_zip.py
├── tests/                      # node --test 测试（12 个 *.test.mjs）
├── outputs/expected/           # 32 份快照（JSON，2 空格缩进 + 末尾换行）
├── word/
│   ├── build_word.py           # Word 构建脚本（python-docx）
│   ├── chapters/*.json         # 35 节五段式章节数据
│   └── notes/*.md              # 各组实现时的真实源码锚点笔记
├── package.json / tsconfig.json / README.md / requirements_docx.txt / OUTLINE.md
├── Codex_CLI_工程化教程_基于真实codex与mini_codex源码.docx
└── Codex_CLI教程_源码.zip
```

## mini_codex 模块地图（按 Harness 组成）

| 组成 | 模块 | 对应真实 codex（`codex-rs/`） |
| --- | --- | --- |
| 基础工具 | `util.ts`、`workspace.ts`（VirtualFS） | —（教学内核基础设施） |
| 协议 | `protocol.ts`（Op / EventMsg / SubmissionQueue / EventLog） | `protocol/src/protocol.rs` |
| 会话模型 | `thread.ts`（Thread / Turn / Item） | `protocol/src/items.rs`、`core/src/state/*` |
| 主循环 | `loop.ts`（runTurn） | `core/src/tasks/regular.rs`、`core/src/session/turn.rs` |
| 多线程 | `thread_manager.ts`、`runtime.ts`（createMiniCodex） | `core/src/thread_manager.rs`、`core/src/lib.rs` |
| 模型客户端 | `model.ts`（ScriptedModel / ProviderRegistry） | `core/src/client.rs`、`codex-api` |
| 持久化 | `rollout.ts`（RolloutRecorder / replay / fork） | `rollout/src/recorder.rs`、`core/src/rollout/*` |
| 上下文 | `context.ts`、`agents_md.ts`、`environment.ts` | `core/src/context/*`、`core/src/agents_md.rs`、`prompts/src/model_messages.rs` |
| 压缩 | `tokens.ts`、`compact.ts` | `core/src/compact.rs`、`core/src/state/auto_compact_window.rs` |
| 工具 | `tools.ts`、`tool_router.ts`、`patch.ts`、`shell.ts` | `tools/src/tool_spec.rs`、`core/src/tools/router.rs`、`apply-patch/src/*`、`core/src/unified_exec/*` |
| 执行环境 | `execpolicy.ts`、`sandbox.ts`、`network.ts` | `execpolicy/src/*`、`sandboxing/src/*`、`network-proxy/src/*` |
| 治理 | `config.ts`、`approval.ts`、`hooks.ts`、`approval_types.ts`、`hook_types.ts` | `core/src/config/mod.rs`、`core/src/tools/approvals.rs`、`hooks/src/*` |
| 扩展 | `mcp.ts`、`codemode.ts`、`skills.ts`、`agents.ts` | `rmcp-client/src/rmcp_client.rs`、`code-mode/src/*`、`skills/src/*`、`core/src/agent/*` |
| 前端 | `app_server.ts`、`exec_headless.ts`、`tui_projection.ts` | `app-server/src/*`、`exec/src/*`、`tui/src/*` |

## 32 个案例 × 章节映射

| 章 | 案例（`demos/`） | 主题 |
| --- | --- | --- |
| 0.2 | `prelude_ts_types.mjs` | TypeScript 类型与「结构体/接口」直觉 |
| 0.3 | `prelude_jsonl_events.mjs` | JSONL、事件流与 id 命名 |
| 1 | `demo_01_protocol_queue.mjs` | Op/Event 协议与提交队列 |
| 2 | `demo_02_thread_turn_item.mjs` | Thread / Turn / Item |
| 3 | `demo_03_agent_loop.mjs` | Agent Loop 生命周期 |
| 4 | `demo_04_thread_manager.mjs` | ThreadManager 并发与中断 |
| 5 | `demo_05_rollout_resume.mjs` | Rollout JSONL 恢复与 fork |
| 6 | `demo_06_model_stream.mjs` | 模型流式事件与 Provider |
| 7 | `demo_07_instructions.mjs` | 系统指令装配与增量检测 |
| 8 | `demo_08_agents_md.mjs` | AGENTS.md 发现与截断 |
| 9 | `demo_09_environment_context.mjs` | 环境上下文与差异 |
| 10 | `demo_10_token_budget.mjs` | Token 预算与自动压缩阈值 |
| 11 | `demo_11_compaction.mjs` | Compaction 摘要与二次压缩 |
| 12 | `demo_12_tool_registry.mjs` | 工具注册表与 Schema |
| 13 | `demo_13_tool_router_parallel.mjs` | 工具路由与并行批次 |
| 14 | `demo_14_apply_patch.mjs` | apply_patch 解析与原子落盘 |
| 15 | `demo_15_unified_exec.mjs` | 虚拟 shell 与 unified exec |
| 16 | `demo_16_execpolicy.mjs` | execpolicy 前缀规则 |
| 17 | `demo_17_sandbox.mjs` | 三平台沙箱策略 |
| 18 | `demo_18_network_policy.mjs` | network-proxy 域名策略 |
| 19 | `demo_19_config_layers.mjs` | 配置分层与 provenance |
| 20 | `demo_20_approval_flow.mjs` | 审批流与四档策略 |
| 21 | `demo_21_hooks.mjs` | Hooks 生命周期 |
| 22 | `demo_22_mcp.mjs` | MCP stdio 握手与调用 |
| 23 | `demo_23_codemode.mjs` | Code Mode 工具即代码 |
| 24 | `demo_24_skills.mjs` | Skills 发现与按需注入 |
| 25 | `demo_25_subagent.mjs` | 多代理委派与消息板 |
| 26 | `demo_26_app_server.mjs` | app-server JSON-RPC |
| 27 | `demo_27_exec_headless.mjs` | exec 无头 JSONL / 人类输出 |
| 28 | `demo_28_tui_projection.mjs` | TUI 事件投影与重连 |
| 29 | `demo_29_security_review.mjs` | 提示注入全链路回放（对照 OpenCode / DeerFlow） |
| 30 | `demo_30_compare_harness.mjs` | 五家 Harness 对照矩阵 |

## 测试文件（12 个）

| 文件 | 关注点 |
| --- | --- |
| `util-protocol.test.mjs` | 工具函数、Op/Event 协议、队列 |
| `thread-loop.test.mjs` | Thread/Turn/Item、runTurn 成功/失败/中断 |
| `boundary.test.mjs` | 模块分层边界、宿主 API 白名单、可擦除 TS 语法 |
| `context-compaction.test.mjs` | 指令装配、AGENTS.md、环境上下文、token 窗口、压缩 |
| `exec-sandbox.test.mjs` | 工具路由、apply_patch、shell、execpolicy、沙箱、网络 |
| `approval-hooks-mcp.test.mjs` | 配置分层、审批、hooks、MCP 子进程 |
| `rollout-extension.test.mjs` | rollout、Code Mode、Skills、多代理 |
| `surface-appserver.test.mjs` | app-server、exec 无头、TUI 投影 |
| `runtime.test.mjs` | createMiniCodex 组装与安全闸门（execpolicy/审批/网络/沙箱/钩子） |
| `security-review.test.mjs` | 第 29 章注入回放每一层拦截与确定性 |
| `snapshot.test.mjs` | 32 个案例可发现、快照存在、`--check` 32/32 |
| `doc-consistency.test.mjs` | 35 节章节与 OUTLINE 映射、README、Word 构建脚本一致 |

## 学习路径建议

1. 第零篇（0.1–0.4）：跑通 `node demos/run_all.mjs --check`，弄清仓库地图与「Harness 组成」。
2. 第一、二篇（第 1–11 章）：协议 → 会话 → Loop → ThreadManager → Rollout → 模型 → 上下文 → 压缩，先把「一个 turn 怎么跑完、怎么恢复、怎么省 token」讲顺。
3. 第三篇（第 12–18 章）：工具注册 → 路由并行 → 补丁 → shell → execpolicy → 沙箱 → 网络，理解「模型想做的事如何被执行环境约束」。
4. 第四篇（第 19–25 章）：配置 → 审批 → hooks → MCP → Code Mode → Skills → 多代理，理解治理与扩展。
5. 第五、六篇（第 26–31 章）：app-server / exec / TUI 三种前端投影，安全复盘、跨 Harness 对照与面试表达。

## 已知简化（教学取舍）

- 真实 Rust 源码不做本地编译，只精读 + 引行号；`mini_codex` 用脚本模型、虚拟文件系统、虚拟 shell 保证离线确定性。
- OS 沙箱在 mini 中简化为 `checkWrite/checkRead` 路径判定与三平台策略描述；真实实现见 `sandboxing/`、`linux-sandbox/`、`windows-sandbox-rs/`。
- MCP 只实现 stdio（无 HTTP/OAuth/elicitation）；Hooks 不真实 spawn 外部进程；Code Mode 用 `node:vm` 同进程隔离替代跨进程沙箱；rollout 省略后台 writer 与压缩。
- 这些取舍在对应章节的「explain」与 `word/notes/*.md` 中逐项说明「真实实现是什么、教学版为什么这么简化、代价是什么」。