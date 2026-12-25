# Codex CLI 工程化教程 · 面试官评审官报告（独立只读核验）

> 评审角色：资深 Agent 平台面试官 + 代码/讲义审稿人。
> 评审对象：`D:\日常办公\harness-tutorial\codex_cli_tutorial`（真实源码基线 openai/codex @ `6d81c1ff938eb52a6984cbe0e7f5de7938a2c6c2`，只读位于 `D:\日常办公\harness-tutorial\_refs\codex`）。
> 评审口径：实跑全部验收命令；穿透核对讲义 realRefs/real 锚点与真实源码行区间、快照字段与 demo 输出；挑机制硬伤、代码边界与求职价值。**本次评审未修改任何代码、章节、测试、讲义；唯一写入产物为本报告。**
> 对照材料：同目录 `candidate_report.md`（候选者视角，M1–M7 / C1–C7 / O1–O5）。本报告对其中关键条目做了独立复核，不重复展开其全部细节。

---

## 一、结论

**有条件通过。** 五条验收命令全部实跑通过、32/32 快照可复现、113/113 断言通过，主干机制（协议 Op/EventMsg、Loop 时序、工具路由、审批四档、沙箱三档、压缩阈值、fork、MCP 边界、app-server 通知桥）在已抽章节表述与 mini 源码一致；但存在 **6 条 P1**（含 2 处讲义-源码口径冲突、1 处真实源码锚点错位、模块计数与产物声明不一致、校验脚本盲区），须在对外交付/求职使用前修正。

- P0 = **0**
- P1 = **6**（另附 2 条「教学落差未标注」并入 P1 清单说明）
- P2 = 见第四节简表

---

## 二、P0（事实错误 / 跑不通 / 造假 / 安全逻辑硬伤）

**P0 = 0。**

核验依据：五条验收命令全部实跑 exit 0（见第五节）；32 个 demo 均为离线确定性实现，快照逐字节 `[match]`；未发现编造的案例、路径、符号或运行结果；mini 内核未发现可直接导致错误放行/崩溃的逻辑硬伤（已抽章节）。

> 说明：下列 P1-1（execpolicy 兜底方向）与 P1-2（Stop 钩子终态）虽属讲义与源码口径冲突，但均未破坏可运行链路，故不定 P0；其中 P1-1 安全默认方向相反，建议按近 P0 优先级修复。

---

## 三、P1（明显影响质量或面试可信度）

### P1-1　execpolicy 未命中兜底口径自相矛盾：ch16/源码为 prompt，快照 29 与 ch29 写「默认 allow」（安全默认方向相反）

- **位置：**
  - `outputs/expected/29_security_review.json` → `residualRisks[2]`：「execpolicy 未命中规则默认 allow，因此不能只靠它：未知命令要配合审批与网络代理」。
  - `word/chapters/ch29.json` terms「execpolicy 决策」：「未命中规则在教学版走默认策略」（含糊并列）。
  - 对照：`word/chapters/ch16.json` points 第 1 条、explain 第 30 段、quiz 2；`mini_codex/execpolicy.ts:165`；快照 `16_execpolicy.json` unknown（`kubectl apply -f deploy.yaml` = prompt）。
- **证据（独立复核）：**
  - `execpolicy.ts:165`：`if (!best) return { tokens, decision: 'prompt' };` —— 未命中兜底为 **prompt（升级审批询问）**，不是 allow。
  - `ch16.json:11`：「规则未命中时兜底为 prompt（询问人工），而不是直接放行」；`ch16.json:30`：「decision 为 prompt。这是一个保守默认：策略表没覆盖的命令先交审批层询问，而不是默认放行」。
  - 快照 29 残余风险第三条却写「默认 allow」，与同教程 ch16、源码、快照 16 直接冲突。
  - 真实 codex 语义：未命中并非裸放行，而是进入审批/权限档案二次裁决；「默认 allow」会把未审查命令交给模型自由执行，安全含义相反。
- **为什么是 P1：** 审批/策略兜底取向是 Agent 安全方向高频追问；候选人照快照 29 答「默认 allow」即与源码及 ch16 相悖，面试当场被核对会露馅。
- **建议修法：** 统一为「未命中兜底 prompt（升级审批）」；改快照 29 `residualRisks[2]` 文字与 ch29 points/explain 对应措辞；在 ch16 quiz 2 与 ch29 残余风险处互引，避免两处各说一套。（对应 candidate_report M1。）

### P1-2　Stop 钩子拦截的终态口径与 loop.ts 源码冲突：讲义把两类钩子都写成「改写终态 aborted」

- **位置：** `word/chapters/ch03.json` points 第 4 条（「aborted 被中断或钩子拦截」）、quiz 1 答案（「UserPromptSubmit/Stop 钩子拦截也会改写终态」）。
- **证据（独立复核）：**
  - `mini_codex/loop.ts:152–160`：UserPromptSubmit blocked → 落 errorItem、`finishTurn(..., 'aborted', ...)`、发 `turn_aborted`、返回 aborted。**这一类确实改终态。**
  - `mini_codex/loop.ts:285–290`：Stop blocked 仅 `events.emit(thread.id, 'error', { message: 'stop hook blocked completion: ...' })`，**status 变量不变**；`:293` `finishTurn(thread.id, turn.id, status, error)` 沿用原 status（completed），`:295` 仍发 `turn_completed`。**Stop 拦截在教学版不改写终态。**
  - 讲义把两类钩子打包成「拦截也会改写终态」，与源码 285–293 行不符。
