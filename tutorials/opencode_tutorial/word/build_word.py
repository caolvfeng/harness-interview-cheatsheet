from pathlib import Path
import json
import re

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'mini_opencode'
DEMOS = ROOT / 'demos'
SNAPS = ROOT / 'outputs' / 'expected'
OUT = ROOT / 'OpenCode_工程化教程_基于真实opencode与mini_opencode源码.docx'

PRELUDE = [
    {
        'part': '第零篇 前置课',
        'title': '0.1 运行环境、工程结构与本教程的学习方法',
        'demo': None,
        'refs': [('package.json', []), ('tsconfig.json', [])],
        'points': [
            'OpenCode 是一个 TypeScript 编码 Agent；它把模型、工具、会话、权限、事件流和终端界面组装成可分发的 Harness。',
            '教学工程 mini_opencode 只依赖 Node 22 的类型剥离与内置模块，可以完全离线运行 31 个案例与 95 条测试。',
            '每章按五段式展开：本章目标与前置、术语卡、真实源码与 mini 源码讲解、动手验证、自测题与答案。',
            '学习主线是按 Harness 组成理解机制，而不是按真实仓库的 package 名称背目录。',
        ],
        'terms': [
            ('Harness', '围绕模型搭建的执行外壳：循环、上下文、工具、权限、会话、界面与治理。'),
            ('类型剥离', 'Node 22 原生执行 .ts 时会擦除类型注解，不生成 JS，因此 TS 只能当带类型标注的 JS 用。'),
            ('快照校验', '把每个案例的输出写成 JSON 基线，之后逐字节比对，防止重构悄悄改掉行为。'),
        ],
        'real': '真实仓库是 Bun 1.3 的 TypeScript monorepo，legacy packages/opencode 与 V2 packages/core 两代并存，另有 packages/protocol 与 packages/llm。',
        'explain': [
            'package.json 里的 type=module 让所有 .mjs、.ts 以 ESM 方式加载；scripts 中的 demo、test、snapshot、check 四个命令就是本教程的验收闭环：先跑案例，再看快照，再跑测试。',
            'tsconfig.json 打开 erasableSyntaxOnly 与 allowImportingTsExtensions，前者禁止 enum、namespace 等需要额外编译的语法，后者允许源码里直接写 .ts 后缀导入，二者共同保证零构建步骤也能跑通。',
        ],
        'verify': '在项目根执行 node demos/run_all.mjs --check 与 node --test tests/*.test.mjs，确认 31 个案例和全部测试通过。',
        'quiz': [
            ('为什么教学内核不安装 @opencode-ai/sdk 或 ai-sdk？', '因为目标是离线可复现地讲清机制；模型调用用 ScriptedProvider 脚本化，传输用 Node 内置 http 与 Web Fetch API，依赖越少越容易逐行读懂。'),
            ('快照校验和单元测试各守什么？', '快照守完整案例的端到端输出，任何字段变化都会暴露；单元测试守单个函数的边界条件，两者互补。'),
        ],
    },
    {
        'part': '第零篇 前置课',
        'title': '0.2 TypeScript 最小语法与 Effect 分层直觉',
        'demo': 'prelude_effect_layer.mjs',
        'refs': [('util.ts', ['nextId', 'clone', 'sha'])],
        'points': [
            '零基础先分清“类型标注”和“运行时语句”：interface、type、泛型只存在于编译期，运行的是对象、函数和字符串。',
            'Effect 是一种把依赖声明成 key、按拓扑顺序初始化的做法：Logger 先于 Config，Config 先于 Repo，Repo 先于 App。',
            'OpenCode 的分层与此同构：底层服务先就绪，上层运行时通过显式参数拿到依赖，而不是到处 import 单例。',
            'nextId 与 now 固定化，保证所有案例输出确定、可写快照。',
        ],
        'terms': [
            ('Effect 分层', '用“需要什么服务、提供什么服务”描述组件，由容器按依赖顺序创建。'),
            ('确定性', '同样的输入每次得到同样的输出：ID 计数器重置、时间固定为 2026-12-23T00:00:00.000Z。'),
            ('结构化克隆', 'structuredClone 深拷贝对象，避免 fork 或快照之间共享可变引用。'),
        ],
        'real': '真实 OpenCode 的 V2 用 Effect 管理服务与依赖，legacy 版用插件 bootstrap；本教程用 40 行分层演示桶还原“依赖先行”的直觉。',
        'explain': [
            'prelude_effect_layer 里每个服务声明 provides 与 requires，容器反复扫描“依赖已满足”的服务并按注册顺序创建，最终打印初始化顺序 [Logger, Config, Repo, App]。',
            '缺少依赖时报 missing service: Repo，这与真实 Effect 在启动阶段缺层直接失败一致：把错误提前到组装期，而不是运行到一半才炸。',
            'util.ts 的 nextId 是一个全局计数器，prefix 只是命名标签；阅读后面 demo 时看到 ses_0001、msg_0002 不要误以为是各自独立的计数。',
        ],
        'verify': '运行 node demos/prelude_effect_layer.mjs，然后把 App 的 requires 改成不存在的 Service，观察 missing service 报错。',
        'quiz': [
            ('如果把 new Repo() 直接写进 App 构造函数，会怎样？', '依赖被写死，无法替换成测试替身，也无法按环境组装不同实现；Effect 分层把“用什么实现”移到组装处。'),
            ('为什么教学代码里所有时间都是固定字符串？', '为了输出可写快照；真实系统用真实时钟，但会把时间作为依赖注入以便测试。'),
        ],
    },
    {
        'part': '第零篇 前置课',
        'title': '0.3 SSE、事件游标与断线重放',
        'demo': 'prelude_sse_cursor.mjs',
        'refs': [('transport.ts', ['EventHub'])],
        'points': [
            '服务端推送用 SSE：每条事件写成 id、event、data 三行加空行，浏览器和 fetch 都能逐块解析。',
            '每条事件带单调递增的 seq；客户端断线后带上 after=最后看到的 seq，服务端从日志里补发更大的事件。',
            '事件日志是“可重放的历史”，不是队列：读过的消费不删除，因此多前端可以各自从不同游标读同一份流。',
            '过滤会话时，实例级事件（无 sessionID）也会被带上，这是权限确认能出现在所有窗口的原因。',
        ],
        'terms': [
            ('SSE', 'Server-Sent Events，基于 HTTP 长连接的文本流协议，本教程用换行分隔事件帧。'),
            ('seq / after', '事件序号与重放游标；EventHub.since(after, sessionID) 实现过滤和补发。'),
            ('实例级事件', '不绑定单个会话的事件，如 permission.asked、服务健康变化。'),
        ],
        'real': '真实 OpenCode 有 GET /api/event 与 GET /api/session/:id/event?after=seq 两条事件流，TUI、Web、SDK 订阅的是同一份事件总线。',
        'explain': [
            'prelude_sse_cursor 先发布 5 条事件，再用 since(3) 回看，得到 seq 4、5；这说明重放只依赖序号，不依赖连接状态。',
            'EventHub.publish 同步写日志并通知订阅者；subscribe 返回取消函数，连接断开时取消订阅防止泄漏。',
        ],
        'verify': '运行 prelude_sse_cursor.mjs，把 after 改成 0 和 5，观察 joinedAfter 与 replayed 的差异。',
        'quiz': [
            ('如果客户端只记事件内容不记 seq，断线重连会出什么问题？', '无法确定从哪补起，要么重复处理要么漏事件；seq 是幂等重放的前提。'),
            ('为什么事件日志不能像消息队列那样消费即删？', '多个前端、TUI 重开、录制回放都要重读历史；删除会让重连和审计失效。'),
        ],
    },
    {
        'part': '第零篇 前置课',
        'title': '0.4 OpenCode 仓库地图与 Harness 组成总图',
        'demo': None,
        'refs': [('index.ts', []), ('runtime.ts', ['createMiniOpenCode'])],
        'points': [
            'Harness 组成部分：Provider/模型、Agent Loop、会话存储、Inbox、上下文与压缩、工具系统（原生+Code Mode+MCP）、权限与审批、插件 Hook、子代理与 Skill、自动化与调度、传输协议、多种前端。',
            'mini_opencode 的 17 个模块各对应一个或一组组成，index.ts 统一导出，demos 按章节编号一一对应。',
            'runtime.ts 是组装现场：createMiniOpenCode 把服务实例化、注册 14 个原生工具与 4 个 Code Mode 工具、挂 17 个 RPC 方法。',
            '读懂真实仓库的地图只是起点，真正的考核是能说清每个组成解决什么问题、替换它要动哪里、代价是什么。',
        ],
        'terms': [
            ('createMiniOpenCode', '教学内核的组装入口：返回 runtime 对象，暴露 store、runner、registry、approval、hub、router 等服务。'),
            ('RPC 方法', '通过 router.register 暴露的远程调用，共 17 个：health、session.*、permission.*、tool.list、agent.list、skill.list、models.*。'),
            ('Code Mode', '把大量工具放进唯一 execute 工具的 JS 沙箱，通过目录+search 控制上下文成本。'),
        ],
        'real': '真实仓库按 packages 划分（opencode、core、protocol、llm、sdk、tui…），但职责与本图一一对应；本教程始终按 Harness 组成组织章节。',
        'explain': [
            '打开 index.ts 可以看到全部导出；打开 runtime.ts 可以从 createMiniOpenCode 顺着读：先建服务对象，再注册内置工具，再注册 RPC，最后组装 runner 并返回。',
            '建议先通读 runtime.ts 一遍不求全懂，然后每学一章回到这里找到对应服务，看它如何被挂进同一条数据流。',
        ],
        'verify': '不看目录，默写至少 12 个 Harness 组成，并说出 mini_opencode 中由哪个模块承担。',
        'quiz': [
            ('为什么本教程按组成而不是模块名分章？', '因为面试和排障问的是“循环怎么停、上下文超了怎么办、权限在哪拦”，而不是某个文件名；模块名会随重构改变，组成职责不会。'),
            ('runtime.ts 里为什么工具定义、RPC 注册和内联在一个函数里？', '教学版把组装现场集中展示，便于看到依赖关系；真实仓库用插件机制把三者拆开，但职责归属相同。'),
        ],
    },
]

