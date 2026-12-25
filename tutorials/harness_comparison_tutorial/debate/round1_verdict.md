# Round 1 裁决（面试官 verdict）

## 一、裁决抬头

- 裁决角色：面试官（argue 评审第一轮终裁）
- 被评申诉：`debate/round1_rebuttal.md`（候选者逐条回应：接受 10、部分接受 2、独立申诉 0；附 21 项待改点清单）
- 被评教程基线：`source/` 27 章 + 4 附录 + `00_front.md`；复活检查全部由裁决方自行回读当前 `source/`、`docs/` 原文核对，不引用候选者转述
- 核对底稿：`_work/facts/` 七张事实卡、`docs/FIGURES.md`、`docs/STYLE_GUIDE.md`
- 裁决口径：接受申诉（原缺陷成立，申诉理由与事实卡一致）/ 维持原判（原判定不变，申诉不成立）/ 部分采纳（方向成立，定性需澄清或留有未闭环项）
- 本轮不改动 `source/`、`docs/`、`assets/`

## 二、P0/P1/P2 逐条裁定

### P0-1　附录 A §03 PI 最大轮次漏写默认值

- 裁决：接受申诉，维持"缺陷成立"判定。
- 理由：事实卡 pi.md L74 为 `config.maxTurns ?? 20`，超限返回 `reason:'max_turns'`；正文 ch01_3 表行、读表、反例三处均为"PI 缺省 20"，与事实卡一致。问题确实只在附录 A 旧条目误写"教程未单列"，候选者答卷 Q08 报出的 20 无误。
- 现状：已改 OK，见复活检查表 V-1。

### P0-2　附录 A §03 OC 最大轮次漏写默认值

- 裁决：接受申诉，维持"缺陷成立"判定。
- 理由：事实卡 oc.md L76 为 `options.maxSteps ?? 12`，超限 `finish='step_limit'`；正文 ch01_3 三处均为"maxSteps 默认 12"。漏写位置只在附录 A 旧条目，候选者答卷 Q08 报出的 12 无误。
- 现状：已改 OK，见复活检查表 V-1。

### P1-1　附录 A §03 DA"6 次模型调用"归属错配

- 裁决：接受申诉，维持"归属错配"判定。
- 理由：事实卡 da.md L238，6 次是 demo_14 `AuditMiddleware` 的 `wrap_model_call` 自定义预算提醒；框架侧无循环次数控制，仅 `recursion_limit=9999` 抬 LangGraph 图步数上限（da.md L81–84）。旧条目把中间件示例行为挂成框架轮次上限，定性成立；候选者答卷 Q07 未引用 6 次，无误。
- 现状：已改 OK，见复活检查表 V-1。

### P1-2　Hermes 50/500 参数名未区分，附录 C 冲突表漏行

- 裁决：部分采纳。
- 采纳部分：原缺口成立——ch04_2 表行原先未点参数名，附录 C ②原先只登记主循环 500 一行，确为标注链缺口。
- 澄清部分：候选者纠正"50/500 不是两处数字矛盾"成立。事实卡 hermes.md L87、L315 为主循环 `agent.max_turns`（文档 500、源码未配置不限、mini 500）；hermes.md L255 为子代理 `delegation.max_iterations`（文档 50、源码不限、mini 50），两个参数分开引用，不能合并。评审 Round 1 已按"教程没写清记 P1、不怪候选者"给 Q08 记 5 分，本裁决维持。
- 现状：已改 OK，见复活检查表 V-6、V-8。

### P1-3　ch02_2 DSH retained 未标注未接线

- 裁决：接受申诉，维持"标注缺口"判定。
- 理由：附录 C L38 登记 compact 返回 retained，但 AgentLoop 只消费 summary，retained 未接线，按教学演示字段处理；旧表行只写"留最后两条"，易被误读为已回灌上下文。候选者答卷 Q13 复述了数字而未点明未接线，属答卷精度不足，与教程标注缺口同源，不是数字错误。
- 现状：已改 OK，见复活检查表 V-4。

### P1-4　附录 A §04 Hermes 游标误写为时间戳

- 裁决：接受申诉，维持"术语错位"判定。
- 理由：事实卡 hermes.md L102、L114，会话按 seq ASC 回放，messages 表带自增主键 id 与 seq，游标依据是序号而非时间戳；候选者答卷 Q10 答"按 seq ASC 回放"无误。
- 现状：已改 OK，见复活检查表 V-2。

### P1-5　附录 A §13 Codex 超时标签错位

