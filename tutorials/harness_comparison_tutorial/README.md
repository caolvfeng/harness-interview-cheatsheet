# Agent Harness 对照教程（七样本横向对照）· 交付包

面向小白的横向对照教程：不写代码、不跑 demo，一章只讲一个 Harness 组成，用同一张七行对照表把 PI、DeepAgents、DSH / Cordis、OpenCode、DeerFlow、Codex CLI、Hermes 摆在一起看。

## 一、交付物

| 文件 | 说明 |
| --- | --- |
| `Agent_Harness_对照教程_七样本横向对照.docx` | Word 讲义：封面 + 目录 + 前言 + 第零篇（5 章）+ 五篇（22 章）+ 附录 A–D，共 27 章、27 张插图、27 张七行对照表 |
| `harness_atlas.html` | 离线单文件交互图册：27 张图，其中 16 张可交互、11 张静态；双击即可用浏览器打开，不依赖外网 |
| `source/*.md` | 全部 Markdown 源稿（与 Word 逐字对应，便于改版与 diff） |
| `assets/fig_x-y.png` | 27 张静态导出图（Word 插图就是它们；由图册导出，非另画） |
| `docs/OUTLINE.md` | 27 章大纲、篇目与验收规则 |
| `docs/STYLE_GUIDE.md` | 七段式模板与硬规则（表头、图像引用、字数、口径写法、禁用项） |
| `docs/FIGURES.md` | 27 张图定义：图号、图名、交互/静态、数据来源、七样本配色、交互控件约定、导出模式 |
| `debate/` | 面试官×候选者多轮 argue 评审记录（出题、作答、阅卷体检、申诉、裁决、复验、验收） |
| `_work/` | 生成链路脚本与中间产物（事实卡、文档转写、构建与校验脚本） |

## 二、讲义结构

- 前言：这本教程怎么读（三条阅读路线、交互图册怎么用、事实口径声明）
- 第零篇 小白入门：0.1 一句话说清 → 0.2 七位选手登场 → 0.3 图册怎么用 → 0.4 七样本 × 二十组成总矩阵 → 0.5 事实口径与版本基线
- 第一篇 转起来：1.1 总装 → 1.2 模型接入 → 1.3 主循环 → 1.4 会话与事件协议 → 1.5 中断与恢复
- 第二篇 上下文、记忆与知识：2.1 系统提示装配 → 2.2 上下文压缩 → 2.3 工具输出治理 → 2.4 记忆
- 第三篇 工具、技能与执行环境：3.1 工具注册表与执行管线 → 3.2 MCP → 3.3 Skill → 3.4 执行环境与沙箱 → 3.5 审批与安全
- 第四篇 规划、子智能体与自动化：4.1 任务规划 → 4.2 子智能体与委派 → 4.3 多代理协作与跨框架协议 → 4.4 定时与无人值守
- 第五篇 工程化、对照与选型：5.1 可观测、回放与评测 → 5.2 扩展机制 → 5.3 七样本选型指南 → 5.4 面试与能力表达
- 附录 A 术语表（对照版）；附录 B 七样本速查卡；附录 C 版本基线与事实口径总表；附录 D 27 章自测与面试题速查

## 三、每章怎么读（七段式）

1. 一句人话：这一章讲什么，一句话说清
2. 生活类比：一个日常场景对上机制
3. 一张图：对着图册里的对应图看，含“怎么看这张图”与“在交互图册里怎么玩”
4. 七样本对照：七行表（样本 / 做法 / 关键细节），顺序固定 PI → DeepAgents → DSH / Cordis → OpenCode → DeerFlow → Codex CLI → Hermes，表后有读表段
5. 共性与代价：三条共性 + 三条代价
6. 反例：一个做错了会翻车的场景，说清错在哪、正确做法
7. 一句话带走 + 自测 + 面试两问（带参考答案与答题要点）

## 四、交互图册怎么用

- 直接双击 `harness_atlas.html`，无需联网；样式、脚本、矢量图全部内联。
- 顶部七个样本色块：点一下高亮该样本、其余变淡，再点还原。
- 交互图常见控件：上一格/下一格（逐步点亮流程步骤）、滑块（拖动看阈值变化）、tab 或表头点击（切换分组）。
- 每张图都标了对应的章与图号；Word 里嵌的是同一张图的静态导出（`assets/fig_x-y.png`）。
- 单图导出模式：地址后加 `?fig=x-y`（如 `harness_atlas.html?fig=2-2`）只显示该图的白底版本；`window.ATLAS_EXPORT` 给出 27 张图的导出尺寸（宽 1120）。

