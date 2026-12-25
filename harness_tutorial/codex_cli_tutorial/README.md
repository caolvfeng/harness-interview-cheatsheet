# Codex CLI 工程化教程（基于真实 openai/codex 源码 · 可运行 mini_codex 源码）

面向 Agent 算法工程师 / Agent 产品经理求职的机制级、项目驱动、可验收学习材料：用零依赖的 TypeScript 教学内核 `mini_codex` 逐层实现 Codex CLI 的 Harness 组成，并与真实 `openai/codex`（Rust，commit `6d81c1ff938eb52a6984cbe0e7f5de7938a2c6c2`）逐文件、逐行号对照精读。

- 讲义：`Codex_CLI_工程化教程_基于真实codex与mini_codex源码.md`（第零篇 4 节前置课 + 六篇 31 章 + 附录 A–E，每节五段式）

## 目录结构

```text
mini_codex/       33 个 TypeScript 模块 + index.ts：协议、线程循环、模型客户端、工具与路由、上下文与压缩、执行治理、审批、hooks、MCP、子代理
demos/            32 个离线案例 + run_all.mjs 总入口
scripts/          fake_mcp_server.mjs（demo_19 / demo_22 与 MCP 测试使用的 stdio 假 MCP 服务器）
tests/            11 个测试文件（node:test）
outputs/expected/ 32 份确定性快照（逐字节比对）
package.json / tsconfig.json
```

## 运行

环境：Node.js >= 22.6（实测 v22.23.2，零第三方依赖，无需 `npm install`）。

```powershell
node demos/run_all.mjs --check      # 32 份快照逐字节比对（实测 32/32 一致）
node --test tests/*.test.mjs        # 11 个测试文件，实测 105 项全部通过
node demos/run_all.mjs              # 跑全部 32 个案例
node demos/demo_22_mcp.mjs          # 单独运行某个案例
node demos/run_all.mjs --update     # 确认输出变化合理后刷新快照
```

## 已知简化（教学取舍）

- 真实 Rust 源码不做本地编译，只精读 + 引行号；`mini_codex` 用脚本模型、虚拟文件系统、虚拟 shell 保证离线确定性。
- OS 沙箱简化为 `checkWrite/checkRead` 路径判定与三平台策略描述；真实实现见 `sandboxing/`、`linux-sandbox/`、`windows-sandbox-rs/`。
- MCP 只实现 stdio（无 HTTP/OAuth/elicitation）；Hooks 不真实 spawn 外部进程；Code Mode 用 `node:vm` 同进程隔离替代跨进程沙箱；rollout 省略后台 writer 与压缩。