# Agent 工程面试速记（Harness · RAG）与十四套产品级教程 + 七样本横向对照

面向面试的**机制级**概念速记（两篇姊妹文档），外加两批可运行的工程化教程——七套 Agent 产品/框架教程（`harness_tutorial/`）与七套 RAG 产品/框架教程（`rag_tutorials/`），以及一份七样本横向对照。概念文档均采用"先总后分、以关系带概念"的结构：先用一张分层总图讲清各组件职责与数据流，再每章用"本章导览"四件套展开（问题定位 → 子部件清单 → 组件内关系图 → 对外接口），落到字段契约、失败路径与设计取舍。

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

## 三、七套 Agent 产品/框架工程化教程（`harness_tutorial/`）

每套教程同一套方法论：以真实开源产品为基线，配套零依赖、可离线运行的 `mini_*` 教学内核逐段复刻其 Harness 组成，含可运行 demo、确定性快照与测试，无需 API Key。每套只保留四类东西：**讲义（Markdown）、示例代码与教学内核、测试与快照、README + 必要配置**。

| 教程 | 基线产品 | 教学内核 | 讲义 | 入口 |
|---|---|---|---|---|
| DeepAgents | 真实 `deepagents==0.7.37` | `mini_deepagents`（Python） | [讲义](./harness_tutorial/deepagents_tutorial/DeepAgents_工程化教程_基于真实deepagents源码.md) | [README](./harness_tutorial/deepagents_tutorial/README.md) |
| DeerFlow | 字节 `bytedance/deer-flow` | `mini_deerflow`（Python，32 demo） | [讲义](./harness_tutorial/deerflow_tutorial/DeerFlow_工程化教程_基于真实deer-flow与mini_deerflow源码.md) | [README](./harness_tutorial/deerflow_tutorial/README.md) |
| DeepSeek Harness | `@deepseek-ai/dsh` 0.3.0-rc.4 系列 | `mini_dsh`（TS） | [讲义](./harness_tutorial/dsh_tutorial/DeepSeek_Harness_工程化教程_基于真实DSH与mini_dsh源码.md) | [README](./harness_tutorial/dsh_tutorial/README.md) |
| Codex CLI | 真实 `openai/codex`（Rust，固定 commit） | `mini_codex`（TypeScript，零依赖） | [讲义](./harness_tutorial/codex_cli_tutorial/Codex_CLI_工程化教程_基于真实codex与mini_codex源码.md) | [README](./harness_tutorial/codex_cli_tutorial/README.md) |
| Hermes Agent | `NousResearch/hermes-agent` | `mini_hermes`（Python，32 案例） | [讲义](./harness_tutorial/hermes_agent_tutorial/Hermes_Agent_工程化教程_基于真实hermes-agent与mini_hermes源码.md) | [README](./harness_tutorial/hermes_agent_tutorial/README.md) |
| PI Agent | `earendil-works/pi`（pi-mono） | TypeScript 复刻，按 16 个 Harness 组成组织 | [讲义](./harness_tutorial/pi_agent_tutorial/PI_Agent_工程化教程_基于真实pi源码.md) | [README](./harness_tutorial/pi_agent_tutorial/README.md) |
| OpenCode | 真实 opencode | `mini_opencode`（可离线运行） | [讲义](./harness_tutorial/opencode_tutorial/OpenCode_工程化教程_基于真实opencode与mini_opencode源码.md) | [README](./harness_tutorial/opencode_tutorial/README.md) |

---

## 四、七样本横向对照教程（`harness_tutorial/harness_comparison_tutorial/`）

把上面七套产品摆在一起横向对照：**不写代码、不跑 demo，一章只讲一个 Harness 组成**，用同一张七行对照表（PI → DeepAgents → DSH → OpenCode → DeerFlow → Codex CLI → Hermes）看七家怎么做。

- **讲义**：`Agent_Harness_七样本横向对照_主线版.md` — 汉字约 9.3 千、497 行、21 张表；结构是「第 0 章 总览（七家速览表 + 三个分水岭 + 高频词 + 四段 16 站主线）→ 四篇 16 站 → 附录 A/B」，每站「这一站解决什么 → 七家对照表 → 看表结论」
- **入口**：[README](./harness_tutorial/harness_comparison_tutorial/README.md)

