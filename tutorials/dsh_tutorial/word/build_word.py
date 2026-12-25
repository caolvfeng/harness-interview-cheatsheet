from pathlib import Path
import re

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from chapter_extras import EXTRAS

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'mini_dsh'
OUT = ROOT / 'DeepSeek_Harness_工程化教程_基于真实DSH与mini_dsh源码.docx'

CHAPTERS = [
    {
        'part': '第零篇 前置课',
        'title': '0.1 运行环境：Node、pnpm 与真实 DSH 的版本边界',
        'refs': [('package.json', [])],
        'points': [
            '真实 DSH 是 TypeScript Agent Harness，不是模型权重；它负责把模型、工具、会话、沙箱和界面组装成可运行 Agent。',
            '官方 npm 包声明了更高的 Node 版本要求，因此本机 Node 22 不直接运行真实 DSH，但可以运行零依赖教学内核。',
            'mini_dsh 使用 Node 内置 TypeScript 类型剥离和 node:test，避免安装框架、模型 SDK 或第三方测试库。',
            '学习时先把真实 DSH 的工程边界看清楚，再用可运行的最小实现解释机制，避免把命令行操作误当成架构原理。',
        ],
        'verify': '执行 node --test tests/*.test.mjs，确认零依赖内核在当前 Node 环境中可运行。',
    },
    {
        'part': '第零篇 前置课',
        'title': '0.2 TypeScript 与 Cordis 最小语法',
        'refs': [('types.ts', []), ('utils.ts', [])],
        'points': [
            'TypeScript 接口只在编译或类型检查阶段存在，运行时真正保留下来的是对象、函数和字符串形式的服务名。',
            'Plugin、ToolDefinition、SessionEvent、LLMResponse 等类型定义了组件之间的契约，降低了插件之间的隐式耦合。',
            '工具函数 createId 让教学输出可重复，避免随机 UUID 导致快照每次都变化。',
            '零基础阅读源码时先区分类型注解和运行时语句，再追踪对象如何被创建、传递和释放。',
        ],
        'verify': '打开 types.ts，逐一指出 ToolCall、ToolDefinition、SessionEvent 分别在哪个运行时环节被使用。',
    },
    {
        'part': '第零篇 前置课',
        'title': '0.3 Agent Loop 与事件直觉',
        'refs': [('events.ts', [])],
        'points': [
            'Agent 的核心不是一次模型调用，而是“模型响应、工具执行、再次请求”的持续循环。',
            '事件让插件可以在不修改主流程的情况下观察、包装、短路或并行处理某个环节。',
            'waterfall 的 next 函数表达责任传递：策略插件可以修改输入后继续，也可以不调用 next 直接拦截。',
            'emit、parallel、serial、bail 的差异决定了调用方是否等待、是否有返回值以及何时停止。',
        ],
        'verify': '自己写出一个 pre-execute 监听器，分别实现放行、改写参数和拒绝调用三种行为。',
    },
    {
        'part': '第零篇 前置课',
        'title': '0.4 DSH 仓库地图与 Harness 组成总图',
        'refs': [('runtime.ts', []), ('index.ts', [])],
        'points': [
            'Harness 组成包括 Loop、上下文、工具、MCP、Skill、记忆、任务规划、沙箱、审批、子代理、协议和可观测。',
            'runtime.ts 把这些服务放入同一套插件运行时，index.ts 统一导出，便于外部按需导入。',
            '真实 DSH 的 package 名称只是代码组织方式；学习主线必须回到组件职责和数据流。',
            '后续章节按 Harness 组件展开，而不是按目录名机械介绍。',
        ],
        'verify': '不看目录，默写出至少十个 Harness 组件，并说明它们服务的运行时问题。',
    },
    {
        'part': '第一篇 插件化机制与代价',
        'title': '1 DSH 定位：为什么一切皆插件',
        'refs': [('runtime.ts', ['createMiniDsh']), ('events.ts', ['EventBus'])],
        'points': [
            '插件化不是把文件放进 plugins 目录，而是运行时通过 Context 暴露服务、通过事件扩展流程、通过 Fiber 回收资源。',
            '模型、工具、会话、沙箱、Shell、子代理和 UI 都依赖稳定服务契约，因此替换实现时不需要改 Agent Loop。',
            'DSH 的能力来自服务注册、依赖解析、事件分发和生命周期管理的组合，而不是某个特殊关键字。',
            '插件化把编译期写死的调用关系换成运行时组装，因此同时带来灵活性和复杂度。',
        ],
        'verify': '用一句话解释“为什么替换 Shell Provider 后，主循环和工具消费者可以不改”。',
    },
    {
        'part': '第一篇 插件化机制',
        'title': '2 Context、Service 与 Fiber',
        'refs': [('context.ts', ['Context']), ('fiber.ts', ['Fiber'])],
        'points': [
            'Context 是插件访问能力的入口，提供 get、provide、effect、plugin 和事件分发方法。',
            'Service 通过稳定名称暴露能力，消费者只依赖名称和接口，不导入具体 Provider 类。',
            'Fiber 记录一次插件挂载的状态、配置、副作用和清理函数，是插件实例的运行时载体。',
            '子 Context 保留作用域，同时通过根服务注册表支持同级插件之间的能力发现。',
        ],
        'verify': '在调试器或日志中追踪一次 plugin 调用，指出 Fiber 状态如何从 PENDING 进入 ACTIVE。',
    },
    {
        'part': '第一篇 插件化机制',
        'title': '3 inject、provide 与 effect',
        'refs': [('context.ts', ['provide', 'plugin']), ('fiber.ts', ['effect', 'dispose'])],
        'points': [
            'inject 声明依赖后，插件在依赖未就绪时保持等待，启动顺序由依赖图决定，而不是手工排序。',
            'provide 将服务放入根注册表并发布 service:provided 事件，等待中的插件因此可以继续执行。',
            'effect 统一管理监听器、定时器、服务注册和外部资源，返回的 disposer 支持精确卸载。',
            'Fiber 卸载时按相反顺序执行清理函数，避免资源残留和旧监听器继续响应事件。',
        ],
        'verify': '故意先挂载消费者再挂载提供者，观察依赖等待和服务就绪后的激活过程。',
    },
    {
        'part': '第一篇 插件化机制',
        'title': '4 Definition、Provider、Consumer：能力接缝',
        'refs': [('shell.ts', ['ShellService', 'VirtualShellProvider']), ('builtins.ts', ['builtinToolsPlugin'])],
        'points': [
            'Definition 定义稳定接口，Provider 提供具体实现，Consumer 只通过接口使用能力。',
            'ShellService 是独占型服务，同一时刻只允许一个 Shell Executor 活跃。',
            'VirtualShellProvider 基于虚拟 FS 执行命令，避免教学案例启动真实进程。',
            '工具插件是 Consumer：它把底层服务包装成模型可见的工具，但不关心命令最终在哪里执行。',
        ],
        'verify': '替换两个 Shell Provider，验证同一套 execute 接口可以返回不同结果。',
    },
    {
        'part': '第一篇 插件化机制',
        'title': '5 事件、Hook、Profile 与 Bundle 的组装代价',
        'refs': [('profile.ts', ['ProfileLoader']), ('events.ts', ['EventBus'])],
        'points': [
            'Profile 用数据化条目描述插件树，Bundle 把配置和可执行代码一起分发。',
            '配置层可以启用、禁用或替换插件，但覆盖顺序和整行替换规则会增加排查难度。',
            'Hook 适合审计、审批、治理和第三方兼容，不适合承载所有业务逻辑。',
            '插件化的代价包括调用链变长、生命周期竞态、版本契约、测试组合和供应链风险。',
        ],
        'verify': '列出插件化在运行时、认知、工程、运维、安全和组织协作上的七类成本。',
    },
    {
        'part': '第二篇 核心运行脊柱',
        'title': '6 Session 事件溯源',
        'refs': [('session.ts', ['Session', 'SessionRegistry'])],
        'points': [
            'SessionEvent 只追加、不覆盖，因此可以完整重建模型曾看到的上下文。',
            'deriveMessages 把事件投影成消息数组，隔离了存储格式和模型接口。',
            'fork 复制指定数量的事件，并通过结构化克隆避免父子会话共享可变对象。',
            '压缩事件之后，投影结果以历史摘要加后续事件的方式重新生成。',
        ],
        'verify': '构造包含工具调用和压缩事件的会话，检查 deriveMessages 的角色顺序。',
    },
    {
        'part': '第二篇 核心运行脊柱',
        'title': '7 System Prompt 与工具 Schema',
        'refs': [('prompt.ts', ['SystemPromptService'])],
        'points': [
            '系统提示词由多个片段组成，优先级决定渲染顺序，变量插值让工作目录和模型信息可动态注入。',
            '工具 Schema 描述名称、说明和参数结构，模型据此选择工具并生成参数。',
            '提示词片段和工具注册都应是可逆副作用，插件卸载后自动消失。',
            '把所有说明长期塞进上下文会浪费 token，Skill 与提示词片段需要按预算区分。',
        ],
        'verify': '注册两个提示词片段，改变优先级和变量，检查渲染结果。',
    },
    {
        'part': '第二篇 核心运行脊柱',
        'title': '8 Tool Registry 与执行管线',
        'refs': [('tools.ts', ['ToolRegistryService'])],
        'points': [
            '工具注册表维护名称和工具定义，重复注册同名工具会快速失败。',
            'pre-execute 处理权限、审计和参数改写；execute 负责调用工具；post-execute 可改写结果。',
            '审批服务在工具执行前请求确认，拒绝时工具主体不会运行。',
            '错误结果被标准化为 isError，保证 Loop 能把失败作为下一轮模型上下文。',
        ],
        'verify': '分别测试正常工具、缺失工具、审批拒绝和 Hook 改写结果。',
    },
    {
        'part': '第二篇 核心运行脊柱',
        'title': '9 Agent Loop：运行脊柱',
        'refs': [('loop.ts', ['AgentLoop'])],
        'points': [
            'Loop 先记录用户输入和系统上下文，再进入模型请求与工具执行循环。',
            '每次助手响应都追加事件；存在工具调用时逐个记录 call 和 result，然后再次请求模型。',
            '没有工具调用时轮次结束，达到最大迭代次数时强制停止，避免无限循环。',
            'Loop 不直接实现模型或工具，只负责编排，因此组件可以独立替换。',
        ],
        'verify': '运行 demo_11，核对事件顺序和最终响应。',
    },
    {
        'part': '第二篇 核心运行脊柱',
        'title': '10 LLM 多供应商适配',
        'refs': [('llm.ts', ['LLMService', 'ScriptedLLMProvider'])],
        'points': [
            'LLMService 管理 Provider 和默认模型选择，Loop 只调用 complete 接口。',
            'ScriptedLLMProvider 用确定性脚本模拟模型响应，离线即可覆盖工具调用和最终回答。',
            '新增供应商时只需注册符合接口的 Provider，不需要修改 Agent Loop。',
            '模型治理还包括超时、重试、用量统计、凭据解析和请求目的声明。',
        ],
        'verify': '注册两个 Provider，分别指定模型完成调用，再切换默认 Provider。',
    },
    {
        'part': '第三篇 执行环境与安全',
        'title': '11 文件系统插件',
        'refs': [('fs.ts', ['VirtualFS'])],
        'points': [
            'VirtualFS 不直接信任写入请求，所有读写先经过 SandboxService。',
            '文件记录包含路径、内容和修改时间，列表通过前缀过滤实现。',
            '替换沙箱策略即可改变文件系统、Shell 和编辑器的写入边界。',
            '教学版使用内存文件系统，避免示例误改用户真实文件。',
        ],
        'verify': '在 workspace 内写入文件，再尝试写入工作区外路径，检查错误差异。',
    },
    {
        'part': '第三篇 执行环境与安全',
        'title': '12 Shell、Subprocess 与 PTY',
        'refs': [('shell.ts', ['ShellService', 'TerminalService', 'VirtualShellProvider'])],
        'points': [
            'ShellService 把命令字符串交给统一 Executor，返回标准输出、错误输出和退出码。',
            'VirtualShellProvider 支持 pwd、echo、ls、cat 等安全命令，未知命令返回 127。',
            'TerminalService 模拟 PTY 会话，保留逐行输入。',
            '真实 DSH 可把同一接口接到本地进程、沙箱或远程执行环境。',
        ],
        'verify': '运行 demo_13，确认文件、Shell 和终端输出一致。',
    },
    {
        'part': '第三篇 执行环境与安全',
        'title': '13 Sandbox 三档权限',
        'refs': [('sandbox.ts', ['SandboxService'])],
        'points': [
            'read-only 禁止写入，workspace-write 只允许写入工作区，danger-full-access 放开路径限制。',
            '沙箱不是单独服务于 Shell 的功能，文件、终端、代码运行和编辑工具都共享同一边界。',
            '路径合法性检查可以防止相对路径或非法路径绕过规则。',
            '真实系统还需要操作系统级隔离，教学版只表达策略层机制。',
        ],
        'verify': '遍历三种模式，分别记录工作区内和工作区外写入的结果。',
    },
    {
        'part': '第三篇 执行环境与安全',
        'title': '14 Compaction、Spill 与上下文卸载',
        'refs': [('memory.ts', ['MemoryService'])],
        'points': [
            '记忆服务用字符预算模拟 token 预算，超过阈值时触发压缩。',
            '压缩保留用户主题和关键事实，旧细节通过摘要形式进入后续上下文。',
            'Spill 的思想是把大块内容移出模型上下文，在需要时再读取。',
            '压缩不是删除历史事件；原始事件仍保留，投影结果发生变化。',
        ],
        'verify': '构造长消息触发 shouldCompact，再检查 compaction/summary 后的投影。',
    },
    {
        'part': '第三篇 执行环境与安全',
        'title': '15 Approval 与安全护栏',
        'refs': [('approval.ts', ['ApprovalService'])],
        'points': [
            '审批策略包括 always-allow、ask 和 always-deny，ask 模式使用队列模拟用户选择。',
            '每次审批请求都记录工具名和参数，便于回放和审计。',
            '审批是人机协同边界，不应被模型答案或普通对话绕过。',
            '工具执行管线将审批放在主体运行前，拒绝时不会产生副作用。',
        ],
        'verify': '连续注入允许和拒绝答案，检查工具执行结果和审批记录。',
    },
    {
        'part': '第四篇 任务规划与子智能体',
        'title': '16 Goal、Plan 与 Todo',
        'refs': [('planning.ts', ['PlanningService'])],
        'points': [
            'Goal 描述长期方向，Plan 保存可审批方案，Todo 跟踪具体执行项。',
            '计划批准和待办状态分离，避免模型把“正在规划”误认为“已经执行”。',
            'Plan Mode 下应优先读取和分析，不执行写入、提交或代码生成。',
            'Todo 的价值在于状态可见，而不是生成更多任务文本。',
        ],
        'verify': '创建目标、计划和待办，完成审批和状态流转。',
    },
    {
        'part': '第四篇 任务规划与子智能体',
        'title': '17 Jobs 与 Schedule',
        'refs': [('jobs.ts', ['JobService'])],
        'points': [
            'JobService 用内存对象表达 queued、running、done、cancelled 生命周期。',
            '定时任务的关键是可持久化、可触发、可取消和可观测，教学版先实现最小状态机。',
            '后台任务可以在不阻塞当前会话的情况下执行，并把结果写回任务记录。',
            '真实 DSH 还需要处理崩溃恢复、重复触发和并发执行策略。',
        ],
        'verify': '创建任务、运行任务、取消任务，检查状态和结果。',
    },
    {
        'part': '第四篇 任务规划与子智能体',
        'title': '18 Subagent Provider 注册表',
        'refs': [('subagents.ts', ['SubagentRegistry', 'InProcessSubagentProvider'])],
        'points': [
            '子代理注册表用统一接口屏蔽不同运行时的启动和通信差异。',
            '真实 DSH 的六类 Provider 包括进程内 spawn、fork、dsh SDK、ACP、Codex 和 Claude Code。',
            'Provider 注册后，调用方只需要名称、任务和选项，不需要理解底层协议。',
            '注册表型服务允许多个 Provider 共存，与独占型 Shell 服务形成对比。',
        ],
        'verify': '注册两个进程内 Provider，分别运行任务并比较返回结构。',
    },
    {
        'part': '第四篇 任务规划与子智能体',
        'title': '19 进程内 spawn 与 fork',
        'refs': [('subagents.ts', ['InProcessSubagentProvider']), ('session.ts', ['fork'])],
        'points': [
            'spawn 强调新建隔离执行单元，fork 强调继承父会话的一部分上下文。',
            'fork 通过 inheritedEventCount 控制继承边界，避免完整复制不必要的历史。',
            '隔离可以降低子任务对主上下文的污染，继承可以减少重复信息加载。',
            '选择 spawn 还是 fork 取决于状态共享、上下文成本和故障隔离要求。',
        ],
        'verify': '用同一任务分别模拟 spawn 和 fork，说明会话事件和返回通道差异。',
    },
    {
        'part': '第四篇 任务规划与子智能体',
        'title': '20 ACP、Codex、Claude Code 与 dsh SDK',
        'refs': [('rpc.ts', ['RPCGateway']), ('mcp.ts', ['MCPClientService'])],
        'points': [
            '外部运行时委派本质上是协议适配：统一内部接口，转换为 stdio、JSON-RPC 或 SDK 调用。',
            'ACP 关注 Agent 通信协议，Codex 和 Claude Code Provider 对接具体产品运行时。',
            'dsh SDK 可以在独立 runtime 中启动同一套 Harness 能力。',
            '外部 Provider 增加了版本兼容、进程管理、超时和凭据治理成本。',
        ],
        'verify': '列出外部 Provider 相比进程内 Provider 额外需要处理的四个问题。',
    },
    {
        'part': '第四篇 任务规划与子智能体',
        'title': '21 Workflow 与 Agent Teams',
        'refs': [('jobs.ts', ['JobService']), ('subagents.ts', ['SubagentRegistry'])],
        'points': [
            'Workflow 把多步骤流程显式建模，减少完全依赖模型临时选择带来的不确定性。',
            'Agent Teams 通过共享任务板和角色分工处理复杂目标。',
            '多代理协作需要身份、通信、发现、中断和收件箱等待等基础能力。',
            '团队模式不是越多 Agent 越好，额外代理会增加协调成本和不一致风险。',
        ],
        'verify': '设计一个三角色协作任务，指出每个角色的输入、输出和通信点。',
    },
    {
        'part': '第五篇 技能、协议与生态',
        'title': '22 Skills：技能发现与加载',
        'refs': [('skills.ts', ['SkillService'])],
        'points': [
            'Skill 是按需加载的操作说明书，包含名称、描述、指令和元数据。',
            '技能不默认占用全部上下文，模型通过工具在需要时读取。',
            'Skill 与 MCP 的侧重点不同：前者偏指令和流程，后者偏外部工具和资源。',
            '技能注册同样需要重复名称检查和卸载能力。',
        ],
        'verify': '注册一个技能并通过 load_skill 工具读取指令。',
    },
    {
        'part': '第五篇 技能、协议与生态',
        'title': '23 MCP Client 与 Resources',
        'refs': [('mcp.ts', ['MCPClientService'])],
        'points': [
            'MCP 把外部工具和资源接入统一连接对象，mini_dsh 用进程内对象模拟真实传输。',
            '连接后可以发现工具，也可以按 URI 读取资源。',
            '真实 MCP 可以通过 stdio、HTTP 或 SSE 传输，协议层需要处理连接生命周期。',
            'MCP 扩大生态能力，也带来供应链审查和资源访问控制问题。',
        ],
        'verify': '连接一个 MCP Server，列出工具并读取指定资源。',
    },
    {
        'part': '第五篇 技能、协议与生态',
        'title': '24 ACP、headless、JSON-RPC 与 Python SDK',
        'refs': [('rpc.ts', ['RPCGateway']), ('profile.ts', ['ProfileLoader'])],
        'points': [
            '同一套插件可以组装为 Web、headless、JSON-RPC SDK、Python SDK 等不同形态。',
            'RPCGateway 根据方法名路由请求，并把成功或失败结果标准化。',
            'Profile 决定不同形态挂载哪些插件，协议层只负责调用和传输。',
            '多前端复用同一内核可以降低业务逻辑重复，但要求接口契约稳定。',
        ],
        'verify': '注册一个 RPC 方法，分别调用存在和不存在的方法。',
    },
    {
        'part': '第五篇 技能、协议与生态',
        'title': '25 Computer Use、Browser Use 与 LSP',
        'refs': [('computer.ts', ['ComputerUseService'])],
        'points': [
            'Computer Use 把点击、输入、截图和滚动等动作显式建模，并要求审批和审计。',
            'Browser Use 关注页面导航、元素定位和表单操作，需要处理页面状态变化。',
            'LSP 把代码导航、诊断和语义分析接入 Agent，适合编码场景。',
            '环境操作能力风险高于普通文本生成，必须保留人工确认和故障边界。',
        ],
        'verify': '提交一个已批准和一个未批准的 Computer Use 动作，比较结果。',
    },
    {
        'part': '第五篇 技能、协议与生态',
        'title': '26 cordis_* 与 Creator Mode：自修改边界',
        'refs': [('profile.ts', ['ProfileLoader']), ('runtime.ts', ['createMiniDsh'])],
        'points': [
            'Agent 自修改可以新增插件、调整配置或扩展工具，但本质上是高风险写操作。',
            '可逆副作用和 Profile 组装让自修改具备可安装、可卸载的基础。',
            '自修改必须区分用户可写目录、系统目录和第三方插件来源。',
            '没有审批、签名、版本锁定和回滚方案时，不应开放无约束自修改。',
        ],
        'verify': '列出允许 Agent 自修改前必须具备的五项控制措施。',
    },
    {
        'part': '第六篇 综合验收与求职表达',
        'title': '27 Web UI、Host、Client 与 Typert RPC',
        'refs': [('rpc.ts', ['RPCGateway'])],
        'points': [
            'Host 持有核心服务和插件树，Client 通过 RPC 与 Host 通信并渲染界面。',
            'UI 插件可以独立扩展，前提是后端服务契约保持稳定。',
            'Typert 的核心价值是类型安全的远程调用和接口生成，减少手写协议映射错误。',
            '前后端分离会引入网络错误、序列化、版本兼容和信任边界。',
        ],
        'verify': '画出 Client、Host、服务注册表和插件之间的调用关系。',
    },
    {
        'part': '第六篇 综合验收与求职表达',
        'title': '28 可观测、回放、检索与诊断',
        'refs': [('session.ts', ['Session']), ('events.ts', ['EventBus'])],
        'points': [
            '追加事件让会话可以回放，事件监听器让审计和指标可以旁路接入。',
            '诊断时应沿调用链查看服务注册、事件分发、工具结果和 Loop 迭代。',
            '全文检索可以帮助定位历史事件，但检索结果仍需回到原始事件核实。',
            '可观测不是简单打印日志，关键是保留可关联、可复现、可解释的运行证据。',
        ],
        'verify': '根据一次失败工具调用，复盘从 pre-execute 到 tool/result 的完整路径。',
    },
    {
        'part': '第六篇 综合验收与求职表达',
        'title': '29 mini_dsh 综合复刻与 16 个 demo 验收',
        'refs': [('runtime.ts', ['createMiniDsh'])],
        'points': [
            '16 个 demo 覆盖生命周期、Profile、依赖、事件、会话、工具、Loop、模型、沙箱、审批和生态协议。',
            'Capstone 把 Goal、Plan、Todo、子代理、文件写入和最终汇报串成完整长任务。',
            '快照校验保证输出可重复，测试保证核心机制在修改后不被破坏。',
            '验收时不仅要看代码能跑，还要能解释每个组件为什么这样设计、替代方案代价是什么。',
        ],
        'verify': '执行 npm run check 和 npm test，确认快照与测试全部通过。',
    },
    {
        'part': '第六篇 综合验收与求职表达',
        'title': '30 求职面试表达：把项目转成岗位能力',
        'refs': [('index.ts', [])],
        'points': [
            '面向 Agent 算法工程师，应讲清 Loop、上下文、工具调用、状态管理、评估和模型治理的实现机制。',
            '面向 Agent 产品经理，应讲清能力边界、用户审批、多形态组装、生态接入和风险控制。',
            '面试表达应采用“问题、机制、代码、取舍、结果”的结构，而不是背诵框架名词。',
            '项目中的可运行测试、快照和综合案例可以作为工程落地能力的证据。',
        ],
        'verify': '用三分钟介绍项目，并能回答插件化收益、弊端和代价三个连续追问。',
    },
]


