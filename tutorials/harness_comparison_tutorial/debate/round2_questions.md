# Round 2 复验题目（面试官出题）

## 一、评审抬头

- 评审角色：面试官（argue 评审第二轮，定向复验 + 新抽查）
- 被评对象：`source/` 27 章 + 4 附录 + `00_front.md`，与 Round 1 同一教程基线；复活改点以 Round 1 `round1_verdict.md` 第三节 V-1 至 V-10 为准
- 题目数：定向复验 6 题（Q31–Q36），新抽查 4 题（Q37–Q40），共 10 题；另附复查项 R01–R04（不计分）
- 总分：10 题 × 5 分 = 50 分；复查项不折算面试分
- 评分口径（每题 5 分制）：
  - 5 分：复验点口径与当前正文、附录、事实卡一致，关键数字/参数名/归属齐全；追问答到"是什么"与"代价或边界"两层；教学口径与真实口径分清。
  - 3 分：方向正确，但漏关键数字、参数名或边界；或把两写口径只答出一侧；或归属与相邻样本混淆。
  - 1 分：主问沾边但归属错误，或把教学未实现说成真实能力，或答案依赖教程未写的外部知识。
  - 0 分：答非所问、编造事实、前后矛盾，或拒绝作答。
- 作答约束：候选者只能引用教程正文、附录与事实底稿；教程没写清的记 P1，不怪候选者。Round 2 重点核对 Round 1 改点是否闭环、有无回潮，以及改点是否引入新的不一致。

## 二、复验题目 Q31–Q36

### Q31　附录 A §03 最大轮次七样本口径（复验）｜对应：appendix_a §03、ch01_3

**主问**：附录 A §03"最大轮次"条目现在分别给了哪七家什么口径？请逐家说出轮次护栏的名字、默认值或定位。

**追问 1（是什么）**：PI、OpenCode、Codex CLI 三家的默认轮次数值与超限返回标记分别是什么？DeepAgents 在这一条里是怎么表述的，6 次数字挂在哪一层？

**追问 2（边界/反例）**：为什么附录 A 这条里不能把 DeepAgents 的 6 次说成框架轮次上限？DeerFlow 的 `max_turns` 为什么要换算成 `recursion_limit`，不能直接透传？

**评分锚点**：5 分七家口径齐全，PI 20、OC 12、Codex 12 数值与超限标记答对，DA 归属说清是 demo_14 中间件预算提醒、框架侧仅 `recursion_limit=9999`；3 分漏一到两家默认值或把 6 次挂成框架上限；0–1 分编造护栏数值。
**关键清单（核对用，不对候选者公开）**：PI `maxTurns` 缺省 20，超限 `reason=max_turns`；DA 框架侧不控模型调用次数，仅 `recursion_limit=9999`，6 次是 demo_14 `AuditMiddleware` `wrap_model_call` 预算提醒；DSH `maxIterations=6`；OC `maxSteps` 默认 12，超限 `finish=step_limit`；DF `max_turns` 经 `turn_budget` 换算 `recursion_limit`；Codex `DEFAULT_MAX_ITERATIONS=12`；Hermes 主循环 `agent.max_turns` 与子代理 `delegation.max_iterations` 两个预算；事实依据 pi.md L74、oc.md L76、da.md L238/L81–84、df.md L73/L74。

### Q32　附录 A §04 Hermes 游标口径（复验）｜对应：appendix_a §04、ch01_4

**主问**：附录 A §04"游标"条目现在对 Hermes 的表述是什么？断线补发依据的是哪一类字段？

**追问 1（是什么）**：OpenCode、Codex CLI、DeerFlow、Hermes 四家的游标或重放依据分别叫什么？

**追问 2（边界/反例）**：为什么 Hermes 游标不能写成"时间戳"？事件流只追加、序号单调对补发意味着什么？

**评分锚点**：5 分答出 Hermes 按 seq 序号升序回放，四家游标名对应不错位；3 分漏两家或仍用时间戳表述；0–1 分把事件流与会话记录混成同一数组。
**关键清单**：OC `HubEvent` seq 全局单调只追加、`since(after, sessionID)`；Codex `EventLog` seq 单增、`since(afterSeq, threadId)`；Hermes SQLite 存表与 FTS5 虚表、按 seq ASC 回放；DF `RunEventStore` 同线程 seq 严格递增，落后缓冲外返回 StreamGap；DSH 教学版无游标重放；事实依据 hermes.md L102/L114。

### Q33　附录 A §13 Codex 超时与截断归类（复验，含残余项）｜对应：appendix_a §13、ch03_2、ch02_3

