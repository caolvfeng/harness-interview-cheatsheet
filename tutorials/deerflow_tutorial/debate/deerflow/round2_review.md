# DeerFlow 工程化教程 · Round 2 复核意见（面试官/审稿人）

> 复核人：资深 Agent 平台面试官兼教材审稿人（P0/P1 清零负责人）
> 复核日期：2026-12-25（本机 Windows + PowerShell 7.6.4 + Python 3.13.16）
> 复核对象：`debate/deerflow/round1_answers.md` 当前版本（含 D 节 Round 2 补证记录）与磁盘工程修复状态。
> 复核方式：实际读文件、跑只读命令、对照 `_refs/deer-flow/backend` 真实源码逐条核验候选者新引用的文件:行号；未采信摘要。本轮未修改工程代码、正文、快照、测试与答辩文件。

## 本轮实测基线（命令输出留痕）

| 命令 | 实测结果 |
|---|---|
| `python -m unittest discover -s tests -p "test_*.py"` | `Ran 123 tests ... OK`（0 失败 / 0 错误 / 0 跳过） |
| `python demos\run_all.py --check` | `32/32 demos passed` |
| `python scripts\check_includes.py` | `[OK] 8 个内容文件，222 个 include 全部可解析` |
| `python scripts\acceptance.py` | `demos=32, snapshots=32, test_files=13, methods=123, assertions=452, failures=[]`；`zip_exists=false`（最终 zip 尚未打包，待组织者执行 `build_zip.py` 后核对） |
| AST 统计 `tests/test_*.py` | 452 条 `assert*()`（与 acceptance.py `assertions=452` 一致） |

---

## 1. Round 2 候选者补证复核

### 1.1 450 → 452 口径清零 —— **已关闭**

- 证据：`round1_answers.md` 全文检索 `450`，命中仅 3 类：① L275 对旧稿替换过程的说明文字（正文数字为 452）；② `round1_questions.md`（Round 1 出题历史记录，冻结不改）；③ `round1_review.md`（Round 1 复核历史记录）。答辩正文不再出现把断言总数写成 450 的表述。
- 工程侧口径复核：`README.md` L133=452、`docs/outline.md` L75=452、`07_appendix.md` L37/L44/L252=452；acceptance.py `assertions=452`；AST 实测 452。答辩 D.1 记录与实测一致。

### 1.2 Q12 子代理预算/验收契约补证 —— **通过，证据可回溯**

候选者更正的核心结论：真实层**不存在** `budget_exhausted` 状态枚举；预算触顶按"有无可用部分产出"拆成 `completed`（带 `stop_reason`）或 `failed`（带 `stop_reason`），默认停因 `turn_capped`。本轮在 `_refs/deer-flow/backend` 逐条核验成立：