def set_font(style, east_asia='宋体', western='Times New Roman', size=12, bold=False, color=None):
    style.font.name = western
    style.font.size = Pt(size)
    style.font.bold = bold
    if color:
        style.font.color.rgb = RGBColor(*color)
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn('w:rFonts'))
    if rfonts is None:
        rfonts = OxmlElement('w:rFonts')
        rpr.append(rfonts)
    rfonts.set(qn('w:eastAsia'), east_asia)


def shade_paragraph(paragraph, fill='F2F2F2'):
    p_pr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:fill'), fill)
    p_pr.append(shd)


def add_field(paragraph, field_code):
    run = paragraph.add_run()
    fld_char1 = OxmlElement('w:fldChar')
    fld_char1.set(qn('w:fldCharType'), 'begin')
    instr = OxmlElement('w:instrText')
    instr.set(qn('xml:space'), 'preserve')
    instr.text = field_code
    fld_char2 = OxmlElement('w:fldChar')
    fld_char2.set(qn('w:fldCharType'), 'separate')
    text = OxmlElement('w:t')
    text.text = '打开文档后右键更新域以显示目录'
    fld_char3 = OxmlElement('w:fldChar')
    fld_char3.set(qn('w:fldCharType'), 'end')
    run._r.append(fld_char1)
    run._r.append(instr)
    run._r.append(fld_char2)
    run._r.append(text)
    run._r.append(fld_char3)


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    fld1 = OxmlElement('w:fldChar')
    fld1.set(qn('w:fldCharType'), 'begin')
    instr = OxmlElement('w:instrText')
    instr.set(qn('xml:space'), 'preserve')
    instr.text = 'PAGE'
    fld2 = OxmlElement('w:fldChar')
    fld2.set(qn('w:fldCharType'), 'end')
    run._r.append(fld1)
    run._r.append(instr)
    run._r.append(fld2)