**主问**：附录 A §13"超时"条目现在对 Codex 的表述是什么？1000ms 这个数归属哪一条超时？500 字符又是什么口径？

**追问 1（是什么）**：Codex shell 教学超时、真实超时、退出码各是多少？Code Mode 的 `budgetTokens`、`maxResultChars`、`timeoutMs` 三个参数各管什么？

**追问 2（边界/反例）**：为什么说"Code Mode 1000ms"是旧的错位标签？把返回值字符预算写进超时条目会造成什么误读？MCP 教学超时 3000ms 与 shell 1000ms 是不是同一超时？

**评分锚点**：5 分分清三个独立口径（shell 超时、Code Mode 超时、Code Mode 返回值截断），Code Mode `timeoutMs=1000` 与 `maxResultChars=500` 不混；3 分只答对 shell 1000ms，把 500 字符当成超时；0–1 分沿用旧标签"Code Mode 1000ms"。
**关键清单**：shell 教学 1000ms、真实 10000ms、退出码 124；Code Mode `budgetTokens=1000`、`maxResultChars=500`、`timeoutMs=1000`；MCP 教学 `timeoutMs=3000` 是独立超时；事实依据 codex.md L158、L194、L298、L331。

### Q34　ch02_2 DSH retained 未接线标注（复验）｜对应：ch02_2、appendix_c

**主问**：ch02_2 对照表 DSH 行与读表段现在怎么表述 retained 字段？它有没有被回灌进上下文？

**追问 1（是什么）**：DSH 压缩的字符预算、保留条数是多少？compact 返回的 retained 与 summary 两个字段，教学内核分别怎么处理？

**追问 2（边界/反例）**：读者为什么不能把"retained 留最后两条"读成压缩后自动把这两条带回上下文？这一标注缺口若不写明，会在面试里造成什么误判？

**评分锚点**：5 分明确 retained 为教学演示字段、未接线回灌，AgentLoop 只消费 summary，500 字符/2 条数值答对；3 分只复述保留条数、未点明未接线；0–1 分声称 retained 已进模型历史。
**关键清单**：DSH 字符预算 500、留最后 2 条；附录 C L38：compact 返回 retained，AgentLoop 只消费 summary，retained 未接线，按教学演示字段处理；事实依据 dsh.md L142/L267。

### Q35　ch04_2 Hermes 子代理与主循环两个轮次参数（复验）｜对应：ch04_2、appendix_c、ch01_3

**主问**：ch04_2 Hermes 子代理行现在点出的是哪个参数？它和主循环的轮次参数为什么要分开写？

**追问 1（是什么）**：`agent.max_turns` 与 `delegation.max_iterations` 各自的文档口径、源码口径、mini 取值分别是多少？

**追问 2（边界/反例）**：两个参数合并引用会出什么问题？附录 C ② 冲突表现在分几行登记 Hermes 这两个预算？

**评分锚点**：5 分参数名与三档口径（文档/源码/mini）配对正确，明确是两个参数；3 分只答 500 或只答 50；0–1 分把 50 与 500 当成同一参数的矛盾说法。
**关键清单**：`agent.max_turns` 文档 500、源码未配置不限、mini 500；`delegation.max_iterations` 文档 50、源码未配置/0/-1/unlimited 不限、mini 50；附录 C L63 主循环行、L64 子代理新增行；事实依据 hermes.md L87/L315、L255。

### Q36　ch01_3 DeerFlow 三数 12/8/4 区分（复验）｜对应：ch01_3、appendix_c

**主问**：ch01_3 DeerFlow 表行现在怎么区分 12、8、4 这三个数？各自是什么性质的上限？

**追问 1（是什么）**：`recursion_limit=12`、policies `max_turns=8`、子代理默认 `max_turns=4` 分别作用在哪一层？业务轮次要经过什么换算才能落到图步数？

**追问 2（边界/反例）**：把 `max_turns` 直接透传成 `recursion_limit` 会发生什么？中间件 hook 各编一个节点对超步计算有什么影响？

**评分锚点**：5 分清出 12 是图步数上限、8 是代理级回合护栏、4 是子代理默认回合护栏，turn_budget 换算关系答对；3 分三值齐全但层级混淆；0–1 分把 12 当业务轮次护栏。
**关键清单**：`AppConfig.recursion_limit=12`、policies `max_turns=8`、子代理默认 4；`max_turns` 须经 `turn_budget.py` 按装配链节点数换算 `recursion_limit`；附录 C L51 换算裁定；事实依据 df.md L73/L74。

