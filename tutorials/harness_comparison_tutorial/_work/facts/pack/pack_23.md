# 第 23 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 23. 一句话对照钩子（给写作章用）

- **总装**：小内核加厚宿主——三层包语义压进 mini_pi 单包，规划、安全、审批、MCP 全靠钩子与扩展外挂。
- **Loop**：双层循环 + steering/follow-up 双队列，轮间 `prepareNextTurn`、结束 `finishTurn` 双钩子。
- **工具**：prepare/execute/finalize 三段式，扩展拦截优先于宿主钩子，并行 `Promise.all` 保序。
- **规划与委派**：内核零内置，`write_todos` 闸门与 `task` 委派都以扩展工具形态补上。
- **MCP**：deferred + `tool_search` 按需激活，`mcp__server__tool` 命名，初始只暴露搜索工具。
- **协议**：手写 LF 分帧 JSONL，Transport 抽象跑 stdio/pipe/unix/tcp，网关做多会话路由与事件广播。
- **综合案例链路**：启动向上加载 AGENTS.md 拼进系统提示 → ResourceLoader 注入技能索引 → 工具经 include/exclude 筛选 → `write_todos` 登记待办、计划闸门放行写操作 → 外部数据先 `tool_search` 激活 MCP 工具再查询 → token 超阈值调 `compactMessages` 压缩 → 事件流追踪 + 快照回归。链路里真正的 Harness 核心行为只有四类：装配、循环、拦截、压缩，其余均为可插拔组成。（第29章 29.2）


<!-- ===== DeepAgents ===== -->
## 23. 一句话对照钩子（给写作章用）

- 装配：一切能力以中间件挂进 LangChain `create_agent`，自身不写循环、不做图调度。
- 存储：State / Filesystem / Composite 三层后端，虚拟 `/` 路径与真实磁盘隔离，按最长前缀路由。
- 上下文：摘要压缩 + blob 卸载 + 消息淘汰分级治理，原始历史外置到 conversation_history 可回查。
- 规划：默认不带 todo 工具，规划是 profile / 可选中间件能力，闸门可把软约束变硬约束。
- 子代理：默认 isolated 干净上下文委派、只回传结论；fork 继承父历史，0.7.37 仍 beta。
- 治理：权限首条命中、默认 allow；HITL 靠 checkpointer + `Command(resume)` 中断恢复。


<!-- ===== DSH / Cordis ===== -->
## 23. 一句话对照钩子（给写作章用）

- **总装**：根 Context 先挂 corePlugin 提供 18 个服务，再挂 builtinToolsPlugin 包装工具，Loop 只经服务契约取 llm/tools。
- **插件化**：Context 查服务、Fiber 管生命周期、effect 逆序回收，inject 按依赖图而非手工排序激活插件。
- **会话**：只追加不覆盖的事件日志是唯一事实源，投影成消息隔离存储格式与模型协议，fork 深拷贝前 N 条事件。
- **工具**：pre-execute → 审批 → execute → post-execute 四条瀑布，审批后参数快照比对防二次改参。
- **安全**：三档策略层沙箱 + 审批默认拒绝，OS 级隔离与命令语义白名单是教学版明确未做的边界。
- **生态与代价**：Profile/Bundle 数据化组装，RPC/ACP/MCP 均为接缝占位；插件化换来可替换性，代价是调用链、竞态、组合测试与供应链成本。


<!-- ===== OpenCode ===== -->
## 23. 一句话对照钩子（给写作章用）

- 事件：单总线 + 单调 seq 游标，多前端共享同一只追加日志，断线按 after 补齐。
- 协议：RPC 路由表是唯一事实来源，HTTP/SDK/嵌入式都由它派生；SSE 双事件流（实例级 + 会话级）。
- 循环：drain 推进到空闲，step 内一次模型请求，工具并发执行、有序写回；Inbox 决定输入何时可见。
- 权限：last-match-wins 规则引擎 + once/always/reject 审批，但明确不做 OS 沙箱，隔离靠外层。
- 扩展：注册表 Tool / Hook 插件 / MCP 三种扩展点，同权风险随信任边界外扩。
- 自动化：Goal 五态评审熔断 + Schedule lease 互斥定时；子代理后台跑、steer 回灌带标签结果。


<!-- ===== DeerFlow ===== -->
## 23. 一句话对照钩子（给写作章用）

- DeerFlow 是 LangGraph 之上的 Harness + 可部署平台，harness/app 单向依赖，图引擎不自研。
- 服务面最完整：FastAPI Gateway + SSE + IM 渠道 + 调度 + 审批 + 审计一体。
- 沙箱走 Provider 抽象 + 租约 + `/mnt/user-data` 虚拟路径，本地/Docker/AIO 多档。
- MCP 托管全生命周期：会话池、OAuth、工具路由、长任务、用户级配置。
- 子代理是运行时编排：后台委派、预算熔断、确定性验收清单、结构化结果契约回灌。
- 代价是子系统多、嵌入重、运维成本高；mini 内核仅复刻契约，不等价生产系统。


<!-- ===== Codex CLI ===== -->
## 23. 一句话对照钩子（给写作章用）

- 协议：Op 提交与 EventMsg 广播双向分离，事件日志是多前端唯一契约。
- 循环：自研完整 Loop 握在 core，中断 / 压缩 / 审批 / rollout 时序可控。
- 安全：execpolicy 前缀规则 + OS 沙箱三后端 + 审批 + Hooks + 网络代理五层纵深。
- 持久化：Rollout JSONL 逐条追加，可恢复、fork、区间回放、天然做评测数据集。
- 前端：TUI / app-server JSON-RPC / exec 无头共享同一事件流，界面可剥离。
- 扩展：MCP / Skills / Hooks / Code Mode / 多代理注册表，核心安全面内置、扩展走声明式配置。


<!-- ===== Hermes Agent ===== -->
## 23. 一句话对照钩子（给写作章用）

- **长驻 gateway-first**：一个内核活在 25+ 平台，会话按 session key 隔离、会话级锁串行，进程重启后从 SQLite 恢复。（第 2、4、30 章）
- **学习闭环运行时自写自修剪**：有界记忆 + FTS5 检索 + 自写 SKILL.md + Curator 归档合并 + ShareGPT 脱敏轨迹，产物全部落盘可追溯。（第三篇 12–17 章）
- **Cron 一等公民**：到点跑一次完整 agent 回合（全新无历史、技能注入、结果投递平台），不是 shell 定时；无人值守安全边界单列。（第 24、25 章）
- **模型中立**：三种 API 模式 + 18+ provider + 凭据池回退链，换模型不改循环；模式解析四级阶梯 first-match。（第 8、9 章）
- **隔离交给可插拔后端**：审批层只挡命令不造沙箱，本地后端 `isolated=False`，容器/远端后端承担路径与进程边界。（第 13、19、25 章）
- **缓存优先的长驻设计**：Prompt 三层会话内冻结，记忆走开始快照，临时通知走 volatile 临时层，缓存断点落在稳定前缀。（第 10、11 章）
