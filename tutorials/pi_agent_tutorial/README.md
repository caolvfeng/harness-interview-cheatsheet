# PI Agent 工程化教学工程（基于真实 pi-mono 源码 · Harness 组成版）

面向 Agent 算法工程师 / Agent 产品经理求职与能力成长的机制级教程工程：用 TypeScript 复刻 pi-mono（earendil-works/pi）的 Agent Harness，并按 **16 个 Harness 组成**组织讲义。运行时零第三方依赖，无需 API Key，全部测试与演示离线运行。

配套讲义：`PI_Agent_工程化教程_基于真实pi源码.docx`（Harness 组成版：第零篇 4 节前置课 + 8 篇 30 章 + 附录 A–E，每章五段式，源码从工程真实文件读取并逐段讲解）。

## 覆盖的 Harness 组成

Loop 主循环、上下文工程（消息、压缩、截断、成本与提示缓存）、任务规划（扩展实现）、子智能体委派、记忆管理（AGENTS.md 项目记忆与会话记忆）、工具管理与加载（内置工具、校验、可见性筛选）、MCP（stdio 客户端、deferred + tool_search）、Skill 与资源加载、扩展机制、安全与信任、人机审批、模型接入、配置与认证（真实 PI 对照）、可观测与评测、会话与协议（JSONL RPC、Socket、网关）。

## 环境要求

- Node.js 22+（使用 `--experimental-strip-types` 直接运行 TS，无构建步骤）
- npm（仅用于安装 TypeScript 与 `@types/node`）
- Windows PowerShell / macOS / Linux 均可；Socket 传输自动按平台选择命名管道或 Unix socket
- 重新生成讲义需要 Python 3 与 `python-docx`

## 快速开始

```powershell
cd D:\日常办公\harness-tutorial\pi_agent_tutorial
npm install
npm run check      # typecheck + 101 项测试
npm run run:all    # 运行 14 个 demo 并重生成 outputs/expected 快照
npm run demo:10    # 单独运行某个 demo（01..14）
npm run cli -- chat        # 简单交互对话，输入 exit 退出
npm run cli -- rpc-socket  # 启动本地 Socket 服务端，首行输出 LISTEN 地址
```

## 讲义结构（Harness 组成版）

- 第零篇：前置课一至四（环境、TypeScript 最小语法、LLM 与工具直觉、16 个组成与源码地图）
- 第一篇 第1–4章：Harness 组成与边界、模型接入与配置总装、Loop 内核、宿主编排与错误恢复
- 第二篇 第5–8章：消息与流式、上下文压缩、工具输出截断、成本限额与提示缓存
- 第三篇 第9–11章：PI 规划取舍、用扩展实现任务规划、子智能体与任务委派
- 第四篇 第12–14章：项目记忆、会话记忆、记忆边界与长期记忆扩展
- 第五篇 第15–19章：内置工具、工具筛选与校验、MCP 架构、按需暴露与资源、MCP 桥接实现
- 第六篇 第20–23章：Skill 机制、Prompt Template 与系统提示、ResourceLoader、包管理与多模态
- 第七篇 第24–26章：扩展机制、安全信任与沙箱、人机审批与交互
- 第八篇 第27–30章：会话与 headless 协议、可观测诊断与评测、mini_pi v2 复刻与综合案例、面试与能力表达
- 附录 A–E：术语表、报错排查、命令速查、14 个 demo 全解、面试 50 题

## 目录结构

```text
src/mini_pi/     内核：messages、llm、tools、default_tools、events、agent_loop、agent、extensions、resources、compaction、memory、tool_filter、mcp
src/rpc/         协议：jsonl、protocol、transport、rpc_server、client、gateway
src/cli/main.ts  CLI：rpc、rpc-socket、chat
tests/           15 个测试文件（含 helpers），共 101 项用例
demos/           01_loop .. 14_mcp 与 run_all.ts
examples/        .pi 资源、planning 扩展、memory-workspace、mock MCP 服务、workspace
outputs/expected 14 个 demo 的预期输出快照
word/            讲义 Markdown 内容（11 个文件）与 python-docx 组装脚本 build_word.py
```

## 14 个 demo 与对应章节

