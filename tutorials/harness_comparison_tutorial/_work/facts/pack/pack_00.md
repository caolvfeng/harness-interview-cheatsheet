# 第 0 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 0. 身份卡

- **样本名（全名+简称）**：PI Agent / pi-mono（教学内核称 mini_pi；教程标题《PI Agent 工程化教程》，Harness 组成版第二版）。（前言、前置课四）
- **仓库 / 组织**：真实源码仓库 `earendil-works/pi`（pi-mono 单仓多包）；教学工程本地目录 `D:\日常办公\harness-tutorial\pi_agent_tutorial`，package.json 名 `pi-agent-tutorial`、version `1.0.0`。（第1章 1.1、第2章 2.1、package.json）
- **语言与形态（CLI / SDK / 平台…）**：TypeScript；运行 Node.js 22+，用 `--experimental-strip-types` 直接执行 `.ts`（只允许可擦除类型语法：interface/type/泛型/as，不能用 enum/namespace/构造参数属性；本地 import 必须写 `.ts` 后缀）。运行时代码零第三方依赖，devDependencies 仅 `typescript ^5.7.0` 与 `@types/node ^22.10.0`。形态：可复用 Agent 内核（`src/mini_pi`）+ 协议层（`src/rpc`）+ CLI 入口（`src/cli/main.ts`），对内是 SDK 式 `Agent` 门面，对外是 headless JSONL RPC。（前置课一、前置课二、第27章 27.3、package.json）
- **基线版本 / commit**：教程未给出锁定 commit、未标注真实 PI 的版本号；只表述为「基于真实 pi-mono（earendil-works/pi）源码」。教学工程自身版本 1.0.0。（前言、第2章 2.1、第29章 29.3 边界表）
- **一句话定位（≤40 字）**：统一 StreamFn 接模型、双层 Loop 跑工具、规划/子智能体/审批全部外置到扩展的精简 Agent Harness。（第3章、第9章、第11章、第26章综合）
- **五大特色**：
  1. 双层 Loop：内层处理工具调用与 steering，外层处理 follow-up 与结束条件；轮间挂 `prepareNextTurn`、结束判定挂 `finishTurn` 钩子。（第3章 3.1）
  2. 工具执行三段式 `prepare → execute → finalize`，扩展 `tool_call`/`tool_result` 拦截优先于宿主钩子叠加。（第3章 3.2、第4章 4.1）
  3. 扩展四能力 `on / registerTool / registerCommand / appendEntry`，处理器抛错进 diagnostics 不崩主流程，动态 import 带时间戳查询参数实现热加载。（第24章 24.1）
  4. MCP 走 `deferred + tool_search` 按需暴露，工具统一命名 `mcp__<server>__<tool>`，初始只给搜索工具。（第17章 17.2、第19章 19.1）
  5. 资源双位置发现（全局 agentDir + 项目 `.pi`），项目覆盖全局，加载失败收集为 diagnostics 而不抛异常。（第22章 22.1）
- **核心代价 / 短板**（教程「代价/取舍」与 29.3 边界表）：
  1. 模型层是离线确定性 Mock：`MockLLM` / `EchoLLM`，无网络、无密钥、无随机数，未接真实多供应商。（第2章 2.2、第29章 29.3）
  2. 会话只存内存消息数组，不写磁盘；无 JSONL 会话树、无断线重放。（第13章 13.2、第29章 29.3）
  3. 压缩只做消息列表替换；摘要不写入会话条目，无 CompactionEntry 回放、无分支摘要。（第6章 6.2、第29章 29.3）
  4. MCP 仅实现 stdio 客户端；不支持 HTTP、OAuth、资源工具、codemode。（第17章 17.3、第19章 19.1、第29章 29.3）
  5. 内核不内置规划器、不内置子智能体；审批是扩展方案（拦截后靠模型重试），不是运行时 interrupt 恢复；扩展事件为官方最常用子集；无包管理器、无多模态图片块。（第9章、第11章、第26章 26.1、第23章 23.2、第24章 24.1）