- **为什么是 P1：** 终态分类（completed / aborted / failed）是 Loop 面试高频点；讲义结论与可定位源码直接冲突，候选人按讲义回答「Stop blocked → aborted」会被挑错。
- **建议修法：** ch03 明确区分两条钩子：UserPromptSubmit 拦截 → aborted；Stop 拦截 → 仅记 error 事件、终态不改写（教学版不强制收口）；同步修正 quiz 答案与 points 措辞。若希望 Stop blocked 真的翻终态，应改 loop.ts 并补快照断言（本次不改动代码，仅标出不一致）。（对应 candidate_report M2。）

### P1-3　ch30 真实源码锚点错位：Op 与 run_turn 行号指向 import 语句而非定义

- **位置：** `word/chapters/ch30.json`
  - `realRefs[0]`：`codex-rs/protocol/src/protocol.rs` 13–19，说明「Op 类型联合……EventMsg 是反向广播」。
  - `real` 字段：「`protocol.rs:13`（Op 提交操作类型……）、`session/turn.rs:19`（run_turn 轮次执行入口）」。
- **证据（逐行核验，只读基线 `_refs/codex`）：**
  - `protocol.rs:13` = `use std::str::FromStr;`；`:19` = 空行；**Op 枚举实际位于 `protocol.rs:703`**（EventMsg 在 `:1545`，ch31 锚点正确）。13–19 行区间全是 `use` import，不含 Op 定义。
  - `core/src/session/turn.rs:19` = `use crate::connectors;`；**`run_turn` 实际位于 `turn.rs:297`**（`pub(crate) async fn run_turn(`）。
  - 即 realRefs 区间与 real 行号均张冠李戴；Word 构建按该区间摘录时会取到 import 行。
- **为什么是 P1：** 求职导向教程要求「代码名称、路径、行号可定位」；锚点指向 import 语句属于事实性引用错误，面试官顺着行号核对即失真。
- **建议修法：** realRefs 改到 `protocol.rs:703`（Op）与 `:1545`（EventMsg）；real 字段 turn.rs 行号改 `:297`；复核同章其余 real 锚点（`regular.rs:29` on_admitted、`manager.rs:53` get_platform_sandbox 已核验无误）。

### P1-4　mini_codex 模块计数三处不一致：实际 33 个非 index 模块，快照/OUTLINE/多章正文写 27，README 写 33

- **位置：**
  - 实际：`mini_codex/*.ts` 共 34 个文件，含 `index.ts`，**非 index 模块 33 个**（本次 `Get-ChildItem` 实测）。
  - `README.md:37`：「33 个 TypeScript 模块 + index.ts」（✓ 与实际一致）。
  - `OUTLINE.md` §2.1 标题：「共 27 个文件 + index.ts」；`outputs/expected/30_compare_harness.json` `moduleCount: 27`；`ch30.json`（codexFacts `moduleCount=27`）、`ch31.json`（「27 个 TypeScript 模块」）、`prelude_01.json`、`prelude_04.json` 正文均写 27。
- **证据（独立复核）：** 仓库根目录无第二套 mini 内核；27 应为早期模块数残留，后续模块增加后未回填到快照与章节。
- **为什么是 P1：** 章节自述的工程事实（模块数、案例数、断言数）必须与快照/源码一致；数量口径矛盾在对照矩阵章节（ch30）和求职速记（ch31）最显眼。
- **建议修法：** 统一为 33（非 index 模块）；修正快照 30 `moduleCount`、OUTLINE §2.1 标题、ch30/ch31/prelude_01/prelude_04 正文；`moduleCount` 应由 demo 现场扫描目录得出而非硬编码（见 P2-2 相关）。

### P1-5　声明的源码包 `Codex_CLI教程_源码.zip` 缺失，且无测试/一致性校验该产物

- **位置：** `README.md:10`（产物表「源码包 `Codex_CLI教程_源码.zip`」）、`README.md:48`（目录树末行 `└── Codex_CLI教程_源码.zip`）；`OUTLINE.md` §1 目录树同名声明。
- **证据（独立复核）：** 仓库根目录实测 `Test-Path ...\Codex_CLI教程_源码.zip` = **False**；`outputs/review` 同级仅有 demos/mini_codex/outputs/scripts/tests/word 等目录与 docx。`tests/` 中 doc-consistency 类测试未校验该 zip 是否存在、内容是否齐全。
- **为什么是 P1：** 交付规格书把 zip 列为产物，实际未交付；离线私有化场景下求职者拿到的材料包可能缺源码与快照，可信度受损。
- **建议修法：** 补打包脚本（`scripts/pack_zip.mjs` 或等价命令）并产出 zip；或在 README/OUTLINE 移除该声明；在一致性测试中增加产物存在性与清单校验。