| 命令 | 文件 | 演示内容 | 讲义章节 |
| demo:01 | demos/01_loop.ts | 事件流全貌：流式增量、工具调用、settled | 第 3、4 章 |
| demo:02 | demos/02_tool_hooks.ts | beforeToolCall 阻断写入与 afterToolCall 脱敏 | 第 15 章 |
| demo:03 | demos/03_truncation.ts | 截断保护、maxTurns、abort 的确定性边界 | 第 3、8 章 |
| demo:04 | demos/04_queues.ts | steering、follow-up 队列与 clearQueue | 第 3、4 章 |
| demo:05 | demos/05_extensions.ts | 扩展加载、tool_call 拦截、斜杠命令与审计条目 | 第 24、25 章 |
| demo:06 | demos/06_resources.ts | 双位置资源发现、覆盖规则、技能解析、模板渲染 | 第 20–22 章 |
| demo:07 | demos/07_rpc_stdio.ts | spawn 子进程 stdio RPC，promptAndWait 与关闭 | 第 27 章 |
| demo:08 | demos/08_rpc_socket.ts | 独立 Socket RPC：默认地址与 TCP 端口 0 | 第 27 章 |
| demo:09 | demos/09_gateway.ts | 网关：共享会话、attach 隔离、list_sessions | 第 27 章 |
| demo:10 | demos/10_compaction.ts | token 估算、阈值判断、摘要替换旧消息 | 第 6 章 |
| demo:11 | demos/11_memory.ts | AGENTS.md 向上扫描、override 优先、注入系统提示 | 第 12 章 |
| demo:12 | demos/12_tool_filter.ts | include 与 exclude 通配筛选工具 | 第 16 章 |
| demo:13 | demos/13_planning.ts | write_todos 工具、tool_call 计划闸门与 /todos | 第 10 章 |
| demo:14 | demos/14_mcp.ts | mock MCP 服务、deferred 暴露与 tool_search 激活 | 第 17–19 章 |

## 测试覆盖（实测 101 项）

| 文件 | 数量 | 关注点 |
| messages.test.ts | 5 | 消息构造、用量汇总、文本与工具调用提取 |
| tools.test.ts | 6 | 参数校验、默认工具闭环、工作区越界、bash |
| loop.test.ts | 22 | 循环、工具生命周期、队列、截断、并发保护、模型报错 |
| extensions.test.ts | 10 | 事件总线、拦截与改写、注册工具与命令、热加载 |
| resources.test.ts | 4 | 技能解析、模板渲染、两层发现与覆盖、损坏技能诊断 |
| jsonl.test.ts | 5 | 序列化、只认 LF 分帧、多字节拆分、解绑 |
| rpc_stdio.test.ts | 7 | 真实子进程：状态、流式、排队、坏数据、优雅退出 |
| rpc_socket.test.ts | 4 | 默认地址、TCP 端口 0、关闭传播、连接拒绝 |
| gateway.test.ts | 3 | 共享会话广播、attach 隔离、createAgent 去重 |
| demos.test.ts | 14 | 14 个 demo 输出与快照逐字一致 |
| compaction.test.ts | 5 | token 估算、阈值边界、切点、摘要成功与失败 |
| memory.test.ts | 4 | 向上扫描、override 优先、渲染与系统提示追加 |
| tool_filter.test.ts | 4 | 通配匹配、include 与 exclude 优先级、隐藏清单 |
| mcp.test.ts | 5 | initialize、listTools、callTool、deferred 激活、hidden |
| planning.test.ts | 3 | 扩展加载、计划闸门放行、多条 in_progress 拒绝 |

最新验收：`npm run check` 通过（101 项全过，`tsc --noEmit` 无错误），`npm run run:all` 生成 14 个快照。

## 讲义重生成

讲义内容在 `word/content/`（按文件名排序：00_intro、00a_p0、01_p1 至 08_p8、09_appendix），修改后执行：

```powershell
python word/build_word.py
```

脚本按当前工程真实文件展开 `{{include:路径}}` 与 `{{include:路径#Lx-Ly}}`，若目标 docx 被 Word 占用会自动改存为 `PI_Agent_工程化教程_零基础版_基于真实pi源码.docx`。

## 说明

本工程为教学实现，与真实 PI 的差异见讲义第 29.3 节边界表：模型层用 MockLLM/EchoLLM，未实现会话文件持久化、MCP HTTP/OAuth 与资源工具、包管理器与多模态输入，审批为扩展方案而非运行时中断。真实 pi 源码不包含在本压缩包内。