- **教程结构（几篇几章、demo/测试数、教学内核边界一句话）**：第零篇 4 节前置课 + 8 篇 30 章 + 附录 A–E；每章五段式（目标与前置 / 术语卡 / 源码逐段讲解 / 动手验证 / 自测题与答案）。教学工程 v2 共 22 个源码文件、3136 行；15 个 `node:test` 测试文件共 101 项用例；14 个可运行 demo，快照共 191 行。mini_pi 用一个包复刻真实 PI 三层包（pi-ai / pi-agent / coding-agent）的核心语义，RPC 单独放 `src/rpc`；设置合并、认证凭据、遥测评测、包管理、多模态等外围模块不复刻。（前言、前置课一 TABLE 1、第29章 29.1、附录 C）


<!-- ===== DeepAgents ===== -->
## 0. 身份卡

- 样本名（写全名+简称）：DeepAgents（简称 DA）；教学内核为 mini_deepagents（纯 Python 复刻）。
- 仓库 / 组织：LangChain 生态；SDK 核心位于 `libs/deepagents`，CLI 与部署侧代码位于 `libs/code`（第1章「定位与 Harness 组成地图」、第24章「MCP 架构：SDK 边界」）。教程未给出 GitHub 仓库地址。
- 语言与形态（CLI / SDK / 平台…）：Python 3.13；形态为 SDK / 中间件栈框架——不是自研 Loop、不是 CLI、不是多租户平台。入口 `create_deep_agent(model=...)` 装配中间件栈后交给 LangChain `create_agent`（第1、4章）。
- 基线版本 / commit：deepagents==0.7.37、langchain==1.7.1、langgraph==1.3.5、pytest==9.2.0、python-docx>=1.1.0（前言「版本与事实基线」；前置课一「目录与依赖讲解」；requirements.txt）。教程未锁定 git commit。
- 一句话定位（≤40 字）：把文件系统、子代理、摘要压缩、权限、技能、记忆、审批等 Harness 能力打成默认中间件栈的 LangChain Agent 框架。
- 五大特色：
  1. 全部 Harness 能力以可组合、可替换、可排除的独立中间件/后端存在，可单独测试（第1章）。
  2. 不自研循环：复用 LangChain `create_agent` + LangGraph 图执行，自身只叠加中间件钩子（第4章「主循环：不自研 Loop」）。
  3. 文件后端三层抽象：StateBackend / FilesystemBackend / CompositeBackend，对模型呈现统一虚拟 `/` 路径（第6、7章）。
  4. 子代理默认 isolated 上下文隔离；fork 继承父上下文，0.7.37 中为 beta（第13、14章）。
  5. 内置摘要压缩、工具输出卸载、技能渐进披露、AGENTS.md 记忆注入、Rubric 自评修订、HITL 审批（第9、10、16、18、19、21章）。
- 核心代价 / 短板（教程「代价 / 取舍」表述）：
  1. 权限默认 allow，规则只是交互护栏而非安全边界；shell/execute 类动作不在文件权限规则覆盖面内（第8章「进阶追问与失败路径」）。
  2. 0.7.37 默认不挂 TodoListMiddleware，默认绑定工具没有 `write_todos`；规划需 profile 或自定义中间件显式启用（第11章）。
  3. fork 继承父历史导致 token 成本线性膨胀、父历史噪声污染子代理判断，且接口仍 beta（第14章）。
  4. 摘要为有损压缩，反复摘要会使早期需求逐层衰减；token 估算在教学版为 `len//4` 粗估（第9章）。
  5. 教学版未实现流式 token、异步并发、持久化 checkpointer、多模态、LangSmith 可观测、真实模型重试与降级、完整 MCP 资源/提示方法、完整 CLI（第28章「mini 与真实实现边界对照」）。
