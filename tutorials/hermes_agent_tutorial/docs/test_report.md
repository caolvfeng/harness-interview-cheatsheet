# mini_hermes 测试体系说明（tests/）

## 1. 运行方式

在工程根目录 `hermes_agent_tutorial/` 下：

```powershell
python -m unittest discover tests -q      # 全量跑通（本项目零第三方依赖，unittest）
python -m unittest discover tests -v     # 逐条列出
python -m unittest tests.test_loop -v    # 单个模块
```

- Python 3.13.16，仅标准库；测试夹具全部落在系统临时目录（`tempfile.mkdtemp`），不写 `demos/`、`outputs/`、`word/`、`README`。
- 路径引导见 `tests/_helpers.py`（工程根目录注入 `sys.path`，提供临时 HERMES_HOME 与脚本化 agent 构造器）。
- 当前结果：**345 个用例，OK（无 expectedFailure）**。测试过程中确认的 2 处缺陷（D-02、D-03）已在 `mini_hermes` 修复并转为普通通过用例，见第 3 节。

## 2. 测试清单（按 mini_hermes 模块映射）

| 测试文件 | 覆盖模块 | 重点 |
|---|---|---|
| `test_message.py` | `message` | 五种消息构造器、`content_text` 块兼容、token 估算、R1–R6 严格交替校验、`tool_pairs` 不可切分区间 |
| `test_registry.py` | `registry` | 注册/装饰器/摘除、`check_fn` TTL 缓存与异常降级、可用/不可用、分发错误包装与超长截断、`discover` 缺登记报错 |
| `test_provider.py` | `provider` | 脚本化模型（脚本耗尽/可调用项/错误映射）、三种 wire 双向转换、模式解析链、凭据池轮换、回退链（限流/鉴权刷新/兜底/耗尽） |
| `test_approval.py` | `approval` | 八条危险命令规则、审批策略（放行/YOLO/无人值守/审批人/默认拒绝）、pre/post hook 改写与拒绝、管线记录 |
| `test_callbacks.py` | `callbacks` | 8 类回调注册/绑定/分发、事件流回放、时间戳推进、未知类别报错 |
| `test_compaction.py` | `compaction` | 压力阈值、切点保对不拆、摘要 llm/fallback 策略、首条 user 合并不产生连续 user、刷盘回调、子会话血缘 |
| `test_config.py` | `config` | 默认值与 `with_` 不可变派生、HERMES_HOME 路径派生与目录创建、profile 隔离与列举 |
| `test_cron.py` | `cron` | `every:` 与五段 cron 调度、任务 JSON 持久化/回填、到期触发/投递/失败捕获/禁用跳过、技能注入 |
| `test_curator.py` | `curator` | tar.gz 备份与保留份数、active→stale→archived 迁移、pin/lock/immutable 跳过、合并重叠、restore、禁用开关 |
| `test_entries.py` | `entries` | 库/CLI/Gateway/Batch/ACP 五入口、JSON-RPC 未知方法/未知会话/解析错误/取消、多轮与 `/exit` |
| `test_execution.py` | `execution` | 本地/假容器后端、环境变量白名单透传、未知命令 127、输出截断、后端注册表 |
| `test_gateway.py` | `gateway` | 白名单/配对握手/群聊拒绝、会话键与线程、drop/rewrite 钩子、斜杠命令、互斥锁 busy、镜像回传、计数 |
| `test_loop.py` | `loop` | 单轮生命周期、工具回环、预算耗尽、LLM 错误捕获、持久化与恢复、memory 内联工具、压缩入口、子代理隔离、迭代预算 |
| `test_memory.py` | `memory` | add/replace/patch/remove、空值/§/重复/超限保护、memory 工具、关键词提供者、提供者单选冲突与可用性拒绝 |
| `test_persona.py` | `persona` | SOUL.md 读取、`.hermes.md` 优先于 `AGENTS.md`、PersonaBundle 合并幂等、五文件边界表 |
| `test_plugins.py` | `plugins` | 工具/hook/命令注册、记忆提供者/上下文引擎单选冲突、三种发现来源与 project 覆盖、加载容错与启用过滤 |
| `test_prompt.py` | `prompt` | 三层组装、冻结快照与中途记忆不生效、压缩重建 stable 字节一致、临时层、Anthropic 缓存断点 |
| `test_session.py` | `session` | SQLite 往返、tool_calls/reasoning 持久化、父子血缘、FTS5 命中与排除、检索工具、seq 递增 |
| `test_skills.py` | `skills` | frontmatter 解析/渲染、linter 各级问题、索引/路由/正文/references 越界、SkillManager 审批流、lock 拒绝、草稿生成 |
| `test_subagent.py` | `subagent` | 委派成功/错误捕获、顺序回填、独立历史、深度守卫、并发委派保序（原 D-02，已修复） |
| `test_trajectory.py` | `trajectory` | 脱敏规则、ShareGPT 角色/思考块/工具块、结构与连续轮次校验、批量导出有效性标记、脱敏开关（原 D-03，已修复） |
| `test_misc_edges.py` | 其余 | `ExecResult`/`CronFire` 单行、`MemoryProvider` 默认方法、凭据标签、注册表 describe、会话根链、消息块边界 |

## 3. 缺陷登记与处理（2 条已确认、已修复并转为普通用例）

> 规则：只读测试确认行为不符预期时，先写“期望行为”测试并在此登记文件、行号、复现与期望；修复落在 `mini_hermes`，修复后去掉 `@unittest.expectedFailure`，用例转为普通通过用例。

### D-02 并发委派（parallel delegate_tasks）共享单条 sqlite 连接，触发 InterfaceError

