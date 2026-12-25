# OpenCode 工程化教程（教学源码）

面向 Agent 算法工程师 / Agent 产品经理求职的机制级教程配套工程：用可离线运行的 `mini_opencode` 讲清 Harness 的各个组成，并与真实 opencode 仓库职责对应。

- 讲义：`OpenCode_工程化教程_基于真实opencode与mini_opencode源码.md`（第零篇 4 节前置课 + 六篇 30 章 + 附录 A–E）
- 基线：真实 `opencode` 为 Bun 1.3 的 TypeScript monorepo（`packages/opencode` legacy 与 `packages/core` V2 两代并存，另有 `packages/protocol`、`packages/llm`），不锁 commit

## 目录结构

```text
mini_opencode/    17 个 TypeScript 教学内核模块 + index.ts（Node 22 原生类型剥离，无需安装依赖）
demos/            31 个案例（prelude_effect_layer、prelude_sse_cursor、demo_01..demo_29）+ run_all.mjs 总入口
scripts/          fake_mcp_server.mjs（demo_14 与 codemode-mcp 测试使用的 stdio MCP 假服务器）
tests/            12 个测试文件、95 条断言
outputs/expected/ 31 份案例输出快照
package.json / tsconfig.json
```

## 命令

环境：Node.js >= 22.6（实测 v22.23.2），无需 `npm install`。

```powershell
node demos/run_all.mjs --list      # 列出 31 个案例
node demos/run_all.mjs --check     # 与快照逐项比对（实测 31/31 一致）
node demos/run_all.mjs             # 全部运行并刷新快照
node --test tests/*.test.mjs       # 12 个测试文件、95 条断言（实测全部通过）
node demos/demo_29_capstone_fix_bug.mjs   # 单独运行综合案例
```

说明：`demo_10` 落盘的工具输出样例写在运行时的 `outputs/spill/` 下（运行时自动生成）。