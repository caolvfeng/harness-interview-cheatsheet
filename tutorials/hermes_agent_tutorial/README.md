# Hermes Agent 工程化教程：基于真实 hermes-agent 与 mini_hermes 源码

面向 Agent 算法工程师 / Agent 产品经理求职的机制级教程。以 `NousResearch/hermes-agent` 真实源码为基线，配套一个纯 Python、零第三方依赖、离线可复现的 `mini_hermes` 教学内核，以及 32 个可运行案例、32 份确定性快照、345 个 unittest 用例与「第零篇 4 节 + 六篇 31 章 + 附录 A–E」的 Word 讲义。

教程主线是 Hermes 的五大特色：**学习闭环**（有界记忆 + FTS5 检索 + 自写技能 + Curator + 轨迹导出）、**Gateway 常驻**（25+ 平台适配器）、**Cron 一等公民**、**模型中立 + 多执行后端**（三种 API 模式 / 7 种终端后端）、**为长驻与缓存设计**（三层 prompt 冻结、有界快照、可中断、独立预算）。

## 基线事实

- 真实仓库：`NousResearch/hermes-agent`（main），锁定 commit `9286307440b6863055f4bba3e2e643b0f7beead5`（2026-12-24 15:25:27 UTC，`fix(desktop-rig): keep scripted steps alongside cache and fan-out scenarios`）
- 本机参考副本：`D:\日常办公\harness-tutorial\_refs\hermes-agent`（`word\build_word.py` 的 `REAL_SRC` 默认值，可用环境变量 `HERMES_SRC_ROOT` 覆盖）
- 真实仓库体量（锁定 commit）：约 1.87 GB；`agent/` 586 个 `.py`、`gateway/` 484 个、`hermes_cli/` 1083 个、`cron/` 72 个、`terminal_backends/` 53 个，`tests/` 10411 个文件
- 教学内核：`mini_hermes` = 21 个模块 + `__init__.py`，约 3 900 行，**零第三方依赖**（`sqlite3` 自带 FTS5）
- 本机验证环境：Windows + PowerShell 7.6.4 + Python 3.13.16（规格写 Python 3.12+，实测在 3.13.16 上跑通；运行案例与测试只用标准库，重建 Word 只需 `python-docx`）

**五条容易讲错的事实（文档口径 vs 锁定源码口径，讲义均两写）**

1. `memory` 工具文档说只有 add / replace / remove；锁定源码 `tools/memory_tool.py:108` 的 `_STORE_ACTIONS` 还含 `patch` 与批量 `operations`（mini 实现 add / replace / patch / remove）。
2. `agent.max_turns` 文档/`agent/AGENTS.md:15` 写 “default 500”；锁定源码 `hermes_cli/config.py:1546` 的 `resolve_turn_limit(raw, default=TURN_LIMIT_UNLIMITED)` 未配置时是**不限**（mini 为教学取 500）。
3. 上下文引擎不是 `context_engine.py`，而是包 `agent/context_engine/`（`contract.py:182` 定义 `ContextEngine` ABC）。
4. 不存在独立的 `skill_commands.py`：技能命令散在 `hermes_cli/cli_commands_mixin.py`、`tools/skills_tool.py` 等。
5. 「8 类回调」是对 `run_agent.py:253-266` 里 20+ 个回调形参的**职责归并**，不是源码里只有 8 个参数。

## 目录结构

