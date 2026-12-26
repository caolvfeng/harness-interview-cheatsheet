# LangGraph 工程化教程（基于真实 langgraph 1.3.6 与 mini_langgraph）

以 `langgraph 1.3.6` + `langchain-core 1.9.6` 为真实侧基线（只读源码来自 PyPI 安装包），配一个零第三方依赖的教学内核 `mini_langgraph`（11 个 `.py` / 2,194 行），用 32 个离线 demo 讲清图编排运行时、checkpoint 持久化、RAG 图模式、Agent / 多代理编排与工程化。

**基线**：`langgraph 1.3.6`、`langchain-core 1.9.6`、`langgraph-checkpoint 4.4.2`、`langgraph-prebuilt 1.2.0`、`langgraph-sdk 0.4.17`（Windows 工程 `.venv` 锁定版本）。

## 讲义

`LangGraph_工程化教程_基于真实langgraph与mini_langgraph源码.md`

- 结构：第零篇 前置课（4 节）+ 六篇 31 章 + 附录 A–E
- 六篇：① 运行时内核（第 1–5 章）② 持久化与人机协同（第 6–10 章）③ RAG 图模式（第 11–16 章）④ Agent 与多代理编排（第 17–21 章）⑤ 工程化（第 22–27 章）⑥ 综合与求职（第 28–31 章）
- 每章五段式：本章目标与前置 → 术语卡 → 真实源码逐段讲解 → 动手验证 → 自测题与答案

## 目录结构

```text
langgraph_tutorial/
├── LangGraph_工程化教程_基于真实langgraph与mini_langgraph源码.md
├── mini_langgraph/      # 教学内核：11 个模块 / 2,194 行（errors / types / channels / messages / graph / checkpointer / store / prebuilt / tools / config）
├── demos/               # 32 个离线案例（prelude_01–02 + demo_01..30）+ _support.py + run_all.py
├── tests/               # 11 个 unittest 文件 / 233 条
├── outputs/expected/    # 32 份确定性输出快照
└── README.md
```

## 快速开始

```powershell
cd rag_tutorials\langgraph_tutorial
python -m unittest discover -s tests -t .    # 纯标准库即可：233 tests OK（skipped=1）
pip install "langgraph==1.3.6" "langchain-core==1.9.6"   # 跑 demo 快照前必装
python demos\run_all.py --check              # 全部 32 个案例与快照比对
python demos\run_all.py --check --only demo_07
```

依赖说明：

- `tests` 可纯标准库运行：`Ran 233 tests ... OK (skipped=1)`（skip 为 mini 单节点多 interrupt 的 resume 对齐受限，已标注「待确认」）
- `demos` 的快照含「真实 langgraph 1.3.6 对照」段落；未安装 `langgraph==1.3.6` + `langchain-core==1.9.6` 时该段落显示「real: 不可用」，`--check` 不通过

## 已验证结果

- Windows（Python 3.13.16 + langgraph 1.3.6）：demos `32 通过 / 0 失败`；tests `233 OK (skipped=1)`
- 无 langgraph 环境（纯标准库）：tests `233 OK (skipped=1)`；demos `0 通过 / 32 失败`（仅真实对照段落差异，mini 侧输出一致）

## 已知边界

- mini 与 1.3.6 共 23 条已知差异（checkpoint 条数 2 vs 3、task/checkpoint id 格式、debug step 从 0 vs 从 1、messages 流 ValueError、store 拒非 dict、未知工具文案后缀、子图不共享 checkpointer 等），讲义对应章节逐条标注「mini 简化」。
- 不同 langgraph 小版本的对照输出可能不同（例如 1.2.14 下有 2 条真实侧版本差异）；本教程以 `1.3.6` 为基准。