- 教程结构：第零篇 4 节前置课 + 六篇 30 章 + 附录 A–E；16 个 demo + 1 个 capstone 综合案例 + 17 份快照 + 63 项 pytest（5 个测试文件）；mini_deepagents 共 13 个模块、纯标准库、全部同步函数，与真实框架「钩子顺序与语义同构」，生产级能力未实现（前言；第26、28、29章；README）。
- 章节与验收：第 1–30 章统一五段式（本章目标与前置、术语卡、真实源码与教学源码逐段讲解、动手验证、自测题与答案）；demo 01 看装配与钩子，02–04 看状态文件/磁盘后端/组合路由，05 看权限拒绝，06–07 看摘要与输出卸载，08 看规划，09–10 看 isolated/fork，11 看 Rubric，12–13 看技能与记忆，14 看自定义中间件，15 看 HITL，16 看 MCP，capstone 做端到端闭环；求职前重点复盘第 1、3、4、6、11、13、16、21、24、28、30 章（前言「建议的学习路线」；第26章）。
- 双轨目的：mini 轨用不到两千行按同样语义复刻关键机制，便于逐行调试与写测试；真实轨用离线 scripted model 逐项打印中间件顺序、绑定工具、状态字段与输出快照，用于核对框架实际行为与面试可引用事实（前言「这本讲义解决什么问题」）。


<!-- ===== DSH / Cordis ===== -->
## 0. 身份卡

- **样本名（全名+简称）**：DeepSeek Harness，简称 **DSH**；教程副标题为"基于真实 DSH 架构与可运行 mini_dsh 源码"（封面 / 教程使用说明）。教学内核名 **mini_dsh**，npm 包名 `mini-dsh-tutorial`，版本 `1.0.0`，`private: true`（第 0.1 章 / package.json）。
- **仓库 / 组织**：
  - 真实口径：官方包归属 `@deepseek-ai/` 作用域；reference_packages 内解包目录 `dsh_base_pkg`＝`@deepseek-ai/dsh-base` `0.0.1-rc.1`，`dsh_web_pkg` 与 `dsh_pkg`＝`@deepseek-ai/dsh-web-app` `0.0.1-rc.1`；对应 tgz 三件 `deepseek-ai-dsh-0.3.0-rc.4.tgz`、`deepseek-ai-dsh-base-0.0.1-rc.1.tgz`、`deepseek-ai-dsh-web-app-0.0.1-rc.1.tgz`；base 包声明仓库 `git+https://github.com/deepseek-ai/deepseek-harness.git`，目录 `packages/bundle/base`，license `BSD-3-Clause`，peer 依赖 `@deepseek-ai/cordis ^4.0.1-rc.1`（reference_packages 包内 package.json / README，只读核对）。
  - 教学口径：本地目录 `D:\日常办公\harness-tutorial\dsh_tutorial\mini_dsh`，无 git 远端仓库，`reference_packages/` 仅作文档与参考包对齐，不含密钥（README / 第 0.1 章）。
- **语言与形态（CLI / SDK / 平台…）**：
  - 真实 DSH：**TypeScript** Agent Harness，不是模型权重；把模型、工具、会话、沙箱、界面组装成可运行 Agent（第 0.1 章）；基于 **Cordis** 插件框架，peer 依赖 `@deepseek-ai/cordis ^4.0.1-rc.1`（base 包 package.json）。同一套插件可组装为 Web、headless、JSON-RPC SDK、Python SDK 等不同形态（第 24 章）。
  - mini_dsh：纯 TypeScript ESM（`"type": "module"`），零第三方依赖，可离线运行、不需要 API Key、不修改真实系统文件（教程使用说明 / 第 0.1 章）。
- **基线版本 / commit**：
  - 真实口径：教程未给出锁定 commit 哈希；参考包为 rc 系列（主包 `0.3.0-rc.4`、base `0.0.1-rc.1`、web-app `0.0.1-rc.1`）。教程明确"遇到版本差异时以 reference_packages 与 package.json 的声明为准，而不是靠记忆"（第 0.1 章）。
  - 教学口径：`engines.node = ">=22.6.0"`；本机 Node 22 不直接运行真实 DSH（官方包声明了更高 Node 版本要求），但可运行零依赖内核（第 0.1 章 / package.json）。
