# Round 2 候选者作答记录

## 评审抬头

- 评审角色：候选者（argue 评审第二轮，定向复验加新抽查，只依据教程正文作答，不引入外部知识）
- 答题范围：Q31–Q40 共 10 题，每题含主问与追问 1/2；复查项 R01–R04 归面试官，本卷不计分，仅在文末"新发现问题"一节顺手记录复核中发现的疑点
- 知识来源：`source/` 27 章正文、`00_front.md`、`appendix_a`–`appendix_d`；`docs/FIGURES.md`、`harness_atlas.html` 与 `_work/facts/` 仅用于核对"教程确实这么写"的原文
- 总字数自述：本卷正文 7308 个汉字（脚本统计 `[\u4e00-\u9fff]` 计数），作答 Q31–Q40 共 10 题；作答前先回读了当前版 `appendix_a.md`（§03、§13 已二次修改）、`appendix_b.md`、`appendix_c.md`、`appendix_d.md`、`ch01_3.md`、`ch02_2.md`、`ch02_3.md`、`ch03_2.md`、`ch03_4.md`、`ch04_2.md`、`ch00_3.md`、`ch00_5.md`、`FIGURES.md`、`harness_atlas.html` 与七份事实卡。

---

## Q31　附录 A §03 最大轮次七样本口径（复验）｜对应：appendix_a §03、ch01_3

**结论**：附录 A §03 现在给七家的口径为——PI `maxTurns` 缺省 20；DA 框架侧不控模型调用次数、只把 `recursion_limit` 抬到 9999，6 次只是 demo_14 自定义中间件的预算提醒；DSH `maxIterations=6`；OC `maxSteps` 默认 12；DF `max_turns` 换算 `recursion_limit`；Codex `maxIterations`；Hermes 主循环 `agent.max_turns` 与子代理 `delegation.max_iterations` 是两个预算（文档 500 / 50，锁定源码未配置即不限）。

**展开**：

- 主问：逐家口径如上。护栏名字与定位：PI 双层 Loop 内的 `maxTurns`；DA 框架层无轮次护栏，只有 LangGraph 图步数配置；DSH AgentLoop 私有字段 `maxIterations`；OC SessionRunner 的 `maxSteps`；DF policies 里的 `max_turns`（代理级回合护栏）；Codex 教学 `runTurn` 依赖集合里的 `maxIterations`；Hermes 父子各持一份 `IterationBudget`，对应两个配置参数。
- 追问 1（是什么）：PI `maxTurns` 缺省 20，超限广播 `agent_end` 并返回 `reason=max_turns`；OC `maxSteps` 默认 12，超限发 `session.step_limit`、返回 `finish=step_limit`；Codex 教学 `DEFAULT_MAX_ITERATIONS=12`，超限 turn 记 failed、`error=max_iterations_exceeded`。需要说明：附录 A §03 的 Codex 行只登记参数名 `maxIterations`，12 这个默认值出现在 ch01_3 对照表 Codex 行与事实卡，附录 A 条目本身未把 12 写进格内。DA 这条在附录 A 与 ch01_3 都写明：框架侧不控模型调用次数，仅 `recursion_limit=9999` 抬图步数上限；6 次挂在 demo_14 的 `AuditMiddleware`，经 `wrap_model_call` 追加"单次任务最多调用 6 次模型"的预算提醒，属于自定义中间件演示，不是框架护栏。
- 追问 2（边界/反例）：不能把 DA 的 6 次说成框架轮次上限——那是 demo_14 自定义中间件里的提醒性文案，框架真实侧循环次数不由 DeepAgents 控制，条件边路由到结束节点，`recursion_limit=9999` 只抬高步数，不限成本、不限重复调用工具、不提供超时。DF 的 `max_turns` 不能直接透传 `recursion_limit`：`recursion_limit` 数的是超步（每个图节点一次），每条中间件 hook 编译成自己的节点（`{middleware}.before_model`、`{middleware}.after_model`），一个回合成本 = before_model 节点 + model + after_model 节点 + tools；真实 turn 预算须经 `turn_budget.py` 按装配链节点数换算成 `recursion_limit`。直接透传会被中间件链深度除一次，子代理链编译七到八个循环节点，回合数买到的远少于配置值。

**代价或陷阱**：把图步数上限当成业务轮次护栏，会导致上限要么过早截断、要么形同虚设；DA 的 6 次若被背成框架默认值，面试追问"未配置时行为"会答不上来；`recursion_limit=9999` 的代价是死循环只会继续烧 token，不兜底成本与墙钟。

**出处**：appendix_a §03"最大轮次（Max Turns）"条目；ch01_3 第 4 节七样本对照表 PI/DeepAgents/DSH/OpenCode/DeerFlow/Codex/Hermes 七行、第 5 节第二条代价、第 6 节反例；事实卡 da.md L34/L82/L84/L238、df.md L73/L74/L208、pack_03.md L10/L44/L64/L84/L100/L124/L148。