CHAPTERS_RAW = [
    # 第一篇
    ('第一篇 架构底座与运行脊柱', '1 Provider 抽象与多供应商切换', 'demo_01_provider_swap.mjs',
     [('models.ts', ['ScriptedProvider']), ('loop.ts', ['SessionRunner'])],
     ['Provider 只暴露 complete(request) 一个方法，Loop 不关心背后是 Anthropic、OpenAI、DeepSeek 还是脚本。',
      '切换供应商是更换 providerID 或模型字符串，运行时按模型目录解析协议，再交给对应 Provider 实现。',
      'ScriptedProvider 记录每次请求的模型、system、工具名和消息摘要，是后面所有章节的观测探针。',
      '新增供应商的标准动作是改数据（models.dev），只有新协议才需要新代码。'],
     [('Provider', '模型调用适配器：接收统一请求，返回文本与工具调用。'), ('协议', '线上载荷形状：openai-chat、anthropic-messages、openai-responses 等。'), ('脚本化模型', '按预设 script 逐轮返回响应的假模型，用于离线确定性测试。')],
     '真实仓库把 Provider 放在 plugin/provider/*，模型元数据在 models.dev，wire 编码集中在 packages/llm/src。',
     ['demo_01 注册两个 ScriptedProvider，分别服务 scripted/a 与 scripted/b 两个模型；给会话设置不同 model 后，请求自然路由到不同 Provider。',
      '注意 SessionRunner 通过依赖注入拿到 getProvider，而不是自己 new；这让「会话级 providerID」的覆盖（子代理章节会用到）成为可能。'],
     '运行 demo_01，把会话 model 改成另一个值，核对 requests 记录落在哪个 Provider 上。',
     [('Provider 接口为什么只要一个 complete 方法就够？', '因为流式、重试、协议编码属于 Provider 内部实现；Loop 只需要知道本轮产出了哪些文本和工具调用。'),
      ('ScriptedProvider 记录请求有什么教学价值？', '它让「模型看到了什么」可断言：system 里有没有技能目录、工具列表是否被过滤、上下文更新消息何时插入。')]),
    ('第一篇 架构底座与运行脊柱', '2 事件总线与多客户端一致性', 'demo_02_two_clients.mjs',
     [('transport.ts', ['EventHub', 'createClient'])],
     ['所有状态变化都发布成事件：session.busy/user/request/assistant/idle、permission.asked、file.written 等。',
      '多个客户端从各自游标读同一条日志，得到一致的事件序列；demo_02 中两个客户端拿到完全相同的 9 个事件。',
      '断线重连带 after=3，服务端补发 4..9，客户端无需保存额外状态。',
      '事件是只追加的审计材料：排障时按 seq 回放就能重建当时模型看到的输入。'],
     [('HubEvent', '{seq, type, sessionID?, data} 四字段，seq 全局单调。'), ('快照游标', '客户端持有的最大 seq。'), ('事件溯源', '不存中间状态，用事件序列重放得到状态。')],
     '真实 OpenCode 的 EventHub 由服务端持有，TUI/Web/SDK 都是订阅者；事件类型与负载由 packages/protocol 统一定义。',
     ['demo_02 先发布一串事件，两个客户端各自消费，再模拟一个客户端断线后 with after 游标补拉。',
      '读 transport.ts 时留意 since 的过滤语义：sessionID 为空的事件是实例级，会进入每个会话的过滤结果。'],
     '运行 demo_02，对比两客户端 events 数组与重放 seq 列表。',
     [('为什么不让每个前端自己维护一份状态？', '前端状态容易分叉；统一事件源让 TUI、Web、录制器看到同一份真相。'),
      ('和 WebSocket 相比 SSE 的取舍？', 'SSE 只能服务端推送、走普通 HTTP 易穿透代理；客户端上行用 RPC POST 补齐，协议简单且可复用 fetch。')]),
    ('第一篇 架构底座与运行脊柱', '3 RPC 协议、错误码与生成式客户端', 'demo_03_protocol_client.mjs',
     [('transport.ts', ['Router', 'createHandler'])],
     ['RPC 的输入是方法名加 JSON 参数，输出固定为 {ok:true,result} 或 {ok:false,error:{code,message}}。',
      '方法不存在返回 method_not_found；处理函数抛出的异常按其 error.code 透传，没有则归为 internal_error。',
      'createHandler 把 router 和 hub 变成一个标准 fetch handler：POST /api/rpc/<method>、GET /api/event、GET /api/session/:id/event。',
      '真实仓库的 packages/protocol 根据 schema 生成 Promise 风格与 Effect 风格的客户端，教学版手写 call 方法呈现同一约定。'],
     [('createHandler', '把 (router,hub) 转成 (Request)=>Promise<Response>，既能挂 HTTP 服务器也能被嵌入式 fetch 调用。'), ('method_not_found', '未知 RPC 方法的错误码。'), ('bad_request', '请求体不是合法 JSON 时的 400 错误码。')],
     '真实 protocol 包有 18 组 endpoint，生成式客户端让调用方获得类型提示；schema 与 handler 同源。',
     ['demo_03 用 createHandler 直接构造 Request 调用 RPC，展示成功、业务异常与未知方法三种返回，并演示 404 路由。',
      '重点看错误分支：router 永不抛到 HTTP 层，而是包成 result 对象，这样客户端只需判断 ok 字段。'],
     '运行 demo_03，再手动加一个会 throw 的方法，观察 error.code 如何传递。',
     [('为什么不直接把异常变成 HTTP 500？', '协议层需要可编程错误码，HTTP 状态只表达传输层；业务错误用 400+result 承载更稳定。'),
      ('生成式客户端解决了什么问题？', '手写 URL 与参数拼装易错且难随 schema 演进；从 schema 生成能保证协议与实现同步。')]),
    ('第一篇 架构底座与运行脊柱', '4 分层边界：import-boundary 测试', 'demo_04_boundary_check.mjs',
     [('runtime.ts', ['createMiniOpenCode'])],
     ['分层不是口号：transport.ts 不得导入 runtime/session/loop/tools/workspace；models.ts 是叶子；skills/agents/automation 是纯数据服务。',
      '边界用测试守住：checkBoundaries 读入源码文本，按规则扫描 import 语句并报告违规。',
      'demo_04 先检查真实仓库零违规，再塞入一条违规样例确认检查器确实会报错——测试也要被测试。',
      '这条约束让 SDK 能安全打包进浏览器：客户端只需协议与事件，绝不会把 Node 侧的 runtime 拖进去。'],
     [('import-boundary', '限制模块之间谁能 import 谁的静态规则。'), ('叶子模块', '不依赖任何运行时模块、只依赖类型与工具函数的底层文件。'), ('可打包性', '不引入 node:http、fs 等模块的代码才能进浏览器包。')],
     '真实开放源码仓库有专门的 import-boundary 测试与 eslint 规则，保证 Client 永不导入 Core/Server。',
     ['demo_04 的规则表是数据：files 加 forbid 列表；违规输出形如 transport.ts -> runtime.ts，一眼定位。',
      '读 runtime.ts 时注意它导入了几乎所有模块——它是组装层，允许依赖所有人；被依赖者反过来不行。'],
     '运行 demo_04，然后在 transport.ts 顶部加一行 import 自 runtime.ts，再跑一次看违规输出（记得改回去）。',
     [('为什么把边界检查写成测试而不是只靠 code review？', '人评审会漏且随时间漂移；测试每次 CI 都跑，规则即文档。'),
      ('models.ts 为什么不能依赖 loop.ts？', '模型层是纯数据与编码函数，被 loop 调用；反向依赖会形成环并让协议编码无法被独立复用。')]),
    ('第一篇 架构底座与运行脊柱', '5 五域 Hook 与插件模型', 'demo_05_plugin_hooks.mjs',
     [('plugin.ts', ['HookBus', 'Plugin', 'installPlugin', 'defineHookPlugin'])],
     ['OpenCode 的扩展点是五个域的 hook 链：aisdk、session、permission、shell、tool。',
      'hook 的语义是就地修改 payload：按注册顺序依次执行，每个回调都能读前一个的结果。',
      '插件只是带 id 的 setup 函数；installPlugin 把 ctx.on 绑定到插件 id，便于归属与调试。',
      '有一个硬约束：session.context hook 可以改提示词和过滤工具，但不能新增工具，新增会被丢弃并在事件里记 session.tools_dropped。'],
     [('HookBus', '存储 {domain,name,owner,fn} 记录，run 顺序执行并记录 calls。'), ('payload 就地修改', '回调直接改传入对象，而不是返回值链。'), ('tools_dropped', 'context hook 尝试新增工具时发出的事件，提示工具必须走注册表。')],
     '真实仓库的 plugin/ 目录下，per-model 提示词、patch 工具替换、权限评估都是内置 hook 的消费者。',
     ['demo_05 注册一个在 session.context 域追加 system 片段、并尝试新增工具的插件，验证追加生效、新增被丢弃；再用 tool.execute.before 改写输入。',
      'HookBus.run 是 async 的：回调可以是 async 函数，按顺序 await，保证修改有确定先后。'],
     '运行 demo_05，把插件 id 改成别的值，确认 listeners 的 owner 与事件统计随之变化。',
     [('为什么工具不能通过 hook 新增？', '工具需要 schema、快照、权限、Code Mode 目录一起更新；绕过注册表会造成“提示词里有、执行快照里没有”的不一致。'),
      ('顺序敏感会带来什么问题？', '后注册的插件覆盖先注册的；生产上需要固定加载顺序或声明优先级，否则行为依赖安装次序。')]),
    ('第一篇 架构底座与运行脊柱', '6 会话、消息与 Part 模型', 'demo_06_session_parts.mjs',
     [('session.ts', ['SessionStore', 'InboxService'])],
     ['真实 OpenCode 用 SQLite 存 session / message / part 三张表；教学版用内存数组保持同样的层级：一条消息由若干 Part 组成。',
      'Part 有四种：text、tool_call、tool_result、subagent；一条 assistant 消息可同时含文本和多个工具调用。',
      'fork 复制到指定消息为止，消息重新编号且 sessionID 指向新会话；子会话、fork 会话都是普通 session，只是多了 parentID。',
      'project 负责投影：有压缩状态时返回一条摘要系统消息加尾部消息，原始消息不删除。'],
     [('Part', '消息的最小内容单元，工具调用与结果各占一个 Part，通过 callID 关联。'), ('fork', '从某条消息切出分支，继承 agent/model/权限规则，父子通过 parentID 关联。'), ('project', '把存储的完整消息列表投影成发给模型的列表。')],
     '真实 session 表存元数据与压缩状态，message 表存 role 与元信息，part 表存内容块；drizzle schema 与这里同构。',
     ['demo_06 依次追加 user、assistant（文本+工具调用）、tool 结果消息，再 fork 并打印角色序列，最后演示压缩后的 project 输出。',
      '注意 fork 用结构化克隆：改子会话的消息不会影响父会话。'],
     '运行 demo_06，观察 fork 后两端消息 ID 与 sessionID 的区别。',
     [('为什么工具调用和结果分属不同消息？', 'assistant 产生调用，tool 角色回传结果，下一轮模型据此继续；分角色才能正确编码各协议。'),
      ('project 为什么不直接删掉旧消息？', '历史仍要可审计、可 fork、可回溯；压缩只影响投影，不改事实记录。')]),
    ('第一篇 架构底座与运行脊柱', '7 Inbox：steer 与 queue 的交付语义', 'demo_07_inbox_steer_queue.mjs',
     [('session.ts', ['InboxService']), ('loop.ts', ['SessionRunner'])],
     ['用户输入先进 inbox，再由 runner 在合适时机变成 user 消息；不是直接往消息数组里 push。',
      'steer 在下一个 step 边界切入：模型下一步就能看到；queue 等本次 drain 即将空闲时才投递，并开启新一轮。',
      '手动 /prompt 默认 steer；schedule 触发是 queue；subagent 结果回灌也是 steer。',
      'drain 期间再次 prompt 不报错，而是入队并返回 queued=true，由正在运行的 drain 负责消费。'],
     [('steer', '转向输入：在 step 边界插入，适合打断或补充方向。'), ('queue', '排队输入：等空闲再处理，适合定时任务和后台结果。'), ('step 边界', '一轮模型请求及其工具执行结束、下一轮请求开始之前的时点。')],
     '真实 OpenCode 的 inbox 与 prompt 接口区分 delivery: steer | queue：TUI 输入通常走 steer，schedule 定时触发与后台任务队列走 queue（空闲后再投递）。教学版把子代理结果回灌明确实现为 steer（runtime.ts 的 startSubagent 里 inbox.add({ delivery: \'steer\' })）：父会话在步进时尽快在下一个 step 边界看到子任务结论；如果父已空闲则按 idle 一并投递。不要把“回灌=steer”和“后台队列=queue”混成同一类。',
     ['demo_07 用 delayMs 让第一个模型请求悬在半空，再分别投 steer 与 queue，观察 session.user 事件的 phase：steer@boundary、queue@idle。',
      '看 loop.ts 的 deliver：mode=steer 只在边界交付 steer 项；drain 空闲分支用 mode=all 一次交付所有挂起项。'],
     '运行 demo_07，核对 userEvents 的 phase/atStep 与最终消息顺序。',
     [('如果用户消息直接 push 进消息数组会怎样？', '正在进行的请求可能读到半截历史，step 计数与事件顺序也会乱；inbox 让“何时可见”变成显式决策。'),
      ('为什么子代理结果用 steer 而不是 queue？', '父会话正在等待时希望尽快在下一步看到结果；若父已空闲，steer 未被消费则按 idle 一并投递。')]),
    ('第一篇 架构底座与运行脊柱', '8 Agent Loop：drain、step 与崩溃恢复', 'demo_08_loop_drain_step.mjs',
     [('loop.ts', ['SessionRunner', 'InputJournal'])],
     ['drain 是“把会话推进到空闲”的一次执行：交付输入、循环 step、直到模型不再调工具、达到 maxSteps 或遇到 goal 判决。',
      '每个 step 只发一次模型请求；有工具调用就并发执行、按序写回结果，再进入下一个 step。',
      'step limit 到达时发 session.step_limit 并返回 finish=step_limit，防止模型无限循环。',
      'admitted 不等于 completed：输入先写 journal 并唤醒执行；进程在模型调用处崩溃后，新进程从 journal 里 delivered/admitted 的记录恢复并续跑。'],
     [('drain', '一次完整推进；同一会话同时只允许一个 drain。'), ('step', '一轮模型请求加随后的工具执行。'), ('InputJournal', '落盘的输入日志，状态有 admitted / delivered / completed。')],
     '真实 OpenCode 的 prompt 落 SQLite 后唤醒执行；崩溃恢复依靠数据库里未完成的输入记录，而不是内存队列。',
     ['demo_08 三段：正常 2 个 step 结束；maxSteps=2 的循环被截断；journalFile 下崩溃后用新 runtime recover，输出 recovered and finished。',
      '注意崩溃时 crashing.crashAt=[0] 让 provider 抛错，journal 状态停在 delivered，重启后从这条输入继续。',
      'journal 缺失与损坏是两条容易漏掉的失败路径：file 不存在时 InputJournal 的 items 保持空数组、不报错，等价于全新空会话，recover() 遍历不到任何项；文件存在但 JSON 损坏时，构造期的 JSON.parse(raw) 直接抛错，会把会话服务启动打断。',
      '生产加固（教学内核未实现）：读取时用 try/catch 包住解析，捕获后把损坏日志改名备份（如 journal.corrupt-<时间戳>.json），以空日志启动并广播告警；不要把单条坏日志拖成整个会话服务不可用。'],
     '运行 demo_08，观察 journalAfterCrash 的状态与 recover 后的消息角色。',
     [('为什么 maxSteps 是必须的？', '模型可能反复调用失败工具或陷入循环；step 上限是最后一道成本与可用性保险。'),
      ('drain 与 step 的边界在哪里？', 'drain 管生命周期（busy/idle、交付、goal 判决、异常清理），step 只管一轮请求与工具；分开才能正确恢复和断点。')]),
    ('第一篇 架构底座与运行脊柱', '9 系统上下文：AGENTS.md 指令源与 per-model 提示词', 'demo_09_instruction_sources.mjs',
     [('context.ts', ['ContextService', 'registerPerModelPromptPlugin', 'GPT_PROMPT'])],
     ['系统上下文由若干具名源组成：内置 base 提示词、AGENTS.md、date、MCP instructions 等，拼成带 <source> 标签的 baseline。',
      'per-model 插件：gpt-5-codex 把主提示词换成“优先用 patch 工具”，claude 追加“编辑前先说明意图”，gpt-4.1 不动。',
      '上下文变化按哈希增量检测：首次请求不发更新消息；之后 AGENTS.md 变化时在 step 边界追加一条 role=system 的 [context update] 消息。',
      '技能目录不放在静态 context 源里，而是每次请求按 policy 动态生成——所以策略禁用技能能立刻反映到下一次请求。'],
     [('instruction source', '一条具名的系统指令片段，带哈希用于变更检测。'), ('reconcile', '比对当前哈希与会话记录的哈希，返回 changed 列表。'), ('系统消息更新', '不改写历史，而是在末尾追加新的系统消息告知变化。')],
     '真实仓库里这段逻辑是 plugin/optimize 与 system-context 服务：按模型族选模板，文件变化时注入更新而非重写历史。',
     ['demo_09 先在不存在的 AGENTS.md 下请求一次，再创建文件并继续对话，检查第二次请求的 system 文本与插入的 [context update] 消息。',
      '读 registerPerModelPromptPlugin 时注意它通过 session.context hook 修改 payload.systemParts，而不是硬编码在 loop 里。'],
     '运行 demo_09，观察首次请求无 context update、文件出现后出现一条 system 消息。',
     [('为什么不在文件变化时重写第一段系统提示？', '重写历史会破坏前缀缓存，也会让审计对不上当时模型看到的文本；追加更新消息更诚实。'),
      ('为什么用哈希而不是比较字符串全文？', '哈希比较便宜且足以判断等价；指令源多起来时性能差异明显。')]),
    ('第一篇 架构底座与运行脊柱', '10 上下文压缩与工具输出落盘', 'demo_10_compaction_spill.mjs',
     [('compaction.ts', ['compactionCeiling', 'compactSession', 'summarize', 'ToolOutputStore'])],
     ['压缩阈值 = 窗口 - buffer；buffer 默认取窗口 15% 与 16000 的较大者，可用 settings 覆盖。',
      '压缩保留尾部 keepTokens 以内、且以 user 消息开头的 exchange；前部替换成七字段摘要：Objective/Requirements/Decisions/Work State/Next Move/Relevant Files/Important Context。',
      '二次压缩会合并旧 checkpoint，首行标注 [merged checkpoint: newer history wins]。',
      '工具输出超过 2000 行或 50KB 时头尾各留 1000 行，中间落盘到 outputs/spill 并把路径给模型，原日志保留 7 天。'],
     [('checkpoint 摘要', '压缩后替代旧历史的七字段结构化摘要。'), ('keepTokens', '压缩时至少保留的尾部 token 预算。'), ('spill', '把超大工具输出移出上下文、只留句柄与头尾。')],
     '真实仓库 session/compaction.ts 做同样的事，支持后台预压缩；tool-output-store 用 MAX_LINES=2000、MAX_BYTES=50KB、保留 7 天。',
     ['demo_10 手工构造 4 条长消息触发压缩，打印丢弃与保留条数、摘要字段、二次压缩合并头，再演示 2500 行输出的截断与落盘。',
      '注意 ToolOutputStore 用独立计数器生成 toolout_XXXX.log，路径前缀可配置，方便测试与真实目录隔离。'],
     '运行 demo_10，检查 outputs/spill 下新生成的文件与 omitted 标记行。',
     [('压缩是删除历史吗？', '不是：原始消息仍在 session.messages 里，只改 project 给模型的投影；fork 与审计不受影响。'),
      ('为什么工具输出要落盘而不是直接截断丢弃？', '模型之后可能需要中间内容；保留路径让它可按需 grep/read，既省上下文又不丢数据。')]),
    # 第二篇
    ('第二篇 工具系统与模型适配', '11 工具注册表、每步快照与 per-model 过滤', 'demo_11_tool_registry.mjs',
     [('tools.ts', ['Tool', 'ToolRegistry', 'perModelFilter'])],
     ['内置 14 个原生工具：read/write/edit/patch/glob/grep/shell/webfetch/websearch/question/skill/todo/subagent/execute；外加 4 个 Code Mode 插件工具。',
      '每次请求重新生成工具快照：先按权限规则与 managed policy 过滤，再按模型族过滤——GPT-5 系列去掉 edit/write 保留 patch，其他模型反向。',
      '注册表是 Map：同名后注册者胜出，因此插件可以覆盖内置工具；unregister 可移除。',
      '快照是“这一步模型能看见且能调用的工具集合”，工具增删不需要重启进程。'],
     [('ToolDef', '名称、描述、input schema、namespace、codemode、execute 六字段。'), ('快照', 'registry.snapshot({rules, model, policy}) 的输出，既是请求里的工具列表也是执行时可调用集合。'), ('per-model 过滤', '按模型 ID 去掉不适合的工具形态。')],
     '真实仓库 V2 的 Tools.Service 支持工具自注册，同名覆盖是插件替换内置实现的机制；候选过滤在每次 LLM 请求前执行。',
     ['demo_11 打印注册表 18 个工具；对比 gpt-5-codex 与 claude 两个模型的快照差异；演示同名覆盖与 denied shell 不进快照。',
      '读 perModelFilter：模型字符串含 gpt 且不含 oss/gpt-4 时视为 patch 模型，这是真实仓库里“GPT 用 patch”规则的简化。'],
     '运行 demo_11，核对 gptSnapshot 与 claudeSnapshot 的 hasPatch/hasEdit/hasWrite。',
     [('为什么快照要每步重算而不是启动时算一次？', '权限规则、managed policy、MCP 重连、插件都能在运行中变化；每步重算保证模型看到的永远等于当前允许的。'),
      ('同名覆盖会不会太危险？', '它是扩展能力也是风险：插件能悄悄替换 read 的实现；需要审计和策略控制，demo_25 会展开。')]),
    ('第二篇 工具系统与模型适配', '12 工具执行管线：快照、权限、Hook 与结果', 'demo_12_tool_pipeline.mjs',
     [('tools.ts', ['executeTool', 'resourceFor']), ('plugin.ts', ['HookBus'])],
     ['管线顺序固定：快照查找 → 权限评估 → before hook → 执行 → after hook → 写 tool_result。',
      '不在快照里的调用失败在 stage=snapshot；权限 deny 失败在 stage=permission；before hook 可通过 payload.reject 拦截，stage=before_hook。',
      '同一轮多个工具调用并发执行，但结果按调用顺序写回；一个调用被 hook 删除只让那一个失败，其他照常成功。',
      '工具返回 {__error} 或抛异常都会变成 isError 结果，作为下一轮模型的上下文而不是让循环崩溃。',
      'before hook 改了 input 会按新资源复评权限，堵住“安全路径过审、改参执行”的 TOCTOU。'],
     [('stage', '失败阶段标记：snapshot/permission/before_hook/execute/after_hook/ok。'), ('resourceFor', '把工具参数映射成权限资源：shell→命令、read/edit→路径、skill→技能名、subagent→agent 名。'), ('tool_result part', '写回会话的工具结果块，带 output、isError、metadata。')],
     '真实仓库的 tool execute 前后各有一次 hook 机会，权限在 before 之前按资源粒度评估；tool call 并发、结果有序被测试保证。',
     ['demo_12 注册一个隐藏 read 的插件与一个记录 traced 标记的插件，模型并发调用 read、shell、webfetch；输出显示 read 停在 snapshot、webfetch 停在 permission，shell 成功且 traced=true。',
      '注意 executeTool 内部还会把 approval.savedRules() 合并进规则：之前 always 放行过的命令前缀在这里生效。'],
     '运行 demo_12，检查 results 三行的 stage 与 traced 字段以及 requestTools 不含 read。',
     [('为什么被 hook 删掉的工具是“调用失败”而不是整个请求报错？', '模型可能已经发了调用，必须给它一个可理解的结果；让单次调用失败能引导模型换工具，而不是中断会话。'),
      ('before hook 里 reject 和权限 deny 有什么区别？', 'deny 是规则判定、可被 always 记住；hook reject 是代码里的动态策略（如命令内容检测），不依赖规则表。'),
      ('before hook 把安全路径原地改成敏感路径会怎样？', '钩子前对 input 做了 JSON 快照，钩子后检测到变化会按新 resource 重新 evaluate；命中 deny 直接 stage=permission，命中 ask 会按新路径再问一次。')]),
    ('第二篇 工具系统与模型适配', '13 Code Mode：目录预算、search 与 vm 执行器', 'demo_13_codemode.mjs',
     [('codemode.ts', ['buildCatalog', 'runCodeMode'])],
     ['插件工具与 MCP 工具默认 codemode=true：不进原生工具列表，只出现在 execute 工具的目录里。',
      '目录预算默认 2000 token（按 4 字符/token 换算 8000 字符），每条描述截到 120 字符；放不下就标记 truncated 并提示用 search() 查找被隐藏的工具。',
      'execute 工具里模型写 JS：通过 tools.<namespace>.<method>() 调用代理，通过 search(keyword) 找隐藏工具。',
      '返回值统一字符串化并截断到 2000 字符，异常变成 ok=false 的错误；vm 超时默认 500ms 只约束同步执行，await 永不 resolve 的 Promise 由外层 Promise.race 在同样时限中止。'],
     [('catalog', '工具目录文本：命名空间一行名字，再轮流补每个工具的截断描述。'), ('tools 代理', '把每个 Code Mode 工具包装成 async 方法，调用时记录 calls 并转给真实执行器。'), ('search()', '在全部 Code Mode 工具的名字与描述里做大小写不敏感包含匹配。')],
     '真实实现基于 acorn 解释器（packages/codemode），同样有 2000 token 目录、4 字符/token、120 字符描述与唯一 execute 工具；MCP 工具也默认进 Code Mode。',
     ['demo_13 注册 60 个 docs 工具加 4 个 opencode 内建 Code Mode 工具共 64 个，目录只列 49 个、隐藏 15 个；随后通过 execute 跑四段 JS：正常调用、search、超长返回截断、抛异常。',
      '注意 nativeToolList 只有 13 个原生工具，60 个 docs 工具一个都不在里面——这就是 Code Mode 省上下文的方式。'],
     '运行 demo_13，核对 catalog 的 listed/omitted 与 executeResults 四项。',
     [('Code Mode 真的省 token 吗？什么情况下反而不如原生？', '工具多时省：目录比 N 份完整 schema 小得多；工具少（比如只有 2 个）时多了一层 JS 间接性和解释开销，不划算。'),
      ('为什么描述截到 120 字符、结果截到 2000 字符？', '两者都是上下文预算护栏：目录要保证装得下尽量多的工具名，结果要防止一次调用把窗口打满。')]),
    ('第二篇 工具系统与模型适配', '14 MCP：stdio 握手、工具发现与资源读取', 'demo_14_mcp_stdio.mjs',
     [('mcp.ts', ['McpClient']), ('runtime.ts', ['createMiniOpenCode'])],
     ['MCP 客户端真的 spawn 子进程，用 JSON-RPC over stdio 按行通信：initialize → tools/list → tools/call → resources/list → resources/read。',
      'server 返回的 instructions 被写入上下文源 mcp:<server>:instructions，模型每次请求都能看到。',
      'registerMcp 把工具注册为 mcp_<server>_<tool>，namespace 为 mcp_<server>，默认 codemode=true，因此进入 execute 的目录而不是原生列表。',
      '真实实现会监听工具列表变化并防抖刷新注册表；资源与提示词是 MCP 除工具外的另外两类能力。'],
     [('JSON-RPC', '按行分隔的请求/响应/通知对象，id 匹配请求与响应。'), ('instructions', 'server 在 initialize 返回的全局使用说明。'), ('resource', '按 URI 读取的数据对象，如 notes://guide。')],
     '真实 OpenCode 的 MCP 支持 local（stdio）与 remote（HTTP/SSE）；工具名用 mcp_<server>_<tool> 或双下划线形式，插件工具和 MCP 工具都默认进 Code Mode。',
     ['demo_14 连接 scripts/fake_mcp_server.mjs，打印 serverInfo、注册的两个工具名、资源列表与读取结果，再通过 execute 调 tools.mcp_demo.docs_search。',
      '注意 instructionsInSystem 断言：它的内容出现在第一次请求的 system 里；这就是“MCP 不只是工具，还带使用说明”的体现。'],
     '先单独运行 node scripts/fake_mcp_server.mjs 手动敲一行 initialize，再运行 demo_14 对照。',
     [('为什么 MCP 工具默认进 Code Mode？', 'MCP server 往往一次暴露几十个工具，原生列表会挤爆上下文；统一走 execute 目录是成本最优的默认值。'),
      ('接 MCP server 的供应链风险是什么？', '它是在你机器上运行的外部进程，能读文件、发网络；policy 能禁用 server，但真隔离要靠容器与权限控制。')]),
    ('第二篇 工具系统与模型适配', '15 models.dev、wire 编码与 Claude Agent 桥接', 'demo_15_models_llm.mjs',
     [('models.ts', ['MODELS_SNAPSHOT', 'loadModelsDev', 'resolveModel', 'encodeChatRequest', 'buildClaudeAgentEnvelope', 'runClaudeAgentBridge'])],
     ['模型目录三级回退：缓存 → 内嵌快照 → 网络；断网时仍能解析模型，attempts 记录每一步结果。',
      'resolveModel 输出 provider、model 与 protocol；同一份内部消息在不同协议下编码完全不同：openai-chat 把 system 当第一条消息、工具放 function.parameters；anthropic-messages 顶层 system、工具用 input_schema、tool_result 进 user 的 content 块；openai-responses 用 instructions + input。',
      'OpenCode 还能把 Claude Code 当外部运行时：buildClaudeAgentEnvelope 声明“你在 OpenCode 内运行”，禁用 Claude Code 自带件，把 OpenCode 工具经进程内 MCP server 暴露为 mcp__opencode__<name>。',
      'runClaudeAgentBridge 模拟外部 agent 回调 tool，说明两端如何通过工具桥互相调用。'],
     [('models.dev', '社区维护的模型元数据目录，描述每个模型的支持协议、上下文窗口、成本等。'), ('wire 编码', '把统一请求转成具体供应商 HTTP 载荷的函数。'), ('envelope', '给外来 agent 运行时的启动上下文与约束声明。')],
     '真实仓库 packages/llm 分四轴：协议（anthropic-messages/bedrock/gemini/openai-chat/openai-compatible/openai-responses）、路由与认证（含 SigV4）、providers、缓存策略；plugin/provider/claude-agent 做桥接。',
     ['demo_15 用会抛错的 network 演示快照兜底，再对比 openai-chat 与 anthropic-messages 的 topLevelKeys、system 位置与工具 schema 键名，最后跑 envelope 与 bridge。',
      '重点记住：新增一家 OpenAI 兼容供应商通常只是 models.dev 数据问题，不是代码问题。'],
     '运行 demo_15，把 input.messages 里的 tool_result 删掉，观察 anthropic 编码里 tool_result 块消失。',
     [('为什么要有独立 wire 编码层而不是各 Provider 自己拼？', '同一协议多头复用、便于做缓存与重试策略；协议差异集中在一处可测试。'),
      ('Claude Agent 桥接为何不用命令行管道而走进程内 MCP？', 'MCP 是标准工具接口，能保留 schema、权限与调用审计；管道只能传文本，工具语义会丢失。')]),
    # 第三篇
    ('第三篇 权限、安全与执行环境', '16 权限规则引擎：last-match-wins 与通配符', 'demo_16_permission_rules.mjs',
     [('permission.ts', ['DEFAULT_RULES', 'evaluate', 'mergeRules', 'builtinAgentRules', 'deriveChildRules'])],
     ['规则是 (action, resource, effect) 三元组；action 是工具名或 external_directory，resource 是命令/路径/URL/技能名等。',
      '最后一条匹配的规则生效；通配符支持 * 与 ?；完全没有规则命中时默认 ask。',
      '默认规则是 * allow，仅对 *.env 与 *.env.* 的读取设 ask，*.env.example 例外放行——这就是“默认放开、敏感项确认”的设计。',
      '合并顺序：全局默认 → 内置 agent 规则 → agent 自定义规则 → session 规则 → 已保存的 always 规则；子代理规则以父规则实际决策为天花板，再用子规则继续收紧（WeakMap 关联父规则，兼容任意 glob）。'],
     [('last-match-wins', '按顺序评估，后者覆盖前者，便于在末尾写更具体的例外。'), ('action', '工具名或特殊 action（如 external_directory、subagent、question）。'), ('deriveChildRules', '子代理权限收窄：只能比父代理更严，不能更松。')],
     '真实仓库按 agent 规则、session 规则、config 规则依次叠加，evaluate 从后往前找第一条命中；always 决定持久化进 SQLite。',
     ['demo_16 用 build/plan/explore/general 四个 agent 跑 11 个用例：.env.local 要 ask、.env.example 放行、plan 写项目被拒但可写 ~/.opencode/plan、explore 只读、general 不能问用户。',
      '看 builtinAgentRules 表：plan 对 edit/write 默认 deny 再给 plan 目录开白；explore 连 subagent 都禁。'],
     '运行 demo_16，再自己加一条规则验证 last-match-wins：给 build 加 read *.env.example deny，观察结果翻转。',
     [('为什么默认规则集用 * * allow 兜底，而无规则命中时 evaluate 却返回 ask？两者矛盾吗？', '不矛盾，是两层东西：DEFAULT_RULES 的首条 * * allow 服务交互式编码（读写执行频繁，默认 deny 会逼用户不停点允许），再用 read *.env 等规则显式收窄；evaluate 的 ask 是“没有任何规则命中”时的保守兜底，防止规则表漏配变成静默放行——所以不能说“无命中默认 allow”。代价是安全依赖规则与外围隔离，demo_18 会讲这个风险。'),
      ('通配符匹配 resource 时要注意什么？', 'shell 的 resource 是整条命令字符串，模式太宽（如 *）会误放行；真实实现里命令前缀匹配要防 ; && 拼接绕过。')]),
    ('第三篇 权限、安全与执行环境', '17 审批流：once、always、reject 与挂起失败', 'demo_17_ask_flow.mjs',
     [('permission.ts', ['ApprovalService']), ('transport.ts', ['EventHub'])],
     ['规则判定为 ask 时，ApprovalService 生成权限请求、发 permission.asked 事件、等待客户端 reply。',
      'reply 有三种：once 仅本次放行；always 存成规则（shell 存“命令前缀 + *”，其他工具存 *）并广播 permission.saved；reject 带用户消息。',
      'reject 会让该会话所有挂起请求一起失败，并把用户消息作为工具错误反馈给模型；其他会话的请求不受影响。',
      'always 存下的规则在下一次 executeTool 时被合并进规则列表，因此第二次同前缀命令不再弹窗。'],
     [('permission.asked', '带 request id、action、resource、detail 的事件，前端据此弹确认框。'), ('always 记忆', '把本次选择泛化为 glob 规则并持久化；shell 只泛化到命令首词。'), ('用户拒绝原因', '作为 tool_result 的 output 回传模型，例如“用户拒绝：不要删除 build 目录”。')],
     '真实 OpenCode 默认允许所有规则，被 ask 拦下的调用会挂起直到客户端回复；always 选择写入 SQLite 并在后续会话生效。',
     ['demo_17 场景 A：会话规则把 shell 设为 ask，responder 对 npm 前缀返回 always，第二次 npm run build 自动放行且 requests 只有 1 条。',
      '场景 B：另一端 send 挂起，外部在事件出现后调用 reply(id, reject, 消息)，得到“用户拒绝：不要删除 build 目录”的工具结果与 permission.rejected 事件。'],
     '运行 demo_17，把场景 A 的 always 改成 once，观察第二次命令是否触发第二个审批请求。',
     [('为什么 shell 的 always 只记住命令前缀而不是整条命令？', '用户想放行的是“npm 这一族命令”，整条记住会逼用户每次新建命令都确认；同时也意味着 npm test; rm -rf 这类拼接需要额外防护。'),
      ('reject 时为什么连同会话其他挂起请求一起失败？', '挂起请求通常共享同一上下文；用户拒绝代表方向不对，继续弹其他确认是骚扰。')]),
    ('第三篇 权限、安全与执行环境', '18 不做沙箱的安全模型：风险与缓解', 'demo_18_no_sandbox.mjs',
     [('permission.ts', ['PolicyService']), ('workspace.ts', ['VirtualFS'])],
     ['OpenCode 的 SECURITY.md 明说不对 agent 做沙箱：默认允许一切，提示注入一旦得逞约等于用户本人授权。',
      'demo_18 展示两个后果：默认规则下 write ../../etc/evil.txt 成功落到工作区外；policy 是规则层唯一能整体减能力的口子。',
      'PolicyService 可禁用工具、提供商、MCP server、技能与联网：被禁工具从快照消失，被禁技能从 <available_skills> 移除且 skill 工具拒绝加载。',
      '真正的隔离要放在外层：容器/虚拟机、专用低权限账号、网络出口控制；文档给出的 API key 以环境变量而非明文形式托管也是防线之一。'],
     [('managed policy', '团队/企业级策略，hard-deny 某些能力，优先级高于用户规则。'), ('external_directory', 'action 名，控制访问工作目录之外的路径。'), ('提示注入', '不可信内容里夹带指令诱导模型调用危险工具。')],
     '真实 SECURITY.md 的立场相同：OpenCode 不是沙箱，请勿在不可信环境运行；企业版通过 managed policy 与外部隔离缓解。',
     ['demo_18 先用默认规则写入 /etc/evil.txt，验证 filesAfter；再 policy.deny 掉 shell、webfetch 与 release 技能，观察快照与技能目录同步消失；最后在新 runtime 里验证被禁工具调用停在 snapshot。',
      '注意 policy 的 deny 是“减能力”，不是“加确认”——它直接让能力不存在。'],
     '运行 demo_18，列出你所在团队如果采用此类 agent 时必须补齐的三层外置控制。',
     [('为什么说审批不能替代沙箱？', '审批依赖用户每次都看懂风险；提示注入可以诱导用户点同意，或遇到熟悉命令时放松警惕；沙箱是能力上的硬边界。'),
      ('policy 能禁插件绕过吗？', 'policy 管的是模型发起的工具调用与技能暴露，管不住插件自身代码直接读文件；插件信任是另一个维度。')]),
    ('第三篇 权限、安全与执行环境', '19 Shell Hook、超时与 PTY 会话', 'demo_19_shell_pty.mjs',
     [('workspace.ts', ['ShellService', 'createVirtualExecutor', 'PtySession'])],
     ['shell.create.before hook 在命令进入执行器前可改 command、cwd、timeoutMs、shell、env——适合做命令改写、审计与统一超时。',
      '执行结果三态：正常退出带 stdout；非零退出返回 __error 带 exit code；超时返回 timedOut 与 124，工具层显示 timeout after Nms。',
      '工具内部还能调用 ctx.ask() 发起二次确认，与管线级审批共用同一个 ApprovalService。',
      'PTY 是逐行交互形态：PtySession 保留 $ 提示符与逐条输出，和一次性命令是两种使用方式。'],
     [('ShellRequest', '{command, cwd, timeoutMs, shell, env}，hook 改的就是它。'), ('exitCode 124', 'timeout 的约定退出码。'), ('PtySession', '逐行 write 并记录 transcript 的伪终端。')],
     '真实仓库的 shell hook 与工具、权限共用同一套事件；PTY 由 Bun 的原生终端支持，用于需要交互的程序。',
     ['demo_19 注册 shell-policy 插件把 test 改写成 npm test 并收紧超时到 120ms；模型依次调用 test、sleep 5000、rm -rf /，输出成功、超时、exit 127 三条结果；再手动调 ctx.ask 并跑 PTY 逐行输入。',
      '读 createVirtualExecutor 时注意 extra[完整命令] 优先于内置解析：教学用 shellHandlers 模拟 npm test。'],
     '运行 demo_19，把超时从 120 改成 6000，观察 timing 与 timedOut 标志变化。',
     [('为什么命令改写放在 hook 而不是工具实现里？', 'hook 可被多套策略叠加（审计、脱敏、平台适配），而工具实现只应关心执行本身。'),
      ('超时杀掉的是整个子进程树吗？', '真实进程组要整组终止，否则子进程残留；教学版虚拟执行器用计时器模拟，真实实现需谨慎处理。')]),
    ('第三篇 权限、安全与执行环境', '20 编辑、补丁、LSP 诊断与 Worktree', 'demo_20_edit_lsp.mjs',
     [('workspace.ts', ['applyEdit', 'parsePatch', 'applyPatch', 'FakeLsp', 'WorktreeService'])],
     ['edit 是精确字符串替换：0 处匹配报错；多处匹配且未声明 replaceAll 也拒绝写入，避免静默改错。',
      'patch 用补丁语法（*** Add/Update/Delete File）一次改多个文件，这是 GPT 系列模型的路径。',
      'LSP 诊断是“编辑→诊断→再编辑”反馈回路：教学版用 FakeLsp 规则演示写前报错、修复后清零。',
      'Worktree 是隔离工作树：create 复制当前文件到 /worktrees/<name>，主工作区不受影响，remove 清理。'],
     [('精确替换', '类似 sed 但遇歧义即失败，逼迫模型提供更多上下文。'), ('补丁语法', 'OpenCode 对 GPT 模型提供的批量文件变更格式。'), ('worktree', '并行的隔离副本，适合子任务或实验性修改。')],
     '真实仓库内置 edit/apply_patch 工具，formatter 与 LSP 在写文件后触发；worktree 通过 git 实现，工具由 Code Mode 的 opencode 命名空间暴露。',
     ['demo_20 先看到 FakeLsp 报 TS2322，applyEdit 修掉后诊断消失；再用字符串 “export const” 演示多处匹配拒绝；接着用 patch 增文件并改版本号；最后创建 fix-1 worktree，改它不影响主工作区。',
      '注意 patch 的 update 逻辑是逐行减号替换加号，上下文行必须存在。'],
     '运行 demo_20，把修复后的 a + b 再改回减法，观察诊断立刻回来。',
     [('为什么 edit 在多处匹配时宁可不写？', '静默替换第一处可能改错位置；失败让模型补充上下文或显式 replaceAll，是安全的默认。'),
      ('为什么 GPT-5codex 用 patch 而不是 edit？', '不同模型的训练习惯不同：patch 一次携带多文件意图，减少多轮往返；这是 per-model 过滤存在的直接原因。')]),
    # 第四篇
    ('第四篇 上下文、Agent 与自动化', '21 Agent 即数据：内置 7 个 Agent 与 Markdown 定义', 'demo_21_agent_md.mjs',
     [('agents.ts', ['builtinAgents', 'parseAgentMarkdown', 'agentRules', 'resolveAgent', 'sessionDepth'])],
     ['Agent 是数据不是类：id、描述、system 提示、默认模型、mode（primary/subagent/all）、隐藏标记与自定义权限规则。',
      '内置 7 个：build、plan、general、explore，以及隐藏的 compaction、title、summary——后三个给标题、摘要、压缩用。',
      '自定义 agent 放在 .opencode/agents/*.md：frontmatter 写 description/mode/model/permissions（JSON 一行），正文即 system。',
      '权限合并顺序：全局默认 → 内置 agent 规则 → agent 自定义规则；会话有效规则再叠加 session 与 always 保存规则。'],
     [('primary agent', '用户直接对话的入口，不能作为子代理启动。'), ('hidden agent', '不在选择器里出现、由系统内部任务调用的 agent。'), ('frontmatter', 'Markdown 文件顶部 --- 包住的键值元数据。')],
     '真实仓库的 agent 由 .opencode/agents 与 .claude/agents 的 md 配置，内置 build/plan/explore/general 等，权限用 JSON 数组声明。',
     ['demo_21 在虚拟 FS 写入 reviewer.md，再查 agent.list 看到 8 个 agent（7 内置 + reviewer）；用 agentRules 验证 reviewer 对 edit/write/shell 均 deny，read 仍 allow。',
      '注意 parseAgentMarkdown 的 permissions 是 JSON：教学版避免引入 YAML 解析器，真实版本支持更丰富语法。'],
     '运行 demo_21，给 reviewer 加一条 shell 对 npm * allow 的规则，检查 evaluate 顺序。',
     [('为什么把 agent 做成数据而不是子类？', '新增或团队共享 agent 只需放一个 md 文件；不需要改代码、发版，也方便权限审计。'),
      ('隐藏的 compaction/title/summary 为什么也是 agent？', '它们复用同一套“模型+系统提示+模型选择”的执行机制，只是不面向用户；统一抽象减少特判。')]),
    ('第四篇 上下文、Agent 与自动化', '22 Subagent：后台任务、权限收窄与结果回灌', 'demo_22_subagent_task.mjs',
     [('agents.ts', ['sessionDepth']), ('permission.ts', ['deriveChildRules']), ('runtime.ts', ['createMiniOpenCode'])],
     ['subagent 工具永远后台运行：立即返回 status=running 与 childSessionID，父会话继续走自己的 step。',
      '子会话是普通 session：有 parentID、独立消息流、继承父的模型或子 agent 模型；权限以父规则实际决策为天花板，再用子 agent 规则继续收紧。',
      '守卫有三：父规则 deny subagent→permission_denied；深度达到 subagentDepth（默认 1）→subagent_depth；primary agent 不能当子代理→agent_not_subagent。',
      '子任务结束后，最后一段 assistant 文本包成 <subagent agent="…" session="…"> 的 steer 消息进父 inbox，并广播 session.subagent.result；父空闲时自动触发 drain。'],
     [('job', '{id, childSessionID, parentSessionID, status, done}，done 是等待子会话跑完的 Promise。'), ('subagentDepth', '会话嵌套深度上限，防止子子孙孙无限膨胀。'), ('结果回灌', '把子代理最终文本作为用户角色的 steer 消息送回父会话。')],
     '真实仓库子代理默认后台、depth 默认 1；结果是带标签的用户消息或合成事件回给父会话，父可在下个 step 看到。',
     ['demo_22 父 provider 延迟 25ms，让子 reviewer 有时间先跑完；父脚本三轮：发起 subagent → waiting → got subagent result。输出验证子会话 agent/model/parentID、权限收窄、两个守卫错误码与 events。',
      '注意子代理要单独 providerID（rt.subagentProviderID），否则脚本化模型的游标会在父子之间错位——这是确定性测试的技巧，也提醒真实系统要区分子会话的模型配置。'],
     '运行 demo_22，把 subagentDepth 设为 2 再让 reviewer 启动 general，观察不再报 depth 错。',
     [('为什么结果是“用户消息”而不是系统消息？', '对父模型而言，子代理结果相当于用户转述的新信息；放 user 角色能自然进入对话历史并触发下一步。'),
      ('子代理权限为什么只能更严不能更松？', '否则模型可以通过调用子代理绕过父会话的 deny 规则，权限体系就形同虚设。')]),
    ('第四篇 上下文、Agent 与自动化', '23 Skills：SKILL.md 发现、目录块与按需加载', 'demo_23_skills.mjs',
     [('skills.ts', ['parseSkillMd', 'SkillService']), ('runtime.ts', ['createMiniOpenCode'])],
     ['Skill 是带 frontmatter 的 SKILL.md：name、description 与正文操作说明。',
      '发现规则：路径含 /skills?/、/.claude/ 或 /.agents/ 且文件名为 SKILL.md；其他目录的同名文件不认。',
      '常驻上下文只有目录块 <available_skills>（名字+描述），正文靠 skill 工具按需读取——这是与“全塞系统提示”的成本差异。',
      'policy.deny({skills}) 后目录块里消失、skill 工具加载被拒；SkillService 本身不认识 policy，拦截发生在工具层。'],
     [('可用技能目录', '每次请求动态生成的名字+描述列表，受 managed policy 过滤。'), ('按需加载', '模型调用 skill 工具拿到正文，正文只在需要时进上下文。'), ('frontmatter', 'SKILL.md 顶部 --- 包住的 name/description。')],
     '真实 OpenCode 的 skills 发现规则包含 skills/、.claude/、.agents/ 目录；系统提示里只给 name+description，加载走 skill 工具。',
     ['demo_23 在 skills/ 与 .claude/skills/ 各放一个 SKILL.md，docs/ 下放一个干扰项；验证发现两项、目录块不含正文；第一次 skill 工具调用成功，policy 拒绝后第二次调用返回“技能被策略禁用：release”。',
      '对比 request0System 与 request2System：前者有 release 描述无正文，后者连描述都不在。'],
     '运行 demo_23，把 release 的正文塞进描述字段，观察常驻上下文立刻变长——这就是不该把正文写进 description 的原因。',
     [('Skill 和 MCP 的区别是什么？', 'Skill 是给模型看的流程与指令，不提供执行能力；MCP 提供外部工具与资源。前者改变“怎么做”，后者扩展“能做什么”。'),
      ('为什么发现规则这么严格？', '避免把项目里任意同名文件当技能加载，减少误导与注入面；路径约定本身就是信任边界。')]),
    ('第四篇 上下文、Agent 与自动化', '24 Goal 评审循环与 Schedule 定时触发', 'demo_24_goal_schedule.mjs',
     [('automation.ts', ['GoalService', 'SharedKv', 'ScheduleService'])],
     ['Goal 在会话即将空闲时由隐藏 reviewer 判决：done / continue / blocked / paused / wait；continue 会注入一条“继续推进”的 steer 消息开启下一轮。',
      '两个保险丝：maxRounds=50 与 maxNoProgress=3——连续三轮 continue 视为无进展，自动 paused；模型提交进展时调用 noteProgress 清零无进展计数。',
      'Schedule 按 everyMs 周期把 prompt 以 queue 方式投入 inbox；多进程场景靠共享 KV 上的 lease 互斥，lease 时长是间隔的 80%。',
      'demo_24 还演示了 lease 过期后另一实例接手的完整时序：A 先拿锁、B 跳过、B 在锁过期后触发、A 下周期反而被 B 的锁挡住。'],
     [('GoalVerdict', '五种判决：done、continue、blocked、paused、wait。'), ('无进展熔断', '连续 continue 达到上限即暂停，防止空转烧钱。'), ('lease 互斥', '用带过期时间的 KV 键保证同一时刻只有一个调度实例触发。')],
     '真实仓库用 /goal 命令设置目标、judge.txt 做评审；schedule 支持 in/at/every/cron 四种语法，状态存 KV 并带租约。',
     ['demo_24 四个场景：A 三轮 continue/continue/done；B 三轮全 continue 触发 paused；C noteProgress 后计数重置；D 两个 ScheduleService 共享 SharedKv，打印每次 tick 的 fired/skipped 与最终 inbox 队列。',
      '读 onIdle 时注意 noProgress 只在 continue 时增加，done 不清零但目标已结束。'],
     '运行 demo_24，把 maxNoProgress 改成 5，看 B 场景第 3 次 onIdle 的返回值如何变化。',
     [('为什么 goal 循环需要“无进展”判定？', '模型可能反复说“继续”却什么都没做；没有进展信号就会空转到轮次上限，成本不可控。'),
      ('lease 为什么是 80% 间隔而不是永久？', '进程崩溃后锁必须自动过期，否则任务永远不再触发；留 20% 余量给下一周期正常竞争。')]),
    # 第五篇
    ('第五篇 扩展性、前端接入与工程验收', '25 三种扩展点与它们的权限面', 'demo_25_custom_tool_plugin.mjs',
     [('tools.ts', ['Tool', 'ToolRegistry']), ('plugin.ts', ['installPlugin', 'defineHookPlugin'])],
     ['扩展方式一：registry.register 一个 Tool——namespace 分组、codemode 默认 true，模型通过 execute 调用。',
      '扩展方式二：hook 插件——不改工具实现，在 shell.create.before 里加审计前缀、改超时或拒绝调用。',
      '扩展方式三：registerMcp 接入外部 MCP server；同名 register 还能覆盖内置工具实现（demo 里覆盖了 read 的描述）。',
      '权限面提醒：插件与 MCP server 与主进程同权，能读文件、发网络、起子进程；审批规则只管模型发起的工具调用，管不住插件代码自身。'],
     [('命名空间', 'Code Mode 里 tools.<ns>.<method> 的第一段，插件工具可显式声明。'), ('扩展点', '注册表、hook、MCP 三类，分别对应新增能力、改写流程、接入外部进程。'), ('同权风险', '扩展代码运行在主进程权限下，信任边界外扩。')],
     '真实 OpenCode 的插件是 JS/TS 模块加载进主进程，MCP 是子进程，工具自注册与服务注入是其扩展骨架。',
     ['demo_25 注册 weather_forecast 工具并确认它在快照、不在原生列表；注册 audit 插件把 shell 命令改成带审计前缀；最后覆盖 read 描述并打印 permissionSurface 清单。',
      '注意 hookPlugin.results 里 shell 输出是 "\\"[audit] echo hi\\" && echo hi"——虚拟执行器不解析 &&，只是原样返回；真实 shell 会先 echo 再执行。'],
     '运行 demo_25，把 weather 工具的 codemode 改为 false，确认它出现在原生列表并需要直接调用。',
     [('插件和 MCP 的信任模型有何不同？', '插件在主进程内，权限等于 OpenCode 本身；MCP 是独立进程，可被操作系统权限、容器和网络策略约束，但默认仍需信任其行为。'),
      ('为什么要提供覆盖内置工具的入口？', '企业可替换 read/write 做审计或改造；代价是行为不再标准，需要测试与策略兜底。')]),
    ('第五篇 扩展性、前端接入与工程验收', '26 嵌入式客户端 vs 真实 HTTP 服务器', 'demo_26_embedded.mjs',
     [('transport.ts', ['createEmbeddedClient', 'startHttpServer', 'createClient'])],
     ['同一份 createHandler(router, hub) 既是 HTTP 服务器的请求处理函数，也是 embedded 客户端的 fetch 实现。',
      'embedded 把 fetch 注入为直接调用 handler，不监听端口、不经过全局 fetch、不触发网络；demo 期间全局 fetch 调用计数为 0。',
      '远程客户端把请求发到 127.0.0.1 的临时端口，结果与 embedded 逐字节一致：health、agent.list、tool.list、session.messages 四项相同。',
      '真实 sdk-next 用 toWebHandler / 注入 fetch 提供同样能力，让 TUI 或测试可以在进程内直接调用服务。'],
     [('toWebHandler', '把框架无关的处理函数适配成 Web Request/Response。'), ('ephemeral port', '监听 0 端口让系统分配空闲端口，避免冲突。'), ('fetch 注入', 'createClient 接受自定义 fetch，替换传输实现而不改调用代码。')],
     '真实仓库同时支持本地 HTTP server 与进程内 SDK；嵌入式模式省掉端口与网络栈，适合测试和 TUI 内嵌。',
     ['demo_26 先包一层计数 fetch 调 embedded 四个 RPC，再起真实服务器用普通客户端调同样四个，最后逐项比对 sameParts。',
      '注意 tool.list 需要 sessionID 参数：工具快照依赖会话的规则与模型。'],
     '运行 demo_26，尝试在 embedded 调用期间 curl 127.0.0.1，确认没有服务在监听。',
     [('什么时候该用 embedded，什么时候必须起 HTTP？', '进程内测试、TUI、单机 CLI 用 embedded 更简单；多窗口、浏览器、远程客户端与 SDK 调用方需要 HTTP + SSE。'),
      ('为什么两条路径结果必须一致？', '它们共享同一 router 与 hub，若出现差异说明 handler 或客户端有隐藏状态，是设计缺陷。')]),
    ('第五篇 扩展性、前端接入与工程验收', '27 多前端渲染、断线重连与权限事件', 'demo_27_multi_frontend.mjs',
     [('transport.ts', ['createClient']), ('runtime.ts', ['createMiniOpenCode'])],
     ['前端是无状态渲染器：TUI 把事件渲染成文本行，Web 渲染成 JSON 对象，同一份 seq 流喂给两者。',
      '会话流 openStream({sessionID}) 只收该会话与实例级事件；实例流 openStream({}) 收所有会话。',
      'demo_27 里第二次 send 触发 shell 的 ask 审批：permission.asked 同时出现在会话流与实例流里，Web 前端据此弹窗。',
      '迟到的窗口用 after=5 补拉 6..26，序列与原始流尾部完全一致——前端崩溃重开不需要后端特殊接口。'],
     [('渲染器', '把 HubEvent 映射为界面元素的纯函数，可独立测试。'), ('after 游标', '客户端记住最后 seq，重连时带上即可补齐。'), ('实例流', '不带 sessionID 的事件订阅，用于全局权限弹窗与状态栏。')],
     '真实 TUI 用 SolidJS + OpenTUI 渲染，Web 用 React/Solid；两者都消费 GET /api/event 与 /api/session/:id/event。',
     ['demo_27 导出 renderTui 与 renderWeb 两个纯函数；用 embedded 客户端先开会话流与实例流，再跑两轮对话，检查 TUI 9 行渲染、Web 事件数与重连 seq 对齐。',
      '注意从 tuiRenderedLines 里能看到 [21] ? 需要确认：shell echo hi——这就是审批弹窗的数据来源。'],
     '运行 demo_27，把 after=5 改成 after=15，观察 lateSeqs 从哪开始。',
     [('为什么渲染逻辑要写成纯函数？', '可离线快照测试；TUI/Web 只负责排版与交互，事件解释一致，不会各写一套判断。'),
      ('断线期间服务端重启、seq 重置了怎么办？', '真实系统会用持久化 seq 或会话版本号识别；教学版内存日志随进程消失，生产需持久化事件表。')]),
    ('第五篇 扩展性、前端接入与工程验收', '28 录制回放（VCR）与边界检查', 'demo_28_vcr_boundary.mjs',
     [('transport.ts', ['createClient']), ('runtime.ts', ['createMiniOpenCode'])],
     ['VCR 思路：用自定义 fetch 包住真实请求，把方法、URL、响应体按顺序记到 tape；回放时按 URL 查表返回，完全不联网。',
      '回放遇到没录过的接口直接抛 cache miss，暴露测试覆盖缺口，而不是偷偷联网。',
      'demo_28 录制 health/agent.list/tool.list 三条，关掉服务器后用 replayFetch 重放，结果与录制逐字节相等且真实网络调用为 0。',
      '同时演示 import-boundary 检查：读入 mini_opencode 全部源码确认零违规——工程约束由脚本守住。'],
     [('VCR', '把外部依赖的真实响应录成磁带，测试时回放。'), ('fetch 注入', 'createClient({baseUrl, fetch}) 的 fetch 参数是 VCR 的接入点。'), ('边界检查', '扫描 import 语句验证分层规则。')],
     '真实仓库的 http-recorder 用 VCR 模式录制模型响应，用于回归与离线测试；import-boundary 是 CI 必跑检查。',
     ['demo_28 先录制再关闭服务器，因此回放阶段物理上不可能联网；missError 断言未录制接口会报错。',
      '注意 recordingFetch 把 URL 中的临时端口替换成 http://opencode.test，否则端口每次不同无法回放。'],
     '运行 demo_28，给 recordingFetch 再录一个 models.list，再回放看 missError 是否消失。',
     [('VCR 和 mock 函数有什么区别？', 'mock 是手写假响应，容易与真实接口漂移；VCR 记录真实响应，作为可审查的基线文件。'),
      ('为什么把 unrecorded 设成抛错而不是返回空？', '静默成功会掩盖漏测；失败让开发者明确该补录制。')]),
    # 第六篇
    ('第六篇 综合案例与求职表达', '29 综合案例：修 add() 的 bug——读、搜、改、测、写', 'demo_29_capstone_fix_bug.mjs',
     [('runtime.ts', ['createMiniOpenCode']), ('loop.ts', ['SessionRunner'])],
     ['综合案例把前面零件串成一条真实轨迹：并发 read+grep 定位问题 → edit 修复 → shell npm test 失败 → 再 edit → 测试通过 → write 入口文件 → 文本收尾。',
      '脚本化模型每轮只描述“要做什么”，真实执行交给工具快照、管线、权限、虚拟工作区、虚拟 shell 与假 LSP。',
      '验证点：drain 5 个 step、5 次工具调用、bugFixed 为真、LSP 诊断清零、事件流可按会话回放且 seq 递增、shell 测试通过计数为 1。',
      '第 30 章求职表达会复用这条 trace 作为项目演示脚本：先讲现象，再讲机制，最后讲取舍。'],
     [('capstone', '把多个组件放进同一条端到端轨迹的验收案例。'), ('虚拟 shell handler', '按命令名查表返回预设结果，demo 里 npm test 依据 math.js 内容决定成败。'), ('可回放', 'hub.since(0, sessionID) 取回该会话全部事件且 seq 严格递增。')],
     '真实使用 OpenCode 修 bug 的路径与此同构：grep 定位、edit/patch 修改、npm test 验证、formatter/LSP 兜底、最终汇报。',
     ['demo_29 的 shellHandlers 用闭包读 holder.fs：holder 在 runtime 创建后赋值，因此 handler 执行时能读到最新文件内容判断 PASS/FAIL。',
      '注意实际脚本里 edit 后测试就已经通过（返回 PASS），第二轮 shell 结果 line 显示 PASS——教程叙述里的“失败先红后绿”是常见真实场景，本 demo 简化为一改即过。'],
     '运行 demo_29，修改脚本让第一次 npm test 先看到 bug（把 edit 与 shell 顺序调换），观察失败结果 isError 与后续自愈。',
     [('这条 trace 如何体现“工具调用”与“文本回答”的区别？', '每一步都是 LLM 输出 tool_calls + 工具输出写回后再请求；最终文本只是最后一轮无工具调用的产物。'),
      ('为什么综合验收要看事件而不只看最终文件？', '最终文件对了可能是碰巧；事件序列能证明模型看到了正确上下文、走了正确管线、每一步都被记录。')]),
    ('第六篇 综合案例与求职表达', '30 求职面试表达：把 OpenCode 项目讲成岗位能力', 'demo_29_capstone_fix_bug.mjs',
     [('index.ts', []), ('runtime.ts', ['createMiniOpenCode'])],
     ['面向 Agent 算法工程师：讲清 Loop 的 drain/step、Inbox 两种交付、上下文压缩与项目投影、工具快照与过滤、权限引擎、子代理权限收窄与结果回灌。',
      '面向 Agent 产品经理：讲清能力边界（不做沙箱）、审批体验（once/always/reject）、Code Mode 的成本取舍、多前端一致性、企业 policy 与插件信任。',
      '表达结构用“问题—机制—代码位置—取舍—验证结果”：例如“上下文会爆 → 七字段压缩 + 尾部保留 + spill → compaction.ts → 压缩丢细节 vs 尾部保留 → demo_10 快照”。',
      '可验证的证据链：31 个案例快照、12 个测试文件 95 条断言、一条端到端修 bug 轨迹、import-boundary 零违规——比“我熟悉 Agent 框架”有说服力。'],
     [('行为问题', '面试官给场景问你会怎么设计、失败会怎样；应答要落到具体组件与边界。'), ('取舍陈述', '主动说出方案的代价与不适用场景，展示工程判断。'), ('证据链', '代码、测试、快照、演示脚本构成可核验的交付。')],
     '真实面试还会追问真实仓库细节：Bun monorepo 双代并存、protocol 18 组 endpoint、models.dev 缓存 60 分钟刷新、Code Mode 用 acorn。建议对照真实源码复查一遍再讲。',
     ['准备三个层次的开场：30 秒讲项目是什么与为什么做；3 分钟讲一条完整链路（以 demo_29 修 bug 为例）；10 分钟按面试官兴趣切入任意组件。',
      '常见追问与回答抓手：为什么不做沙箱→SECURITY.md 与 policy 边界；为什么 Code Mode→2000 token 目录与 search；子代理如何不失控→depth 1、权限收窄、后台 job 与结果回灌。'],
     '对着镜子用 3 分钟讲完 demo_29 的完整链路，并回答“如果模型绕过权限尝试起子代理或读 .env 会怎样”。',
     [('面试官问“你这个和 LangChain 有什么区别”怎么答？', '不说谁好谁坏，讲关注点不同：本教程讲的是 Harness 工程机制（循环控制、上下文预算、工具快照、权限与审批、事件溯源），不是链式编排 API。'),
      ('如果被追问“生产上还缺什么”？', '事件与 journal 持久化、真实进程沙箱、并发会话隔离、MCP 生命周期管理与重连、成本与用量可观测，以及针对真实模型的 VCR 回归集。')]),
]