- **一句话定位（≤40 字）**：一切皆插件的 Cordis 型 Agent Harness，Loop 只编排、能力全部经 Context 服务契约接入（第 1 章）。
- **五大特色**：
  1. **万物皆插件**：模型、工具、会话、沙箱、Shell、子代理、UI 都通过稳定服务契约接入，不写死在主循环里（第 1 章 / 术语卡）。
  2. **Context + Service + Fiber**：Context 带作用域做服务查找与事件入口；Service 按名称暴露；Fiber 承载一次插件挂载的状态、配置、副作用与清理函数（第 2 章）。
  3. **inject / provide / effect 生命周期**：`inject` 声明依赖并等 `service:provided` 事件（默认 5 秒超时）；`provide` 写入根服务表；`effect` 登记副作用，卸载时逆序回收（第 3 章）。
  4. **五种事件分发语义**：`emit` / `parallel` / `serial` / `bail` / `waterfall`，分别对应审计观察、并行聚合、串行传递、首非空短路、洋葱式包装（第 0.3 章 / 第 5 章）。
  5. **Profile + Bundle 数据化组装**：Profile 用条目列表描述插件树（plugin 名 / id / config / disabled），ProfileLoader 按序挂载；Bundle 把配置和可执行代码一起分发（第 5 章）。
- **核心代价 / 短板（教程"代价 / 取舍"表述）**：
  1. **调用链变长**：静态调用换成运行时查找，排障必须看服务表与事件顺序（第 1 章 / 第 5 章）。
  2. **生命周期竞态**：插件激活顺序由依赖图决定，存在等待、超时、卸载与旧回调残留等竞态；ProfileLoader 挂载中途失败**没有事务回滚**（第 3 章 / 第 5 章自测题）。
  3. **版本契约成本**：Provider / Consumer 契约需要稳定，类型只在编译期存在，运行时靠字符串服务名对齐（第 0.2 章）。
  4. **组合测试与供应链风险**：插件可动态增删，需要覆盖多插件组合；第三方 MCP server / 插件来源需要审查（第 5 章 / 第 23 章）。
  5. **Hook 不可承载核心业务逻辑**：监听器多层包装后参数可能被前一层改掉，顺序敏感且易短路；核心业务应显式写在服务里（第 5 章）。
- **教程结构（几篇几章、demo/测试数、教学内核边界一句话）**：第零篇 4 节前置课（0.1 环境 / 0.2 TS 与 Cordis 最小语法 / 0.3 Agent Loop 与事件直觉 / 0.4 仓库地图与总图）；第一篇插件化机制与代价（第 1–5 章）、第二篇核心运行脊柱（第 6–10 章）、第三篇执行环境与安全（第 11–15 章）、第四篇任务规划与子智能体（第 16–21 章）、第五篇技能、协议与生态（第 22–26 章）、第六篇综合验收与求职表达（第 27–30 章）；附录 A 术语表、附录 B 命令速查、附录 C 面试 50 题索引。**16 个独立 demo + 1 个插件化长任务 Capstone；49 项 node:test 测试全部通过；17 份快照 `--check` 全过**（第 29 章 / README）。内核边界：mini_dsh 只复刻教学所需最小契约，真实 OS 沙箱、MCP 握手、Skill 渐进披露、调度租约等均为讲解机制、未落地实现（第 29 章 / 第 30 章自测题）。
- **工具链约束（第 0.1 章 / 第 0.2 章）**：tsconfig 用 `erasableSyntaxOnly` 禁止 enum、namespace、参数属性等需要编译产物的 TS 语法，`allowImportingTsExtensions` 允许源码直接写 `.ts` 后缀导入；`utils.ts` 的 `createId`（计数器递增、十六进制 4 位）、`resetIdCounter`、`now()`（固定时间戳 `2026-12-23T00:00:00.000Z`）、`pretty()`（JSON 美化）保证 demo 快照可重复、测试可断言；测试用 Node 内置 `node:test`，无框架、无模型 SDK、无第三方测试库。


<!-- ===== OpenCode ===== -->
## 0. 身份卡