## 三、新抽查题目 Q37–Q40

### Q37　附录 A 术语表七样本叫法一致性（新抽查）｜对应：appendix_a §02、§05、§08

**主问**：从"回退链（Fallback Chain）""检查点（Checkpoint）""分支（Fork）""落盘溢出（Spill）"四个术语里任选三对，说出七样本在该术语上的叫法或状态。

**追问 1（是什么）**：以回退链为例，哪几家在教程里是"未涉及"，哪几家有解析或匹配机制，Hermes 回退链处于什么位置？

**追问 2（边界/反例）**：术语表里"未涉及""教学未实现""未单列"三种状态有什么区别？看到某样本某术语为空，能不能直接判定真实项目缺这块能力？

**评分锚点**：5 分三对术语叫法对应不错位，能区分未涉及与教学未实现；3 分两对正确、一对混淆；0–1 分把不同样本的机制张冠李戴。
**关键清单**：回退链——PI/DA/DSH 未涉及，OC 三级回退，DF 工厂按名解析，Codex 注册表匹配，Hermes FallbackChain；检查点——PI 无持久化，DA interrupt_on 恢复，DSH 事件日志可重建，OC InputJournal，DF full/delta 双模式，Codex rollout，Hermes 即时落库；Fork——PI 未涉及，DA fork 继承父历史 beta，DSH `Session.fork`，OC/Codex `parentThreadId`，Hermes 新会话隔离，DF 未单列；Spill——OC ToolOutputStore spill 日志，DA `_blob_offload`，其余多为未单列。

### Q38　附录 B 速查卡定位、特色、代价与规模数字（新抽查）｜对应：appendix_b

**主问**：抽 PI、DeepAgents、DSH / Cordis 三张速查卡，各说出定位一句、三大特色中的两条、三大代价中的两条，以及教学工程规模数字。

**追问 1（是什么）**：三张卡的 demo 或案例数、测试或断言数、快照数分别是多少？这些规模数字描述的是哪一层工程，能不能换算成真实仓库代码行数？

**追问 2（边界/反例）**：速查卡里"三大代价"列的教学省略项（如 PI 无持久化会话、DA 默认不挂规划中间件、DSH 闸门未接线），哪些是教学内核边界，哪些是框架真实取舍？

**评分锚点**：5 分三张卡特色/代价/规模数字各对两条以上，规模口径明确只描述 mini 教学工程；3 分两张卡正确；0–1 分把教学规模当真实项目规模。
**关键清单**：PI 14 demo、101 用例、15 测试文件、191 快照行、v2 22 文件 3136 行；DA 16 demo 加 1 capstone、63 pytest、5 测试文件、17 快照、13 模块；DSH 16 demo 加 1 Capstone、49 项 node:test、17 快照；OC 31 案例、95 断言、31 快照；DF 32 demo、123 方法、452 断言、32 快照；Codex 32 案例、115 断言、32 快照；Hermes 32 案例、345 用例、23 文件、32 快照；事实依据附录 B 各卡与附录 C L9–15。

### Q39　附录 D 自测/面试速查与正文一致性（新抽查）｜对应：appendix_d、ch01_3、ch02_2、ch03_4

**主问**：附录 D 第 1.3、2.2、3.4 三章的自测题与面试题答题要点，分别与对应正文哪一章的哪段口径对应？要点里的数字和归属有没有回潮？

**追问 1（是什么）**：2.2 章面试题要点里 Codex CLI 二次压缩按字段定新旧优先级，三条字段规则是什么？1.3 章要点里 DA 为什么说不自研 Loop？

**追问 2（边界/反例）**：附录 D 速查若与正文出现数字不一致，应以哪一份为准？速查里哪些表述属于教学口径，不能外推到真实项目？

**评分锚点**：5 分三章要点与正文对应得上，Codex 字段规则三条齐全；3 分两章对应正确；0–1 分速查答案与事实卡冲突而未察觉。
**关键清单**：2.2 字段规则——目标旧值优先、文件与约束取并集、下一步取最新；1.3 DA——`create_deep_agent` 组装中间件后交 LangChain `create_agent`，LangGraph 图驱动；3.4 要点——规则拦不住自起子进程与自建连接，真实隔离须下沉 OS 沙箱/容器/远端后端；冲突以附录 C 与锁定源码为准。

### Q40　图册、正文与插图一致性（新抽查）｜对应：harness_atlas.html、FIGURES.md、ch01_3