自评：5/5（七家口径齐全，PI 20、OC 12、Codex 12 与超限标记答对，DA 6 次归属 demo_14 中间件、框架侧仅 `recursion_limit=9999` 说清；附录 A Codex 行未写 12 的位置缺口也如实标注）。

---

## Q32　附录 A §04 Hermes 游标口径（复验）｜对应：appendix_a §04、ch01_4

**结论**：附录 A §04 现在对 Hermes 的表述是"按 seq 序号升序回放"，断线补发依据的是消息记录里的 `seq` 序号字段，不是时间戳；旧标签"时间戳"已消除。

**展开**：

- 主问：Hermes 会话消息落 SQLite 表（自增主键 id、`session_id`、`seq`、`role`、`content` 等），另有 FTS5 虚表 `messages_fts`，索引 `idx_messages_session(session_id, seq)`；`/resume` 走 `load(session_id)` 按 seq ASC 回放。游标条目登记为"按 seq 序号升序回放"。
- 追问 1（是什么）：四家游标/重放依据分别是——OpenCode：`HubEvent = {seq, type, sessionID?, data}`，`seq` 从 0 全局单调递增、事件只追加不删除，客户端记最后 seq，重连带 `after=`，服务端 `since(after, sessionID)` 过滤 `seq > after` 且会话匹配；Codex CLI：`EventLog` 只追加、seq 单增，`since(afterSeq, threadId)` 补发；DeerFlow：`RunEventStore` 同线程 seq 严格递增，桥接层只认 `Last-Event-ID`，`after_seq` 属存储层 REST 分页，两层不做取大值合并，订阅者落后到缓冲外返 `StreamGap` 并停止，不伪造完整重放；Hermes：按 seq ASC 回放。另：PI 无游标，DA 未涉及，DSH 教学版只有事件序号、无游标重放机制。
- 追问 2（边界/反例）：Hermes 游标不能写成"时间戳"——会话回放排序键是 `seq`，`ts` 只是消息附带的时间字段，不是补发依据；事实卡显示表结构同时有 `seq` 与 `ts`，回放走前者。事件流只追加、序号单调意味着：客户端可以各自持有游标互不干扰，服务端按序号区间补发；但缓冲不足时必须明确返回缺口（DF 的 `StreamGap`），不能伪造补齐；序号单调也意味着迟到事件不会被重排，回放顺序与写入顺序一致。

**代价或陷阱**：把 `ts` 当游标会在并发交错历史时排错顺序；把 DF 的 `Last-Event-ID` 与 `after_seq` 当成同一游标是附录 C 已登记的冲突项，真实分层为准；教学 mini 的 StreamBridge 在入口把两者取大值合并，属教学简化，不能外推到真实实现。

**出处**：appendix_a §04"游标（Cursor）"条目；ch01_4 会话与事件协议（附录 D 第 1.4 章答题要点对照样本段）；事实卡 hermes.md L100/L102/L114、oc.md L34/L84/L89/L90、df.md L82/L83/L85/L206、codex.md 事件流段；harness_atlas.html L589–592 图 1-4 样本表。

自评：5/5（Hermes 按 seq 升序回放答对，四家游标名与过滤函数对应不错位；区分了 seq 与 ts，也指出 DF 两层游标不合并的边界）。

---

## Q33　附录 A §13 Codex 超时与截断归类（复验，含残余项）｜对应：appendix_a §13、ch03_2、ch02_3

**结论**：附录 A §13 现在写明 Codex 分三个独立口径——shell 教学超时 1000ms（真实 10000ms、退出码 124）；Code Mode 另有 `timeoutMs=1000`；`maxResultChars=500` 是返回值截断预算而不是超时。1000ms 归属 shell 教学超时，500 字符归属 Code Mode 返回值字符截断。

**展开**：

- 主问：§13 超时条目 Codex 行原文口径为"shell 教学超时 1000ms（真实 10000ms、退出码 124），Code Mode 另有 timeoutMs=1000，它的 maxResultChars=500 是返回值截断预算而不是超时"。三个口径互不混用：shell 命令执行超时、Code Mode 执行超时、Code Mode 返回值字符截断。
- 追问 1（是什么）：shell 教学超时 1000ms，真实 10000ms，超时退出码 124。Code Mode 三个参数各管一件事：`budgetTokens=1000` 是工具可见目录/上下文的 token 预算；`maxResultChars=500` 是返回值 String 化后截 500 字符的截断预算；`timeoutMs=1000` 才是 Code Mode 的执行超时。另外教学 MCP 链路 `timeoutMs=3000`，是 MCP 调用的独立超时，登记在 ch03_2 对照表与事实卡，不与 shell 超时混算。
- 追问 2（边界/反例）："Code Mode 1000ms"是旧的错位标签——Code Mode 确有自己的 `timeoutMs=1000`，但 1000ms 这个 shell 数字原来被错挂到 Code Mode 头上，容易把 shell 教学超时与 Code Mode 超时说成同一条；500 字符是返回值截断预算，写进超时条目会造成双重误读：要么把字符预算当成 500ms 超时，要么让读者以为 Code Mode 同时有 1000ms 与 500ms 两个超时。MCP 教学 3000ms 与 shell 1000ms 不是同一超时：前者属 MCP 协议调用挂起请求的清理时限，后者属 shell 命令执行时限，分属两条工具链路。

