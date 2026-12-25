# Agent 工程面试速记（Harness · RAG）与七套产品级教程 + 七样本横向对照

面向面试的**机制级**概念速记（两篇姊妹文档），外加七套可运行的 Agent 产品/框架工程化教程。概念文档均采用"先总后分、以关系带概念"的结构：先用一张分层总图讲清各组件职责与数据流，再每章用"本章导览"四件套展开（问题定位 → 子部件清单 → 组件内关系图 → 对外接口），落到字段契约、失败路径与设计取舍。

## 文档导航

| 文档 | 主题 | 一句话 |
|---|---|---|
| [Harness面试速记_概念框架.md](./Harness面试速记_概念框架.md) | Agent Harness | 大模型之外的运行时：协议层、LLMClient、记忆与上下文、Tool / MCP、Skill、Agent Loop、安全、可观测、多 Agent 编排 |
| [RAG与AgenticRAG_概念框架.md](./RAG与AgenticRAG_概念框架.md) | RAG 与 Agentic RAG | 检索增强生成的工程系统：写 / 读两条链路、混合检索与 RRF、重排、接地生成、评测与安全，以及自适应检索、CRAG、多跳、检索工具化、GraphRAG / RAPTOR |

> 两篇的分工：Harness 讲"Agent 这套骨架如何运转"，RAG 讲"检索这一关键能力如何在骨架内被构建与编排"。

---

## 一、Harness 面试速记：概念与框架（机制级 · 总分结构）

面向面试快速掌握 **Agent Harness（大模型之外的运行时）**。不写实现代码，但每个组件都讲到：对象字段、为什么这样设计、失败路径、替代方案与设计取舍、面试追问怎么答。

**核心观点**：**Harness 是大模型之外的运行时。** 模型负责生成文本、提出动作；Harness 负责把文本和动作变成可执行、可审计、可恢复、可治理的运行过程。

**内容结构（先总后分）**

- **总图**：分层架构（协议层地基 → 记忆与上下文状态底座 → LLMClient / Tool·MCP 两个执行边界 → Agent Loop 总指挥 → 多 Agent 横向扩展），含控制流 / 数据流两条主线与组件依赖关系表。
- **10 个组件章**，每章固定"本章导览"四件套：问题定位 → 子部件清单 → 组件内关系图 → 对外接口。
- 覆盖：协议层、LLMClient、记忆与上下文、Tool、MCP、Skill、Agent Loop、安全、可观测、多 Agent 编排。

**特色**：字段级契约（字段、默认值、边界数值、冲突谁优先）｜失败路径｜设计取舍｜实现落点 40 问 + 追问链（区分【实现】与【生产】）。

**版本与质量**：**v5 总分结构版**，经"面试官 × 候选者"双智能体多轮评估，第 5 轮 **49/50、无硬伤** 通过。

---

## 二、RAG 与 Agentic RAG 工程概念框架（面试速记 · 机制级）

把 RAG / Agentic RAG 当作一个**可运行的工程系统**来讲清每个组件干什么、字段契约是什么、数据怎么流、会怎么失败、为什么这样取舍。不逐篇讲论文，论文只作历史坐标。

**内容结构（先总后分）**

- **第〇篇 总图**：RAG 要解决的三个问题、分层架构（协议层 → 摄取层 → 索引层 → 在线链路 → Agentic 层，横切评测 / 安全 / 可观测）、写路径与读路径两条链路、组件依赖总表、演进主线（Naive → Modular → Agentic）、术语地图、一个带字段值的端到端贯穿示例。
- **第一篇 基础 RAG（10 章）**：协议层数据契约 ｜ 文档摄取 ｜ 分块 ｜ 嵌入 ｜ 向量索引 ｜ 检索与混合 / RRF ｜ 查询工程 ｜ 重排 ｜ 上下文组装与接地生成 ｜ 评测、安全与私有化。
- **第二篇 Agentic RAG（6 章）**：演进与边界 ｜ 自适应检索 ｜ 纠错（CRAG）｜ 多跳与规划 ｜ 检索工具化（接 Harness）｜ 高级索引、Agentic 评测与成本治理。
- **附录**：RAG 选型决策树 ｜ 结语主线串联。

