# 附录

## 附录 A　按 Harness 组成分组的术语表

Loop 与总装。

| 术语 | 一句话解释 |
| Harness | 模型之外的运行时系统：循环、工具、上下文、记忆、扩展、协议与安全 |
| StreamFn | 统一模型适配接口，返回流式事件 |
| Agent Loop | 反复调模型、执行工具、回灌结果的双层循环 |
| steering 与 follow-up | 运行中插话与结束后追问两个消息队列 |
| agent_settled | 宿主层结束信号，所有 prompt 路径都会广播 |
| 截断保护 | stopReason 为 length 时拒绝执行整批工具调用 |
| terminate | 工具结果标记，整批为真时结束循环 |

上下文与记忆。

| 术语 | 一句话解释 |
| reserveTokens | 压缩预留，默认 16384 |
| 检查点摘要 | 结构化保存目标、已完成、决定与下一步的摘要 |
| 项目记忆 | AGENTS.md 等文件中的长期项目约定 |
| 会话树 | SessionManager 用 parentId 组织的可回放条目树 |
| 长期记忆 | 跨会话保留、需要额外存储与检索的事实 |
| 技能（Skill） | skills/<name>/SKILL.md 中的可复用方法，按需加载 |

工具、MCP 与扩展。

| 术语 | 一句话解释 |
| 工具声明 | name、description、parameters 三要素 |
| 工作区 | 文件工具允许访问的根目录 |
| tool_filter | 按 include 与 exclude 通配模式筛选可见工具 |
| MCP | 用统一协议把外部工具与资源暴露给模型 |
| deferred 暴露 | 工具先不声明，由 tool_search 搜索激活后调用 |
| ExtensionAPI | on、registerTool、registerCommand、appendEntry 四个入口 |
| diagnostics | 资源与扩展出错时的结构化记录，不中断主流程 |

协议与运行。

| 术语 | 一句话解释 |
| JSONL | 每行一条 JSON 的文本协议，以 LF 分帧 |
| Transport | send、onLine、onClose、close 四个方法的传输抽象 |
| RPC 回执 | prompt 先返回 started，再用事件推送进度 |
| 网关 | 多客户端到多会话 Agent 的本地 Socket 路由服务 |
| 快照测试 | demo 输出与预期文件逐字比较的回归测试 |
| 审批（HITL） | 高风险工具执行前等待人工放行或拒绝 |

## 附录 B　常见报错排查表

| 现象 | 可能原因 | 解决 |
| 报 unknown option --experimental-strip-types | Node 版本低于 22 | 安装 Node 22 或更高版本 |
| 无法识别 npm 命令 | 终端未刷新或执行策略限制 | 重开终端或使用 npm.cmd |
| Cannot find module | 不在工程目录或 import 漏写 .ts 后缀 | 切换到工程根目录并补全后缀 |
| 类型报错 string 不能赋值给 string 或 undefined | strict 下可选值未收窄 | 用 if、?? 或 ?. 处理 |
| 类型报错 enum 或参数属性不允许 | erasableSyntaxOnly 禁止不可擦除语法 | 改用联合类型与显式字段 |
| demo 快照不一致 | 源码或剧本改动导致输出变化 | 有意则 npm run run:all 刷新快照 |
| MCP 请求超时 | 子进程启动失败、服务未响应或超时太短 | 查看 stderr 输出并调大 requestTimeoutMs |
| MCP 进程启动失败 | command 或 args 路径错误 | 检查可执行文件路径；演示用 process.execPath |
| 规划扩展没有拦截 write | 未加载扩展或 event 字段名不匹配 | 看 runner.diagnostics；确认 tool_call 处理器已注册 |
| 技能不出现 | 目录缺少 SKILL.md 或文件名大小写不对 | 补齐文件并检查 diagnostics |
| 修改扩展后行为没变 | ESM 模块缓存 | 使用 loadExtensionFromFile 重新加载带时间戳的 URL |
| 生成 Word 报 PermissionError | 目标 docx 正被 Word 占用 | 关闭 Word 后重跑，脚本会改存备用文件名 |

## 附录 C　命令速查

| 命令 | 作用 | 预期结果 |
| npm install | 安装 typescript 与 @types/node | 生成 node_modules |
| npm run typecheck | 只做类型检查 | 无输出即通过 |
| npm run test | 运行全部测试 | 输出 # tests 101 与 # pass 101 |
| npm run check | 类型检查加测试 | 无类型错误且 101 项通过 |
| npm run demo:01 到 demo:14 | 运行单个 demo | 输出与对应快照一致 |
| npm run run:all | 运行 14 个 demo 并刷新快照 | 写出 14 个文件共 191 行 |
| npm run cli -- chat | 启动交互对话 | 出现 you> 提示，exit 退出 |
| npm run cli -- rpc | 启动 stdio RPC 服务端 | 无输出，等待 JSONL 命令 |
| npm run cli -- rpc-socket | 启动本地 Socket 服务端 | 首行输出 LISTEN 加地址 |
| node --experimental-strip-types --disable-warning=ExperimentalWarning --test tests/mcp.test.ts | 单跑 MCP 测试 | 5 项通过 |
| python word/build_word.py | 重新生成 Word 讲义 | 打印生成路径与内容文件数 |

## 附录 D　14 个 demo 全解与完整代码

demo 01 到 09 分别覆盖 Loop、工具钩子、截断保护、消息队列、扩展、资源加载、stdio RPC、Socket RPC 与网关；demo 10 到 14 是 v2 新增的上下文压缩、项目记忆、工具筛选、任务规划扩展与 MCP 桥接。每个 demo 都导出 run(log) 并由 run_all 收集输出做快照。