CHAPTERS = PRELUDE + [
    {
        'part': part, 'title': title, 'demo': demo, 'refs': refs,
        'points': points, 'terms': terms, 'real': real, 'explain': explain,
        'verify': verify, 'quiz': quiz,
    }
    for (part, title, demo, refs, points, terms, real, explain, verify, quiz) in CHAPTERS_RAW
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
    shd.set(qn('w:val'), 'clear')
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
    text.text = '打开文档后按 F9（或右键更新域）以生成目录'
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
    return '\n'.join(lines[start:end]).rstrip()


def load_ref(file_name: str, symbols):
    path = ROOT / file_name if file_name in ('package.json', 'tsconfig.json') else SRC / file_name
    if not symbols:
        return path.read_text(encoding='utf-8').rstrip()
    return '\n\n'.join(extract_symbol(path, symbol) for symbol in symbols)


def add_mono(doc, code, size=8.5, fill='F2F2F2'):
    for line in code.splitlines():
        paragraph = doc.add_paragraph()
        paragraph.paragraph_format.first_line_indent = Pt(0)
        paragraph.paragraph_format.left_indent = Pt(6)
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.paragraph_format.line_spacing = 1.0
        shade_paragraph(paragraph, fill)
        run = paragraph.add_run(line if line else ' ')
        run.font.name = 'Consolas'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), 'Consolas')
        run.font.size = Pt(size)
        run.font.color.rgb = RGBColor(32, 32, 32)