| 候选者引用锚点 | 源码核验结果 |
|---|---|
| `subagents/status_contract.py` L69–L88 状态枚举 | L69 `SubagentStatusValue = Literal[`，L70–L75 `completed/failed/cancelled/timed_out/polling_timed_out`，L83–L89 元组；枚举内确无 `budget_exhausted` ✓ |
| `status_contract.py` L93 停因枚举 | L93 `SubagentStopReasonValue = Literal["token_capped","turn_capped","loop_capped","model_length_capped","model_stream_interrupted"]` ✓ |
| `status_contract.py` L118 仅 completed 结果承载 | L118 `_RESULT_BEARING_STATUSES = frozenset({"completed"})` ✓；L79–82 注释明确"有产出封顶=completed，无产出=failed，原因走 additive `subagent_stop_reason`" ✓ |
| `subagents/executor.py` L2289–L2298 递归触顶路由 | L2289 `except GraphRecursionError:`，注释 L2293–2298 路由到 additive `stop_reason` 通道、有产出 completed / 无产出 failed ✓ |
| `executor.py` L2310 默认停因 | L2310 `stop_reason = self._consume_guard_stop_reason() or "turn_capped"` ✓ |
| `executor.py` L2339–L2346 有产出 → COMPLETED | L2339 `if usable_partial is not None:`，L2340–L2346 `try_set_terminal(SubagentStatus.COMPLETED, result=usable_partial, stop_reason=...)` ✓ |
| `executor.py` L2347–L2353 无产出 → FAILED | L2347 `else:`，L2348–L2353 `try_set_terminal(SubagentStatus.FAILED, error=..., stop_reason=...)` ✓ |
| 全仓 `budget_exhausted` 仅命中 e2b 沙箱 | 实测 grep 9 处，全部在 `community/e2b_sandbox/e2b_sandbox_provider.py`（L301/L1770/L1841/L1933/L1966/L1973）及其测试；子代理状态通道无此字面量 ✓ |
| `acceptance_checks.py` L291–L295 `AcceptanceLeaf` | L291 `class AcceptanceLeaf(TypedDict)`，L292–L296 字段 `criterion/family/checked:bool/holds:bool/detail`，L295 注释"checked AND 条件成立；unchecked 恒 False" ✓ |
| `acceptance_checks.py` L299–L304 `AcceptanceVerdict` | L299 `class AcceptanceVerdict`，L302 `leaves`、L303 `unchecked`、L304 `all_hold` ✓ |
| `acceptance_checks.py` L56–57 词表分层 | L56–57 "leaf booleans are `checked`/`holds` — never `satisfied`/`verified`/`passed`" ✓ |
| `acceptance_checks.py` L53–54 / L2360 不可判定降级 | L53–54 `checked=False`, rendered `UNVERIFIED`；L2360 `family="undecidable", checked=False, holds=False, detail="not deterministically checkable"` ✓ |
| `acceptance_checks.py` L2369–L2370 汇总 | L2370 `all_hold=all(leaf["checked"] and leaf["holds"] for leaf in leaves)` ✓ |
| `acceptance_checks.py` L2187 / L2212–2214 测试摘要归类 | L2187 `def summarize_test_output(...) -> Literal["passed","failed","unverified"]`；L2212–L2214 `if passing and not zero-shape: return "passed"; return "unverified"` ✓ |
| `acceptance_checks.py` L2426 回读校验 | L2426 `def validate_acceptance_verdict(value: object) -> AcceptanceVerdict | None:` ✓；L2478 `UNVERIFIED` 标记、L2498 unverified 计数在位 ✓ |

- 教程正文一致性复核：`04_p4.md` L251/L259/L283/L321、`07_appendix.md` L209 已正确表述"有产出封顶=completed+stop_reason，无产出=failed+stop_reason"，验收词表 `checked/holds` 与强正面词分离；mini 的 `budget_exhausted` 在 `04_p4.md` L171/L203/L310–312 与附录 L209 明确标注为 mini 状态，未与真实层混称。

### 1.3 Q13 事件存储/SSE 桥接补证 —— **通过，证据可回溯**

候选者更正的核心结论：真实层桥接只认 `Last-Event-ID` 游标；`after_seq` 是事件存储层 REST 消息分页游标，两层不做 `max()` 合并（原"取两者较大值"为 mini 口径）。本轮核验成立：

| 候选者引用锚点 | 源码核验结果 |
|---|---|
| `runtime/events/store/base.py` L83 ABC / L88 seq 承诺 | L83 `class RunEventStore(abc.ABC)`；L88 "seq is strictly increasing within the same thread" ✓ |
| `store/base.py` L95–97 隔离副本 | L95–97 可变输入与返回记录（含嵌套 content/metadata）与存储态隔离 ✓ |
| `store/base.py` L101–116 `put` / L118–124 `put_batch` | L101 `async def put(`，L118 `async def put_batch(`（注释：RunJournal flush buffer 使用）✓ |
| `store/base.py` L127–139 `put_if_absent` | L127 `async def put_if_absent(`，L139 `-> tuple[dict, bool]` ✓ |
| `store/base.py` L170/L177/L181、L263/L270–271 排他游标 | L170 `after_seq`、L177 `seq > after_seq`、L181 窗口 `after_seq < seq < before_seq`；L263/L270–271 `list_events` 同口径 ✓（`after_seq` 确属存储层分页） |
| `runtime/stream_bridge/base.py` L21–34 `StreamEvent` | L21 `class StreamEvent`，L32 `id: str`、L33 `event: str`、L34 `data: Any`，docstring L25–26 注明 `id` 支撑 `Last-Event-ID` 重连 ✓ |
| `base.py` L37–50 `StreamGap` | L38 `class StreamGap`，L48–L50 `requested/earliest_available/latest_available_event_id` ✓ |
| `base.py` L86–89 心跳校验 | L86 `def _validate_heartbeat_interval(`，L87 先判布尔/类型/有限性/上下界，L88 非法即 `ValueError` ✓ |
| `stream_bridge/memory.py` L97–126 偏移解析 | L97 `def _resolve_start_offset(self, stream, last_event_id)`；L101–104 空游标/已驱逐尾 id 回起点；L115–116 低于水位线判 Gap；L117–119 算术定位并校验 id；L121–126 未命中回最早保留事件 ✓ |
| `stream_bridge/redis.py` L813–828 / L850–861 | L813 `async def _resolve_start_stream_id(self, key, last_event_id)`；L850 `async def subscribe(`，L854 `last_event_id: str | None = None`，L861 解析起始流 id ✓（Redis 桥接同样只接收 last_event_id） |
| `app/gateway/services.py` L3848 / L3877 | L3848 `last_event_id = request.headers.get("Last-Event-ID")`；L3877 `bridge.subscribe(record.run_id, last_event_id=last_event_id)` ✓（桥接层入参仅 last_event_id） |
| `routers/runs.py` L104/L109/L121–122/L124 | L104 `after_seq: int | None = Query(...)`；L109 `after_seq: messages with seq > after_seq`；L121–122/L124 传入消息分页裁剪 ✓（`after_seq` 属 REST 消息分页路由） |
| `pagination.py` L6–12 | L6 `def trim_run_message_page(rows, *, limit, after_seq)` ✓ |
| `runtime/journal.py` L326/L333/L339 | L326 `class RunJournal(BaseCallbackHandler)`；L333 `deerflow_loop_bound = True`；L339 `run_inline = True` ✓ |
| `journal.py` L349/L351/L372/L381 | L349 `flush_threshold: int = 20`；L351 `progress_flush_interval: float = 5.0`；L372 `self._flush_threshold`；L381 `self._buffer: list[dict] = []` ✓ |
| `journal.py` L1272–1278 / L1280–1301 | L1276 追加缓冲、L1277 阈值检查、L1280 `def _flush_sync`、L1297 `copy()`、L1298 `clear()`、L1301 失败批次回灌 ✓ |
| `journal.py` L1823 / L1903–1914 | L1823 `async def flush()`；L1836 `_flush_locked`；L1903 `while self._buffer`、L1906 按阈值分批、L1909/L1914 失败回灌 ✓ |