**代价或陷阱**：超时与截断混类会在面试里被追问"500 是什么单位、管哪一段返回"时露怯；Code Mode 的 `vm.Script` timeout 只管同步执行，await 悬挂靠外层 `Promise.race` 回 `code mode timeout`，教学内核未做真实字节/token 双预算折算。

**出处**：appendix_a §13"超时（Timeout）"条目；ch03_2 第 4 节对照表 Codex 行（超时 3000 ms）与第 4 节"生命周期与超时"段；ch02_3 第 4 节对照表 Codex 行（Code Mode 另截 500）与第 5 节"预算之外的配套上限"段；事实卡 codex.md L158/L194/L298/L331/L333/L334。

自评：5/5（三个独立口径分清，`timeoutMs=1000` 与 `maxResultChars=500` 未混，MCP 3000ms 独立超时单独点出；旧错位标签的成因与误读方向都答到）。

---

## Q34　ch02_2 DSH retained 未接线标注（复验）｜对应：ch02_2、appendix_c

**结论**：ch02_2 对照表 DSH 行与读表段现在都写明 retained 是"教学演示字段，未接线回灌"；compact 虽然返回 retained，但教学内核 AgentLoop 只消费 summary，retained 没有被回灌进上下文。

**展开**：

- 主问：DSH 压缩字符预算为 500 字符（`compactionThreshold=500`，>500 触发），保留最后 2 条。compact 返回两个字段：`summary` 与 `retained`。教学内核里 AgentLoop 只消费 `summary`（摘要作 system 消息置顶投影），`retained` 未接线回灌；附录 C ② 冲突表登记裁定为"按教学演示字段处理"。
- 追问 1（是什么）：对照表 DSH 行原文："字符预算超 500 触发，合并旧摘要与用户主题；retained 留最后两条（教学演示字段，未接线回灌）；摘要作 system 消息置顶；原始事件留 Session.events"。读表段补充：compact 虽返回 retained（留最后两条），但教学内核的 AgentLoop 只消费 summary、retained 没有接线回灌，它只是演示字段。另一条 DSH 压缩规则是上一轮摘要消息并入新摘要，避免旧摘要被丢掉。
- 追问 2（边界/反例）：不能把"retained 留最后两条"读成压缩后自动把这两条带回上下文——字段存在于返回值里，但回灌链路在 mini 内核里没有接上，模型下一轮看到的投影只含摘要与当前消息，不含 retained 列表。这一标注若不写明，面试会造成两类误判：一是以为 DSH 压缩天然保留最近两条原话、对照别家保留窗口时算错上下文构成；二是把教学演示字段当成真实框架的已落地行为，推断真实 DSH 的压缩回灌语义。

**代价或陷阱**：把未接线字段说成已生效机制，属于"把教学边界讲成生产能力"；原始事件虽留 `Session.events`，但那是事件留痕，不等于进了模型输入投影；DSH 教学版压缩点必须落在完整 exchange 边界，否则严格 API 会因孤立 tool 消息拒绝请求。

**出处**：ch02_2 第 4 节对照表 DSH / Cordis 行、第 4 节读表段（DSH 多看一眼句）、第 4 节"关键数字要回到原文"段；appendix_c ② 冲突表 DSH 行（文档易称 retained 字段已回灌上下文）；事实卡 dsh.md L142/L267、pack_07 压缩段。

自评：5/5（retained 教学演示字段、未接线回灌点明，AgentLoop 只消费 summary 与 500 字符/2 条数值答对；误判方向两层都说清）。

---

## Q35　ch04_2 Hermes 子代理与主循环两个轮次参数（复验）｜对应：ch04_2、appendix_c、ch01_3

**结论**：ch04_2 Hermes 子代理行点出的是 `delegation.max_iterations`；它与主循环的 `agent.max_turns` 是两个独立参数，分属主循环预算与子代理预算，不能合并引用。

**展开**：