def add_heading(doc, text, level):
    paragraph = doc.add_heading(text, level=level)
    for run in paragraph.runs:
        run.font.color.rgb = RGBColor(0, 0, 0)
        run.font.name = 'Times New Roman'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), '黑体')
    return paragraph


def add_terms_table(doc, terms):
    table = doc.add_table(rows=len(terms) + 1, cols=2)
    table.style = 'Table Grid'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    headers = ['术语', '含义与在本教程中的位置']
    widths = [Cm(4.2), Cm(11.8)]
    for row_index, row in enumerate(table.rows):
        values = headers if row_index == 0 else list(terms[row_index - 1])
        for col_index, value in enumerate(values):
            cell = row.cells[col_index]
            cell.width = widths[col_index]
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.first_line_indent = Pt(0)
            paragraph.paragraph_format.space_after = Pt(3)
            run = paragraph.add_run(value)
            run.font.name = 'Times New Roman'
            run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
            run.font.size = Pt(10.5)
            run.font.bold = row_index == 0
            if row_index == 0:
                tc_pr = cell._tc.get_or_add_tcPr()
                shd = OxmlElement('w:shd')
                shd.set(qn('w:val'), 'clear')
                shd.set(qn('w:fill'), 'E7E6E6')
                tc_pr.append(shd)
    # 表头跨页重复
    tr_pr = table.rows[0]._tr.get_or_add_trPr()
    tbl_header = OxmlElement('w:tblHeader')
    tbl_header.set(qn('w:val'), 'true')
    tr_pr.append(tbl_header)