def extract_symbol(path: Path, symbol: str) -> str:
    lines = path.read_text(encoding='utf-8').splitlines()
    patterns = [
        re.compile(rf'^export\s+class\s+{re.escape(symbol)}\b'),
        re.compile(rf'^class\s+{re.escape(symbol)}\b'),
        re.compile(rf'^export\s+(async\s+)?function\s+{re.escape(symbol)}\b'),
        re.compile(rf'^(async\s+)?function\s+{re.escape(symbol)}\b'),
        re.compile(rf'^export\s+const\s+{re.escape(symbol)}\b'),
        re.compile(rf'^const\s+{re.escape(symbol)}\b'),
        re.compile(rf'^\s+(public\s+|private\s+|protected\s+)?(async\s+)?{re.escape(symbol)}\s*\('),
    ]
    start = None
    for index, line in enumerate(lines):
        if any(pattern.match(line) for pattern in patterns):
            start = index
            break
    if start is None:
        raise ValueError(f'未找到符号 {symbol} in {path}')
    end = len(lines)
    start_indent = len(lines[start]) - len(lines[start].lstrip())
    if start_indent > 0:
        for index in range(start + 1, len(lines)):
            line = lines[index]
            if line.strip() and len(line) - len(line.lstrip()) == start_indent:
                end = index
                break
    else:
        for index in range(start + 1, len(lines)):
            if re.match(r'^(export\s+|class\s+|function\s+|const\s+|interface\s+|type\s+)', lines[index]):
                end = index
                break
    return '\n'.join(lines[start:end])