### P1-6　校验脚本只查「文件存在 + 行号不越界 + 片段长度」，不校验行内符号/内容，锚点错位可漏检（P1-3 即由此漏出）

- **位置：** `scripts/check_chapters.mjs`（realRefs/real 锚点校验）；`tests/` 章节一致性测试。
- **证据（独立复核）：** 脚本对 realRefs 仅校验目标文件存在、行号区间不越界、摘录片段 ≤45 行；未校验「real 字段所述符号（Op / run_turn / ToolRegistry 等）是否真出现在该行区间」。P1-3 中 protocol.rs:13/19、turn.rs:19 的错位锚点因此通过校验。
- **为什么是 P1：** 单一事实来源（OUTLINE）与锚点校验是本教程「可定位、可复核」承诺的防线；当前防线不识别内容错位，后续新增章节仍会漏同类问题。
- **建议修法：** 在校验脚本中增加断言：real 锚点区间内出现 real 字段标注的符号名（或对 Rust/TS 定义关键字做正则匹配）；realRefs 说明中的核心符号与行区间做一致性检查。

### P1 附：两条「教学简化落差未在章节收口」（独立复核成立，建议与上述一并补）

- **P1-7　on-failure 档位：mini 直接 auto，「失败后再升级审批」回路未实现且未标注为简化。**
  - 证据：`approval.ts:59–60` `case 'on-failure': return 'auto';`；`:38` 注释「先执行，失败再问，重试升级由调用方处理」，但 loop/guardedRouter 中无失败后回调审批的升级链。`ch20.json` points/terms 按真实语义表述，快照 20 modeTable on-failure=auto，quiz 未标注该落差。
  - 修法：ch20 写明教学版 on-failure 等价 auto，「先执行、失败越权再升级询问」是真实 codex 语义、mini 未实现该重试升级链。（对应 candidate_report M5。）
- **P1-8　app-server 审批回传通道：能力声明 `approvals:true` + `approval/requested` 通知存在，但方法面无 inbound 审批 resolve/decision 方法。**
  - 证据：`app_server.ts:181–295` switch 方法面仅 `initialize / thread/start / thread/list / thread/resume / thread/fork / turn/start / turn/interrupt / thread/compact`；无 `approval/resolve` 或 decision 方法；审批决定在 demo 20 经内部 `manager.submit(approval_decision)` 结算。`ch26.json` 未交代远程前端回传路径在教学版未暴露。
  - 修法：ch26 补一条方法面缺口说明：mini 审批决定走内部 ThreadManager 结算，未注册对应 JSON-RPC 方法；真实 v2 协议有对应 ExecApproval/PatchApproval 请求。（对应 candidate_report M6。）

---

## 四、P2（可选改进，简表）

| # | 位置 | 问题 | 建议 |
|---|------|------|------|
| P2-1 | `package.json:10` | `snapshot` 脚本用 `--write`，而 `run_all.mjs` 只识别 `--update`/`--check`（`:59/:60/:80`）；`--write` 为未识别标志，脚本静默走 else 不重写快照 | 改为 `--update` |
| P2-2 | `demos/demo_30_compare_harness.mjs` | `moduleCount` 硬编码 27（与 P1-4 同源），应现场扫描 mini_codex 目录计数 | 计数由目录扫描得出 |
| P2-3 | `ch14.json` real | `parser.rs:37（五个标记常量）`：apply-patch `parser.rs:37–45` 实际为 **9 个** const（BEGIN/END/ADD/DELETE/UPDATE/MOVE_TO/EOF/CHANGE_CONTEXT/EMPTY_CHANGE_CONTEXT） | 修正「五个」为实际数量 |
| P2-4 | `ch10.json` terms | `openai_models.rs:410` 标注 95%；实测 95 位于 `:411`（`protocol/src/openai_models.rs:411`），off-by-one | 行号改 411 |
| P2-5 | ch13 / 工具路由 | Loop 主链路为顺序 `for await`，`executeBatch` 是独立并发入口且未接入 Loop；「一批次内一个调用挂起审批，其余调用是否排队/先跑」的推进语义正文未讲成明确结论 | ch13/ch20 补时序结论对照表（对应 M3） |
| P2-6 | ch11 / 压缩 | 折叠边界上 tool_call 与 tool_result 被拆散时，mini 不做配对校验，可能出现孤立 function_call_output；pending 结果投影规则与压缩触发时序前提未讨论 | 补「投影配对边界」小节（对应 M4） |
| P2-7 | ch25 多代理 | 消息板只内存追加不投递线程输入、`wait` 不阻塞；mini 中 spawn 内 await submit 完成即 done，不存在可消费后续消息的 running 子代理；工具描述易被误解为消息会被子代理消费 | 明确三条简化语义（对应 C3） |
| P2-8 | ch14 / ch22 | apply_patch、MCP 工具处理器均未接 `requestApproval`（`tool_router.ts:110–118` 仅 checkWrite；`mcp.ts` 处理器直接 callTool），章节未汇总成「mini 省略的审批面」清单 | 列统一清单（对应 M7/C2） |
| P2-9 | 校验深度 | 二次压缩 `mergeSummaries` 对 progress/decisions 并集去重、无时效淘汰；ch11 仅 quiz 口头提及，合并函数时效行为未讲 | 补一句并集合并保留早期决策的行为（对应 C7） |
| P2-10 | candidate_report O1–O5 | 错误文案前缀速查表、摘要 token 占预算、v2 方法清单差距表、Hooks 外部进程超时策略、Rollout 持久化简化对照表等锦上添花项 | 按 O1–O5 择要并入附录 |