- 主问：ch04_2 对照表 Hermes 行原文："子代理自带的 delegation.max_iterations 文档写 50、锁定源码未配置即不限（以源码为准），与主循环的 agent.max_turns 是两个参数"。两个参数分开写，是因为父子各持一份 `IterationBudget`：主循环预算约束当前回合迭代次数，子代理预算约束委派出去的分身迭代次数。
- 追问 1（是什么）：`agent.max_turns`：文档/`AGENTS.md` 写默认 500；锁定源码 `hermes_cli/config.py` 的 `resolve_turn_limit` 未配置解析为不限（`TURN_LIMIT_UNLIMITED`）；mini 教学镜像按 500 取默认。`delegation.max_iterations`：文档口径默认 50；锁定源码 `agent/subagents/config.py` 的 `_get_max_iterations()` 走 `resolve_turn_limit`，未配置/0/-1/unlimited 为不限；mini 教学镜像取 50。附录 C ② 分两行登记：主循环行（文档 500 / 源码未配置不限 / mini 500）与子代理新增行（文档 50 / 源码未配置即不限 / mini 50），参数名分开写。
- 追问 2（边界/反例）：两个参数合并引用会出两类问题：一是把 50 与 500 当成同一参数的矛盾说法，误判为文档与源码打架；二是漏掉父子预算独立这一结构，以为子代理继承主循环轮次上限。附录 C ② 现在分两行登记 Hermes 这两个预算（L63 主循环行、L64 子代理行），裁定均为"两写，注明 mini 取值；参数名分开写"。另：Hermes 子代理全新会话隔离、`inherited_messages=0`，`MAX_DEPTH=1`，更深需显式 `max_spawn_depth`，默认不挂墙钟超时，这些是与轮次预算并列的委派边界。

**代价或陷阱**：把文档默认值当成生产缺省会在追问"未配置时是否限制回合"时答错；源码未配置即不限，意味着真实侧缺省并不兜底轮次，生产要另配预算；mini 取值 500/50 只是教学镜像口径，不能回写成源码默认值。

**出处**：ch04_2 第 4 节对照表 Hermes 行、读表段（Hermes 子代理迭代数句）；appendix_c ② 冲突表 Hermes 两行（L63、L64）；ch01_3 第 4 节对照表 Hermes 行；事实卡 hermes.md L87/L255/L315/L321。

自评：5/5（参数名与文档/源码/mini 三档口径配对正确，明确是两个参数；附录 C 分两行登记的位置答对）。

---

## Q36　ch01_3 DeerFlow 三数 12/8/4 区分（复验）｜对应：ch01_3、appendix_c

**结论**：ch01_3 现在把三数分层为——`AppConfig.recursion_limit=12` 是图步数上限；policies `max_turns=8` 是代理级回合护栏；子代理默认 `max_turns=4`。三者不是同一层级的上限。

**展开**：

- 主问：12、8、4 各自性质：12 是 LangGraph 图的超步（recursion_limit）上限，数的是图节点；8 是 policies 里 lead 代理的回合护栏（业务轮次）；4 是子代理规格的默认回合护栏。对照表 DeerFlow 行原文："mini recursion_limit=12 是图步数上限，与业务轮次不是一回事；policies max_turns=8 是代理级回合护栏，要经 turn_budget 换算成超步；子代理默认 max_turns=4；中间件 hook 各编一个节点"。
- 追问 1（是什么）：作用层级：`recursion_limit=12` 落在图引擎层，限制一次 invoke 内的图节点步数；`max_turns=8` 落在代理策略层，约束 lead 代理"思考+行动"回合；子代理默认 4 落在 `SubagentSpec`/`SubagentBudget`（mini 并发 2、总数 4、默认 4 turn、超时 10.0 秒）。业务轮次不能直接配成图步数，须经 `turn_budget.py` 按实际装配链节点数换算 `recursion_limit`。
- 追问 2（边界/反例）：把 `max_turns` 直接透传成 `recursion_limit` 会被中间件链深度除一次：每条中间件 hook 编译成自己的节点（before_model、after_model），一个回合要算上 before_model 节点 + model + after_model 节点 + tools 多个超步；事实卡举例子代理链编译七到八个循环节点，`max_turns=150` 实际只买到约 18 回合。换算口径对不上，上限要么过早截断、要么形同虚设。附录 C ② 冲突表登记裁定：`max_turns` 是代理级回合策略，须经 turn_budget 按装配链节点数换算 recursion_limit，以源码换算为准。

**代价或陷阱**：把 12 当业务轮次护栏是最常见的混淆，会把图引擎步数限制误读成代理回合限制；真实子代理预算另有口径（默认 50 轮、900 秒超时，全局超时 1800 秒），mini 4 轮/10 秒是教学取值，两套不可混写。

**出处**：ch01_3 第 4 节对照表 DeerFlow 行、第 6 节反例（中间件 hook 各编一个节点句）；appendix_c ② 冲突表 DeerFlow 行（max_turns 易说成图递归上限）；事实卡 df.md L73/L74/L171/L172/L208。

