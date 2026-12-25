# 附录 C　版本基线与事实口径总表

> 本附录汇总七样本的版本基线、教学工程验收规模，以及教程写作中遇到的文档口径与锁定源码口径冲突条目。全书正文引用事实时，先回本表核对基线与口径，再进入对应章节。

## ① 七样本版本基线表

| 样本 | 仓库 / 基线 | 语言 | 教学内核 | 教程规模（demo / 测试 / 快照） |
| --- | --- | --- | --- | --- |
| PI | earendil-works/pi（pi-mono 单仓多包）；教程未锁定 commit，教学工程自身版本 1.0.0 | TypeScript（Node.js 22+，零运行时依赖） | mini_pi | 14 个 demo；101 项测试、15 个 node:test 文件；快照共 191 行 |
| DeepAgents | deepagents==0.7.37，LangChain 1.7.1、LangGraph 1.3.5；未锁定 git commit | Python 3.13，纯标准库、同步函数 | mini_deepagents | 16 个 demo + 1 个 capstone（17 个脚本）；63 项 pytest、5 个测试文件；17 份快照 |
| DSH / Cordis | @deepseek-ai/dsh rc 系列（主包 0.3.0-rc.4、base 0.0.1-rc.1、web-app 0.0.1-rc.1）；未锁定 commit，peer 依赖 @deepseek-ai/cordis ^4.0.1-rc.1 | TypeScript ESM，零第三方依赖，engines.node >=22.6.0 | mini_dsh | 16 个独立 demo + 1 个 Capstone；49 项 node:test 测试全过；17 份快照 check 全过 |
| OpenCode | sst/opencode；Bun 1.3 monorepo，legacy packages/opencode 与 V2 packages/core 两代并存；未锁定 commit | TypeScript，零依赖复刻，engines.node >=22.6.0 | mini_opencode | 31 个案例（2 个 prelude + demo_01..29）；12 个测试文件、95 条断言；31 份案例快照 |
| DeerFlow | bytedance/deer-flow @ 8466bb9ec06b518a254625ec0c9268ad8aea7ceb；backend 2.3.0-dev，requires-python >=3.12 | Python，mini 仅用标准库 | mini_deerflow | 32 个离线 demo；13 个测试文件、123 个测试方法、452 条断言；32 份 deerflow-snapshot 快照 |
| Codex CLI | openai/codex @ 6d81c1ff938eb52a6984cbe0e7f5de7938a2c6c2；Rust workspace，教程只读源码、不在本地编译 Rust | Rust 内核；教学内核为纯 TypeScript 复刻，Node >=22.6 | mini_codex | 32 个离线案例（prelude 2 + demo_01..30）；12 个测试文件、115 条断言；32 份快照 |
| Hermes Agent | NousResearch/hermes-agent @ 9286307440b6863055f4bba3e2e643b0f7beead5；MIT 协议，与同名模型权重系列无关 | Python 3.12+（本机实测 3.13.16），零第三方依赖 | mini_hermes | 32 个离线案例（prelude 2 + demo_01..30）；unittest 345 个用例、23 个文件；32 份确定性快照 |

读这张表先分清三类数字：demo 或案例数是教学工程里可运行脚本的个数，快照数是存为基线、可逐字或逐字节比对的输出份数，测试与断言数是回归校验的覆盖规模。三类数字都只描述对应的 mini 教学内核，不能与真实仓库的源码文件数、代码行数混算；表中“未锁定 commit”的样本，其基线以教程事实卡和参考包声明为准，写作时不补记忆中的版本号。

## ② 口径冲突总表

下表把七份教程明确标出的“文档 / 旧说法 vs 锁定源码 / 教学实现”差异压缩登记；同类条目已合并，裁定原则为冲突时两写并注明以谁为准。