**版本与质量**：**v2**，经"面试官 × 候选者"双智能体两轮评估，第 2 轮 **49/50、无硬伤** 通过。

---

## 三、七套 Agent 产品/框架工程化教程（`tutorials/`）

每套教程同一套方法论：以真实开源产品为基线，配套零依赖、可离线运行的 `mini_*` 教学内核逐段复刻其 Harness 组成，含可运行 demo、确定性快照、测试与 Word 讲义，无需 API Key。

| 教程 | 基线产品 | 教学内核 | 入口 |
|---|---|---|---|
| DeepAgents | 真实 `deepagents==0.7.37` | `mini_deepagents`（Python） | [README](./tutorials/deepagents_tutorial/README.md) |
| DeerFlow | 字节 `bytedance/deer-flow` | `mini_deerflow`（Python，32 demo） | [README](./tutorials/deerflow_tutorial/README.md) |
| DeepSeek Harness | 官方 DSH tgz 参考包（含解包源码） | `mini_dsh`（TS/Python） | [README](./tutorials/dsh_tutorial/README.md) |
| Codex CLI | 真实 `openai/codex`（Rust，固定 commit） | `mini_codex`（TypeScript，零依赖） | [README](./tutorials/codex_cli_tutorial/README.md) |
| Hermes Agent | `NousResearch/hermes-agent` | `mini_hermes`（Python，32 案例） | [README](./tutorials/hermes_agent_tutorial/README.md) |
| PI Agent | `earendil-works/pi`（pi-mono） | TypeScript 复刻，按 16 个 Harness 组成组织 | [README](./tutorials/pi_agent_tutorial/README.md) |
| OpenCode | 真实 opencode | `mini_opencode`（可离线运行） | [README](./tutorials/opencode_tutorial/README.md) |

> 已排除 `.venv`、`node_modules`、`__pycache__`、`target` 等依赖与缓存，以及与源码目录重复的打包 zip；Word 讲义（docx）随教程保留。

---

## 四、七样本横向对照教程（`tutorials/harness_comparison_tutorial/`）

把上面七套产品摆在一起横向对照的教程：**不写代码、不跑 demo，一章只讲一个 Harness 组成**，用同一张七行对照表（PI → DeepAgents → DSH / Cordis → OpenCode → DeerFlow → Codex CLI → Hermes）看七家怎么做。

- **Word 讲义**：`Agent_Harness_对照教程_七样本横向对照.docx` — 前言 + 第零篇（5 章）+ 五篇（22 章）+ 附录 A–D，共 27 章、27 张插图、27 张七行对照表；每章七段式（一句人话 → 生活类比 → 一张图 → 七样本对照 → 共性与代价 → 反例 → 一句话带走 + 自测 + 面试两问）。
- **离线交互图册**：`harness_atlas.html` — 27 张图（16 张可交互、11 张静态），双击即可在浏览器打开，不依赖外网；顶部七个样本色块可点选高亮。
- **Markdown 源稿与素材**：`source/*.md`（与 Word 逐字对应）、`assets/fig_x-y.png`（27 张插图）、`docs/`（大纲、风格规范、图定义）、`debate/`（面试官×候选者评审记录）、`_work/`（构建/校验脚本与 7 张事实卡）。
- **入口**：[README](./tutorials/harness_comparison_tutorial/README.md)

> 已排除校本 PDF、docx 文本缓存、校验截图与打包交付 zip 等中间产物，保留 Word、交互图册、Markdown 源稿与可复现链路的脚本。

---

## 阅读建议

- 面试速记：先读每篇的"总图"建立全局心智模型，再按章看"本章导览"与章末问答、追问链。
- 工程落地：先读两篇概念文档建立框架，再进入 `tutorials/` 选一套产品，跑通 demo 与测试，对照 mini 内核与真实源码精读；最后用 `harness_comparison_tutorial` 的七样本对照表把所有产品串起来横向对比。