- **位置**：
  - `mini_hermes/subagent.py:48-55` `delegate_tasks` 用 `ThreadPoolExecutor` 并发跑子代理；
  - `mini_hermes/loop.py:451` `spawn_child` 把子代理的 `session_store` 直接传成父代理的 `self.session_store`。
- **现象**：多个子代理在各自线程里复用父代理的同一个 `SessionStore` 及其 `sqlite3.Connection`（`check_same_thread=False` 只放开了跨线程使用，并未保证连接并发安全）。三条并发委派的结果中出现 `InterfaceError: bad parameter or other API misuse`，另有一条 `TypeError: 'NoneType' object is not subscriptable`（失败子代理回填异常），错误直接漏进委派结果。
- **复现**（根目录下）：
  ```python
  import tempfile, pathlib
  from mini_hermes.loop import AIAgent
  from mini_hermes.config import HermesConfig
  from mini_hermes.provider import ScriptedModel
  from mini_hermes.subagent import delegate_tasks
  home = pathlib.Path(tempfile.mkdtemp()) / "h"
  model = ScriptedModel("t", [{"content": r} for r in ["父", "子一", "子二", "子三"]])
  p = AIAgent(model, home=home, config=HermesConfig(max_turns=5))
  p.run_conversation("父")
  res = delegate_tasks(p, ["任务一", "任务二", "任务三"], parallel=True)
  print([r.output for r in res])
  # 期望：['子一', '子二', '子三']；实际：混入 InterfaceError / TypeError 文本
  ```
- **期望行为**：并发子代理各自会话隔离（独立存储/连接），或 `spawn_child` 为子代理提供独立 `SessionStore`；委派结果按原顺序回填，不把连接层异常暴露为子任务输出。
- **对应测试**：`tests/test_subagent.py::TestDelegateTask.test_delegate_tasks_preserves_order_parallel`。
- **修复（已落地）**：`mini_hermes/session.py` 给 `SessionStore` 加 `threading.RLock()`（`self._lock`）与 `@_locked` 装饰器，把 `create_session / root_of / create_child_session / next_seq / append / load / count / list_sessions / lineage / search` 的每次连接访问串行化；`append` 的“读 next_seq → 插入”因此在同一把锁内完成。共享父连接不再触发 `InterfaceError`，并发子代理各自会话仍隔离（独立 session_id / 历史）。用例已去掉 `@unittest.expectedFailure`；同时该用例改为给每个子代理一份脚本化模型（回复内容由任务文本决定），这样并发下仍能确定地断言“结果按原调用顺序回填”。

### D-03 `redact_enabled=False` 不生效：脱敏在开关判定之前被无条件执行

- **位置**：`mini_hermes/trajectory.py:29-30` `_one()` 内部先调用 `redact(value)`；第 35 行 `fix` 回调才根据 `redact_enabled` 选择脱敏/原样；第 38/43/49/55 行均为 `fix(_one(...))`，`_one` 已先脱敏，`fix` 分支被绕过。
- **现象**：`to_sharegpt(..., redact_enabled=False)` 导出的文本仍被脱敏，邮箱/手机号/密钥等保留不下来。
- **复现**：
  ```python
  from mini_hermes import message as M
  from mini_hermes.trajectory import to_sharegpt
  traj = to_sharegpt([M.user("联系 alice@example.com")], redact_enabled=False)
  print(traj["conversations"][0]["value"])  # 期望保留 alice@example.com；实际为 ***@***
  ```
- **期望行为**：`redact_enabled=False` 时应走原样回调，不再经 `redact()`；即先取原始值、再按开关决定是否脱敏。
- **对应测试**：`tests/test_trajectory.py::TestToShareGPT.test_redact_disabled`。
- **修复（已落地）**：`mini_hermes/trajectory.py` 的 `_one()` 改为只做 `(value or "").strip()`，不再调用 `redact()`；是否脱敏统一由第 35 行的 `fix` 回调按 `redact_enabled` 决定（`fix(_one(x))` 现在语义正确）。用例已去掉 `@unittest.expectedFailure`。

## 4. 观察到的非阻塞问题（未写失败测试，保留为已知简化/待改进项，不影响讲义口径）

- **M-01 记忆 patch 的引号归一化不一致**：`MemoryStore._locate` 用 `_norm()` 折叠引号后定位，但 `patch()` 用原始 `old_text` 做 `entry.count()` 唯一性判断（`memory.py:136`）。条目存弯引号、补丁传直引号时，可能定位命中却在唯一性判断上误报“多次/未找到”。
- **M-02 连接未显式关闭**：`AIAgent` 持有的 `SessionStore` 连接在会话结束后没有 `close()` 路径，测试结束会出现 `ResourceWarning: unclosed database`（仅测试期资源告警；生产侧建议在会话生命周期末端关闭）。
- **M-03 摘要器分支不可达**：`default_summarizer` 中“助手带 tool_calls”分支（`compaction.py:44-46`）排在“助手有文本”分支之后，同时带文本与工具调用的助手消息只会走文本分支，工具调用名不会进入摘要。
- **M-04 交替校验中的死代码**：`message.py:121-122` `if tcs and not content_text(m): pass` 为空操作，不影响判定结果。

## 5. 已排除的误报

- **原记为 D-01（未配置后端分支缺 `stdout`）**：复核 `execution.py:130-131`，`TerminalTool.run` 未配置后端分支已显式传 `stdout=""`，构造 `ExecResult` 正常，不构成缺陷；该用例已改为普通通过用例 `test_execution.py::TestTerminalTool.test_unknown_backend`。