---

## 五、验收命令实测输出摘要（教程根目录实跑，PowerShell 7 / Node v22.23.2 / Python 3.13.16）

| # | 命令 | 实测结果 | 退出码 |
|---|------|---------|--------|
| 1 | `node demos/run_all.mjs --list` | 列出 32 个案例（prelude 2 + demo_01..30），末行「共 32 个案例」 | 0 |
| 2 | `node demos/run_all.mjs --check` | 32/32 `[match]`，末行「快照一致：32/32」 | 0 |
| 3 | `node --test tests/*.test.mjs` | TAP：`# tests 113 / # pass 113 / # fail 0`，12 个测试文件 | 0 |
| 4 | `node scripts/check_chapters.mjs` | 35/35 `[ok]`，末行「全部通过：35/35（目录 0）」 | 0 |
| 5 | `python word/build_word.py` | 生成 docx，输出「章节: 35 / 案例: 32 / 测试文件: 12 / 断言: 113」 | 0 |

> 备注：命令 5 会重新生成 `Codex_CLI_工程化教程_基于真实codex与mini_codex源码.docx`（构建产物，非源码修改）。快照确定性：`--check` 逐字节比对，32 份全部复现，未读真实时钟/随机数/真实网络。

---

## 六、抽样核查记录（穿透核对：讲义锚点 ↔ 真实源码行区间 / 快照字段 ↔ demo 输出）

### 6.1 已穿透核对的章节与证据

| 章节 | 主题 | 核对的真实源码锚点（`_refs/codex`） | 核对的快照字段 | 结果 |
|------|------|-----------------------------------|---------------|------|
| ch03 | Agent Loop | `core/tasks/regular.rs:44` run、`:116` while、`:133` async fn sample；`mod.rs:666` try_finish_turn | 快照 03：usage 163/10/173、modelRequests=2、iterations=2、toolCalls=1、secondRequestInputTypes、maxIterations note=max_iterations_exceeded:3、crash errorEventCount=1 | 锚点与字段一致；终态口径问题见 P1-2 |
| ch05 | Recorder / fork | `recorder.rs:117/:234` | 快照 fork：parentThreadId | 一致 |
| ch10 | 上下文窗口 / 压缩阈值 | `auto_compact_window.rs:33`；`openai_models.rs:621/:627`；`context_window.rs:115/:143/:167`；阈值 128000/6400/115200 | — | 阈值表述一致；行号 off-by-one 见 P2-4 |
| ch11 | Compaction | `compact.rs:71/:91/:267/:436/:765`；`async_compaction.rs:61` | 快照 11 摘要/替换/二次合并 | 主链路一致；配对完整性缺口见 P2-6 |
| ch13 | 工具路由 / 并行 | `tools/router.rs:106` ToolRouter、`:303` build_tool_call、`:419` dispatch；`parallel.rs:138/220/325/347/439`；`orchestrator.rs:45/57/113` | 快照 13：trace 顺序 call_002 order0 / call_003 order1 / call_001 order2；longOutput length=89、head 20 个 x、truncated | 锚点一致；Loop 顺序语义缺口见 P2-5 |
| ch14 | apply_patch | `apply-patch/parser.rs:4` 文法注释、`:37–45` 常量；`lib.rs:76` ApplyPatchError、`:136` ApplyPatchFileChange；`handlers/apply_patch.rs:124/:137` | 快照 14：三 op 与 A/M/D 摘要 | 锚点一致；常量数量措辞见 P2-3 |
| ch16 | execpolicy | `execpolicy-rules/decision.rs:9`、`rule.rs:55/:77`；`exec_policy.rs:423`；mini `execpolicy.ts:165` 未命中兜底 prompt | 快照 16：unknown=prompt、compound forbidden | 源码/快照一致；与快照 29 冲突见 P1-1 |
| ch17 | 沙箱三档 | `sandboxing/manager.rs:53` get_platform_sandbox、`:91` SandboxCommand；`seatbelt.rs:64/:417/:433`；`bwrap.rs:31/:98`；`linux.rs:154/:347`；`windows.rs:39/:51` | 快照 17：三档策略与 writeMatrix | 一致 |
| ch20 | 审批流 | `protocol.rs:1167` AskForApproval、`:4743` ReviewDecision；`approvals.rs:549/:573/:587/:815`；`environment.rs:179`；mini `approval.ts:44–66` | 快照 20：12 行 modeTable 与三场景 | 主链路一致；on-failure 落差见 P1-7 |
| ch22 | MCP | `rmcp_client.rs:876` initialize、`:967/:1100/:1193/:1382`；`mcp_tool_call.rs:174`；`handlers/mcp.rs:57` 前缀；`mcp.rs:561/:579` | 快照 22：requests 序列、fake-docs、`mcp__docs__*` | 握手时序/编号 settle 一致；审批门禁省略见 P2-8 |
| ch24 | Skills | `skills/parser.rs:44/:200`；`loading.rs:24/:34`；`injection.rs:15`；`selection.rs:44/:121`；`mentions.rs:87/:113/:250`；`discoverable.rs:11` | 快照 24：listed/omitted/mentioned | 一致 |
| ch26 | app-server | `message_processor.rs:136/:161/:179/:275`；`thread_processor.rs:1820/:6095`；`turn_processor.rs:829`；`v2/thread.rs:66/:213`；`v2/turn.rs:187`；mini `app_server.ts` 方法面 | 快照 26：capabilities/notifications | 通知桥回放一致；审批回传缺口见 P1-8 |
| ch29 | 安全复盘 | `execpolicy/parser.rs:55`；`manager.rs:53`；`hooks/dispatcher.rs:174`；`network-policy-types/lib.rs:38`；`protocol.rs:1167`；mini `runtime.ts:98/:189/:194/:202` | 快照 29：五步回放、hookStats 3/0、secretLeakedToTranscript=false、scenarioB/D/C | 回放证据字段一致；兜底口径冲突见 P1-1 |
| ch30 | 五家对照 | `regular.rs:29` on_admitted、`manager.rs:53`；**Op/run_turn 锚点错位见 P1-3** | 快照 30：codexFacts moduleCount=27（计数问题 P1-4） | 2 处锚点错位、计数不一致 |
| ch31 | 求职表达 | `protocol.rs:703` Op、`:1545` EventMsg；`turn.rs:297` run_turn；mini `thread_manager.ts:57/:40`、`protocol.ts:13/:45/:86`、`tools.ts:25/:40`、`approval_types.ts:19` | 既有快照证据 | 锚点一致 |
| prelude_01 | 前置 | `Cargo.toml:1` | — | 一致 |