自评：5/5（12 图步数、8 代理回合、4 子代理回合三层分清，turn_budget 换算关系与中间件 hook 编节点的超步计算答对）。

---

## Q37　附录 A 术语表七样本叫法一致性（新抽查）｜对应：appendix_a §02、§05、§08

**结论**：术语表四个术语的七样本叫法对照如下，且"未涉及/教学未实现/未单列"三种状态在表内有明确分工；某格为空不能直接判定真实项目缺这块能力。

**展开**：

- 主问（三对以上叫法）：
  1. 回退链（Fallback Chain，§02）：PI 教程未涉及；DA 未涉及；DSH 未涉及；OC 三级回退；DF 工厂按名解析（`resolve` 模型名）；Codex 注册表匹配；Hermes FallbackChain（字段 providers/attempts/switches/active_index/final_provider）。
  2. 检查点（Checkpoint，§05）：PI 无持久化检查点；DA `interrupt_on` 恢复；DSH 事件日志可重建；OC InputJournal；DF full/delta 双模式；Codex rollout；Hermes 即时落库。
  3. 分支（Fork，§05）：PI 未涉及；DA fork 继承父历史（beta）；DSH `Session.fork`；OC `parentThreadId`；Codex `parentThreadId`；Hermes 新会话隔离；DF 未单列。
  4. 落盘溢出（Spill，§08）：PI 未单列；DA `_blob_offload`；DSH 未实现；OC ToolOutputStore spill 日志；DF 未单列；Codex 轨迹备注；Hermes `process_log`。
- 追问 1（是什么）：回退链一侧，有解析/匹配机制的是 OC（三级回退）、DF（工厂按名解析）、Codex（注册表匹配）、Hermes（FallbackChain）；PI、DA、DSH 在教程里标未涉及。Hermes 回退链处于主模型不可用时按顺序切换备用模型的位置，限流与服务端错误直接记录失败并切下一家，鉴权失败先轮换凭据、同一 provider 最多重试一次才切走。
- 追问 2（边界/反例）：三种状态的区别："未涉及"指教程正文没有讲该机制（如 DA 回退链、PI 检查点之外的部分条目）；"教学未实现"指 mini 内核里该概念有位置但未落地（如 DA 流式教学未实现、DSH 截断未实现）；"未单列"指术语表/本章未展开这一格（如 PI、DF 的 spill 未单列）。看到某样本某术语为空，不能直接判定真实项目缺这块能力：空格可能是教学省略、术语表未展开，也可能是真实侧由框架或宿主补齐；附录 C ③ 规则明确"教程未涉及的机制写教程未涉及，不用外部推测补齐，也不把真实系统的能力安到教学内核上"，反向同样成立。

**代价或陷阱**：把"未单列"读成"真实不支持"会低估框架；把"教学未实现"读成"框架没有该机制"会错判成熟度；继承父历史的 fork 分支要额外承担 token 成本与噪声污染，术语表对照时要连同代价一起记。

**出处**：appendix_a §02 回退链条目、§05 检查点与分支条目、§08 落盘溢出条目；appendix_c ③ 全书引用规则；事实卡 hermes.md L68、df.md L89/L90、oc.md L205。

自评：5/5（三对以上叫法对应不错位，三种状态区分清楚，空格不能外推真实能力的边界答到）。

---

## Q38　附录 B 速查卡定位、特色、代价与规模数字（新抽查）｜对应：appendix_b

**结论**：PI、DeepAgents、DSH / Cordis 三张速查卡的定位、特色、代价与规模数字均能在附录 B 与附录 C ① 表对上；规模数字只描述 mini 教学工程，不能换算成真实仓库代码行数。

**展开**：

