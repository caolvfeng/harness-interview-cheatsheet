# 第 22 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 22. 可引用的数字与金句（每条 ≤30 字，附章号）

- 16 个 Harness 组成，按组成而非文件名组织教学。（前言/第1章）
- 教学 v2：22 个源码文件、3136 行。（前言/第30章）
- 101 项测试、15 个测试文件、14 个 demo、快照 191 行。（第29章/附录 C）
- 真实 pi-ai 适配 40 多家供应商，统一在 StreamFn 后。（第2章 2.2）
- `maxTurns` 缺省 20，防工具死循环。（第3章 3.1）
- 压缩预留 `reserveTokens` 默认 16384。（第6章 6.1）
- 压缩保留最近 `keepRecentMessages` 默认 4 条，切点对齐 user。（第6章 6.1）
- read 单行 2000 字符、默认 2000 行分页。（第7章 7.1/第15章）
- bash 超时默认 30000 ms、输出上限 1MB。（第15章 15.1）
- MCP 请求超时默认 15000 ms；协议版本 2024-11-05。（第19章 19.1）
- 默认工具四个：read / write / edit / bash。（第15章 15.1）
- MCP 工具命名 `mcp__<server>__<tool>`。（第16章 16.2/第19章）
- 项目记忆向上扫描默认 32 层，realpath 去重。（第12章 12.2）
- 四层安全边界：路径、拦截、隔离、输出检查。（第25章 25.2）
- 扩展四入口：on / registerTool / registerCommand / appendEntry。（第24章 24.1）
- JSONL 只认 LF 分帧，不用 readline（避开 U+2028/2029）。（第27章 27.1）
- 触发截断保护的 stopReason 是 `length`，整批拒绝。（第3章 3.1/第8章）
- 规划/子智能体/审批均外置扩展，内核保持精简。（第9/11/26章）


<!-- ===== DeepAgents ===== -->
## 22. 可引用的数字与金句（每条 ≤30 字，尽量附章号）

- `recursion_limit = 9999`（第2、4章）。
- `DeltaChannel(snapshot_frequency=50)`（第5章）。
- 摘要默认：fraction 0.85 触发 / 0.10 保留；无上限 170000 tokens / 留 6 条（第9章）。
- demo 06：trigger tokens 60、keep messages 1（第9章）。
- 工具输出卸载：max_chars 300、preview_chars 120、sha256 前 12 位（第10章）。
- 技能大小上限 `MAX_SKILL_SIZE = 10 MiB`（第16章）。
- MCP 客户端超时 10.0s；close 等待 3s 后 kill（第25章）。
- 16 demo + 1 capstone + 17 快照 + 63 pytest + 5 测试文件（前言；第26、29章）。
- mini 13 模块；loop.py 246 行、backend.py 216 行（前置课四）。
- 真实核心 57 文件 / 约 3.15 万行；全仓 145 `.py` / 约 9.8 万行（前置课四）。
- 委派经验：子任务预计 3 次以上工具调用才值得开子代理（第15章）。
- 规划步骤经验：主代理先列 3–7 个步骤再识别可委派项（第15章）。
- demo 11：Rubric 两轮评估，模型共调用 4 次（第19章；附录 D）。
- 依赖：deepagents 0.7.37 / langchain 1.7.1 / langgraph 1.3.5 / pytest 9.2.0（前言；requirements.txt）。
- 「把通用 Agent 的 Harness 能力做成可组合、可替换、可排除的默认栈」（第1章）。
- 「权限规则是交互护栏，不是安全边界」（第8章）。
- 「技能不是代码插件，而是给模型的说明书」（第17章）。
- 父子共享同一 backend：文件是共享副作用，消息历史才隔离（第13、14章）。


<!-- ===== DSH / Cordis ===== -->
## 22. 可引用的数字与金句（每条 ≤30 字，附章号）