- 样本名（写全名+简称）：OpenCode 工程化教程（简称 OC）；教学内核 `mini_opencode`（包名 `mini-opencode-tutorial`，零依赖复刻）。
- 仓库 / 组织：真实仓库为 Bun 1.3 的 TypeScript monorepo，`legacy packages/opencode` 与 V2 `packages/core` 两代并存，另有 `packages/protocol`、`packages/llm`、`packages/sdk`、`packages/tui` 等（0.4「OpenCode 仓库地图与 Harness 组成总图」、第15章「models.dev、wire 编码与 Claude Agent 桥接」）。教程未给出 GitHub 组织名与锁定 commit。
- 语言与形态（CLI / SDK / 平台…）：TypeScript；形态是可分发的编码 Agent Harness——模型、工具、会话、权限、事件流、终端界面组装成 CLI/SDK 双形态。教学内核为纯 TypeScript 教学工程，`type: module`，`engines.node >=22.6.0`（开发机 v22.23.2），无 `npm install` 步骤（0.1、README）。
- 基线版本 / commit：真实口径仅述及「Bun 1.3 monorepo、双代并存」，未锁定 git commit；教学内核 `mini-opencode-tutorial@1.0.0`，MIT 许可（0.1 package.json）。
- 一句话定位（≤40 字）：把模型、工具、会话、权限、事件流与终端界面组装成可分发 Harness 的 TypeScript 编码 Agent。
- 五大特色：
  1. 单事件总线 + 单调 seq 游标：TUI/Web/SDK 多前端共享同一份只追加事件日志，断线用 `after=` 游标补齐（第2章「事件总线与多客户端一致性」、第27章）。
  2. 协议契约先行：RPC 路由表是唯一事实来源，HTTP 契约、SDK、嵌入式模式都由它派生；真实 protocol 包 18 组 endpoint 并按 schema 生成客户端（第3章「RPC 协议、错误码与生成式客户端」）。
  3. 五域 Hook 插件模型：aisdk/session/permission/shell/tool 五域就地改 payload；工具只能走注册表/Hook 不能新增（第5章「五域 Hook 与插件模型」）。
  4. Inbox 双交付语义：`steer` 在 step 边界切入、`queue` 空闲后投递；用户输入不直接 push 消息数组（第7章「Inbox：steer 与 queue 的交付语义」）。
  5. 权限规则引擎 last-match-wins + 审批三态（once/always/reject）+ 明确不做 OS 沙箱，安全缓解交给 managed policy 与外层隔离（第16、17、18章）。
- 核心代价 / 短板（教程「代价 / 取舍」表述）：
  1. 不做沙箱：SECURITY.md 明说不对 agent 做 OS 隔离，提示注入一旦得逞约等于用户本人授权；真正隔离要放到容器/VM、低权限账号、网络出口控制（第18章「不做沙箱的安全模型：风险与缓解」）。
  2. 插件与 MCP server 运行在主进程同权面：审批规则只管模型发起的 tool 调用，管不住插件代码自身直接读写 fs/fetch（第25章「三种扩展点与它们的权限面」）。
  3. 工具同名后注册者胜出，插件可悄悄替换内置 `read` 实现；能力扩展与审计风险并存（第11章、第25章）。
  4. Code Mode 在工具少时多一层 JS 间接层，不划算；目录预算放不下的工具只能靠 `search()` 被动发现（第13章「Code Mode」）。
  5. 教学内核刻意简化：内存存储、虚拟 FS/虚拟 shell、ScriptedProvider 脚本模型、无真实流式/重试/持久化/多模态；真实系统的后台预压缩、工具列表防抖刷新、FTS 类跨会话检索等未实现（第10、14、18、28章）。
- 教程结构：第零篇 4 节前置课（0.1–0.4）+ 六篇 30 章（第1–30章）+ 附录 A–E；31 个案例（2 个 prelude + demo_01..demo_29，第30章复用 demo_29 轨迹）、31 份输出快照、12 个测试文件共 95 条断言；`mini_opencode` 17 个模块由 `index.ts` 统一导出，demos 按章节编号一一对应（使用说明、附录 B「案例索引（31 个）」、附录 D「测试清单（12 个文件 / 95 条断言）」、README）。


<!-- ===== DeerFlow ===== -->
## 0. 身份卡