- 主问（三张卡）：
  1. PI：定位一句为"统一 StreamFn 接模型、双层 Loop 跑工具、规划与子智能体与审批全部外置到扩展的精简 Agent Harness"。特色举两条：双层 Loop，内层处理工具调用与转向、外层处理跟进与结束条件；工具执行分准备、执行、收尾三段式，扩展拦截优先于宿主钩子。代价举两条：模型层是离线确定性 Mock，未接真实多供应商；会话只存内存消息数组、不写磁盘，无会话树与断线重放。规模：教学工程 v2 共 22 个源码文件、3136 行；15 个 node:test 测试文件共 101 项用例；14 个可运行 demo，快照共 191 行。
  2. DeepAgents：定位一句为"把文件系统、子代理、摘要压缩、权限、技能、记忆、审批等 Harness 能力打成默认中间件栈的 LangChain Agent 框架"。特色举两条：全部 Harness 能力以可组合、可替换、可排除的独立中间件或后端存在，可单独测试；文件后端分状态、文件系统、组合路由三层抽象，对模型呈现统一虚拟根路径。代价举两条：权限默认放行，规则只是交互护栏而非安全边界，shell 与执行类动作不在文件权限规则覆盖面内；0.7.37 默认不挂待办清单中间件，默认工具没有规划写入工具。规模：16 个 demo 加 1 个 capstone 综合案例；17 份快照；63 项 pytest，分布在 5 个测试文件；mini_deepagents 共 13 个模块，纯标准库、全部同步函数。
  3. DSH / Cordis：定位一句为"一切皆插件的 Cordis 型 Agent Harness，主循环只做编排，能力全部经 Context 服务契约接入"。特色举两条：模型、工具、会话、沙箱、Shell、子代理、UI 都通过稳定服务契约接入，不写死在主循环；Context 带作用域做服务查找与事件入口，Service 按名称暴露，Fiber 承载一次挂载的状态、配置、副作用与清理函数。代价举两条：静态调用换成运行时查找，调用链变长，排障必须看服务表与事件顺序；插件激活顺序由依赖图决定，存在等待、超时、卸载与旧回调残留等竞态，配置化组装中途失败没有事务回滚。规模：16 个独立 demo 加 1 个插件化长任务 Capstone；49 项 node:test 测试全部通过；17 份快照 check 全部通过。
- 追问 1（是什么）：三张卡的规模数字如上；对照附录 C ① 表：PI 14 demo、101 用例、15 测试文件、191 快照行；DA 16 demo 加 1 capstone、63 pytest、5 测试文件、17 快照、13 模块；DSH 16 demo 加 1 Capstone、49 项 node:test、17 快照。这些数字描述的是对应的 mini 教学内核，不是真实仓库的源码文件数或代码行数；附录 C ① 读表段明确三类数字（demo/案例数、快照数、测试断言数）只描述教学验收规模，不与真实生产代码规模混算。
- 追问 2（边界/反例）：教学省略项要分两类。PI 的"无持久化会话"属教学内核边界：真实 PI 为版本 3 的 JSONL 会话树，教学内核无落盘；离线 Mock 同理是教学为确定性快照做的替换。DA 的"默认不挂规划中间件"是框架真实取舍：0.7.37 主栈无 TodoListMiddleware、默认工具无 write_todos，不是 mini 砍掉的；权限默认放行也是真实侧规则定位（交互护栏）。DSH 的"计划闸门未接线"属教学占位：状态三层齐全但闸门没接到工具执行管线；运行时查找的竞态与无事务回滚则是插件化架构的真实取舍。把教学边界当成框架短板，或把框架真实取舍当成教学省略，都是速查时常见的误读。

**代价或陷阱**：规模数字跨样本照搬会错（OC 31 案例/95 断言/31 快照，DF 32 demo/123 方法/452 断言/32 快照，Codex 32 案例/115 断言/32 快照，Hermes 32 案例/345 用例/23 文件/32 快照，各卡以附录 B 为准）；教学省略的异步并发、持久化检查点、真实重试降级不能外推为生产能力。

**出处**：appendix_b PI 卡（L7–13）、DeepAgents 卡（L17–23）、DSH / Cordis 卡（L27–33）；appendix_c ① 七样本版本基线表 L9–11 及读表段；事实卡 pack 规模段。

自评：5/5（三张卡特色/代价各两条以上、规模数字与附录 C 对齐，教学边界与真实取舍两类分开）。

---

## Q39　附录 D 自测/面试速查与正文一致性（新抽查）｜对应：appendix_d、ch01_3、ch02_2、ch03_4

**结论**：附录 D 第 1.3、2.2、3.4 三章要点与对应正文口径一致，未见数字回潮；Codex 二次压缩三条字段规则齐全，DA 不自研 Loop 与 3.4 沙箱结论均能回正文定位。

**展开**：

- 主问（三章对应）：1.3 章对应 ch01_3 主循环；2.2 章对应 ch02_2 上下文压缩；3.4 章对应 ch03_4 执行环境与沙箱。要点归属：1.3 章自测"DA 为什么不自研 Loop"参考答案为 `create_deep_agent` 组装完中间件后调用 LangChain `create_agent`，底层 LangGraph 图（模型节点、工具节点、条件边）驱动，DA 只叠加中间件钩子、不实现 while 循环、不做图调度——与 ch01_3 对照表 DeepAgents 行、附录 C ② DeepAgents 行一致。2.2 章面试要点 Codex 字段规则三条——目标旧值优先、文件与约束取并集、下一步取最新——与 ch02_2 第 7 节答题要点一致。3.4 章自测"策略层规则不能代替 OS 级沙箱"答案为规则只约束经过工具入口的动作，拦不住自起子进程、自建连接，真实隔离下沉到 OS 沙箱、容器或远端后端——与 ch03_4 第 5 节第二条共性、第 7 节自测 1 一致。
- 追问 1（是什么）：2.2 章 Codex 二次压缩字段规则三条：目标字段旧值优先；文件与约束字段取并集；下一步字段取最新。对照其他样本：OpenCode 合并旧检查点并标注新历史优先；DSH 把上一轮摘要并入新摘要。1.3 章 DA 不自研 Loop 的原因：循环控制权在 LangChain/LangGraph，DA 只提供中间件钩子（before_agent/before_model/modify_request/wrap_model_call/after_model/wrap_tool_call/after_agent），图节点调度由框架完成。
- 追问 2（边界/反例）：附录 D 速查若与正文数字不一致，以附录 C 与锁定源码为准；附录 C ③ 规则要求冲突两写、注明出处，正文引用先回本表核对基线。速查里的教学口径不能外推真实项目：如 DA 教学 MiniDeepAgent._run 按 max_turns 循环是教学复刻，真实侧循环由图引擎承担；DF mini 用词项重叠打分、自实现极简 StateGraph，真实后端才可插拔向量检索、整体跑在 LangGraph 之上；速查摘要为确定性规则抽取，不代表真实系统按相关性淘汰旧信息。