### 6.2 未逐行抽查的章节

ch02、ch04、ch06、ch07、ch08、ch09、ch12、ch15、ch18、ch19、ch21、ch23、ch25、ch27、ch28，以及 prelude_02/03/04；上述章节未做 realRefs 穿透，仅经 `check_chapters.mjs` 结构校验与候选者报告旁证。本报告结论不覆盖这些章节的逐行准确性。

### 6.3 机制准确性结论（面试官视角）

- **方向正确的概念：** Op（提交请求）vs EventMsg（反向广播）方向未混淆；审批四档（untrusted / on-failure / on-request / never，mini 另含沙箱旁路规则）语义；沙箱三档（read-only / workspace-write / danger-full-access）；压缩阈值链路；fork 语义（parentThreadId）；app-server 请求/通知二分与历史回放；MCP stdio 握手编号 settle 与子进程退出/超时失败路径。
- **未发现「只给结论不给失败路径/取舍」的严重章节：** 已抽章节普遍覆盖未知工具、坏参数、模型崩溃、迭代上限、审批拒绝、网络拒绝、沙箱拒绝等失败路径；设计取舍（协作式中断、前缀匹配、最严归并、确定性内核）均有交代。
- **主要机制缺口**集中在教学简化落差未收口（见 P1-7/P1-8、P2-5/P2-6/P2-7/P2-8），不属概念性错误。

---

## 七、求职价值：候选人只读本教程，面试官会追问但材料答不上来的点（5 条以内）

1. **一轮多工具调用的推进语义：** Loop 是顺序 await 还是并发？审批挂起 Promise 期间，同轮其余调用是排队还是先跑？批次内一个被拒，其余调用如何推进？（材料仅在快照 13 lesson 一句带过，正文未给时序结论；对应 M3 / P2-5。）
2. **审批档位的真实闭环：** on-failure 第一次执行失败后，审批弹窗由谁触发、在哪个节点升级？apply_patch / MCP 调用过不过审批门禁？审批决定如何经 JSON-RPC 回传内核？（教学版三处简化：on-failure 直接 auto、patch/MCP 无审批门禁、app-server 无 inbound resolve 方法；对应 M5/M6/M7 / P1-7/P1-8/P2-8。）
3. **压缩历史的配对完整性：** 折叠边界把 tool_call 折进摘要、tool_result 留在尾部时，模型输入如何保证配对？压缩瞬间 pending 工具结果怎么投影？（mini 不做配对校验，材料未讨论；对应 M4 / P2-6。）
4. **钩子终态语义差异：** UserPromptSubmit 与 Stop 钩子拦截后，turn 终态分别是什么？Stop blocked 会不会翻成 aborted？（讲义与源码口径冲突，见 P1-2。）
5. **安全兜底默认值取向：** execpolicy 未命中规则是 allow、prompt 还是 forbidden？这个默认在真实 codex 走哪一层二次裁决？（材料内部口径相反，见 P1-1。）

---

## 八、关键证据清单（已独立复核，≥10 条）