- 两层分层在教程对比表中已正确区分：`00_intro.md` L260 真实列 `Last-Event-ID`+缓冲边界 / mini 列 `after_seq`·`last_event_id` 取大值；`05_p5.md` L159 同口径。

### 1.4 补证质量与未核验项

- 候选者本轮引用的真实源码行号经抽查（覆盖上述 30+ 锚点）全部对得上，未发现补造的类名、字段、函数名或行号；D.4 登记表把仍未逐行读的细节（Q3 checkpoint_mode、Q5 授权范围、Q6 占位字段名、Q9 沙箱行号、Q11 池淘汰/ABA、Q12 config/capacity/turn_budget 阈值函数体、Q13 各后端淘汰策略）显式列为未核验，未编造。
- 新发现 1 处答辩侧陈旧标注（非工程缺陷）：D.4 仍把"P1-01 `runtime/goal.py` L121–L134 构造器函数名"列为未复核；Round 1 复核已实测 `goal.py` L121 `def build_goal_state(`，该标注可在下次答辩修订时移除。

---

## 2. P2-R2-01 / 02 / 03 逐条状态

### P2-R2-01 README/打包对 INDEX.json 的口径 —— **代码已关闭，待最终打包核对**

- README 证据：`README.md` L43 "32 份 JSON 快照 + INDEX.json（由 update_snapshots.py 本地生成，不随 zip 交付）" ✓。
- 打包脚本证据：`scripts/build_zip.py` L19 `EXCLUDE_FILES = {"snapshots/INDEX.json"}`；L22–L27 `should_skip` 增加 `path.as_posix() in EXCLUDE_FILES` 判断 ✓。
- 排除逻辑干跑验证（未生成 zip）：`should_skip(snapshots/INDEX.json)=True`；普通快照 `demo_01_...json=False`；`__pycache__/*.pyc=True` ✓。
- 遗留事项：当前 `zip_exists=false`，组织者最终执行 `build_zip.py` 后需核对 zip 内无 `snapshots/INDEX.json`、无 `__pycache__`/`.pyc`；代码路径已具备排除能力，本轮不判定为未关闭。

### P2-R2-02 答辩断言口径 450 → 452 —— **已关闭**

- 见 1.1：答辩正文 0 处陈旧 450；工程文档与 acceptance.py 均 452；AST 实测 452。

### P2-R2-03 Q12/Q13 真实源码补证 —— **已关闭**

- 见 1.2、1.3：两条更正结论（真实层无 `budget_exhausted` 枚举、按产出拆 completed/failed；桥接仅认 Last-Event-ID、after_seq 属存储层 REST 分页）均在 `_refs` 源码定位到文件:行号，教程正文与之一致。