**代价或陷阱**：把速查要点当成完整正文讲述会漏掉边界条件（如 DA 恢复必须配 checkpointer 且同 thread_id；DF 检查点模式进程启动后冻结）；速查题面只给答题骨架，细节数字、失败路径仍要回正文表格与读表段补齐。

**出处**：appendix_d 第 1.3 章（L71–75）、第 2.2 章（L107–111）、第 3.4 章（L161–165）；ch01_3 第 4 节 DeepAgents 行、第 7 节自测 1；ch02_2 第 7 节答题要点；ch03_4 第 5 节第二条共性、第 7 节自测 1；appendix_c ③ 引用规则。

自评：5/5（三章要点与正文对应得上，Codex 三条字段规则齐全，冲突裁定顺序与教学/真实边界答到）。

---

## Q40　图册、正文与插图一致性（新抽查）｜对应：harness_atlas.html、FIGURES.md、ch01_3

**结论**：图 1-3"主循环状态机"是 F07 交互图，数据来自 pack_03，导出尺寸 1120×780；图上七样本节点旁标注与 ch01_3 对照表一一对应，控件为样本 chip 加步骤播放。

**展开**：

- 主问：FIGURES.md 标注图 1-3 为 F07（交互），不是静态图；harness_atlas.html 规格条 L1058 为 `id:"1-3"`, `kind:"交互"`, `chapter:"1.3"`, `src:"pack_03"`, `h:780`, `controls:["chips","steps"]`；导出尺寸表 `"1-3":[1120,780]`。七样本在主循环上的名字：PI 双层 Loop、DA LangGraph 图（create_agent）、DSH `maxIterations=6`、OC drain/step、DF LangGraph worker、Codex turn 生命周期、Hermes `run_conversation`，与 ch01_3 第 4 节对照表七行做法列一致。
- 追问 1（是什么）：数据来自 `pack_03`（第 3 节主循环七样本素材）。两种交互：步骤播放用"上一格/下一格"按钮，带 `data-step` 的节点只在 k≥n 时高亮/显示，逐步点亮状态机并显示该步七样本分别叫什么；样本 chip 点击后把该图 `data-focus` 置为该样本，`data-s` 不等于它的元素降透明到 0.15，只高亮该样本差异注记，再点同一 chip 或"全部"复原。图卡片含图号加标题、SVG、怎么看、交互玩法、对应章与事实包五段固定文字。
- 追问 2（边界/反例）：Word 静态导出版缺控件信息这一边界在 ch00_3 说明：Word 讲义内嵌静态导出版本，离线阅读要配合正文表格一起看，弥补控件信息缺失；静态图看不到交互过程，需回对应章节正文与对照表补齐被隐藏的差异注记、关键阈值和失败路径。若图上把某样本循环归属标反（如把 DA 画成自研循环），对照正文两处可发现：一是 ch01_3 第 4 节对照表 DeepAgents 行"真实不自研 Loop，组装完中间件交 LangChain create_agent"，二是附录 C ② DeepAgents 首行冲突裁定（组装中间件栈后调用 LangChain create_agent，底层 LangGraph 图执行，以源码为准）。全书 27 图 = 16 交互 F01–F16 + 11 静态 S01–S11。

**代价或陷阱**：图上节点旁注记是逐步细节名（如 PI 的 `prepareNextTurn`、OC 的 `Promise.all` 并发），与对照表主循环名是两层粒度，不能把节点注记当成样本的循环归属；静态导出默认态只保留全貌，阈值数字、结束原因、中断点仍在正文；FIGURES.md 约定交互图 ★ 标注，读图前先认 F/S 编号。