{{include:demos/01_loop.ts}}

{{include:demos/02_tool_hooks.ts}}

{{include:demos/03_truncation.ts}}

{{include:demos/04_queues.ts}}

{{include:demos/05_extensions.ts}}

{{include:demos/06_resources.ts}}

{{include:demos/07_rpc_stdio.ts}}

{{include:demos/08_rpc_socket.ts}}

{{include:demos/09_gateway.ts}}

{{include:demos/10_compaction.ts}}

{{include:demos/11_memory.ts}}

{{include:demos/12_tool_filter.ts}}

{{include:demos/13_planning.ts}}

{{include:demos/14_mcp.ts}}

{{include:demos/run_all.ts}}

## 附录 E　面试 50 题

| 编号 | 问题 | 答题要点 |
| 1 | 什么是 Harness | 模型之外的运行时：循环、工具、上下文、记忆、扩展、协议与安全 |
| 2 | 模型与 Harness 如何分工 | 模型理解与生成，Harness 执行、状态、安全与协议 |
| 3 | PI 三层包是什么 | pi-ai 模型适配、pi-agent 循环、coding-agent 宿主 |
| 4 | Loop 为什么双层 | 内层工具与 steering，外层 follow-up 与结束条件 |
| 5 | steering 与 follow-up 区别 | steering 下一轮前插入，follow-up 本轮结束时再开一轮 |
| 6 | abort 后发生什么 | 当前输出中断，返回 aborted 并广播收尾事件 |
| 7 | 参数校验失败如何处理 | 转 isError 工具结果回灌给模型自愈 |
| 8 | 工具抛异常怎么办 | 捕获为 isError 结果，循环不崩溃 |
| 9 | 并行执行如何保序 | Promise.all 按调用顺序返回结果再转消息 |
| 10 | 何时整批串行 | 批内任一工具声明 sequential |
| 11 | terminate 语义 | 整批结果全为真时不再请求模型 |
| 12 | 截断保护 | stopReason 为 length 时整批拒绝并提示重发 |
| 13 | maxTurns 作用 | 防止工具调用死循环与费用失控 |
| 14 | 运行中再 prompt 会怎样 | 并发保护直接抛错，改用 steer、followUp 或 abort |
| 15 | agent_settled 作用 | 所有 prompt 路径结束后广播，供 RPC 判空闲 |
| 16 | 消息有哪四种角色 | system、user、assistant、toolResult |
| 17 | assistant content 为什么是数组 | 可同时包含思考、文本与多个工具调用 |
| 18 | 工具结果如何配对 | 通过 toolCallId |
| 19 | StopReason 四种值 | stop、length、error、aborted |
| 20 | Usage 包含什么 | 输入、输出、缓存读写、总 token 与成本 |
| 21 | 压缩触发条件 | 上下文 token 大于 contextWindow 减 reserveTokens |
| 22 | 为什么保留 16384 | 给模型输出留空间，避免没有输出额度 |
| 23 | 切点为什么对齐 user | 避免拆开一轮工具调用与结果 |
| 24 | 摘要失败怎么办 | 返回 summary_failed 并保留原历史 |
| 25 | 工具输出如何保护上下文 | 单行截断、分页读取、头部或尾部截断并说明 |
| 26 | 为什么系统提示保持稳定 | 提示缓存命中，避免模型困惑 |
| 27 | PI 有内置规划器吗 | 没有 plan mode 与子智能体，靠提示与扩展 |
| 28 | 规划扩展如何实现 | write_todos 工具加 tool_call 计划闸门加 appendEntry |
| 29 | 委派如何隔离上下文 | 子 Agent 独立消息列表，只返回最终文本 |
| 30 | 项目记忆加载顺序 | 从 cwd 向上扫描，每个目录按候选顺序取第一个 |
| 31 | AGENTS.override 优先级 | 同目录存在 override 时忽略普通文件 |
| 32 | 记忆为何按真实路径去重 | 避免 worktree 或符号链接重复注入 |
| 33 | SessionManager 解决什么 | 会话持久化、树形分叉、压缩条目与恢复 |
| 34 | Skill 与 Memory 区别 | 技能是可复用方法按需加载，记忆是长期约定每次注入 |
| 35 | 默认工具有哪些 | read、write、edit、bash |
| 36 | read 如何防大文件 | 单行截断加 offset 与 limit 分页 |
| 37 | edit 为什么要求唯一匹配 | 防止误改多处，找不到或多处都报错 |
| 38 | 工作区越界如何拒绝 | resolveInWorkspace 比较相对路径 |
| 39 | 工具筛选优先级 | exclude 高于 include |
| 40 | MCP 四种暴露方式 | direct、deferred、codemode、hidden |
| 41 | MCP 工具如何命名 | mcp__server__tool |
| 42 | deferred 如何生效 | tool_search 匹配后 activate，下一轮声明工具 |
| 43 | stdio MCP 如何处理半包 | StringDecoder 加按行缓冲 |
| 44 | 请求超时与关闭怎么处理 | 定时器拒绝并从 pending 删除，关闭时拒绝全部挂起请求 |
| 45 | 扩展四个入口 | on、registerTool、registerCommand、appendEntry |
| 46 | 扩展抛错怎么隔离 | 包装捕获写 diagnostics 并返回 undefined |
| 47 | 热加载如何绕过缓存 | 动态 import URL 追加时间戳查询参数 |
| 48 | RPC 长任务如何回执 | 先回 started，再用事件流推送，以 agent_settled 结束 |
| 49 | JSONL 为什么不用 readline | U+2028 与 U+2029 会被误当换行 |
| 50 | 网关如何隔离会话 | 每会话独立 Agent 与订阅者集合，命令单播事件广播 |