## 五、七样本基线与规模

| 样本 | 基线 | 语言与形态 | 教程规模 |
| --- | --- | --- | --- |
| PI | `earendil-works/pi`（pi-mono），未锁 commit | TypeScript，精简可复用内核 + RPC + CLI | 22 文件 / 3136 行；101 测试（15 文件）；14 demo；快照 191 行 |
| DeepAgents | deepagents==0.7.37 / langchain 1.7.1 / langgraph 1.3.5 | Python，SDK 中间件栈框架 | 16 demo + 1 capstone；17 快照；63 pytest（5 文件） |
| DSH / Cordis | `@deepseek-ai/dsh` 0.3.0-rc.4 系列，未锁 commit | TypeScript，插件化内核 | 16 demo + 1 capstone；49 测试；17 快照 |
| OpenCode | `sst/opencode`，Bun 1.3 monorepo，未锁 commit | TypeScript，CLI / SDK 双形态 | 31 案例；31 快照；12 文件 95 断言 |
| DeerFlow | `bytedance/deer-flow@8466bb9ec06b518a254625ec0c9268ad8aea7ceb`（2.3.0-dev） | Python ≥ 3.12，Harness + 可部署平台 | 32 demo；32 快照；13 文件 123 用例 / 452 断言 |
| Codex CLI | `openai/codex@6d81c1ff938eb52a6984cbe0e7f5de7938a2c6c2` | Rust，终端编码 CLI | 32 案例；32 快照；12 文件 115 断言 |
| Hermes | `NousResearch/hermes-agent@9286307440b6863055f4bba3e2e643b0f7beead5` | Python，长驻运行时 | 32 案例；32 快照；345 用例（23 文件） |

## 六、规模与校验数字

- 27 章正文（不含表格）汉字 7.9 万；全部源稿（含前言、篇首、附录）汉字 11.7 万。
- Word：203 页（含 10 页目录），38 个一级标题 = 前言 + 6 篇首 + 27 章 + 4 附录，27 张七行对照表，27 张插图，正文汉字约 10.4 万（不含表格）。
- 校验脚本 `python _work/check_source.py`：27 章 bad=0（七节齐全、表行 7 且顺序正确、字数达标、图存在、出处行在、无代码块）。

## 七、重建链路

```powershell
cd D:\日常办公\harness-tutorial\harness_comparison_tutorial
python _work\check_source.py                     # 27 章硬规则校验
python _work\export_figures.py                   # 从 harness_atlas.html 导出 27 张 assets\fig_x-y.png
python _work\build_appendix_d.py                 # 从 27 章抽取附录 D
python _work\build_word.py                       # 由 source\*.md 生成 docx
pwsh -NoProfile -File _work\word_polish.ps1      # 可选：用本机 Word 更新目录域、统计页数、导出校样 PDF
```

- `_work\facts\*.md`：7 张事实卡（每份 24 节，来自七份已交付教程原文），全书数字与字段名的唯一事实源。
- `_work\facts\pack\pack_00..23.md`：按节横向拼接的七样本素材；`matrix_digest.md` 是 20 组成速览。

## 八、事实口径规则

- 全部事实来自配套的七份教程及其锁定基线；教程未涉及的写“教程未涉及”，不用通用知识补。
- 文档口径与源码口径冲突时两写，以源码为准；全书 44 条冲突汇总在附录 C。
- 教学内核（mini）与真实源码口径分开写；“教学版未实现”指教学内核的边界，不是真实项目缺这项能力。

## 九、评审记录（debate/）

- Round 1：`round1_questions.md`（30 主问 + 10 条体检）→ `round1_answers.md` → `round1_review.md`（打分 + 体检 + P0/P1/P2 清单）→ `round1_rebuttal.md` → `round1_verdict.md`
- Round 2：`round2_questions.md` → `round2_answers.md` → `round2_review.md`
- 验收：`final_acceptance.md`

评审发现的问题已全部落回 `source/` 与 `docs/`，改动后重新过校验、重导图、重建 Word。