- **样本名（全名+简称）**：DeerFlow（教程简称 DeerFlow；教学内核 `mini_deerflow`）。
- **仓库 / 组织**：`bytedance/deer-flow`；harness 子包 pyproject 名 `deerflow-harness`（0.1、附录 B）。
- **语言与形态**：Python；生产形态为“Harness 框架 + 可部署平台”——harness 层提供装配、中间件、工具/沙箱/技能/MCP/子代理/记忆等运行时原语，app 层为 FastAPI Gateway、路由、鉴权、渠道接入与前端（第 1、30 章）。
- **基线版本 / commit**：`8466bb9ec06b518a254625ec0c9268ad8aea7ceb`（提交时间 2026-12-24 23:07:07 +0800，标题 `fix(gateway): wait for committed run status in AgentRuns.wait() (#9715)`）；backend 版本 `2.3.0-dev`，requires-python `>=3.12`；harness 子包版本同为 `2.3.0-dev`（附录 B、附录 E.1）。注意：2.3.0-dev 是仓库源码版本，不代表 PyPI 已发布 2.3.0（附录 B）。
- **一句话定位（≤40 字）**：构建在 LangGraph 之上的 Agent Harness 与可部署服务平台，在图之上填满工程契约（第 30 章、附录 D.1 题 1）。
- **五大特色**：
  1. Harness/App 单向依赖：app 可 import deerflow，deerflow 不得反向 import app（0.1、附录 B）。
  2. 完整服务面：FastAPI Gateway + SSE + IM 渠道 + 调度任务 + 审批 + 审计（第 24、30 章）。
  3. 沙箱 Provider 抽象 + 租约 + 统一虚拟路径 `/mnt/user-data/...`，本地/Docker/AIO 多后端（第 13、30 章）。
  4. MCP 全生命周期托管：会话池、OAuth、工具路由、长任务、用户级配置（第 16、17、30 章）。
  5. 子代理运行时编排：后台委派、并发/总数/turn/超时预算、确定性验收清单、结构化结果契约（第 18–20 章）。
- **核心代价 / 短板**：
  1. 子系统多（approvals/authz/knowledge/channels/scheduler…），学习曲线陡，需按链路读源码（第 30 章）。
  2. 隔离强度与运维成本正相关：容器/远端沙箱要管理生命周期、镜像与网络（第 31 章故事 2）。
  3. 作为库嵌入成本高，依赖较重；嵌入轻量性评分低于库型框架（第 30 章）。
  4. 生产链路长：检查点持久化、run 级归属与回滚、多租户配额、事件落库均为生产必补项（第 31 章）。
  5. 教学内核 mini 是同步内存实现，无外部 provider、真实容器沙箱、多租户持久化与分布式并发，不能与生产等价（第 31 章、附录 E.1）。
- **教程结构**：第零篇 0.1–0.4 前置课；第 1 篇架构主线（第 1–5 章）；第 2 篇装配/模型/上下文（第 6–10 章）；第 3 篇工具/沙箱/技能（第 11–17 章）；第 4 篇子代理与长任务（第 18–21 章）；第 5 篇持久化/流/网关（第 22–26 章）；第 6 篇工程化/对比/求职（第 27–31 章）；附录 A–E。教学工程：32 个离线 demo、32 份确定性快照、13 个测试文件、123 个 test method、452 条 assert 断言；`mini_deerflow` 把每个子系统收敛成单文件，复刻概念命名与行为契约，不复刻真实目录结构（附录 A、附录 C）。


<!-- ===== Codex CLI ===== -->
## 0. 身份卡