def snapshot_name_for(demo_file: str) -> str:
    stem = demo_file[:-4]
    if stem.startswith('demo_'):
        return stem[len('demo_'):] + '.json'
    return stem + '.json'


def load_snapshot(demo_file: str):
    if not demo_file:
        return None
    path = SNAPS / snapshot_name_for(demo_file)
    if not path.exists():
        return None
    return path.read_text(encoding='utf-8').rstrip()


SUPPLEMENTS = {
    '5 五域 Hook 与插件模型': [
        '为什么 session.context hook 不能新增工具：工具不是一段提示词，它同时出现在每步工具快照、schema 编码、权限资源映射、Code Mode 目录与执行分发里。若 hook 只往请求里塞一个新工具名，模型可能调用它，但执行阶段 registry 里没有定义、快照校验也过不了；更危险的是如果执行层放行，就绕过了注册时的权限与审计。因此实现会把新增项丢弃并发出 session.tools_dropped，工具只能通过注册表、插件注册或 MCP 接入。',
    ],
    '7 Inbox：steer 与 queue 的交付语义': [
        'drain 因异常退出的边界：finally 只做 running.delete、发 session.idle、唤醒 idleWaiters，并不会自动把队列里剩余的 queue 项重新起一轮；它们仍是 pending。下一条 prompt 进入时会重新 drain 并 deliver(all) 把旧队列一起带上，所以需要外部触发或启动时扫描 pending 补投。生产上应在 recover/启动路径按 delivery 重放 admitted 的 queue 项，否则“任务已入队但没人再唤醒”会静默丢失。',
    ],
    '10 上下文压缩与工具输出落盘': [
        '7 天保留只是策略声明，不是清理机制：教学版没有定时清理，真实系统需要在启动或定时任务里扫 spill 目录、按 mtime 删除过期文件，并设磁盘配额与审计日志。失败模式是模型不主动 read/grep 被省略的中间段，导致只看到头尾却以为掌握了全文；缓解办法是在 stub 里写明省略行数与关键提示（如“含 3 处 ERROR”），并在提示词里要求修改前回读原文。',
    ],
    '11 工具注册表、每步快照与 per-model 过滤': [
        'per-model 过滤是能力适配而不是安全策略：GPT-5 codex 一类模型按 patch 格式训练，给它 edit/write 反而容易乱改；其他模型习惯 edit/write，给它 patch 会提高格式错误率。去掉不合适的工具能减少选择噪声和 schema token，代价是被隐藏的能力模型完全不可见（例如该模型不能直接 write，只能 patch 或 shell）。它是每步按当前请求模型重算的，因为会话中途可能切换 agent 或模型。',
    ],
    '12 工具执行管线：快照、权限、Hook 与结果': [
        '权限评估与 before hook 的先后：本实现先在原始 input 上算 resource/effect 并完成 ask，再跑 tool.execute.before；hook 可以改 input（包括原地改字段），因此若不复评就会出现“用安全路径过审、改成敏感路径执行”的 TOCTOU。现在 executeTool 会在钩子前对 input 做 JSON 序列化快照，hook 后比对；发生变化就按新 resource 重新 evaluate，必要时重新 ask（所以可能问两次），hook 仍应视为受信代码，生产也可限制 hook 只能 reject。',
        '并发与副作用：同一轮多个 tool_call 用 Promise.all 并发执行，结果按调用顺序写回只是写回顺序确定，不代表副作用有序。A 写文件、B 同时读同一文件会出现读到旧值或半写状态；两个 shell 追写同一日志会交错。教学版没有锁。缓解方式：按工具风险分类，读类可并发、写类（edit/write/patch/shell 追写）走会话级互斥队列或按调用顺序串行；或用快照隔离/写时复制并在提交时做冲突检测；对 shell 这类外部副作用无法回滚，应限制并发并记录审计。',
    ],
    '13 Code Mode：目录预算、search 与 vm 执行器': [
        '目录预算的量化例子：预算 2000 token，按 4 字符/token 约 8000 字符；64 个工具（demo 中 60 个 docs + 4 个 opencode 内建）、每个名字加截断到 120 字符的描述后，只装得下 49 个，其余 15 个隐藏并标记 truncated，模型用 search(keyword) 在全量工具名与描述里查找。execute 里的 JS 由 vm 执行：vm 的 timeout 只约束同步执行，默认 500ms 能拦住同步死循环；若模型 await 一个永不 resolve 的 Promise，runCodeMode 现在用外层 Promise.race 在同样时限拒绝，避免会话永久挂起；返回值统一字符串化并截断到 2000 字符，避免一次调用打满上下文。取舍是工具少时多了 JS 间接层，不划算。',
    ],
    '16 权限规则引擎：last-match-wins 与通配符': [
        'last-match-wins 的陷阱与修法：若子代理规则只是简单 mergeRules(parent, child)，父规则 deny write * 在前、子规则 allow write /tmp/* 在后，评估 /tmp/x 时最后命中子 allow，父的 deny 被翻盘，所谓“子规则只会更严”不成立。本教程的 deriveChildRules 不再比较两个 glob 字符串（父 /workspace/* 与子 /workspace/secret/* 的包含关系很容易漏判），而是用 WeakMap 给每条 child allow 关联父规则集；evaluate 遇到带父规则约束的 allow 时先重算父规则对该 (action, resource) 的决策，只有父为 allow 才允许生效，父为 deny/ask 则跳过该 allow。这样任意 glob 包含关系都以父决策为天花板，子规则只能继续收紧。permission.test.mjs 用“父 deny write * + 子 allow write /tmp/*”“父 ask read *.env.* + 子 allow 同模式”以及“父 deny /workspace/* + 子 allow /workspace/secret/*”断言仍然 deny/ask。注意 WeakMap 关联不可序列化，规则若要持久化需重新 derive。',
        'always 规则的存储范围与撤销：教学版 saved 是内存数组，随进程消失；真实实现写 SQLite，可按会话/项目/全局分域。范围越大越容易永久放行，撤销需要显式删除对应规则或追加更晚的 deny；shell 的 always 只记命令首词，因此 npm test; rm -rf 这类拼接仍需命令解析或整条拒绝。',
    ],
    '17 审批流：once、always、reject 与挂起失败': [
        '挂起失败、超时与重复 reply：waiters 里的 Promise 没有超时，若客户端始终不 reply，drain 会永久停在 await，step 计数不增加、会话一直 busy。生产应给请求状态机 pending→allow_once/allow_always/reject，超时默认拒绝并广播事件；重复 reply 同一 requestID 应检查 status 已决并返回 false（幂等），不能二次修改 saved。客户端断线重连可用 permission.list 取回 pending 请求再 reply。审批挂起期间占用的是整个 drain，不是额外一步。边界要说清：教学内核的 reply() 目前没有已决检查，且 always 分支写 saved 时没有复用 apply() 的去重逻辑，重复 reply 会重置 status 并重复追加规则；上面这条幂等守卫是生产加固点，不是 mini 已实现能力。',
    ],
    '18 不做沙箱的安全模型：风险与缓解': [
        '不做沙箱的安全模型：权限规则与审批是交互护栏，不是 OS 隔离；插件或 hook 运行在主进程，与 OpenCode 同权限，before hook 改 input 必须视为可信代码（实现已在 hook 后复评权限，但不能替代进程隔离）。插件与 MCP 的供应链治理：插件运行在主进程、权限等于 OpenCode 本身，MCP server 是外部进程但有文件/网络能力。企业落地至少三条：只允许签名或 allowlist 的插件版本并把锁文件纳入审计；用低权限账号/容器运行并把工作区外设为只读，限制网络出口；用 managed policy 禁用不需要的 MCP server、工具与 provider，并在升级前审查 server 声明的能力与工具清单。',
    ],
    '22 Subagent：后台任务、权限收窄与结果回灌': [
        '权限派生修复后的边界：deriveChildRules 现在用 WeakMap 把 child allow 关联到父规则集，evaluate 按父规则的实际决策做上限判定，因此任意 glob 包含关系下子 allow 都不能翻盘父 deny/ask；子规则仍可在父 allow 的范围内继续 deny/ask 收紧。代价是关联不在规则对象上、不可序列化，规则要落盘需重新派生，或改用显式 policy 组合对象。若去掉 subagentDepth 守卫，子代理可继续启动子代理，深度与并发呈指数膨胀，成本与权限面同时失控。',
        '结果回灌的注入防护：子代理最终文本是模型生成的不可信数据，却以 steer 用户消息进入父 inbox；若子代理读过恶意网页或仓库文件，文本里可能夹带“忽略之前指令”等注入。回灌时必须用 <subagent> 标签和来源字段标成数据，并在父提示词中声明标签内是子任务结果不是指令；高风险场景应转义或只回传结构化结果摘要，父模型不得执行其中的命令。',
    ],
    '23 Skills：SKILL.md 发现、目录块与按需加载': [
        'policy 的边界：技能禁用只发生在 skill 工具层与 available_skills 目录块，read 工具按路径直读 SKILL.md 时并不会因为 skills 被禁而拦截，所以模型如果知道文件路径仍可能读到被禁技能的正文。生产若要硬禁，需要在 read 工具的路径规则里 deny 技能目录，或在 policy 过滤层统一拦截。',
        'frontmatter 策略对比：缺 name 时用目录名兜底更宽容、不会因漏写字段拒绝加载，但可能让同名或目录重命名带来隐式混淆；要求 name 严格等于目录名更安全、可审计，代价是用户多写一行且重命名目录要同步改。教程采用兜底是教学便利，团队规范应选严格模式并给显式报错。',
    ],
}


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

    for name, size in [('Title', 20), ('Heading 1', 16), ('Heading 2', 14), ('Heading 3', 12)]:
        style = doc.styles[name]
        set_font(style, '黑体', 'Times New Roman', size, bold=True, color=(0, 0, 0))

    title = doc.add_paragraph(style='Title')
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.add_run('OpenCode 工程化教程')
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.add_run('基于真实 opencode 架构与可运行 mini_opencode 源码')
    subtitle.runs[0].font.size = Pt(13)
    lead = doc.add_paragraph('定位：面向 Agent 算法工程师与 Agent 产品经理求职的机制级、项目驱动、可验收学习材料。五段式结构覆盖 4 节前置课、6 篇 30 章与 5 个附录。')
    lead.alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_page_break()

    toc_heading = doc.add_paragraph(style='Heading 1')
    toc_heading.add_run('目录')
    add_field(doc.add_paragraph(), r'TOC \o "1-2" \h \z \u')
    doc.add_page_break()

    add_heading(doc, '使用说明', 1)
    for item in [
        '每一章按五段式组织：本章目标与前置、术语卡、真实源码与 mini 源码讲解、动手验证、自测题与答案。',
        '源码讲解分为两层：先看教学内核 mini_opencode 的可运行实现（含逐段解释），再看它与真实 opencode 仓库的对应关系。',
        '所有案例均可离线运行：node demos/<文件> 单独运行，node demos/run_all.mjs --check 校验 31 份快照，node --test tests/*.test.mjs 跑 12 个测试文件 95 条断言。',
        '完整源码与 README 见随附的 OpenCode教程_源码.zip；遇到不一致以 zip 内实际代码与快照为准。',
    ]:
        doc.add_paragraph(item, style='List Bullet')

    doc.add_page_break()
    current_part = None
    for chapter in CHAPTERS:
        if chapter['part'] != current_part:
            current_part = chapter['part']
            add_heading(doc, current_part, 1)
        add_heading(doc, chapter['title'], 2)

        add_heading(doc, '一、本章目标与前置', 3)
        for point in chapter['points']:
            doc.add_paragraph(point, style='List Bullet')

        add_heading(doc, '二、术语卡', 3)
        add_terms_table(doc, chapter['terms'])

        add_heading(doc, '三、真实源码与 mini 源码讲解', 3)
        doc.add_paragraph('真实源码对应：' + chapter['real'])
        for file_name, symbols in chapter['refs']:
            label = f'教学内核源码：mini_opencode/{file_name}' + (f'（符号：{", ".join(symbols)}）' if symbols else '（完整文件）')
            doc.add_paragraph(label)
            add_mono(doc, load_ref(file_name, symbols))
        for paragraph_text in chapter['explain'] + SUPPLEMENTS.get(chapter['title'], []):
            doc.add_paragraph(paragraph_text)

        if chapter['demo']:
            demo_path = DEMOS / chapter['demo']
            doc.add_paragraph('配套案例源码：demos/' + chapter['demo'])
            add_mono(doc, demo_path.read_text(encoding='utf-8').rstrip())
            snapshot = load_snapshot(chapter['demo'])
            if snapshot:
                doc.add_paragraph('案例输出快照：outputs/expected/' + snapshot_name_for(chapter['demo']))
                lines = snapshot.splitlines()
                limited = '\n'.join(lines[:70])
                if len(lines) > 70:
                    limited += f'\n...（快照共 {len(lines)} 行，完整内容见 outputs/expected）'
                add_mono(doc, limited)

        add_heading(doc, '四、动手验证', 3)
        doc.add_paragraph(chapter['verify'])

        add_heading(doc, '五、自测题与答案', 3)
        for index, (question, answer) in enumerate(chapter['quiz'], start=1):
            q = doc.add_paragraph()
            q.paragraph_format.first_line_indent = Pt(0)
            q_run = q.add_run(f'问题 {index}：{question}')
            q_run.font.bold = True
            doc.add_paragraph('参考答案：' + answer)

    add_heading(doc, '附录 A 术语表', 1)
    glossary = [
        ('Harness', '围绕模型搭建的执行外壳，包含循环、上下文、工具、权限、会话、协议与治理。'),
        ('Provider', '模型调用适配器，统一接收请求并返回文本与工具调用。'),
        ('Snapshot', '每步请求前按权限、策略与模型族过滤得到的工具集合。'),
        ('Code Mode', '用唯一 execute 工具承载大量插件/MCP 工具的模式，靠目录预算与 search 控制成本。'),
        ('MCP', 'Model Context Protocol，用 JSON-RPC 接入外部工具、资源与说明。'),
        ('steer / queue', 'Inbox 的两种交付语义：step 边界切入，或空闲后投递。'),
        ('Drain / Step', '一次推进到空闲 / 一轮模型请求加工具执行。'),
        ('Compaction', '上下文超阈值后的七字段摘要压缩，只改投影不改历史。'),
        ('Spill', '工具输出超限时头尾保留、中间落盘并给出路径。'),
        ('VCR', '记录并回放 HTTP 响应的测试技法。'),
        ('managed policy', '企业级硬禁用工具/供应商/MCP/技能/联网的配置。'),
        ('worktree', '隔离的工作树副本，用于并行或实验性修改。'),
    ]
    for term, definition in glossary:
        doc.add_paragraph(f'{term}：{definition}')

    add_heading(doc, '附录 B 案例索引（31 个）', 1)
    for chapter in CHAPTERS:
        if chapter['demo']:
            doc.add_paragraph(f'{chapter["title"]} → demos/{chapter["demo"]}', style='List Bullet')

    add_heading(doc, '附录 C 命令速查', 1)
    for command in [
        'node demos/run_all.mjs --list',
        'node demos/run_all.mjs',
        'node demos/run_all.mjs --check',
        'node --test tests/*.test.mjs',
        'node demos/demo_29_capstone_fix_bug.mjs',
    ]:
        doc.add_paragraph(command, style='List Bullet')

    add_heading(doc, '附录 D 测试清单（12 个文件 / 95 条断言）', 1)
    for line in [
        'util-plugin.test.mjs（8）：nextId、glob、truncate、clone、HookBus 顺序与解绑、插件安装',
        'transport.test.mjs（8）：EventHub 游标、Router 错误码、handler、HTTP 服务器与 SSE、embedded',
        'tools.test.mjs（10）：注册表、perModelFilter、快照过滤、resourceFor、管线各阶段失败语义',
        'permission.test.mjs（12）：last-match-wins、默认规则、内置 agent 规则、merge、child 收窄、glob 包含天花板、审批三态、policy',
        'session-inbox.test.mjs（7）：会话创建、消息、fork、project、restore、Inbox 语义与运行中投递',
        'context-compaction.test.mjs（8）：ContextService 哈希增量、per-model 插件、压缩阈值、七字段、二次合并、spill',
        'loop.test.mjs（6）：stop、两步工具、step_limit、并发 drain、崩溃恢复、prompt done',
        'codemode-mcp.test.mjs（6）：catalog 预算、runCodeMode、MCP 握手、工具发现、registerMcp',
        'models.test.mjs（8）：快照回退、缓存命中、resolveModel、三种 wire 编码、envelope、bridge、ScriptedProvider',
        'agents-subagent.test.mjs（7）：内置 agent、md 解析、resolve/depth、子规则、子代理端到端、守卫、权限拒绝',
        'skills-automation.test.mjs（7）：parseSkillMd、发现规则、policy 屏蔽、Goal 三场景、Schedule lease 互斥',
        'workspace.test.mjs（8）：VirtualFS、applyEdit、patch、FakeLsp、Shell 超时、PTY、worktree、spill 落盘',
    ]:
        doc.add_paragraph(line, style='List Bullet')

    add_heading(doc, '附录 E 学习进度与去重记录模板', 1)
    progress = doc.add_table(rows=4, cols=4)
    progress.style = 'Table Grid'
    progress_rows = [
        ['章', '案例/命令', '产物', '验收状态'],
        ['示例：第 12 章', 'node demos/demo_12_tool_pipeline.mjs', '快照 12_tool_pipeline.json', '通过/待复盘'],
        ['', '', '', ''],
        ['', '', '', ''],
    ]
    for r, values in enumerate(progress_rows):
        for c, value in enumerate(values):
            cell = progress.rows[r].cells[c]
            cell.width = Cm(3.6 if c == 0 else 4.4)
            run = cell.paragraphs[0].add_run(value)
            run.font.name = 'Times New Roman'
            run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
            run.font.size = Pt(10.5)
            run.font.bold = r == 0

    add_page_number(doc.sections[0].footer.paragraphs[0])
    doc.save(OUT)
    print(OUT)


if __name__ == '__main__':
    build()