- 核心服务 18 个，由 corePlugin 一次性 provide（第 0.4 章）。
- 内置模型可见工具 5 个：echo/read_file/write_file/list_files/load_skill（第 4 章）。
- AgentLoop 硬上限 `maxIterations = 6`（第 9 章）。
- 结束标志 `stop` / `max_iterations`，二者不可混猜（第 9 章）。
- 压缩阈值 `compactionThreshold = 500` 字符（第 14 章）。
- inject 等待服务超时 `timeoutMs = 5000`（第 3 章）。
- 提示词片段默认 `priority = 100`（第 7 章）。
- 沙箱三档：read-only / workspace-write / danger-full-access（第 13 章）。
- 审批三档：always-allow / ask / always-deny，无答案默认拒绝（第 15 章）。
- Job 四态：queued / running / done / cancelled（第 17 章）。
- 真实六类子代理 Provider：spawn/fork/dsh SDK/ACP/Codex/Claude Code（第 18 章）。
- 事件总线五种分发：emit/parallel/serial/bail/waterfall（第 0.3 章）。
- 8 类会话事件；投影只落地 4 类消息（第 6 章）。
- 16 个 demo + 1 个 Capstone；49 测试；17 份快照（第 29 章）。
- 未知 Shell 命令退出码 `127`（第 12 章）。
- 万物皆插件：替换 Shell/模型/工具而不改 Loop（第 1 章）。
- 监听器不回 off，卸载后旧回调仍响应事件（第 3 章）。
- Hook 适合审计审批治理，不适合承载核心业务（第 5 章）。
- Spill 管单个大输出，Compaction 管整段历史（第 14 章）。
- 绕过 effect 的定时器/监听器，卸载后仍会残留（第 26 章）。


<!-- ===== OpenCode ===== -->
## 22. 可引用的数字与金句（每条 ≤30 字，尽量附章号）

- 31 个案例、31 份快照、12 个测试文件 95 条断言（使用说明/附录 B/D）。
- 教学内核 17 个 TS 模块、零第三方依赖（0.4/README）。
- 内置 14 原生工具 + 4 Code Mode 工具，注册表共 18 个（第11章）。
- RPC 17 方法、7 分组；真实 protocol 18 组 endpoint（第3章）。
- 默认 maxSteps=12；子代理深度默认 1（第8、22章）。
- 压缩窗口默认 128000；keepTokens 默认 15000（第10章）。
- buffer 默认 max(15% 窗口, 窗口≥32000 取 16000)（第10章）。
- spill 阈值 2000 行 / 50KB，头尾各留 1000 行，保留 7 天（第10章）。
- Code Mode 目录预算 2000 token（4 字符/token ≈8000 字符），描述截 120 字符（第13章）。
- Code Mode vm 超时 500ms，返回值截 2000 字符（第13章）。
- demo_13：64 个工具目录只列 49、隐藏 15（第13章）。
- Goal 保险丝 maxRounds=50、maxNoProgress=3（第24章）。
- Schedule lease 时长 = 间隔 80%，queue 投递（第24章）。
- MCP protocolVersion 2025-06-18，JSON-RPC 2.0 over stdio（第14章）。
- 权限规则 last-match-wins，无命中默认 ask（第16章）。
- 内置 7 个 agent：build/plan/general/explore + 隐藏 compaction/title/summary（第21章）。
- 模型快照：400000 / 200000 / 128000 上下文窗口（第15章）。
- 「工具只能走注册表，context hook 只允许删改」（第5章）。
- 「事件是只追加的审计材料，不是队列」（第2、0.3章）。
- 「OpenCode 不做沙箱，提示注入成功 ≈ 用户授权」（第18章）。


<!-- ===== DeerFlow ===== -->
## 22. 可引用的数字与金句（每条 ≤30 字，附章号）

- 基线 commit `8466bb9ec…aea7ceb`，backend `2.3.0-dev`，Python `>=3.12`（附录 B/E.1）。
- harness 包名 `deerflow-harness`，版本同为 `2.3.0-dev`（0.1）。
- 服务端口：Nginx 2026 / Gateway 8001 / SPA 3000 / Provisioner 8002（第 1 章）。
- mini 中间件默认链 12 个；LoopDetection 可选不在默认链（第 5 章）。
- mini 上下文预算：max_tokens 900 / keep_last 4 / 摘要 220 字 / 工具输出 600 字（第 8 章）。
- mini 子代理预算：并发 2 / 总数 4 / 默认 4 turn / 超时 10.0s（第 18、19 章）。
- 真实 SubagentConfig 默认 max_turns 50、timeout_seconds 900（第 19 章）。
- 真实内置代理：general-purpose 150 turn、bash 60 turn（第 19 章）。
- 全局子代理超时默认 1800 秒（30 分钟）（第 19 章）。
- 真实 MCP 会话池 `MAX_SESSIONS=256`；mini 池 max_sessions=4、ttl_ticks=3（第 17 章）。
- Journal 批刷阈值 20；进度上报间隔 5.0 秒（第 22 章）。
- 工作区限额：200 文件 / 2000 扫描 / 单文件 256 KiB / 总 diff 1 MiB（第 28 章）。
- 调度间隔上限 30 天；cron 五字段（第 21 章）。
- 教学工程：32 demo / 32 快照 / 13 测试文件 / 123 用例 / 452 断言（附录 A）。
- 综合案例 demo_29：34 事件、cp-000007、707 输入 / 16 输出 token（第 31 章）。
- 六维评分：平台 5:2、隔离 5:3、子代理 4:4、MCP 5:2、轻量 2:5、曲线 2:4（第 30 章）。
- “两者都依赖 LangGraph；面试要能说到 StateGraph/checkpoint/interrupt”（第 30 章）。
- “隔离强度与运维成本正相关；先定路径契约与命令边界”（第 31 章故事 2）。
- “可从产物重建的状态不进检查点；审批决策/待办/摘要才持久化”（第 31 章故事 1）。


