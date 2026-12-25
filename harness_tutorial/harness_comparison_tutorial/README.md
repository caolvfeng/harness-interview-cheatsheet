# Agent Harness 七样本横向对照（主线版）

不写代码、不跑 demo：**一章只讲一个 Harness 组成**，用同一张七行对照表把 PI、DeepAgents、DSH、OpenCode、DeerFlow、Codex CLI、Hermes 摆在一起看。

- 讲义：`Agent_Harness_七样本横向对照_主线版.md`（汉字约 9.3 千、497 行、21 张表）
- 面向：Agent 算法工程师 / Agent 产品经理求职与复盘，也适合用来快速认清「七个产品到底差在哪」
- 已过两轮「面试官 × 候选者」双智能体评审：R1 34/50 打回 → 按 12 条 P1、6 条 P2 修订 → R2 49/50 通过；记录见 `debate/mainline/`

## 一、交付物

| 文件 | 说明 |
| --- | --- |
| `Agent_Harness_七样本横向对照_主线版.md` | 主线讲义：第 0 章总览 + 四篇 16 站 + 附录 A/B，21 张表 |
| `debate/mainline/` | 两轮评审记录（8 个文件）：R1 出题/作答/阅卷 → 修订记录 → R2 复验 → 终验意见 |

## 二、讲义结构

- **怎么读**：三条阅读路线与三条事实口径声明
- **第 0 章 总览**
  - 0.1 七家速览（一张表）
  - 0.2 三个分水岭（后面所有差异的根）
  - 0.3 几个会反复出现的词（先认脸）
  - 0.4 主线：四段 16 站（**部件参与顺序**，不是时间线）
- **第一篇 跑起来**：第 1 站 装配与模型接入 → 第 2 站 主循环 → 第 3 站 会话模型、事件与恢复
- **第二篇 管上下文**：第 4 站 系统提示装配 → 第 5 站 上下文压缩 → 第 6 站 工具输出治理 → 第 7 站 记忆
- **第三篇 用能力**：第 8 站 工具注册表与执行管线 → 第 9 站 MCP → 第 10 站 Skill → 第 11 站 执行环境与沙箱 → 第 12 站 审批与安全
- **第四篇 协作与工程**：第 13 站 任务规划 → 第 14 站 子智能体与多代理 → 第 15 站 常驻、定时与后台 → 第 16 站 扩展机制与可观测
- **附录 A** 七家一句话速查；**附录 B** 什么场景看谁（选型一句话）

## 三、每站怎么读（固定三段）

1. **这一站解决什么**：这一站对应哪个 Harness 组成、不解决会怎样
2. **七家对照表**：样本顺序固定 PI → DeepAgents → DSH → OpenCode → DeerFlow → Codex CLI → Hermes，每行写具体做法与关键细节
3. **看表结论**：3–4 条，点出共性与差异，以及这张表在面试里怎么用

## 四、七样本基线

| 样本 | 基线 | 语言与形态 |
| --- | --- | --- |
| PI | `earendil-works/pi`（pi-mono），未锁 commit | TypeScript，精简可复用内核 + RPC + CLI |
| DeepAgents | deepagents==0.7.37 / langchain 1.7.1 / langgraph 1.3.5 | Python，SDK 中间件栈框架 |
| DSH | `@deepseek-ai/dsh` 0.3.0-rc.4 系列，未锁 commit | TypeScript，插件化内核（Cordis） |
| OpenCode | `sst/opencode`，Bun 1.3 monorepo，未锁 commit | TypeScript，CLI / SDK 双形态 |
| DeerFlow | `bytedance/deer-flow@8466bb9`（2.3.0-dev） | Python ≥ 3.12，Harness + 可部署平台 |
| Codex CLI | `openai/codex@6d81c1ff` | Rust，终端编码 CLI |
| Hermes | `NousResearch/hermes-agent@9286307` | Python，长驻运行时 |

## 五、评审记录（`debate/mainline/`，8 个文件）

- Round 1：`r1_questions.md`（Q1–Q10）→ `r1_answers.md` → `r1_review.md`（34/50，P1×12、P2×6）
- 修订：`r1_fix_log.md`（改 20 处落点，汉字 8500 → 9321、表格 20 → 21）
- Round 2：`r2_questions.md`（Q11–Q20 + R01–R04 复查）→ `r2_answers.md` → `r2_review.md`（49/50，通过；唯一 4 分项为附录 A 三条归纳性代价正文未展开，列为遗留 P2）
- 终验：`final_acceptance.md`

## 六、事实口径规则

- 全部事实来自配套的七份教程及其锁定基线；教程未涉及的写"教程未涉及"，不用通用知识补。
- 文档口径与源码口径冲突时两写，以源码为准。
- 教学内核（mini）与真实源码口径分开写；"教学版未实现"指教学内核的边界，不是真实项目缺这项能力。