- 裁决：部分采纳，保留 1 条未闭环意见。
- 采纳部分：1000ms 归属 shell 教学超时（事实卡 codex.md L158、L331：教学 1000ms、真实 10000ms、退出码 124），旧标签挂到 Code Mode 名下确属错位；Code Mode 返回值截 500 字符是 `maxResultChars=500`，不是超时值。
- 保留意见：事实卡 codex.md L298 另载 Code Mode 自身参数 `budgetTokens=1000`、`maxResultChars=500`、`timeoutMs=1000`，即 Code Mode 也有自己的 1000ms 超时。现 §13 条目只写 shell 1000ms、未登 Code Mode `timeoutMs=1000`；且 500 字符属输出预算口径，放在"超时"条目内归类偏题。
- 裁定：本轮主体已改正，残余两条（补登 Code Mode `timeoutMs=1000`；500 字符描述移到 §08 输出预算或在条目内括注为返回值截断）带入 Round 2 复验。
- 现状：部分到位，见复活检查表 V-3。

### P1-6　ch01_3 DF 行 12/8/4 区分度不足

- 裁决：部分采纳，维持"不改口径、只补标注"的判定。
- 理由：事实卡 df.md L73 三值均真实（`recursion_limit=12`、policies `max_turns=8`、子代理默认 `max_turns=4`），df.md L74 载 `max_turns` 须经 `turn_budget` 按装配链节点数换算成 `recursion_limit`。数字与换算关系不需改，缺陷只在同格并列时未标明 12 是图步数上限、8 是业务轮次护栏。
- 现状：已改 OK，见复活检查表 V-7。

### P2-1　样本称谓简称不统一

- 裁决：接受申诉。
- 理由：ch05_3、ch05_4 旧写简称"DSH"，其余 25 章为"DSH / Cordis"。复核当前正文两章首列已统一；另复核 `docs/STYLE_GUIDE.md` L12 现为"DSH / Cordis（表格首列写全，正文行文可简称 DSH）"，文档侧亦无残留。
- 现状：已改 OK，见复活检查表 V-9。

### P2-2　★ 符号口径登记

- 裁决：接受申诉，维持"文档登记事项、正文不改"的判定。
- 理由：★ 为 FIGURES.md 图 0-3 约定符号，非 emoji；复核 `docs/STYLE_GUIDE.md` L102 已登记"书内约定符号不属于 emoji：★ 表示交互图"。
- 现状：文档侧已闭环。

### P2-3　ch00_2 四派/五形态数词不一致

- 裁决：接受申诉。
- 理由：章首列五类形态，旧读表写"分四派"却列五组；现读表已改"分五类"并五组对应，终端代理两家合为一类。
- 现状：已改 OK，见复活检查表 V-10。

### P2-4　术语首现补扫

- 裁决：接受申诉，仍属后续复查项。
- 理由：本轮抽查 FTS5、ACP、JSON-RPC、bm25 未见遗漏，但未穷尽全书；需全书扫一遍缩写首现处是否带中文括注。该条不阻断 Round 1，带入 Round 2 复查。

## 三、复活检查表（裁决方回读当前原文逐条验收）

| 编号 | 复查项 | 回读位置 | 结论 | 说明 |
| --- | --- | --- | --- | --- |
| V-1 | 附录 A §03 最大轮次：PI maxTurns 20 | `appendix_a.md` L27；对照 pi.md L74、ch01_3 L30/L38/L68 | 已改 OK | 条目现为"PI：maxTurns 缺省 20（超限 reason=max_turns）"，与正文三处一致 |
| V-1 | 附录 A §03：OC maxSteps 12 | `appendix_a.md` L27；对照 oc.md L76、ch01_3 L33/L38/L68 | 已改 OK | 条目现为"OC：maxSteps 默认 12（超限 finish=step_limit）" |
| V-1 | 附录 A §03：DA 6 次归属 | `appendix_a.md` L27；对照 da.md L238、L81–84 | 已改 OK | 现为"框架侧不控模型调用次数、只把 recursion_limit 抬到 9999，demo_14 自定义中间件里的 6 次只是预算提醒"，归属层级正确 |
| V-1 | 附录 A §03：DSH / DF / Codex / Hermes 两项预算 | `appendix_a.md` L27 | 已改 OK（附观察） | DSH `maxIterations=6`、DF `max_turns 换算 recursion_limit`、Codex `maxIterations` 原状保留；Hermes 已点出"主循环 agent.max_turns 与子代理 delegation.max_iterations 是两个预算"。观察：条目内未附 500/50 两写数字，参数名已区分，数字在 ch04_2、附录 C L63/L64 齐全，术语表层面可接受 |
| V-2 | 附录 A §04 Hermes 游标 | `appendix_a.md` L36；对照 hermes.md L102/L114 | 已改 OK | 现为"Hermes：按 seq 序号升序回放"，旧"时间戳"标签已清除 |
| V-3 | 附录 A §13 Codex 超时 | `appendix_a.md` L109；对照 codex.md L158、L298、L331 | 改得不到位 | shell 教学超时 1000ms 归属已纠正；残余：Code Mode `timeoutMs=1000` 未登；500 字符（`maxResultChars=500`）是返回值截断预算，混在"超时"条目内归类偏题。详见 P1-5 保留意见 |
| V-4 | ch02_2 DSH 表行 | `ch02_2.md` L34；对照附录 C L38 | 已改 OK | 表行补注"retained 留最后两条（教学演示字段，未接线回灌）" |
| V-4 | ch02_2 读表段 | `ch02_2.md` L40 | 已改 OK | 补"AgentLoop 只消费 summary、retained 没有接线回灌，不能读成压缩后自动把这两条带回上下文" |
| V-5 | ch04_2 Hermes 行 | `ch04_2.md` L38；对照 hermes.md L255 | 已改 OK | 行内补参数名 `delegation.max_iterations`（文档 50、源码不限、以源码为准），并注明与主循环 `agent.max_turns` 是两个参数；L40 读表段口径一致 |
| V-6 | appendix_c 新增 delegation 行 | `appendix_c.md` L64；对照 L63 主循环行 | 已改 OK | 新增"Hermes 子代理 delegation.max_iterations 文档写默认 50，源码未配置即不限，mini 取 50，与主循环 agent.max_turns 是两个参数"；L63 主循环 500 行保留 |
| V-7 | ch01_3 DF 三数 | `ch01_3.md` L34；对照 df.md L73/L74、附录 C L51 | 已改 OK | 格内补"recursion_limit=12 是图步数上限，与业务轮次不是一回事；max_turns=8 是代理级回合护栏，要经 turn_budget 换算成超步；子代理默认 max_turns=4" |
| V-8 | ch00_5 Hermes 基线行 | `ch00_5.md` L44；对照附录 C L63/L64 | 已改 OK | 基线行已并列主循环 500 与子代理 delegation 50 两个参数；L66 反例叙述 500 为主循环口径，未混 |
| V-9 | ch05_3 / ch05_4 首列称谓 | `ch05_3.md`、`ch05_4.md` 对照表首列；STYLE_GUIDE L12 | 已改 OK | 两章首列均为"DSH / Cordis"，与其余 25 章一致；指南侧称谓口径已统一 |
| V-10 | ch00_2"分五类" | `ch00_2.md` L48 | 已改 OK | 现为"再按形态分五类"，五组与章首五类一一对应，旧"分四派"已清除 |