- 样本名（写全名+简称）：Codex CLI（简称 Codex）；教学内核为 `mini_codex`（纯 TypeScript 复刻，第 0.4 节、README）。
- 仓库 / 组织：`openai/codex`；Rust workspace，根 `codex-rs/Cargo.toml:1` 的 `[workspace] members` 拆成上百个 crate；本地只读基线在 `../_refs/codex`，教程不在本地编译 Rust，只读源码、引行号、讲机制（第 0.1 节；OUTLINE §0）。
- 语言与形态（CLI / SDK / 平台…）：Rust 内核 + 终端编码代理 CLI；三种前端共享同一内核事件流——TUI 投影、app-server JSON-RPC 双向协议、`codex exec` 无头模式（第 26、27、28 章；README 目录结构）。
- 基线版本 / commit：`6d81c1ff938eb52a6984cbe0e7f5de7938a2c6c2`（2026-12-24 15:18:55 +0000，提交信息 `Omit extension metrics when the session has no active exporter (#70565)`，OUTLINE §0 与附录 A）。
- 一句话定位（≤40 字）：Op/Event 协议驱动、自研 Loop、纵深安全、JSONL 可回放的终端编码代理 Harness。
- 五大特色：
  1. Op 提交队列 + EventMsg 有序事件流双向分离，rollout 落 JSONL 可恢复 / fork / 区间回放（第 1、5 章）。
  2. 自研完整 Loop 握在 core，中断、压缩、审批挂起、rollout 记录按确定顺序发生，时序可控（第 3、30 章）。
  3. 纵深防御：execpolicy 前缀规则 + OS 沙箱三后端 + 审批 + Hooks + network-proxy 域名白名单（第 16、17、18、20、21、29 章）。
  4. 三前端（TUI / app-server / exec 无头）从同一 EventLog 投影，界面可剥离、断线可按 seq 重放（第 26、27、28 章）。
  5. 扩展面保守固定：核心安全面内置，扩展经 MCP、Skills、Hooks、Code Mode、多代理注册表与声明式配置接入（第 22–25、19 章）。
- 核心代价 / 短板（教程「代价 / 取舍」表述）：
  1. 沙箱后端要按 macOS / Linux / Windows 三平台适配，策略与可写根配置重，内核实现量大（第 17、30 章）。
  2. 教学版省略异步通道、背压、持久化排队、真实网络、跨进程隔离、配置热重载、线程配额等生产加固（第 1、19、25、README 已知简化）。
  3. 命令规则只覆盖 shell 工具；未命中规则兜底 prompt（升级审批）而非 allow，审批一旦被同意，写路径与出网仍要靠沙箱、网络代理兜底（第 16、29 章）。
  4. 教学摘要为确定性字符串并集去重，不按相关性淘汰旧信息；反复压缩会丢失早期上下文（第 11 章）。
  5. 读边界在教学版未限制，真实环境靠 OS 沙箱同时约束读边界；hook 子串匹配可被命令变形绕过（第 29 章残余风险）。
- 教程结构：第零篇 4 节前置课 + 六篇 31 章 + 附录 A–E；32 个离线案例（prelude 2 + demo_01..demo_30）、32 份快照、12 个测试文件 / 115 条断言；`mini_codex` 共 33 个 TS 模块 + `index.ts` 统一出口，零第三方依赖、Node >=22.6（开发 v22.23.2）、`erasableSyntaxOnly`、ESM、相对导入带 `.ts` 扩展名（README；OUTLINE §0、§2.1；附录 B、D）。
- 双轨目的：教学轨用纯 TypeScript、脚本模型、虚拟文件系统与虚拟 shell 复刻同一条链路，保证离线确定性、可逐行调试、可被测试直接驱动；真实轨只做只读精读并锚定 `codex-rs/...:行号`，用于核对机制与面试可引用事实。两轨在字段名、事件时序与治理顺序上同构，生产加固（并发通道、真实网络、进程隔离、配置热重载、线程配额等）在对应章节逐项标注为省略项（第 0.1、0.4 节；README 已知简化）。


<!-- ===== Hermes Agent ===== -->
## 0. 身份卡