**出处**：docs/FIGURES.md §2 图 1-3（L102–106）、§0.3 控件约定、§0.4 导出模式；harness_atlas.html L384 导航表、L536–582 renderLoop、L1058 规格条、L1113 导出尺寸表；ch01_3 第 3 节图 1-3 与第 4 节对照表；ch00_3 第 3 节（L24、L32、L62、L84）静态边界说明。

自评：4/5（交互/静态归属、数据包编号、尺寸与两种交互答对；七样本主循环名与对照表一致，但 atlas 节点注记是逐节点细节名，与题面单名层级略有出入，留 1 分边界）。

---

## 新发现问题（本轮复核顺手记录，供面试官 R01–R04 与后续裁定）

1. **ch05_1 Hermes 事件回放排序措辞与 §04 游标口径需再核**：ch05_1.md L32 与 L34 写 Hermes "CallbackBus 先记带时间戳事件再分发，按时间戳排序后回放"；事实卡 hermes.md L289 显示这是 CallbackBus 的 `timeline()` 按 `t_ms` 排序，与会话消息按 seq ASC 回放（hermes.md L102、appendix_a §04）是两条总线。机制上不冲突，但正文未点明"时间戳排序"属事件总线、"seq 回放"属会话库，读者易把两处措辞混为一谈。建议在 ch05_1 该行补一句区分。
2. **FIGURES.md 导出默认态与 atlas 实际复位口径不一致**：FIGURES.md L48 写导出默认态"step=末格"，而 `_work/atlas_notes.md` L78 记录本轮已修正为导出默认态 step 复位到 -1、全不高亮；harness_atlas.html renderLoop 数据亦按此实现。建议把 FIGURES.md L48 的"step=末格"改为与 atlas 一致的"step 复位不高亮"。
3. **ch05_3 选型"四派"措辞与 ch00_2 形态"五类"分轴并存**：ch05_3.md L34 读表把七家看成四派（编码终端/平台服务/常驻学习/库与插件），ch00_2.md L48 形态已改五类。两处分的是不同轴（选型场景 vs 形态定位），不算矛盾；但 R04 扫描词"分四派"若只按字面排查，建议确认该处"四派"是否需要标注"按选型场景分"，避免与 Round 1 已消除的旧"四派"口径混淆。
4. **附录 A §03 Codex 行未写默认值 12**：条目格内只登记 `maxIterations`，12 这个默认值在 ch01_3 对照表与事实卡；题面 Q31 锚点要求报 Codex 12，建议确认附录 A 该格是否补 `DEFAULT_MAX_ITERATIONS=12`，与 PI 20、OC 12 同粒度。
5. **Round 1 遗留项复核状态**：STYLE_GUIDE.md L12 称谓现为"DSH / Cordis（表格首列写全，正文行文可简称 DSH）"，与 L11 顺序、L48 表行一致，旧称谓不一致项已闭环；★ 约定符号已在 STYLE_GUIDE.md L102 登记；ch00_5.md L44 Hermes 基线行已补"子代理 delegation.max_iterations 文档 50、源码不限，另算一个参数"，Round 1 建议确认项闭环。本轮未发现新的附录 A/B/C/D 之间数字冲突；长表行（ch01_3 L34、ch04_2 L38）字数仍偏长，是否压到 70 字单元格以内留待 R03 硬指标复核。

## 备考复盘（最没把握的 5 题）

1. Q40：图上七样本节点注记是逐节点细节名，与题面给的单名（如"OC drain/step"）粒度不同；把握来自 atlas renderLoop 与 FIGURES.md 对照，属"我记不准 atlas 内逐格注记是否全部一一对应"，非教程含糊。
2. Q38：PI/DA/DSH 三卡特色与代价各抽两条，其余四卡（OC/DF/Codex/Hermes）规模数字只在代价段列了对照值，未逐卡回读附录 B 原文；属"我记不准未抽查卡的措辞"。
3. Q37：Spill 术语表里 PI、DF 标"未单列"，DA 标"未实现"，DSH 标"未实现"，边界措辞贴近；判定依据是附录 A §08 原行，若评委把"未实现"与"未单列"口径收紧，可能需微调。
4. Q33：MCP 3000ms 独立超时在 ch03_2 正文与事实卡一致，但附录 A §13 超时条目未列 MCP 3000ms；归类是否应在术语表补注，教程此处未写清。
5. Q39：附录 D 2.2 章 Codex 三条字段规则与 ch02_2 答题要点逐字一致，但附录 D 未标每条规则对应 Codex 哪个摘要字段名；细节字段名回正文 fact 段核对，属"我记不准字段级归属"。

## 自评均分统计

- 作答题数：Q31–Q40 共 10 题（R01–R04 不计分，未作答）。
- 自评得分：Q31 5、Q32 5、Q33 5、Q34 5、Q35 5、Q36 5、Q37 5、Q38 5、Q39 5、Q40 4。
- 自评均分：4.9/5。
