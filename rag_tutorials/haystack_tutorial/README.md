# Haystack 工程化教程（基于真实 haystack 3.6.0 与 mini_haystack）

以 deepset-ai/haystack `v3.6.0` 真实源码为基线，配一个纯 Python 教学内核 `mini_haystack`（23 个 `.py` / 4,956 行，除 `jinja2` 外无第三方依赖），用 32 个离线 demo 逐层拆开 Haystack 的 Pipeline / Component 骨架与 RAG 管线。

**基线**：`deepset-ai/haystack` tag `v3.6.0`，commit `33e663dc342e65677b3c65bd385bdc94e2841733`。

## 讲义

`Haystack_工程化教程_基于真实haystack与mini_haystack源码.md`

- 结构：第零篇 前置课（4 节）+ 六篇 31 章 + 附录 A–E
- 六篇：① 数据与组件骨架 ② 管线执行引擎 ③ 检索与重排 ④ 生成与回答 ⑤ 评测与生产化 ⑥ 收尾
- 每章五段式：本章目标与前置 → 术语卡 → 真实源码逐段讲解 → 动手验证 → 自测题与答案

## 目录结构

```text
haystack_tutorial/
├── Haystack_工程化教程_基于真实haystack与mini_haystack源码.md
├── mini_haystack/       # 教学内核：23 个 .py / 4,956 行，与 haystack 3.x 包结构对应
├── demos/               # 32 个离线案例（prelude_01–02 + demo_01..30）+ _support.py + run_all.py
├── tests/               # 10 个 unittest 文件 / 200 条（含真实侧对照）
├── outputs/expected/    # 32 份确定性输出快照
└── README.md
```

## 快速开始

```powershell
cd rag_tutorials\haystack_tutorial
pip install jinja2 haystack-ai==3.6.0                        # jinja2: 导入 mini_haystack 必需；haystack-ai: demo 快照含真实侧对照
python demos\run_all.py --check                              # 全部 32 个案例与快照比对
python demos\run_all.py --check demo_05                      # 只跑单个案例（位置参数，不支持 --only）
python -m unittest discover -s tests -t .                    # 200 条单元测试
```

依赖说明：

- `jinja2` 为**导入 `mini_haystack` 的必需依赖**：`mini_haystack/__init__.py` 会导入 `builders.py`（`PromptBuilder` 模板渲染），缺它会报 `ModuleNotFoundError: No module named 'jinja2'`；缺它时 demos 与 tests 都会在 import 阶段失败
- `haystack-ai==3.6.0` 为 **demos 快照对照的必需依赖**：`outputs/expected` 快照含「真实侧对照（haystack 3.6.0）」段落，缺包时 demo 对照不通过（0/32）
- 实测（Python 3.13 + `jinja2` + `haystack-ai==3.6.0`）：demos `32 通过 / 0 失败`；tests `Ran 200 tests OK`
- `demos/run_all.py` 若发现当前解释器导入不到 `haystack` 且工程内有 `.venv\Scripts\python.exe`，会自动切到 `.venv` 解释器再跑

## 已知边界

- 文档站存在 2.27 与 3.x 两套冲突口径（`Pipeline.connect` 语义、`Document` 字段、Agent 位置等）；本教程一律以 `v3.6.0` tag 源码为准。
- 3.6.0 中 `haystack/components/tools` 为空、无 `ToolInvoker`；工具类在 `haystack.tools`（`Tool` / `@tool` / `Toolset` / `ComponentTool` / `PipelineTool` / `AgentTool` / `SearchableToolset`）。
- 真实 `Pipeline.add_component()` 不接受 Pipeline；嵌套唯一官方机制是 `SuperComponent`。
- 可选依赖 trafilatura / markdown_it / pypdf / pandas / nltk / tiktoken 未安装；mini 与 demo 只覆盖纯依赖组件，无网络、无 LLM API。
- mini 与真实的已知口径差异（如超步数抛错 vs 返回 `max_agent_steps`、`loads` 后内存 store 为空）在讲义对应章节标注为「mini 简化」。