```text
hermes_agent_tutorial/
├─ mini_hermes/             # 纯 Python 离线教学内核（21 模块 + __init__.py，零第三方依赖）
│  ├─ config.py             # HermesConfig / HermesHome（profile 路径派生）/ ProfileManager
│  ├─ message.py            # 五种消息构造、token 估算、R1–R6 严格交替校验、tool_pairs
│  ├─ provider.py           # 三种 api_mode、ScriptedModel、凭据池、回退链
│  ├─ prompt.py             # 三层 PromptTiers、FrozenPrompt、VolatileLayer、CachePlan
│  ├─ compaction.py         # ContextCompressor（预检 0.50 / 轮间 0.85 / keep_last 20）
│  ├─ memory.py             # MemoryStore（2200/1375 字符）、memory 工具、MemoryProvider、MemoryManager
│  ├─ session.py            # SQLite 会话库 + FTS5 检索 + 压缩血缘（RLock 串行化连接）
│  ├─ skills.py             # SKILL.md 解析、linter、SkillRegistry、SkillManager（写入审批）
│  ├─ curator.py            # 备份 / pin / lock / stale→archived / 合并
│  ├─ trajectory.py         # ShareGPT 轨迹导出、脱敏、校验
│  ├─ registry.py           # ToolRegistry：注册、schema、check_fn TTL、错误包装
│  ├─ execution.py          # 7 种后端登记、LocalBackend、FakeContainerBackend、TerminalTool
│  ├─ approval.py           # 8 条危险规则、ApprovalPolicy、HookBus、ToolPipeline
│  ├─ plugins.py            # PluginManager 三来源发现、PluginContext、单选冲突
│  ├─ subagent.py           # delegate_task / delegate_tasks（隔离历史、独立预算、顺序回填）
│  ├─ gateway.py            # MessageEvent、PlatformAdapter、GatewayRunner、配对、斜杠命令
│  ├─ cron.py               # CronStore、next_run、CronScheduler、技能注入
│  ├─ persona.py            # SOUL.md、上下文文件边界、PersonaBundle
│  ├─ callbacks.py          # CallbackBus 8 类回调与时间线
│  ├─ loop.py               # AIAgent：九步生命周期、可中断调用、并发回填、压缩、子代理
│  └─ entries.py            # 五种入口：库 / CLI / Gateway / Batch / ACP(JSON-RPC)
├─ demos/                   # 32 个案例：prelude_*.py ×2 + demo_01..30（+ _support.py、run_all.py）
├─ outputs/expected/        # 32 份确定性快照（每案例一份 .txt）；outputs/_work/ 为临时目录
├─ tests/                   # 标准库 unittest：22 个 test_*.py + _helpers.py，共 345 个用例
├─ word/
│  ├─ build_word.py         # Markdown → docx（解析 {{include:...}} 真实源码 / mini / demo 片段）
│  ├─ check_includes.py     # 校验 include 指令：文件存在、行号不越界、单区间 ≤70 行
│  └─ content/              # 9 个 Markdown：00_intro、00a_p0、01_p1 … 06_p6、07_appendix
├─ docs/
│  ├─ outline.md            # 大纲与每章摘要
│  ├─ source_map.md         # 真实源码定位表 + 口径对照表
│  ├─ chapter_guide.md      # 讲义写作规范（五段式、include 规则、口径规则）
│  └─ test_report.md        # 测试说明、缺陷登记与处理
├─ scripts/make_zip.py      # 打包 Hermes教程_源码.zip
├─ README.md
├─ Hermes_Agent_工程化教程_基于真实hermes-agent与mini_hermes源码.docx
└─ Hermes教程_源码.zip
```

## 快速开始

```powershell
Set-Location 'D:\日常办公\harness-tutorial\hermes_agent_tutorial'
$env:PYTHONIOENCODING = 'utf-8'      # Windows PowerShell 下避免中文输出乱码

# 单个案例（默认与 outputs/expected/ 快照比对，不一致非零退出）
python demos\demo_01_five_entries.py
python demos\demo_28_learning_loop_capstone.py

# 全量 32 个案例快照校验（实测约 10–20 秒）
python demos\run_all.py --check

# 只跑一部分（按名字子串过滤）
python demos\run_all.py --check demo_1

# 刷新快照（仅在确认输出变化是有意且正确时）
python demos\run_all.py --update

# 全量单元测试（标准库 unittest，零第三方依赖）
python -m unittest discover tests -q

# 校验讲义 include 指令（写讲义时用）
python word\check_includes.py

# 重建 Word 讲义（需要本机有真实源码副本 _refs\hermes-agent 或设 HERMES_SRC_ROOT）
python word\build_word.py

# 打包源码 zip
python scripts\make_zip.py
```

## 32 个案例（prelude 2 + demo_01..30）

每个案例顶部 docstring 都写明「对应章节 + 真实源码文件 + mini 模块」，输出确定性（无随机值、无真实时间，id 经 `_support.normalize` 归一化）。