<!-- ===== Codex CLI ===== -->
## 22. 可引用的数字与金句（每条 ≤30 字，附章号）

- 基线 commit `6d81c1ff938eb52a6984cbe0e7f5de7938a2c6c2`（附录 A）。
- 教学内核 33 个 TS 模块 + index.ts 统一出口（README；第 30 章）。
- 32 案例 / 32 快照 / 12 测试文件 / 115 断言（附录 B、D）。
- 默认 model=codex-mini、approvalPolicy=on-request、sandbox=workspace-write、cwd=/workspace（第 1、2、9 章）。
- `DEFAULT_MAX_ITERATIONS=12`，超限 failed / max_iterations_exceeded（第 3 章）。
- 有效窗口默认 95%，自动压缩阈值默认窗口 90%（openai_models.rs:411 / :630）。
- 128k 窗口 reserve 6400、autoCompactAt 115200（第 30 章）；272k 窗口 reserve 13600、阈值 244800（第 10 章）。
- 摘要六字段各截 200 字符；keepRecentItems 默认 4（第 11 章）。
- AGENTS.md 预算 8192 字符（第 8 章）。
- 4 字符 ≈ 1 token；估算另加 16 固定余量（第 6 章）。
- shell 超时教学 1000ms / 真实 10_000ms；超时退出码 124（第 15 章）。
- 真实输出上限 1 MiB；token = 字节 / 4（第 15 章）。
- MCP 超时 3000ms（第 22 章）。
- Code Mode：budgetTokens 1000、maxResultChars 500、45 工具 listed 31 / hidden 14（第 23 章）。
- 子代理 maxDepth 默认 2（第 25 章）。
- 内置工具 4 个：shell / apply_patch / update_plan / view_image（第 12 章）。
- 内置角色 3 个：default / explorer / worker（第 25 章）。
- 沙箱三档、审批四策略（第 17、20 章）。
- 配置分层 defaults → user → project → managed（第 19 章）。
- 「Op 提交队列 + EventMsg 有序事件流，rollout 落 JSONL 可恢复 / 分叉」（第 30 章）。


<!-- ===== Hermes Agent ===== -->
## 22. 可引用的数字与金句（每条 ≤30 字，附章号）

- "the only agent with a built-in learning loop"（0.1 官方定位）
- 锁定 commit `9286307440b6863055f4bba3e2e643b0f7beead5`（附录 B）
- 五种入口：库 / CLI / Gateway / ACP / Batch（第 1 章）
- 25+ 平台适配器；plugins/platforms 实测 21 个目录（第 2 章）
- 18+ provider 与别名（第 8 章）
- 内建 7 后端（含 device）+ 插件注册 singularity（第 19 章）
- MEMORY.md 2200 字符（约 800 token）；USER.md 1375 字符（约 500 token）（第 12 章）
- 压缩 threshold 0.50；hygiene 0.85；keep_last 20（第 11 章）
- protect_first_n=3、protect_last_n=20；target_ratio 0.20（第 11 章）
- 工具错误上限 2048（上下文）/ 8192（日志）（第 18 章）
- 终端输出 2000 字符，60% 头 + 尾；未配置后端 127（第 19 章）
- session_search mini limit=5、max_chars=1200、最多前 12 词；真实 limit=20（第 13 章）
- Curator 合并 Jaccard ≥0.55；`deleted` 恒空列表（第 15 章）
- 工具/子代理并发 `min(4, n)`；子代理 MAX_DEPTH=1、max_concurrent_children=10（第 7、23 章）
- 八条危险规则；五种 Decision 结局；8 类回调（第 21、27 章）
- 缓存四断点，共享 TTL 5m 或 1h（第 10 章）
- 记忆合并失败上限 `_MAX_CONSOLIDATION_FAILURES_PER_TURN=3`（第 12 章）
- BatchRunner 默认 `claude-opus-4-20250514`、num_workers=4（第 5 章）
- 32 案例 / 32 快照 / 345 用例 / 23 测试文件 / 21 模块 + `__init__` / 约 3 900 行（附录 D）