1. `node demos/run_all.mjs --check` → 快照一致 32/32，exit 0。
2. `node --test tests/*.test.mjs` → tests 113 / pass 113 / fail 0，12 个测试文件。
3. `node scripts/check_chapters.mjs` → 35/35 通过；`python word/build_word.py` → 章节 35 / 案例 32 / 测试文件 12 / 断言 113，exit 0。
4. `execpolicy.ts:165` 未命中返回 `decision: 'prompt'`；`ch16.json:11/:30` 与快照 16 unknown=prompt，与快照 29 residualRisks[2]「默认 allow」冲突（P1-1）。
5. `loop.ts:152–160` UserPromptSubmit blocked → aborted；`loop.ts:285–293` Stop blocked 仅 emit error、status 不变，finishTurn 沿用原 status（P1-2）。
6. `protocol.rs:13` = `use std::str::FromStr;`、`:19` 空行；Op 实际 `:703`；`turn.rs:19` = `use crate::connectors;`，run_turn 实际 `:297`（P1-3）。
7. `mini_codex/*.ts` 实测 34 个文件（含 index.ts），非 index 模块 33；README:37 写 33，快照 30/OUTLINE/ch30/ch31/prelude_01/04 写 27（P1-4）。
8. `Test-Path ...\Codex_CLI教程_源码.zip` = False；README:10/:48 与 OUTLINE §1 均声明该产物（P1-5）。
9. `approval.ts:59–60` on-failure → `auto`；注释称重试升级由调用方处理，但 loop/guardedRouter 无升级回路（P1-7）。
10. `app_server.ts:181–295` 方法面无 approval resolve/decision；仅 initialize/thread/*/turn/*/compact（P1-8）。
11. `tool_router.ts:110–118` apply_patch 处理器仅 checkWrite、无 `requestApproval`（P2-8）。
12. `package.json:10` snapshot 脚本 `--write`，`run_all.mjs:59/:60` 仅识别 `--update`/`--check`（P2-1）。
13. 快照 03/13/14/17/20/22/24/26/29 的 usage、trace 顺序、三 op、writeMatrix、modeTable、requests 序列、listed/omitted/mentioned、hookStats、五步回放字段均与 demo 输出一致（见 6.1 表）。
14. 真实基线 commit 已 `git rev-parse HEAD` 核对为 `6d81c1ff938eb52a6984cbe0e7f5de7938a2c6c2`。

---

## 第二轮复审（修订后）

> 复审口径：针对第一轮 P1/P2 清单逐条回归核验，实跑全部验收命令与 zip 完整性；只读真实源码 `_refs/codex` 复核新锚点语义。本轮未修改任何教程代码/章节/讲义/快照，唯一写入产物仍为本报告。

### 复审结论

**通过。** 第一轮全部 6 条主 P1 与 2 条教学落差 P1 均已真正闭合，未发现新的口径冲突、跑不通或回归；115/115 断言通过，32/32 快照可复现，zip 162 条目 CRC 校验通过。剩余 **P0 = 0、P1 = 0、P2 = 4**（均为非阻断的锚点细节/加固项）。

### 验收命令实测（修订后实跑，Windows / PowerShell 7 / Node v22.23.2 / Python 3.13.16）

| # | 命令 | 实测结果 | 退出码 |
|---|------|---------|--------|
| 1 | `node demos/run_all.mjs --list` | 32 个案例（prelude 2 + demo_01..30），末行「共 32 个案例」 | 0 |
| 2 | `node demos/run_all.mjs --check` | 32/32 `[match]`，末行「快照一致：32/32」 | 0 |
| 3 | `node --test tests/*.test.mjs` | `# tests 113`→修订后 **115**；`# pass 115 / # fail 0 / cancelled 0 / skipped 0 / todo 0`，12 个测试文件 | 0 |
| 4 | `node scripts/check_chapters.mjs` | 35/35 `[ok]`，末行「全部通过：35/35（目录 0）」 | 0 |
| 5 | `python word/build_word.py` | 章节 35 / 案例 32 / 测试文件 12 / 断言 115；docx 标题统计 H1=14、H2=35、表 36 | 0 |
| 6 | `python scripts/pack_zip.py` | 162 个文件，460.9 KB；`testzip()` 返回 None（CRC 全通过）；sha256 `f0c1c6f8e575af98dc3b9086c46b1807e4ac6de1e8f5a291d6057d7d3b773f9a`；包内无 `.docx`/`.zip`/`_refs/` 条目 | 0 |

### 一、第一轮 P1 闭合核验（逐条复核成立）

