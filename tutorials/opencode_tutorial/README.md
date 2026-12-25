# OpenCode 工程化教程（教学源码）

面向 Agent 算法工程师 / Agent 产品经理求职的机制级教程配套工程：用可离线运行的 `mini_opencode` 讲清 Harness 的各个组成，并与真实 opencode 仓库职责对应。

## 目录结构

- `mini_opencode/`：17 个 TypeScript 教学内核模块（Node 22 原生类型剥离，无需安装依赖）
- `demos/`：31 个案例（`prelude_effect_layer`、`prelude_sse_cursor`、`demo_01..demo_29`），`run_all.mjs` 为总入口
- `tests/`：12 个测试文件、95 条断言
- `scripts/fake_mcp_server.mjs`：demo_14 使用的 stdio MCP 假服务器
- `outputs/expected/`：31 份案例输出快照；`outputs/spill/`：demo_10 落盘样例
- `word/build_word.py`：Word 讲义构建脚本（依赖 python-docx）
- `OpenCode_工程化教程_基于真实opencode与mini_opencode源码.docx`：Word 讲义

## 运行环境

- Node.js >= 22.6（开发时使用 v22.23.2），无需 `npm install`
- 构建 Word 需要 Python 3 与 `python-docx`（见 `requirements_docx.txt`）

## 命令

```powershell
node demos/run_all.mjs --list      # 列出 31 个案例
node demos/run_all.mjs             # 全部运行并刷新快照
node demos/run_all.mjs --check     # 与快照逐项比对（期望 31/31 一致）
node --test tests/*.test.mjs       # 运行 12 个测试文件共 95 条断言
node demos/demo_29_capstone_fix_bug.mjs   # 单独运行综合案例
python word/build_word.py          # 重新生成 Word 讲义
```

## 章节与案例对应

| 章 | 主题 | 案例 |
| --- | --- | --- |
| 0.2 | TypeScript 最小语法与 Effect 分层直觉 | prelude_effect_layer.mjs |
| 0.3 | SSE、事件游标与断线重放 | prelude_sse_cursor.mjs |
| 1 | Provider 抽象与多供应商切换 | demo_01_provider_swap.mjs |
| 2 | 事件总线与多客户端一致性 | demo_02_two_clients.mjs |
| 3 | RPC 协议、错误码与生成式客户端 | demo_03_protocol_client.mjs |
| 4 | 分层边界：import-boundary 测试 | demo_04_boundary_check.mjs |
| 5 | 五域 Hook 与插件模型 | demo_05_plugin_hooks.mjs |
| 6 | 会话、消息与 Part 模型 | demo_06_session_parts.mjs |
| 7 | Inbox：steer 与 queue | demo_07_inbox_steer_queue.mjs |
| 8 | Agent Loop：drain、step 与崩溃恢复 | demo_08_loop_drain_step.mjs |
| 9 | 系统上下文：AGENTS.md 与 per-model 提示词 | demo_09_instruction_sources.mjs |
| 10 | 上下文压缩与工具输出落盘 | demo_10_compaction_spill.mjs |
| 11 | 工具注册表、每步快照与 per-model 过滤 | demo_11_tool_registry.mjs |
| 12 | 工具执行管线 | demo_12_tool_pipeline.mjs |
| 13 | Code Mode | demo_13_codemode.mjs |
| 14 | MCP stdio 与工具发现 | demo_14_mcp_stdio.mjs |
| 15 | models.dev、wire 编码与 Claude Agent 桥接 | demo_15_models_llm.mjs |
| 16 | 权限规则引擎 | demo_16_permission_rules.mjs |
| 17 | 审批流 once / always / reject | demo_17_ask_flow.mjs |
| 18 | 无沙箱安全模型与 policy | demo_18_no_sandbox.mjs |
| 19 | Shell Hook、超时与 PTY | demo_19_shell_pty.mjs |
| 20 | 编辑、补丁、LSP 与 Worktree | demo_20_edit_lsp.mjs |
| 21 | Agent 即数据 | demo_21_agent_md.mjs |
| 22 | Subagent 后台任务与结果回灌 | demo_22_subagent_task.mjs |
| 23 | Skills 发现与按需加载 | demo_23_skills.mjs |
| 24 | Goal 评审循环与 Schedule 调度 | demo_24_goal_schedule.mjs |
| 25 | 三种扩展点与权限面 | demo_25_custom_tool_plugin.mjs |
| 26 | 嵌入式客户端 vs HTTP 服务器 | demo_26_embedded.mjs |
| 27 | 多前端渲染与断线补拉 | demo_27_multi_frontend.mjs |
| 28 | VCR 录制回放与边界检查 | demo_28_vcr_boundary.mjs |
| 29 | 综合案例：修 add() 的 bug | demo_29_capstone_fix_bug.mjs |
| 30 | 求职面试表达 | 复用 demo_29 轨迹 |

## 说明

- 教学内核全部为离线确定性实现：固定时钟、`resetIdCounter`、`ScriptedProvider` 脚本化模型、虚拟文件系统与虚拟 shell。
- 只使用 Node 内置模块与 TypeScript 可擦除语法（`erasableSyntaxOnly`），不引入 enum / namespace 等需要编译的写法。
- 快照校验前会重置 ID 计数器，保证每次运行输出一致。