## 四、专项裁定

### 4.1　P1-5 保留意见：Code Mode `timeoutMs` 与 500 字符是否两回事

- 事实回查：codex.md L298 载明 Code Mode 三参数 `budgetTokens=1000`、`maxResultChars=500`、`timeoutMs=1000`；L158 载明 shell 教学超时 1000ms、真实 10000ms、退出码 124，Code Mode 返回值另截 500 字符。
- 裁定：是两回事，但 Code Mode 确有自己的 1000ms 超时。`timeoutMs=1000` 是 Code Mode 脚本执行超时；`maxResultChars=500` 是返回值字符预算；shell 的 1000ms 又是第三个独立超时。旧条目"Code Mode 1000ms"把 shell 超时错挂到 Code Mode，该错误已纠正；现条目仍需：补登 Code Mode `timeoutMs=1000`，并把 500 字符从"超时"条目移到 §08 输出预算，或在条目内明确标注为返回值截断。此项记 P1 残余，Round 2 复验。

### 4.2　附录 A L27 单条 331 字符过长是否需压缩

- 实测：`appendix_a.md` L27（最大轮次条目）长 331 字符，为附录 A 最长条目；候选者另记次长 216、条目均值 151。
- 裁定：非事实错误，属排版优化项。该条目现承载 PI 20、OC 12、DA 归属、DSH 6、DF 换算、Codex、Hermes 两参数共七家口径，信息必要；不强制拆分，但建议下一轮在不丢口径前提下精简措辞，或将 Hermes 两参数说明挪到对照提示行。记 P2，不阻断通过。

## 五、Round 1 最终得分与结论

- 候选者答卷得分：维持 Round 1 阅卷 **149/150，均分 4.97**。Q14 接受候选者自查，维持 4 分（Codex 字段级合并优先级未展开）；Q08 维持 5 分，50/500 标注链缺口归教程 P1，不扣候选者。
- 教程侧闭环情况：P0×2 全部闭环；P1×6 中 P1-1、P1-2、P1-3、P1-4、P1-6 闭环，P1-5 留 1 条残余；P2×4 中 P2-1、P2-2、P2-3 闭环，P2-4 属后续复查项。
- 旧口径残留复核：全书 `source/` 扫描，"未设阈值""教程未单列""单次最多 6""Code Mode 1000ms""分四派"均为 0 命中；"时间戳"5 处命中均为缓存动态内容、快照归一化、审计时间戳等正当用法，与 Hermes 游标条目无关。
- 硬指标复跑：`python _work/check_source.py` 27 章 bad=0、表行均为 7，合计 79051 汉字；附录 A 4476、附录 B 3567、附录 C 2546、附录 D 11812 汉字。
- **结论：有条件通过 Round 1。** 两条 P0 已闭环，残余仅 P1-5 一条（Codex 超时/截断归类）与 P2 排版、术语复查项；进入 Round 2 定向复验，复验通过后再进终轮。