| 编号 | 问题 | 复核证据（独立复核） | 结论 |
|------|------|---------------------|------|
| P1-1 | execpolicy 未命中兜底口径矛盾 | 快照 29 `residualRisks[2]` 改为「兜底 prompt（升级审批），而不是 allow」；`scenarioC.execPolicyForCurl="prompt"`；`ch29.json` terms/explain 与 `ch16.json`、`execpolicy.ts:165`（`decision: 'prompt'`）、快照 16 `unknown=prompt` 一致；全章节扫描无「默认 allow / 兜底为 allow」残留；demo_29 源码 `:162/:193` 同口径 | ✅ 闭合 |
| P1-2 | Stop 钩子终态与源码冲突 | `ch03.json` points 第 4 条 / quiz 1 区分：UserPromptSubmit blocked→aborted（`loop.ts:152–160`），Stop blocked 仅 emit error、不改 status（`loop.ts:285–293`，`finishTurn` 沿用原 status）；源码未变 | ✅ 闭合 |
| P1-3 | ch30 锚点错位 | `protocol.rs:703` = `pub enum Op {`（变体 Interrupt:706 / InterruptAgent:709 / InterruptIfNoPendingInput:715，与说明一致）；`turn.rs:297` = `pub(crate) async fn run_turn(`；旧 :13/:19/:19 import 行引用已清除（窗口结束行见 P2-R2） | ✅ 闭合 |
| P1-4 | 模块计数 27/33 不一致 | 实测 `mini_codex/*.ts` 非 index 模块 **33**；快照 30 `moduleCount=33`；`demo_30` 用 `readdirSync` 现场扫描；README/OUTLINE/ch30/ch31/prelude_01/prelude_04 全部 33；`doc-consistency.test.mjs` 断言磁盘=快照=README=各章节且不残留 27 | ✅ 闭合 |
| P1-5 | 源码包 zip 缺失 | `scripts/pack_zip.py`（stdlib zipfile）生成 162 条目；CRC 全通过；排除 `_refs/`、docx、zip、诊断脚本；新测试校验 10 个关键条目存在、`_refs/` 不在包内、CRC 与条目数 >100 | ✅ 闭合 |
| P1-6 | 校验脚本盲区 | `check_chapters.mjs` 新增：realRefs 片段不得为纯 import/属性行（`use`/`pub use`/`mod x;`/`extern crate`/`#[]`/括号分号行）；real 锚点不得落在 use/pub use/mod/extern crate 行；Rust `//!`/`///` 文档片段允许 | ✅ 闭合 |
| P1-7 | on-failure 简化落差未标注 | `ch20.json` 第 10 条分清教学/真实语义：`approval.ts:59–60` on-failure→auto，「失败再升级」回路 mini 未实现；源码未变 | ✅ 闭合 |
| P1-8 | app-server 审批回传通道缺失未交代 | `ch26.json` 第 18/28 条说明：能力声明 `approvals:true` 与 `approval/requested` 通知存在，但方法面无 inbound 审批 resolve/decision 方法；`app_server.ts` 方法面仍仅 initialize/thread/start/list/resume/fork、turn/start/interrupt、thread/compact | ✅ 闭合 |

### 二、其余 P2 与教学落差条目闭合核验

| 条目 | 复核证据 | 结论 |
|------|---------|------|
| package.json snapshot `--update`（P2-1） | `package.json:10` = `node demos/run_all.mjs --update`；`run_all.mjs` 识别 `--update/--check` | ✅ |
| moduleCount 现场扫描（P2-2） | `demo_30:18–19` readdirSync 过滤非 index `.ts`，快照 30 =33 | ✅ |
| ch14 常量数量（P2-3） | `parser.rs:37–45` 实测 9 个 const；ch14 real/explain 改为「九个标记常量」 | ✅ |
| ch10 行号 off-by-one（P2-4） | `openai_models.rs:411` = 95；ch10 terms 改 :411 | ✅ |
| Loop 顺序 await / executeBatch 未接入（P2-5） | `ch13.json` 第 9/11 条：loop 主链路顺序执行，`executeBatch` 独立导出、当前未接入 loop | ✅ |
| 压缩配对边界（P2-6） | `ch11.json` 第 11/19 条：不做 tool_call/tool_result 配对校验，可能留下孤立 function_call_output；pending 挂起规则与真实成对保留为教学简化 | ✅ |
| 消息板/wait 简化（P2-7） | `ch25.json` 第 12/19/30 条：sendMessage 仅内存追加不投递线程输入、wait 不阻塞、已结束代理拒收 | ✅ |
| apply_patch / MCP 无审批门禁（P2-8） | `ch14.json` 第 12/18 条、`ch22.json` 第 19 条：处理器仅 checkWrite / 直接 callTool，未接 requestApproval，标注为省略项 | ✅ |
| mergeSummaries 时效（P2-9） | `ch11.json` 第 12/36 条：进度/决策并集去重、不按时间淘汰旧项，下一步取最新 | ✅ |
| ch17 checkRead 宽松边界 | `ch17.json` 第 11 条：checkRead 放行 /etc、/usr、/bin、/lib、/tmp、/proc；与 `sandbox.ts:70` systemRoots 一致 | ✅ |
| ch19 配置不热更新 | `ch19.json` 第 5 条：配置在 createMiniCodex 加载后固定，会话内不热更新，改配置需重建 runtime | ✅ |
| 新锚点复核（ch18/ch21） | `network_approval.rs:77` = `struct NetworkApprovalProxy {`；`command_runner.rs:346` = `match timeout(`；`hook_runtime.rs:218` = `pub(crate) async fn run_pre_tool_use_hooks(`；另抽核 `lib.rs:38/41/89`、`domain_matcher.rs:35/36/37/60`、`dispatcher.rs:174/206/228`、`command_runner.rs:237/243/297/302`、`pre_tool_use.rs:25`、`protocol/hooks.rs:156` 均语义匹配 | ✅ |
| docx 结构 | H1=14、H2=35、表 36，与声明一致 | ✅ |