| 案例 | 章 | 主题 | 案例 | 章 | 主题 |
|---|---|---|---|---|---|
| `prelude_frozen_prompt` | 0.2 | 会话内冻结 system prompt | `demo_16_memory_provider` | 16 | 外部记忆提供者单选 |
| `prelude_message_alternation` | 0.3 | 消息交替与工具对校验 | `demo_17_trajectory_export` | 17 | ShareGPT 轨迹与脱敏 |
| `demo_01_five_entries` | 1 | 同一 AIAgent 五种入口 | `demo_18_registry` | 18 | 导入即注册、check_fn 门控 |
| `demo_02_gateway_routing` | 2 | 授权、配对、会话键、斜杠命令 | `demo_19_execution_backends` | 19 | 七后端与输出截断 |
| `demo_03_session_lineage` | 3 | SQLite + FTS5 + 压缩血缘 | `demo_20_web_browser` | 20 | 假 CDP / 假搜索、截断 |
| `demo_04_profiles_plugins` | 4 | profile 隔离 + 插件系统 | `demo_21_danger_approval` | 21 | 危险命令审批与钩子 |
| `demo_05_acp_batch` | 5 | ACP JSON-RPC + 批量入口 | `demo_22_mcp_dynamic` | 22 | MCP 动态接入与断线 |
| `demo_06_turn_lifecycle` | 6 | 单轮生命周期九步 + 预算 | `demo_23_delegate_subagent` | 23 | 子代理隔离与顺序回填 |
| `demo_07_interrupt_parallel_budget` | 7 | 打断 / 并发回填 / 预算耗尽 | `demo_24_cron_job` | 24 | Cron 无历史触发与投递 |
| `demo_08_three_api_modes` | 8 | 三种 api_mode 与 wire 转换 | `demo_25_unattended_safety` | 25 | 无人值守三配置对比 |
| `demo_09_fallback_refresh` | 9 | 回退链与 401 凭据刷新 | `demo_26_soul_persona` | 26 | SOUL.md 与两套渲染器 |
| `demo_10_prompt_tiers` | 10 | 三层 prompt 冻结 | `demo_27_callbacks_trace` | 27 | 8 类回调时间线排障 |
| `demo_11_compress_cache` | 11 | 压缩切点、血缘、缓存断点 | `demo_28_learning_loop_capstone` | 28 | 会学习的每周任务（综合） |
| `demo_12_bounded_memory` | 12 | 有界记忆超限拒绝 | `demo_29_tradeoffs` | 29 | 六类代价逐条演示 |
| `demo_13_session_search` | 13 | FTS5 带出处召回 | `demo_30_compare_harnesses` | 30 | 与其他 Harness 的差异 |
| `demo_14_skill_authoring` | 14 | 自写技能 + lint + 写入审批 | | | |
| `demo_15_curator_lifecycle` | 15 | Curator 归档 / 合并 / lock | | | |

## 测试与缺陷处理

- `python -m unittest discover tests -q` → **Ran 345 tests … OK**（23 个文件：`test_*.py` 22 个 + `_helpers.py`；覆盖 mini_hermes 全部 21 个模块 + 边界用例 `test_misc_edges.py`）。
- 测试过程中确认并**已修复** 2 处缺陷（详见 `docs\test_report.md`）：
  - **D-02**：`delegate_tasks(parallel=True)` 让多个子代理线程并发写父代理同一条 sqlite 连接，触发 `InterfaceError`。修复：`SessionStore` 加 `threading.RLock` 与 `@_locked` 装饰器，每次连接访问串行化。
  - **D-03**：`to_sharegpt(..., redact_enabled=False)` 仍被脱敏（`_one()` 先无条件脱敏，`fix` 回调被绕过）。修复：`_one()` 只做 `strip()`，是否脱敏统一由 `fix` 决定。
- 另有 4 条非阻塞观察项（M-01～M-04，记忆 patch 引号归一化、连接未显式 close、摘要器分支顺序、死代码）保留为已知简化，不影响讲义口径。

## Word 讲义

- 内容源：`word\content\*.md`，按文件名排序拼装：`00_intro.md`（前言）→ `00a_p0.md`（第零篇 4 节前置课）→ `01_p1.md` … `06_p6.md`（六篇 31 章）→ `07_appendix.md`（附录 A–E）。
- 每章五段式：一、本章目标与前置；二、术语卡（3 列表格）；三、真实源码逐段讲解（`{{include:real:路径#La-Lb}}` 贴真实源码、`{{include:mini_hermes/...}}` 贴教学内核）；四、动手验证（命令 + 快照关键行）；五、自测题与答案（至少 4 题，含面试追问）。
- `word\build_word.py` 会在构建时校验每条 include 的行号是否越界，越界直接报错；`word\check_includes.py` 可在写稿阶段单独校验（含单区间 ≤70 行限制）。
- 产物：`Hermes_Agent_工程化教程_基于真实hermes-agent与mini_hermes源码.docx`（另打包 `Hermes教程_源码.zip`）。

## 口径约定

- 基线以锁定 commit 为准；官方文档与源码冲突时以源码为准，并在讲义写「文档口径：…；锁定源码口径：…」（清单见 `docs\source_map.md` 的「口径对照」表）。
- `mini_hermes` 是教学简化：凡是与真实源码有差距的地方，讲义明确标注「mini 版简化」，不冒充真实实现（例如三 API 模式用字典模拟 wire、浏览器用假 CDP、后端用假容器）。