**主问**：图 1-3"主循环状态机"在 FIGURES.md 里是交互图还是静态图？图上七样本节点旁标注的名字与 ch01_3 对照表是否一一对应？

**追问 1（是什么）**：这张图的数据来自哪个事实包？逐步播放与样本 chip 两种交互分别怎么工作？

**追问 2（边界/反例）**：Word 静态导出版缺控件信息这一边界在正文哪一章有说明？若图上把某样本的循环归属标反（如图上把 DA 画成自研循环），对照正文哪一处可以发现？

**评分锚点**：5 分交互/静态归属正确、七样本名字与对照表一致、数据包编号答对；3 分只答对图名或归属之一；0–1 分图号与章节对不上。
**关键清单**：图 1-3 为 F07 交互图，数据 pack_03，导出 1120×780；七样本名字——PI 双层 Loop、DA LangGraph 图、DSH `maxIterations=6`、OC drain/step、DF LangGraph worker、Codex turn 生命周期、Hermes `run_conversation`；27 图 = 16 交互 F01–F16 + 11 静态 S01–S11；静态导出边界见 ch00_3。

## 四、复查项 R01–R04（不计分）

### R01　图纸化与正文引用一一对应

- 检查方法：核对 `assets/` 下 PNG 数量与 `source/` 27 章正文 `![图 x-y ...](../assets/fig_x-y.png)` 引用数量一致、路径全部存在；`harness_atlas.html` 的导出尺寸表覆盖全部 27 个图号。
- 通过标准：PNG 数 = 正文引用数 = 图册定义数 = 27；无缺失路径；图号图名与 FIGURES.md 一致。

### R02　Word 讲义章节顺序

- 检查方法：核对 Word 导出顺序为 前言、第零篇（0.1–0.5）、第一篇（1.1–1.5）、第二篇（2.1–2.4）、第三篇（3.1–3.5）、第四篇（4.1–4.4）、第五篇（5.1–5.4）、附录 A–D；篇首与章标题不串号。
- 通过标准：27 章加 4 附录加前言顺序与 `docs/OUTLINE.md` 一致；无附录章节插到正文篇次之间。

### R03　字数与表格行数硬指标

- 检查方法：复跑 `python _work/check_source.py`，记录 27 章汉字数、每章表行数、bad 计数；与 Round 1 基线（79051 汉字、表行均为 7、bad=0）比对，确认改点未造成表格缺行或标题缺段。
- 通过标准：bad=0；每章表行=7；字数变动可由本轮补注解释，无异常下跌。

### R04　旧口径残留全文扫描

- 检查方法：在 `source/` 全文 grep 复核 Round 1 已消除的旧口径："未设阈值""教程未单列""单次最多 6""Code Mode 1000ms""分四派"；另扫"时间戳"确认 Hermes 游标条目未回潮。
- 通过标准：上述旧口径在正文与附录 0 命中；残留命中须逐条判定是正当用法还是回潮。

## 五、题目分布表

| 题号 | 主题 | 类型 | 对应位置 |
| --- | --- | --- | --- |
| Q31 | 附录 A §03 最大轮次七样本口径 | 复验 | appendix_a §03、ch01_3 |
| Q32 | 附录 A §04 Hermes 游标口径 | 复验 | appendix_a §04、ch01_4 |
| Q33 | 附录 A §13 Codex 超时与截断归类 | 复验（残余） | appendix_a §13、ch03_2、ch02_3 |
| Q34 | ch02_2 DSH retained 未接线标注 | 复验 | ch02_2、appendix_c |
| Q35 | ch04_2 Hermes 两个轮次参数 | 复验 | ch04_2、appendix_c、ch01_3 |
| Q36 | ch01_3 DeerFlow 三数 12/8/4 区分 | 复验 | ch01_3、appendix_c |
| Q37 | 附录 A 术语表叫法一致性 | 新抽查 | appendix_a §02、§05、§08 |
| Q38 | 附录 B 速查卡特色代价与规模数字 | 新抽查 | appendix_b |
| Q39 | 附录 D 速查与正文一致性 | 新抽查 | appendix_d、ch01_3、ch02_2、ch03_4 |
| Q40 | 图册、正文与插图一致性 | 新抽查 | harness_atlas.html、FIGURES.md、ch01_3 |
| R01 | 图纸化与引用一一对应 | 复查 | assets、source、atlas |
| R02 | Word 讲义章节顺序 | 复查 | OUTLINE、Word 导出 |
| R03 | 字数与表格行数硬指标 | 复查 | check_source.py |
| R04 | 旧口径残留全文扫描 | 复查 | source 全文 |
