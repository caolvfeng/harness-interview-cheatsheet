# WeKnora 工程化教程（基于真实 WeKnora 与 mini_weknora）

以 `Tencent/WeKnora` 真实源码为基线，配一个纯 Python 教学内核 `mini_weknora`（21 个 `.py` / 3,848 行，零第三方依赖），用 32 个离线 demo 讲清平台与摄取、三种检索模式、Agent 与工具、工程化治理与评测。

**基线**：`Tencent/WeKnora` main commit `97f5362a8b4ab3fa6dbe0856c5fd9cce91311b05`（2026-12-25），`VERSION` = 0.9.3，MIT 附第三方例外。实测规模：`internal/` 3,700 个 `.go` / 909,341 行、`cmd/` 19 个 / 2,602 行、`docreader/` 135 个 `.py` / 28,680 行、`mcp-server/` 26 个 `.py` / 3,745 行、`frontend/src/` 1,023 个 `.ts/.vue` / 350,392 行、`migrations/versioned` 148 up + 148 down、`docker-compose.yml` 24 services。真实侧是 Go 服务 + Python docreader，不可 import → 双轨：**真实源码只读锚点（讲义内嵌片段）+ 纯 Python `mini_weknora` 离线镜像**。

## 讲义

`WeKnora_工程化教程_基于真实WeKnora与mini_weknora源码.md`

- 结构：第零篇 前置课（4 节）+ 六篇 30 章 + 附录 A–E
- 六篇：① 平台与摄取（第 1–7 章）② 检索与三种模式（第 8–15 章）③ Agent 与工具（第 16–19 章）④ 工程化与治理（第 20–25 章）⑤ 评测与综合（第 26–29 章）⑥ 求职（第 30 章）
- 每章五段式：本章目标与前置 → 术语卡 → 真实源码逐段讲解 → 动手验证 → 自测题与答案

## 目录结构

```text
weknora_tutorial/
├── WeKnora_工程化教程_基于真实WeKnora与mini_weknora源码.md
├── mini_weknora/        # 教学内核：21 个 .py / 3,848 行（errors / entities / store / rbac / crypto / security / docreader / chunker / embedding / index / catalog / retrieval / dialog / agent / wiki / datasource / tasks / governance / channels / evalmetrics）
├── demos/               # 32 个离线案例（prelude_01–02 + demo_01..30）+ _support.py + run_all.py
├── tests/               # 13 个 unittest 文件 / 292 条
├── outputs/expected/    # 32 份确定性输出快照
└── README.md
```

## 快速开始

```powershell
cd rag_tutorials\weknora_tutorial
python demos\run_all.py --check                      # 全部 32 个案例与快照比对（纯标准库）
python demos\run_all.py --check --only demo_05
python -m unittest discover -s tests -t .            # 292 条单元测试
```

实测（纯标准库，无需安装任何第三方包）：demos `32 通过 / 0 失败`；tests `Ran 292 tests ... OK`。

## 已知边界

- 真实 WeKnora 是 Go 服务 + Python docreader + 前端，不可直接 import；本教程真实侧只读不改，运行输出一律来自 `mini_weknora` 与 `demos`，快照只记 mini 实测输出。
- 典型易错口径（讲义均按基线源码核实，不按文档站口径）：检索阈值有两套（`config.yaml` 0.2/0.3/30/30 vs 代码 fallback 0.15/0.2/50/10）；引用句柄协议是 `chunk://N` 而非 `[1]`；Agent 步数三值 20/10/-1（0 不是无限）；评测真实侧只有检索 6 项 + 生成 6 项，且结果存内存不落库；MCP 端点 12 个工具固定 Viewer；RBAC 有租户与组织两套正交角色体系。
- mini 相对真实侧的简化：内存仓储 vs GORM/PostgreSQL + ParadeDB、哈希向量 vs embedding 服务、`ScriptedBrain` vs 真实 LLM、HMAC+CTR 教学封装 vs AES-256-GCM、无 SSE 流式、无真实沙箱进程等，逐条在讲义对应章节标注为「mini 简化」。