| 样本 | 文档口径 | 锁定源码口径 | 以谁为准 |
| --- | --- | --- | --- |
| PI | 流式事件按文件头注释合并为 5 类 | 源码联合类型与正文列 6 类：start、text_delta、thinking_delta、toolcall_end、done、error | 以源码 6 类为准 |
| PI | README 易读为自带 plan mode 与 sub-agents | 内核无内置规划器与子智能体，靠系统提示与扩展 / 包实现 | 以源码为准 |
| PI | demo 中出现 reserveTokens 20、keepRecentMessages 2 | 默认 reserveTokens 16384、keepRecentMessages 4，演示值为覆盖值 | 以源码默认值为准 |
| PI | MCP 暴露方式易写全 direct/deferred/codemode/hidden 四种 | 教学类型只有 direct/deferred/hidden，codemode 明确不实现 | 以教学类型为准 |
| PI | 遥测、evals、会话持久化、多模态图片块易被算作内核能力 | 这些属真实 PI 外围模块，教学仅留对应抽象或完全不复刻 | 以教学边界为准 |
| DeepAgents | 常见误解为 DeepAgents 自研模型循环 | 组装中间件栈后调用 LangChain create_agent，底层由 LangGraph 图执行 | 以源码为准 |
| DeepAgents | 直觉以为框架自带规划工具 write_todos | 0.7.37 主栈无 TodoListMiddleware，默认工具无 write_todos | 以源码为准 |
| DeepAgents | libs/code 大量 MCP 代码易读为 SDK 自带 MCP | 核心无 MCP 服务器管理器，SDK 经普通工具接入，CLI/deploy 侧注册 | 以源码为准 |
| DeepAgents | 误解摘要会删改本次结果消息 | 压缩只作用于下一次模型请求，本次返回原始完整消息 | 以源码为准 |
| DeepAgents | 易以为父审批与权限被子代理自动继承 | 权限首条命中；子代理须在自己规格显式配置 interrupt_on，空规则表兜底 allow | 以源码为准 |
| DeepAgents | 教学规则摘要直接替换状态消息 | 真实版调用摘要模型并保留回放事件，回放细节不可从 mini 迁移到生产 | 两写，mini 边界为准 |
| DSH | 旧版把原始 call.arguments 传给审批与执行 | 本版传 pre-execute 改写后的最终 payload.args，避免“批 A 执 B” | 以当前源码为准 |
| DSH | 旧 compact 只筛 user 消息，上一轮摘要被丢弃、信息逐轮衰减 | 本版把已有摘要消息并入新摘要 | 以本版 compact 为准 |
| DSH | 文档易称 retained 字段已回灌上下文 | compact 返回 retained，但 AgentLoop 只消费 summary，retained 未接线 | 按教学演示字段处理 |
| DSH | 直觉上 ProfileLoader 挂载失败应事务回滚 | 源码无事务回滚，中途失败时已挂项仍激活，调用方需自行逆序 dispose | 以源码为准 |
| DSH | 早期路径只做 startsWith 校验，可被 ../ 与异前缀绕过 | 本版用 posix.resolve/relative 修复；符号链接 realpath、大小写不敏感 FS 仍未覆盖 | 策略层已落地，OS 级隔离未做 |
| DSH | 教程叙述易把 Plan 闸门、RPC 桥接、MCP 握手、完整 Skill 渐进披露当成品 | 闸门未接线；RPCGateway、MCPClientService 只是接缝形状；Skill 缺目录块、frontmatter 校验与去重 | 以教学占位为准 |
| DSH | 教程未在正文锁定 commit，真实包为 rc 系列且 Node 版本要求更高 | mini_dsh engines.node >=22.6.0、零依赖可离线 | 以 reference_packages 与 package.json 声明为准 |
| OpenCode | 真实 protocol 为 18 组 endpoint | 教学内核只注册 17 个方法，属 18 组接口的最小子集 | 以教学内核为准 |
| OpenCode | 内置工具计数一处写 13 个、一处写 14 个原生工具 | 注册表快照 18 个：14 原生（含 execute）+ 4 个 Code Mode 工具 | 以注册表 18 为准 |
| OpenCode | 真实支持 stdio 加 HTTP/SSE，持久化用 SQLite WAL | 教学仅 spawn stdio 子进程，存储为内存 Map 加可选 JSON journal | 以教学实现为准 |
| OpenCode | 真实 always 规则写 SQLite 并可分域，模型目录来自 models.dev | 教学 saved 为内存数组；MODELS_SNAPSHOT 内嵌 4 provider 6 模型，网络回退被跳过 | 以教学为准 |
| OpenCode | 真实 Code Mode 基于 acorn 解释器，前端为 SolidJS/React | 教学用 Node vm 模块，前端为事件流加教学渲染器 | 以教学为准 |
| OpenCode | 子代理深度与技能发现路径叙述口径偶有出入 | depth 默认 1；技能路径正则两处口径一致 | 两写并标注一致项 |
| DeerFlow | 易把 Last-Event-ID 与 after_seq 当成同一断线游标 | 真实桥接层只认 Last-Event-ID，after_seq 属存储层分页，两层不做取大值合并；mini 在入口合并 | 以真实分层为准 |
| DeerFlow | 沙箱 max_active 类默认 8，AppConfig 配置口径为 4（demo_13 显式设 2） | 两处数值不同，写作须标明是类默认还是配置值 | 两写，注明取值来源 |
| DeerFlow | 口语易把 max_turns 说成图递归上限 | max_turns 是代理级回合策略，须经 turn_budget 按装配链节点数换算 recursion_limit | 以源码换算为准 |
| DeerFlow | 文档暗示客户端 configurable 键可重配检查点模式 | 模式进程启动后冻结，冻结后内部注入键或 app config 必须匹配，违例 fail-closed | 以源码为准 |
| DeerFlow | mini 易被说成向量记忆、自研图引擎 | mini 用词项重叠打分、自实现极简 StateGraph；真实后端才可插拔向量检索，整体跑在 LangGraph 之上 | 不可混写 |
| DeerFlow | 易读为审批不可用时放行，2.3.0 已在 PyPI 发布 | 审批服务异常统一 fail-closed 走拒绝回执；2.3.0-dev 是仓库源码版本，不代表发行版 API | 以源码与附录 B 为准 |
| Codex CLI | 教学 on-failure 直接映射为 auto | 真实 OnRequest 语义为先执行、失败或越权再升级询问 | 两写分列，面试不混背 |
| Codex CLI | README 写 100+ 条、OUTLINE 写 90+ 条断言 | 附录 D 分文件计数合计 115 条 | 以 115 为准 |
| Codex CLI | 教学 executeBatch 易被读成 loop 并发执行 | loop 逐个 await，并发只在真实 parallel.rs 的 tokio 任务中实现 | 教学批次不接 loop |
| Codex CLI | 易把本地工具门禁套到教学 MCP 调用、把能力宣告当成可审批 | 教学 MCP 处理器直接 callTool、无审批门禁；capabilities.approvals=true 仅能力宣告，无 resolve 方法 | 以教学为准 |
| Codex CLI | 教学为 checkWrite/checkRead 路径判定、node:vm 同进程 | 真实为 OS 内核强制隔离（Seatbelt/Landlock+bwrap/受限令牌）、独立 gRPC 沙箱进程 | 以教学边界为准 |
| Codex CLI | 教学按数组切片折叠、80 字符截断、通配符只匹配一级子域 | 真实有成对保留与 pending 保护、1 MiB 字节上限、**.domain 与单字节匹配 | 按版本分列 |
| Codex CLI | 教学配置加载后固定、子代理消息板只内存追加 | 真实维护配置层栈并支持热重载与分层合并；消息板按会话保存并由 send_input 投递 | 以教学为准 |
| Hermes | 文档列记忆工具动作为 add/replace/remove | 源码还含 patch 与批量 operations；mini 实现 add/replace/patch/remove | 两写，注明 mini 集合 |
| Hermes | 文档与 AGENTS.md 写 max_turns 默认 500 | 源码未配置即走不限；mini 为教学取 500 | 两写，注明 mini 取值 |
| Hermes | 子代理 delegation.max_iterations 文档写默认 50 | 锁定源码 resolve_turn_limit 未配置即不限；mini 取 50。它与主循环的 agent.max_turns 是两个参数，不可合并引用 | 两写，参数名分开写 |
| Hermes | 文档称 context_engine.py、skill_commands.py、runtime_provider.py 等文件 | 源码为 context_engine 包；技能命令散在 cli_commands_mixin 等文件；实时解析在 agent_init 与 provider_registry | 按真实文件锚定 |
| Hermes | 文档称回调为 8 类 | run_agent.py 实有 20+ 回调形参，按职责归并为 8 类 CALLBACK_KINDS | 说明归并口径，平台专用形参不计 |
| Hermes | 易把 50% 与 85% 混为同一个压缩阈值 | 0.50 为预检确认值；85% 属 Gateway hygiene 侧配置 | 分别引用，不合并 |
| Hermes | 文档并列 7 种终端后端、tools/ 下三个审批文件 | 内建 7 个后端（含 device）加插件注册；审批门面在 tools/，实现在 approval/ 包 | 按真实结构写 |

## ③ 全书引用规则

第一，全部事实以七份已交付教程及其锁定基线为准：有 commit 的样本以 commit 对应源码为准，未锁 commit 的样本以教程事实卡与参考包声明为准；回到正文引用某条事实时，先在本表确认基线，再查对应章节的出处标注。第二，文档口径与源码口径冲突时，正文按“文档口径：……；源码口径：……；以谁为准”两写，不在正文里只保留一方说法；冲突条目在②号总表中可按样本检索到原文裁定。第三，数字、阈值、默认值、函数名、文件名必须与教程一致；教程未涉及的机制写“教程未涉及”，不用外部推测补齐，也不把真实系统的能力安到教学内核上。第四，版本号与包名属于源码基线，不等同于 PyPI 或 npm 已发行版本；教学内核规模（demo、测试、断言、快照数）只描述对应 mini 工程，不与真实生产代码规模混算。第五，遇到教程内部前后叙述不一致（如测试断言条数、工具计数、事件分类数），以附录或注册表快照等可核对的口径为准，并在正文标注裁定理由。

**一句话规则**：引用只认锁定源码与教程事实，冲突两写、以源码为准，缺证不补、跨版本不混。