def load_ref(file_name: str, symbols):
    path = ROOT / file_name if file_name == 'package.json' else SRC / file_name
    if not symbols:
        return path.read_text(encoding='utf-8')
    return '\n\n'.join(extract_symbol(path, symbol) for symbol in symbols)


def add_code(doc, code):
    for line in code.splitlines():
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.first_line_indent = Pt(0)
        paragraph.paragraph_format.left_indent = Pt(6)
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.paragraph_format.line_spacing = 1.0
        shade_paragraph(paragraph)
        run = paragraph.add_run(line if line else ' ')
        run.font.name = 'Consolas'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), 'Consolas')
        run.font.size = Pt(8.5)
        run.font.color.rgb = RGBColor(32, 32, 32)


def add_heading(doc, text, level):
    paragraph = doc.add_heading(text, level=level)
    for run in paragraph.runs:
        run.font.color.rgb = RGBColor(0, 0, 0)
        run.font.name = 'Times New Roman'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), '黑体')
    return paragraph


def build():
    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)

    normal = doc.styles['Normal']
    set_font(normal, '宋体', 'Times New Roman', 11)
    normal.paragraph_format.first_line_indent = Pt(22)
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(3)

    for name, size in [('Title', 18), ('Heading 1', 16), ('Heading 2', 14), ('Heading 3', 12)]:
        style = doc.styles[name]
        set_font(style, '黑体', 'Times New Roman', size, bold=True, color=(0, 0, 0))

    title = doc.add_paragraph(style='Title')
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.add_run('DeepSeek Harness 工程化教程')
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.add_run('基于真实 DSH 架构与可运行 mini_dsh 源码').font.size = Pt(13)
    doc.add_paragraph('定位：面向 Agent 算法工程师与 Agent 产品经理的机制级、项目驱动、可验收学习材料。')
    doc.add_page_break()

    toc_heading = doc.add_paragraph(style='Heading 1')
    toc_heading.add_run('目录')
    toc_paragraph = doc.add_paragraph()
    add_field(toc_paragraph, r'TOC \o "1-2" \h \z \u')
    doc.add_page_break()

    add_heading(doc, '教程使用说明', 1)
    intro_items = [
        '每个章节按照学习目标、机制解释、源码讲解、动手验证和自测问题组织。',
        '所有核心 demo 均可离线运行，不需要 API Key，也不会修改真实系统文件。',
        '学习重点不是记住 DSH 的包名，而是理解 Harness 各组件如何协作、如何替换以及替换的代价。',
    ]
    for item in intro_items:
        doc.add_paragraph(item, style='List Bullet')

    current_part = None
    for chapter in CHAPTERS:
        if chapter['part'] != current_part:
            current_part = chapter['part']
            add_heading(doc, current_part, 1)
        add_heading(doc, chapter['title'], 2)

        add_heading(doc, '学习目标与核心问题', 3)
        for point in chapter['points']:
            doc.add_paragraph(point, style='List Bullet')

        extras = EXTRAS.get(chapter['title'])
        if extras is None:
            raise KeyError(f'缺少章节补充：{chapter["title"]}')

        add_heading(doc, '术语卡', 3)
        for term, definition in extras['terms']:
            paragraph = doc.add_paragraph()
            paragraph.add_run(f'{term}：').bold = True
            paragraph.add_run(definition)

        add_heading(doc, '源码讲解与机制分析', 3)
        for file_name, symbols in chapter['refs']:
            label = f'源码文件：{file_name}' + (f'，符号：{", ".join(symbols)}' if symbols else '，完整代码')
            doc.add_paragraph(label)
            add_code(doc, load_ref(file_name, symbols))
        for paragraph_text in extras['explain']:
            doc.add_paragraph(paragraph_text)

        add_heading(doc, '动手验证', 3)
        doc.add_paragraph(chapter['verify'])

        add_heading(doc, '自测题与答案', 3)
        for index, (question, answer) in enumerate(extras['quiz'], start=1):
            question_paragraph = doc.add_paragraph()
            question_paragraph.add_run(f'题 {index}：{question}').bold = True
            answer_paragraph = doc.add_paragraph()
            answer_paragraph.add_run('参考答案：').bold = True
            answer_paragraph.add_run(answer)

    add_heading(doc, '附录 A 术语表', 1)
    glossary = [
        ('Harness', '组装模型、工具、上下文、执行环境和治理能力的运行时框架。'),
        ('Context', '插件访问服务和事件的作用域入口。'),
        ('Fiber', '一次插件挂载的运行时实例，负责状态和副作用。'),
        ('Session', '追加式事件日志及其会话状态。'),
        ('MCP', '连接外部工具和资源的协议。'),
        ('Sandbox', '限制执行环境和写入边界的安全机制。'),
    ]
    for term, definition in glossary:
        doc.add_paragraph(f'{term}：{definition}')

    add_heading(doc, '附录 B 命令速查', 1)
    for command in ['npm test', 'npm run check', 'node demos/run_all.mjs', 'node demos/run_all.mjs --check']:
        doc.add_paragraph(command, style='List Bullet')

    add_heading(doc, '附录 C 面试 50 题索引', 1)
    categories = ['插件化机制', '上下文与记忆', '工具与 MCP', 'Loop 与任务规划', '安全与沙箱', '多代理与协议', '工程验收与产品表达']
    for index, category in enumerate(categories, start=1):
        doc.add_paragraph(f'{index}. {category}: 每类准备 7 个追问，覆盖机制、代码、取舍、故障和落地场景。')

    add_page_number(doc.sections[0].footer.paragraphs[0])
    doc.save(OUT)
    print(OUT)


if __name__ == '__main__':
    build()
