# Hermes Agent 工程化教程：基于真实 hermes-agent 与 mini_hermes 源码

面向 Agent 算法工程师 / Agent 产品经理求职的机制级教程。以 `NousResearch/hermes-agent` 真实源码为基线，配套一个纯 Python、零第三方依赖、离线可复现的 `mini_hermes` 教学内核，以及 32 个可运行案例、32 份确定性快照、345 个 unittest 用例。

教程主线是 Hermes 的五大特色：**学习闭环**（有界记忆 + FTS5 检索 + 自写技能 + Curator + 轨迹导出）、**Gateway 常驻**（25+ 平台适配器）、**Cron 一等公民**、**模型中立 + 多执行后端**（三种 API 模式 / 7 种终端后端）、**为长驻与缓存设计**（三层 prompt 冻结、有界快照、可中断、独立预算）。

- 讲义：`Hermes_Agent_工程化教程_基于真实hermes-agent与mini_hermes源码.md`（第零篇 4 节前置课 + 六篇 31 章 + 附录 A–E）

## 基线事实

- 真实仓库：`NousResearch/hermes-agent`（main），锁定 commit `9286307440b6863055f4bba3e2e643b0f7beead5`（2026-12-24，`fix(desktop-rig): keep scripted steps alongside cache and fan-out scenarios`）
- 教学内核：`mini_hermes` = 21 个模块 + `__init__.py`，约 3 900 行，**零第三方依赖**（`sqlite3` 自带 FTS5）
- 口径约定：基线以锁定 commit 为准；官方文档与源码冲突时以源码为准，讲义写「文档口径：…；锁定源码口径：…」；`mini_hermes` 与真实源码有差距处讲义明确标注「mini 版简化」（三 API 模式用字典模拟 wire、浏览器用假 CDP、后端用假容器）

## 目录结构

```text
mini_hermes/     纯 Python 离线教学内核（22 个文件）：config / message / provider / prompt / compaction / memory / session / skills / curator / trajectory / registry / execution / approval / plugins / subagent / gateway / cron / persona / callbacks 等
demos/           32 个案例（prelude 2 + demo_01..30）+ run_all.py 与 _support.py
outputs/expected/ 32 份确定性输出快照
tests/           23 个 unittest 测试文件（345 个用例）
```

## 快速开始

环境：Python 3.12+（实测 3.13.16），只用标准库。

```powershell
python demos\run_all.py --check             # 32 个案例快照校验（实测约 10–20 秒）
python -m unittest discover -s tests -q     # 345 个用例 OK
python demos\demo_01_five_entries.py        # 单独运行某个案例
```