### 三、剩余问题（P0 / P1 / P2）

#### P0 = 0；P1 = 0。

#### P2（非阻断，建议择要修）

- **P2-R1　ch21 explain 残留旧锚点 `hook_runtime.rs:1`（应为 :218）**
  - 位置：`word/chapters/ch21.json` explain 第 2 段「hook_runtime.rs:1 把 hook 运行时接入 Session 与 Turn 生命周期」。
  - 证据：`core/src/hook_runtime.rs:1` = `mod executor;`（模块声明行），并非运行时入口；真实入口 `pub(crate) async fn run_pre_tool_use_hooks(` 在 `:218`。同章 real 字段已正确写 :218，仅 explain 正文未同步。
  - 为什么是 P2：real 字段锚点正确、realRefs 表未引用该文件，属正文一处行号滞后，不影响机制结论。
  - 建议修法：explain 中 `hook_runtime.rs:1` 改为 `hook_runtime.rs:218`；可顺带把该锚点补入 realRefs 表。

- **P2-R2　ch30 Op realRefs 窗口结束行 718 未闭合枚举**
  - 位置：`word/chapters/ch30.json` realRefs `protocol.rs` 703–718。
  - 证据：`pub enum Op {` 起于 :703；:718 是 `InterruptIfNoPendingInput` 变体的 `},`，枚举实际结束于 **:931**（下一 `pub enum ThreadMemoryMode` 在 :935）。起始锚点 :703 正确，结束行偏前。
  - 为什么是 P2：片段只覆盖前三个中断变体，未截断到定义处；说明文字用「等」兜底，不构成概念错误。
  - 建议修法：窗口结束行改为 931，或在说明中标注「窗口为示意片段」。

- **P2-R3　校验脚本仍不核对「说明符号是否落在行区间内」（可继续加固）**
  - 位置：`scripts/check_chapters.mjs` realRefs 校验。
  - 证据：现行校验排除纯 import/属性行与空片段，但不验证说明文字命名的函数/结构是否真出现在该行区间（理论上可能把一段无关代码行标为另一函数）。
  - 为什么是 P2：本轮未发现此类误标；属防御性加固项。
  - 建议修法：对 Rust/TS 定义关键字（`fn`/`struct`/`enum`/`impl`/`export class|function|const`）与 real 说明中的符号名做区间内出现性断言。

- **P2-R4　ch21 explain `command_runner.rs:30` 为 import 行，可与 :346 用法对齐**
  - 位置：`word/chapters/ch21.json` explain「command_runner.rs:30 引入 tokio::time::timeout」。
  - 证据：`:30` = `use tokio::time::timeout;`（导入行），`match timeout(` 实际用法在 :346；real 字段已引 :346。
  - 为什么是 P2：import 行描述「引入」语义成立，非错误；仅行号指向与用法行不一致。
  - 建议修法：如需精确，把 explain 用法描述锚点对齐 :346。

### 四、本轮已复核通过项清单（≥10 条）

1. `run_all --check` 32/32 快照一致；`node --test` 115/115 通过，0 失败/0 跳过。
2. `check_chapters` 35/35；`build_word.py` 章节 35 / 案例 32 / 测试 12 / 断言 115，exit 0。
3. zip 162 条目、CRC 全通过、sha256 `f0c1c6f8…773f9a`，无 docx/zip/_refs 入包；新测试校验条目与 CRC。
4. execpolicy 兜底统一为 prompt：快照 29 / scenarioC / ch29 / ch16 / `execpolicy.ts:165` / 快照 16 一致，无「默认 allow」残留。
5. Stop 钩子：ch03 区分 UserPromptSubmit→aborted 与 Stop 不改终态，与 `loop.ts:152–160`、`:285–293` 一致。
6. Op 锚点 `protocol.rs:703`、run_turn `turn.rs:297` 与真实源码一致；三变体名称匹配。
7. 模块计数 33：磁盘实测 33、快照 30=33、demo 现场扫描、README/OUTLINE/章节一致；测试强制无 27 残留。
8. 新锚点 `network_approval.rs:77`、`command_runner.rs:346`、`hook_runtime.rs:218` 语义准确；ch18/ch21 其余抽核锚点全部命中。
9. on-failure=auto 教学落差、app-server 无 inbound 审批方法，均已在 ch20/ch26 明确标注，与 mini 源码一致。
10. ch13 顺序/executeBatch 未接入、ch11 配对边界、ch25 消息板/wait、ch14/ch22 审批门禁省略、ch17 checkRead 宽松、ch19 配置不热更新、ch11 mergeSummaries 时效，均已落入对应章节且与源码一致。
11. 快照 30 codexFacts：moduleCount=33、4 内置工具、policySamples curl=prompt、压缩窗口 128000/6400/115200，无新口径冲突。
12. docx H1=14、H2=35、表 36；`package.json` snapshot=`--update`。