- **样本名（全名+简称）**：Hermes Agent（教程标题《Hermes Agent 工程化教程：基于真实 hermes-agent 与 mini_hermes 源码对照与面试表达》；教学内核称 `mini_hermes`）。（前言、0.1）
- **仓库 / 组织**：`NousResearch/hermes-agent`，MIT 协议；与同名 Hermes 开源模型权重系列无关。官方定位原话 "the only agent with a built-in learning loop"（唯一内建学习闭环的 agent）。（0.1、outline 开篇）
- **语言与形态（CLI / SDK / 平台…）**：Python；gateway-first 长驻通用 agent 运行时，不是编码终端。五种入口：Python 库、CLI、Gateway 消息平台、ACP（编辑器 JSON-RPC）、Batch Runner；真实入口另含 cron、子代理、API 库等。（第 1 章、第 5 章、第 24 章）
- **基线版本 / commit**：main 分支，锁定 commit `9286307440b6863055f4bba3e2e643b0f7beead5`（2026-12-24 15:25:27 UTC，提交信息 `fix(desktop-rig): keep scripted steps alongside cache and fan-out scenarios`）；本机快照 `D:\日常办公\harness-tutorial\_refs\hermes-agent`，可用环境变量 `HERMES_SRC_ROOT` 覆盖。（0.1、附录 B 基线）
- **一句话定位（≤40 字）**：可长期运行、越用越懂你的学习型 agent 运行时，自带 Gateway、Cron 与自演化记忆/技能闭环。（第 30 章 3.1、outline 开篇）
- **五大特色**：
  1. **学习闭环**：有界记忆 `MEMORY.md`/`USER.md` + `memory` 工具；`session_search` 走 SQLite FTS5；任务后自写/自改 `SKILL.md`（`skill_manage`、`/learn`、后台复盘）；Curator 定期修剪、合并、归档；会话可导出 ShareGPT 轨迹。（0.4、第三篇 12–17 章）
  2. **Gateway 常驻**：长驻进程托管 25+ 消息平台适配器；统一会话路由、白名单与 DM 配对、斜杠命令、hook、mirror、cron 触发。（第 2 章、outline 特色二）
  3. **Cron 一等公民**：任务以 JSON 落盘、可挂 skill 与脚本、每次起一个全新无历史 `AIAgent`、结果投递到任意平台；不是定时跑 shell。（第 24 章、outline 特色三）
  4. **模型中立 + 多执行后端**：三种 API 模式收敛到同一内部消息格式；18+ provider、凭据池、主模型回退链；终端 7 个内建后端 + 插件注册后端。（第 8、9、19 章、outline 特色四）
  5. **为长驻与缓存设计**：Prompt 分 stable/context/volatile 三层且会话中冻结；记忆按会话开始快照注入；Anthropic 缓存断点；API 调用与工具执行可中断；迭代预算父子各自独立。（第 10、11、7 章、outline 特色五）
- **核心代价 / 短板**（第 29 章六条取舍）：
  1. 有界记忆写满时新信息进不来，超长条目压缩也救不回，靠 FTS5 跨会话检索补位。（取舍 a）
  2. 自写技能会过时、重叠、冲突，还可能夹带密钥/不可信指令；靠 Curator 状态机 + pin/lock + tar.gz 备份 + 审批/linter 兜底。（取舍 b）
  3. 长驻进程多平台并发与状态一致性成本：并发消息会交错历史，需会话键隔离 + 会话级锁 + 独立会话库 + profile 隔离。（取舍 c）
  4. 缓存友好要求 prompt 会话内冻结，与「随时注入新知识」天然冲突；持久知识等下一会话/压缩边界重建快照，临时通知走 volatile 层。（取舍 d）
  5. 无人值守审批缺口：本地后端无沙箱，隔离下沉到可插拔执行后端，审批层只挡命令不造沙箱。（取舍 e）
  6. 多平台适配成本：各平台消息能力（富文本、文件、按钮、线程、频控、撤回、编辑）差异在适配器与渲染层收口，适配器数量本身是长期维护成本。（取舍 f）
- **教程结构（几篇几章、demo/测试数、教学内核边界一句话）**：第零篇 4 节前置课（0.1–0.4）+ 六篇 31 章 + 附录 A–E；每章五段式（目标与前置 / 术语卡 / 真实源码逐段讲解 / 动手验证 / 自测题与答案）。离线案例 32 个（prelude 2 个 + demo_01..30）、确定性快照 32 份、unittest 用例 345 个（23 个文件：`test_*.py` 22 个 + `_helpers.py`）。`mini_hermes` 为 21 个模块 + `__init__.py`，约 3 900 行，零第三方依赖（`sqlite3` 自带 FTS5、标准库 `threading`/`concurrent.futures`），Python 3.12+（本机实测 3.13.16）；它保留状态机、契约与失败路径，剥掉生产级 provider 客户端、配置体系与平台适配。（前言、附录 C、附录 D、README）