---

## 五、七套 RAG 产品/框架工程化教程（`rag_tutorials/`）

每套教程同一套方法论：以真实开源 RAG 产品为基线，配套 `mini_*` 教学内核逐段复刻其骨架，含可运行 demo、确定性快照与单元测试，全部离线、无需 API Key。每套只保留四类内容：**讲义（Markdown，代码片段已内嵌）、示例代码与教学内核、测试与快照、README**。

| 教程 | 基线产品 | 教学内核 | 讲义 | 入口 |
|---|---|---|---|---|
| LlamaIndex | `llama-index-core 0.14.27` | `mini_llamaindex`（Python，22 文件，32 案例 / 310 测试） | [讲义](./rag_tutorials/llama_index_tutorial/LlamaIndex_工程化教程_基于真实llama-index-core与mini_llamaindex源码.md) | [README](./rag_tutorials/llama_index_tutorial/README.md) |
| Haystack | `haystack-ai 3.6.0` | `mini_haystack`（Python，23 文件，32 案例 / 200 测试） | [讲义](./rag_tutorials/haystack_tutorial/Haystack_工程化教程_基于真实haystack与mini_haystack源码.md) | [README](./rag_tutorials/haystack_tutorial/README.md) |
| LangGraph | `langgraph 1.3.6` | `mini_langgraph`（Python，11 文件，32 案例 / 233 测试） | [讲义](./rag_tutorials/langgraph_tutorial/LangGraph_工程化教程_基于真实langgraph与mini_langgraph源码.md) | [README](./rag_tutorials/langgraph_tutorial/README.md) |
| RAGFlow | `infiniflow/ragflow`（Go 服务） | `mini_ragflow`（Python，17 文件，32 案例 / 297 测试） | [讲义](./rag_tutorials/ragflow_tutorial/RAGFlow_工程化教程_基于真实RAGFlow与mini_ragflow源码.md) | [README](./rag_tutorials/ragflow_tutorial/README.md) |
| WeKnora | `Tencent/WeKnora 0.9.3`（Go 服务） | `mini_weknora`（Python，21 文件，32 案例 / 292 测试） | [讲义](./rag_tutorials/weknora_tutorial/WeKnora_工程化教程_基于真实WeKnora与mini_weknora源码.md) | [README](./rag_tutorials/weknora_tutorial/README.md) |
| LightRAG | `HKUDS/LightRAG v1.5.9`（MIT） | `mini_lightrag`（Python，21 文件，29 案例 / 300 测试） | [讲义](./rag_tutorials/lightrag_tutorial/LightRAG_工程化教程_基于真实LightRAG与mini_lightrag源码.md) | [README](./rag_tutorials/lightrag_tutorial/README.md) |
| RAGAS | `vibrantlabsai/ragas v0.4.4`（Apache-2.0） | `mini_ragas`（Python，21 文件，25 案例 / 341 测试） | [讲义](./rag_tutorials/ragas_tutorial/RAGAS_工程化教程_基于真实ragas与mini_ragas源码.md) | [README](./rag_tutorials/ragas_tutorial/README.md) |

总览与运行方式见 [rag_tutorials/README.md](./rag_tutorials/README.md)：合计 **206 章**、**214 个离线案例**、**1,973 条单元测试**。

---

## 阅读建议

- 面试速记：先读每篇的"总图"建立全局心智模型，再按章看"本章导览"与章末问答、追问链。
- 工程落地：先读两篇概念文档建立框架，再进入 `harness_tutorial/` 选一套产品，读讲义、跑通 demo 与测试，对照 mini 内核与真实源码精读；最后用 `harness_comparison_tutorial` 的七样本对照表把所有产品串起来横向对比。
- RAG 落地：先读 `RAG与AgenticRAG_概念框架.md`，再进 `rag_tutorials/` 按 检索链路（LlamaIndex → Haystack → LangGraph）→ 产品服务化（RAGFlow → WeKnora）→ 图检索与评测（LightRAG → RAGAS）的顺序推进。