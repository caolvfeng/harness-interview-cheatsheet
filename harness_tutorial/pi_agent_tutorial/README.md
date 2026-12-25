# PI Agent 工程化教学工程（基于真实 pi-mono 源码 · Harness 组成版）

面向 Agent 算法工程师 / Agent 产品经理求职与能力成长的机制级教程工程：用 TypeScript 复刻 pi-mono（earendil-works/pi）的 Agent Harness，并按 **16 个 Harness 组成**组织讲义。运行时零第三方依赖，无需 API Key，全部测试与演示离线运行。

- 讲义：`PI_Agent_工程化教程_基于真实pi源码.md`（第零篇 4 节前置课 + 8 篇 30 章 + 附录 A–E，每章五段式）
- 覆盖的组成：Loop、上下文工程（消息/压缩/截断/成本/提示缓存）、任务规划、子智能体委派、记忆管理（AGENTS.md 与会话记忆）、工具管理与加载、MCP（stdio、deferred + tool_search）、Skill 与资源加载、扩展机制、安全与信任、人机审批、模型接入、配置与认证、可观测与评测、会话与协议（JSONL RPC、Socket、网关）

## 目录结构

```text
src/              22 个 TypeScript 运行时文件：mini_pi 内核、扩展系统、JSONL / Socket RPC、CLI
demos/            14 个 demo（01..14）+ run_all.ts
examples/         示例工作区：.pi/（prompts、skills、extensions）、global-agent、memory-workspace、mcp、planning、workspace
tests/            16 个测试文件（node:test，101 项）
outputs/expected/ 14 份 demo 输出快照
package.json / package-lock.json / tsconfig.json
```

## 快速开始

环境：Node.js 22+（用 `--experimental-strip-types` 直接运行 TS，无构建步骤）；npm 仅用于安装 `typescript` 与 `@types/node`。

```powershell
npm install
npm run check      # typecheck + 101 项测试（实测全部通过）
npm run run:all    # 运行 14 个 demo 并与 outputs/expected 快照比对
npm run demo:10    # 单独运行某个 demo（01..14）
npm run cli -- chat        # 简单交互对话，输入 exit 退出
npm run cli -- rpc-socket  # 启动本地 Socket 服务端，首行输出 LISTEN 地址
```

## 说明

本工程为教学实现，与真实 PI 的差异见讲义第 29.3 节边界表：模型层用 MockLLM / EchoLLM，未实现会话文件持久化、MCP HTTP/OAuth 与资源工具、包管理器与多模态输入，审批为扩展方案而非运行时中断。真实 pi 源码不包含在仓库内。