---

## 3. 新发现问题与交付判定

### 3.1 新发现分级

本轮未发现 P0（事实错误 / 命令不可运行 / 核心要求缺失 / 明显代码 bug），未发现新的 P1（契约不一致 / 深度不足 / 关键边界未讲 / 测试缺口）。残留均为 P2：

| 编号 | 级别 | 文件:行号 | 证据 | 影响 | 修复要求 |
|---|---|---|---|---|---|
| P2-R2-04 | P2（表述收紧，非阻塞） | `word/content/06_p6.md` L607；`word/content/07_appendix.md` L218；`word/content/05_p5.md` L153；`word/content/00_intro.md` L253 | 两处问答把 `after_seq` 与桥接续传游标并列（L607 "桥接层支持 Last-Event-ID / after_seq 游标重放"；附录 L218 "带 Last-Event-ID（或显式 after_seq），桥只回放该 seq 之后"）。真实源码 `services.py` L3877 / `redis.py` L854 桥接 subscribe 仅接收 `last_event_id`；`after_seq` 仅出现在存储层消息分页（`runs.py` L104、`store/base.py` L170/L263）。权威对比表（`00_intro.md` L260、`05_p5.md` L159）已正确分层，故仅问答/小结措辞需收紧 | 面试追问"桥接认哪个游标"时，正文措辞可能让读者误以为真实桥接也接收 after_seq；不影响 demo、测试与快照 | 将这两处改为：桥接层续传认 `Last-Event-ID`；`after_seq` 为存储层 REST 消息分页游标；mini 的 `after_seq`/`last_event_id` 取大值仅属教学内核。`05_p5.md` L153、`00_intro.md` L253 的"与真实实现差异"段补一句两层游标不合并 |
| P2-R2-05 | P2（答辩侧陈旧标注，非工程缺陷） | `debate/deerflow/round1_answers.md` D.4 L296 | 仍把 `runtime/goal.py` L121–L134 构造器函数名列为未复核；Round 1 已实测 L121 `def build_goal_state(` | 答辩记录留档瑕疵，不影响教程工程 | 下次答辩修订时移除该条未核验标注，或改为已核 `build_goal_state` |
| P2-R2-06 | P2（打包后核对，流程性） | `scripts/build_zip.py`；交付 zip | 代码已排除 INDEX/`__pycache__`，但 zip 尚未生成 | 最终包内若混入 INDEX.json 或缓存文件，属交付物口径问题 | 组织者打包后解压核对：无 `snapshots/INDEX.json`、无 `__pycache__`/`.pyc`；若有再修排除规则 |

### 3.2 P0/P1 清零判定

- **P0 = 0、P1 = 0。** 本轮复测 123 tests OK、32/32 demos、222 includes 可解析、acceptance `failures=[]`；候选者补证与真实源码一致，未发现 mini/真实层新的混称；DeepAgents 0.7.37 事实维持 Round 1 复核结论。
- 阻塞性 P2：无。P2-R2-04 为措辞收紧建议，P2-R2-05 为答辩留档，P2-R2-06 为打包后流程核对，均不阻断最终交付。

### 3.3 是否批准最终交付

**批准最终交付（附 3 项非阻塞收尾）：**

1. 按 P2-R2-04 收紧两处 after_seq/桥接游标表述（建议在交付前完成，属一句话级别修订）；
2. 组织者执行 `build_zip.py`，按 P2-R2-06 解压核对 zip 无 INDEX.json、无 `__pycache__`；
3. 答辩留档按 P2-R2-05 移除陈旧未核验标注（不影响工程交付）。

---

## 4. Round 2 综合判定

1. **工程状态：通过。** 基线全绿，快照/测试/include/docx 口径一致；真实源码引用经本轮 30+ 锚点复核可回溯。
2. **候选者答辩：通过。** Q12/Q13 两处 Round 1 保留项已补真实源码证据，更正结论（预算触顶拆 completed/failed、桥接仅认 Last-Event-ID）与 `_refs` 源码一致；证据纪律维持，未核验项在 D.4 透明登记。
3. **问题清零：P0=0、P1=0，无阻塞性 P2。** 残留 3 条 P2：措辞收紧（P2-R2-04）、答辩留档（P2-R2-05）、打包后核对（P2-R2-06）。
4. **结论：Round 2 通过，准予最终交付。** 无需再开第三轮技术复核；P2-R2-04 措辞修订与 P2-R2-06 打包核对可在交付流程中闭环。
