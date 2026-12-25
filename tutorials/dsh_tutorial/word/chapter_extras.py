# -*- coding: utf-8 -*-
"""按章补充：术语卡、机制解释与带答案的自测题（第 1 轮双智能体评审补写）。"""

EXTRAS = {
    '0.1 运行环境：Node、pnpm 与真实 DSH 的版本边界': {
        'terms': [
            ('类型剥离', 'Node 22 直接运行 .ts 时擦除类型注解，不生成 JS，因此只能用可擦除语法。'),
            ('版本边界', '真实 DSH 的 npm 包要求更高 Node 版本；教学版零依赖内核可在当前 Node 上离线运行。'),
        ],
        'explain': [
            'package.json 声明 type=module、engines 与 test/check 脚本；tsconfig.json 用 erasableSyntaxOnly 禁止 enum、namespace 等需要额外编译的语法，allowImportingTsExtensions 允许源码直接写 .ts 后缀导入。',
            '这说明“真实仓库跑不起来”与“机制学不会”是两件事：本教程用真实 DSH 的参考包与文档对齐职责，用零依赖 mini_dsh 复刻可在本机验证的行为；遇到版本差异时以 reference_packages 与 package.json 的声明为准，而不是靠记忆。',
        ],
        'quiz': [
            ('为什么教学版不需要 pnpm install 就能跑？', '内核只用 Node 内置模块与原生类型剥离，测试用 node:test；真实 DSH 的依赖与构建链不在教学运行时路径上。'),
            ('erasableSyntaxOnly 限制了哪类写法？', 'enum、namespace、参数属性等需要编译产物的 TS 语法；这保证源码可以被 Node 直接执行。'),
        ],
    },
    '0.2 TypeScript 与 Cordis 最小语法': {
        'terms': [
            ('interface / type', '只在类型检查阶段存在，运行时被擦除；真正传递的是对象、函数和字符串服务名。'),
            ('服务契约', '以名称和接口形状约定的可替换能力，例如 ToolDefinition、LLMProvider、ShellExecutor。'),
        ],
        'explain': [
            'types.ts 定义 Plugin、FiberState、ToolDefinition、SessionEvent、LLMResponse 等契约；utils.ts 的 createId 与 now 让输出确定，保证快照可复现。',
            '阅读 Cordis 风格代码时先区分两件事：运行时真正存在的是 Context、Fiber、EventBus 对象与字符串 key；类型只是告诉编辑器和读者“这个 key 取出来长什么样”。因此替换实现不需要继承同一个类，只要 provide 的名称与形状对上。',
        ],
        'quiz': [
            ('为什么插件之间用字符串服务名而不是相互 import 类？', '服务名让 Consumer 只依赖契约，Provider 可在运行时替换；import 具体类会把编译期依赖写死，也容易形成环。'),
            ('createId 固定计数器破坏了什么、换来了什么？', '破坏真实唯一性（只在单进程确定序列内有意义），换来快照可重复、测试可断言。'),
        ],
    },
    '0.3 Agent Loop 与事件直觉': {
        'terms': [
            ('emit / parallel / serial / bail', '四种事件分发：顺序观察、并行收集、串行传递、遇到首个非空即短路。'),
            ('waterfall', '洋葱式包装：每个监听器拿到 payload 与 next，可改写后继续、也可不调 next 直接短路。'),
        ],
        'explain': [
            'events.ts 里 emit 顺序 await 每个监听器但忽略返回值；parallel 用 Promise.all 收集；serial 把上一个返回值作为下一个 payload；bail 遇到非 undefined/null 立刻返回；waterfall 用递归 dispatch 把 next 传给当前监听器，最后一个监听器之后返回 payload 本身。',
            '选择语义要看消费者需要什么：审计要“都能看到且不改变结果”用 emit；工具执行管线要“每一层都能改参数/拦截”用 waterfall；插件探测“谁能处理这个请求”用 bail；聚合多个独立检查结果用 parallel。',
        ],
        'quiz': [
            ('waterfall 中某个监听器不调用 next 直接返回，会发生什么？', '后续监听器不再执行，dispatch 返回该监听器的返回值；这就是短路拦截，也意味着其后的审计/清理逻辑会被跳过。'),
            ('为什么审计日志不能放在 bail 链里靠后？', 'bail 在第一个非空结果处停止，后面的监听器不会运行；审计必须用 emit 或放在 waterfall 中最外层包裹。'),
        ],
    },
    '0.4 DSH 仓库地图与 Harness 组成总图': {
        'terms': [
            ('Harness 组成', 'Loop、上下文、工具、MCP、Skill、记忆、规划、沙箱、审批、子代理、协议、可观测与自修改。'),
            ('组装入口', 'createMiniDsh 先挂 corePlugin 提供核心服务，再挂 builtinToolsPlugin 注册模型可见工具。'),
        ],
        'explain': [
            'runtime.ts 的 corePlugin 依次 provide systemPrompt、llm、sessions、tools、sandbox、fs、shell、terminals、memory、planning、subagents、skills、mcp、profiles、jobs、rpc、computer 与 agentLoop；builtinToolsPlugin 再把这些服务包装成 echo、read_file、write_file、list_files、load_skill 等工具。',
            '读代码时建议从 createMiniDsh 出发画两条线：一条是“服务谁提供、谁消费”，另一条是“事件谁发布、谁监听”。后面每章都是在这张图上放大一个节点；如果某个机制说不清它改的是服务、事件还是工具定义，说明还没读到位。',
        ],
        'quiz': [
            ('createMiniDsh({withBuiltins:false}) 会缺什么？', '缺 builtinToolsPlugin 注册的模型可见工具，但核心服务仍在；适合测试只关心 Loop/服务而不需要真实工具的路径。'),
            ('为什么 AgentLoop 不直接 new 模型和工具？', '它只从 Context 取 llm 与 tools 服务；替换 Provider 时 Loop 不改，也方便在测试里注入脚本模型。'),
        ],
    },
    '1 DSH 定位：为什么一切皆插件': {
        'terms': [
            ('插件', '通过 Context 声明依赖、provide 服务、注册事件/工具/清理函数的可挂载单元。'),
            ('万物皆插件', '模型、工具、会话、沙箱、Shell、子代理、UI 都通过稳定服务契约接入，而不是写死在主循环里。'),
        ],
        'explain': [
            'createMiniDsh 只做两件事：创建根 Context、依次 plugin(corePlugin) 与 plugin(builtinToolsPlugin)。核心能力不是 new 出来塞进全局，而是通过 provide 写入根服务表，并用 effect 绑定生命周期。',
            '它成立的前提是契约稳定：Loop 只知道 ctx.get("llm").complete 与 ctx.get("tools").execute；Shell Consumer 只知道 ShellExecutor.execute。替换实现时改的是 provide 的值，不是调用方。代价是链路从静态调用变成运行时查找，排障必须看服务表与事件顺序。',
        ],
        'quiz': [
            ('为什么说 DSH 的插件化不是“把文件放进 plugins 目录”？', '目录只是分发方式；真正机制是 Context 服务注册、inject 依赖解析、事件分发与 Fiber 清理，四者缺一不可。'),
            ('替换 Shell Provider 后哪些代码不用改，哪些必须改？', 'AgentLoop 与调用 shell.execute 的 Consumer 不用改；新的 Provider 必须实现 ShellExecutor 接口并处理卸载后 provider 被清空的情况。'),
        ],
    },
    '2 Context、Service 与 Fiber': {
        'terms': [
            ('Context', '带作用域的服务查找与事件入口；子 Context 通过 parent 链查服务，provide 写到根服务表。'),
            ('Fiber', '一次插件挂载的运行时实例：state、config、effects 列表与 pluginDisposer。'),
        ],
        'explain': [
            'Context.createRoot 创建 EventBus 与 root Fiber（uid=0, ACTIVE）。plugin() 新建 Fiber，状态从 PENDING → LOADING → ACTIVE；apply 抛错则进入 FAILED 并 dispose 已注册的 effects，再抛出错误。',
            'provide 把服务写进 root.services 并挂到 root 属性上，同时发 service:provided 事件；重复 provide 同名服务直接抛错。Fiber.dispose 先调用 pluginDisposer，再按 effects 的逆序逐个 await disposer，最后置 DISPOSED。逆序的原因与依赖栈一致：后建立的监听器/派生资源通常依赖先建立的服务，先撤销后来的才不会出现“服务已删但监听器还在用”的悬挂引用。',
        ],
        'quiz': [
            ('为什么 provide 要检查重复并抛错？', '同名服务有两个 Provider 时，Consumer 取到哪个取决于注册顺序，行为不可预测；直接抛错把冲突暴露在启动期，而不是运行到一半才诡异。'),
            ('Fiber.dispose 为什么按 effects 逆序执行？', '后注册的 effect 往往依赖先注册的服务或资源；逆序先拆依赖再拆被依赖，避免清理期间访问已失效对象。'),
            ('插件 apply 抛错后，它已经注册的 effect 会残留吗？', '不会；catch 分支调用 fiber.dispose 逆序清理已登记 effect，然后才把错误抛出。'),
        ],
    },
    '3 inject、provide 与 effect': {
        'terms': [
            ('inject', '插件声明自己依赖哪些服务名；未就绪时 plugin() 等待 service:provided，默认 5 秒超时。'),
            ('effect', '把监听器、定时器、服务注册等副作用登记到 Fiber，卸载时自动回收。'),
        ],
        'explain': [
            'plugin() 在 PENDING 状态对 definition.inject 逐个 await waitForService；waitForService 若尚未 provide 就监听 service:provided 并设 5 秒定时器，超时 reject。依赖就绪后进入 LOADING 执行 apply，返回的 disposer 存为 pluginDisposer。',
            '没有 effect 时会出现的三类真实泄漏：一是监听器不回 off，插件卸载后旧回调仍响应事件并访问已销毁状态；二是定时器/句柄不清理，进程不退出或周期任务继续打日志；三是服务注册不删除，后来者 provide 同名服务被“已存在”挡住。effect 统一登记并由 Fiber 逆序回收，把“记得清理”变成结构性保证。provide 同名抛错则避免两个 Provider 静默覆盖导致依赖方拿到不确定实现。',
        ],
        'quiz': [
            ('inject 的等待顺序由什么决定？如果 A 依赖 B、B 依赖 C，手动挂载顺序反了会怎样？', '由依赖图与 service:provided 事件决定；先挂 A 时 A 停在 PENDING 等 B，直到 C、B 依次就绪后才激活，不依赖手工排序。'),
            ('waitForService 超时后会发生什么？', 'dispose 掉临时监听并 reject“等待服务超时”；plugin 进入 FAILED 并清理已做副作用。'),
            ('不经过 ctx.effect 直接 bus.on 会有什么问题？', 'Fiber 不知道这个监听器，卸载时不会 removeOwner 或调用其 disposer，旧回调继续运行并可能访问失效状态。'),
        ],
    },
    '4 Definition、Provider、Consumer：能力接缝': {
        'terms': [
            ('Definition', '稳定接口契约，例如 ShellExecutor。'),
            ('独占型 vs 注册表型', 'Shell 只允许一个活跃 Provider；Tool/Subagent/Skill 用 Map 注册多个条目。'),
        ],
        'explain': [
            'ShellService.setProvider 在已有 provider 时抛错，返回的 disposer 会清空 provider；VirtualShellProvider 只实现 pwd/echo/ls/cat，不启动真实进程。builtinToolsPlugin 是 Consumer：把 fs、shell、skills 包装成工具，不关心底层是虚拟还是真实实现。',
            '独占型适合“整个会话只能有一个执行环境”的资源（Shell、终端），切换要先卸载旧 Provider；注册表型适合可枚举多项（工具、子代理、技能、MCP server），按名字查找、可动态增删。',
        ],
        'quiz': [
            ('为什么 Shell 设计成独占型而不是列表？', '命令在哪个环境执行必须唯一确定；多个 Shell 并存会让同一命令落到不同环境，路径与权限边界无法解释。'),
            ('builtinToolsPlugin 如何做到不依赖具体 Shell 实现？', '工具通过 ctx.shell.execute 走 ShellExecutor 契约，替换 provider 后工具代码不变。'),
        ],
    },
    '5 事件、Hook、Profile 与 Bundle 的组装代价': {
        'terms': [
            ('Profile', '数据化的插件树条目列表：plugin 名、id、config、disabled；由 ProfileLoader 按序挂载。'),
            ('插件化代价', '调用链变长、生命周期竞态、版本契约、组合测试、供应链与排障成本。'),
        ],
        'explain': [
            'ProfileLoader.mount 按 entries 顺序查找已注册 factory；缺失即抛错；每条 entry 生成带 id/disabled 的定义并 await ctx.plugin。它只负责挂载，卸载由调用方保存返回的 disposers 逐个执行。',
            'Hook 适合审计、审批、治理和兼容适配，不适合承载核心业务逻辑：监听器多了以后一个事件可能被多层包装，参数被前一层改掉，排障要还原整条链。Profile 的覆盖/禁用同样如此：配置层能替换插件，但最终生效的是哪一份实现、哪条顺序，必须靠启动日志与事件 trace 确认。',
        ],
        'quiz': [
            ('ProfileLoader 挂载到一半某条 entry 失败，前面已挂的插件会怎样？', '当前实现没有事务回滚：已 push 进局部 disposers 的插件仍处于激活状态，调用方拿不到返回数组就无法统一卸载。生产应 try/catch 逆序 dispose 已挂项后再抛错。'),
            ('Hook 不适合承载所有业务逻辑的原因？', '多层包装使调用链难追踪、顺序敏感且容易短路；核心业务应显式写在服务里，Hook 只做横切治理。'),
        ],
    },
    '6 Session 事件溯源': {
        'terms': [
            ('追加式事件日志', '只 append 不修改的 SessionEvent 列表，是模型可见上下文的唯一事实源。'),
            ('事件投影', 'deriveMessages 把事件流转换成 ChatMessage 数组，隔离存储格式与模型协议。'),
        ],
        'explain': [
            'Session.append 生成带 id/type/timestamp/payload 的事件并 push；fork 复制前 N 条事件并对 payload 做 structuredClone，避免父子共享可变对象。deriveMessages 找到最后一条 compaction/summary，有则返回“系统摘要消息 + 之后事件投影”，没有则投影全部。',
            '投影只处理 system/message、user/message、assistant/message、tool/result 四类事件，turn/start、tool/call、compaction/summary 等走 default 丢弃。删除历史事件的代价是双重的：删 user/assistant 会丢失模型当时依据；删 tool/result 会让 assistant 的 toolCalls 悬空，下一轮模型 API 因缺少对应 tool 消息直接报错。因此历史只增不删，压缩用追加 summary 事件而不是改写旧事件。tool/call 不进投影不影响配对：assistant/message 的 payload.toolCalls 已经携带调用 id 与名字，tool/result 带 toolCallId，两者在投影后仍能一一对应。',
        ],
        'quiz': [
            ('为什么压缩后不是删除旧消息，而是追加 compaction/summary？', '历史要可审计、可回溯、可 fork；追加摘要只改变投影，不破坏事实源，也便于比较压缩前后。'),
            ('如果投影结果里出现 assistant.toolCalls 但缺少对应 tool 消息，会发生什么？', '严格的消息协议会拒绝请求；因此压缩点必须落在完整 exchange 边界，不能把 assistant(toolCalls) 留在摘要后却丢掉其 tool_result。'),
            ('tool/call 事件不参与投影，模型怎么知道调用过什么？', 'assistant/message 的 payload.toolCalls 会投影成 assistant 消息的 toolCalls，tool/result 的 toolCallId 与之配对。'),
        ],
    },
    '7 System Prompt 与工具 Schema': {
        'terms': [
            ('SystemPromptService', '按 id 注册提示词片段，priority 升序渲染，并用 {{var}} 插值变量。'),
            ('工具 Schema', 'ToolRegistryService.schemas 只导出 name/description/inputSchema，避免把 execute 实现泄露给模型。'),
        ],
        'explain': [
            'register 对同名 id 抛错，render 按 priority 排序后把每个片段做 interpolate（未提供的变量保持原样 {{key}}），用空行连接。AgentLoop 在每轮开始时把 systemPrompt.render({cwd, model}) 作为 system/message 追加进会话。',
            '把提示词拆成片段的好处是插件可分别贡献 persona、工作目录、Plan Mode、技能说明，并按优先级组合；代价是片段冲突时没有结构化合并，只是字符串拼接，优先级相同的注册顺序取决于 Map 插入顺序。',
        ],
        'quiz': [
            ('为什么 system prompt 每轮都 append 新事件而不是覆盖第一条？', '会话日志只追加，模型每轮看到的 system 是什么必须可审计；覆盖会丢失历史版本。'),
            ('变量未提供时 interpolate 怎么做？', '保留原 {{key}} 占位符，不抛错；这让缺失变量在输出中可见，但也可能把占位符发给模型。'),
        ],
    },
    '8 Tool Registry 与执行管线': {
        'terms': [
            ('tools/pre-execute', 'waterfall 预处理：可改写参数、设 denied/reason 拒绝。'),
            ('tools/post-execute', '执行后的 waterfall：可改写结果；生产必须保留原始结果审计基线。'),
            ('approvedArgs', '审批通过时对 payload.args 做的 structuredClone 快照；默认执行器执行前比对，不一致即拒绝。'),
            ('默认执行器兜底', '默认 tools/execute 执行器捕获工具异常并转成 isError；替换执行器后需自行捕获。'),
        ],
        'explain': [
            'ToolRegistryService 注册时同名抛错，并用 ctx.effect 登记“删除 Map 项”的清理；构造函数里 effect 注册默认执行器，监听 tools/execute 调 tool.execute。execute(call) 的顺序是：查表 → pre-execute → 看 denied → 审批 → tools/execute waterfall → post-execute。',
            '审批必须放在 pre-execute 之后、execute 之前：pre 可能把危险命令改写成安全命令，也可能把参数补全；审批要看到最终要执行的 payload.args。本版 execute 已改为把 payload.args 传给 approval 与 tools/execute（此前误传原始 call.arguments，会出现“审批的是 A、执行的是 B”）。顺序放反的后果是审批时看到旧参数，审批后参数又被改，用户授权的内容与实际执行不一致。默认执行器已加 try/catch：工具抛错转成 {content:"工具执行失败：…", isError:true}，Loop 可把它写进下一轮上下文；否则异常会冒泡到 AgentLoop.run，跳过 turn/end 与会话收尾。为堵住 tools/execute 瀑布在审批后二次改参，execute() 在审批通过时用 structuredClone 冻结 approvedArgs，默认执行器执行前比对当前 payload.args，不一致直接返回“工具参数在审批后被修改，拒绝执行”；这样即使有 prepend 的 execute 监听器经 next 链改参也执行不到工具。边界也要说清：该比对只在默认执行器内生效，且以存在 approval 服务为前提——没有 approval 时 approvedArgs 为 undefined，比对会整体短路；插件若在监听器里绕过 next 链自行调用 payload.tool.execute()，属于受信代码的链外执行，不在防护范围。post-execute 能改写结果，因此审计基线必须记录原始 result（本教学版未单独存 originalResult，生产应加），并限制可改写结果的插件范围。',
        ],
        'quiz': [
            ('为什么 approval 不能放在 pre-execute 之前？', 'pre 可能改写参数；先审批会让用户授权旧参数，执行新参数，形成审批绕过。'),
            ('工具抛异常时若没有 try/catch 会发生什么？', '异常沿 executeTool 冒泡到 AgentLoop.run，turn/end 不写、会话停在中间态；有了 try/catch 才变成 isError 结果进入下一轮。'),
            ('post-execute 改写结果带来什么审计风险？', '模型看到的可能不是工具真实输出；必须保留原始结果并记录改写者，否则无法追溯“模型为何这么判断”。'),
        ],
    },
    '9 Agent Loop：运行脊柱': {
        'terms': [
            ('AgentRunResult', 'sessionId、finalText、response、iterations、finish。'),
            ('finish', 'stop 表示模型自然收尾；max_iterations 表示最后一轮仍发起工具调用、被迭代上限截断。'),
        ],
        'explain': [
            'run() 顺序是 turn/start、user/message、可选 system/message；每轮 deriveMessages → 可选压缩 → 取 tools/llm → complete → append assistant/message（含 toolCalls）→ 无调用则 break，否则逐条 append tool/call、executeTool、append tool/result。最后 append turn/end({iterations, finish}) 并返回结果。',
            'maxIterations=6 是硬上限，但“到上限”与“正常结束”必须有显式 finish 标志，否则调用方只能猜 iterations==6 是不是异常。本版已在 AgentRunResult 与 turn/end 上增加 finish；若为 max_iterations，调用方应把已有检查点/消息交给上层决定继续还是中止。另一个协议边界：压缩后 deriveMessages 以 system 摘要开头，若摘要后第一条是 tool/result 而没有对应 assistant.toolCalls，严格 API 会拒绝；因此 compact 必须保留完整 exchange，或在投影时丢弃孤立 tool 消息。',
        ],
        'quiz': [
            ('如何区分模型正常结束与达到 maxIterations 被截断？', '看 result.finish 或 turn/end.payload.finish：stop 是模型无工具调用自然结束，max_iterations 是最后一轮仍有工具调用。'),
            ('压缩后为什么可能出现非法消息序列？', '压缩可能把 assistant(toolCalls) 截掉却留下 tool/result；投影前必须保证 tool 消息有前置配对，或按 exchange 边界保留。'),
            ('为什么 AgentLoop 不在 executeTool 外面再 catch 一次？', '工具异常已在默认执行器里标准化为 isError；如果自定义执行器替换了默认执行器又抛错，Loop 仍应兜底，这是生产加固点。'),
        ],
    },
    '10 LLM 多供应商适配': {
        'terms': [
            ('LLMService', '按 provider 名注册模型提供者，保存默认 provider/model，complete 时路由。'),
            ('ScriptedLLMProvider', '按脚本游标逐次返回固定响应，离线、确定、可快照。'),
        ],
        'explain': [
            'register 对同名 provider 抛错，首个注册者成为默认；dispose 时若删的是默认 provider，会切到剩余列表的第一个或清空。setDefault 校验 provider 与 model 存在；complete 在 options 指定 provider 时用指定值，否则用默认。',
            'ScriptedLLMProvider 的 cursor 只增不减，超出脚本长度后重复最后一条响应；这解释了为什么循环用例能一直返回工具调用直到 maxIterations。换真实模型时只需实现 LLMProvider.complete，把消息与工具 schema 编码成厂商协议，Loop 不需要改。',
        ],
        'quiz': [
            ('调用 complete 时传了不存在的 provider 会怎样？', '抛“Provider 不存在”；默认 provider 未注册时抛“尚未注册 LLM Provider”。'),
            ('为什么脚本模型超出响应列表后重复最后一条？', '为了让“无限工具循环”测试不需要写 6 条相同响应，同时保证确定性。'),
        ],
    },
    '11 文件系统插件': {
        'terms': [
            ('VirtualFS', '内存文件表，读写删除前都调用 SandboxService 的 assertRead/assertWrite。'),
            ('FS 与 Shell 的关系', 'VirtualShellProvider 的 cat/ls 复用 VirtualFS，所以沙箱边界同时约束文件工具与虚拟 Shell。'),
        ],
        'explain': [
            'read 先 assertRead 再查 Map，不存在抛“文件不存在”；write 先 assertWrite 再写记录并固定 modifiedAt；delete 也要 assertWrite；list(prefix) 只做 path.startsWith 过滤，没有再做沙箱读检查。',
            '这意味着 list 在 read-only 模式仍可枚举，且若前缀传 "/" 会列出所有已写入条目；真实系统应在 list/glob 层同样套用可读范围过滤，避免通过目录枚举侧信道看到工作区外文件。',
        ],
        'quiz': [
            ('write 到 /etc/passwd 会被哪一层拦下？', 'VirtualFS.write 调用 sandbox.assertWrite，workspace-write 模式发现规范化后不在 workspaceRoot 内，抛错。'),
            ('list(prefix) 当前有没有沙箱校验？', '没有；它只按字符串前缀过滤。这是教学简化，生产需在枚举接口复用读权限检查。'),
        ],
    },
    '12 Shell、Subprocess 与 PTY': {
        'terms': [
            ('ShellExecutor', 'name + execute(command) 的契约；ShellService 只允许一个活跃 Provider。'),
            ('TerminalService', '按 id 维护命令行的最小 PTY 模拟，open/write/read 记录逐行输入。'),
        ],
        'explain': [
            'VirtualShellProvider 按空格切命令，只支持 pwd/echo/ls/cat，未知命令返回 exitCode 127 与 stderr；不解析引号、管道与重定向。TerminalService 只把 write 的行 push 到数组，不代表真实伪终端。',
            '真实 Shell 插件要处理子进程组、超时 kill、stdout/stderr 并发读取、退出码与信号、PTY 的窗口尺寸与 Ctrl-C；这些都不在教学内容里。理解接口边界即可：Consumer 只依赖 ShellExecutor，换成真实执行器不需要改工具层。',
        ],
        'quiz': [
            ('为什么 ShellService 已有 Provider 时 setProvider 抛错？', 'Shell 是独占资源，多个 Provider 并存会让命令执行环境不确定；必须先卸载旧 Provider。'),
            ('TerminalService 与真实 PTY 的差距？', '真实 PTY 有伪终端设备、交互式输入输出、信号与流式读；教学版只保存字符串行，用于说明会话概念。'),
        ],
    },
    '13 Sandbox 三档权限': {
        'terms': [
            ('SandboxMode', 'read-only、workspace-write、danger-full-access 三档。'),
            ('路径规范化', 'posix.resolve 折叠 .. 与重复斜杠后再判断相对路径，避免前缀相似与目录穿越。'),
        ],
        'explain': [
            'SandboxService 构造时把 workspaceRoot 规范化；assertRead 只要求绝对路径并规范化；assertWrite 先规范化，再按模式判断：read-only 一律拒写，workspace-write 用 posix.relative(root, target) 判断相对路径是否以 .. 开头或为绝对路径。',
            '本版已修复早期只做 path.startsWith(root) 的绕过：/workspace-other/a 与 /workspace/../etc/passwd 现在都会被拒，/workspace/sub/../a 规范化为 /workspace/a 后放行。仍未覆盖的是符号链接解析（realpath）与大小写不敏感文件系统；生产应在规范化后再对父目录 realpath 并确认仍在根内。还要注意沙箱只在策略层约束经过它的组件：子进程自己写文件、Shell 里执行 rm，必须靠 OS 级隔离（bwrap/Landlock/容器）才能拦住，不能只靠 assertWrite。',
        ],
        'quiz': [
            ('为什么 startsWith 校验不够？举两个绕过。', '/workspace-other/a 共享前缀但不是子目录；/workspace/../etc/passwd 以 /workspace 开头但规范化后是 /etc/passwd。'),
            ('SandboxService 能拦住子进程写文件吗？', '不能；它只约束调用 assertWrite 的 FS 工具，真实子进程需要 OS 级沙箱与文件系统权限。'),
            ('如何补符号链接绕过？', '对规范化路径的父目录做 realpath，再相对 workspaceRoot 检查不含 ..，并在打开文件时使用 no-follow 或打开后校验 inode。'),
        ],
    },
    '14 Compaction、Spill 与上下文卸载': {
        'terms': [
            ('compaction', '按字符预算判断超限，生成摘要事件并让投影只保留摘要加尾部消息。'),
            ('spill', '把超大工具输出移出上下文、落盘保存，模型按路径回读；本教学内核未实现，只讲机制。'),
        ],
        'explain': [
            'MemoryService 用 500 字符阈值判断 shouldCompact；compact 现在会同时读取既有“历史摘要：”system 消息与所有 user 消息，合并成新摘要，避免连续压缩把上一轮摘要丢掉；retained 取最后两条消息但 AgentLoop 目前只消费 summary。',
            '连续压缩的信息衰减：如果 compact 只 filter user，第一轮摘要“用户此前讨论过 A”在第二轮被丢掉，只剩 B，模型会忘记 A；本版已把旧摘要作为输入合并。Spill 的分工是“单次工具输出过大”而非“历史太长”：真实实现把全文写到会话目录/临时文件，stub 保留头尾、行数与路径，模型用 read_file/grep 回读；压缩则处理累计历史。两者应在工具返回时先 spill，再在下一轮请求前 compact。',
        ],
        'quiz': [
            ('连续两次 compact 旧摘要会怎样？修法是什么？', '旧实现只筛 user 消息，旧摘要（system）被丢弃；修法是把已有“历史摘要：”消息一起并入新摘要，本版已实现并有测试。'),
            ('Spill 与 Compaction 的分工？', 'Spill 针对单个大工具输出外置原文；Compaction 针对整段历史超预算生成摘要。前者保留可回读原文，后者是有损压缩。'),
            ('retained 字段为什么当前没被 Loop 使用？', 'AgentLoop 只 append summary 事件，之后 deriveMessages 用摘要+尾部事件重建；retained 是教学演示字段，生产应明确由谁消费。'),
        ],
    },
    '15 Approval 与安全护栏': {
        'terms': [
            ('ApprovalPolicy', 'always-allow / ask / always-deny 三种策略；ask 从 FIFO answers 队列取答案，默认没有答案时拒绝。'),
            ('审批审计', '至少记录 sessionID、时间、工具、参数、决策、原因与审批人；教学版只存 tool+arguments。'),
            ('审批后参数冻结', '审批通过时对 payload.args 做 structuredClone；默认执行器执行前比对，防止 tools/execute 瀑布二次改参。'),
        ],
        'explain': [
            'ApprovalService.request 先把 {tool, arguments} 记入 requests，再按策略返回：always-allow 直接 true，always-deny 直接 false，ask 用 answers.shift() ?? false。它位于 pre-execute 之后、tools/execute 之前，所以记录的是最终参数。',
            '防绕过不能只靠一次拒绝：模型可能把 `rm -rf build` 改成 `rm -fr build`、换 shell 工具或拆成多条命令；规则应对命令做解析/前缀白名单，并在拒绝后把原因作为工具错误回传，让模型知道哪条规则被触发。审计最小字段至少要有 sessionID、request id、时间、工具名、完整参数、决策、拒绝原因、审批来源；并发 ask 时 FIFO 答案会错配到别的请求，生产必须按 request id 关联 responder。若把 `?? false` 误写成 `?? true`，无人应答就会放行，风险高；本版保持默认拒绝（`?? false`）。',
        ],
        'quiz': [
            ('为什么拒绝后模型可能换一种写法继续尝试？如何防？', '模型把拒绝当工具错误并寻找替代路径；需要对命令做语义解析/前缀白名单、对同类工具统一策略，并限制可用工具集合，而不是只匹配原字符串。'),
            ('当前 requests 缺哪些审计字段？', 'sessionID、request id、时间戳、决策结果、拒绝原因、审批人/来源；教学版只记了 tool 与 arguments。'),
            ('并发两个 ask 只有一个 answer 时会怎样？', 'FIFO 队列把答案给先入队的请求，另一个默认 false；若两个请求并发且客户端应答顺序不同，答案会错配，需按 request id 关联。'),
        ],
    },
    '16 Goal、Plan 与 Todo': {
        'terms': [
            ('Goal', '一句话方向；Plan 是待批准的方案；Todo 是可更新状态的执行项。'),
            ('计划闸门', '关键写操作前检查是否存在已批准 Plan，避免模型未经确认擅自改方案。'),
        ],
        'explain': [
            'PlanningService 用三个内存结构：goal 字符串、plans 数组（id/markdown/approved）、todos 数组（id/title/status）。addPlan 初始 approved=false，approvePlan 才置 true；updateTodo 接受任意状态字符串（TS 类型约束，运行时未校验）。',
            '教学版没有把 Plan 闸门接到工具执行管线：即使 plan 未批准，工具也不会自动被拦；真实 DSH 的计划闸门会在 pre-execute 检查当前是否有已批准计划。Todo 也没有每轮重写/无进展检测，模型可长期占位 in_progress。生产要把 approved 状态作为工具执行前置条件，并对 todo 变化做无进展计数。',
        ],
        'quiz': [
            ('approvePlan 之前 addTodo 会被阻止吗？', '不会；教学版 PlanningService 与 ToolRegistry 未接线，闸门是概念上的，需要插件在 pre-execute 里强制检查。'),
            ('为什么 Todo 需要无进展检测？', '模型可能每轮重复提交同一清单或永远只标一项 in_progress，消耗轮次不推进；需要统计状态变化并对无变化轮次熔断。'),
        ],
    },
    '17 Jobs 与 Schedule': {
        'terms': [
            ('Job 生命周期', 'queued → running → done / cancelled；教学版 run 同步完成并写 result。'),
            ('调度边界', '真实调度的取消竞态、并发重入、失败重试与持久化租约；教学版均未实现。'),
        ],
        'explain': [
            'JobService 用 Map 存 Job；create 初始 queued，run 设 running、写“已执行：task”、直接变 done，没有 await 真实工作；cancel 任何状态都直接改 cancelled，包括已经 done 的任务。',
            '生产调度要补三条边界：取消要能中断正在运行的执行（AbortSignal/进程组 kill），已终态任务不允许再取消或改状态；同一 job 并发触发要用锁/租约防重入，周期任务要定义 overlap 策略（跳过或排队）；失败要区分可重试错误与永久错误，带退避重试与最大次数，并把状态持久化以便进程重启恢复。',
        ],
        'quiz': [
            ('当前 cancel 一个 done 的 job 会怎样？', '状态会被直接改成 cancelled，历史被改写；生产应拒绝取消终态任务或只记录取消请求。'),
            ('定时任务并发触发怎么防重入？', '用共享存储的租约/锁按 job id 互斥，并定义周期重叠策略；教学版内存 Map 没有并发保护。'),
        ],
    },
    '18 Subagent Provider 注册表': {
        'terms': [
            ('SubagentProvider', 'name + run(task, options) 契约；SubagentRegistry 按名字注册与分发。'),
            ('六类 Provider', 'spawn、fork、dsh SDK、ACP、Codex、Claude Code；教学版只实现进程内 spawn/fork 的抽象。'),
        ],
        'explain': [
            'SubagentRegistry.register 同名抛错并返回移除函数；run 查不到 provider 抛“子代理 Provider 不存在”，否则调用 provider.run。InProcessSubagentProvider 只是把 runner 函数包成 Provider。',
            '跨进程 Provider 的契约不止 run(task)：调用方还要决定传什么上下文（隔离还是 fork 最近 N 条事件）、工作目录与沙箱模式、权限规则是否继承、审批由父进程还是子运行时裁决、超时与取消如何传播、结果如何格式化回父会话。教学版把这些留给 runner 闭包，真实接入必须逐项定义，否则会出现子进程权限比父更宽或审批无人应答的漏洞。教学版不规定跨进程审批的默认归属；生产建议由父进程代答（保留统一审批 UI 与审计）或子运行时自带策略，并且无人应答一律拒绝，不能默认放行。',
        ],
        'quiz': [
            ('注册表型 Subagent 与独占型 Shell 的区别？', 'Subagent 可注册多个 Provider 按名选择；Shell 同一时刻只允许一个活跃执行环境。'),
            ('接一个跨进程子代理前必须对齐哪些契约？', '上下文继承范围、cwd/沙箱、权限与审批归属、超时取消、结果格式与错误映射、生命周期清理。'),
        ],
    },
    '19 进程内 spawn 与 fork': {
        'terms': [
            ('spawn', '隔离子代理：不继承父事件，只带任务描述，上下文干净。'),
            ('fork', '继承父会话前 inheritEvents 条事件（structuredClone），共享上下文但可能有副作用耦合。'),
        ],
        'explain': [
            'session.fork(id, inheritedEventCount) 复制前 N 条事件并深拷贝 payload；子代理若 fork 大量事件，父的中间工具输出也会进入子上下文，既占预算又可能泄露敏感信息。spawn 只传任务文本，边界清晰但需要把必要背景写进任务。',
            '选择表：需要独立探索、上下文污染风险高、任务可自包含时选 spawn；需要延续父对话细节且能接受上下文增长与共享副作用时选 fork，并限制继承条数/只继承摘要。跨进程 Provider 若使用 fork，必须把选定事件投影成消息再序列化，不能把内部事件对象直接丢给外部。',
        ],
        'quiz': [
            ('fork 默认全量复制有什么风险？', '子上下文包含父的全部工具输出与历史，token 成本高，且敏感数据进入子代理/外部进程。'),
            ('什么时候应该选 spawn 而不是 fork？', '任务自包含、需要隔离探索或外部 Provider 不可信时；spawn 上下文干净，代价是要显式提供背景。'),
        ],
    },
    '20 ACP、Codex、Claude Code 与 dsh SDK': {
        'terms': [
            ('外部运行时', 'ACP、Codex、Claude Code、dsh SDK 等由其他进程/产品执行任务的子代理或模型后端。'),
            ('桥接责任', '教学版只有 RPCGateway 与 MCPClientService 占位，没有真正的外部运行时适配器。'),
        ],
        'explain': [
            '本章的 mini 代码只展示 RPCGateway.call 的方法路由与错误包装，以及 MCPClientService 的进程内 connect/listTools/readResource；它们不是 ACP/Codex/Claude Code 的真实实现。阅读时应把它们当作“接缝形状”：请求有 method/params，响应有 ok/result 或 ok/error。',
            '真实接入外部运行时的难点在契约：上下文格式转换（消息/工具 schema 与对方协议互转）、权限与审批归属（外部进程是否复用父的沙箱与审批）、流式事件回传（增量文本、工具调用、思考）、取消与超时、进程退出清理、错误码映射。这些是面试追问的重点，也是教程明确声明的边界，不应把占位实现误当成完整桥接。',
        ],
        'quiz': [
            ('RPCGateway 的 call 返回形状是什么？', '{ok:true,result} 或 {ok:false,error}；方法不存在与处理函数抛错都走 ok:false。'),
            ('把 Claude Code 当子代理接入，权限由谁裁决？', '必须在接入契约里显式定义：通常父运行时保留审批权，通过受控工具/权限协议把需要确认的动作回传父进程；不能默认外部进程继承全部权限。'),
        ],
    },
    '21 Workflow 与 Agent Teams': {
        'terms': [
            ('Workflow', '把多个子任务按依赖/阶段编排的执行图。'),
            ('Agent Teams', '多个角色代理协作；教学版仅用 JobService + SubagentRegistry 表达任务与执行者分离。'),
        ],
        'explain': [
            'mini_dsh 没有真正的 Workflow 调度器：JobService 只管单任务状态，SubagentRegistry 只管按名找执行者。本章要理解的是职责拆分——编排层决定“谁在什么依赖下做什么”，执行层由 Provider 负责。',
            '多代理协作的常见坑：任务边界不清导致重复劳动；子代理共享文件互相覆盖；一个子任务失败没有取消其下游；结果汇总时丢失来源。真实实现需要任务图、依赖状态、取消传播与结果汇总格式，不能只靠模型自由对话。',
        ],
        'quiz': [
            ('JobService 与 SubagentRegistry 在 Agent Teams 里各管什么？', 'Job 管任务生命周期与状态，Registry 管用哪个 Provider 执行；两者当前没有自动编排依赖。'),
            ('子任务失败时下游任务应怎样处理？', '编排层应把下游标记为 blocked/cancelled 并传播取消，而不是继续执行或静默跳过。'),
        ],
    },
    '22 Skills：技能发现与加载': {
        'terms': [
            ('Skill', '可加载的操作说明书：name + description + instructions。'),
            ('渐进披露', '常驻只有目录（名字+描述），正文在模型调用 load_skill 时按需加载；教学版只实现 Map 注册与加载。'),
        ],
        'explain': [
            'SkillService 只有 register/get/list 三个方法，register 对同名抛错；skills.ts 本身不生成系统提示目录，也不校验 frontmatter。builtins 里的 load_skill 工具按 name 取 instructions，取不到返回错误。',
            '与真实渐进披露的差距：缺目录块注入（只暴露 name+description）、缺技能发现路径与来源优先级、缺 frontmatter 校验与 name 唯一性治理、缺加载后的会话内去重与 pinned 机制、缺按 policy 屏蔽。生产应把“目录常驻、正文按需、已加载去重、禁用不可见”四件事做全，否则要么挤爆上下文，要么模型根本不知道有技能可用。',
        ],
        'quiz': [
            ('教学版 Skill 没有目录块会怎样？', '模型看不到技能列表，只能靠提示词或猜名字调用 load_skill，发现能力弱；渐进披露的关键正是常驻轻量目录。'),
            ('load_skill 取不到技能时返回什么？', '返回 isError 的工具结果（错误信息），Loop 将其作为工具消息进入下一轮。'),
        ],
    },
    '23 MCP Client 与 Resources': {
        'terms': [
            ('MCP', '用 JSON-RPC 连接外部工具与资源的协议；真实传输有 stdio、HTTP/SSE。'),
            ('教学占位', 'MCPClientService 只在进程内 Map 存 server 定义，没有握手、超时、断线重连与清单刷新。'),
        ],
        'explain': [
            'connect 把 server 定义放进 Map（同名抛错），返回移除函数；listTools 遍历所有 server 的 tools，readResource 按 uri 查找 content，找不到抛错。没有 initialize 握手，也没有生命周期。',
            '真实 MCP 客户端至少要实现：initialize → initialized 通知 → tools/list / resources/list，带协议版本协商与超时；server 发出 tools/listChanged 后防抖刷新注册表；stdio 子进程退出时清理其工具并标记错误；HTTP/SSE 断线重连与请求 id 匹配；资源访问按 uri 做权限控制，server 能力声明要做供应链审查。',
        ],
        'quiz': [
            ('教学版 MCP 缺哪些协议阶段？', 'initialize/initialized 握手、协议版本协商、tools/list 与变化通知、resources/list、超时取消、断线重连与进程退出清理。'),
            ('MCP server 暴露 tools 后怎么进入模型工具列表？', '需由上层把它适配成 ToolDefinition 并注册，且做权限过滤；教学版只列在 MCPClientService 里，没有自动注册。'),
        ],
    },
    '24 ACP、headless、JSON-RPC 与 Python SDK': {
        'terms': [
            ('RPCGateway', '方法名到处理函数的 Map，call 包成 ok/result 或 ok/error。'),
            ('headless / SDK', '无界面运行与跨语言调用的入口；教学版用 RPCGateway 和 ProfileLoader 表达方法路由与组装。'),
        ],
        'explain': [
            'RPCGateway.register 覆盖同名方法不报错（直接 set），返回删除函数；call 捕获同步/异步处理函数异常并转成 {ok:false,error}。ProfileLoader 负责按条目挂载插件。',
            '把 RPC 作为边界的好处是前端、SDK、headless 共用同一方法表；风险是方法名与参数没有 schema 校验，错误只有字符串没有错误码，也没有鉴权/租户隔离。真实协议层需要 schema 校验、错误码分层、流式事件订阅与认证。',
        ],
        'quiz': [
            ('RPCGateway 对同名方法重复注册怎么处理？', '直接覆盖，不报错；这会让后注册者静默替换先注册者，生产应禁止或显式版本化。'),
            ('为什么 RPC 错误只有字符串不够？', '客户端无法按错误类型重试/提示；需要稳定错误码、可重试标志与结构化 details。'),
        ],
    },
    '25 Computer Use、Browser Use 与 LSP': {
        'terms': [
            ('ComputerUseService', '只记录已审批的 click/type/screenshot/scroll 动作，不操控真实桌面。'),
            ('高风险动作', 'click 可能提交/授权，type 可能输入敏感信息，screenshot 可能捕获隐私。'),
        ],
        'explain': [
            'submit 在 approved=false 时抛错，approved=true 时把 action push 进 actions 并返回全部记录；describe 列出三类动作的风险说明。',
            '真实 Computer Use 的核心不是“能点鼠标”，而是审批与隔离：每一步是否要确认、截图是否脱敏、输入是否包含密钥、动作是否可回放审计、失败如何中止。Browser Use 还涉及域名白名单、下载隔离与会话凭据；LSP 则是编辑后的诊断反馈。教学版只表达风险边界。',
        ],
        'quiz': [
            ('未审批的 Computer Use 动作会怎样？', 'submit 抛“Computer Use 动作未获审批”，不会记入 actions。'),
            ('为什么 screenshot 也是高风险动作？', '屏幕可能包含密钥、聊天记录、客户数据；需要脱敏、权限与审计，不能默认全屏采集。'),
        ],
    },
    '26 cordis_* 与 Creator Mode：自修改边界': {
        'terms': [
            ('Creator Mode', '让 Agent 修改/生成插件与配置来扩展自身能力。'),
            ('可逆性', '自修改必须挂到 Fiber/effect 上，卸载时能回收旧监听器、服务与定时器；教学版用 ProfileLoader + createMiniDsh 示意。'),
        ],
        'explain': [
            '教学版没有真正的 cordis_* 工具或沙箱编译；它用 ProfileLoader 挂载插件、createMiniDsh 组装运行时来示意“配置驱动能力”。',
            '自修改的风险边界：Agent 写的插件运行在主进程同权限下，能读文件/发网络；必须限制可写目录、代码审查、进程隔离、回滚与签名。所谓“可逆”依赖 effect：新插件注册的监听器/服务/定时器都要登记，卸载时 Fiber 逆序回收；如果插件绕过 ctx.effect 自己 setInterval 或 bus.on，卸载后仍会运行，自修改就不可逆。因此 Creator Mode 的前提是强制 API 面与审计。',
        ],
        'quiz': [
            ('为什么自修改插件的“可逆”依赖 effect？', '只有登记在 Fiber 的 effect 才会在卸载时逆序执行；绕过 effect 的定时器/监听器会残留，旧逻辑继续运行。'),
            ('Creator Mode 至少需要哪些隔离？', '代码审查/签名、低权限或容器运行、可写路径限制、网络出口控制、回滚与审计。'),
        ],
    },
    '27 Web UI、Host、Client 与 Typert RPC': {
        'terms': [
            ('Host / Client 分层', 'Host 持有运行时与服务，Client 通过 RPC/事件订阅展示与操作。'),
            ('Typert RPC', '真实 DSH 的类型安全远程调用层；教学版用 RPCGateway 方法表近似。'),
        ],
        'explain': [
            'RPCGateway 提供 register/call，没有订阅/推送通道；Web UI 需要的事件流、断线重连、会话隔离都未实现。',
            '多前端一致性依赖两件事：所有状态变化发事件并带单调序号，客户端带上次序号重连补拉；写操作走同一 RPC 入口并做权限校验，不能信任前端。教学版只演示方法路由，真实 Host 还要鉴权、并发控制与事件持久化。',
        ],
        'quiz': [
            ('为什么 Web UI 不能直接读 Host 的内存对象？', '跨进程/跨语言边界与权限隔离；必须通过 RPC 与事件流，且服务端做校验。'),
            ('RPCGateway 缺哪些多前端能力？', '事件订阅与推送、游标重放、鉴权、会话隔离、并发请求取消。'),
        ],
    },
    '28 可观测、回放、检索与诊断': {
        'terms': [
            ('事件溯源回放', '按 Session.events 顺序重放 append 的事件，重建消息与工具调用。'),
            ('可观测三件套', '事件日志、指标（token/时延/失败）、诊断检索；教学版只有 Session 与 EventBus。'),
        ],
        'explain': [
            'Session.events 保存完整事件序列；EventBus.snapshot 返回各事件监听器数量，可用于检查泄漏；没有持久化存储、指标聚合与全文检索。',
            '排障时应先按 session 回放事件，定位模型当时看到了哪些消息、哪个工具返回错误、哪条 Hook 改写了结果；再对照 EventBus 监听器数量与 Fiber effects 检查是否泄漏。生产需要把事件落到可查询存储（带 session/时间/类型索引），并对敏感字段脱敏。',
        ],
        'quiz': [
            ('为什么回放事件比打印最终消息更有价值？', '最终消息丢了中间工具调用、错误与 Hook 改写过程；事件序列能还原当时上下文与决策路径。'),
            ('EventBus.snapshot 能发现什么故障？', '某事件监听器数量随多次挂载/卸载持续增长，说明有插件未清理 effect，发生泄漏。'),
        ],
    },
    '29 mini_dsh 综合复刻与 16 个 demo 验收': {
        'terms': [
            ('demo 闭环', 'run_all 依次执行 16 个 demo 与 capstone，输出归一化快照并用 --check 比对。'),
            ('验收命令', 'npm test、node demos/run_all.mjs --check。'),
        ],
        'explain': [
            '本版验收：49 项测试全部通过（新增沙箱绕过、工具异常、参数改写、审批后 tools/execute 改参拒绝、finish 标志、连续压缩 6 项），17 份快照重新生成后 --check 全过。demo 覆盖从生命周期、注入依赖、Shell 替换、事件 Hook 到沙箱、压缩审批、技能/MCP 与综合长任务。',
            '读 demo 的方法：先看它注册了哪些插件/Provider，再看断言了哪些事件与状态，最后回到对应 mini 源码确认机制；快照是回归基线，不是理解替代品。',
        ],
        'quiz': [
            ('如何确认改动没有破坏已有行为？', '跑 npm test 与 node demos/run_all.mjs --check，测试守单元语义，快照守端到端输出。'),
            ('为什么修改源码后要重新生成快照？', '快照是行为基线；有意改变输出（如新增 finish 字段）时必须显式更新并审查差异，不能让它静默失配。'),
        ],
    },
    '30 求职面试表达：把项目转成岗位能力': {
        'terms': [
            ('问题—机制—代码位置—取舍—验证', '面试回答的五段结构。'),
            ('证据链', '测试、快照、demo 输出与可复现命令构成的交付证明。'),
        ],
        'explain': [
            '讲 DSH 时不要从“有哪些包”开始，而从一个问题开始：为什么 Loop 不直接 new 工具？由此引出 Context 服务表、inject 等待、Fiber 清理，再落到 context.ts/fiber.ts 的具体方法，最后说代价（运行时查找、生命周期竞态、排障成本）与验证（49 测试、17 快照）。',
            '常见追问：插件化到底解决了什么？答：把编译期依赖换成运行时组装，能替换 Shell/模型/工具而不改 Loop；代价是调用链与生命周期复杂度。再说清“自修改为什么危险”：插件同权限，只有走 effect 才能卸载回收，否则残留。',
        ],
        'quiz': [
            ('用 30 秒介绍 mini_dsh，你会怎么组织结构？', '先定位（Harness 机制教学内核），再列 4 个最关键组成（Context/Fiber 插件、事件总线、AgentLoop、工具/权限/沙箱），最后给验证数字与一个取舍。'),
            ('面试官问“你的实现和真实 DSH 差距在哪”，怎么答不扣分？', '主动列差距：真实沙箱用 OS 隔离、MCP 有完整握手、Skills 有渐进披露、调度有租约；教学版用可运行简化验证机制，并说明生产如何补。'),
        ],
    },
}