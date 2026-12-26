# 前言：为什么值得精读 WeKnora

## 教程定位与读者

这本教程讲的是 Tencent 开源的 WeKnora：一套以知识运营为核心的企业级知识库平台，覆盖从文档与数据源接入、异步解析分块、向量化入库、多路检索、混合融合与重排、带引用的可信回答，到 RAG 问答、ReAct Agent、Wiki 知识生成与维护、MCP 接入、沙箱执行、多租户权限、审计凭据、异步可观测、渠道分发与评测复盘的完整链路。教程面向准备 Agent 算法工程师与 Agent 产品经理岗位求职的工程师，目标是把 WeKnora 讲到机制级：一份制度文档经队列认领、解析、分块、嵌入、索引后以什么形态落库；检索时关键词臂与向量臂如何并行、RRF 与重排如何介入、阈值与证据不足如何决定拒答；答案里的 `chunk://` 句柄如何反向定位回具体分块；ReAct 循环如何在步数上限、无新证据与工具审批处收口；Wiki 如何从分块中抽取实体、概念与关系并沉淀成相互链接的页面；多租户隔离、凭据加密、审计留痕、提示注入与 Wiki 污染防护分别落在哪一层。

对企业内部知识场景，尤其是制度、流程、报价、供应商、材料选型这类私有资料密集的业务，平台型 RAG 产品要解决的核心矛盾是：模型本身只掌握训练快照内的通用知识，看不到企业私有文档，也无法在制度更新、材料涨价、新供应商入库之后自动补全事实。RAG 的做法是先从外部知识库检索相关片段作为参考材料，再连同问题交给模型组织答案，把模型从凭记忆作答变成凭证据作答。但 RAG 问答只是表象，平台型产品真正的工作量在问答之外：文档从哪里接进来、增量如何同步、解析与分块出错如何沿链路放大、引用如何可回溯、知识如何沉淀成可维护的 Wiki、跨部门跨租户如何隔离、模型与向量引擎如何替换、效果如何度量。WeKnora 与一般演示型 RAG 项目的差别，也正是在这些平台化与运营化的组成上。

它不是一份按接口签名罗列参数的 API 手册。面试中真正拉开差距的问题，从来不是“某个模型配置接口接收哪些字段”，而是“一份解析失败的文档在重试与租约回收上如何闭环”“父子块命中后父块如何回查上下文、父块为什么不写向量索引”“连接器增量游标越过失败条目后靠什么补同步”“混合检索两路分数量纲不同，融合前怎么归一”“引用句柄在历史答案里只作导航、不作当前证据，这条边界在哪里”“分块器、解析引擎、嵌入器、向量库、渠道适配器这些扩展点在代码里靠什么注册表挂上”。本书所有结论都落到字段名、默认值、枚举取值、异常类型与失败路径上，不写科普式的泛泛描述。

读者前置基础假设：具备 Python 基础语法与类型注解概念，写过函数、字典与类，了解 RAG 的基本流程（先检索证据再交给模型生成），不需要预先读过 WeKnora 官方文档，也不需要有 Go 语言工程经验。真实服务端以 Go 为主写成，正文引用 Go 源码锚点时，读者可以借助目录职责、结构体字段名与注释读懂契约；可运行部分全部用纯 Python 标准库写成，语言层不构成门槛。本书不讲解大模型预训练与提示词工程总论，也不替代官方 HTTP API 参考；涉及外部模型、在线重排服务、向量库与文档解析服务的部分，均以离线脚本化模型与内存实现替代，保证教学环境自洽，不出现真实企业数据、真实车型与真实供应商。

## 为什么学 WeKnora：知识平台与 RAG 问答的差别

理解 WeKnora 之前，先要把“知识平台”和“RAG 问答”这两件事分开。很多团队把 RAG 理解成一条链路：上传文档、切块、嵌入、检索、拼 prompt、生成答案。这条链路回答的是“这一篇文档能不能被问到”，关注点是单次问答的命中率。WeKnora 这类知识平台关心的是更靠后的一层：一批持续更新的私有资料，如何在组织内被持续接入、结构化、沉淀、复用、治理与分发。

两者的差别可以沿四个方向展开。第一是摄取侧：平台要对接飞书、Notion、语雀、钉钉、GitLab、IMA、RSS 等多类外部来源，处理增量同步、去重、删除传播、断点续传与定时调度，而不是只接受本地上传的文件。第二是建模侧：平台区分文档、FAQ、Wiki 三类知识库，区分文本块、父块、图片 OCR、图片描述、摘要、实体、关系、FAQ、表格摘要、Wiki 页面等多种分块类型，图片与表格有独立的语义建模，FAQ 有标准问、相似问、负问与答案策略。第三是沉淀侧：除了检索问答，平台还能把知识抽取成相互链接的 Wiki 页面，支持来源更新后的冲突检测、版本 diff 与回滚，让知识随着资料变化保持可维护，而不是每次问答都重新从原文找一遍。第四是治理侧：多租户与组织角色、凭据加密、审计留痕、工具审批、沙箱执行、提示注入与来源污染防护、渠道适配，这些是产品化之后绕不开的工程约束。

面试表达时，这条差别也是 WeKnora 与纯问答演示项目最容易被追问的地方：“你的系统除了问答，还管不管知识的接入、更新、沉淀和权限？”本教程第三篇之后的章节，正是沿 Agent 与工具、工程化与治理、评测与综合三条线，把平台化组成逐块拆开。

## 基线版本与三语言分层的实测事实

本教程所有真实源码结论锁定在 Tencent/WeKnora 仓库 main 分支，commit 为 `97f5362a8b4ab3fa6dbe0856c5fd9cce91311b05`，时间戳 2026-12-25 16:06:51 +0800，提交信息为“docs(website): restore full product screenshots for the v0.9.3 release gallery”，`VERSION` 文件取值 `0.9.3`，`go.mod` 首行为 `module github.com/Tencent/WeKnora`，`go 1.26.0`。许可证为 MIT 附第三方例外：LICENSE 注明 MIT 例外于下方列出的第三方组件，其中含 Apache-2.0 组件清单，不能简单写成纯 MIT。源码行号、枚举取值、默认值与错误文案均以该 commit 的只读副本为准，不随上游小版本漂移；升级版本时应先更新只读源码、行号索引与全部快照，再同步正文。

需要首先纠正一个常见口径：WeKnora 不是“纯 Go 产品”，也不是“Python 产品”，而是三语言分层的工程。实测规模如下，数字均来自只读副本上的文件统计，正文引用时以此为准：

- Go 服务端：`internal/` 下 3700 个 `.go` 文件、909,341 行，其中非测试文件 1572 个、`*_test.go` 2128 个；`cmd/` 19 个 `.go` 文件、2,602 行，服务端主入口为 `cmd/server/main.go`。
- Python 解析服务：`docreader/` 135 个 `.py` 文件、28,680 行，是通过 gRPC 对外提供解析能力的独立服务；`mcp-server/` 另有 26 个 `.py` 文件、3,745 行，属于 README 已标注 deprecated 的旧形态 MCP 服务端，现行内置 MCP 走 Go 侧 `/mcp/<endpoint_id>`。
- Vue 3 前端：`frontend/src/` 1023 个 `.ts`/`.vue` 文件、350,392 行，本教程不计入精读范围，只做目录结构引用，不标前端行号。
- 其余 Go 代码：`cli/` 306 个 `.go`、`client/` 72 个 `.go`，分别是命令行客户端与 SDK 型客户端；另有 `migrations/` 下 mysql、paradedb、sqlite、versioned 四套迁移，其中 versioned 迁移为 148 个 up 与 148 个 down；`docker/` 53 个部署文件（4 个 Dockerfile、启动脚本、浏览器策略与配置等，不含 Compose 片段），根目录 `docker-compose.yml` 实测 24 个 service、16 个 volume、2 个 network。
- 扩展点实测规模：模型提供商目录 31 家（`internal/models/providers/` 30 个具名适配器加 generic 兜底，文件数不等于厂商数）；数据源连接器落地目录 11 个（类型常量共 20 个，其中 GitHub、GoogleDrive、OneDrive、WebCrawler、Slack、IMAP 六类为未实现占位）；IM 渠道适配器目录 9 个（平台常量 10 个，lark 复用 feishu 适配器只换 host 与租户）；向量引擎常量 11 个，其中仅 7 个可入库注册（ES、OpenSearch、Qdrant、Milvus、Weaviate、Doris、腾讯云 VectorDB，Postgres/SQLite 走环境变量 store 路径）；对象存储后端 8 种（local、minio、cos、tos、s3、oss、ks3、obs）；现行 Go 内置 MCP 暴露 12 个工具（9 读加 add/update/delete 3 写），Python `mcp-server/` 为 deprecated 旧形态。

主要 Go 包的职责可先记一张地图：`internal/handler` 做 HTTP 参数绑定与权限校验，`internal/application/service` 做业务编排（异步任务编排、模型调用、检索组装、Agent 循环），`internal/application/repository` 做持久化读写（GORM/SQL/向量库直连），`internal/types` 是领域对象与枚举，`internal/datasource` 是连接器与同步调度，`internal/infrastructure/chunker` 是分块器，`internal/models` 是模型目录、提供商适配、嵌入与重排，`internal/application/repository/retriever` 是检索后端实现，`internal/agent` 是 Agent 编排，`internal/mcpserver` 与 `internal/mcp` 是 MCP 接入，`internal/im` 是渠道适配器。分层实测厚度：非测试 Go 中 handler 125 个、application/service 302 个、application/repository 120 个。

运行环境上，真实服务需要 PostgreSQL 或 ParadeDB、Redis、对象存储、DocReader 解析服务与大模型配合。本教程不启动真实服务，也不要求读者在本机拉起这套外部依赖；真实侧只读源码锚点用于核对契约，可运行部分全部落在工程内的教学内核。

## 双轨读法：真实源码锚点与 mini 镜像

教程里反复出现“真实侧”和“mini 侧”两个词，口径如下。真实侧是只读副本中的 Go 服务源码、Python DocReader 服务、迁移 SQL、Compose 片段与配置文件，用途是核对真实 API 契约、字段、枚举取值、默认值与工程化处理；它在本教程环境里不可运行，不能被 import，也不产生可复现的运行输出。mini 侧是工程内的 `mini_weknora` 教学内核，纯 Python 3.12 标准库、零第三方依赖，用途是用最小代码看清摄取、解析、分块、索引、检索、问答、Agent、Wiki、治理与评测各组成的最小骨架。两侧分工原则是内核语义对齐、工程厚度裁剪：队列认领与租约回收、状态机非法转换、分块窗口与重叠、向量与倒排写入、混合检索融合、阈值拒答、引用句柄、工具循环上限这些主线行为在两侧逐项对照；真实侧成百上千行的容错、序列化、分布式并发、远程调用与多后端适配，在 mini 里用最小实现替代。

由此带来一条硬约束：**没有可 import 的真实运行侧，快照只记录 mini 的实测输出**。正文对比真实侧时，写法是“真实源码中的做法见 `internal/...`”，不编造“真实侧运行结果为某段文案”；快照中出现的异常都是有意演示的失败路径，不是内核缺陷。mini 的已知简化项在对应章节如实写明，不冒充真实产品行为。

| 侧 | 指代 | 用途 | 边界 |
| --- | --- | --- | --- |
| 真实侧 | 只读副本中的 Go 服务、Python DocReader、迁移 SQL 与配置 | 核对真实 API 契约、字段、枚举取值、默认值与工程化处理 | 本教程环境不可运行，不能 import，不产生可复现输出 |
| mini 侧 | 工程内 `mini_weknora` 教学内核 | 看清摄取、解析、分块、索引、检索、问答、Agent、Wiki、治理与评测的最小骨架 | 单进程内存仓储、内存索引、哈希向量、词表抽取、脚本化模型 |
| 偏差登记 | `docs/mini_deltas.md` 与 `_work/KERNEL_NOTES.md` | 记录有意裁剪的简化项与待核事项 | 正文标注为 mini 简化或 mini 偏差，不冒充产品行为 |

阅读时还要注意两条容易混淆的边界：一是真实侧的 Go 包与 mini 侧的 Python 文件只在职责与契约上对应，类名、字段名、错误文案不必逐字相同；二是 mini 的快照输出不能用来反推真实产品的运行结果，真实侧的行为结论必须能在只读源码里找到锚点支撑。

## mini_weknora 是什么、不是什么

`mini_weknora` 是产品机制的可运行镜像，不是 WeKnora 的精简版分发。它当前 21 个 Python 文件、合计约 3848 行，`__version__ = "0.1.0"`，覆盖全书 30 章对应的领域实体、仓储、连接器、任务队列、解析、分块、嵌入、混合索引、检索、对话、Agent、Wiki、治理、渠道、评测等模块。它能跑通从制度文档摄取、入库、RAG 问答、ReAct 工具调用到 Wiki 生成的完整闭环，所有时间与 ID 生成都是确定性的，保证快照跨机一致。

它不是什么，需要逐条说清。第一，它不是真实服务端：没有 HTTP 层、没有数据库表、没有 Redis 与队列，业务实体放在内存 dict 里按租户隔离。第二，它的向量是词哈希分桶的确定性嵌入，无语义相似度，检索可跑但结果不可外推到真实嵌入模型。第三，它的 Agent 决策由脚本化决策器驱动，不产生真实 LLM 推理，只演示多步循环、工具失败观察、无新证据收口与工具调用契约。第四，它的加密是教学封装，复用“32 字节密钥 + nonce + tag + AAD”的契约形态，但不是真实 AES-GCM，不可用于生产。第五，它的 Wiki 抽取是标题词与共现，不是 NER 模型；它的评测指标是简化版 BLEU/ROUGE-L 与词项覆盖代理，不是第三方库或 NLI 判断。第六，数据源是伪连接器，不访问真实 HTTP API；渠道适配器不做 webhook 解密与卡片消息；沙箱后端不 spawn 子进程。

这些裁剪的完整清单与待核事项登记在 `_work/KERNEL_NOTES.md`，正文涉及具体机制时会在对应章节标注“mini 简化”。

## 全书结构：章节地图

全书由前言、第零篇前置课、六篇共 30 章正文与附录 A 到 E 组成。

第零篇前置课共 4 节：0.1 仓库、0.x 版本与多语言读法；0.2 Go 服务加 Python gRPC 的最小直觉；0.3 RAG 十二个组成与 WeKnora 映射；0.4 一份文档进入后的三种去向。这一部分先建立目录地图、跨语言调用直觉、RAG 组成全景与最小闭环直觉，不展开 API 细节。

第一篇平台与摄取，第 1 到 7 章：平台架构与领域对象、数据源与连接器、上传与异步链路、DocReader 解析服务、分块与知识建模、索引与存储、模型与嵌入。这一篇回答“一份文档进入系统后，经过哪些表、哪些队列、哪些组件，最终以什么形态落到检索存储里”。

第二篇检索与三种模式，第 8 到 15 章：查询链路、混合检索与融合、引用与可信回答、RAG 问答模式、ReAct Agent 模式、Wiki 生成、Wiki 维护、三模式共用底座。这一篇回答“一个问题如何变成检索请求，证据如何排序交付，答案如何挂回出处，RAG、Agent、Wiki 三种编排共用哪些底座、差异又在哪里”。

第三篇 Agent 与工具，第 16 到 19 章：MCP 接入、沙箱执行、工具与技能、长期记忆。这一篇回答“Agent 能调用哪些外部能力，工具作用域与审批如何约束，记忆与知识库的边界在哪里”。

第四篇工程化与治理，第 20 到 25 章：多租户与 RBAC、审计与凭据、异步与可观测、渠道适配、部署与扩展、安全边界。这一篇回答“产品化之后，隔离、调度、配置、观测、安全与部署分别靠哪些机制落地”。

第五篇评测与综合，第 26 到 29 章：检索与 Wiki 质量、端到端评测、综合案例、横向对比。这一篇回答“如何用指标度量检索、生成与 Wiki 质量，跨租户综合案例如何串起全链路，WeKnora 与 RAGFlow、Dify、LlamaIndex 在边界上有何异同”。

第六篇求职，第 30 章：对比要点与求职表达，讲清“知识平台”与“RAG 问答”的差别，以及项目里如何体现治理与运营。

附录 A 环境与版本锁定，附录 B mini_weknora API 速查，附录 C 32 个 demo 与 30 章对照表，附录 D 错误与异常速查表，附录 E 术语中英对照与延伸阅读。

章节之间存在明确的依赖顺序：第一篇讲清文档如何进入系统，后续检索与问答才有对象可查；第二篇讲清证据如何取出，第三篇 Agent 才有材料可依据；第四篇平台工程把前三篇机制放到多租户、可观测与安全约束下运行；第五篇用评测与综合案例检验前四篇理解；第六篇把全部机制收拢成可对外讲述的面试材料。

## 怎么跑：命令与环境

全部案例离线可复现，不依赖任何在线大模型或外部服务。工程根目录下，Windows 目标环境使用 `.venv` 虚拟环境，Python 3.14.0，唯一第三方包是用于构建 Word 讲义的 python-docx。批量跑案例用 `.\.venv\Scripts\python.exe demos\run_all.py --check`，单案例用 `--only <stem>`，例如 `.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_07`；刷新快照用 `--update`。单元测试用 `python -m unittest discover -s tests -t .`。VM 复核环境用 `python3` 直接执行同一路径。

讲义结构与 include 指令另有两条自检链路。include 校验通过环境变量 `WEKNORA_SRC_ROOT` 指向只读源码副本，在工程根目录执行 `python3 word/check_includes.py word/content/00_intro.md word/content/00a_p0.md word/content/01_p1.md`，要求零错误；讲义结构核验执行 `python3 scripts/verify_manuscript.py`，关注本批次各文件的章节五段式、自测题答案与汉字统计行。快照可复现的保障是输出归一化与确定性：demo 不打印当前时间、UUID、内存地址与集合无序迭代；向量用确定性哈希嵌入，模型用脚本化规则模型，不接随机数与联网请求。

## 学习路线建议

建议按“先闭环、再分层、后治理”的顺序推进。第一遍先跑通两个前置 demo 与第一篇的摄取链路，建立一份文档从上传到入库的完整直觉；第二遍沿第二篇检索链路，理解证据如何取出、排序、挂回引用，再对照第三篇看 Agent 如何在这套检索底座上加工具循环。第三篇与第四篇是平台化厚度的主要来源，建议结合真实源码锚点逐段读契约与失败路径，不要只记结论。第五篇评测部分注意口径边界：检索与生成指标有真实侧锚点，Agent 类指标在真实代码中没有对应实现，本书的 Agent 指标来自 mini 镜像与人工抽检口径；评测结果在真实侧存于进程内内存结构，不落库，重启丢失，这是现状限制而非设计建议。

对算法方向的读者，教程侧重字段级契约、状态流转、检索排序、引用闭环与失败路径，能回答“这个机制在什么条件下触发、出错时返回什么、为什么这样设计”；对产品方向的读者，侧重各组成解决什么业务问题、适用场景与边界、平台化能力的代价，能把一个知识问答需求映射到知识库、连接器、检索策略与权限模型。两条线在同一套章节里交汇：算法方向读源码与异常，产品方向读职责与边界，附录术语表与对照表可按岗位需要取舍。

## 口径边界与诚实声明

本教程在数字与事实纪律上有几条明确边界，写作与复习时都应遵守。

第一，真实侧数字必须可追溯。讲义里出现的每个文件数、行数、常量、默认值、阈值、工具数、provider 数、service 数，都能在源码锚点清单、内核笔记或快照三者之一找到出处；找不到出处的数字不写。快照里的 mini 实测数字与真实源码数字分开陈述，不混在同一句里当成同一来源。

第二，不编造真实侧运行结果。真实服务在本教程环境不可运行，正文只描述源码中的字段、默认分支、枚举与失败路径，不写“真实侧运行输出为某段文案”。

第三，评测口径如实写明。真实侧评测指标分检索 6 项（precision、recall、ndcg3、ndcg10、mrr、map）与生成 6 项（bleu1、bleu2、bleu4、rouge1、rouge2、rouge_l）；真实代码没有 Agent 评测指标，工具成功率、任务完成率、轨迹打分、faithfulness 等均无对应实现。评测结果存进程内内存 map，不落库。第 26、27 章会把这两条限制单独讲清。

第四，mini 简化不冒充产品行为。教学语料为虚构的制度文档，共 6 篇，覆盖差旅、采购、信息安全、考勤休假、供应商准入、研发立项场景；所有金额、比例、部门与系统名均为教学虚构，不对应真实企业数据。这与成本工程场景的保密要求一致：教学工程内不出现需要内网私有化部署的真实业务数据。

# 第零篇 前置课：读懂 WeKnora 之前的知识

前置课解决四个问题：这份三语言分层的仓库怎么读，Go 服务与 Python gRPC 解析服务之间的契约边界在哪里，RAG 的十二个组成在 WeKnora 全栈上分别落在哪一层，一份制度文档进入系统后会走向 RAG 问答、ReAct Agent、Wiki 生成三种中的哪些去向。读完本节应能在真实源码中按目录职责定位任意被引用的包，在 mini 侧看清解析、分块、索引、检索各模块的最小骨架，并独立跑通两个前置 demo。前置课不展开 API 细节，只为正文建立目录地图、跨语言直觉、组成全景与最小闭环；正文中出现的每个对象，都可以在 0.1 的对照表中找到真实侧与 mini 侧的位置。

## 0.1 仓库、0.x 版本与多语言读法

### 0.1.1 基线 commit、版本号与许可证口径

本教程所有真实源码结论锁定在 Tencent/WeKnora 仓库 main 分支，commit 为 `97f5362a8b4ab3fa6dbe0856c5fd9cce91311b05`，提交信息为“docs(website): restore full product screenshots for the v0.9.3 release gallery”，`VERSION` 文件取值 `0.9.3`。`go.mod` 首行 `module github.com/Tencent/WeKnora`，第二行 `go 1.26.0`，服务端主入口 `cmd/server/main.go` 的包注释里标注 `@BasePath /api/v1`，也就是对外 HTTP 接口统一挂在 `/api/v1` 路由组下。

读源码时要先分清三类版本口径。一是产品版本，`VERSION` 与 helm Chart 的 appVersion 都是 v0.9.3，helm Chart 自身版本为 0.1.2；二是代码基线，正文所有行号、字段、枚举与错误文案都锚定在上述 commit，不随上游小版本漂移；三是许可证，LICENSE 注明 WeKnora 以 MIT 许可发布，但例外于下方列出的第三方组件，其中包含 Apache-2.0 组件清单，因此不能把它简单写成纯 MIT，二次分发时需要保留第三方例外清单。

下面这段真实源码来自服务端主入口文件头部，包注释同时给出了 API 标题、版本号与基础路径：

**`cmd/server/main.go · 第 1–12 行`（真实源码）**

```go
// Package main is the main package for the WeKnora server
// It contains the main function and the entry point for the server
//
// @title           WeKnora API
// @version         1.0
// @description     WeKnora 知识库管理系统 API 文档
// @termsOfService  http://swagger.io/terms/
//
// @contact.name   WeKnora Github
// @contact.url    https://github.com/Tencent/WeKnora
//
// @BasePath  /api/v1
```

读这段要抓住两点：`main.go` 是服务端进程入口，真正的依赖装配在 `main` 函数内完成；`/api/v1` 这一基础路径在第 1 章讲路由注册表时还会回到。正文引用真实源码时，行号以只读副本当前 commit 为准，后续若升级基线，应先更新源码副本、行号索引与全部快照，再同步讲义。除了 `cmd/server`，`cmd/` 下还有桌面端、下载与向量迁移等次要入口，19 个 cmd `.go` 文件中服务端主入口只有 `cmd/server/main.go`，阅读时不必把次要入口当作主链路。

### 0.1.2 三语言分层实测规模

WeKnora 不是“纯 Go 产品”，也不是“Python 产品”，而是三语言分层工程。前置 demo `prelude_02_repo_map.py` 把仓库地图统计固化为离线常量，快照 `outputs/expected/prelude_02_repo_map.txt` 中的实测数字如下，正文引用时以此为准。

Go 服务端是主层：`internal/` 下 3700 个 `.go` 文件、909,341 行，其中非测试文件 1572 个、`*_test.go` 2128 个；`cmd/` 19 个 `.go` 文件、2,602 行。Python 一侧是独立的 DocReader 解析服务：`docreader/` 135 个 `.py` 文件、28,680 行，通过 gRPC 对外提供解析能力；`mcp-server/` 另有 26 个 `.py` 文件、3,745 行，属于 README 已标注 deprecated 的旧形态 MCP 服务端。前端是 Vue 3 工程：`frontend/src/` 1023 个 `.ts`/`.vue` 文件、350,392 行，本教程不计入精读范围，只做目录结构引用，不标前端行号。其余 Go 代码中，`cli/` 306 个 `.go`、`client/` 72 个 `.go`，分别是命令行客户端与 SDK 型客户端；`migrations/` 含 mysql、paradedb、sqlite、versioned 四套迁移，其中 versioned 迁移为 148 个 up 与 148 个 down；`docker/` 53 个部署文件（4 个 Dockerfile、启动脚本、浏览器策略与配置等，不含 Compose 片段），根目录 `docker-compose.yml` 实测 24 个 service、16 个 volume、2 个 network。

除了代码规模，快照还固化了几组注册清单口径，避免把 README 宣传与源码实测混在一起：模型 provider 31 家；数据源落地连接器目录 11 个、类型常量 20 个；IM 渠道适配器目录 9 个、平台常量 10 个（lark 复用 feishu 适配器，只换 API host 与租户）；向量引擎常量 11 个、后端实现目录 10 个；对象存储后端 8 种；网页搜索提供商常量 16 个；内置 MCP 现行形态是 Go 侧 12 个工具（9 读 + 3 写），Python 旧形态 34 个 `@mcp.tool()` 不计入现行目录。这些数字在对应章节还会逐项展开，前置课先建立总量直觉。

mini 侧的规模由同一个前置 demo 打印：`mini_weknora` 包共 21 个 Python 文件、合计 3848 行，`__version__ = "0.1.0"`，文件清单覆盖实体、仓储、连接器、任务、解析、分块、嵌入、索引、检索、对话、Agent、Wiki、治理、渠道、评测等模块。下面这段是 mini 包的模块文档头与版本号导出：

**`mini_weknora/__init__.py · 第 1–12 行`（mini 内核）**

```python
"""mini_weknora —— WeKnora 工程化教程的纯 Python 教学内核。

零第三方依赖（Python 3.12 标准库），确定性 ID 与固定错误文案；
真实机制对应关系见 ``_work/KERNEL_NOTES.md``，公开符号速查见 ``_work/KERNEL_API.md``。
"""

from __future__ import annotations

__version__ = "0.1.0"

# ---------------------------------------------------------------------------
# errors
```

对照真实与 mini 两侧可以先记一句分工：真实侧的厚度在分布式容错、持久化、多后端适配与远程调用，mini 侧只保留主线契约；快照里的 mini 数字是教学镜像的实测值，真实侧数字是源码统计值，两者不混在同一句里当作同一来源。

### 0.1.3 目录职责地图与读源码的顺序

面对近百万行 Go 代码，正确读法不是从第一个文件顺序翻到最后一个，而是先按目录职责建立地图，再带着具体问题下钻到具体包。主要 Go 目录的职责如下：`internal/types` 是领域对象与枚举定义；`internal/handler` 做 HTTP 参数绑定与权限校验；`internal/application/service` 做业务编排，包括异步任务编排、模型调用、检索组装与 Agent 循环；`internal/application/repository` 做持久化读写，包括 GORM/SQL 与向量库直连；`internal/datasource` 是连接器与同步调度；`internal/infrastructure/chunker` 是分块器；`internal/models` 是模型目录、提供商适配、嵌入与重排；`internal/application/repository/retriever` 是检索后端实现；`internal/agent` 是 Agent 编排；`internal/mcpserver` 与 `internal/mcp` 是 MCP 接入；`internal/im` 是渠道适配器。分层实测厚度上，非测试 Go 中 handler 125 个、application/service 302 个、application/repository 120 个，业务编排层是最厚的部分。

读大仓库还要接受一个事实：同一机制会在多个包交叉出现。例如任务状态枚举在 types 定义，在 repository 做条件迁移，在 service 做分支判断，在 worker 触发流转；不要指望找到一个“状态文件”就能理解全部状态语义。正确做法是沿调用链把定义、存储、判定、执行四处连起来看。本教程为每章预先核实了行号锚点，正文引用结构体时给出文件与区间，读者不必在海量文件里自行摸索。

阅读优先级建议：先跟着请求主链路读 handler、service、repository、types，再沿摄取线读 datasource、chunker、docreader、retriever；Agent 与 MCP 放到第三篇再进入，不必前置通读。每个章节正文开头都会标明本章在十二个组成中对应哪一层，读完一章后可以回到 0.3 对照表核对自己是否理解了该组成的输入、处理与产物。定位一个能力时，先按职责表判断目标属于哪个包，再用符号名或英文动词 grep，先用锚点清单核对结构体与函数边界，再顺调用方向上找 handler、向下找 repository 或后端实现。例如想追溯一轮问答从哪里进入管道，先在 service 层检索问答管道入口，再向上看 handler 的请求校验，向下看检索编排与消息落库；想追溯引用句柄如何生成，先在模型上下文与引用相关包检索句柄前缀，再顺着证据登记清单看句柄分配与去重。

主要 Go 包的厚度可以这样感知：types 包集中放领域结构体、枚举与常量，是读契约的第一站；handler 包做参数绑定、权限校验与错误转发，单文件通常对应一类资源；service 包最厚，承载业务编排、异步任务、模型调用、检索组装与 Agent 决策；repository 包按资源分表，GORM 查询条件、向量库直连与删除分级都在这里；datasource 包内分连接器实现目录与调度器，连接器按类型注册；chunker 包内分策略、分隔符与父子块派生；models 包内分目录、提供商适配、嵌入与重排；retriever 后端目录每个引擎一个子包，实现统一检索接口。mini 侧的模块与这些职责一一对应：entities 对应 types，store 对应 repository 业务表，datasource 对应连接器与同步引擎，tasks 对应异步任务队列，docreader 对应解析服务，chunker 对应分块策略，index 对应检索后端，catalog 对应模型目录，retrieval 对应检索编排，agent 对应 Agent 编排，wiki 对应知识沉淀，governance 对应审计与观测。读 mini 时先建立这份对应表，再回到真实源码补工程厚度。

前置课不要求记住每个包的文件数，但要能在被问到“某机制落在哪一层”时，说出它属于入口编排、业务编排、持久化、摄取执行还是检索执行，再决定阅读深度。

### 0.1.4 前置 demo：仓库地图统计

跑前置 demo 的命令为 `.\.venv\Scripts\python.exe demos\run_all.py --check --only prelude_02`。该 demo 不探测本机是否检出真实源码，也不读取线上仓库，只把锁定 commit 上的实测常量打印成表格，因此快照跨机一致。快照 `outputs/expected/prelude_02_repo_map.txt` 中，0.1.1 节给出三语言分层规模，0.1.2 节给出注册清单与部署常量，0.1.3 节给出 mini 包本地统计，0.1.4 节给出多语言读法口径，0.1.5 节说明真实源码检出位置为只读锚点、教程不依赖其可导入。

对照快照可以先记住三组容易写错的口径：其一，目录文件数不等于注册家数，`internal/models/providers/` 下除 30 个具名适配器外还有 generic 兜底与聚合、类型定义文件，provider 家数以目录 31 家为准；其二，连接器落地目录 11 个，类型常量 20 个，github、google_drive、onedrive、web_crawler、slack、imap 六类是未实现占位；其三，向量引擎常量 11 个，其中 infinity、elasticfaiss 为遗留或实验引擎，可入库注册的只有 7 个，postgres、sqlite 走环境变量 store 路径，neo4j 属于图检索而非向量库。这些细节在第 2、6 章还会回到。

快照 0.1.3 节列出的 mini 文件共 21 个，按职责可分四组：实体与仓储组是 entities、store、errors、rbac、security、crypto；摄取与解析组是 datasource、tasks、docreader、chunker、embedding、index；检索与对话组是 retrieval、dialog、catalog；Agent 与沉淀组是 agent、wiki、governance、channels、evalmetrics。读 mini 时可以按这四组顺序推进，先看实体与仓储如何定义字段，再沿摄取链路走解析、分块、嵌入、索引，最后看检索、对话、Agent 与评测。快照里的 mini 文件数与行数是当前教学内核的实测值，后续若内核裁剪导致快照变化，数字与正文同步更新。

## 0.2 Go 服务 + Python gRPC 的最小直觉

### 0.2.1 进程边界：两个独立部署的服务

WeKnora 的解析能力不在 Go 服务进程内完成，而是放在一个独立部署的 Python DocReader 服务里。进程边界上要先记住三件事。第一，Go 服务端是业务主进程，承担接口、编排、检索、Agent、治理等全部业务逻辑；第二，DocReader 是 Python 编写的 gRPC 服务，负责把 PDF、Word、Excel、PPT、HTML、Markdown、图片等源文件转成归一化 Markdown，并抽取表格、图片与 OCR 结果；第三，两者通过 gRPC 契约通信，Go 侧是客户端，Python 侧是服务端，解析引擎、文件类型映射与预处理执行器都在 Python 一侧装配。

这种拆分的工程取舍是明显的：文档解析生态以 Python 库为主，把解析层独立出去可以直接复用 Python 侧的解析工具链，而不必在 Go 侧重写；代价是多了一个独立部署、独立配置、独立超时与消息上限控制的服务，跨语言调用需要处理连接重连、引擎发现与图片预处理等契约。前置课只需要建立“Go 业务进程 + Python 解析服务”的边界直觉，解析引擎注册表、类型级兜底与图片预处理上限在第 4 章展开。

进程边界还影响故障定位。真实侧主文档任务有总预算，DocReader RPC 另有更短的子超时；解析槽位由并发限幅器控制，预处理镜像拉直与裁剪走独立线程池。理解这一层之后，看到“解析超时”“图片未返回”“消息体积超限”这类问题，才能判断它属于 Go 业务链路、Python 解析服务还是两侧配置不对称。mini 侧把这些边界压缩进进程内函数，故障路径只保留不支持扩展名、空解析等教学分支，便于先看清契约形态。

部署形态上，Compose 实测 24 个 service、16 个 volume、2 个 network，业务依赖包括业务数据库、缓存、对象存储、解析服务与可选的向量检索后端；真实服务启动需要把这些外部依赖配齐，而本教程不启动真实服务，只在源码层面对照装配关系。Go 业务进程内部又按工作池划分并发：core、postprocess、enrichment、maintenance、shared、wiki 六个工作池，默认并发分别为 8、2、12、4、6、8，shared 池可借调 core 与 enrichment 的空闲容量；队列按业务名分 11 个，维护队列业务名是 maintenance，Redis 物理键名保留旧值 `low` 以兼容滚动部署。这些并发与队列口径在第 3、22 章展开，前置课只需知道“解析服务独立部署，业务进程内部再按工作池与队列分工”。

### 0.2.2 gRPC 契约：proto 服务定义与 Go 侧接口

跨语言通信的契约边界是 proto 文件。真实源码 `docreader/proto/docreader.proto` 定义了 DocReader 服务的五个 RPC：`Read` 单请求解析，`ReadStream` 流式返回（先发一条元数据消息再逐图发消息，避免超大扫描件触达单消息上限），`ListEngines` 列出可用解析引擎，`PreprocessImage` 对拍照页做拉直与裁剪，`GetInfo` 报告服务实例构建身份。下面这段是服务定义头部：

**`docreader/proto/docreader.proto · 第 5–25 行`（真实源码）**

```text
option go_package = "github.com/Tencent/WeKnora/internal/docreader/proto";

service DocReader {
  rpc Read(ReadRequest) returns (ReadResponse) {}
  // ReadStream is the streaming counterpart of Read. It first emits one
  // ReadStreamResponse carrying the parse metadata (markdown / metadata /
  // error), then emits one message per image. This keeps every gRPC message
  // small so large scanned PDFs (hundreds of page images, far exceeding the
  // unary message-size cap) can be returned without RESOURCE_EXHAUSTED. Parsers
  // that support incremental images can render and send a bounded number of
  // pages at a time instead of retaining the full image set in the server.
  rpc ReadStream(ReadRequest) returns (stream ReadStreamResponse) {}
  rpc ListEngines(ListEnginesRequest) returns (ListEnginesResponse) {}
  // PreprocessImage straightens and crops a photographed page so that OCR sees
  // an upright, content-tight image. The caller sends the raw photograph and
  // receives either the corrected page or a verdict that this input is not a
  // page worth correcting — never an error for "not correctable", because the
  // caller's fallback (use the original bytes) is a normal outcome rather than
  // a failure to report.
  rpc PreprocessImage(PreprocessImageRequest) returns (PreprocessImageResponse) {}
  // GetInfo reports the build identity of the running docreader instance.
```

读这段要注意两个失败路径设计。一是 `ReadStream` 的注释说明，流式消息按图片逐条发送，解析器可以只渲染并发送有限页数，而不是在服务端保留全部图片集；二是 `PreprocessImage` 的返回包含“输入无需纠正”的判定，这是正常结果而非错误，调用方必须把 fallback 当普通结果处理，不能记为解析失败。请求消息字段上，文件模式传 `file_content`，URL 模式传 `url`；图片优先走 `storage_key` 从共享存储下载，`image_data` 为内联兜底。

Go 侧用接口把这层远程调用抽象掉。真实源码 `internal/types/interfaces/document_parser.go` 中，核心接口 `DocReader` 只暴露一个 `Read` 方法，扩展接口 `DocumentReader` 在此基础上补充断线重连、连接状态、引擎发现与图片预处理：

**`internal/types/interfaces/document_parser.go · 第 9–16 行`（真实源码）**

```go
// DocReader is the core interface for reading documents into markdown.
type DocReader interface {
	Read(ctx context.Context, req *types.ReadRequest) (*types.ReadResult, error)
}

// DocumentReader extends DocReader with transport lifecycle management
// and remote engine discovery. Used by gRPC/HTTP clients that talk to
// the Python docreader service.
```

也就是说，业务编排层只依赖 Go 接口，不直接感知下面是 gRPC 远程调用还是本地实现；第 4 章讲“解析器可替换”时，这个接口就是契约边界。mini 侧没有远程调用，解析由进程内函数直接完成，对应模块是 `mini_weknora/docreader.py`，其 `ParsedDocument` 数据结构承载归一化 Markdown、表格、图片、块列表与 OCR 事件：

**`mini_weknora/docreader.py · 第 44–60 行`（mini 内核）**

```python
class ParsedDocument:
    """解析结果。

    Attributes:
        kind: 源文件种类。
        markdown: 归一化后的 Markdown 文本。
        tables: 表格列表，每项为二维 list[list[str]]。
        images: 图片列表 [{alt, src}]。
        blocks: 顶层块列表（段落 / 标题 / 表格行）。
        ocr_events: OCR 纠错事件列表 [{from, to, position}]。
        error: 解析失败原因（成功为空串）。
    """

    kind: str = ParsedKind.UNKNOWN.value
    markdown: str = ""
    tables: List[List[List[str]]] = field(default_factory=list)
    images: List[Dict[str, str]] = field(default_factory=list)
```

### 0.2.3 配置、超时与消息上限的对称约定

跨语言调用两侧的配置必须对称，否则消息会在一侧被截断、另一侧按完整体积处理。真实侧 DocReader 默认端口 50051，gRPC worker 默认 4，文件体积上限默认 50MB；Go 侧 gRPC 客户端在文件上限之外预留 1MB 信封余量给 protobuf 帧与元数据。超时是两级结构：主文档任务总预算 2 小时，DocReader RPC 单独 30 分钟上限，避免一个挂死的解析请求烧穿整个任务预算；解析槽位并发受 `AcquireParseSlot` 限幅，超时错误文案为 `docreader call timeout after %s`。这些默认值与 env 旋钮在第 3、4 章逐字段展开。

认证与传输上，DocReader 支持 gRPC 令牌或双向 TLS；当显式开启 TLS 但证书、密钥或 CA 缺失或加载失败时，Python 侧 fail-fast 退出，不静默降级到明文。Go 侧 gRPC 客户端持有连接、客户端桩与地址，带读写锁保护重连状态。前置课先记住“两侧配置对称、传输失败不静默降级”这两条原则，第 21 章审计与凭据、第 25 章安全边界还会回到认证主题。

解析能力在 Python 侧按引擎注册表组织：builtin、markitdown、opendataloader 三个引擎各自登记支持的文件类型，请求指定引擎解析不了某类型时，先回退类型级默认引擎，再回退 builtin，而不是直接抛错。builtin 引擎内 ppt、pptx、dps、csv 实际路由到 MarkItDown 解析器；类型级兜底表里 ppt、pptx、dps、csv 只能走 markitdown。图片预处理另有上限：像素上限 1600 万、边长上限 2000，超上限按边长封顶缩放，预处理线程数默认 1。这些注册表与兜底规则在第 4 章对照 `docreader/parser/registry.py` 逐类讲，前置课只需知道“解析引擎与文件类型映射是可配置注册表，不是硬编码单一解析器”。

两侧消息上限也对称：Python 侧 gRPC 消息上限为文件 MB 数加 1MB，给 protobuf 字段标签、文件名与帧留余量；Go 侧信封余量常量为 1MB，文件上限取 env `MAX_FILE_SIZE_MB`，缺省 50MB。请求与响应的图片引用优先走存储键，内联数据作为兜底，避免大图在单条 gRPC 消息里重复传输。

前置 demo 可以先对照 `demo_03_ingest_async.py` 的五阶段管线直觉：解析只是其中第一个阶段，后续依次是分块、嵌入、索引、发布；再对照 `demo_16_mcp_integration.py` 理解另一条跨语言边界——现行内置 MCP 走 Go 侧 `/mcp/<endpoint_id>`，Python `mcp-server/` 是 deprecated 旧形态，两条线的传输与工具清单不同，不能混为一谈。传输口径上，内置 Go MCP 客户端的 stdio 被代码禁用，允许 sse 与 http-streamable；独立 Python mcp-server 默认 stdio，两条线行为不同。

### 0.2.4 对照 mini：函数调用替代远程 RPC

mini 侧把这层跨进程边界压缩成进程内函数调用。`parse_document` 按扩展名分派到 Markdown、文本、HTML、CSV 等解析路径，产出 `ParsedDocument`；不支持的扩展名返回 kind 为 `unknown`、error 文案为 `unsupported file: <name>`。快照 `outputs/expected/demo_04_docreader_parse.txt` 中可以看到，Markdown 解析给出标题、表格与块计数，HTML 解析给出归一化表格与列表，图片按 `![alt](src)` 抽取，OCR 纠错以事件列表记录从哪个字符纠正成什么。

需要明确的是，mini 的解析是教学镜像：HTML 到 Markdown 只覆盖标题、列表、表格与段落，OCR 词表是演示 stub，不接真实 OCR 服务；真实侧的引擎注册表、类型级兜底、图片预处理线程池与 TLS fail-fast 在第 4 章对照源码逐项讲。mini 快照里的错误文案与结构，可以用来核对契约形态，但不能反推真实 Python 服务的运行输出。两侧对照时，建议先在 mini 侧看清一个数据结构有哪些字段、一个分支在什么条件下触发、非法输入返回什么错误，再回到真实源码定位同名对象与同构分支，补全工程厚度。

跨语言直觉还可以落到一张对照上：真实侧 `ReadRequest` 的字段是文件内容、文件名、文件类型、URL、标题、配置与请求标识；mini 的 `parse_document` 入参是文件名与文本内容，扩展名决定 kind。真实侧 `ReadResult` 带回归一化 Markdown、表格、图片引用与解析状态；mini 的 `ParsedDocument` 带回 markdown、tables、images、blocks、ocr_events 与 error。真实侧图片优先存共享存储、内联兜底；mini 直接在 Markdown 文本里保留 `![alt](src)` 引用。理解这些字段对应关系后，第 4 章读 proto 定义与 Go 接口时就不会被语言差异打断。

## 0.3 RAG 12 组成与 WeKnora 映射

### 0.3.1 从摄取到回答的十二个组成

不按产品界面，而按机制链路，一套 RAG 平台可以拆成十二个组成：接入、解析、分块、嵌入、索引、存储、检索理解、多路召回、融合重排、提示组装、可信生成、知识沉淀。接入负责从本地上传与外部数据源拿到原始文档；解析负责把异构文件转成归一化文本与结构；分块负责把长文档切成带上下文头与元数据的块；嵌入负责把文本转成向量；索引负责同时写入全文倒排与向量索引；存储负责业务实体、向量、原文件与任务审计的分工落库；检索理解负责查询改写、关键词抽取与过滤条件；多路召回负责关键词臂、向量臂并行取回候选；融合重排负责融合两路排序并用神经重排二次打分；提示组装负责把证据与指令拼成模型输入；可信生成负责带引用回答并在证据不足时拒答；知识沉淀负责 FAQ 建模、Wiki 抽取、版本维护与渠道分发。

这十二个组成不是线性流水线，而是围绕“证据”组织的：摄取侧把文档加工成可检索的块，检索侧把块取回来交给生成，沉淀侧把反复出现的知识结构化成可维护的资产。后续章节按这个顺序展开：第一篇讲接入到索引，第二篇讲检索到可信生成，第三、四篇讲 Agent 工具、治理与沉淀。每个组成在真实侧都有对应的注册表或接口：连接器、解析引擎、分块策略、嵌入器、检索后端、重排器、渠道适配器都是可替换扩展点，第 2、4、5、6、7 章逐章讲这些扩展点靠什么注册表挂上。

十二个组成与真实源码、mini 模块的对照如下，正文每章会回到这张表：

| 组成 | 真实侧落点 | mini 模块 | 解决的问题 |
| --- | --- | --- | --- |
| 接入 | internal/datasource 连接器与调度器 | datasource.py | 本地与外部来源的文档拉取、增量与删除传播 |
| 解析 | docreader/ gRPC 服务与 document_parser.go 接口 | docreader.py | 异构文件转归一化 Markdown，抽取表格图片 |
| 分块 | internal/infrastructure/chunker | chunker.py | 长文档切成带上下文头与元数据的块 |
| 嵌入 | internal/models/embedding | embedding.py | 文本向量化，提供相似度计算 |
| 索引 | internal/application/repository/retriever | index.py | 全文倒排与向量两路写入 |
| 存储 | internal/application/repository 业务表与对象存储 | store.py | 实体、向量、原文件、任务审计分工落库 |
| 检索理解 | chat_pipeline 查询理解 | retrieval.py | 追问改写、关键词抽取、过滤条件 |
| 多路召回 | chat_pipeline 关键词臂与向量臂 | index.py | 关键词与向量并行取回候选 |
| 融合重排 | RRF 融合与 internal/models/rerank | retrieval.py | 两路排序融合，重排二次打分 |
| 提示组装 | 对话服务 prompt 构造 | retrieval.py | 证据与指令拼装模型输入 |
| 可信生成 | 对话服务与引用句柄协议 | retrieval.py | 带引用回答，证据不足拒答 |
| 知识沉淀 | FAQ、Wiki 构建与 internal/im | wiki.py、channels.py | FAQ 建模、Wiki 抽取维护、渠道分发 |

读这张表时注意：组成是按机制划分，不是按代码目录一一对应；同一个 service 包会横跨检索理解、多路召回、融合重排与提示组装多个组成。mini 侧为了教学把它们压在少数几个模块里，真实侧则按资源与职责拆成更多包。

检索侧还有一套容易被忽略的配置口径：阈值存在两套默认值。`config/config.yaml` 里是部署配置的向量阈值、重排阈值与 topK；`internal/types/retrieval_config.go` 里是代码 fallback。写“默认值”时必须指明是哪一套，不能混成一组。前置课先记住“两套阈值来源不同”，第 8、9 章讲查询链路与混合融合时再核对具体数值。检索后端也是可替换注册表：同一接口下挂 ES、OpenSearch、Qdrant、Milvus、Weaviate、Doris、腾讯云向量库等实现，Postgres 与 SQLite 走环境变量 store 路径；嵌入器不作为引擎内部状态，由服务层注入，支持按检索类型选择性写关键词或向量索引。

### 0.3.2 组成在 WeKnora 代码中的落点

十二个组成在真实源码中的落点如下。接入对应 `internal/datasource` 下的连接器与调度器；解析对应 Python `docreader/` 服务与 Go 侧 `internal/types/interfaces/document_parser.go` 接口；分块对应 `internal/infrastructure/chunker`；嵌入对应 `internal/models/embedding`；索引与存储对应 `internal/application/repository/retriever` 各后端与 `internal/application/repository` 业务表；检索理解与多路召回对应 `internal/application/service/chat_pipeline` 系列；融合重排对应 RRF 融合与 `internal/models/rerank`；提示组装与可信生成对应对话服务与引用句柄协议；知识沉淀对应 FAQ、Wiki 构建与 `internal/im` 渠道。

逐个组成再展开一层。接入不只拉文件，还要处理目录层级懒加载、已选节点路径回填、增量游标、去重签名与删除标记；解析要把不同文件类型归一成同一套 Markdown 结构，表格与图片作为独立产物带出；分块要保留标题面包屑、父子关系与定位信息，避免块脱离上下文后语义残缺；嵌入把文本转成定长向量，批量嵌入是主路径；索引同时维护全文倒排与向量两路，删除按块、来源、文档三级粒度传播；存储分工上业务实体、向量、原文件、任务审计各有落点；检索理解处理追问改写与代词省略；多路召回并行取回候选并带上元数据过滤；融合重排解决两路分数量纲不同的问题，重排模型对候选片段二次打分；提示组装把证据片段、引用指令与拒答规则拼成模型输入；可信生成保证答案可回溯到来源，证据不足时拒答；知识沉淀把反复出现的问题与结构化成 FAQ、Wiki，并分发到 IM 渠道。

检索类型在真实侧分三类常量：关键词检索 `keywords`、向量检索 `vector`、网页搜索 `websearch`；混合检索是关键词臂与向量臂两路融合，网页搜索是外部检索通道，不入本地索引。下面这段是类型常量定义：

**`internal/types/retriever.go · 第 31–36 行`（真实源码）**

```go

// RetrieverType constants
const (
	KeywordsRetrieverType  RetrieverType = "keywords"  // Keywords retriever
	VectorRetrieverType    RetrieverType = "vector"    // Vector retriever
	WebSearchRetrieverType RetrieverType = "websearch" // Web search retriever
```

mini 侧的对应落点是 `mini_weknora/retrieval.py`：`understand_query` 结合历史做追问改写与关键词抽取，`retrieve` 并行走关键词与向量两路，再经 RRF 融合、可选词法重排与阈值过滤。下面这段是查询理解函数：

**`mini_weknora/retrieval.py · 第 62–75 行`（mini 内核）**

```python
def understand_query(query: str, history: Optional[List[Dict[str, str]]] = None) -> QueryPlan:
    """查询理解：代词 / 省略追问结合历史做简单改写，抽取关键词。"""
    history = history or []
    rewritten = query.strip()
    if any(pron in query for pron in _PRONOUNS) and history:
        last = next((h for h in reversed(history) if h.get("role") == "user"), None)
        if last:
            rewritten = f"{last.get('content', '')} {query.strip()}".strip()
    keywords = list(dict.fromkeys(tokenize(rewritten)))
    expanded = " ".join([rewritten] + keywords)
    return QueryPlan(raw=query.strip(), rewritten=rewritten, keywords=keywords, expanded=expanded)


def retrieve(
```

对照快照 `outputs/expected/demo_01_platform_domain.txt` 的存储分工表可以看清十二个组成的落库分工：业务实体（租户、知识库、文档、会话、成员）落仓储，全文倒排与向量落索引，原文件与对象落对象存储，任务与审计落队列与审计表。mini 中分别对应 `MemoryStore`、`HybridIndex`、内存文本字段与 `TaskQueue`/`AuditLogger`。快照 1.4 节四行分工依次为：业务实体层、全文倒排加向量层、原文件与对象层、任务与审计层，真实侧分别落到 PostgreSQL/ParadeDB 业务表、ParadeDB BM25 加 pgvector 或 Milvus/ES 等后端、8 种对象存储、DB pending ops 加 asynq 队列与 append-only 审计表。

### 0.3.3 三模式共用底座：检索与推理的分工

WeKnora 侧的问答不止一种编排：标准 RAG 问答、ReAct Agent、Wiki 生成三种模式共用同一套检索与引用底座，差异只在编排方式。标准 RAG 问答一次取回证据后直接拼 prompt 生成；ReAct Agent 在检索底座上加工具循环，可反复查库、搜网页、调 MCP 与沙箱，直到步数上限或无新证据收口；Wiki 生成把检索到的块抽成实体、概念与关系，沉淀成相互链接的页面。

`demo_15_shared_foundation.py` 专门对照三种模式的调用轨迹：同一检索函数与引用函数驱动三种编排，底座共享、编排不同。前置课先记住这张分工表，第 8 到 15 章会逐章展开查询链路、混合融合、引用可信、RAG 问答、Agent 循环、Wiki 生成与维护，以及三模式共用底座的具体边界。这里先提示两处容易混淆的口径：一是检索与重排失败在真实侧是降级而非报错，重排不可用时退回检索原顺序，检索全失败时工具明确返回“这不是知识库没有答案的证据”；二是引用句柄在历史答案中只作导航，不参与当前证据判定，这一点在第 10 章展开。

共用底座具体包括四层。第一层是检索理解：查询改写、关键词抽取与过滤条件在三种模式前共用，Agent 模式下工具调用也复用同一套查库入口。第二层是召回与融合：关键词臂、向量臂并行取回候选，RRF 融合与可选重排对三种模式一致。第三层是证据与引用：命中块带上句柄、来源与分数，提示组装与可信生成共用同一套证据结构。第四层是存储与隔离：块、知识库、租户与权限的隔离规则在检索前统一生效，三种模式不能绕过底座直接读库。编排层的差异在于：RAG 问答只做一次检索与生成，Agent 把检索变成可循环调用的工具，Wiki 把检索产物转成结构化页面。

## 0.4 一份文档进入后的三种去向

### 0.4.1 摄取：文档进入索引的最小闭环

前置 demo `prelude_01_first_ingest_to_answer.py` 用一篇《差旅费报销制度》走完最小闭环。快照 `outputs/expected/prelude_01_first_ingest_to_answer.txt` 的 0.4.1 节显示，摄取后知识条目 id 为 `doc-1`，名为 `差旅费报销制度.md`，索引统计为 `by_kb: {"kb-1": 6}`、`records: 6`、`terms: 463`，也就是这一篇文档切成 6 个块、索引倒排词项 463 个。

真实侧的摄取是一条异步链路：上传先校验知识库权限与体积上限，任务入队后由工作池拾取，经解析、分块、嵌入、多模态、后处理等阶段推进，阶段之间以依赖 DAG 串联，失败级联取消下游。真实源码 `internal/types/knowledge_span.go` 定义了五个阶段与依赖关系：docreader 无上游，chunking 依赖 docreader，embedding 与 multimodal 都依赖 chunking 且相互独立，postprocess 等两者都完成：

**`internal/types/knowledge_span.go · 第 43–62 行`（真实源码）**

```go
	StageDocReader   = "docreader"
	StageChunking    = "chunking"
	StageEmbedding   = "embedding"
	StageMultimodal  = "multimodal"
	StagePostProcess = "postprocess"
)

// AllStages is the canonical, ordered stage list. Used by the API layer
// to synthesize "pending" placeholders so the timeline always renders five
// segments even before parsing starts.
var AllStages = []string{
	StageDocReader,
	StageChunking,
	StageEmbedding,
	StageMultimodal,
	StagePostProcess,
}

// StageDependencies declares the DAG between stages. Used by the tracker
// to cascade-cancel dependents when a stage fails — a Chunking failure
```

这里要注意一个依赖陷阱：multimodal 不依赖 embedding，二者共享 chunking 上游且相互独立，postprocess 等待两者都完成；阶段失败会级联取消下游，时间线只展示受影响的阶段，而不是留下三个等待中的 spinner。mini 侧的五阶段顺序固化在 `STAGES` 常量中：parse、chunk、embed、index、publish。下面这段是阶段常量与任务队列初始化：

**`mini_weknora/tasks.py · 第 29–45 行`（mini 内核）**

```python
STAGES: tuple[str, ...] = (
    TaskStage.PARSE.value,
    TaskStage.CHUNK.value,
    TaskStage.EMBED.value,
    TaskStage.INDEX.value,
    TaskStage.PUBLISH.value,
)


class TaskQueue:
    """内存任务队列：优先级、租约、重试、死信。"""

    def __init__(
        self,
        workers: int = 4,
        max_retry: int = 3,
        lease_seconds: int = 60,
```

真实侧文档还有解析状态机：pending、processing、finalizing、completed、failed、deleting、cancelled 七个状态。finalizing 表示主解析已完成、摘要与问题生成等富化子任务仍在跑，文档已可向量检索；cancelled 保留已写块与索引以便重解析；deleting 仅用于防止异步任务冲突。这些状态语义在第 3 章展开，前置课只需知道“文档不是一次写完就立即可检索，中间存在富化中间态”。

上传环节在真实侧先做两道校验：先校验知识库访问权限，仅组织角色 admin 与 editor 可创建知识，权限不足返回 `No permission to create knowledge`；再校验文件体积，上限走 env `MAX_FILE_SIZE_MB`，缺省 50MB。体积旋钮刻意不做成运行时系统设置，因为 nginx、docreader 与浏览器 bundle 都在容器启动时缓存该值，运行时改 UI 旋钮会导致两侧静默不一致。入队之后，主文档任务默认最大重试 3 次，postprocess 队列独立 30 分钟超时；任务类型按“域:动作”命名，主链路是 document:process，摘要、问题生成、图像多模态、后处理等都是它派发的富化子任务。mini 侧的任务队列用内存 dict 模拟入队、领取、心跳、确认、失败重试与租约回收，`max_retry=3` 与快照 `demo_03` 中的 retrying 到 dead 轨迹一致。

### 0.4.2 去向一：RAG 问答与句柄引用

文档进入索引后，第一种去向是标准 RAG 问答。快照 0.4.2 节给出回答与引用清单：回答基于检索到的出差申请与审批权限、费用标准表格等证据拼装；引用条目带 `chunk://chk-0003`、`chunk://chk-0004`、`chunk://chk-0006` 等句柄，每条含 chunk_id、doc_id、handle、排序序号、kb_id 与分数，快照中 5 条引用分别对应 chk-0003、chk-0004、chk-0006、chk-0002、chk-0001。

这里要先建立一个口径：真实侧引用不是 `[1]` 编号，而是句柄协议 `chunk://N`、`url://N`、`doc://N`、`kb://N`；模型在答案里写 `<ref id="chunk://N"/>`，系统生成后展开为 `<kb/>`/`<web/>` 标签，历史答案里的句柄只作导航、不作当前证据。mini 的 `format_citations` 保留 `handle` 字段作为协议镜像，`index` 字段仅供终端排版，不是真实协议编号。第 10 章会展开引用展示、证据不足判定与拒答口径。

快照 0.4.2 节的回答是“基于检索到的资料”开头，证据片段来自出差申请与审批权限、费用标准表格等块；引用清单按融合后的排序给出分数，分数量纲与关键词臂、向量臂各自的打分不同，融合前要先归一。证据不足时，统一回答入口在证据为空时拒答，而不是让模型凭通用知识补全；这一“无证据不生成”的约束，是可信回答与普通聊天的分界。mini 的脚本化模型按证据拼装答案，不接真实 LLM，快照中的回答文本只演示证据组织与引用挂载形态。

### 0.4.3 去向二：ReAct Agent 工具循环

第二种去向是 ReAct Agent。快照 0.4.3 节显示，本次运行状态为 `completed`，使用工具为 `kb_search`；轨迹第一步 Thought 为“需要在知识库中检索证据”，Action 为 `kb_search`，Observation 为命中的章节片段；第二步 Action 为 null，Thought 为“已有足够证据，收口回答”。这演示了 Agent 循环的最小闭环：决策、调工具、看观察、判断是否收口。

真实侧的 Agent 由 LLM 产出 Thought/Action，支持并行工具、步数上限与无新证据停止；步数在真实侧有三个相关数字：默认最大迭代 20，落库 fallback 为 10，`-1` 表示无限，而 0 表示未设置而非无限。mini 的决策由脚本化决策器驱动，只演示多步循环、工具失败观察与收口契约，不产生真实推理；`AgentRun` 状态取值 completed、max_steps、no_new_evidence、pending_approval、failed。第 12 章讲 ReAct 循环结构，第 16 到 19 章讲 MCP、沙箱、工具技能与长期记忆。

工具契约上，Agent 可调用的能力分知识库检索、网页搜索、MCP 工具、沙箱执行等类别；工具注册表先做参数 schema 校验再调用 handler，需要审批的工具挂起等待人审，未批则拒绝。快照 0.4.3 只演示单工具一轮收口，真实项目里 Agent 可能连续多步查库、搜网页再综合，步数上限、审批闸门与无新证据停止就是为了控制这种循环的发散。旧工具名在真实侧有折叠映射：`knowledge_search`、`grep_chunks` 归一到 `search_knowledge`，`list_knowledge_chunks`、`get_document_info`、`wiki_read_source_doc` 归一到 `read_document`，旧 allowlist 不做数据迁移，靠注册时的归一化映射处理。

### 0.4.4 去向三：Wiki 生成与图谱

第三种去向是 Wiki 生成。快照 0.4.4 节显示，本次生成 5 个页面，目录依次为“差旅费报销制度”“适用范围”“出差申请与审批权限”“报销材料与流程”“禁止事项”；图谱节点按页面聚合块数，边以 `related_to` 关系连接到主页面。Wiki 生成把文档中的标题、小节与概念抽取成相互链接的 Markdown 页面，后续来源更新时还要做冲突检测、版本 diff 与回滚。

真实侧 Wiki 页面分六类：自动流水线只产出 summary、entity、concept、index 四类，synthesis 与 comparison 只能由 Agent 通过 `wiki_write_page` 工具生成；回滚不是恢复旧行，而是把旧版本字段作为一次新的写入落库，`EditSource=revert`；历史版本有双层硬上限，机器写 50 条每页，user/agent/revert 200 条每页。mini 的 Wiki 抽取是标题词与共现，不是 NER 模型，第 13、14 章对照源码展开生成与维护机制。

Wiki 不是一次性产物：来源文档更新后，维护流程要比对新旧内容，识别冲突，生成版本 diff，必要时回滚到历史版本，并在图谱浏览里保持页面间链接有效。快照 0.4.4 的图谱边把各小节页面关联到主页面，relation 为 `related_to`；真实侧图谱还包含实体与关系节点，Wiki 页面本身也同步为可检索的 chunk，类型为 `wiki_page`。三种去向不是互斥的：同一份制度文档既可以直接 RAG 问答，也可以由 Agent 调工具查证，还可以沉淀成 Wiki 供后续浏览与复用；第二篇第 15 章专门讲这三种编排共用哪些底座、差异落在哪里。

回到 `prelude_01` 快照本身，四节顺序对应一次完整闭环：0.4.1 先看摄取后的知识条目与索引统计，确认文档切成了几块、倒排词项有多少；0.4.2 看 RAG 问答的回答文本与引用句柄，确认证据来自哪些块；0.4.3 看 Agent 轨迹的 Thought、Action、Observation 与收口判定；0.4.4 看 Wiki 页面目录、图谱节点与边。读快照时按“输入文档—中间产物—输出形态”的顺序核对，不要只看最终答案文本。这个 demo 与 `demo_03` 的五阶段管线、`demo_15` 的三模式共用底座在后续章节反复出现，前置课先跑通闭环，再在正文中逐层下钻。

前置课至此建立了三张地图：仓库与多语言地图、跨语言契约地图、RAG 组成与三模式去向地图。进入第一篇之前，建议先跑通两个前置 demo，确认快照与本地输出一致；正文中遇到未解释的术语，可回到 0.3 的组成表与附录 E 术语表定位。第一篇从平台架构与领域对象讲起，先把租户、知识库、文档、分块这些贯穿全书的对象定义清楚，再沿摄取链路逐段展开连接器、异步任务、解析、分块、索引与模型嵌入。

# 第一篇 平台与摄取

本篇回答“一份文档进入系统后，经过哪些表、哪些队列、哪些组件，最终以什么形态落到检索存储里”。第 1 章先建立贯穿全书的领域对象与存储分工；第 2 章讲外部数据源接入与增量同步；第 3 章讲上传之后的异步链路；第 4 章讲 DocReader 解析服务；第 5 章讲分块与知识建模；第 6 章讲索引与存储后端；第 7 章讲模型目录与嵌入、重排。

## 第 1 章 平台架构与领域对象：Workspace/KB/Document/Chunk、组件与存储分工

### 一、本章目标与前置

本章要回答四个问题：WeKnora 里贯穿全书的领域对象有哪些，它们之间的归属关系是什么；真实源码中这些对象对应哪些结构体与字段；业务实体、索引、原文件、任务审计分别落在哪类存储；mini 教学镜像用什么结构对应这些分工。前置概念是 RAG 链路的基本环节：文档切成块、块入库与索引、检索时按块取证据。本章不展开异步任务、解析与分块的内部细节，只把对象定义清楚，后续章节沿摄取链路逐段下钻。

阅读本章时先区分两层归属：工作空间（真实代码中即 Tenant）是隔离与配额边界，知识库（KnowledgeBase）是检索与配置边界，文档（Knowledge）是摄取单位，分块（Chunk）是检索单位。会话（Session）与模型条目（Model）是问答侧对象，与摄取侧对象通过租户与知识库关联。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| Tenant（工作空间） | 多租户隔离与存储配额边界，真实代码中教程所称 Workspace 即 Tenant | internal/types/tenant.go |
| KnowledgeBase（知识库） | 归属于工作空间的检索与配置单元，类型为 document、faq、wiki 之一 | internal/types/knowledgebase.go |
| Knowledge（文档/知识条目） | 一份源文档对应的知识条目，携带解析状态、通道与启用状态 | internal/types/knowledge.go |
| Chunk（分块） | 检索与引用的最小单位，携带父子链、元数据、上下文头与原文定位 | internal/types/chunk.go |
| Session（会话） | 问答会话，归属租户与用户，可绑定若干知识库 | internal/types/session.go |
| ModelSpec（模型条目） | 模型目录中的登记条目，区分 chat、embedding、rerank 等用途 | internal/types/model.go |
| MemoryStore | mini 侧内存多租户仓储，业务实体按 tenant_id 隔离 | mini_weknora/store.py |
| HybridIndex | mini 侧内存混合索引，维护倒排词表与向量表 | mini_weknora/index.py |

### 三、真实源码逐段讲解

真实源码中，教程所称的“工作空间”没有独立的 Workspace 表，对应结构体就是 `Tenant`。`internal/types/tenant.go` 中该结构体携带标识、名称、描述、状态与存储配额：配额默认 10GB（10737418240 字节），覆盖向量、原文件、文本与索引；另有空间级上下文、网页搜索、解析引擎、存储引擎等配置挂载在同一对象上。下面这段是结构体头部字段：

**`internal/types/tenant.go · 第 86–100 行`（真实源码）**

```go
type Tenant struct {
	// ID
	ID uint64 `yaml:"id"                  json:"id"                  gorm:"primaryKey"`
	// Name
	Name string `yaml:"name"                json:"name"`
	// Description
	Description string `yaml:"description"         json:"description"`
	// Status
	Status string `yaml:"status"              json:"status"              gorm:"default:'active'"`
	// Retriever engines
	RetrieverEngines RetrieverEngines `yaml:"retriever_engines"   json:"retriever_engines"   gorm:"type:json"`
	// Business
	Business string `yaml:"business"            json:"business"`
	// Storage quota (Bytes), default is 10GB, including vector, original file, text, index, etc.
	StorageQuota int64 `yaml:"storage_quota"       json:"storage_quota"       gorm:"default:10737418240"`
```

读这段要抓住配额口径：`StorageQuota` 是字节数，默认值 10737418240；`StorageUsed` 记录已用量，默认 0；状态默认 `active`。配额统计的不只是原文件，还包括向量、文本与索引产物，这与第 6 章索引存储分工对应。空间级配置以指针形式挂在 Tenant 上，未配置时使用全局默认，第 20 章多租户与 RBAC 会回到成员与角色判定。

知识库结构体 `KnowledgeBase` 绑定租户、记录创建者、携带分块配置与嵌入模型引用。类型字段默认 `document`，枚举取值为 `document`、`faq`、`wiki`；嵌入模型在知识库已有文档后不可变更；向量库绑定在创建时写入，之后不可改。下面这段是结构体头部：

**`internal/types/knowledgebase.go · 第 52–75 行`（真实源码）**

```go
type KnowledgeBase struct {
	// Unique identifier of the knowledge base
	ID string `yaml:"id"                      json:"id"                      gorm:"type:varchar(36);primaryKey" extensions:"x-agent=knowledge_base_id,x-agent-response"`
	// Name of the knowledge base
	Name string `yaml:"name"                    json:"name"                    binding:"required" extensions:"x-agent,x-agent-required"`
	// Type of the knowledge base: document, faq or wiki. Empty means document.
	Type string `yaml:"type"                    json:"type"                    gorm:"type:varchar(32);default:'document'" enums:"document,faq,wiki" extensions:"x-agent"`
	// Whether this knowledge base is temporary (ephemeral) and should be hidden from UI
	IsTemporary bool `yaml:"is_temporary"            json:"is_temporary"            gorm:"default:false"`
	// Description of the knowledge base
	Description string `yaml:"description"             json:"description" extensions:"x-agent"`
	// Workspace ID
	TenantID uint64 `yaml:"tenant_id"               json:"tenant_id"`
	// CreatorID records the user ID of whoever originally created the KB.
	// Used by the workspace-level RBAC middleware to let Contributors edit
	// their own KBs without granting them access to everyone else's.
	// Nullable for backward compatibility with rows created before the
	// RBAC migration backfilled the column to the workspace Owner.
	CreatorID string `yaml:"creator_id"              json:"creator_id"              gorm:"type:varchar(36);index"`
	// Chunking configuration
	ChunkingConfig ChunkingConfig `yaml:"chunking_config"         json:"chunking_config"         gorm:"type:json" extensions:"x-agent,x-agent-detail"`
	// Image processing configuration
	ImageProcessingConfig ImageProcessingConfig `yaml:"image_processing_config" json:"image_processing_config" gorm:"type:json" extensions:"x-agent,x-agent-detail"`
	// ID of the embedding model. model.list returns the ids. Cannot change after the knowledge base has documents.
```

这里有两条不可变约束要记住：`EmbeddingModelID` 注释明确知识库已有文档后不可变更，因为更换嵌入模型会使存量向量与新向量不同空间；`VectorStoreID` 用 GORM 创建时写入约束，创建后不可改。`IsTemporary` 是临时会话文档的隐藏标记，不进常规知识库列表。创建者 `CreatorID` 同时供租户内权限中间件判定，让贡献者可编辑自己创建的知识库。

分块是检索单位。`internal/types/chunk.go` 的 `Chunk` 结构体携带归属、内容、索引状态、父子链、关系链、元数据、内容哈希与上下文头：`KnowledgeID` 指向所属文档，`KnowledgeBaseID` 指向知识库，`ParentChunkID` 挂父块，`Metadata` 存结构化附加信息，`ContextHeader` 是索引时前置的标题面包屑，不写进内容字段。

**`internal/types/chunk.go · 第 132–155 行`（真实源码）**

```go
type Chunk struct {
	// Unique identifier of the chunk, using UUID format
	ID string `json:"id"                       gorm:"type:varchar(36);primaryKey" extensions:"x-agent=chunk_id"`
	// SeqID is an auto-increment integer ID for external API usage (FAQ entries)
	SeqID int64 `json:"seq_id"                   gorm:"type:bigint;uniqueIndex;autoIncrement"`
	// Tenant ID, used for multi-tenant isolation
	TenantID uint64 `json:"tenant_id"`
	// ID of the parent knowledge, associated with the Knowledge model
	KnowledgeID string `json:"knowledge_id" extensions:"x-agent"`
	// ID of the knowledge base, for quick location
	KnowledgeBaseID string `json:"knowledge_base_id" extensions:"x-agent"`
	// Optional tag ID for categorization within a knowledge base (used for FAQ)
	TagID string `json:"tag_id"                   gorm:"type:varchar(36);index"`
	// Actual text content of the chunk
	Content string `json:"content" extensions:"x-agent"`
	// SourceContent is the immutable parser output. Legacy rows are lazily
	// backfilled from Content on the first manual edit.
	SourceContent string `json:"-"`
	// ContentRevision is incremented for every user edit or rollback.
	ContentRevision int `json:"content_revision" gorm:"not null;default:0" extensions:"x-agent"`
	// IndexStatus reports whether the current content is reflected in the
	// retrieval stores: ready | processing | failed.
	IndexStatus string `json:"index_status" gorm:"type:varchar(16);not null;default:'ready'" extensions:"x-agent"`
	// LastEditorID records the actor that produced the current revision.
```

读这段要区分几个字段的职责：`Content` 是可检索正文，`SourceContent` 是不可变的解析产物（旧行首次手工编辑时回填），`ContentRevision` 每次编辑或回滚自增，`IndexStatus` 标记当前内容是否已反映到检索存储，默认 `ready`。`PreChunkID` 与 `NextChunkID` 邻接链用于上下文扩展，`ParentChunkID` 用于父子块回查，`Flags` 默认推荐标记。图片 OCR、图片描述、摘要、实体、关系、FAQ、表格摘要、Wiki 页面等都用 `ChunkType` 区分，第 5 章展开。

mini 侧把这些对象压成 dataclass。`mini_weknora/entities.py` 中 `KnowledgeBase`、`Knowledge`、`Chunk` 依次对应真实侧结构体，枚举字符串逐字对齐真实取值，字段只保留教程链路需要的核心项，GORM 标签、Nullable 字段与多套迁移列被裁剪：

**`mini_weknora/entities.py · 第 139–170 行`（mini 内核）**

```python
class KnowledgeBase:
    """知识库。真实锚点 ``internal/types/knowledgebase.go#L45-L120``。"""

    id: str
    tenant_id: str
    name: str
    type: str = KBType.DOCUMENT.value
    description: str = ""
    creator_id: str = ""
    embedding_model_id: str = ""
    shared_with: List[str] = field(default_factory=list)
    created_seq: int = 0


@dataclass
class Knowledge:
    """知识库下的一份源文档（真实侧 Knowledge / KnowledgeItem）。"""

    id: str
    tenant_id: str
    kb_id: str
    name: str
    source_type: str = "upload"
    source_ref: str = ""
    deleted: bool = False
    created_seq: int = 0


@dataclass
class Chunk:
    """分块。真实锚点 ``internal/types/chunk.go``；parent_id 指向父块。

```

仓储分工上，mini 的 `MemoryStore` 用一组内存 dict 承载业务实体，键按租户隔离；`MemoryStore` 初始化时为租户、用户、成员、知识库、文档、分块、会话、消息、Wiki 页面与版本、数据源、记忆各准备一张表：

**`mini_weknora/store.py · 第 38–60 行`（mini 内核）**

```python
class MemoryStore:
    """内存实现的多租户仓储，供 RAG / Agent / Wiki / 同步链路共用。"""

    def __init__(self) -> None:
        self._counters: Dict[str, int] = {}
        self.tenants: Dict[str, Tenant] = {}
        self.users: Dict[str, User] = {}
        self.members: Dict[tuple[str, str], TenantMember] = {}
        self.kbs: Dict[str, KnowledgeBase] = {}
        self.knowledge: Dict[str, Knowledge] = {}
        self.chunks: Dict[str, Chunk] = {}
        self.sessions: Dict[str, Session] = {}
        self.messages: Dict[str, List[Message]] = {}
        self.wiki_pages: Dict[str, WikiPage] = {}
        self.wiki_versions: Dict[str, List[WikiVersion]] = {}
        self.datasources: Dict[str, DataSourceConfig] = {}
        self.memory: Dict[str, MemoryItem] = {}

    # -- 内部工具 -----------------------------------------------------------
    def _next(self, kind: str) -> str:
        self._counters[kind] = self._counters.get(kind, 0) + 1
        return f"{kind}-{self._counters[kind]}"

```

对照真实侧分工：业务实体落 PostgreSQL 或 ParadeDB 业务表，仓储在 `internal/application/repository/`；全文倒排与向量落检索后端，真实侧可选 ParadeDB BM25 加 pgvector、Milvus、ES 等；原文件与对象落对象存储，真实侧支持 local、minio、cos、tos、s3、oss、ks3、obs 共 8 种；任务与审计落队列与 append-only 审计表。mini 中分别对应 `MemoryStore`、`HybridIndex`、内存文本字段与 `TaskQueue`/`AuditLogger`，原文件不落盘。

问答侧对象也要纳入同一张对象地图。`Session` 归属租户与用户，可绑定若干知识库，`Kind` 区分普通聊天、助手与会话代理委派等类型；`UserID` 兼容 UUID、API 外部用户与嵌入访客三类主体。模型条目 `Model` 区分用途类型、来源、参数、是否默认、是否内置与状态，绑定关系在知识库与 Agent 配置中引用。真实侧分层上，handler 层做 gin 参数绑定与权限校验，service 层做业务编排，repository 层做持久化读写，types 层只放结构体与枚举；非测试 Go 中 handler 125 个、application/service 302 个、application/repository 120 个，业务编排层最厚。

理解对象归属时沿一条链路看：租户是隔离边界，知识库是检索与配置边界，文档是摄取单位，分块是检索单位；会话绑定知识库，模型条目按用途被知识库或 Agent 引用。跨租户访问在仓储层按租户列过滤，mini 中跨租户查找统一抛 NotFoundError，不泄漏目标是否存在。第 20 章 RBAC 会回到成员角色与跨租户共享，本章先把对象与归属记牢。

对象状态字段也要按对象分别记。文档 Knowledge 携带解析状态、来源通道、删除标记与启用标记；解析状态在解析、分块、入库各阶段推进，失败状态可被重试。分块 Chunk 的 `IndexStatus` 标记当前内容是否已反映到检索存储，手工编辑后旧内容需要重新索引；`ContentRevision` 每次编辑或回滚自增，用于区分内容版本。会话 Session 携带绑定的知识库集合与类型，问答检索时按绑定集合限定候选；模型 Model 携带用途类型与状态，默认模型在同类缺省时被选用。这些状态字段在后续章节按摄取与问答两条线分别展开。

真实侧分层目录上，`internal/` 下 handler 层做 gin 参数绑定、鉴权与权限校验，service 层做业务编排与事务边界，repository 层做持久化读写，types 层只放结构体、枚举与接口；非测试 Go 中 handler 125 个、application/service 302 个、application/repository 120 个，编排层最厚。mini 教学镜像把这四层压成单文件模块，entities 对应 types，store 对应 repository，service 函数对应 service，不设独立 handler 层；读真实源码时先按目录定位层级，再按结构体找字段，避免把 handler 的参数绑定误当成领域模型。

配额与可见性还有三条字段边界要补齐。`StorageQuota` 等于 0 表示不限额，正数为字节上限；超限判定不在 types 结构体上，而在 service 层创建知识条目时汇总已用量，达到配额返回存储配额超限错误，结构体字段本身只承载数值。`IsTemporary` 为真的知识库是临时会话文档，按注释要求从界面常规列表隐藏。`CreatorID` 仅作为租户内贡献者可编辑判定的依据，成员与角色仍由 RBAC 关系表另行裁决，二者不互相替代。

### 四、动手验证

运行命令：`.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_01`。快照 `outputs/expected/demo_01_platform_domain.txt` 中，1.1 节打印租户、知识库与文档：租户 `tenant-1`，名称“制度一部”，描述“演示主租户”；知识库 `kb-1`，类型 `document`，创建者 `user-3`，嵌入模型为空；文档 `doc-1`，名称“差旅费报销制度.md”，来源类型 `upload`，未删除。

1.2 节打印分块：`chunk_count` 为 6，六个块 `chk-0001` 到 `chk-0006`，各自带 `heading_path` 与 token 数，依次为 9、69、300、61、119、70；首块内容是标题“# 差旅费报销制度”，父块标识为空。1.3 节打印模型条目与会话：模型条目 kind 为 `chat`，名称 `scripted-chat`，provider `generic`，模型 id `scripted-1`；会话 `sess-1`，绑定知识库 `kb-1`，归属租户 `tenant-1`，标题“制度咨询”，用户 `user-3`。

1.4 节是存储分工表，四行依次为：业务实体层落 MemoryStore 内存 dict 按租户隔离，真实侧落 PostgreSQL/ParadeDB 业务表；全文倒排加向量落 HybridIndex 内存倒排词表加 64 维哈希向量，真实侧落 ParadeDB BM25 加 pgvector 或 Milvus、ES 等后端；原文件与对象 mini 不落盘、文本存在字段中，真实侧落 8 种对象存储；任务与审计落 TaskQueue/AuditLogger 内存结构，真实侧落 DB pending ops 加 asynq 队列与审计表。1.5 节打印知识库类型枚举 `["document", "faq", "wiki"]`，与真实侧常量逐字一致。

小实验（不改快照）：在 `mini_weknora/entities.py` 中查看 `KBType` 枚举取值，再对照快照 1.5 节的三个字符串，确认枚举值与真实侧常量对齐；查看 `MemoryStore` 的 `create_knowledge` 与 `add_chunk`，确认文档与分块都写入按租户隔离的 dict。

快照 1.2 节的分块字段值得逐条对照：每个块带 `id`、`kind`、`knowledge_id`、`parent_id`、`heading_path` 与 `tokens`。`heading_path` 是标题面包屑，例如“出差申请与审批权限”块的路径为 `["差旅费报销制度", "出差申请与审批权限"]`；`parent_id` 为空表示扁平块，父子块策略下父块 id 会回填到子块。token 数是教学内核按字符近似统计，不对应真实分词器的 token 计数。1.3 节模型条目的 `kind` 为 `chat`，真实侧后端类型名是 `KnowledgeQA`，前端 `chat` 经映射层转换，第 7 章展开这一命名错位。

读快照时注意区分对象层级：1.1 节是租户、知识库、文档三层，1.2 节是文档之下的分块，1.3 节是问答侧的模型与会话；不要把文档字段与分块字段混在同一层。mini 中 ID 由计数器确定性生成，`kb-1`、`doc-1`、`chk-0001` 这类形态跨文档不撞号，也不使用 uuid4 或时间戳，保证快照可复现。存储分工表四行对应真实侧四类存储，后续第 2 章到第 7 章依次沿数据源、异步任务、解析、分块、索引、模型六条线把这张表展开。

### 五、自测题与答案

1. 教程所称 Workspace 在真实代码中对应哪个结构体？配额默认值是多少字节？
答：对应 `internal/types/tenant.go` 的 `Tenant` 结构体；存储配额默认 `StorageQuota` 为 10737418240 字节（10GB），见该结构体 `StorageQuota` 字段 `gorm:"default:10737418240"`。

2. 知识库类型有哪三个取值？空值按哪种处理？
答：取值为 `document`、`faq`、`wiki`；`KnowledgeBase.Type` 字段默认 `document`，空值按 document 处理，见 `internal/types/knowledgebase.go` 类型常量与结构体 `default:'document'` 标签。

3. 为什么知识库已有文档后嵌入模型不可变更？
答：更换嵌入模型会使存量向量与新向量处于不同向量空间，无法在同一索引中混合检索；`EmbeddingModelID` 注释明确知识库已有文档后不可变更，见 `internal/types/knowledgebase.go` 该字段注释。

4. Chunk 结构体中 `ContextHeader` 与 `Content` 的职责区别是什么？
答：`Content` 是可检索正文，`ContextHeader` 是索引时前置的标题面包屑（标题路径），不写入存储正文；嵌入时上下文头前置、正文在后，见 `internal/types/chunk.go` 结构体字段注释。

5. mini 侧业务实体、倒排与向量、原文件、任务审计分别由什么结构承载？
答：业务实体由 `MemoryStore` 内存 dict 按租户隔离；倒排与向量由 `HybridIndex` 内存倒排词表加 64 维哈希向量承载；原文件不落盘、文本存在 Knowledge/Chunk 字段；任务与审计由 `TaskQueue`/`AuditLogger` 内存结构承载，见快照 `demo_01` 1.4 节存储分工表。

## 第 2 章 数据源与连接器：飞书/Notion/语雀/钉钉/GitLab/IMA/RSS 与增量同步

### 一、本章目标与前置

本章要回答：外部系统的文档如何接入 WeKnora，连接器在代码里靠什么接口与注册表挂载；增量同步、去重、删除传播与断点续传如何实现；真实侧连接器清单与占位类型如何区分；mini 伪连接器如何镜像这套契约。前置概念是增量同步：记录上次同步位置（游标），只拉取游标之后的条目，用外部标识做去重，源端删除的条目同步到本地删除。

本章对应摄取链路的接入环节，后续第 3 章讲条目进入后的异步任务，第 4 章讲解析。读本章时注意区分三个层次：连接器接口定义、连接器注册表、数据源配置与同步结果。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| Connector（连接器） | 对接一个外部来源的适配器，实现类型、校验、列资源、祖先解析、全量与增量拉取方法 | internal/datasource/connector.go |
| ConnectorRegistry（注册表） | 按类型名注册、查找、列举连接器的 map 注册表 | internal/datasource/connector.go |
| DataSource（数据源） | 绑定知识库的同步配置，含类型、凭据、调度、同步模式与冲突策略 | internal/types/datasource.go |
| SyncCursor（游标） | 增量同步位置，含上次同步时间与连接器私有游标映射 | internal/types/datasource.go |
| SyncResult（同步结果） | 单次同步的新增、更新、跳过、删除计数与下一游标 | internal/types/datasource.go |
| FetchedItem（拉取条目） | 连接器产出的统一条目模型，含外部标识、内容、删除标记与重试语义 | internal/types/datasource.go |
| FakeConnector | mini 确定性伪连接器，条目由 kind/name 派生，支持 since 增量与删除标记 | mini_weknora/datasource.py |
| SyncEngine | mini 同步引擎，对接仓储做增量摄取、去重与删除传播 | mini_weknora/datasource.py |

### 三、真实源码逐段讲解

所有连接器实现同一套接口。`internal/datasource/connector.go` 的 `Connector` 接口规定六个方法：`Type` 返回类型标识；`Validate` 测试连通性与凭据；`ListResources` 按父节点懒加载目录层级；`ResolveResourceAncestors` 回填已选节点路径；`FetchAll` 全量拉取；`FetchIncremental` 按游标增量拉取并返回新游标。下面这段是接口头部：

**`internal/datasource/connector.go · 第 11–30 行`（真实源码）**

```go
type Connector interface {
	// Type returns the connector type identifier (e.g., "feishu", "notion")
	Type() string

	// Validate verifies that the provided configuration is valid by testing connectivity
	// and checking credentials. Returns error if validation fails.
	Validate(ctx context.Context, config *types.DataSourceConfig) error

	// ListResources lists available resources that can be synced (documents, spaces, folders, etc.)
	// Returns a list of Resource objects that the user can select for syncing.
	//
	// parentID controls lazy (on-demand) loading of hierarchical resources:
	//   - parentID == "" → return the top-level resources (e.g. Feishu wiki spaces).
	//   - parentID != "" → return only the direct children of that resource.
	// Connectors whose listing is already flat or returns the full tree in a single
	// call may ignore parentID for the root call and return an empty slice for any
	// non-empty parentID.
	ListResources(ctx context.Context, config *types.DataSourceConfig, parentID string) ([]types.Resource, error)

	// ResolveResourceAncestors resolves, for each of the given resource IDs, the
```

接口设计上有两个要点。目录层级用 `parentID` 控制懒加载：空串返回顶层资源，非空返回直接子节点；本身扁平或一次性返回全树的连接器可以忽略父节点参数。增量方法 `FetchIncremental` 接收当前游标，返回条目列表与下一游标，失败条目在重试语义上要求流式摄入在连接器 checkpoint 前拒绝已记录失败，避免游标越过失败条目。

注册表是 `map[string]Connector`：注册时空连接器或空类型名返回错误，重复注册直接覆盖；查找未命中返回 `ErrConnectorNotFound`，`List` 返回全部类型名。真实侧落地目录 11 个：confluence、dingtalk、feishu、gitlab、ima、nextcloud、notion、rss、seafile、wecomdrive、yuque；feishu 内部再分 core、drive、wiki 三个子包。类型常量共 20 个，其中 github、google_drive、onedrive、web_crawler、slack、imap 六类在连接器目录下没有实现，属于未落地占位。

数据源配置 `DataSource` 绑定知识库与租户，携带类型、加密配置、调度表达式、同步模式、状态、冲突策略、删除开关与游标：同步模式默认 `incremental`，冲突策略默认 `overwrite`，默认同步源端删除，同步日志保留默认 30 天；凭据配置以 AES-256-GCM 加密存储。下面这段是结构体头部字段：

**`internal/types/datasource.go · 第 84–100 行`（真实源码）**

```go

	// Connector type (feishu, notion, confluence, etc.)
	Type string `json:"type" gorm:"type:varchar(50);index"`

	// Encrypted configuration (API credentials, tokens, etc.)
	// Stored as JSON with AES-256-GCM encryption
	Config JSON `json:"config" gorm:"type:jsonb"`

	// Cron expression for scheduled syncs (e.g., "0 */6 * * *" = every 6 hours)
	SyncSchedule string `json:"sync_schedule"`

	// Sync mode: "incremental" (recommended) or "full"
	SyncMode string `json:"sync_mode" gorm:"type:varchar(20);default:'incremental'"`

	// Current status: active, paused, error
	Status string `json:"status" gorm:"type:varchar(32);default:'active'"`

```

同步结果 `SyncResult` 计数分为 total、created、updated、deleted、skipped、failed，另有 `DeletionFailed` 作为失败子集记录删除传播失败条目；游标 `SyncCursor` 含上次同步时间与连接器私有映射。`FetchedItem` 用 `ExternalID` 去重，`IsDeleted` 触发删除传播，`RetryOnFailure` 标记失败是否可重试。定时调度器用 Redis Pub/Sub 广播变更，断线后每 5 分钟全量对账，重试 3 次；空串 cron 表示手动不同步，非法表达式返回 `invalid cron expression %q`。

mini 侧把连接器清单与同步引擎压在 `datasource.py`。`CONNECTORS` 镜像 11 个落地目录，未实现占位不列入；`ConnectorConfig` 携带 kind、名称、选项与游标，`SyncResult` 计数字段与真实侧对齐：

**`mini_weknora/datasource.py · 第 27–45 行`（mini 内核）**

```python
CONNECTORS: tuple[str, ...] = (
    "confluence", "dingtalk", "feishu", "gitlab", "ima",
    "nextcloud", "notion", "rss", "seafile", "wecomdrive", "yuque",
)


@dataclass
class ConnectorConfig:
    """连接器配置。"""

    kind: str
    name: str
    options: Dict[str, Any] = field(default_factory=dict)
    cursor: str = ""


@dataclass
class SyncResult:
    """单次同步结果。"""
```

`SyncEngine.sync_once` 先取已有文档按 `source_ref` 建索引，再让连接器按游标取条目：标记删除的条目若已存在则标记删除、计入 deleted，否则跳过；新条目创建入库并记录签名；签名变化的计入 updated，签名不变的计入 skipped；最后把新游标置为上次位置加本次条目数。下面这段是同步主循环：

**`mini_weknora/datasource.py · 第 82–105 行`（mini 内核）**

```python
class SyncEngine:
    """同步引擎：对接 store 做增量摄取与删除传播。"""

    def __init__(self, store: MemoryStore, queue: Any = None) -> None:
        self.store = store
        self.queue = queue
        self._signatures: Dict[str, str] = {}

    def sync_once(self, tenant_id: str, kb_id: str, config: ConnectorConfig) -> SyncResult:
        result = SyncResult()
        connector = FakeConnector(config)
        existing = {k.source_ref: k for k in self.store.list_knowledge(tenant_id, kb_id)}
        entries = connector.since(config.cursor)
        last_idx = int(config.cursor) if config.cursor else 0
        for offset, entry in enumerate(entries):
            cursor_idx = last_idx + offset
            if entry["deleted"]:
                if entry["id"] in existing:
                    self.store.mark_knowledge_deleted(tenant_id, existing[entry["id"]].id)
                    result.deleted += 1
                else:
                    result.skipped += 1
                continue
            current = existing.get(entry["id"])
```

对照真实侧，mini 的简化在于不访问真实 HTTP API，条目由伪连接器确定性派生；去重签名、游标推进、删除传播与计数口径与真实契约对齐。RSS 连接器在真实侧把条目 ID 作用域到 feed，避免跨 feed 相同 GUID 碰撞；mini 的外部标识由 kind 加序号派生，同样保证去重键稳定。

连接器注册表之外还有一份元数据注册表，条目携带类型、展示名、描述、优先级、鉴权方式与能力标签。能力标签取值如 `incremental`、`hierarchical`、`deletion_sync`，优先级数值越小前端展示越靠前；RSS 条目名称“RSS / Atom Feed”，描述“Sync articles from RSS/Atom feeds”，鉴权方式 `custom`，能力标签含 `incremental`。前端据此展示哪些连接器支持增量、哪些支持层级目录、哪些支持删除同步。

调度侧，定时同步器用 Redis Pub/Sub 广播数据源变更，频道前缀 `weknora:datasource_scheduler:changed`，发布 TTL 2 秒，最大退避 30 秒；断线后每 5 分钟全量对账数据库，对账重试 3 次。双保险防止重叠同步：运行中标记加确定性 asynq 任务 ID，同一数据源不会被两个 worker 同时拾取。cron 表达式为空表示手动不同步，解析失败返回 `invalid cron expression %q`。同步日志默认保留 30 天，凭据配置以 AES-256-GCM 加密，第 21 章讲凭据加密时回到这一约定。

条目模型上，`FetchedItem` 的 `Content` 是字节内容，`ContentType` 标记类型，`FileName` 与 `URL` 定位来源，`UpdatedAt` 与 `CreatedAt` 供增量比对，`Metadata` 携带附加属性；`SourceResourceID` 回填来源节点。删除传播时，`IsDeleted` 条目标记本地文档删除；`DeletionFailed` 是 `Failed` 子集，记录删除传播失败的条目，游标越过失败条目后通常只能等下一次全量同步重试。mini 把这些字段压成条目字典，签名用于判断内容是否变化，游标用序号串表示。

11 个落地连接器按来源类型可分三组。文档协作类：feishu（内部再分 core、drive、wiki 三子包）、yuque、notion、confluence、nextcloud、seafile、wecomdrive；代码与协作类：gitlab、dingtalk；聚合类：ima、rss。飞书连接器按文档类型分别走 core 文档、云盘与知识库 wiki；语雀按文档树拉取；Notion 按页面数据库分页；RSS 按 feed 解析条目列表。每个连接器在 `ListResources` 中回填目录层级，`ResolveResourceAncestors` 把已选节点解析成路径面包屑，供分块与引用时定位来源。

数据源生命周期上，`DataSource` 记录绑定的知识库、类型、加密配置、cron 调度、同步模式、状态、冲突策略与删除开关；新建后由调度器按 cron 触发，手动触发可绕过 cron。同步日志保留 30 天，记录每次同步的计数、耗时与失败条目；凭据配置 AES-256-GCM 加密，配置项不出现在明文日志。冲突策略 `overwrite` 以源端内容覆盖本地，另一策略保留本地手工编辑；删除开关关闭时，源端删除不传播到本地。mini 不做调度与加密，配置以明文字典保存，只保留同步模式、冲突策略与删除开关的契约字段。

去重签名口径上，真实侧条目用 `ExternalID` 稳定标识，签名由内容哈希或更新时间生成；签名不变计入 skipped，签名变化计入 updated，外部标识首次出现计入 created。增量游标可以是时间戳、偏移量或厂商私有分页标识，统一放在 `SyncCursor.ConnectorCursor` 映射中；全量同步忽略游标，重新比对全部条目。RSS 连接器把条目 ID 作用域到 feed，避免跨 feed 相同 GUID 碰撞；gitlab 按仓库与路径作用域，避免跨仓库重名路径混淆。连接器连通性校验在 `Validate` 方法中完成，测试凭据权限与网络可达，校验失败返回明确错误；目录懒加载避免一次性拉取整棵文档树，大库只在展开节点时取子级。

同步并发与失败边界上，运行中标记配合确定性 asynq 任务标识防止同一数据源被两个 worker 重复拾取；`Validate` 只做凭据权限与网络可达性探测，不在该步骤落库凭据。增量游标在条目成功处理后才推进，若本轮拉取异常中断，游标停留在上一 checkpoint，下一次从该位置续传，避免失败条目被游标越过。六类占位类型没有对应连接器实现，注册表与元数据清单中不挂载，前端不作为可选项展示。

### 四、动手验证

运行命令：`.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_02`。快照 `outputs/expected/demo_02_datasource_sync.txt` 中，2.1 节打印 11 个连接器：confluence、dingtalk、feishu、gitlab、ima、nextcloud、notion、rss、seafile、wecomdrive、yuque，`connector_count` 为 11。

2.2 节首次同步（空游标）：配置 kind 为 `feishu`，名称“飞书制度库”，游标为空；结果 `added: 2`、`deleted: 0`、`new_cursor: "3"`、`skipped: 1`、`updated: 0`。2.3 节断点续传，since 游标为 `3`，结果 `added: 0`、`deleted: 0`、`new_cursor: "3"`、`skipped: 0`、`updated: 0`，即游标之后没有新条目。2.4 节全量重拉，签名不变，结果 `added: 0`、`deleted: 0`、`skipped: 3`、`updated: 0`，三条全部跳过。

2.5 节删除传播：结果 `added: 0`、`deleted: 1`、`skipped: 2`、`updated: 0`；已有文档中 `doc-3` 的 `deleted` 为 true，`doc-1`、`doc-2` 仍为 false。2.6 节伪连接器条目：`notion-1` 签名 `sig-1` 未删除，`notion-2` 签名 `sig-2` 已删除；游标 `1` 之后只返回 `notion-2`。

小实验（不改快照）：把 `FakeConnector` 的 `total` 选项改为 4，观察同步结果中 added 与 skipped 的变化；对照 `SyncResult` 字段，确认 deleted 条目在已存在时计入 deleted、不存在时计入 skipped。

快照 2.2 到 2.5 节是一条完整的增量同步轨迹，建议按时间顺序核对计数。首次空游标拉到 3 条候选，其中 2 条新增、1 条跳过，新游标为 `3`；第二次以 `3` 为 since 游标，游标之后无条目，全部返回空；全量重拉时三条签名都未变，计入 skipped；最后一条标记删除，本地已存在故计入 deleted，其余两条 skipped。这个轨迹对应真实侧的去重签名机制：签名不变不重复入库，签名变化计入 updated，源端删除传播到本地删除。

2.6 节说明伪连接器的游标语义：空游标返回全部条目，非空游标返回序号之后的条目；`notion-2` 虽被标记删除，仍会出现在 since 结果里，由同步引擎判断本地是否存在再决定删除还是跳过。真实侧连接器的游标可以是时间戳、偏移量或厂商私有分页标识，统一封装在 `SyncCursor.ConnectorCursor` 映射中；mini 用序号串镜像这一结构。

连接器元数据注册表在快照 2.1 节只打印类型名，完整元数据含展示名、描述、优先级、鉴权方式与能力标签；能力标签如 `incremental`、`hierarchical`、`deletion_sync` 决定前端是否展示“支持增量”“支持层级目录”“支持删除同步”标记。mini 清单只保留 11 个落地类型，未实现占位不进入注册表，对照真实侧 20 个类型常量时应注意落地目录与常量集合的差异。

### 五、自测题与答案

1. 真实侧落地连接器目录有多少个？类型常量有多少个？哪些类型是未实现占位？
答：落地目录 11 个（confluence、dingtalk、feishu、gitlab、ima、nextcloud、notion、rss、seafile、wecomdrive、yuque）；类型常量 20 个；github、google_drive、onedrive、web_crawler、slack、imap 六类为未实现占位，见 `internal/types/datasource.go#L21-L47` 与 `internal/datasource/connector/` 目录。

2. Connector 接口中 `FetchIncremental` 的返回包含哪两部分？
答：返回增量拉取的条目列表 `[]types.FetchedItem` 与下一游标 `*types.SyncCursor`，见 `internal/datasource/connector.go` 接口方法签名。

3. 数据源默认同步模式、冲突策略与删除同步开关分别是什么？
答：同步模式默认 `incremental`，冲突策略默认 `overwrite`，默认同步源端删除（`sync_deletions` 默认 true），见 `internal/types/datasource.go` DataSource 结构体对应字段默认值。

4. `FetchedItem` 用哪个字段做去重？哪个字段触发删除传播？
答：`ExternalID` 用于去重与增量比对，`IsDeleted` 触发删除传播；`RetryOnFailure` 标记失败条目是否要求重试，见 `internal/types/datasource.go` FetchedItem 结构体。

5. mini 同步引擎中签名不变的条目计入哪个结果字段？删除标记条目在本地不存在时计入哪个字段？
答：签名不变计入 `skipped`；删除标记条目在本地不存在时也计入 `skipped`，存在时计入 `deleted`，见 `mini_weknora/datasource.py` `SyncEngine.sync_once` 分支与快照 `demo_02` 2.4、2.5 节。

## 第 3 章 上传与异步链路：API→队列→docreader→分块→向量化→入库

### 一、本章目标与前置

本章要回答：文件上传后请求经过哪些校验，任务如何进入队列与工作池；主文档任务的阶段依赖 DAG 如何组织，失败如何级联；任务重试、超时与状态如何约定；mini 任务队列如何镜像入队、领取、心跳、确认、重试与租约回收。前置概念是异步任务：接口返回受理结果，实际处理由后台 worker 拾取执行，任务状态可查询、可重试、可回收。

本章对应摄取链路的调度环节，第 4 章进入 DocReader 解析，第 5 章讲分块。读本章时先建立阶段顺序：API 受理、入队、解析、分块、嵌入、多模态、后处理、入库发布。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 工作池（WorkerPool） | 按职责划分的并发消费池，含 core、postprocess、enrichment、maintenance、shared、wiki | internal/types/task.go |
| 队列（Queue） | 任务投递的物理通道，业务名与 Redis 键名部分保留旧名兼容 | internal/types/task.go |
| 任务类型 | 按“域:动作”命名的任务标识，主链路为 document:process | internal/types/task.go |
| 阶段 DAG | docreader、chunking、embedding、multimodal、postprocess 五阶段及其依赖关系 | internal/types/knowledge_span.go |
| 任务选项 | 队列、超时、最大重试等 asynq 选项封装 | internal/application/service/knowledge_task_options.go |
| TaskQueue | mini 内存任务队列，支持优先级、租约、重试与死信 | mini_weknora/tasks.py |
| run_ingest | mini 五阶段摄取函数：parse→chunk→embed→index→publish | mini_weknora/tasks.py |
| 租约回收 | worker 领取任务后持锁，心跳过期后任务回到 pending 可被重新领取 | mini_weknora/tasks.py |

### 三、真实源码逐段讲解

真实侧摄取阶段以依赖 DAG 组织。`internal/types/knowledge_span.go` 定义五个阶段：docreader 无上游，chunking 依赖 docreader，embedding 与 multimodal 都依赖 chunking 且相互独立，postprocess 等待 embedding 与 multimodal 都完成。下面这段是阶段常量与依赖表：

**`internal/types/knowledge_span.go · 第 43–62 行`（真实源码）**

```go
	StageDocReader   = "docreader"
	StageChunking    = "chunking"
	StageEmbedding   = "embedding"
	StageMultimodal  = "multimodal"
	StagePostProcess = "postprocess"
)

// AllStages is the canonical, ordered stage list. Used by the API layer
// to synthesize "pending" placeholders so the timeline always renders five
// segments even before parsing starts.
var AllStages = []string{
	StageDocReader,
	StageChunking,
	StageEmbedding,
	StageMultimodal,
	StagePostProcess,
}

// StageDependencies declares the DAG between stages. Used by the tracker
// to cascade-cancel dependents when a stage fails — a Chunking failure
```

依赖陷阱要特别注意：multimodal 不依赖 embedding，二者共享 chunking 上游且相互独立，多模态处理不论向量索引配置是否开启都会启动；postprocess 等两者都完成。阶段失败会级联取消下游，时间线只展示受影响阶段，而不是留下三个等待中的 spinner。主文档任务之外，摘要、问题生成、图像多模态、后处理等都是派发的富化子任务，任务类型按“域:动作”命名。

任务选项在真实侧封装为 asynq 选项。主文档任务默认投递到默认队列，超时取文档处理超时配置，最大重试 3 次；后处理队列独立投递，最大重试 3 次，超时 30 分钟。下面这段是任务选项函数：

**`internal/application/service/knowledge_task_options.go · 第 11–24 行`（真实源码）**

```go
func documentProcessTaskOptions(cfg *config.Config, extra ...asynq.Option) []asynq.Option {
	opts := []asynq.Option{
		asynq.Queue(types.QueueDefault),
		asynq.Timeout(config.DocumentProcessTimeout(cfg)),
		asynq.MaxRetry(3),
	}
	opts = append(opts, extra...)
	return opts
}

func knowledgePostProcessTaskOptions() []asynq.Option {
	return []asynq.Option{
		asynq.Queue(types.QueuePostProcess),
		asynq.MaxRetry(3),
```

超时是两级结构：主文档任务总预算默认 2 小时，可由知识库配置覆盖；DocReader RPC 单独 30 分钟上限，避免挂死的解析请求烧穿整个任务预算。worker 执行时先解析任务载荷，从重试上下文取重试次数与最大重试次数，判断是否最后一次重试；知识记录不存在时直接 ack 丢弃，保证幂等。队列物理名上，维护队列业务名是 maintenance，Redis 键名保留旧值 `low`，以便滚动部署期间旧版本任务仍可被消费。

工作池默认并发：core 8、postprocess 2、enrichment 12、maintenance 4、shared 6、wiki 8，shared 池可借调 core 与 enrichment 的空闲容量。上传入口先校验知识库权限，仅组织角色 admin 与 editor 可创建知识，权限不足返回 `No permission to create knowledge`；再校验文件体积，上限走 env `MAX_FILE_SIZE_MB`，缺省 50MB。体积旋钮刻意不做成运行时设置，因为 nginx、docreader 与浏览器 bundle 都在容器启动时缓存该值，运行时改 UI 旋钮会导致两侧静默不一致。

mini 侧把任务队列与五阶段管线压在 `tasks.py`。`STAGES` 固化顺序 parse、chunk、embed、index、publish；`TaskQueue` 用内存 dict 保存任务，支持入队、领取、心跳确认、失败重试与租约回收：

**`mini_weknora/tasks.py · 第 29–50 行`（mini 内核）**

```python
STAGES: tuple[str, ...] = (
    TaskStage.PARSE.value,
    TaskStage.CHUNK.value,
    TaskStage.EMBED.value,
    TaskStage.INDEX.value,
    TaskStage.PUBLISH.value,
)


class TaskQueue:
    """内存任务队列：优先级、租约、重试、死信。"""

    def __init__(
        self,
        workers: int = 4,
        max_retry: int = 3,
        lease_seconds: int = 60,
        clock: Optional[Callable[[], int]] = None,
    ) -> None:
        self.workers = workers
        self.max_retry = max_retry
        self.lease_seconds = lease_seconds
```

`run_ingest` 每次摄取都新建自己的 Knowledge，不复用知识库内上一篇的 knowledge_id；依次执行解析、分块、嵌入、索引写入与发布落库，任一阶段失败抛 `ValidationError` 由上层入队重试。下面这段是管线主体：

**`mini_weknora/tasks.py · 第 130–160 行`（mini 内核）**

```python
def run_ingest(
    store: MemoryStore,
    queue: TaskQueue,
    tenant_id: str,
    kb_id: str,
    name: str,
    content: str,
    index: Optional[HybridIndex] = None,
    embedder: Optional[HashEmbedding] = None,
    chunk_config: Optional[ChunkConfig] = None,
) -> Dict[str, Any]:
    """五阶段摄取：parse → chunk → embed → index → publish。

    每阶段的中间产物在返回结果里可见；阶段失败抛 ValidationError（由上层入队重试）。
    """
    index = index or HybridIndex()
    embedder = embedder or HashEmbedding()
    chunk_config = chunk_config or ChunkConfig()

    # 每次摄取都新建自己的 Knowledge（文档），不复用 KB 内上一篇的 knowledge_id。
    knowledge = store.create_knowledge(tenant_id, kb_id, name, source_type="upload")
    knowledge_id = knowledge.id

    # 1. parse
    parsed = parse_document(name, content)
    if parsed.error:
        raise ValidationError(f"parse stage failed: {parsed.error}")

    # 2. chunk
    chunks = chunk_document(parsed, chunk_config, tenant_id, kb_id, knowledge_id)
    if not chunks:
```

对照真实侧，mini 不做 DB pending ops 与 asynq 调度，队列状态在内存中；重试到上限后进入 dead 状态，不自动重入队；租约按可注入时钟判定过期，回收后任务回到 pending。真实侧的死信仓储、任务状态机与并发限幅在第 22 章异步与可观测展开，本章只对齐主线契约。

上传入口在 handler 层先做两道校验：先 `validateKnowledgeBaseAccess` 取知识库、有效租户与权限，权限不是组织角色 admin 或 editor 时返回 `No permission to create knowledge`；再取体积上限，缺省 50MB，可由 env `MAX_FILE_SIZE_MB` 覆盖。任务类型按“域:动作”命名，主链路是 `document:process`，富化子任务包括 `summary:generation`、`question:generation`、`image:multimodal`、`knowledge:post_process`、`datasource:sync`、`wiki:ingest`、`wiki:finalize`、`memory:extract` 等，共 23 个任务类型常量。队列共 11 个，默认队列、聊天附件、后处理、摘要、多模态、图谱、问题、同步、维护、Wiki、记忆；维护队列业务名 `maintenance`，Redis 物理键名保留旧值 `low`。

worker 执行主文档任务时先反序列化载荷，从重试上下文取重试次数与最大重试次数；Lite 执行器不提供 asynq 重试计数时，用注入的任务重试元数据兜底。知识记录不存在时直接 ack 丢弃，保证重复投递幂等。分块入库前先清洗非法 UTF-8：解析产物与手工条目可能含残缺字节，嵌入提供商与 tracing、数据库驱动要求合法 UTF-8，内容、上下文头与图片 URL 都先清洗再落库与向量化。mini 侧没有这层清洗，教学语料本身是合法 UTF-8。

工作池并发上，core 8、postprocess 2、enrichment 12、maintenance 4、shared 6、wiki 8，shared 池可借调 core 与 enrichment 空闲容量；队列与工作池的对应关系由任务选项指定。阶段失败级联取消下游，时间线按 DAG 展示受影响范围；任务状态在真实侧还有 pending、processing、completed、failed 等，富化中间态 `finalizing` 表示主解析完成、子任务仍在跑，文档已可检索。

上传受理链路在 handler 层收口：先校验知识库归属与组织角色，admin 与 editor 可创建知识，其余角色返回 `No permission to create knowledge`；再校验文件体积，上限由 env `MAX_FILE_SIZE_MB` 缺省 50MB；通过后创建 Knowledge 记录并派发 `document:process` 任务，接口立即返回受理标识，不等待解析完成。附件上传在聊天场景走同一受理链路，绑定会话而非知识库；数据源同步触发的条目走 `datasource:sync` 任务，Wiki 条目走 `wiki:ingest` 与 `wiki:finalize` 两个任务接力。

任务状态机上，任务入队后为 pending，被 worker 领取后 processing；成功完成置 completed，失败按重试次数进入重试态，重试到上限置 failed 并进入死信仓储。富化子任务在主文档入库后派发：摘要生成、问题生成、图片多模态、实体关系抽取等，子任务失败不阻塞主文档检索；`finalizing` 中间态表示主解析与入库完成，子任务仍在跑。任务选项封装 asynq 的队列、超时、重试与保留策略；主文档任务默认队列、超时 2 小时、最大重试 3 次，后处理独立队列、超时 30 分钟、最大重试 3 次。

mini `TaskQueue` 的状态流转与之一一对齐：`enqueue` 入队 pending，`claim` 领取并写 `leased_by` 与租约，`heartbeat` 续期，`complete` 置 completed，`fail` 按重试计数置 retrying 或 dead，`reclaim_expired` 扫描租约过期任务回 pending。`run_ingest` 五阶段中任一阶段失败抛 `ValidationError`，由任务队列 catch 后进入重试；mini 不接 asynq 与 Redis，队列状态在进程内存，重启即丢失，这一简化在第 22 章可观测章节与真实侧持久化任务表对照。

任务类型与队列映射上，主链路 `document:process` 投 core 队列；摘要、问题生成、图片多模态、实体关系等富化子任务投 enrichment 队列；后处理投 postprocess 队列；数据源同步、Wiki 摄取与定稿、记忆抽取各有专用队列。工作池并发按池分配，core 8、postprocess 2、enrichment 12、maintenance 4、shared 6、wiki 8，shared 池可借调空闲容量。任务选项封装 asynq 队列、超时、重试与保留策略，主文档任务与后处理分别独立配置；定时对账与重连由 maintenance 池承担。mini 把这些队列压成单条内存队列，任务类型字符串 `ingest` 对应主链路，不区分富化子任务投递目标。

幂等与失败兜底上，worker 反序列化载荷后先查知识记录，记录不存在时直接 ack 丢弃，避免重复投递产生重复产物；失败条目按重试上限重投，超限进入死信仓储供人工排查。富化子任务失败不阻塞主文档检索，主链路失败则级联取消下游阶段。上传入口的权限与体积校验在入队前完成，非法请求不进入队列；任务超时按两级预算控制，主文档总预算与 DocReader RPC 上限分别约束，避免单个挂死请求烧穿 worker 容量。

### 四、动手验证

运行命令：`.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_03`。快照 `outputs/expected/demo_03_ingest_async.txt` 中，3.1 节打印五阶段 `["parse", "chunk", "embed", "index", "publish"]`；首次摄取结果 `chunks: 6`、`images: 0`、`knowledge_id: "doc-1"`、`ocr_events: 0`、`tables: 1`；第二次摄取 `chunks: 4`、`knowledge_id: "doc-2"`，`independent_knowledge` 为 true，即两次摄取各自新建文档；索引统计 `by_kb: {"kb-1": 10}`、`records: 10`、`terms: 732`。

3.2 节任务队列：任务 `task-1` 被 `worker-1` 领取，状态 `completed`，类型 `ingest`。3.3 节失败重试，`max_retry=3`：第一次失败错误文案 `parse stage failed: unsupported file`，`retry: 1`，状态 `retrying`；第二次 `retry: 2`，仍 `retrying`；第三次 `retry: 3`，状态 `dead`。3.4 节租约回收：心跳过期后回收 `["task-1"]`，任务 `leased_by` 为空、状态回到 `pending`。

小实验（不改快照）：查看 `TaskQueue` 的 `claim`、`heartbeat`、`fail`、`reclaim_expired` 方法，对照快照 3.2 到 3.4 的状态流转；把 `max_retry` 改为 2，观察 dead 前的重试次数。

快照 3.1 节两次摄取各自新建文档，是理解“每次摄取独立文档”的关键：第一次 `doc-1` 切 6 块，第二次 `doc-2` 切 4 块，`independent_knowledge` 为 true，索引统计合并为 10 条记录。真实侧一份源文档对应一条 Knowledge，分块挂在其 `knowledge_id` 下；mini 的 `run_ingest` 每次调用都 `create_knowledge` 新建条目，不复用知识库内上一篇的 knowledge_id。

3.3 节重试轨迹对应真实侧的重试上限：错误来自解析阶段不支持的文件，第一次失败后进入 `retrying`，重试计数 1、2、3 后进入 `dead`；真实侧死信仓储保留超限任务供排查，mini 只在内存中标记 dead。3.4 节租约回收对应真实侧的 worker 持锁与心跳：领取任务后设置租约，心跳续期，过期未续则任务回到 pending 可被其他 worker 领取；mini 用可注入时钟序数化时间，不使用 wall clock，保证快照可复现。

3.1 节阶段序列 `parse、chunk、embed、index、publish` 对应真实侧 DAG 的 docreader、chunking、embedding、multimodal、postprocess 等阶段；mini 把多模态并入 index 前的统一阶段，不再区分 embedding 与 multimodal 两条并行上游。`images: 0` 与 `ocr_events: 0` 表示本次解析没有抽出图片与 OCR 事件，`tables: 1` 表示抽出一张二维表格；第二次摄取 `chunks: 4` 是另一篇文档的独立分块，两次结果在索引统计中合并为 10 条记录。3.2 节任务 `task-1` 类型 `ingest`、领取者 `worker-1`、状态 `completed`，对应真实侧 core 工作池拾取主文档任务并成功完成；快照不打印队列名与并发数，这些口径以源码锚点为准。

### 五、自测题与答案

1. 摄取五阶段在 mini `STAGES` 中的顺序是什么？
答：parse、chunk、embed、index、publish，见 `mini_weknora/tasks.py` `STAGES` 常量与快照 `demo_03` 3.1 节。

2. 真实侧阶段 DAG 中 multimodal 与 embedding 的依赖关系是什么？
答：二者都依赖 chunking，相互独立；postprocess 等待 embedding 与 multimodal 都完成，见 `internal/types/knowledge_span.go` `StageDependencies` 映射。

3. 主文档任务默认最大重试次数是多少？后处理队列超时多少分钟？
答：主文档任务 `MaxRetry(3)`；后处理队列最大重试 3 次、超时 30 分钟，见 `internal/application/service/knowledge_task_options.go` 两个选项函数。

4. 两级超时分别是多少？为什么 DocReader RPC 要单独设上限？
答：主文档任务总预算默认 2 小时，DocReader RPC 单独 30 分钟上限；避免挂死的解析请求烧穿整个任务预算，见 `internal/config/config.go` `DefaultDocumentProcessTimeout` 与 `knowledge_process.go` 超时封装。

5. mini 中任务重试到上限后进入什么状态？租约过期后回到什么状态？
答：重试到上限进入 `dead`；租约心跳过期后被 `reclaim_expired` 回收，回到 `pending`，`leased_by` 清空，见 `mini_weknora/tasks.py` 与快照 `demo_03` 3.3、3.4 节。

## 第 4 章 DocReader 解析服务：文档转 Markdown、网页抓取、图片抽取、OCR/表格

### 一、本章目标与前置

本章要回答：DocReader 作为独立 gRPC 服务对外暴露哪些契约，请求与响应消息携带哪些字段；解析引擎注册表与文件类型映射如何组织；端口、并发、体积上限与超时等默认值如何约定；图片预处理与认证传输如何处理；mini 解析模块如何镜像这套契约。前置概念是文档解析：把 PDF、Word、Excel、PPT、HTML、Markdown、图片等异构源文件转成归一化 Markdown，并把表格、图片、OCR 文本作为独立产物带出。

本章承接第 3 章异步链路，任务进入 docreader 阶段后调用本服务；解析产物在第 5 章进入分块。读本章时区分 Go 侧接口契约与 Python 侧服务实现：业务编排只依赖 Go 接口，远程细节由 gRPC 客户端封装。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| DocReader 服务 | gRPC 解析服务，提供 Read、ReadStream、ListEngines、PreprocessImage、GetInfo 五个 RPC | docreader/proto/docreader.proto |
| ReadRequest | 解析请求消息，含文件内容、文件名、类型、URL、标题、配置与请求标识 | docreader/proto/docreader.proto |
| ImageRef | 图片引用，优先存储键，内联数据兜底 | docreader/proto/docreader.proto |
| 解析引擎 | builtin、markitdown、opendataloader 三个注册表引擎及其文件类型映射 | docreader/parser/registry.py |
| PreprocessLimits | 图片预处理上限：像素、边长与线程数 | docreader/preprocess.py |
| ParsedDocument | mini 解析结果，含 Markdown、表格、图片、块、OCR 事件与错误 | mini_weknora/docreader.py |
| html_to_markdown | mini 极简 HTML 到 Markdown 转换，覆盖标题、列表、表格、段落 | mini_weknora/docreader.py |
| ocr_fix | mini 确定性 OCR 纠错词表，返回纠正文本与事件列表 | mini_weknora/docreader.py |

### 三、真实源码逐段讲解

gRPC 契约在 proto 文件中定义。`docreader/proto/docreader.proto` 的 `DocReader` 服务提供五个 RPC：`Read` 单请求解析，`ReadStream` 流式返回（先发一条元数据消息再逐图发消息，避免超大扫描件触达单消息上限），`ListEngines` 列出可用引擎，`PreprocessImage` 拉直裁剪拍照页，`GetInfo` 报告构建身份。下面这段是服务定义头部：

**`docreader/proto/docreader.proto · 第 5–25 行`（真实源码）**

```text
option go_package = "github.com/Tencent/WeKnora/internal/docreader/proto";

service DocReader {
  rpc Read(ReadRequest) returns (ReadResponse) {}
  // ReadStream is the streaming counterpart of Read. It first emits one
  // ReadStreamResponse carrying the parse metadata (markdown / metadata /
  // error), then emits one message per image. This keeps every gRPC message
  // small so large scanned PDFs (hundreds of page images, far exceeding the
  // unary message-size cap) can be returned without RESOURCE_EXHAUSTED. Parsers
  // that support incremental images can render and send a bounded number of
  // pages at a time instead of retaining the full image set in the server.
  rpc ReadStream(ReadRequest) returns (stream ReadStreamResponse) {}
  rpc ListEngines(ListEnginesRequest) returns (ListEnginesResponse) {}
  // PreprocessImage straightens and crops a photographed page so that OCR sees
  // an upright, content-tight image. The caller sends the raw photograph and
  // receives either the corrected page or a verdict that this input is not a
  // page worth correcting — never an error for "not correctable", because the
  // caller's fallback (use the original bytes) is a normal outcome rather than
  // a failure to report.
  rpc PreprocessImage(PreprocessImageRequest) returns (PreprocessImageResponse) {}
  // GetInfo reports the build identity of the running docreader instance.
```

消息字段上，`ReadRequest` 传 `file_content`、`file_name`、`file_type`、`url`、`title`、`config`、`request_id`；文件模式传内容，URL 模式传地址。`ImageRef` 含文件名、原始引用、MIME 类型、存储键与内联数据，图片优先走存储键从共享存储下载，内联数据兜底。`ReadStream` 的注释说明流式消息按图片逐条发送，解析器可只渲染有限页数，不在服务端保留全部图片集；`PreprocessImage` 返回“无需纠正”判定是正常结果，调用方不能记为错误。

服务端实现持有解析器与预处理执行器：`DocReaderServicer` 初始化 `Parser` 与 `PreprocessRunner`，预处理镜像拉直裁剪走独立线程池，预留一个准入线程在繁忙时拒绝请求。gRPC 启动用线程池执行器，按配置设置收发消息上限与 TCP 读缓冲，拦截器列表含认证拦截器；TLS 加载失败直接退出，不静默降级明文。

配置默认值在 `docreader/config.py`：gRPC worker 默认 4，文件体积上限默认 50MB，端口默认 50051；消息上限为文件 MB 数加 1MB，给 protobuf 字段标签、文件名与帧留余量。下面这段是默认值读取：

**`docreader/config.py · 第 143–149 行`（真实源码）**

```python
    grpc_max_workers = _get_int(["DOCREADER_GRPC_MAX_WORKERS", "GRPC_MAX_WORKERS"], 4)
    grpc_max_file_size_mb = (
        _get_int(["DOCREADER_GRPC_MAX_FILE_SIZE_MB", "MAX_FILE_SIZE_MB"], 50)
        * 1024
        * 1024
    )
    grpc_port = _get_int(["DOCREADER_GRPC_PORT", "PORT"], 50051)
```

解析引擎注册表登记三个引擎：builtin 覆盖 docx、doc、wps、pdf、md、markdown、xlsx、xls、et、epub、html、htm、mhtml、xmind 与图片类型，ppt、pptx、dps 路由到 MarkItDown 解析器；markitdown 引擎覆盖 csv 等类型；opendataloader 只覆盖 PDF 版面分析。类型级兜底表把 ppt、pptx、dps、csv 固定到 markitdown；请求引擎解析不了某类型时，先回退类型级默认引擎，再回退 builtin，而不是直接抛错。图片预处理上限为像素 1600 万、边长 2000，超上限按边长封顶缩放，预处理线程数默认 1。

认证上，DocReader 支持 gRPC 令牌或双向 TLS；显式开启 TLS 但证书、密钥或 CA 缺失或加载失败时抛 `TLSConfigError` fail-fast，避免静默降级明文。Go 侧 `DocReader` 接口只暴露 `Read`，扩展接口 `DocumentReader` 补充断线重连、连接状态、引擎发现与图片预处理；业务编排层只依赖接口，不感知远程细节。

响应消息字段上，`ReadResponse` 携带 `markdown_content` 归一化正文、`image_refs` 图片引用列表、`image_dir_path` 图片目录、`metadata` 附加元数据、`error` 错误文案与 `source_blocks` 原文定位块。`SourceBlock` 用 Unicode 码点偏移 `start`、`end`（end 排他）把正文片段绑回原文位置，`locator_json` 是 JSON 编码定位符，如 `{"type":"pdf","page":3,"bbox":[x0,y0,x1,y1]}`，页码 1 起、bbox 为页面比例、原点左上；引用回溯时由定位符打开源文件对应页与区域。流式响应 `ReadStreamResponse` 用 oneof 区分首帧 `meta` 与后续图片帧，首帧 `ReadStreamMeta` 带图片总数（best-effort，未知为 0）。

`PreprocessImage` 响应除纠正后的 JPEG 图片外，还返回诊断字段：`fallback_needed` 为真时调用方保留原始字节；`theta` 为主倾斜角（度），`residual` 为对齐后残余倾斜，大于 2 表示低质量；`flip` 标记是否做过 180 度翻转，`n_boxes` 与 `n_kept` 为检测与保留的文本框数，`status` 取 `ok`、`no_text`、`low_quality` 供日志与指标。这些诊断不进入检索正文，只用于预处理质量调优。`ReadConfig` 含 `parser_engine` 与 `parser_engine_overrides` 映射；图片持久化已由 Go 应用侧处理，proto 中图片存储字段已保留编号 3 向后兼容。

mini 侧把解析压成进程内函数。`ParsedDocument` 承载归一化 Markdown、二维表格、图片列表、块列表、OCR 事件与错误字段；解析异常不抛出，写入 `error` 字段，对齐真实服务“单文件失败不拖垮批次”的契约：

**`mini_weknora/docreader.py · 第 44–60 行`（mini 内核）**

```python
class ParsedDocument:
    """解析结果。

    Attributes:
        kind: 源文件种类。
        markdown: 归一化后的 Markdown 文本。
        tables: 表格列表，每项为二维 list[list[str]]。
        images: 图片列表 [{alt, src}]。
        blocks: 顶层块列表（段落 / 标题 / 表格行）。
        ocr_events: OCR 纠错事件列表 [{from, to, position}]。
        error: 解析失败原因（成功为空串）。
    """

    kind: str = ParsedKind.UNKNOWN.value
    markdown: str = ""
    tables: List[List[List[str]]] = field(default_factory=list)
    images: List[Dict[str, str]] = field(default_factory=list)
```

`parse_document` 按扩展名分派：HTML 走 `html_to_markdown`，CSV 走 CSV 解析，其余作为 Markdown 或文本；可选跑 `ocr_fix` 纠错，再抽取表格、图片与块。下面这段是解析入口：

**`mini_weknora/docreader.py · 第 182–205 行`（mini 内核）**

```python
def parse_document(name: str, content: str, ocr: bool = True) -> ParsedDocument:
    """解析入口：按扩展名分派，产出 :class:`ParsedDocument`。

    解析异常不抛出，而是写入 ``error`` 字段（对齐真实服务「单文件失败不拖垮批次」）。
    """
    kind = _detect_kind(name)
    if kind == ParsedKind.UNKNOWN.value:
        return ParsedDocument(kind=kind, error=f"unsupported file: {name}")
    try:
        if kind == ParsedKind.HTML.value:
            markdown = html_to_markdown(content)
        elif kind == ParsedKind.CSV.value:
            return _parse_csv(content)
        else:
            markdown = content
        ocr_events: List[Dict[str, str]] = []
        if ocr:
            markdown, ocr_events = ocr_fix(markdown)
        tables = extract_tables(markdown)
        images = extract_images(markdown)
        blocks = [b for b in markdown.split("\n\n") if b.strip()]
        return ParsedDocument(
            kind=kind,
            markdown=markdown,
```

对照真实侧，mini 是教学镜像：HTML 转换只覆盖标题、列表、表格与段落，OCR 词表是演示 stub，不接真实 OCR 服务，图片不做预处理拉直。真实侧的引擎注册表、类型兜底、预处理线程池与 TLS fail-fast 在本节源码锚点中对照阅读；mini 快照里的错误文案与结构只核对契约形态，不反推真实服务运行输出。

服务端装配上，`DocReaderServicer` 持有 `Parser` 与预处理执行器：预处理执行器线程数为预处理上限 worker 数加 1，线程名前缀 `image-preprocess`，预留一个准入线程在繁忙时拒绝请求。gRPC 服务用 `RequestThreadPoolExecutor` 启动，线程数取配置；消息上限同时作用于收发两端，TCP 读缓冲设 4MB；拦截器列表含认证拦截器，服务注册到 `add_DocReaderServicer_to_server`。TLS 凭证加载失败直接 `sys.exit(1)`，不降级明文，这一 fail-fast 原则与第 21 章凭据、第 25 章安全边界一致。

引擎注册表按文件类型映射。builtin 引擎登记 docx 用 Docx2Parser，doc、wps 用 DocParser，pdf 用 PDFParser，md、markdown 用 MarkdownParser，xlsx、xls、et 用 ExcelParser，epub 用 EPUBParser，html、htm 用 HTMLParser，mhtml 用 MHTMLParser，xmind 用 XMindParser，图片类型归入内置图片解析；ppt、pptx、dps 路由到 MarkitdownParser。markitdown 引擎覆盖 csv 等类型，opendataloader 只覆盖 PDF 版面分析且需 Java 11 以上。类型级兜底表在请求引擎解析不了该类型时先生效，再回退 builtin，避免直接抛 ValueError。

图片预处理上限 `PreprocessLimits`：像素 1600 万、边长 2000、worker 默认 1；超上限按边长封顶缩放。请求与响应的图片引用优先存储键，内联数据兜底；`PreprocessImage` 返回的 fallback 判定是正常结果，调用方必须把“无需纠正”当普通结果处理。Go 侧扩展接口 `DocumentReader` 在 `DocReader` 之上补充 `Reconnect`、`IsConnected`、`ListEngines`、`PreprocessImage`，业务编排通过接口持有客户端，断线重连与引擎发现对上层透明。

配置对称口径上，Python 侧消息上限为文件 MB 数加 1MB，Go 侧信封余量常量 1MB，文件上限取 env `MAX_FILE_SIZE_MB` 缺省 50MB；两侧不对称会导致消息在一侧截断、另一侧按完整体积处理。DocReader RPC 超时 30 分钟，独立于主文档任务 2 小时总预算，第 3 章已展开两级超时。

请求与响应的边界还有几条失败路径要分清。文件模式与 URL 模式二选一，`file_content` 与 `url` 不会同时有效；`request_id` 贯穿一次解析的日志追踪。流式首帧的图片总数是 best-effort，未知时记 0，调用方不能凭该数推断图片是否抽取完整。`SourceBlock` 的 `start`、`end` 是 Unicode 码点偏移且 end 排他，`locator_json` 的 bbox 以页面比例表示、原点在左上、页码从 1 起；定位符缺失时只能回到文档级引用，给不出精确区域。opendataloader 引擎仅覆盖 PDF 版面分析且依赖 Java 11 以上运行时，未装运行时该引擎不可用。

### 四、动手验证

运行命令：`.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_04`。快照 `outputs/expected/demo_04_docreader_parse.txt` 中，4.1 节 Markdown 解析：kind 为 `markdown`，表格四行四列（费用类别、一线城市标准、其他城市标准、报销时限；市内交通、住宿、餐补三行），图片为空，`block_count` 为 6，`ocr_events` 为空，error 为空串。

4.2 节 HTML 到 Markdown：输出含表格“档位、评级”与“A 档、优先采购”两行，以及标题“供应商准入说明”与列表“提交资质材料”“现场质量审核”；`html_tables` 为 `[["档位", "评级"], ["A 档", "优先采购"]]`。4.3 节图片抽取：两张图片，`org.png` 描述“组织架构图”，`flow.svg` 描述“流程图”，按 `![alt](src)` 正则抽取。

4.4 节 OCR 纠错：纠正后文本为“0 100 5 50 住宿费”，事件两条：`O` 位置 0 纠正为 `0`，`S` 位置 2 纠正为 `5`。4.5 节错误返回：不支持的扩展名 `slides.ppt` 返回 kind `unknown`、错误文案 `unsupported file: slides.ppt`；CSV 解析 error 为空，表格为 `[["类别", "金额"], ["交通", "80"], ["住宿", "260"]]`。

小实验（不改快照）：把一个 `.txt` 文件名传入 `parse_document`，确认 kind 为 `text`；查看 `extract_tables` 与 `extract_images`，确认表格按管道 Markdown 行抽取、图片按 `![alt](src)` 抽取。

快照 4.1 到 4.5 节覆盖了解析服务的主要产物类型：Markdown 正文、二维表格、图片引用、OCR 事件与错误分支。4.1 节表格四行四列对应制度文档中的费用标准表，`block_count` 6 是按空行切出的顶层块数；`ocr_events` 为空表示本次没有触发纠错词表。4.2 节 HTML 转换保留表格两行与列表两项，`html_tables` 二维结构与 Markdown 表格行一一对应。4.3 节图片 alt 与 src 成对出现，`flow.svg` 虽是矢量图，抽取规则同样按 Markdown 图片语法处理。

4.4 节 OCR 事件记录从哪个字符、在第几个位置纠正成什么；`ocr_fix` 只纠正纯字母独立形态，避免误伤英文单词，事件位置按分词序号记录。4.5 节错误分支分两类：扩展名不识别返回 `unsupported file: <name>`，kind 为 unknown；解析过程异常归一到 `parse failed: <exc>`，不抛异常拖垮批次。真实侧单文件失败不影响同批其他文件，这一契约在 mini 的 error 字段设计上对齐。

快照各产物字段与 proto 响应结构一一对应：`markdown` 对应 `markdown_content`，`tables` 对应从正文抽出的二维表格，`images` 对应 `image_refs`，`blocks` 对应按空行切出的正文块，`ocr_events` 对应 OCR 纠错轨迹，`error` 对应 `error` 字段。4.3 节两张图片 `org.png` 与 `flow.svg` 抽取时同时保留 alt 文本与 src；真实侧图片引用优先 `storage_key`，内联 `image_data` 兜底，mini 不做持久化，图片只保留描述与引用名。4.2 节 HTML 转换输出保留标题层级与列表项，表格二维数组与 Markdown 表格行顺序一致；真实侧 HTML 解析另处理链接、脚本与样式剥离，mini 只保留教学需要的标签子集。

解析服务默认口径上，端口 50051、worker 4、文件上限 50MB，消息上限为文件 MB 数加 1MB 余量；图片预处理像素 1600 万、边长 2000、worker 1。快照未直接打印这些默认值，它们来自 `docreader/config.py` 与预处理上限常量；教学语料为 Markdown、HTML、CSV 与图片引用，未触发大文件与扫描件预处理分支。真实侧引擎注册表按类型回退：请求引擎解析不了类型时先回退类型级默认引擎，再回退 builtin，mini 按扩展名直接分派，不保留多级回退表。请求模式分文件模式与 URL 模式：文件模式传 `file_content`，URL 模式传 `url`，标题与请求标识随请求携带；响应错误归一到 `error` 字段，单文件失败不影响同批其他条目。

### 五、自测题与答案

1. DocReader 服务暴露哪五个 RPC？
答：`Read`、`ReadStream`、`ListEngines`、`PreprocessImage`、`GetInfo`，见 `docreader/proto/docreader.proto` 服务定义。

2. `ReadStream` 为什么采用流式返回？
答：先发一条元数据消息再逐图发消息，避免超大扫描件触达单消息上限；解析器可只渲染有限页数，不在服务端保留全部图片集，见 proto 中 `ReadStream` 注释。

3. DocReader 默认端口、gRPC worker 数与文件体积上限分别是多少？
答：端口默认 50051，worker 默认 4，文件上限默认 50MB，见 `docreader/config.py` `grpc_port`、`grpc_max_workers`、`grpc_max_file_size_mb` 默认值。

4. 真实侧 ppt、pptx、dps、csv 在类型级兜底表中路由到哪个引擎？
答：固定路由到 markitdown 引擎；builtin 引擎内这类文件也实际走 MarkItDown 解析器，见 `docreader/parser/registry.py` `_DEFAULT_ENGINE_BY_TYPE`。

5. mini `parse_document` 遇到不支持的扩展名返回什么？
答：返回 `ParsedDocument`，kind 为 `unknown`，error 为 `unsupported file: <name>`；解析异常归一到 error 字段而不抛出，见 `mini_weknora/docreader.py` 与快照 `demo_04` 4.5 节。

## 第 5 章 分块与知识建模：结构、父子、图片与表格语义、metadata

### 一、本章目标与前置

本章要回答：分块配置包含哪些参数与策略枚举；默认块大小、重叠与分隔符取值及历史合并口径；父子块尺寸派生规则与父块入库不建向量索引的约束；图片块、表格块、FAQ 块的语义建模；metadata 与上下文头如何携带定位信息。前置概念是分块：把长文档切成可检索、可回溯的片段，保留标题层级与上下文，避免块脱离原文后语义残缺。

本章承接第 4 章解析产物，产物块在本章切成 Chunk；第 6 章写入索引。读本章时区分配置层（知识库分块配置）与归一化层（chunker 包内配置），以及扁平块与父子块两种结构。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| ChunkingConfig | 知识库级分块配置，含块大小、重叠、分隔符、父子块、策略与语言 | internal/types/knowledgebase.go |
| SplitterConfig | chunker 包内归一化分块配置 | internal/infrastructure/chunker/splitter.go |
| 分块策略 | auto、heading、heuristic、recursive、legacy 五种枚举 | internal/infrastructure/chunker/strategy.go |
| ParsedChunk | 解析产物块，携带上下文头、序号、起止位置、图片与父块下标 | internal/types/docparser.go |
| ParsedParentChunk | 父块，入库供上下文回查，不写向量索引 | internal/types/docparser.go |
| ParsedImage | 图片块三元组：URL、描述、OCR 原文 | internal/types/docparser.go |
| FAQChunkMetadata | FAQ 元数据：标准问、相似问、负问、答案、答案策略、版本 | internal/types/faq.go |
| ChunkConfig | mini 分块配置，含策略、块大小、重叠、分隔符与父块目标长度 | mini_weknora/chunker.py |

### 三、真实源码逐段讲解

分块配置在知识库结构体上。`ChunkingConfig` 字段含块大小、重叠、分隔符、父子块开关、父块与子块尺寸、策略、token 上限、语言与表格元数据指令；校验区间块大小 100 到 10000，重叠 0 到 5000。策略枚举为 auto、heading、heuristic、recursive、legacy：auto 由文档画像自适应选层，显式策略绕过画像。

默认值在 splitter 包内归一化。`DefaultChunkSize` 为 512 字符，约 100 到 130 英文 token 或 300 中文 token；`DefaultChunkOverlap` 为 80 字符，约块大小的 15%。历史上三处重叠默认值分别为 64、50、100，已合并为 80；显式设重叠为 0 会被保留，用于 FAQ、JSON 等原子内容，只有大小与重叠都未设置时才补 80。下面这段是默认值常量：

**`internal/infrastructure/chunker/splitter.go · 第 96–107 行`（真实源码）**

```go
// docreader: 100). All consolidated to 80 here.
//
// An empty SplitterConfig / ChunkingConfig (both size and overlap unset)
// still receives DefaultChunkOverlap on normalize. An explicit
// ChunkOverlap of 0 with a configured ChunkSize is preserved — wiki-only
// KBs and atomic FAQ-style content rely on true zero overlap. KBs that
// previously depended on stored 0 being rewritten to 80 should set
// ChunkOverlap to 80 (or another positive value) before re-indexing.
const (
	DefaultChunkSize    = 512
	DefaultChunkOverlap = 80
)
```

默认分隔符序列按顺序尝试：先段落空行，再换行，再中文句号 `。`；分隔符按优先级逐级回退。父子块派生规则：父块尺寸缺省 4096，子块缺省 384，子块重叠为子块尺寸除以 5（384/5 得 76 字符）。父块只存上下文不参与向量索引，检索命中子块后回查父块提供上下文。

产物结构上，`ParsedChunk` 携带正文、上下文头、序号、起止位置、图片列表、块标识与父块下标；`EmbeddingContent` 在上下文头非空时把标题面包屑前置到正文之前。`ParsedParentChunk` 注释明确父块入库供上下文检索，但不建向量索引；`ParsedImage` 含 URL、描述、OCR 原文、原始 URL 与起止位置，图片子块（ocr、caption、vector）挂在对应文本块下。

FAQ 是独立知识建模。`FAQChunkMetadata` 含标准问、相似问、负问、答案列表、答案策略、版本与来源；负问用于排除误导性相似问，版本支持条目修订。答案策略 `all` 返回全部答案，`random` 随机一条；索引模式区分只索引问题与问答同索引。下面这段是元数据结构体：

**`internal/types/faq.go · 第 17–27 行`（真实源码）**

```go
type FAQChunkMetadata struct {
	StandardQuestion  string         `json:"standard_question"`
	SimilarQuestions  []string       `json:"similar_questions,omitempty"`
	NegativeQuestions []string       `json:"negative_questions,omitempty"`
	Answers           []string       `json:"answers,omitempty"`
	AnswerStrategy    AnswerStrategy `json:"answer_strategy,omitempty"`
	Version           int            `json:"version,omitempty"`
	Source            string         `json:"source,omitempty"`
}

// GeneratedQuestion 表示AI生成的单个问题
```

mini 侧分块策略为 fixed、heading、parent_child、faq、table 五种；`ChunkConfig` 含策略、块大小、重叠、分隔符与父块目标长度，校验重叠必须小于块大小，否则抛 `overlap must be smaller than chunk_size`。下面这段是策略常量与配置：

**`mini_weknora/chunker.py · 第 28–45 行`（mini 内核）**

```python
STRATEGIES: Tuple[str, ...] = ("fixed", "heading", "parent_child", "faq", "table")

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
_FAQ_Q_RE = re.compile(r"^(?:Q[：:]\s*)(.+)$", re.I)
_FAQ_A_RE = re.compile(r"^(?:A[：:]\s*)(.+)$", re.I)

#: 进程内全局递增序号，保证跨文档/跨摄取的 chunk 与 parent id 唯一、确定性。
_CHUNK_SEQ = 0


def _next_seq() -> int:
    global _CHUNK_SEQ
    _CHUNK_SEQ += 1
    return _CHUNK_SEQ


@dataclass
class ChunkConfig:
```

`heading_path` 逐行累积标题层级，遇到标题按级别截断到对应层级再追加；`faq_pairs_from_md` 抽取相邻 Q/A 行组成 FAQ 对；`make_parent_child` 把子块按父块目标长度聚合成父块，回填子块 `parent_id`。下面这段是 FAQ 对抽取：

**`mini_weknora/chunker.py · 第 113–130 行`（mini 内核）**

```python
def faq_pairs_from_md(md: str) -> List[Dict[str, str]]:
    """从 Markdown 抽取 FAQ 对：相邻 Q/A 行。"""
    pairs: List[Dict[str, str]] = []
    pending_q = ""
    for line in md.splitlines():
        q = _FAQ_Q_RE.match(line.strip())
        a = _FAQ_A_RE.match(line.strip())
        if q:
            pending_q = q.group(1).strip()
        elif a and pending_q:
            pairs.append({"question": pending_q, "answer": a.group(1).strip()})
            pending_q = ""
    return pairs


def make_parent_child(
    children: List[Dict[str, Any]], chunk_size: int, parent_size: int
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
```

对照真实侧，mini 策略名与真实枚举不逐字相同：真实侧策略是 auto/heading/heuristic/recursive/legacy，mini 用 fixed/heading/parent_child/faq/table 按教学需要组织；父子块聚合、标题路径与 FAQ 抽取的契约对齐真实结构，父块同样不写向量索引。表格块在 mini 中类型为 `table_summary`，按行产出并挂表格标题路径；真实侧另有表格列块与表格摘要块类型。

策略选择上，auto 由文档画像先判断文档结构再选分层方式；显式指定 heading、heuristic、recursive、legacy 时绕过画像。分隔符按 `\n\n`、`\n`、`。` 顺序尝试，先在段落边界切，退到换行，再退到中文句号；分隔符序列可在知识库配置中覆盖。`TokenLimit` 与语言列表用于多语言场景的切分参考，表格元数据指令指导模型生成表格描述。

父子块派生在 `DeriveParentChildConfigs` 中完成：父块尺寸缺省 4096，子块缺省 384，子块重叠为子块尺寸除以 5；父块重叠沿用基础配置，子块重叠独立派生。父块入库但不写 embeddings 表，检索命中子块后按 `ParentChunkID` 回查父块补上下文；`ParentIndex` 为 -1 或 0 表示扁平块，非负下标引用父块位置。`ParsedChunk.EmbeddingContent` 在上下文头非空时把标题面包屑前置到正文，上下文头不存入 `Content` 字段。

图片与表格语义建模：`ParsedImage` 三元组含 URL、Caption、OCRText，另带原始 URL 与起止位置；图片子块分 image_ocr、image_caption、image_vector 三类，其中 image_vector 索引行存图片本身向量，不是文本向量。表格侧有 table_summary 与 table_column 两类块，表格元数据指令控制描述生成。FAQ 条目除标准问与答案外，相似问扩充召回入口，负问排除误导性相似问；答案策略 `all` 返回全部答案，`random` 随机一条，索引模式区分只索引问题与问答同索引。

mini 侧 `chunker.py` 的 `chunk_document` 按配置分派策略；`heading_path` 遇到标题按级别截断路径再追加，保证面包屑层级正确；`faq_pairs_from_md` 用相邻 Q/A 行配对，缺答案的问题不形成条目；`make_parent_child` 把子块按父块目标长度分组，父块作为独立记录，子块回填 `parent_id`。配置校验在 `__post_init__` 完成：重叠必须小于块大小，块大小必须为正。

分块元数据随块一起入库与检索。`Metadata` 携带来源文件、章节路径、图片或表格引用、自定义属性等结构化附加信息；上下文头 `ContextHeader` 在嵌入时前置到正文之前，使脱离小节的块仍带标题面包屑，但不写入可检索正文 `Content`。块标识 `ChunkID` 与文档 `KnowledgeID`、知识库 `KnowledgeBaseID` 构成三级归属，检索结果凭 `KnowledgeID` 回查文档与来源。`ContentRevision` 标记内容版本，手工编辑后旧块需要重新索引，索引状态在 `IndexStatus` 中推进。

块类型枚举覆盖摄取侧各产物：普通文本块、图片 OCR 块、图片描述块、摘要块、实体块、关系块、FAQ 块、表格摘要块、Wiki 页面块等；不同类型块在检索时进入不同索引策略，图片块挂在对应文本块之下，表格块按摘要或列块分别产出。FAQ 块除正文外携带标准问、相似问、负问与答案策略，相似问扩充召回入口，负问排除误导性相似问。父子结构中，父块存上下文、不写向量索引，子块参与向量检索；邻接链 `PreChunkID`、`NextChunkID` 用于检索命中后向前向后扩展上下文窗口。

切分边界的工程取舍上，固定窗口策略实现简单但可能切断句子；标题层级策略按小节边界切分，保留完整语义；父子块用粗粒度父块补上下文、细粒度子块提召回。重叠部分用于避免跨块边界的查询丢失，重叠过大会重复占用索引空间，过小则边界语义断裂；默认重叠 80 字符是块大小 512 的约 15%。FAQ、JSON 等原子内容可把重叠设为 0，避免把原子条目切成半截。mini 策略集按教学需要组织，策略名与真实枚举不逐字对应，读真实源码时以 `internal/infrastructure/chunker/strategy.go` 枚举为准。

配置校验的失败路径按区间分级：块大小超出 100 到 10000、重叠超出 0 到 5000 时在知识库配置归一化阶段拒绝；mini 侧校验更紧，块大小必须为正、重叠必须小于块大小，分别对应块大小非正与重叠不小于块大小两类错误。父子结构回填失败时，子块缺父标识按扁平块处理，不阻断其余块产出；`ParentIndex` 为 -1 或 0 表示扁平块。图片向量块 `image_vector` 索引行存的是图片本身向量而非文本向量，检索命中后按图片三元组回查描述与 OCR 原文；表格列块与表格摘要块分工不同，列块保留逐列结构供字段级引用，摘要块给表格整体语义。

### 四、动手验证

运行命令：`.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_05`。快照 `outputs/expected/demo_05_chunk_knowledge_model.txt` 中，5.1 节策略清单为 `["fixed", "heading", "parent_child", "faq", "table"]`。

5.2 节各策略结果：fixed 策略 3 块，token 数 120、120、32；heading 策略 4 块 `chk-0004` 到 `chk-0007`，token 数 8、34、120、86；parent_child 策略 5 块，父块 `chk-0008` 类型 `parent_text`、token 251，子块 `chk-0009` 到 `chk-0012` 回填父块 id；faq 策略 2 块 `chk-0013`、`chk-0014`，类型 `faq`，token 41、38；table 策略 3 块 `chk-0015` 到 `chk-0017`，类型 `table_summary`，token 18、22、22。

5.3 节标题路径累积结果为 `["报销常见问题", "标准问答"]`；5.4 节 FAQ 对两条：“住宿费标准是多少”对应“一线城市 350 元/晚，其他城市 260 元/晚。”，“餐补按什么标准”对应“一线城市 60 元/天，其他城市 50 元/天。”；5.5 节父子聚合父块 4 个，子块父 id 为 `parent-1` 到 `parent-4`；5.6 节配置校验，重叠不小于块大小时报错 `overlap must be smaller than chunk_size`。

小实验（不改快照）：把 `ChunkConfig` 的 `overlap` 设为 0，确认原子内容不被强制补重叠；查看 `heading_path` 在多级标题下的截断行为，对照快照 5.3 节路径。

快照 5.2 节五种策略对应不同知识建模目标：fixed 按固定窗口切，适合平铺文本；heading 按标题层级切，保留小节边界；parent_child 先出大块父块再出小子块，子块挂父块；faq 直接抽成问答对；table 把表格行转成摘要块。token 数是教学内核按字符近似统计，不对应真实分词器计数；父子策略下父块 token 251 明显大于子块，对应父块存上下文、子块参与检索的分工。

5.3 节标题路径 `["报销常见问题", "标准问答"]` 是两级面包屑，`heading_path` 遇到更深层级标题会截断上一级再追加。5.4 节 FAQ 对的问题来自 Q 行、答案来自相邻 A 行，顺序与文本一致。5.5 节四个父块对应分组结果，子块 `parent_id` 回填到 `parent-1` 到 `parent-4`。5.6 节校验失败文案在配置构造时抛出，不进入分块流程。

快照 5.2 节各策略块数与 token 数是教学内核按字符近似统计，不对应真实分词器计数；fixed 三块覆盖平铺文本，heading 四块按小节边界切分，parent_child 五块为一父四子，faq 两块为问答对，table 三块为表格摘要。父子策略下父块 token 251 明显大于子块，对应父块存上下文、子块参与检索的分工；父块标识在 `parent_text` 类型字段上，子块 `parent_id` 指向父块。5.3 节两级标题路径 `["报销常见问题", "标准问答"]` 是 `heading_path` 累积结果，更深层级标题会截断上一级再追加。5.5 节 `parent_count` 4 与 `child_parent_ids` 四个父块标识一一对应，可逐条核对子块归属。

### 五、自测题与答案

1. 真实侧默认块大小与重叠是多少？历史上三处重叠默认值合并为多少？
答：默认块大小 512 字符，重叠 80 字符；历史 64、50、100 三处默认值合并为 80，见 `internal/infrastructure/chunker/splitter.go` `DefaultChunkSize`、`DefaultChunkOverlap` 与迁移注释。

2. 父子块默认尺寸与子块重叠是多少？
答：父块缺省 4096，子块缺省 384，子块重叠为子块尺寸除以 5（384/5 得 76 字符），见 `internal/infrastructure/chunker/strategy.go` `DeriveParentChildConfigs`。

3. 父块为什么不写向量索引？
答：父块入库供上下文回查，检索命中子块后回查父块提供上下文；父块不写 embeddings 表，见 `internal/types/docparser.go` `ParsedParentChunk` 注释。

4. FAQ 元数据中负问与答案策略分别起什么作用？
答：负问用于排除误导性相似问；答案策略 `all` 返回全部答案，`random` 随机一条，见 `internal/types/faq.go` `FAQChunkMetadata` 与答案策略常量。

5. mini 中分块配置校验失败的文案是什么？
答：重叠大于等于块大小时报错 `overlap must be smaller than chunk_size`，见 `mini_weknora/chunker.py` `ChunkConfig.__post_init__` 与快照 `demo_05` 5.6 节。

## 第 6 章 索引与存储：ParadeDB/pgvector、ES/OpenSearch、Milvus 等与全文/向量

### 一、本章目标与前置

本章要回答：检索引擎类型常量与可注册后端如何区分；关键词、向量、网页搜索三类检索类型如何划分；向量库实例在数据库中如何登记；统一检索接口与仓储接口约定哪些方法；embeddings 表 DDL、BM25 分词与 HNSW 索引的硬编码口径；mini 混合索引如何镜像倒排与向量两路。前置概念是混合检索：同一批块同时写全文倒排与向量索引，检索时两路并行取回再融合。

本章承接第 5 章分块产物，本章末块进入索引；第 7 章讲嵌入模型如何产出向量。读本章时区分引擎常量、后端实现目录与可入库注册集合三个口径。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 检索引擎类型 | postgres、elasticsearch、infinity、elasticfaiss、qdrant、milvus、weaviate、doris、sqlite、tencent_vectordb、opensearch 等 11 个常量 | internal/types/retriever.go |
| 检索类型 | keywords、vector、websearch 三类 | internal/types/retriever.go |
| VectorStore | 数据库登记的向量库实例，含租户、名称、引擎类型与连接配置 | internal/types/vectorstore.go |
| RetrieveEngine | 统一检索引擎接口：引擎类型、Retrieve、支持类型 | internal/types/interfaces/retriever.go |
| RetrieveEngineRepository | 仓储接口：保存、批量保存、删除、复制、状态更新 | internal/types/interfaces/retriever.go |
| embeddings 表 | halfvec 向量列加唯一约束 (source_id, source_type) | migrations/paradedb/00-init-db.sql |
| HybridIndex | mini 内存混合索引，维护倒排词表、文档长度与 DF 计数 | mini_weknora/index.py |
| IndexRecord | mini 索引记录，含标识、知识库、租户、向量、文本与元数据 | mini_weknora/index.py |

### 三、真实源码逐段讲解

引擎类型常量在 `internal/types/retriever.go` 共 11 个：postgres、elasticsearch、infinity、elasticfaiss、qdrant、milvus、weaviate、doris、sqlite、tencent_vectordb、opensearch。其中 infinity、elasticfaiss 是遗留或实验引擎；后端实现目录 10 个，含 doris、elasticsearch、milvus、neo4j、opensearch、postgres、qdrant、sqlite、tencentvectordb、weaviate，neo4j 属于图检索不是向量库。下面这段是引擎常量：

**`internal/types/retriever.go · 第 8–26 行`（真实源码）**

```go
	PostgresRetrieverEngineType        RetrieverEngineType = "postgres"
	ElasticsearchRetrieverEngineType   RetrieverEngineType = "elasticsearch"
	InfinityRetrieverEngineType        RetrieverEngineType = "infinity"
	ElasticFaissRetrieverEngineType    RetrieverEngineType = "elasticfaiss"
	QdrantRetrieverEngineType          RetrieverEngineType = "qdrant"
	MilvusRetrieverEngineType          RetrieverEngineType = "milvus"
	WeaviateRetrieverEngineType        RetrieverEngineType = "weaviate"
	DorisRetrieverEngineType           RetrieverEngineType = "doris"
	SQLiteRetrieverEngineType          RetrieverEngineType = "sqlite"
	TencentVectorDBRetrieverEngineType RetrieverEngineType = "tencent_vectordb"
	// OpenSearchRetrieverEngineType identifies the OpenSearch k-NN driver
	// introduced in Phase 3 (see issue tracker). The driver itself ships
	// in a subsequent PR; this constant exists so that
	// EngineAwareNormalizer can register the OpenSearch case ahead of the
	// driver landing and the AuditAction constants can reference it
	// without forward dependencies. Wire value "opensearch" mirrors the
	// official product name and matches the value used in
	// retrieverEngineMapping / GetVectorStoreTypes once activation lands.
	OpenSearchRetrieverEngineType RetrieverEngineType = "opensearch"
```

检索类型分三类：`keywords` 关键词检索、`vector` 向量检索、`websearch` 网页搜索；混合检索是关键词臂与向量臂两路融合，网页搜索是外部通道，不入本地索引。可入库注册的引擎只有 7 个：Elasticsearch、Qdrant、Milvus、Weaviate、Doris、腾讯云向量库、OpenSearch；Postgres 与 SQLite 只绑应用默认库，embeddings 表名硬编码、无按实例分区，走 `RETRIEVE_DRIVER` 环境变量 store 路径，不进 vector_stores 表。

`VectorStore` 实例携带标识、租户、名称、引擎类型、连接配置与索引配置；同一工作空间可注册多个实例，敏感连接字段 AES-GCM 加密。统一接口 `RetrieveEngine` 规定 `EngineType`、`Retrieve`、`Support`；仓储接口 `RetrieveEngineRepository` 规定保存、批量保存、存储估算、按块/来源/文档删除、索引复制与状态批量更新；上层服务接口 `RetrieveEngineService` 把嵌入器作为外部注入参数，支持按检索类型选择性写关键词或向量索引。

DDL 口径在 ParadeDB 迁移脚本中。`embeddings` 表以 `source_id` 加 `source_type` 为唯一约束，支撑幂等重写；向量列类型为 halfvec 半精度。下面这段是建表语句：

**`migrations/paradedb/00-init-db.sql · 第 191–207 行`（真实源码）**

```sql
CREATE TABLE IF NOT EXISTS embeddings (
    id SERIAL PRIMARY KEY,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,

    source_id VARCHAR(64) NOT NULL,
    source_type INTEGER NOT NULL,
    chunk_id VARCHAR(64),
    knowledge_id VARCHAR(64),
    knowledge_base_id VARCHAR(64),
    content TEXT,
    dimension INTEGER NOT NULL,
    embedding halfvec
);

CREATE UNIQUE INDEX IF NOT EXISTS embeddings_unique_source ON embeddings(source_id, source_type);
CREATE INDEX IF NOT EXISTS idx_embeddings_knowledge_id ON embeddings(knowledge_id);
```

全文检索走 ParadeDB BM25，中文分词器为 `chinese_lindera`，可按 `knowledge_base_id` 等字段过滤。向量 HNSW 索引只内置 3584 与 798 两个维度，余弦算子，`m=16`、`ef_construction=64`，按 dimension 建部分索引；这是示例 DDL 的硬编码维度，不是通用维度配置。删除按块、来源、文档三级粒度，复制索引可免重算嵌入向量。

接口分层上，`RetrieveEngine` 是后端统一能力：`EngineType` 返回引擎类型，`Retrieve` 按检索参数返回结果列表，`Support` 声明支持的检索类型。`RetrieveEngineRepository` 面向持久化：`Save`、`BatchSave` 写入索引，`EstimateStorageSize` 估算存储，`DeleteByChunkIDList`、`DeleteBySourceIDList`、`DeleteByKnowledgeIDList` 三级粒度删除，`CopyIndices` 跨知识库复制索引免重算嵌入，`BatchUpdateChunkEnabledStatus` 与 `BatchUpdateChunkTagID` 批量更新状态与标签。上层 `RetrieveEngineService` 把嵌入器作为外部注入参数，`Index` 与 `BatchIndex` 按传入的检索类型选择性写关键词或向量索引，嵌入器不作为引擎内部状态。

后端实现目录 10 个，每个引擎一个子包；neo4j 在图检索目录，属于图谱关系检索，不是向量库。Postgres 与 SQLite 走应用默认库，embeddings 表名硬编码、无按实例分区，因此不进 vector_stores 表，由 `RETRIEVE_DRIVER` 环境变量 store 路径接入。`VectorStore` 实例记录连接配置与索引配置，敏感字段 AES-GCM 加密；同一工作空间可注册多个实例，例如 ES 热温分层。

DDL 口径再补充：`embeddings` 表除向量列外，记录 source_id、source_type、chunk_id、knowledge_id、knowledge_base_id、content 与 dimension；唯一约束 `(source_id, source_type)` 支撑幂等重写，重复写入覆盖而非重复建记录。BM25 索引建在 id、knowledge_base_id、content、knowledge_id、chunk_id 字段上，中文分词器 `chinese_lindera`；HNSW 部分索引按 dimension 区分 3584 与 798 两个维度，余弦算子，`m=16`、`ef_construction=64`。这两个维度是示例 DDL 硬编码，新增维度需要迁移脚本补部分索引。

后端分工上，各向量引擎适配器实现统一 `RetrieveEngine` 接口，按引擎类型在工厂中注册；索引写入时嵌入器先产出向量，再由后端把向量与元数据写入对应集合。Postgres/SQLite 路径复用应用默认库，embeddings 表名硬编码，不按实例分区，因此不进 `vector_stores` 表，由 `RETRIEVE_DRIVER` 环境变量选择 store 路径；可注册入库的 7 个引擎各自持有独立连接配置，敏感字段加密。neo4j 目录服务于图谱关系检索，按实体与关系遍历，不属于向量相似度检索；websearch 是外部网页通道，结果不写入本地索引表。

检索写入与删除粒度上，`RetrieveEngineRepository` 提供按块、按来源、按文档三级删除；复制索引可跨知识库迁移而免重算嵌入向量。索引状态由块的 `IndexStatus` 跟踪，手工编辑后旧块需要重写；批量更新支持按知识库集合与租户过滤。混合检索时关键词臂与向量臂并行取回，候选在融合阶段按排名合并，两路分数量纲不同，融合前先归一；RRF 按排名倒数融合，不依赖原始分数绝对值。真实侧融合参数、召回数量与过滤条件在检索配置中约定，mini 用固定 k=60 镜像 RRF 口径。

对象存储与检索存储要分开记：原文件与图片二进制落对象存储（local、minio、cos、tos、s3、oss、ks3、obs 共 8 种），业务实体落业务库，索引倒排与向量落检索后端；三者通过 chunk_id、knowledge_id、knowledge_base_id 关联。文档删除时按文档级清理索引与对象存储，避免孤儿向量与原文件残留。mini 不持久化对象与向量文件，索引记录只在内存 dict 中，重启即清空，这一简化在第 6 章快照统计与真实侧持久化对照阅读。

引擎选择与检索配置上，工作空间可绑定向量库实例，知识库在创建时写入向量库绑定，之后不可改；检索类型区分关键词、向量与网页搜索，混合检索由两路并行加融合。召回数量、相似度阈值与融合参数在检索配置中约定，真实侧存在两套阈值来源：配置文件给定值与类型层兜底默认值，未显式配置时落到兜底值，两者不要混用。索引写入按知识库隔离，跨知识库查询在候选阶段用 `kb_ids` 集合约束；租户过滤在仓储与后端两层生效，避免跨租户候选泄漏。新增向量维度时，HNSW 部分索引按 dimension 建索引，超出内置 3584、798 两个维度需要迁移脚本补部分索引，这一口径在 ParadeDB 迁移 DDL 中固化。

删除与复制索引上，仓储接口支持按块、按来源、按文档三级删除，复制索引可把知识库索引整体迁移到另一实例而免重算嵌入；索引状态跟随块的 `IndexStatus`，手工编辑后旧内容需重写。mini 索引记录保存在内存 dict，倒排 postings 按词条聚合文档，删除条目时同步清理 postings 与 DF 计数；快照中的 `terms` 为当前词表词条数，记录数与词条数分别统计，不互相替代。

mini 侧 `HybridIndex` 维护记录字典、倒排 postings、文档长度与 DF 计数；`IndexRecord` 携带标识、知识库、租户、向量、文本、元数据与父块标识。下面这段是记录结构与索引初始化：

**`mini_weknora/index.py · 第 27–55 行`（mini 内核）**

```python
BM25_K1 = 1.2
BM25_B = 0.75


@dataclass
class IndexRecord:
    """进入索引的一条记录。"""

    id: str
    kb_id: str
    tenant_id: str
    vector: List[float] = field(default_factory=list)
    text: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    parent_id: str = ""


class HybridIndex:
    """内存混合索引：维护倒排词表与向量表。"""

    def __init__(self) -> None:
        self.records: Dict[str, IndexRecord] = {}
        self._postings: Dict[str, Dict[str, int]] = defaultdict(dict)  # term -> {doc_id: tf}
        self._doc_len: Dict[str, int] = {}
        self._df: Counter = Counter()

    # -- 写入 ---------------------------------------------------------------
    def add(self, records: Sequence[IndexRecord]) -> None:
        for rec in records:
```

`add` 写入时分词统计词频与文档长度，`delete` 按标识移除记录与 postings；过滤按 kb_id、kb_ids、tenant_id 隔离。对照真实侧，mini 是内存 BM25 加哈希向量，RRF 融合 k=60；真实侧向量引擎与 DDL 见 retriever 常量与迁移脚本。mini 不接真实向量库，倒排与向量都在单进程内存中，检索结果不可外推到真实嵌入模型。

### 四、动手验证

运行命令：`.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_06`。快照 `outputs/expected/demo_06_index_storage.txt` 中，6.1 节写入后统计：`by_kb: {"kb-1": 6, "kb-2": 4}`，`records: 10`，`terms: 786`，按知识库隔离统计。

6.2 节三路检索：关键词、向量、混合各取 top 候选。关键词臂首命 `chk-0003`，向量臂首命同为 `chk-0003`，混合融合后首命仍为 `chk-0003`；分数量纲不同，关键词分与向量分不可直接比较，融合前先归一。6.3 节过滤：`kb_a_hits` 只命中 `kb-1` 块，`kb_b_hits` 只命中 `kb-2` 块，`tenant_hits` 按租户隔离返回。

6.4 节删除传播：移除 `chk-0003` 后统计 `by_kb: {"kb-1": 5, "kb-2": 4}`，`records: 9`，`terms: 786`，剩余 `kb-1` 命中不再含已删块。6.5 节口径说明：mini 索引为内存 BM25 加哈希向量，RRF 融合 k=60，真实侧向量引擎与 DDL 见 `retriever.go#L8-L26`。

小实验（不改快照）：在 `HybridIndex` 中为同一知识库写入两条相同文本，观察倒 postings 词频累计；按 `tenant_id` 过滤确认跨租户记录不返回。

快照 6.2 节三路检索对应真实侧的关键词臂、向量臂与混合臂。关键词臂按 BM25 词频与文档长度打分，向量臂按余弦相似度打分，两者量纲不同，混合融合前先归一；RRF 按排名倒数融合，k=60 是 mini 口径，真实侧融合参数在检索配置中调整。6.3 节三组过滤分别按单知识库、多知识库集合、租户隔离；跨知识库查询时 `kb_ids` 集合同时约束候选范围。

6.4 节删除传播是三级粒度中的按块删除：移除一条记录后倒排 postings 同步移除该块词条，记录数减 1；`terms` 计数在快照中保持 786，说明被删块词条仍在其他文档中出现，DF 计数不降。6.5 节口径提醒：mini 向量为词哈希分桶，无语义相似度能力；真实侧向量由嵌入模型产出，写入对应向量引擎，DDL 与引擎常量以本节源码锚点为准。

快照 6.1 节 `by_kb` 按知识库分别统计记录数，`records` 为总数，`terms` 为倒排词表词条数；6.3 节 `kb_a_hits`、`kb_b_hits`、`tenant_hits` 三组过滤对应真实侧的知识库集合过滤与租户隔离，跨知识库查询时候选范围受 `kb_ids` 集合约束。6.2 节关键词臂命中按 BM25 词频与文档长度打分，向量臂按余弦相似度打分，混合融合后首命条目与两路首命一致；快照分数为 mini 词法与哈希向量口径，不代表真实嵌入模型相似度。索引写入幂等由 `(source_id, source_type)` 唯一约束保证，重复摄取同一条目覆盖旧记录而非追加，mini 中按记录标识去重实现同一契约。

### 五、自测题与答案

1. 可入库注册的向量引擎有哪 7 个？
答：Elasticsearch、Qdrant、Milvus、Weaviate、Doris、腾讯云向量库、OpenSearch；Postgres 与 SQLite 走环境变量 store 路径，见 `internal/types/vectorstore.go` `validEngineTypes`。

2. 三类检索类型常量取值是什么？
答：`keywords`、`vector`、`websearch`；混合检索为 keywords 加 vector 两路融合，websearch 是外部通道，见 `internal/types/retriever.go` 检索类型常量。

3. embeddings 表的唯一约束是什么？向量列类型是什么？
答：唯一约束为 `(source_id, source_type)`，向量列类型 halfvec 半精度，见 `migrations/paradedb/00-init-db.sql` embeddings 建表语句。

4. HNSW 索引内置哪两个维度？参数与相似度算子是什么？
答：3584 与 798 两个维度，余弦算子，`m=16`、`ef_construction=64`，按 dimension 建部分索引，见迁移脚本 HNSW 索引语句。

5. mini `HybridIndex` 按哪些字段做隔离过滤？
答：按 kb_id、kb_ids、tenant_id 过滤；记录结构见 `mini_weknora/index.py` `IndexRecord`，快照 `demo_06` 6.3 节给出 kb_a、kb_b 与租户三组命中。

## 第 7 章 模型与嵌入：31 家模型、embedding/rerank 可替换

### 一、本章目标与前置

本章要回答：模型用途类型有哪几类，后端类型命名与前端拼写如何映射；模型条目携带哪些字段；31 家 provider 目录如何组织，鉴权风格与兜底校验如何约定；嵌入器、图片嵌入器、重排器接口分别约定哪些方法；mini 模型目录、哈希嵌入、词法重排与模型路由如何镜像。前置概念是模型可替换：聊天、嵌入、重排等用途通过接口与注册表解耦，更换厂商不影响检索与问答编排。

本章承接第 6 章索引，嵌入器产出向量写入向量索引；重排器在第 9 章混合融合后介入。读本章时区分模型目录元数据、提供商适配与模型实例注册三层。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 模型类型 | Embedding、Rerank、KnowledgeQA、VLLM、ASR 五类后端常量 | internal/types/model.go |
| Model 条目 | 模型配置行：类型、来源、参数、是否默认、内置、状态与托管方 | internal/types/model.go |
| Provider 目录 | 31 家提供商元数据索引，查询返回副本 | internal/models/catalog |
| AuthStyle | bearer、api-key、x-api-key、x-goog-api-key、none、signed 六类鉴权 | internal/models/providers/definition.go |
| Embedder | 嵌入器接口：嵌入、批量嵌入、模型名、维度、模型 ID | internal/models/embedding/embedder.go |
| ImageEmbedder | 图片嵌入能力接口，按 AcceptsImages 判定 | internal/models/embedding/embedder.go |
| Reranker | 重排器接口：重排打分、模型名、模型 ID | internal/models/rerank/reranker.go |
| ModelRegistry | mini 按 kind/name 登记模型实例的注册表 | mini_weknora/catalog.py |

### 三、真实源码逐段讲解

模型类型在后端分五类常量：`Embedding`、`Rerank`、`KnowledgeQA`、`VLLM`、`ASR`。注意后端聊天类型名是 `KnowledgeQA`，不是 chat；前端拼写 chat、embedding、rerank、vlm、vllm、asr 经映射层转换，vlm 与 vllm 都落到 VLLM。下面这段是类型常量：

**`internal/types/model.go · 第 14–22 行`（真实源码）**

```go
// ModelType represents the type of AI model
type ModelType string

const (
	ModelTypeEmbedding   ModelType = "Embedding"   // Embedding model
	ModelTypeRerank      ModelType = "Rerank"      // Rerank model
	ModelTypeKnowledgeQA ModelType = "KnowledgeQA" // KnowledgeQA model
	ModelTypeVLLM        ModelType = "VLLM"        // VLLM model
	ModelTypeASR         ModelType = "ASR"         // ASR (Automatic Speech Recognition) model
```

模型条目 `Model` 携带标识、租户、名称、展示名、类型、来源、参数、是否默认、是否内置、托管方与状态；托管方 `yaml` 表示由内置模型 YAML 加载器 UPSERT 并清理缺失行，状态含 active、downloading、download_failed。模型用途绑定有 13 种角色：嵌入、摘要、问题生成、VLM、ASR、Wiki 综合、聊天、重排、查询理解、追问改写、抽取等；删除模型前按绑定反查被哪些知识库或 Agent 引用。

提供商目录实测 31 家，目录是不可变元数据索引，查询返回 owned copy，不含提供商行为或全局注册表。鉴权风格六类：bearer、api-key、x-api-key、x-goog-api-key、none、signed；signed 委托厂商 Signer 钩子。兜底 provider `generic` 必须填 BaseURL，对应任意 OpenAI 兼容端点；校验规则：需要鉴权且非 signed 时 APIKey 不能为空，generic 必须有 BaseURL，模型名不能为空，错误文案逐字为 `API key is required for <name>`、`base URL is required for generic provider`、`model name is required`。

嵌入器接口 `Embedder` 规定单条嵌入、批量嵌入、模型名、维度、模型 ID，池化能力独立成 `EmbedderPooler`；批量嵌入是主路径，维度由实现暴露。下面这段是嵌入器接口：

**`internal/models/embedding/embedder.go · 第 18–36 行`（真实源码）**

```go
type Embedder interface {
	// Embed converts text to vector
	Embed(ctx context.Context, text string) ([]float32, error)

	// BatchEmbed converts multiple texts to vectors in batch
	BatchEmbed(ctx context.Context, texts []string) ([][]float32, error)

	// GetModelName returns the model name
	GetModelName() string

	// GetDimensions returns the vector dimensions
	GetDimensions() int

	// GetModelID returns the model ID
	GetModelID() string

	EmbedderPooler
}

```

图片嵌入是独立能力接口 `ImageEmbedder`，装饰器链统一实现该接口，运行时按 `AcceptsImages` 判定，避免裸类型断言。重排器 `Reranker` 规定重排打分、模型名、模型 ID，返回带分数的 `RankResult`；文档长度上限由独立的 PassageLimiter 接口承接。嵌入侧适配器含 huggingface_tei、jina、pinecone、cohere 等，重排侧含 cohere、lkeap、volcengine 等。

mini 侧模型目录 `PROVIDERS` 镜像 31 家顺序，`MODEL_KINDS` 为 chat、embedding、rerank、asr、vision；`ModelRegistry` 按 kind 与名称登记实例，未知 kind 抛 ValidationError。下面这段是能力类型与 provider 清单头部：

**`mini_weknora/catalog.py · 第 25–45 行`（mini 内核）**

```python
MODEL_KINDS: Tuple[str, ...] = ("chat", "embedding", "rerank", "asr", "vision")


#: 31 家 provider（与 ``builtin.go`` Builtins() 顺序一致；kinds 为教学标注）。
PROVIDERS: List[Dict[str, Any]] = [
    {"id": "aliyun", "name": "Alibaba Cloud DashScope", "kinds": ["chat", "embedding", "vision"]},
    {"id": "anthropic", "name": "Anthropic", "kinds": ["chat"]},
    {"id": "azure_openai", "name": "Azure OpenAI", "kinds": ["chat", "vision"]},
    {"id": "cohere", "name": "Cohere", "kinds": ["rerank", "embedding"]},
    {"id": "deepseek", "name": "DeepSeek", "kinds": ["chat"]},
    {"id": "gemini", "name": "Google Gemini", "kinds": ["chat", "embedding", "vision"]},
    {"id": "generic", "name": "Custom (OpenAI-compatible)", "kinds": ["chat", "embedding"]},
    {"id": "gpustack", "name": "GPUStack", "kinds": ["chat", "embedding"]},
    {"id": "huggingface_tei", "name": "Hugging Face TEI", "kinds": ["embedding", "rerank"]},
    {"id": "hunyuan", "name": "Tencent Hunyuan", "kinds": ["chat", "embedding"]},
    {"id": "jina", "name": "Jina AI", "kinds": ["embedding", "rerank"]},
    {"id": "litellm", "name": "LiteLLM", "kinds": ["chat", "embedding"]},
    {"id": "lkeap", "name": "Tencent Cloud LKEAP", "kinds": ["chat", "rerank"]},
    {"id": "longcat", "name": "LongCat AI", "kinds": ["chat"]},
    {"id": "mimo", "name": "Xiaomi MiMo", "kinds": ["chat"]},
    {"id": "minimax", "name": "MiniMax", "kinds": ["chat"]},
```

`HashEmbedding` 是确定性词袋哈希嵌入，SHA1 分桶加 L2 归一化，维度 `HASH_DIM=64`；`cosine` 长度不一致或全零返回 0。`LexicalReranker` 按覆盖率加首现位置加权，不接神经重排模型。下面这段是哈希嵌入实现：

**`mini_weknora/embedding.py · 第 24–51 行`（mini 内核）**

```python
HASH_DIM = 64

_EN_WORD_RE = re.compile(r"[a-zA-Z0-9]+")
_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def tokenize(text: str) -> List[str]:
    """中英文混合分词。

    - 英文 / 数字：连续字母数字串，转小写；
    - 中文：单字 token + 相邻二元组 token。
    """
    tokens: List[str] = []
    text = text or ""
    en = [w.lower() for w in _EN_WORD_RE.findall(text)]
    tokens.extend(en)
    cjk_chars = [c for c in text if _CJK_RE.match(c)]
    tokens.extend(cjk_chars)
    tokens.extend(a + b for a, b in zip(cjk_chars, cjk_chars[1:]))
    return tokens


def _bucket(token: str, dim: int) -> int:
    digest = hashlib.sha1(token.encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") % dim


class HashEmbedding:
```

模型用途绑定有 13 种角色，除聊天、嵌入、重排、ASR、VLM 外，还覆盖摘要、问题生成、Wiki 综合、查询理解、追问改写、抽取等；删除模型前先按绑定反查被哪些知识库或 Agent 引用，避免悬空引用。模型条目状态含 active、downloading、download_failed；`IsBuiltin` 与 `ManagedBy` 标识条目来源，`yaml` 托管方由内置模型 YAML 加载器 UPSERT，并在重启时清理缺失行。

提供商目录不可变：查询返回 owned copy，目录内不含提供商行为或全局注册表，厂商适配逻辑在各 provider 子包。鉴权风格除 bearer、api-key、x-api-key、x-goog-api-key、none、signed 外，部分厂商走独立 Signer 钩子；signed 鉴权跳过 APIKey 非空校验。`generic` 兜底对应任意 OpenAI 兼容端点，必须提供 BaseURL；校验错误文案逐字为 `API key is required for <name>`、`base URL is required for generic provider`、`model name is required`，消息中模型名取自条目展示名。

嵌入侧适配器在 `internal/models/embedding/` 下按厂商组织，`BatchEmbed` 是主路径，单条嵌入走批量封装；维度由 `GetDimensions` 暴露，池化方式（mean、cls、token 加权）由 `EmbedderPooler` 承接。图片嵌入是独立能力接口，装饰器链统一实现该接口，运行时 `AcceptsImages` 判定，避免裸类型断言。重排侧 `Reranker` 返回带分数的 `RankResult`，文档长度上限由独立 `PassageLimiter` 接口承接；重排分数与向量相似度量纲不同，不可跨臂直接比较。

模型用途与角色绑定上，模型条目按后端类型分 Embedding、Rerank、KnowledgeQA、VLLM、ASR；知识库可绑定嵌入模型与聊天模型，Agent 配置可绑定重排与问答模型。13 种角色角色覆盖嵌入、摘要、问题生成、VLM、ASR、Wiki 综合、聊天、重排、查询理解、追问改写、抽取等；删除模型前先按绑定反查被哪些知识库或 Agent 引用，避免悬空引用。条目状态 active、downloading、download_failed 区分下载中与失败，`IsBuiltin` 标记内置条目，`ManagedBy=yaml` 表示由内置模型 YAML 加载器 UPSERT，重启时清理缺失行。

提供商目录是不可变元数据索引：31 家提供商的名称、展示名、能力类型与默认端点在目录数据中登记，查询返回 owned copy，目录不含适配器行为或全局注册表。厂商适配在各 provider 子包内完成鉴权、请求构造与响应解析；鉴权风格 bearer、api-key、x-api-key、x-goog-api-key、none、signed 覆盖主流厂商，signed 委托独立 Signer 钩子。`generic` 兜底对应任意 OpenAI 兼容端点，必须提供 BaseURL；校验失败文案逐字为 `API key is required for <name>`、`base URL is required for generic provider`、`model name is required`。

模型实例在运行时由工厂按类型与提供商构造，连接参数从条目参数与凭据解密；嵌入器、重排器、聊天模型分别实现对应接口，服务层只依赖接口，更换厂商不影响检索与问答编排。聊天模型后端类型名 `KnowledgeQA` 与前端 `chat` 拼写不同，`vlm`、`vllm` 都落到 `VLLM`，映射层在模型类型转换处完成；读真实源码时先按后端常量定位，再按前端展示名核对。模型调用日志记录用量、耗时与错误，第 27 章评测章节区分检索指标、生成指标与模型用量统计。

模型删除与替换的失败路径上，条目被知识库或 Agent 角色绑定时不能直接删除，需先按用途角色反查引用，解除绑定后再移除，避免悬空引用。默认模型在同类未指定条目时被选用，删除默认条目后需要重新指定兜底模型，否则该用途缺省。嵌入实例构造后按 `GetDimensions` 暴露维度，若实际向量长度与声明维度不一致属于适配器缺陷，检索入库阶段会暴露出长度不匹配；全零向量在相似度计算中按无相似度处理。`downloading`、`download_failed` 状态区分下载中与下载失败，内置条目由 YAML 加载器 UPSERT，重启时清理目录中缺失的行，用户自建条目不参与这一清理。

除嵌入与重排外，聊天与多模态模型承担问答与图像理解：KnowledgeQA 类型用于文本问答，VLLM 用于图文理解，ASR 用于语音转写；这些模型在知识库问答与 Agent 配置中按角色引用。提供商能力类型决定目录中某家是否支持聊天、嵌入、重排、视觉或 ASR，注册实例时按能力校验，避免把不支持的类型绑定到该提供商。模型条目可设为默认，同类未指定模型时选用默认条目；内置条目由 YAML 加载器维护，用户自建条目与内置条目在同一注册表中按名称区分。mini 目录只保留教学三类可用模型，其余能力类型在清单中登记但不构造实例，`ModelRouter` 取模型时按 kind 匹配，未命中抛 ValidationError；回退链在真实侧按失败顺序依次尝试，mini 只保留单模型路由与用量累计。模型参数与凭据解密后在工厂构造实例，接口隔离使更换厂商只改适配器，服务层编排与检索链路保持不变。

mini 侧 `ModelRegistry` 按 kind 与名称登记实例，`MODEL_KINDS` 为 chat、embedding、rerank、asr、vision；`HashEmbedding` 用词袋哈希分桶加 L2 归一化，`LexicalReranker` 按覆盖率加首现位置加权，`ScriptedChatModel` 由证据拼装回答。`ModelRouter` 按 kind 选择模型，支持失败回退链与用量累计；未知 kind 抛 ValidationError。对照真实侧，mini 嵌入无语义相似度、重排非神经模型、聊天为脚本规则，这些简化在检索链路与评测口径中继续标注，快照数字不反推真实模型表现。

`ModelRouter` 按 kind 选择模型，支持失败回退链与用量累计；`ScriptedChatModel` 由证据拼装回答，不调用真实 LLM。对照真实侧，mini 的向量是词哈希分桶无语义相似度，重排是词法规则而非神经模型，模型输出是脚本化规则；这些简化在第 8 章检索链路与第 27 章评测口径中继续标注。

### 四、动手验证

运行命令：`.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_07`。快照 `outputs/expected/demo_07_models_embedding.txt` 中，7.1 节 provider 计数为 31，`model_kinds` 为 `["chat", "embedding", "rerank", "asr", "vision"]`；provider 清单首项 aliyun（Alibaba Cloud DashScope，chat/embedding/vision），末项 zhipu（Zhipu BigModel，chat/embedding）。

7.2 节模型注册表：登记 chat `scripted-chat`（generic）、embedding `hash-embed`（generic）、rerank `lexical-rerank`（jina）；按 kind 取 chat 返回 `scripted-chat`。7.3 节哈希嵌入维度 64，余弦相似度相似文本 0.895979、不相关文本 0.235702。7.4 节词法重排：三条候选分数 1.175、0.0、0.0，首命“供应商准入评级分为 A、B、C 三档”。

7.5 节模型路由：回答“基于检索到的资料：住宿费 350 元每晚”，用量 `{"chat:scripted-chat": 24}`。

小实验（不改快照）：在 `ModelRegistry` 登记第二个 embedding 模型，按 kind 读取确认返回首个登记实例；查看 `HashEmbedding.embed` 对空文本返回全零向量，`cosine` 对全零返回 0。

快照 7.1 节 31 家 provider 顺序来自 `PROVIDERS` 清单，每家标注支持的能力类型；`model_kinds` 五类是 mini 目录口径，真实侧后端类型为 Embedding、Rerank、KnowledgeQA、VLLM、ASR。7.2 节注册表三类模型各一条，`scripted-chat` 归 generic 兜底，`hash-embed` 归 generic，`lexical-rerank` 归 jina；按 kind 取模型返回首个登记实例。

7.3 节余弦相似度 0.895979 对应词袋重合度高的两段文本，0.235702 对应不相关文本；数值由哈希分桶与 L2 归一化计算，不代表真实语义模型距离。7.4 节词法重排按覆盖率加首现位置加权，无关候选分数 0.0，首命条目词面覆盖查询词。7.5 节回答由检索证据拼装，用量计数 `{"chat:scripted-chat": 24}` 统计该模型被调用次数；真实侧用量统计进入模型调用日志，mini 只在进程内累计。

快照 7.1 节 provider 计数 31 与目录清单顺序一致，每家标注能力类型；`model_kinds` 五类是 mini 目录口径，真实侧后端类型为 Embedding、Rerank、KnowledgeQA、VLLM、ASR。7.2 节三条登记模型分别对应聊天、嵌入、重排三类用途，`generic` 兜底提供商用于教学端点，`jina` 仅作重排提供商标识。7.3 节维度 64 是 `HASH_DIM` 固定值，空文本返回全零向量，`cosine` 对长度不一致或全零向量返回 0；7.4 节重排分数与向量相似度量纲不同，快照内不跨臂比较。7.5 节回答文本“基于检索到的资料：住宿费 350 元每晚”由命中证据字段拼装，不调用真实 LLM；用量键 `chat:scripted-chat` 按类型加模型名累计，可扩展为回退链多模型分别计数。

### 五、自测题与答案

1. 后端聊天模型类型常量名是什么？前端 `chat` 映射到哪个后端类型？
答：后端为 `KnowledgeQA`；前端 `chat` 经 `model_type.go` 映射层落到 `KnowledgeQA`，`vlm`/`vllm` 都落到 `VLLM`，见 `internal/types/model.go` 与 `internal/models/model_type.go`。

2. 可注册 provider 目录实测多少家？目录文件数为什么不等于家数？
答：31 家；`internal/models/providers/` 除 30 个具名适配器外还有 generic 兜底与 builtin、compat、definition 等聚合与类型定义文件，目录文件数不等于注册家数，见 `internal/models/catalog/data/models.generated.json`。

3. generic 兜底 provider 的强制校验是什么？
答：必须填 BaseURL；需要鉴权且非 signed 时 APIKey 不能为空，模型名不能为空，见 `internal/models/providers/definition.go` `defaultValidate`。

4. Embedder 接口规定哪些方法？
答：`Embed`、`BatchEmbed`、`GetModelName`、`GetDimensions`、`GetModelID`，并嵌入 `EmbedderPooler`，见 `internal/models/embedding/embedder.go` 接口定义。

5. mini 哈希嵌入的维度与相似度口径是什么？
答：`HASH_DIM=64`，SHA1 分桶加 L2 归一化；`cosine` 长度不一致或全零返回 0，见 `mini_weknora/embedding.py` 与快照 `demo_07` 7.3 节。

# 第二篇 检索与三种模式

本篇承接第一篇"分块如何进索引"，视角转向用户提问之后：查询如何被理解、证据如何被召回与融合、答案如何拼装生成并落回会话历史。第 8 章先建立标准 RAG 问答的整体链路，第 9 章展开混合检索与融合重排的打分契约，第 10 章讲句柄引用协议与证据不足时的可信拒答，第 11 章落到会话状态与多轮上下文；第 12–15 章再展开 Agent、Wiki 两种编排以及三者共用的检索底座。阅读时要带着一条主线：RAG、Agent、Wiki 三种模式在检索侧共享同一套召回、融合、重排与引用机制，差异只在编排方式。

## 第 8 章 查询链路：查询理解→并行检索→重排→拼 prompt→流式生成

### 一、本章目标与前置

本章目标是讲清 WeKnora 标准 RAG 问答一次提问从入站消息到流式答案的完整链路，回答五个工程问题：管线阶段序列是如何按开关动态拼装出来的，查询理解阶段做什么、失败时如何降级，并行召回用什么并发模型、错误如何收集，重排在什么条件下跳过并退回检索原顺序，prompt 上下文与流式事件分别在哪个阶段组装。读完后应能对照真实侧 `internal/application/service/session_knowledge_qa.go` 与 `internal/application/service/chat_pipeline/` 下的插件序列，逐段说出每个阶段读写 `ChatManage` 的哪一部分，并能对照 mini 的 `retrieve`、`build_prompt`、`RagService.ask` 理解两侧在并发模型、流式输出与模型来源上的已实测差异。

前置知识是第一篇已经建立的模型：分块在摄取链路结束后进入混合索引，检索返回的是带分数的命中分块列表；第 9 章才展开两路召回与 RRF 融合的公式细节，本章先假定上游已经给出有序候选；第 10 章再深入引用句柄协议，本章只要求理解命中块如何编号进入 prompt。查询链路本身不解析文档、不做向量化计算，它承担的是编排职责：解析知识库与模型、拼装管线状态、按阶段触发插件、把检索证据组装进用户消息、驱动模型流式生成并把答案落回会话。

从真实侧的执行位置看，问答入口是 `sessionService.KnowledgeQA`，先解析知识库、聊天模型 ID 与检索租户，组装 `ChatManage`（PipelineRequest、State、Context 三段），再由管线构建器按"是否有知识库、是否开网页搜索、是否有多轮"动态拼出阶段序列。管线不是一条固定长管线：纯对话分支只挂历史加载、记忆召回与流式生成三段，RAG 分支才包含查询理解、并行召回、重排、网页抓取、合并、TopK 裁剪、上下文拼装与流式生成等阶段。阶段常量的字符串值就是向前端发出的事件名，前端按事件名渲染进度条与中间产物。

从失败路径看，链路问题集中在三类：一是查询理解调用失败，真实侧不中断本轮，沿用原始 Query 继续检索；二是重排不可用（无候选、查询为空、模型 ID 为空、模型加载失败），四种情况都跳过重排，保留检索原顺序，诊断写入 `RerankDiagnostics`；三是检索全空，管线返回 `ErrSearchNothing` 这一正常空信号，由主控循环转入兜底分支，ctx 取消判断必须早于该空信号，避免把停止后的空消息写成兜底文案。工程上评估一条查询链路是否可用，要看降级是否清晰、事件序列是否可观测、历史是否按轮落库，而不只看命中答案的流畅度。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| PipelineBuilder（管线构建器） | 按开关条件动态拼装 EventType 阶段序列的构造器，`AddIf` 按条件追加阶段，`Add` 无条件追加 | internal/types/chat_manage.go |
| EventType（管线阶段事件名） | 管线阶段常量，字符串值即向前端推送的事件名，如 `query_understand`、`chunk_search_parallel` | internal/types/chat_manage.go |
| QueryUnderstand（查询理解） | 改写、意图分类与图片描述抽取阶段；开关关闭且无图片时跳过；模型调用失败不中断管线，沿用原 Query | internal/application/service/chat_pipeline/query_understand.go |
| RunParallel（并行任务执行器） | goroutine 加 WaitGroup 并发执行 ParallelTask，错误经互斥锁写入 errs map，最后汇总返回 | internal/application/service/chat_pipeline/common.go |
| SearchParallel（并行召回插件） | chunk_search 与 entity_search 两个任务并发执行，实体为空时实体任务跳过，结果 append 后去重 | internal/application/service/chat_pipeline/search_parallel.go |
| RerankDiagnostics（重排诊断） | 记录候选数、阈值、跳过原因（无候选/无查询/无模型/模型不可用）与模型错误的诊断结构 | internal/application/service/chat_pipeline/rerank.go |
| ChatManage（管线状态） | 跨阶段共享的状态对象，承载请求参数、检索结果、配置与上下文，各插件依次读写其中字段 | internal/types/chat_manage.go |
| RetrievalConfig（mini 检索配置） | mini 检索旋钮：`top_k`、`use_rerank`、`min_score`、`rrf_k`、`max_prompt_chars`，默认 top_k 为 5、rrf_k 为 60 | mini_weknora/retrieval.py |

### 三、真实源码逐段讲解

真实侧管线序列不是硬编码数组，而是在 `KnowledgeQA` 入口按三个开关动态拼装。`hasKB` 表示检索作用域覆盖知识库，`webSearchEnabled` 表示是否开网页搜索，`hasHistory` 由 `chatManage.MaxRounds > 0` 判定；`needsRAG` 为 `hasKB || webSearchEnabled`。纯对话分支只挂历史加载、记忆召回与流式生成三段；RAG 分支按开关追加网页抓取与数据分析阶段，历史加载则按 `hasHistory` 条件插入。

**`internal/application/service/session_knowledge_qa.go · 第 195–225 行`（真实源码）**

```go
	hasKB := types.HasKnowledgeRetrievalScope(searchTargets, knowledgeBaseIDs, knowledgeIDs)
	needsRAG := hasKB || webSearchEnabled
	hasHistory := chatManage.MaxRounds > 0

	var pipeline []types.EventType
	if !needsRAG {
		// Pure chat — no retrieval needed.
		userContent := req.Query
		if req.ImageDescription != "" && !chatModelSupportsVision {
			userContent += "\n\n[用户上传图片内容]\n" + req.ImageDescription
		}
		if req.QuotedContext != "" {
			userContent += "\n\n" + req.QuotedContext
		}
		// Inject attachment content for pure-chat path (RAG path handles this in INTO_CHAT_MESSAGE).
		if len(req.Attachments) > 0 {
			userContent += req.Attachments.BuildPrompt()
		}
		chatManage.UserContent = userContent

		pipeline = types.NewPipelineBuilder().
			AddIf(hasHistory, types.LOAD_HISTORY).
			Add(types.MEMORY_RECALL).
			Add(types.CHAT_COMPLETION_STREAM).
			Build()
	} else {
		// RAG — dynamically assemble based on feature flags.
		pipeline = types.NewPipelineBuilder().
			AddIf(hasHistory, types.LOAD_HISTORY).
			Add(types.MEMORY_RECALL).
			Add(types.QUERY_UNDERSTAND).
```

逐段看：纯对话路径下，用户消息会拼上图片描述、引用上下文与附件内容后直接进入 `CHAT_COMPLETION_STREAM`；RAG 路径依次经过 `QUERY_UNDERSTAND`、`CHUNK_SEARCH_PARALLEL`、`CHUNK_RERANK`，`WEB_FETCH` 仅在网页搜索开启时插入，随后是 `CHUNK_MERGE`、`FILTER_TOP_K`，`DATA_ANALYSIS` 受 `DataAnalysisEnabled` 控制，最后由 `INTO_CHAT_MESSAGE` 拼装用户消息、`CHAT_COMPLETION_STREAM` 流式产出。拼装结束后入口记录管线阶段数与三个开关取值，再把会话租户 ID 与会话 ID 写入 ctx，供后续阶段做归属查询与沙箱绑定。这一取舍的含义是：同一条问答服务按配置复用同一套插件，能力差异由开关而不是分支代码决定；新增阶段只需在构建器上追加条件段。

管线阶段常量集中定义在 `chat_manage.go`，字符串值直接作为事件名下发，前端与日志都按这个名字对齐。

**`internal/types/chat_manage.go · 第 397–410 行`（真实源码）**

```go
	LOAD_HISTORY           EventType = "load_history"
	MEMORY_RECALL          EventType = "memory_recall"
	QUERY_UNDERSTAND       EventType = "query_understand"
	CHUNK_SEARCH           EventType = "chunk_search"
	CHUNK_SEARCH_PARALLEL  EventType = "chunk_search_parallel"
	ENTITY_SEARCH          EventType = "entity_search"
	CHUNK_RERANK           EventType = "chunk_rerank"
	WEB_FETCH              EventType = "web_fetch"
	CHUNK_MERGE            EventType = "chunk_merge"
	DATA_ANALYSIS          EventType = "data_analysis"
	INTO_CHAT_MESSAGE      EventType = "into_chat_message"
	CHAT_COMPLETION        EventType = "chat_completion"
	CHAT_COMPLETION_STREAM EventType = "chat_completion_stream"
	FILTER_TOP_K           EventType = "filter_top_k"
```

常量表覆盖历史加载、记忆召回、查询理解、chunk 检索、并行 chunk 检索、实体检索、重排、网页抓取、合并、数据分析、消息拼装、完成、流式完成与 TopK 裁剪共十四个阶段。注意 `CHUNK_SEARCH` 与 `CHUNK_SEARCH_PARALLEL` 并存：单路检索保留给特殊路径，并行检索是 RAG 主路径。

查询理解阶段的跳过条件是"改写开关关闭且没有图片"。需要调用时，历史先从 `chatManage.History` 复用，否则走历史加载插件；模型选择失败直接记管线错误并跳过，不阻塞后续阶段。文本改写 `maxTokens` 为 150，带图场景升到 2048（注释记录了 500 token 截断截图 OCR 文本导致解析失败的历史问题）；模型温度固定 0.3，输出用于改写查询、意图分类与图片描述。调用失败时管线沿用 `chatManage.Query` 原始查询，而不是把空查询送进检索。

并行召回用通用执行器 `RunParallel` 实现并发，任务声明为具名 `ParallelTask`，每个任务一个 goroutine。

**`internal/application/service/chat_pipeline/common.go · 第 216–234 行`（真实源码）**

```go
// RunParallel executes tasks concurrently.
// Returns a map of task name → error for tasks that returned non-nil errors.
func RunParallel(tasks ...ParallelTask) map[string]*PluginError {
	errs := make(map[string]*PluginError)
	var mu sync.Mutex
	var wg sync.WaitGroup

	wg.Add(len(tasks))
	for _, task := range tasks {
		go func(t ParallelTask) {
			defer wg.Done()
			if err := t.Run(); err != nil {
				mu.Lock()
				errs[t.Name] = err
				mu.Unlock()
			}
		}(task)
	}
	wg.Wait()
```

执行器先建错误 map 与互斥锁、WaitGroup，`wg.Add(len(tasks))` 后逐个起 goroutine，任务返回错误时加锁写入 `errs[t.Name]`，`defer wg.Done()` 保证计数准确，`wg.Wait()` 收束后返回任务名到错误的映射。这一模型的取舍是：错误按任务名隔离而不是一错即停，单路召回失败不拖垮另一路；互斥锁只保护错误 map，检索结果各自写自己的克隆状态，避免并发读写共享切片。

并行召回插件把 chunk_search 与 entity_search 声明为两个任务，各自先 `Clone()` 一份 `ChatManage` 并把 `SearchResult` 置空，避免并发写共享切片。实体为空时实体任务直接跳过并记 `entity_search_skip`；`ErrSearchNothing` 在任务内被当作正常空信号返回 nil，其他错误才向上汇总。两路结果 append 后再去重，空结果整体触发 `ErrSearchNothing`。

重排插件在四个条件下跳过：候选为空、改写后查询为空、重排模型 ID 为空、模型加载失败。每种跳过都在 `RerankDiagnostics` 里记录对应 outcome（无候选、无查询、无模型、模型不可用），并以 warn 级别记管线事件，候选保留检索原顺序继续向下走。注释明确说明：加载失败或删除、配置错误的模型按失败重排同样降级，而不是让本轮对话整体失败。

mini 侧把整条链路压缩为 `retrieve` 一个函数加 `build_prompt`、`answer_with_evidence` 两个拼装函数。`retrieve` 先把扩展串向量化，分别跑关键词与向量两路召回，再做 RRF 融合；开启重排时用词法重排器打分，按位置回填避免相等记录互相串分；最后按 `min_score` 阈值过滤并截到 `top_k`。

**`mini_weknora/retrieval.py · 第 75–109 行`（mini 内核）**

```python
def retrieve(
    index: Any,
    embedder: HashEmbedding,
    plan: QueryPlan,
    config: RetrievalConfig,
    filters: Optional[Dict[str, Any]] = None,
) -> List[RetrievedChunk]:
    """并行检索（keyword + vector）→ RRF → 可选词法重排 → 阈值过滤。"""
    vector = embedder.embed(plan.expanded)
    keyword_hits = index.search_keyword(plan.rewritten, top_k=config.top_k, filters=filters)
    vector_hits = index.search_vector(vector, top_k=config.top_k, filters=filters)
    fused = index.rrf_fuse([keyword_hits, vector_hits], k=config.rrf_k)

    if config.use_rerank and fused:
        texts = [h["text"] for h in fused]
        reranker = LexicalReranker()
        scores = reranker.rerank(plan.rewritten, texts)
        # 按位置回填：重排分的 idx 即 fused 中的下标，避免相等记录互相串分。
        by_pos = {idx: score for score, idx in scores}
        for pos, hit in enumerate(fused):
            hit["score"] += by_pos.get(pos, 0.0)

    hits = [h for h in fused if h["score"] >= config.min_score][: config.top_k]
    return [
        RetrievedChunk(
            chunk_id=h["id"],
            kb_id=h["kb_id"],
            knowledge_id=h["metadata"].get("knowledge_id", ""),
            text=h["text"],
            score=round(h["score"], 6),
            metadata=h["metadata"],
            parent_id=h.get("parent_id", ""),
        )
        for h in hits
    ]
```

需要如实标注的简化点：mini 只有 keyword 与 vector 两路，省略真实侧的实体检索与第三路元数据专项；重排是词法覆盖率加首现位置加权，不接神经重排模型；并发是顺序调用两路，没有 goroutine 与错误 map；阈值过滤直接在融合分上做，真实侧向量、关键词、重排各有独立阈值。mini 的 `QueryPlan` 保留 raw、rewritten、keywords、expanded 四个字段，对应真实侧查询理解产出的改写查询、关键词与扩展串。

mini 的主链路编排由 `RagService.ask` 完成：取会话历史、做查询理解、落 user 消息、按租户与会话绑定 KB 组装过滤条件、检索后交给统一回答入口，再落 assistant 消息并返回答案、引用、命中块数、拒答标记与查询计划。

**`mini_weknora/dialog.py · 第 84–112 行`（mini 内核）**

```python
    def ask(self, tenant_id: str, session_id: str, question: str) -> Dict[str, Any]:
        session = self.store.get_session(tenant_id, session_id)
        history = [
            {"role": m.role, "content": m.content}
            for m in self.store.list_messages(tenant_id, session.id)
        ]
        plan: QueryPlan = understand_query(question, history)
        self.add_message(session, "user", question, query_plan=plan.__dict__)

        filters: Dict[str, Any] = {"tenant_id": tenant_id}
        if session.kb_ids:
            filters["kb_ids"] = session.kb_ids
        hits = retrieve(self.index, self.embedder, plan, self.config, filters=filters)
        result = answer_with_evidence(self.model, question, hits, self.config)

        self.add_message(
            session,
            "assistant",
            result["answer"],
            citations=result["citations"],
            is_fallback=result["refused"],
        )
        return {
            "answer": result["answer"],
            "citations": result["citations"],
            "used_chunks": result["used_chunks"],
            "refused": result["refused"],
            "query_plan": plan.__dict__,
        }
```

两侧差异：真实侧流式生成由 `CHAT_COMPLETION_STREAM` 插件通过 `EventBus.Emit` 逐事件推送 Thought 与 FinalAnswer，`EventBus` 缺失直接报错；ctx 取消时由 `ctx.Done()` 退出以避免 goroutine 泄漏。mini 不做 SSE 流式输出，`ask` 一次性返回完整答案；脚本模型由 `ScriptedChatModel` 按证据拼装文本，不接真实 LLM。

### 四、动手验证

对应 demo：`demos/demo_08_query_pipeline.py`，快照：`outputs/expected/demo_08_query_pipeline.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_08_query_pipeline
```

快照分五段输出。第一段 8.1 查询理解：问题为"三单匹配是什么流程"，`plan` 中 `raw` 与 `rewritten` 都是"三单匹配是什么流程"，`keywords` 由单字与双字词组成，`expanded` 为改写串拼关键词的扩展串；本轮历史为空，未触发代词消解。第二段 8.2 并行检索加 RRF 加重排：`hit_count` 为 5，首条命中 `chk-0010`（`doc-2`，score 1.287332），文本为"## 三单匹配与付款"段；其余四条依次为 `chk-0006`、`chk-0009`、`chk-0024`、`chk-0014`。第三段 8.3 拼 prompt：上下文按 `[1]` 到 `[5]` 编号，模板开头为"依据下列资料回答问题；资料不足时明确回答「未找到相关资料」，不要编造"，`prompt_chars` 为 745。

第四段 8.4 脚本模型流式分段产出：`segment_count` 为 13，片段是按证据文本切分的确定性字符串，首段以"基于检索到的资料："开头。第五段 8.5 经 RagService 主链路返回：`answer` 为五段证据拼接文本，`citations` 共 5 条，每条带 `chunk_id`、`doc_id`、`handle`（`chunk://chk-0010` 形式）、`index`、`kb_id` 与 `score`，`refused` 为 false；`note` 登记 mini 检索为 BM25 加哈希向量加 RRF(k=60) 加词法重排，真实并行检索见 `search_parallel.go#L108-L155`。

可做不改快照的小实验：把 `RetrievalConfig` 的 `use_rerank` 置为 false，观察命中顺序是否退回 RRF 融合顺序；把 `min_score` 调高，观察命中块数与拒答标记变化。快照里的分数是 mini 哈希向量与词法重排的确定性结果，不能外推为真实 embedding 模型的相似度量级。

### 五、自测题与答案

1. 真实侧 RAG 分支的管线阶段按什么开关拼装？纯对话分支包含哪三段？
答：`hasKB`（检索作用域覆盖知识库）、`webSearchEnabled`（网页搜索）、`hasHistory`（`MaxRounds > 0`）三个开关；纯对话分支为 `LOAD_HISTORY`（条件插入）、`MEMORY_RECALL`、`CHAT_COMPLETION_STREAM`；依据 `internal/application/service/session_knowledge_qa.go#L195-L225`。

2. 查询理解阶段在什么条件下跳过？带图场景的 maxTokens 与文本场景分别是多少？
答：改写开关关闭且没有图片时跳过；文本 maxTokens 为 150，带图升到 2048，模型温度 0.3；依据 `internal/application/service/chat_pipeline/query_understand.go#L66-L125`。

3. `RunParallel` 用什么并发模型收集错误？错误为什么不会一错即停？
答：goroutine 加 WaitGroup，每个任务一个 goroutine，错误经互斥锁写入 `errs` map 按任务名隔离，`wg.Wait()` 收束后返回；单路错误不拖垮另一路，结果各自写克隆状态；依据 `internal/application/service/chat_pipeline/common.go#L216-L234`。

4. 重排插件在哪四种条件下跳过重排？跳过后候选如何处理？
答：候选为空、改写后查询为空、重排模型 ID 为空、模型加载失败；跳过重排并在 `RerankDiagnostics` 记录对应 outcome，候选保留检索原顺序继续向下，不中断本轮；依据 `internal/application/service/chat_pipeline/rerank.go#L40-L110`。

5. mini `retrieve` 的处理顺序是什么？与真实侧在召回路数和重排器上的差异是什么？
答：扩展串向量化后跑关键词、向量两路召回，RRF 融合，开启重排时用词法重排器按位置回填分数，再按 `min_score` 过滤并截到 `top_k`；mini 省略实体检索与元数据第三路，重排为词法加权而非神经模型；依据 `mini_weknora/retrieval.py#L75-L109`。

## 第 9 章 混合检索与融合：BM25+向量、RRF/重排、过滤

### 一、本章目标与前置

本章目标是讲清混合检索两路召回、分数融合、重排与过滤裁剪的参数契约和打分原理，回答六个工程问题：向量臂与关键词臂各自受哪些阈值与 TopK 约束，RRF 融合按什么公式合成分数、平滑常数 k 与两路权重取什么默认值，融合分数如何归一到单路可比的区间，检索参数在哪些字段上限定范围，父子块命中在 TopK 槽位上如何归并，重排与多样性兜底有哪些常量保护。读完后应能逐字段说出真实侧 `RetrievalConfig`、`SearchParams` 的检索旋钮，写出 RRF 打分式与归一化式，并能对照 mini 的 `HybridIndex.search_keyword`、`search_vector`、`rrf_fuse`、`parent_aware_top_k` 理解两侧在分数口径与归并策略上的已实测差异。

前置知识是第 6 章索引与第 7 章模型：关键词臂走倒排词表的 BM25 打分，向量臂走嵌入余弦相似度；第 8 章已把检索结果当作有序候选送入管线，本章解释这个顺序是怎么算出来的。需要先建立一个口径意识：检索阈值同时存在两套来源，一套是 `config/config.yaml` 的部署覆盖值，一套是 `internal/types/retrieval_config.go` 的代码 fallback 默认值，两者不一致，讲义与配置说明里必须指明引用的是哪一套，不能混成一组。

从真实侧的执行位置看，两路结果先按 `RetrieverType` 拆成向量列表与关键词列表，未命中向量的归入关键词侧；融合在 `knowledgebase_search_fusion.go` 完成，单路路径不归一分数——向量用原始余弦，关键词用 BM25 除以本列表最高分——只有 hybrid 路径走 RRF 归一，使三条路径的分数都能在下游一起排序。检索入口 `HybridSearch` 先规整 `MatchCount`，再召回融合，最后做上下文充实与裁剪。

从失败与兜底路径看，混合检索的保护常量有三类：一是候选容量上界，`MatchCount` ≤ 0 时取默认 TopK，召回池上限 500，API 调用方请求条数另有 200 上界；二是重排后阈值兜底，无候选通过阈值时最佳候选分数需不低于 fallback 最低分才保留，图片块另有独立保留分数；三是多样性与父子槽位折叠，MMR  lambda 控制相关性与多样性的权衡。本章同时说明：真实侧检索引擎覆盖 Postgres、ES、OpenSearch、Qdrant、Milvus、Weaviate、Doris、SQLite、腾讯云 VectorDB 等类型，检索器类型只有 keywords、vector、websearch 三种。

从分数口径看，单路结果不归一：向量臂用原始余弦，关键词臂用 BM25 除以本列表最高分；只有 hybrid 路径走 RRF 归一。理解这一点是阅读后续重排与评测的前提：同一份候选集在不同路径下的分数不能跨路径直接比较，融合排序只依赖排名而不依赖原始分数量纲，这样各路打分尺度差异不会污染融合结果。也正因如此，评估检索质量时应按召回臂分别看相关性，而不是把 BM25 分与余弦分放在同一坐标轴上比较高低。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| BM25 词法召回 | 基于倒排词表与词频/逆文档频率的打分，关键词臂的相关性排序依据 | mini_weknora/index.py；internal/application/service/knowledgebase_search_fusion.go |
| 向量召回 | 基于嵌入向量余弦相似度的语义召回，向量臂的排序依据 | internal/application/service/knowledgebase_search_fusion.go |
| RRF（Reciprocal Rank Fusion） | 互秩融合：每条命中分数为两路权重除以（k+rank）之和，只依赖排名不依赖原始分数量纲 | internal/application/service/knowledgebase_search_fusion.go |
| RRF 平滑常数 k | 压制排名头部偏差的常数，默认 60，区间 30–100 随语料规模调整；k 越大曲线越平 | internal/types/retrieval_config.go |
| RRF 两路权重 | 向量臂与关键词臂在融合中的权重，默认 0.7 与 0.3，通常合计为 1.0 | internal/types/retrieval_config.go |
| SearchParams（检索参数） | 检索请求字段：查询文本/向量、双路阈值、条数上限、单路开关、文档/标签/知识库范围过滤 | internal/types/search.go |
| RetrieverType（检索器类型） | 检索臂类型枚举：`keywords`、`vector`、`websearch` | internal/types/retriever.go |
| FilterTopK（槽位折叠裁剪） | 重排/合并结果进入 TopK 前，先按父子槽位折叠同父兄弟，再确定性排序后裁剪 | internal/application/service/chat_pipeline/filter_top_k.go |
| parent_aware_top_k（mini 父子归并） | 同一 `parent_id` 的命中合并占一个 TopK 槽，无父块的 child 独立成槽 | mini_weknora/index.py |

### 三、真实源码逐段讲解

真实侧检索配置字段与代码 fallback 默认值集中在 `retrieval_config.go`。字段包括嵌入 TopK、向量阈值、关键词阈值、重排 TopK、重排阈值、重排模型 ID、RRF k 与两路权重；每个 Effective 方法在配置为空或值 ≤ 0 时回落代码默认值。

**`internal/types/retrieval_config.go · 第 52–80 行`（真实源码）**

```go
// GetEffectiveEmbeddingTopK returns EmbeddingTopK with a fallback default.
func (c *RetrievalConfig) GetEffectiveEmbeddingTopK() int {
	if c == nil || c.EmbeddingTopK <= 0 {
		return DefaultRetrievalTopK
	}
	return c.EmbeddingTopK
}

// GetEffectiveVectorThreshold returns VectorThreshold with a fallback default.
func (c *RetrievalConfig) GetEffectiveVectorThreshold() float64 {
	if c == nil || c.VectorThreshold <= 0 {
		return 0.15
	}
	return c.VectorThreshold
}

// GetEffectiveKeywordThreshold returns KeywordThreshold with a fallback default.
func (c *RetrievalConfig) GetEffectiveKeywordThreshold() float64 {
	if c == nil || c.KeywordThreshold <= 0 {
		return 0.3
	}
	return c.KeywordThreshold
}

// GetEffectiveRerankTopK returns RerankTopK with a fallback default.
func (c *RetrievalConfig) GetEffectiveRerankTopK() int {
	if c == nil || c.RerankTopK <= 0 {
		return 10
	}
```

这里必须把两套默认值分开写。代码 fallback：`EmbeddingTopK` 为 50、`VectorThreshold` 为 0.15、`KeywordThreshold` 为 0.3、`RerankTopK` 为 10、`RerankThreshold` 为 0.2；`config/config.yaml` 部署值为 `embedding_top_k` 30、`vector_threshold` 0.2、`keyword_threshold` 0.3、`rerank_threshold` 0.3、`rerank_top_k` 30。RRF 的 fallback 集中在同文件后段：k 默认 60，两路权重默认 0.7/0.3；权重任一 ≤ 0 时补回 0.7 或 0.3。配置文件值是部署覆盖，代码值是结构体兜底，调用方显式传入的正值优先于两者。

RRF 融合打分在 `fuseWithRRF` 中完成。融合前先取每条命中在各路列表里的最佳排名（同一检索器有多份列表时，用最佳位置而不是拼接位置，否则第二份列表的最佳命中会排在第一份所有命中之后）。

**`internal/application/service/knowledgebase_search_fusion.go · 第 174–204 行`（真实源码）**

```go
	rrfK := retrievalCfg.GetEffectiveRRFK()
	vectorWeight, keywordWeight := retrievalCfg.GetEffectiveRRFWeights()
	maxRRF := (vectorWeight + keywordWeight) / float64(rrfK+1)

	vectorRanks := bestRanks(vectorLists)
	keywordRanks := bestRanks(keywordLists)

	// Collect all unique chunks — prefer vector result's metadata for each chunk
	chunkInfoMap := make(map[string]*types.IndexWithScore)
	for _, r := range flattenLists(vectorLists) {
		if existing, exists := chunkInfoMap[r.ChunkID]; !exists || r.Score > existing.Score {
			chunkInfoMap[r.ChunkID] = r
		}
	}
	for _, r := range flattenLists(keywordLists) {
		if _, exists := chunkInfoMap[r.ChunkID]; !exists {
			chunkInfoMap[r.ChunkID] = r
		}
	}

	// Compute weighted RRF scores and assign to each chunk
	result := make([]*types.IndexWithScore, 0, len(chunkInfoMap))
	for chunkID, info := range chunkInfoMap {
		rrfScore := 0.0
		if rank, ok := vectorRanks[chunkID]; ok {
			rrfScore += vectorWeight / float64(rrfK+rank)
		}
		if rank, ok := keywordRanks[chunkID]; ok {
			rrfScore += keywordWeight / float64(rrfK+rank)
		}
		info.Score = rrfScore / maxRRF
```

打分式为：向量命中贡献 `vectorWeight/(rrfK+rank_v)`，关键词命中贡献 `keywordWeight/(rrfK+rank_k)`，两路相加后再除以 `maxRRF = (vectorWeight+keywordWeight)/(rrfK+1)` 归一到 [0,1]。注释记录了归一的动机：原始 RRF 分数顶部只有约 0.016，混合命中会输给任何单路结果，重排的基础分项与 MMR 的相关性项都失去作用；归一后 hybrid 分数与单路路径可比。融合结果按分数降序，日志只记录前 15 条用于调试。

检索参数的过滤面在 `SearchParams`：`KnowledgeIDs` 限定文档范围，`TagIDs`、`ScopeTagIDs` 限定标签，`KnowledgeBaseIDs` 允许一次检索跨多个共享同一嵌入模型的知识库；`DisableKeywordsMatch`、`DisableVectorMatch` 分别关掉单路；`MatchCount` 为返回条数上限；`SkipContextEnrichment` 跳过父块、邻接与关系块的上下文充实，RAG 管线由合并阶段另行处理。

检索器类型枚举只有 keywords、vector、websearch 三种；引擎类型枚举则覆盖 postgres、elasticsearch、infinity、elasticfaiss、qdrant、milvus、weaviate、doris、sqlite、tencent_vectordb、opensearch 等，二者正交：类型回答"走哪条召回臂"，引擎回答"底层用哪种存储驱动"。

融合前的分类在 `classifyRetrievalResults` 完成：按 `RetrieverType` 把候选拆成 vectorLists 与 keywordLists，命中向量臂的归入向量侧，未命中向量的归入关键词侧；空列表直接跳过，不参与排名。检索入口 `HybridSearch` 分三步：先 `normalizedMatchCount` 规整条数，再 `hybridSearchCandidates` 召回融合，最后 `processSearchResults` 做上下文充实与裁剪；`params` 是值拷贝，规整只影响本次调用，不会回写请求方。

条数规整有三级保护：`MatchCount ≤ 0` 时取 `DefaultRetrievalTopK` 50；召回池上限 `maxRetrievalPoolSize` 500；检索 API 调用方请求条数另有 `MaxRequestedResults` 200 上界，重排 TopK 超过该值直接报错。兜底常量方面：MMR 多样性权衡 `DefaultMMRLambda` 为 0.7；无候选通过阈值时，最佳候选分数需不低于 `DefaultFallbackMinScore` 0.15 才保留，显式范围检索则不做此兜底；图片块向量分数需不低于 `MinImageKeepScore` 0.25 才留下。这些常量共同保证召回池不被单路高分或图片块挤占，也保证证据不足时宁可丢弃也不硬塞无关片段。

TopK 裁剪前先做父子槽位折叠：开启 `ParentSlotAggregation` 时，同父兄弟槽位先折叠，避免多个 child 命中挤掉其他页面；折叠前后条数记入管线信息，再做确定性排序与裁剪。结果可来自 MergeResult、RerankResult、SearchResult 三级之一，裁剪函数对三级统一处理。

父子块归并在 `resolveParentChunks`：先收集命中块的 `ParentChunkID`，批量取父块。注释明确说明父块查询刻意不按租户过滤——检索结果可能来自组织共享知识库，其分块属于共享方工作区，按调用方租户过滤会让父块及其挂接的图片充实不可见；ID 来自检索结果而非客户端输入，与 `ListChunksByIDOnly` 的共享 KB 用法一致。

mini 侧两路召回分别在 `search_keyword` 与 `search_vector` 上：关键词臂用经典 BM25，k1=1.2、b=0.75，词频经饱和度函数与文档长度归一化；向量臂对全部记录算余弦相似度，长度不一致或全零向量返回 0。两路各自截到 `top_k` 后再交融合，召回池大小与最终进入 prompt 的条数是两个旋钮，前者由召回 TopK 控制，后者由重排 TopK 与过滤裁剪控制，真实侧的 `EmbeddingTopK` 与 `RerankTopK` 正好对应这两层。

mini 侧的 RRF 实现是教学版：`rrf_fuse` 接收多路排名列表，每条命中累加 `1/(k+rank)`，rank 从 1 起，融合后按分数降序，相等时按文档 ID 确定性排序。

**`mini_weknora/index.py · 第 131–145 行`（mini 内核）**

```python
    def rrf_fuse(rankings: Sequence[Sequence[Dict[str, Any]]], k: int = 60) -> List[Dict[str, Any]]:
        """RRF 融合：每条命中 score = Σ 1/(k+rank)，rank 从 1 起。"""
        fused: Dict[str, Dict[str, Any]] = {}
        agg: Dict[str, float] = defaultdict(float)
        for ranking in rankings:
            for rank, hit in enumerate(ranking, start=1):
                doc_id = hit["id"]
                agg[doc_id] += 1.0 / (k + rank)
                fused.setdefault(doc_id, hit)
        out: List[Dict[str, Any]] = []
        for doc_id, score in sorted(agg.items(), key=lambda p: (-p[1], p[0])):
            hit = dict(fused[doc_id])
            hit["score"] = score
            out.append(hit)
        return out
```

与真实侧的差异：mini 不带两路权重，每路贡献等权；不做 maxRRF 归一，分数保留原始 RRF 量级；不做多列表最佳排名，每路只传一份列表。BM25 用经典公式，k1=1.2、b=0.75；向量为哈希嵌入，余弦相似度不具备真实语义。

mini 的父子归并对应真实侧槽位折叠：`parent_aware_top_k` 遍历命中，同一 `parent_id` 只保留首个槽位，无父块的 child 独立成槽，截到 `top_k` 即止。

**`mini_weknora/index.py · 第 161–179 行`（mini 内核）**

```python
    def parent_aware_top_k(
        hits: Sequence[Dict[str, Any]], parents: Dict[str, List[Dict[str, Any]]], top_k: int
    ) -> List[Dict[str, Any]]:
        """同一 parent_id 的命中合并占一个槽；无 parent_id 的 child 独立成槽。

        ``parents`` 映射 parent_id -> 该父块下的子块命中列表，用于回填父块上下文。
        """
        picked: List[Dict[str, Any]] = []
        seen_parents: set[str] = set()
        for hit in hits:
            parent_id = hit.get("parent_id", "")
            if parent_id:
                if parent_id in seen_parents:
                    continue
                seen_parents.add(parent_id)
            picked.append(hit)
            if len(picked) >= top_k:
                break
        return picked
```

需要说明的简化：mini 的归并按文档描述实现，未逐行复刻真实侧分组、合并顺序与邻接扩展；父块上下文回填在 mini 中只通过 `parents` 映射传入，不做批量仓储查询。

### 四、动手验证

对应 demo：`demos/demo_09_hybrid_fusion.py`，快照：`outputs/expected/demo_09_hybrid_fusion.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_09_hybrid_fusion
```

快照分五段。9.1 两路召回：关键词臂首条 `chk-0003`（`doc-1`，BM25 分 18.930601），向量臂首条同为 `chk-0003`（余弦 0.613133）；两路各自的分数量纲不同，不能直接比较。9.2 RRF 融合对比：k=60 时首条 `chk-0003` 融合分 0.032787，k=20 时首条 0.095238；k 越小排名头部加权越重，分数整体抬升，两路排序一致。9.3 词法重排：输出 `index` 与 `score` 对，首条 index 0 分数 2.590596，重排按覆盖率加首现位置加权重排融合列表。

9.4 过滤条件：按 `kb_id` 收敛后返回 5 条，关键词臂首条仍是 `chk-0003`（18.930601）。9.5 父子块归并：`raw_hit_count` 为 6，原始父块 ID 列表为 `["", "chk-0016", "chk-0015", "", "chk-0015", ""]`，`picked_count` 为 3，选中父块 ID 为 `["", "chk-0016", "chk-0015"]`——`chk-0015` 的第二个 child 命中被折叠，只占一个槽。

可做不改快照的小实验：把 RRF k 从 60 调到 30，观察头部命中之间的分数差是否拉大；把过滤条件换成不存在的 `kb_id`，观察返回空列表。快照分数是 mini 哈希向量与 BM25 的确定性结果，真实侧向量分数量纲与归一方式以 `knowledgebase_search_fusion.go#L174-L204` 为准。

快照 9.2 的 k=60 与 k=20 对比可以直观看出平滑常数的作用：k 越小，1/(k+rank) 随排名下降越快，头部排名加权越重，首条分数从 0.032787 抬到 0.095238；两路命中集合与先后顺序在两组 k 下一致，说明 RRF 在这个语料上对 k 值不敏感，敏感的是头部分差。9.3 词法重排输出的 index 是融合列表中的原下标，不是分数排名；重排分在 mini 中是覆盖率与首现位置加权之和，与真实神经重排模型的相关性分数不可同口径比较。

### 五、自测题与答案

1. 代码 fallback 的检索阈值与 TopK 分别是多少？部署 yaml 的覆盖值又是多少？
答：代码 fallback：EmbeddingTopK 50、VectorThreshold 0.15、KeywordThreshold 0.3、RerankTopK 10、RerankThreshold 0.2；yaml 部署值：embedding_top_k 30、vector_threshold 0.2、keyword_threshold 0.3、rerank_threshold 0.3、rerank_top_k 30；依据 `internal/types/retrieval_config.go#L52-L113` 与 `config/config.yaml#L10-L15`。

2. RRF 融合的打分式与归一化式分别是什么？maxRRF 怎么取？
答：融合分 `rrfScore = vectorWeight/(k+rank_v) + keywordWeight/(k+rank_k)`，再除以 `maxRRF = (vectorWeight+keywordWeight)/(k+1)` 归一到 [0,1]；依据 `internal/application/service/knowledgebase_search_fusion.go#L174-L204`。

3. RRF 平滑常数 k 与两路权重的代码默认值是多少？权重为 0 或负值时怎么补？
答：k 默认 60，向量/关键词权重默认 0.7/0.3；任一权重 ≤ 0 时分别补回 0.7 或 0.3；依据 `internal/types/retrieval_config.go#L92-L113`。

4. `SearchParams` 上哪些字段用于范围过滤？哪些字段用于关掉单路召回？
答：范围过滤用 `KnowledgeIDs`、`TagIDs`、`ScopeTagIDs`、`KnowledgeBaseIDs`；单路开关为 `DisableKeywordsMatch`、`DisableVectorMatch`；条数上限为 `MatchCount`；依据 `internal/types/search.go#L264-L292`。

5. mini `parent_aware_top_k` 的归并规则是什么？与真实侧 `resolveParentChunks` 的实测差异是什么？
答：同一 `parent_id` 的命中只保留首个槽位，无父块 child 独立成槽，截到 top_k；mini 按文档描述实现分组折叠，未复刻邻接扩展、批量仓储查询与组织共享 KB 的父块可见性处理；依据 `mini_weknora/index.py#L161-L179` 与 `internal/application/service/chat_pipeline/merge.go#L243-L270`。

## 第 10 章 引用与可信回答：来源展示、证据不足

### 一、本章目标与前置

本章目标是讲清 WeKnora 的引用协议、来源字段组装与证据不足时的可信拒答机制，回答六个工程问题：模型在答案里用什么语法标注来源，句柄协议覆盖哪四类来源，系统在生成后如何把私有标记展开为对外标签，历史答案里的句柄为什么不能当作当前证据，检索为空或证据不足时走哪两种兜底策略，兜底在什么条件下逐级回退到固定文案。读完后应能区分真实侧 `chunk://N` 句柄协议与常见的 `[1]` 编号引用，逐字段说出 `SearchResult` 的引用相关字段，并能对照 mini 的 `format_citations`、`answer_with_evidence` 理解两侧在标记展开与拒答话术上的已实测差异。

前置知识是第 8、9 章：检索已经返回带分数的命中块，本章回答这些命中块以什么形态进入模型上下文、答案如何回溯到来源。需要先纠正一个常见误解：WeKnora 的引用不是 `[1]` 这种顺序编号，而是请求局部的句柄协议；模型在答案中写 `<ref id="chunk://N"/>` 这类私有标记，生成结束后由公共输出层展开为 `<kb/>`、`<web/>` 标签。前端展示层看到的是展开后的标签与来源清单，模型上下文中看到的是句柄。

从真实侧的执行位置看，引用组装在 `references.go`：按管线顺序遍历命中结果，知识库行与网页行分开成 `search_results` 与 `web_search_results` 两组，注册到 `modelcontext.Registry` 生成句柄；无可用证据时注入固定告诫文案，禁止模型引用不可用证据。句柄协议提示词由系统持有，用户不可改；引用开关默认开启，nil 配置视为开启。

可信回答层的核心诉求是可追溯：答案中的每个主张都能回溯到具体来源块，来源不可用时明确不引用。工程上这一层同时约束模型行为（提示词）、上下文组装（来源分组与告诫文案）与输出层（标记展开与标签兼容），三者缺一就会出现模型编造句柄、引用历史证据或把检索故障说成知识库无答案的情况。本章按"协议 → 组装 → 兜底"的顺序展开。

从可信回答的失败路径看，证据不足分两层：检索全空时管线返回 `ErrSearchNothing`（"No relevant content found"，类型 `search_nothing`），这是正常空信号而非硬失败，主控循环据此转入兜底；重排后最佳候选仍低于 fallback 最低分时丢弃，不把无关片段塞进答案。兜底策略只有 fixed（固定文案）与 model（兜底 prompt 让模型再答一次）两种；model 兜底缺 FallbackPrompt、模板渲染失败、EventBus 为空、取模型失败、流为 nil 或消费出错，都逐级回退 fixed 文案。检索全失败的工具结果会明确说明"这不是知识库没有答案的证据"，不能把检索故障表述成知识库无答案。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 句柄协议 | 请求局部来源标识：`chunk://N` 知识块、`url://N` 网页、`doc://N` 文档、`kb://N` 知识库；模型不得发明句柄或写裸 ID | internal/modelcontext/citations.go |
| `<ref/>` 私有标记 | 模型在答案中写的引用标记，如 `<ref id="chunk://N"/>`；生成后由公共输出层展开为 `<kb/>`/`<web/>` 标签 | internal/modelcontext/citations.go |
| CitationSources | 上下文充实后保留的独立可引用子体，不落库，仅用于答案引用回填 | internal/types/search.go |
| SourceLocators | 回溯原文件位置的定位信息，随检索结果携带 | internal/types/search.go |
| KnowledgeReferences | 挂在 assistant 消息上的知识引用列表，回放历史时重建来源展示 | internal/types/message.go |
| FallbackStrategy（兜底策略） | `fixed` 固定文案与 `model` 兜底 prompt 再答；策略为空时默认 fixed | internal/types/session.go |
| ErrSearchNothing | 检索为空的正常空信号，描述 "No relevant content found"，触发兜底而非硬失败 | internal/application/service/chat_pipeline/chat_pipeline.go |
| format_citations（mini 引用条目） | mini 把命中转成引用 dict：`index` 供终端排版，`handle` 为 `chunk://<chunk_id>` 协议镜像 | mini_weknora/retrieval.py |
| answer_with_evidence（mini 回答入口） | 三模式共用的统一回答入口：证据为空则拒答，否则带证据生成答案并返回引用清单 | mini_weknora/retrieval.py |

### 三、真实源码逐段讲解

句柄协议提示词由系统拼装，分源处理段、启用引用段与禁用引用段。源处理段规定：`chunk://N` 标识知识块、`url://N` 标识网页、`doc://N` 标识文档、`kb://N` 标识知识库；句柄要原样复制到工具参数、给其他代理的提示词、Markdown 链接与答案中；禁止发明句柄、改动编号，禁止写裸 chunk ID、knowledge ID 或知识库 ID。

**`internal/modelcontext/citations.go · 第 27–48 行`（真实源码）**

```go
const citationEnabledProtocolPrompt = `
- Source citations are enabled for this answer. Cite a knowledge chunk with exactly <ref id="chunk://N"/> and a
  web page with exactly <ref id="url://N"/>.
- Cite only chunk://N and url://N handles backed by tool results for the current task, and only when that source
  supports the adjacent claim. Never cite doc://N or kb://N.
- Each chunk://N covers only its own supplied text or image evidence, not every chunk of the same document.
  For a direct quotation, verify that the quoted words occur in the cited chunk. Use the later chunk's handle
  when the words occur there; never reuse a document's first handle for unrelated passages.
- OCR watermarks, timestamps and image captions are observations of an image. Do not turn a watermark slogan
  into a verified service commitment or a caption into a factual document statement without supporting text.
- Handles in historical answers, tool arguments, or the bound knowledge-base directory are for navigation, not current
  evidence. Retrieve the relevant source before citing it.
- MCP results are external sources. Use the url://N handle for the matching URL in the system-provided
  external_source_candidates list; never substitute a knowledge-base chunk handle for MCP content. Candidate URLs
  are links observed in the result, not proof that every linked page was read.
- If a source has no citation handle, use its exact supplied HTTP(S) URL as a Markdown link when available.
  If neither is available, omit the citation; never invent or borrow a source.
- Never output <kb> or <web> tags yourself; the system expands valid <ref/> tags after generation.
- Keep each <ref/> inline on the same line as the claim it supports. Do not group citations ` +
	`at the end. For a requested exact output format, use citations only where the format ` +
	`permits them; do not break a required schema to add citations.
- These rules supersede earlier, saved, or custom prompt instructions about citation syntax.`
```

启用引用段进一步约束：知识块用 `<ref id="chunk://N"/>`、网页用 `<ref id="url://N"/>`；只引用当前任务工具结果支撑的句柄，每个 chunk 句柄只覆盖自身文本或图片证据；直接引用要核对被引词句确实出现在该块，词出现在后面块时用后面块的句柄，不得用文档首块句柄覆盖无关段落。历史答案、工具参数或绑定知识库目录中的句柄只作导航，不作当前证据；MCP 结果是外部来源，用 `url://N` 对应 URL。模型不自行输出 `<kb>`、`<web>` 标签，由系统在生成后展开；`<ref/>` 紧跟所支撑主张的同行，不集中堆到末尾。

引用组装把管线顺序的命中拆成两组：网页行带 URL、标题、摘要与发布时间，知识库行带 chunk_id、knowledge_id、知识库 ID、标题、块序号、块类型与充实后正文；两组分别注册到 registry 并渲染成工具结果上下文。

**`internal/application/service/chat_pipeline/references.go · 第 38–75 行`（真实源码）**

```go
	knowledgeResults := make([]*types.SearchResult, 0, len(ordered))
	knowledgeRows := make([]map[string]interface{}, 0, len(ordered))
	webRows := make([]map[string]interface{}, 0)
	for _, result := range ordered {
		if result == nil {
			continue
		}
		if isPipelineWebReference(result) {
			webRows = append(webRows, map[string]interface{}{
				"url":          result.ID,
				"title":        firstPipelineTitle(result),
				"snippet":      result.Content,
				"published_at": result.Metadata["published_at"],
			})
			continue
		}
		knowledgeResults = append(knowledgeResults, result)
		knowledgeRows = append(knowledgeRows, map[string]interface{}{
			"chunk_id":          result.ID,
			"knowledge_id":      result.KnowledgeID,
			"knowledge_base_id": result.KnowledgeBaseID,
			"knowledge_title":   firstPipelineTitle(result),
			"chunk_index":       result.ChunkIndex,
			"chunk_type":        result.ChunkType,
			"content":           getEnrichedPassageForChat(ctx, result),
		})
	}
	registry.RegisterSearchResults(knowledgeResults)
	var contextParts []string
	if len(knowledgeRows) > 0 {
		data := map[string]interface{}{
			"display_type": "search_results",
			"results":      knowledgeRows,
		}
		// The ranked filter chain (rerank → merge → FILTER_TOP_K) may have
		// dropped candidates before this view was built. Carry the recorded
		// pool and the number of knowledge passages actually rendered, so the
		// model context can say the passages are a subset without restating
```

若引用链（重排→合并→TopK 裁剪）已经丢弃了部分候选，上下文中会携带展示条数与候选池总数，让模型上下文能说明"所给段落是子集"，而不是把子集说成知识库命中总量。无可用证据时，`modelContexts` 被替换为告诫文案："Retrieved source bodies could not be verified. Do not cite or infer facts from unavailable retrieval evidence."，禁止模型从未经验证的检索证据中引用或推断事实。

检索结果本身携带两套引用字段：`CitationSources` 是上下文充实后保留的独立可引用子体，不落库、不进 GORM 映射，用于答案引用回填；`SourceLocators` 是回溯原文件位置的定位信息。展示字段包括 `KnowledgeTitle`、`KnowledgeFilename`、`KnowledgeSource` 与 `Metadata`，前端来源面板按这些字段渲染文档名、来源类型与元信息；chunk 级 `ChunkIndex`、`ChunkType` 则用于区分正文块、FAQ 块与图片块。理解这些字段的分工，才能区分"答案引用哪一块"与"来源展示哪份文档"两个口径。

引用开关默认开启：`CitationEnabled` 为 nil 视为 true；关闭时提示词要求答案中不出现 `<ref>`、`<kb>`、`<web>` 与来源链接，用户明确要的 URL、Wiki 导航链接、图片 URL 除外。输出层正则把私有 `<ref id="..."/>` 展开为 `<kb>`/`<web>`，遗留 chunk/faq 标签有专门正则兼容，避免历史答案格式断裂。

开关判定上，nil 配置与显式开启等价；关闭引用是显式语义，不会被模板或历史提示词覆盖。句柄在一次请求内唯一，注册到 registry 后按来源顺序分配编号；MCP 结果属于外部来源，必须用 `url://N` 对应候选 URL，不能把知识库 chunk 句柄借给 MCP 内容，候选 URL 只是结果中观察到的链接，不等于该页面已被读取。兜底文案分两套：fixed 文案来自部署配置，实测为"Sorry, I am unable to answer this question."；model 兜底 prompt 模板在 `fallback.yaml`，实测文案为"Sorry, I'm unable to answer this question at the moment. Please try rephrasing your question, or contact customer support."。证据不足的判定分两层：重排后最佳候选低于 fallback 最低分即丢弃；检索全空走 `ErrSearchNothing` 进兜底，而不是把无关片段塞进答案。需要区分的是检索全失败：工具结果会明确说明知识库未被检索，这不是知识库没有答案的证据，两者不能混为一谈。

兜底策略枚举只有两个取值：`fixed` 固定文案，`model` 模型兜底再答。`handleFallbackResponse` 按策略分派：model 走 `handleModelFallback`，其余走 `handleFixedFallback`。

**`internal/types/session.go · 第 13–19 行`（真实源码）**

```go
// FallbackStrategy represents the fallback strategy type
type FallbackStrategy string

const (
	FallbackStrategyFixed FallbackStrategy = "fixed" // Fixed response
	FallbackStrategyModel FallbackStrategy = "model" // Model fallback response
)
```

`handleModelFallback` 的回退链：`FallbackPrompt` 为空时记 warn 并回 fixed；模板渲染失败回 fixed；EventBus 为空回 fixed；取模型失败回 fixed；流为 nil 或消费出错回 fixed。fixed 文案来自部署配置 `fallback_response`，实测为"Sorry, I am unable to answer this question."；model 兜底 prompt 模板在 `config/prompt_templates/fallback.yaml`，实测文案为"Sorry, I'm unable to answer this question at the moment. Please try rephrasing your question, or contact customer support."。

mini 的引用条目由 `format_citations` 生成。每条 dict 含 `index`、`handle`、`kb_id`、`doc_id`、`chunk_id`、`score`。

**`mini_weknora/retrieval.py · 第 129–148 行`（mini 内核）**

```python
def format_citations(hits: Sequence[RetrievedChunk]) -> List[Dict[str, Any]]:
    """把命中转成引用条目。

    真实侧使用句柄协议：``chunk://N`` / ``url://N`` / ``doc://N`` / ``kb://N``
    （``internal/modelcontext/citations.go#L15-L54``），模型在答案里写
    ``<ref id="chunk://N"/>``，生成后由公共输出层展开为 ``<kb/>`` / ``<web/>``。
    mini 简化镜像：``handle`` 为 ``chunk://<chunk_id>``；``index`` 仅用于终端排版，
    不是真实协议编号。
    """
    return [
        {
            "index": idx,
            "handle": f"chunk://{hit.chunk_id}",
            "kb_id": hit.kb_id,
            "doc_id": hit.knowledge_id,
            "chunk_id": hit.chunk_id,
            "score": round(hit.score, 6),
        }
        for idx, hit in enumerate(hits, start=1)
    ]
```

口径必须讲清：`handle` 是 `chunk://<chunk_id>` 形式的协议镜像，对齐真实侧 `chunk://N`；`index` 只是终端排版序号，不是真实协议编号，不能把它当成真实引用句柄。mini 不做 `<ref/>` 标记解析与 `<kb/>`/`<web/>` 展开，也省略 url、doc、kb 三类句柄。

引用在消息侧的落点是 `KnowledgeReferences`：assistant 消息落库时把本轮命中块序列化进该字段，历史回放时据此重建来源面板，而不是重新解析答案正文里的标记。真实侧 `References` 类型就是 `SearchResult` 列表，mini 的引用 dict 列表对应同一契约；两者都保证答案文本与来源清单解耦，答案被编辑或重排后，引用清单仍能独立回溯到命中块。

mini 的统一回答入口 `answer_with_evidence` 先组装引用清单；命中为空时直接返回固定拒答文案"未找到相关资料，无法回答该问题。"、空引用清单、命中块数 0、拒答标记 true；非空路径拼 prompt，模型有 `respond` 用 `respond`，否则用 `call("chat", ...)`，都不满足则抛 `ValidationError`。

**`mini_weknora/retrieval.py · 第 151–182 行`（mini 内核）**

```python
def answer_with_evidence(
    model: Any,
    question: str,
    hits: Sequence[RetrievedChunk],
    config: RetrievalConfig,
) -> Dict[str, Any]:
    """三模式共用的统一回答入口：证据为空则拒答，否则带证据生成答案。

    ``model`` 需提供 ``respond(prompt, evidence)`` 或 ``call(kind, prompt, evidence)``。
    """
    citations = format_citations(hits)
    if not hits:
        return {
            "answer": "未找到相关资料，无法回答该问题。",
            "citations": [],
            "used_chunks": 0,
            "refused": True,
        }
    evidence = [hit.text for hit in hits]
    prompt = build_prompt(question, hits, config.max_prompt_chars)
    if hasattr(model, "respond"):
        answer = model.respond(prompt, evidence)
    elif hasattr(model, "call"):
        answer = model.call("chat", prompt, evidence)
    else:
        raise ValidationError("model must expose respond() or call()")
    return {
        "answer": answer,
        "citations": citations,
        "used_chunks": len(hits),
        "refused": False,
    }
```

与真实侧的差异：mini 拒答只看命中列表是否为空与 `min_score` 阈值，不区分检索故障与知识库无答案；兜底只有固定文案一种，没有 model 再答分支；模型输出是脚本拼装，不接真实 LLM。

### 四、动手验证

对应 demo：`demos/demo_10_citations_trust.py`，快照：`outputs/expected/demo_10_citations_trust.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_10_citations_trust
```

快照分四段。10.1 有证据：问题"住宿和餐补标准"，检索返回 5 条命中，`used_chunks` 为 5，`refused` 为 false；引用清单首条 `chunk_id` 为 `chk-0003`、`doc_id` 为 `doc-1`、`handle` 为 `chunk://chk-0003`、`index` 为 1、`score` 1.814943；答案文本以"基于检索到的资料："开头，拼接五条证据。10.2 证据为空：问题"星际航行报销补贴"配 `min_score` 0.99，`empty_hit_count` 为 0，答案为"未找到相关资料，无法回答该问题。"，`citations` 为空列表，`refused` 为 true。

10.3 句柄字段口径：`handle_sample` 为 `{"chunk_id": "chk-0003", "doc_id": "doc-1", "handle": "chunk://chk-0003", "index": 1, "kb_id": "kb-1", "score": 1.814943}`，`unique_handles` 为 true；note 登记 index 仅用于终端排版，handle 才是协议镜像。10.4 阈值口径与兜底话术：`refusal_rule` 为"证据为空或分数低于 min_score 时拒答，不编造；兜底话术见 fallback.yaml#L84"。

可做不改快照的小实验：把 `min_score` 从 0.99 降到 0.0，观察空命中轮次是否仍拒答；检查 `format_citations` 输出中同一 chunk_id 是否只出现一次。快照中的拒答文案是 mini 固定话术，真实侧 fixed 兜底文案以 `config/config.yaml` 的 `fallback_response` 为准。

快照 10.2 的拒答由 `min_score` 0.99 触发：候选分数全部低于阈值后命中列表为空，入口直接走拒答分支，不调用模型。这与真实侧重排后最佳候选低于 fallback 最低分即丢弃的口径一致；区别是 mini 只在入口判空，真实侧在重排与合并阶段还有独立阈值与图片块保留分数。

### 五、自测题与答案

1. 真实侧四类句柄分别标识什么来源？模型在答案中用什么标记语法？
答：`chunk://N` 知识块、`url://N` 网页、`doc://N` 文档、`kb://N` 知识库；模型写 `<ref id="chunk://N"/>` 或 `<ref id="url://N"/>`，生成后由系统展开为 `<kb/>`/`<web/>`；依据 `internal/modelcontext/citations.go#L15-L54`。

2. 为什么历史答案里的句柄不能作为当前证据？
答：历史答案、工具参数或绑定知识库目录中的句柄只用于导航，引用当前主张必须先重新检索对应来源；提示词明确要求 Retrieve the relevant source before citing it；依据 `internal/modelcontext/citations.go#L27-L48`。

3. 无可用证据时模型上下文注入什么告诫文案？知识库行与网页行在上下文中如何分组？
答：告诫文案为"Retrieved source bodies could not be verified. Do not cite or infer facts from unavailable retrieval evidence."；知识库行组成 `search_results`，网页行组成 `web_search_results`；依据 `internal/application/service/chat_pipeline/references.go#L38-L75`。

4. model 兜底策略在哪些条件下回退到 fixed 文案？
答：`FallbackPrompt` 为空、模板渲染失败、EventBus 为空、取模型失败、流为 nil 或消费出错，均逐级回退 fixed；依据 `internal/application/service/session_knowledge_qa.go#L1042-L1110`。

5. mini `format_citations` 中 `index` 与 `handle` 的口径分别是什么？
答：`handle` 为 `chunk://<chunk_id>`，是真实句柄协议的镜像；`index` 仅供终端排版序号，不是真实协议编号；mini 不做 `<ref/>` 解析与标签展开；依据 `mini_weknora/retrieval.py#L129-L148`。

## 第 11 章 RAG 问答模式：标准检索问答与多轮

### 一、本章目标与前置

本章目标是讲清 WeKnora 标准 RAG 问答模式的会话状态、消息落库与多轮上下文拼装，回答六个工程问题：会话对象携带哪些归属与分叉字段，消息结构上哪些字段进 LLM 上下文、哪些只作展示，多轮开关如何判定、历史加载条数留多少余量，追问如何结合历史消解代词与省略，历史片段再注入新召回时受哪些阈值约束，上下文压缩有哪两种策略。读完后应能逐字段说出真实侧 `Session`、`History`、`Message` 的结构分工，并能对照 mini 的 `RagSession`、`RagService`、`rewrite_followup` 理解两侧在历史持久化、压缩策略与改写模型上的已实测差异。

前置知识是第 8–10 章：单轮问答已经走完查询理解、检索、拼装、生成与引用落库；本章把视角放到跨轮次状态。标准 RAG 模式与第 12 章 Agent 模式的区别在于编排：RAG 是管线插件顺序执行，证据在生成前一次性检索完成；Agent 是 ReAct 循环按需调工具。本章先建立会话与消息的领域模型，再看历史如何进入下一轮上下文。

标准 RAG 模式的会话生命周期是：创建会话绑定用户与知识库范围，每轮 user 消息落库，检索生成后 assistant 消息带引用落库，历史供后续轮次复用。本章涉及的会话、消息、历史对象是 RAG 与 Agent 两种模式共用的领域底座，只是后续编排不同：RAG 走线性管线，Agent 走循环工具调用；理解对象字段分工，才能看清两种模式在历史复用与展示落库上的共同口径。

从真实侧的执行位置看，会话归属由 `TenantID`、`UserID` 界定，`Kind` 区分普通会话与 assistant 会话，`ParentSessionID` 支持会话分叉（不建外键，父会话删除后分支不级联）。历史结构只保留 Query、Answer、CreateAt、KnowledgeReferences 四字段；消息结构在历史四字段之外，还带角色、内容、引用、AgentSteps、@提及、图片、附件、是否兜底等字段，其中 AgentSteps 只存作用户历史展示，不进 LLM 上下文以避免冗余。

从失败路径看，多轮状态有三个保护点：一是多轮显式关闭，`MaxRounds ≤ 0` 时跳过历史加载，且不回落到全局默认，避免关闭标记被静默覆盖；二是历史加载失败只记 warn 并继续本轮，不让历史故障中断问答；三是历史片段再注入要过词项重叠阈值，历史结果分数打折扣排在新召回之下，且条数有上限。上下文压缩策略分 `sliding_window`（保留最近 N 条）与 `smart`（LLM 摘要旧消息），`ContextConfig` 承载 MaxTokens、RecentMessageCount、SummarizeThreshold 等参数。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| Session（会话） | 一次问答实例，携带 ID、标题、租户、归属用户、类型 Kind、分叉父会话 ID、置顶状态等 | internal/types/session.go |
| Session.Kind（会话类型） | 空值为普通会话，`SessionKindAssistant` 为 assistant 会话；创建时设定，不再更新 | internal/types/session.go |
| ParentSessionID（分叉父会话） | 会话分叉来源；不建外键，父会话删除后分支不级联删除 | internal/types/session.go |
| History（历史轮次） | 送入上下文的历史：Query、Answer、CreateAt、KnowledgeReferences 四字段 | internal/types/message.go |
| Message（消息） | 会话消息行：Role、Content、KnowledgeReferences、AgentSteps、提及项、图片、附件、是否兜底等 | internal/types/message.go |
| RagSession / RagService（mini 会话与服务） | mini 会话视图与标准 RAG 编排服务，对外提供 create_session、add_message、rewrite_followup、ask | mini_weknora/dialog.py |
| rewrite_followup（追问改写） | 结合历史对追问做代词消解与省略补全，复用查询理解的代词规则 | mini_weknora/dialog.py |
| ContextCompression（上下文压缩） | `sliding_window` 保留最近 N 条，`smart` 用 LLM 摘要旧消息 | internal/types/session.go |
| HistoryLoaded（历史已加载标记） | 历史挂到 `chatManage.History` 后置 true，查询理解阶段据此复用历史 | internal/application/service/chat_pipeline/load_history.go |

### 三、真实源码逐段讲解

会话主结构一次性承载归属、类型、分叉与展示状态。`TenantID` 做租户隔离，`UserID` 记录归属主体（普通用户、API 外部主体或嵌入访客主体），`Kind` 区分普通会话与 assistant 会话并在创建后不再变更，`IsPinned` 控制会话列表置顶。

**`internal/types/session.go · 第 89–115 行`（真实源码）**

```go
type Session struct {
	// ID
	ID string `json:"id"          gorm:"type:varchar(36);primaryKey" extensions:"x-agent=session_id,x-agent-response"`
	// Title
	Title string `json:"title" extensions:"x-agent,x-agent-response"`
	// Description
	Description string `json:"description"`
	// Workspace ID
	TenantID uint64 `json:"tenant_id"   gorm:"index"`
	// Kind is empty for ordinary chats and SessionKindAssistant for assistant
	// conversations; it is set at creation and never updated.
	Kind string `json:"kind" gorm:"column:kind;type:varchar(32);not null;default:''"`
	// UserID is the owner scope for this session. WeKnora user UUIDs, API
	// external-user principals, and embed visitor principals all use this column.
	UserID string `json:"user_id,omitempty" gorm:"type:varchar(512);index"`
	// OwnerAuthSource records, server-side, how UserID was authenticated when
	// the session was created or its owner first bound (AuthSource*).
	// Per-user sandbox allocation reads it; client input never sets it
	// (CreateSession overwrites). Empty on rows created before the column
	// existed, which means "unknown".
	OwnerAuthSource string `json:"owner_auth_source,omitempty" gorm:"type:varchar(32);not null;default:''"`
	// IsPinned indicates whether the session is pinned in the list.
	IsPinned bool `json:"is_pinned" gorm:"default:false" extensions:"x-agent,x-agent-response"`
	// PinnedAt records when the session was pinned; nil when not pinned.
	PinnedAt *time.Time `json:"pinned_at,omitempty"`

	// LastRequestState records the input-bar state used the last time this
```

`ParentSessionID` 命名分叉来源会话：为空表示原生会话，非空表示由某会话分叉而来；字段只建普通索引不建外键，因此删除父会话不会级联删除分支。归属来源 `OwnerAuthSource` 记录会话创建时的认证方式，服务端覆盖，客户端输入不能设置；沙箱分配读取该字段按会话绑定。

消息结构区分"进上下文"与"只展示"两类字段。`Content` 为消息文本，`Role` 取 user、assistant、system，`KnowledgeReferences` 持久化本轮引用；`AgentSteps` 存 Agent 生成的详细推理与工具调用，注释明确写着只用于用户历史展示，不纳入 LLM 上下文以避免冗余。

**`internal/types/message.go · 第 473–500 行`（真实源码）**

```go
type Message struct {
	// Unique identifier for the message
	ID string `json:"id"                    gorm:"type:varchar(36);primaryKey" extensions:"x-agent=message_id,x-agent-response"`
	// ID of the session this message belongs to
	SessionID string `json:"session_id"`
	// Request identifier for tracking API requests
	RequestID string `json:"request_id" extensions:"x-agent,x-agent-response"`
	// Message text content
	Content string `json:"content" extensions:"x-agent,x-agent-response,x-agent-max-runes=1500"`
	// Message role: "user", "assistant", "system"
	Role string `json:"role" extensions:"x-agent,x-agent-response"`
	// References to knowledge chunks used in the response
	KnowledgeReferences References `json:"knowledge_references"  gorm:"type:json;column:knowledge_references"`
	// Agent execution steps (only for assistant messages generated by agent)
	// This contains the detailed reasoning process and tool calls made by the agent
	// Stored for user history display, but NOT included in LLM context to avoid redundancy
	AgentSteps AgentSteps `json:"agent_steps,omitempty" gorm:"type:jsonb;column:agent_steps"`
	// Mentioned knowledge bases and files (for user messages)
	// Stores the @mentioned items when user sends a message
	MentionedItems MentionedItems `json:"mentioned_items,omitempty" gorm:"type:jsonb;column:mentioned_items"`
	// Attached images with OCR/Caption text (for user messages)
	Images MessageImages `json:"images,omitempty" gorm:"type:jsonb;column:images"`
	// Attached files (documents, audio, etc., for user messages)
	Attachments MessageAttachments `json:"attachments,omitempty" gorm:"type:jsonb;column:attachments"`
	// Skill-generated files produced during this assistant turn (assistant messages only).
	// Populated by ArtifactCollector after the sandbox finishes, referenced by the
	// artifact download endpoint. Empty for user messages and turns without skills.
	//
```

`MentionedItems` 记录用户消息 @提及的知识库与文件，`Images`、`Attachments` 挂图片与附件；这些字段在历史回放时重建展示，不全部进入下一轮 prompt。`References` 类型就是 `SearchResult` 列表，消息上持久化的知识引用可在历史回放时重建引用展示。

History 结构只带 Query、Answer、CreateAt、KnowledgeReferences 四个字段，是送入上下文的最小历史单元；相比 Message 它不含角色、附件、推理步骤等展示字段，刻意压缩到上下文必需的范围。Message 其余字段中，`RequestID` 跟踪 API 请求链路，`IsFallback` 标记本轮是否走兜底，`AgentSteps` 只在 assistant 侧生成；这些字段与 History 的取舍共同决定了下一轮 prompt 里能看到什么、看不到什么。

`SummaryConfig` 是每会话生成参数：MaxTokens、Temperature、TopK、TopP、惩罚项、Prompt、ContextTemplate、Thinking、ReasoningEffort 等，控制模型采样与模板渲染；上下文压缩策略枚举为 sliding_window 与 smart，`ContextConfig` 含 MaxTokens、RecentMessageCount、SummarizeThreshold，决定旧消息是截断保留最近 N 条，还是交给 LLM 摘要成压缩文本。压缩策略与生成参数分开管理，避免采样旋钮和历史长度旋钮互相污染。

历史加载插件先判多轮开关：`MaxRounds ≤ 0` 表示显式关闭多轮（如自定义 Agent 配 `MultiTurnEnabled=false`），跳过历史加载且不回落全局 `Conversation.MaxRounds` 默认值，否则关闭标记会被静默覆盖。

**`internal/application/service/chat_pipeline/load_history.go · 第 32–45 行`（真实源码）**

```go
func (p *PluginLoadHistory) OnEvent(ctx context.Context,
	eventType types.EventType, chatManage *types.ChatManage, next func() *PluginError,
) *PluginError {
	// chatManage.MaxRounds == 0 means multi-turn is explicitly disabled
	// (e.g. by a custom agent with MultiTurnEnabled=false). Skip loading so
	// history doesn't leak into the LLM context. We do NOT fall back to the
	// global Conversation.MaxRounds default here, otherwise the disable flag
	// would be silently overridden.
	if chatManage.MaxRounds <= 0 {
		pipelineInfo(ctx, "LoadHistory", "skipped", map[string]interface{}{
			"session_id": chatManage.SessionID,
			"reason":     "multi_turn_disabled",
		})
		return next()
```

历史加载条数取 `maxRounds*2+10` 作为请求消息数余量；加载失败记 warn 后继续，历史挂到 `chatManage.History` 并置 `HistoryLoaded=true`，查询理解阶段优先复用已加载历史。

历史片段再注入新召回时由 `filterHistoryResults` 控制：词项重叠系数低于 `minSimilarity` 0.3 的历史块不注入；通过阈值的历史结果分数打 `historyScoreDiscount` 0.6 折，排在同相关性的新召回之下；最多注入 `maxHistoryResults` 3 条，避免陈旧引用挤占上下文。

上下文压缩策略枚举为 `sliding_window` 与 `smart`；`SummaryConfig` 是每会话生成参数，含 MaxTokens、Temperature、TopK、TopP、惩罚项、Prompt、ContextTemplate、Thinking、ReasoningEffort 等。压缩策略决定历史消息在进入 prompt 前是截断保留还是摘要改写，阈值参数与生成参数分开管理。

mini 侧把会话与服务压成 `RagSession` 与 `RagService`。`RagSession` 包装实体 `Session` 与消息列表，`id` 代理到会话 ID；`RagService` 持有仓储、索引、嵌入器、检索配置与模型。

**`mini_weknora/dialog.py · 第 29–33 行`（mini 内核）**

```python
class RagSession:
    """会话视图（与实体 Session 对齐，附历史消息）。"""

    session: Session
    messages: List[Message]
```

`create_session` 在仓储中创建会话后包成 `RagSession`，消息列表先为空；`add_message` 先按租户与会话 ID 校验会话存在，再构造带角色、内容、引用与兜底标记的 `Message` 落仓储，消息序号由当前会话已有消息数加一确定性生成。这一闭环对应真实侧会话与消息两张表的归属校验与有序落库，区别是 mini 仓储为内存 dict，不做 SQL 持久化、位置序号与级联删除。

`rewrite_followup` 复用 `understand_query` 的代词消解：追问命中固定代词表且历史非空时，取最近一条 user 消息内容与追问拼接，否则保留追问原文。

**`mini_weknora/dialog.py · 第 79–91 行`（mini 内核）**

```python
    def rewrite_followup(self, query: str, history: List[Dict[str, str]]) -> str:
        """结合历史改写追问（复用 ``understand_query`` 的代词消解）。"""
        return understand_query(query, history).rewritten

    # -- 主链路 -------------------------------------------------------------
    def ask(self, tenant_id: str, session_id: str, question: str) -> Dict[str, Any]:
        session = self.store.get_session(tenant_id, session_id)
        history = [
            {"role": m.role, "content": m.content}
            for m in self.store.list_messages(tenant_id, session.id)
        ]
        plan: QueryPlan = understand_query(question, history)
        self.add_message(session, "user", question, query_plan=plan.__dict__)
```

`RagService.ask` 主链路：取会话历史，查询理解并落 user 消息，按租户与会话绑定 KB 组过滤条件，检索后交统一回答入口，再落 assistant 消息（带引用与兜底标记），返回答案、引用、命中块数、拒答标记与查询计划。历史读取按 `tenant_id` 与会话 ID 列出该会话全部消息（仓储内先校验会话归属租户）；`kb_ids` 过滤条件只进入检索调用，不参与历史消息读取，跨租户与跨知识库范围的证据隔离由检索过滤条件保证；查询计划随 user 消息与返回结果各保留一份，便于回放本轮改写与关键词抽取。

两侧差异要如实标注：mini 历史只保留最近消息进 prompt（实现上用全量，受 `max_prompt_chars` 截断），不做 sliding_window 与 smart 摘要；改写是固定代词表拼接，真实侧由模型结合历史前缀做改写；mini 不持久化到 SQL，会话与消息在内存仓储；`AgentSteps`、@提及、图片附件等展示字段在 mini 实体中省略。

### 四、动手验证

对应 demo：`demos/demo_11_rag_qa.py`，快照：`outputs/expected/demo_11_rag_qa.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_11_rag_qa
```

快照分五段。11.1 第一轮：问题"住宿费标准是多少"，`refused` 为 false，答案拼接五条证据，命中块围绕差旅住宿、餐补与考勤规则。11.2 追问改写：追问"那餐补呢"，`rewritten` 为"那餐补呢"——本轮代词表未命中固定代词，mini 未把上一轮主体补进改写串。11.3 第二轮：带多轮上下文回答，`used_chunks` 为 5，引用 5 条，首条 `chk-0004`、`score` 0.608528；`query_plan` 的 `keywords` 含"那、餐、补、呢、那餐、餐补、补呢"，`raw` 与 `rewritten` 均为"那餐补呢"。

11.4 第三轮：追问"报销时限呢"，`used_chunks` 为 5，引用首条 `chk-0003`（1.554571）、第二条 `chk-0005`（1.338001）。11.5 会话历史：`session` 为 `{"id": "sess-1", "message_count": 6, "title": "多轮咨询"}`；消息列表共 6 条，role 依次为 user、assistant、user、assistant、user、assistant；`turn_summary` 为 `{"assistant_messages": 3, "rounds": 3}`；note 登记 mini 改写仅命中固定代词表才结合历史，历史加载/合并见 `load_history.go#L32-L45`。

可做不改快照的小实验：在追问里加入代词"它"，观察 `rewrite_followup` 是否拼回上一轮 user 消息；检查第三轮 assistant 消息的 `citation_count` 是否与 `used_chunks` 一致。快照中的改写行为是 mini 固定词表口径，真实侧追问改写由模型结合历史前缀完成。

快照 11.5 的 6 条消息对应三轮问答：每轮 user 与 assistant 各一条，assistant 消息 `citation_count` 为 5，与该轮 `used_chunks` 一致；user 消息 `citation_count` 为 0。会话标题"多轮咨询"在创建时传入，`sess-1` 为确定性序号；`turn_summary` 统计 rounds 为 3、assistant_messages 为 3，与消息列表 role 序列一致。多轮上下文在 mini 中由 `ask` 每轮从仓储重读历史后交查询理解使用，历史消息本身不进入检索证据，只参与追问改写；这与真实侧历史加载插件先把历史挂到 `chatManage.History`、再由查询理解阶段复用的分工一致。

### 五、自测题与答案

1. `Session` 的 `Kind` 与 `ParentSessionID` 分别承担什么语义？父会话删除后分支会级联删除吗？
答：`Kind` 区分普通会话与 assistant 会话，创建时设定不再更新；`ParentSessionID` 记录分叉来源会话；不建外键，父会话删除后分支不级联；依据 `internal/types/session.go#L89-L115`。

2. `Message.AgentSteps` 为什么不进 LLM 上下文？它在消息结构中的定位是什么？
答：AgentSteps 存详细推理与工具调用，只用于用户历史展示，纳入上下文会造成冗余；展示字段与进上下文字段在消息结构上分开管理；依据 `internal/types/message.go#L473-L500`。

3. `MaxRounds ≤ 0` 时历史加载插件如何处理？为什么不回落全局默认值？
答：跳过历史加载并记 `multi_turn_disabled`；不回落全局会话默认，否则显式关闭多轮的标记会被静默覆盖；依据 `internal/application/service/chat_pipeline/load_history.go#L32-L45`。

4. 历史片段再注入新召回时的三个保护常量取值是多少？
答：词项重叠 `minSimilarity` 0.3，历史分数折扣 `historyScoreDiscount` 0.6，注入条数上限 `maxHistoryResults` 3；依据 `internal/application/service/chat_pipeline/merge_history.go#L22-L40`。

5. mini `RagService.ask` 的主链路顺序是什么？与真实侧在历史压缩与改写模型上的差异是什么？
答：取会话历史 → 查询理解并落 user 消息 → 组租户/KB 过滤条件 → 检索 → 统一回答入口 → 落 assistant 消息并返回；mini 不做 sliding_window/smart 压缩，改写为固定代词表拼接，真实侧由模型结合历史前缀改写；依据 `mini_weknora/dialog.py#L84-L112`。

## 第 12 章 ReAct Agent 模式：计划、查库、搜网页、调 MCP、进沙箱

### 一、本章目标与前置

读完本章你应当能够：说清 WeKnora 真实侧 Agent 问答入口 `session_agent_qa.go` 如何校验 CustomAgent、解析检索租户并组装 `AgentConfig`；讲清 ReAct 循环在 Thought、Action、Observation 三段之间的推进方式，以及步数上限、空响应重试、重复内容、重复工具调用等多道防卡死保护各自在什么轮次触发；区分三个容易混用的步数口径——常量 `DefaultAgentMaxIterations=20`、落库默认 `MaxIterations=10`、`UnlimitedMaxIterations=-1`，并明确 0 表示「未设置」而不是无限；对照 mini 侧 `ScriptedBrain` 与 `ReActAgent`，理解脚本脑如何演示多步循环、工具失败观察、无新证据收口与五态结果。

前置知识：第 8–11 章已经讲过 RAG 管线的查询理解、并行检索、重排、引用与多轮上下文；本章不再重复检索底座，只讲检索底座被「按需调用」的那一侧——Agent 把检索、网页、MCP、沙箱都封装成可组合工具，由决策循环逐轮选择。真实侧 Agent 代码位于 `internal/agent/`（引擎、工具、提示词、防卡死轮次保护），编排入口在 `internal/application/service/session_agent_qa.go`；mini 侧对应 `mini_weknora/agent.py`，决策由脚本而非 LLM 完成，保证离线闭环可复现、快照可逐字比对。

本章刻意不展开 MCP 工具暴露、沙箱后端隔离、技能安装与长期记忆的细节，那些属于第三篇第 16–19 章。本章聚焦编排层：决策循环的状态机、工具调用契约、终止条件与失败观察路径。需要先建立一个认知：RAG 问答是「管线先把证据备好，模型一次生成」；Agent 模式是「模型每轮自己决定下一步调用哪个工具，观察回填后再决定收口还是继续」。检索底座两者共享，差异只在编排方式，这一点会在第 15 章收口。

放到成本工程场景里看，Agent 模式对应这样的问题形态：「查一下差旅报销标准，再联网核对一下城市分级口径，和制度里的条款对得上吗」。这类问题无法由固定管线一次完成，需要先查库、再搜网页、再比较，必要时调 MCP 取外部系统数据或进沙箱跑校验脚本。编排层必须保证：循环有步数预算、重复调用不会无限空转、工具失败要进入观察而不是直接崩掉、需要人审的动作先挂起。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| ReAct 循环 | Thought/Action/Observation 交替推进的编排模式：每轮先给出思考，再决定动作，观察回填后继续，直到收口或触达终止条件 | `internal/agent/act.go` |
| 步数上限 | ReAct 循环的最大迭代轮次；常量默认 20，落库 fallback 10，负值表示无限，0 表示未设置 | `internal/agent/const.go`；`internal/types/custom_agent.go` |
| UnlimitedMaxIterations | 存储态取值 -1，循环不设步数上限，仍受自然结束、取消、空响应重试、重复内容卡死等保护约束 | `internal/types/agent.go` |
| 工具注册表 | 工具名到声明与 handler 的登记结构，参数 schema 校验通过后才调用 handler | `mini_weknora/agent.py` |
| ScriptedBrain | mini 侧确定性决策器，按关键词映射或脚本化 plan 序列产出 Thought/Action，不接真实 LLM | `mini_weknora/agent.py` |
| no_new_evidence | 连续两轮工具观察完全相同即判定无新证据并提前收口；真实侧由 toolLoopGuard 按调用与输出摘要哈希比对 | `internal/agent/tool_loop.go`；`mini_weknora/agent.py` |
| pending_approval | 需要审批的工具先挂起等待人审，未批准则拒绝；mini 由 ApprovalGate 承载挂起状态 | `internal/types/ask_user.go`；`mini_weknora/agent.py` |
| web_search 工具 | 联网检索后端封装，内部预算 3 个页面、每页 5000 字、抓取预算 15 秒，结果数默认 5 | `internal/agent/tools/web_search.go` |

### 三、真实源码逐段讲解

先看真实侧 Agent 问答入口。`session_agent_qa.go` 的 AgentQA 要求 `req.CustomAgent` 非空，缺配置直接报错；随后通过共享辅助函数解析检索租户，再从上下文中取租户信息——当 Agent 属于另一个租户（共享 Agent）时，用 Agent 所属租户界定知识库与模型范围；租户信息取不到时退化为带 ID 的默认租户，继续走默认路径。这个入口只负责装配，真正的循环在 Agent 引擎内部。

**`internal/application/service/session_agent_qa.go · 第 74–100 行`（真实源码）**

```go
		logger.Warnf(ctx, "Custom agent not provided for session: %s", sessionID)
		return errors.New("custom agent configuration is required for agent QA")
	}

	// Resolve retrieval tenant using shared helper
	agentTenantID := s.resolveRetrievalTenantID(ctx, req)
	logger.Infof(ctx, "Start agent-based question answering, session ID: %s, agent tenant ID: %d, query: %s, session: %s",
		sessionID, agentTenantID, req.Query, string(sessionJSON))

	var tenantInfo *types.Tenant
	if v := ctx.Value(types.TenantInfoContextKey); v != nil {
		tenantInfo, _ = v.(*types.Tenant)
	}
	// When agent belongs to another tenant (shared agent), use agent's tenant for KB/model scope; load tenantInfo if needed
	if tenantInfo == nil || tenantInfo.ID != agentTenantID {
		if s.tenantService != nil {
			if agentTenant, err := s.tenantService.GetTenantByID(ctx, agentTenantID); err == nil && agentTenant != nil {
				tenantInfo = agentTenant
				logger.Infof(ctx, "Using agent tenant info for retrieval scope, tenant ID: %d", agentTenantID)
			}
		}
	}
	if tenantInfo == nil {
		logger.Warnf(ctx, "Tenant info not available for agent tenant %d, proceeding with defaults", agentTenantID)
		tenantInfo = &types.Tenant{ID: agentTenantID}
	}

```

步数口径是本章最容易写错的地方，必须分三处读。第一处是 `internal/agent/const.go` 的全局默认：`DefaultAgentTemperature = 0.7`、`DefaultAgentMaxIterations = 20`，并配套 LLM 卡顿超时 120 秒、单工具执行超时 60 秒、`shell_exec` 工具 10 分钟加 5 秒余量、网页抓取 slack 5 秒。第二处是 `internal/types/custom_agent.go` 的 `EnsureDefaults`：落库时若 `MaxIterations == 0` 填 10，若 `< 0` 归一成 `UnlimitedMaxIterations`；同时回填 WebSearchMaxResults=5、HistoryTurns=5、EmbeddingTopK=10、KeywordThreshold=0.3、VectorThreshold=0.5、RerankTopK=5、FallbackStrategy 空值落 "model"。第三处是 `internal/types/agent.go` 的 `UnlimitedMaxIterations = -1`，注释明确：0 仍然是「未设置，应用默认值」，不要把 0 当成无限。

**`internal/agent/const.go · 第 25–27 行`（真实源码）**

```go
	DefaultAgentTemperature = 0.7
	// DefaultAgentMaxIterations is the default maximum number of iterations for the agent
	DefaultAgentMaxIterations = 20
```

防卡死保护按轮次分层。`internal/agent/const.go` 里：瞬时 LLM 错误重试 2 次；空响应重试 2 次；连续相同内容 2 轮终止；连续截断 3 轮终止；重复工具调用第 3 轮提示模型、第 6 轮停止；循环模式第 4 轮提示、第 8 轮停止；轮询未决第 12 轮提示、24 轮停止。终止兜底文案分三种：输出预算打满无文本走 truncatedAnswerFallback；防卡死停止且无文本走 stalledAnswerFallback；重复工具无进展走 repeatedToolRoundsStoppedAnswer。这些保护的共同点是：成功不等于进展，检索一直匹配不到东西每一步都成功，但没有新证据，循环必须被另一套规则截停。

Agent 系统提示词由分节拼装而成：base 段在纯 Agent 与 RAG 两套模板之间择一，随后依次拼接 steering 引导、runtime_contract 运行契约、sources 证据指引、tools 工具说明、output 输出契约、skills 技能说明、memory 记忆说明与 protocol 协议段。这种分节拼装让开关项（是否开记忆、是否挂技能、是否开放工具）只替换对应小节，而不是维护整套长提示词。运行元数据随 Langfuse span 上报：max_iterations、parallel_tool_calls、web_search、multi_turn、knowledge_base_ids、allowed_tools 记录在 agent.execute span 上，便于离线复盘一轮 Agent 用了哪些工具、多少轮。网页检索后端走注册表：按 provider 类型注册 SearchFactory 与 FetchFactory，由 provider 类型加参数构造检索器与抓取器，支撑 baidu、bing、bocha、brave、deepseek、exa、google、metaso、searxng、serply、tavily、zhipu 等多后端切换，编排层不感知具体后端协议。

工具组合上可以分三组看：检索知识库、网页搜索、读取文档、查知识图谱、查记忆、查表与数据 schema 是知识侧工具；read_file、list/write/edit_sandbox_file、shell_exec、shell_exec_async、work_wait、work_cancel 是沙箱侧工具；wiki 一族工具面向 Wiki 页面读写。MCP 暴露的外部工具在注册时与内置工具走同一套工具契约，决策循环不区分内置与外部来源。本章只演示编排如何选择工具、观察结果与终止收口，MCP 协议边界、沙箱后端隔离、技能与长期记忆审批留到第三篇展开。

工具名在 v0.9.3 已经折叠过一轮。当前生效名是 `search_knowledge`、`read_document`、`list_documents`、`query_knowledge_graph`、`search_conversations`、`search_memory`、`query_table`、`data_schema`、`web_search`、`web_fetch` 等；旧名 `knowledge_search`、`grep_chunks` 折叠进 `search_knowledge`，`list_knowledge_chunks`、`get_document_info`、`wiki_read_source_doc` 折叠进 `read_document`。旧 allowlist 配置不做数据迁移，注册时由 `NormalizeAllowedTools` 经 `legacyToolSuccessors` 映射到新工具，老配置和老 API 调用方继续可用。

**`internal/agent/tools/definitions.go · 第 28–37 行`（真实源码）**

```go
	ToolSearchKnowledge     = "search_knowledge"
	ToolReadDocument        = "read_document"
	ToolListDocuments       = "list_documents"
	ToolQueryKnowledgeGraph = "query_knowledge_graph"
	ToolSearchConversations = "search_conversations"
	ToolSearchMemory        = "search_memory"
	ToolQueryTable          = "query_table"
	ToolDataSchema          = "data_schema"
	ToolWebSearch           = "web_search"
	ToolWebFetch            = "web_fetch"
```

无新证据判定在 `internal/agent/tool_loop.go`。`toolLoopGuard.unchanged` 从最近一轮往前找，只有当工具调用名相同、且输出摘要结果相同才判为「无新证据」；失败与首次成功都算新证据，图片与输出文件分别纳入摘要哈希。这对应 v0.9.3 引入的停止规则：重复无新证据的工具调用循环应当停止，让 Agent 基于已有结果作答，而不是把同一个查询反复打给检索后端。网页搜索工具内部预算为最多读 3 个页面、每页 5000 字、抓取 15 秒；结果条数由 maxResults 控制，默认 5。

再看 mini 侧编排。`ReActAgent` 持有工具注册表、决策脑、步数上限、无新证据开关与人审闸门；`run` 方法每轮调用 `brain.decide`，决策带 `final` 则收口，否则取 `ToolCall` 进入注册表调用。工具若需要审批，先经闸门请求，状态不是 approved 就挂起为 `pending_approval`；调用异常被捕获后格式化成 `tool failed: ...` 进观察，循环继续，不向上抛断。开启 `stop_on_no_new_evidence` 时，新一轮观察与上一轮完全相同即置 `no_new_evidence` 并把观察作为答案收口；循环走完 `max_steps` 仍未收口，置 `max_steps`。

**`mini_weknora/agent.py · 第 264–304 行`（mini 内核）**

```python
    def run(self, question: str) -> AgentRun:
        run = AgentRun()
        observations: List[str] = []
        prev_observation: Optional[str] = None
        for _ in range(self.max_steps):
            decision = self.brain.decide(question, observations)
            if "final" in decision:
                run.answer = str(decision["final"])
                run.steps.append(AgentStep(thought=decision["thought"]))
                break
            call: ToolCall = decision["action"]
            step = AgentStep(thought=decision["thought"], action=call.action, args=call.args)
            try:
                tool = self.registry.get(call.action)
                approval_id: Optional[str] = None
                if tool.requires_approval:
                    approval_id = self.gate.request(call.action, call.args)
                    if self.gate.state(approval_id) != "approved":
                        run.pending_tool = call.action
                        run.status = "pending_approval"
                        step.observation = f"pending approval {approval_id}"
                        run.steps.append(step)
                        return run
                observation = str(self.registry.call(call.action, call.args))
            except Exception as exc:  # noqa: BLE001 - 失败进观察，继续循环
                observation = f"tool failed: {exc}"
            step.observation = observation
            observations.append(observation)
            run.steps.append(step)
            if call.action not in run.used_tools:
                run.used_tools.append(call.action)

            # 无新证据：连续两轮观察相同，提前收口。
            if self.stop_on_no_new_evidence and observation == prev_observation:
                run.status = "no_new_evidence"
                run.answer = observation
                break
            prev_observation = observation
        else:
            run.status = "max_steps"
        return run
```

`ScriptedBrain` 是教学镜像，不产生真实推理。不传 plan、repeat_last、reject_tool 时按关键词映射工具，拿到观察即收口；`plan` 是 action 名序列，逐轮消费；`repeat_last` 在计划耗尽后把最后一个动作再重复 N 次，专门演示无新证据收口；`reject_tool` 首轮先打一个未注册或被拒工具，演示失败观察分支。需要强调：真实侧决策由 LLM 产出 Thought 与 Action，mini 的脚本脑只演示状态机契约，不能据此推断真实模型的推理质量。

工具注册表与人审闸门是循环两侧的固定契约。`ToolRegistry.call` 先按名取工具，取不到抛 NotFoundError；随后 `_validate` 核对 required 参数是否齐备、string/number 类型是否匹配；handler 为空抛 ValidationError，最后才调用 handler。mini 校验只覆盖 required 存在与基础类型，真实侧工具参数 schema 校验覆盖更完整的枚举、范围与嵌套结构。审批闸门 `ApprovalGate` 把需要审批的工具先挂起为 approval 记录，状态默认 pending；approve 后放行，reject 或超时未批则拒绝。mini 中闸门未批准即把运行置为 `pending_approval` 返回，pending_tool 记录被挂起的工具名；真实侧对应 ask_user 挂起与 agent grant 签名授权，工具审批默认 fail-close，超时按策略放行或拒绝。

### 四、动手验证

运行命令：`.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_12_react_agent`，快照文件 `outputs/expected/demo_12_react_agent.txt`，共六段确定性场景。

第一段 12.1 默认脑：一轮 `kb_search` 后收口，answer 为「## 出差申请与审批权限；## 采购方式与报价评审」，status 为 `completed`，used_tools 为 `["kb_search"]`。这对应真实侧首轮检索后证据足够、模型直接收口的路径。

第二段 12.2 脚本化 plan：`ScriptedBrain(plan=["kb_search", "web_search"])` 两步后收口，answer 为「[web] 联网检索「审批权限和联网标准」的占位结果（mini 不接真实搜索）」，首步观察是「## 出差申请与审批权限；## 账号与权限」，used_tools 为 `["kb_search", "web_search"]`，status 为 `completed`。这演示多步编排：知识库证据不足时再追加联网检索。

第三段 12.3 步数上限：`max_steps=1`，未收口即触顶，answer 为空串，status 为 `max_steps`，单步观察是「## 报销材料与流程；## 出差申请与审批权限」。这对应真实侧轮次预算耗尽、把已有观察带回兜底文案的路径。

第四段 12.4 无新证据：`repeat_last=2` 重复末动作，两轮观察均为「# 供应商准入与考核办法；## 适用范围」，status 为 `no_new_evidence`，answer 取末轮观察。这对应真实侧 toolLoopGuard 判定重复调用无进展、停止循环的规则。

第五段 12.5 被拒工具：`reject_tool="ghost_tool"`，首轮调用未注册工具，观察为「tool failed: tool ghost_tool not found」，随后继续收口，status 为 `completed`，used_tools 为 `["ghost_tool"]`。这演示工具失败进观察、不中断循环的契约。

第六段 12.6 五态口径：`statuses` 清单为 `["completed", "max_steps", "no_new_evidence", "pending_approval", "failed"]`。其中 `failed` 是预留终止态，当前 mini 链路不主动产出；真实侧对应工具连续失败等终止情形。

小实验（不改快照）：把 12.3 的 `max_steps` 从 1 调到 3，观察脚本脑是否在第二轮拿到观察后收口；再把 `stop_on_no_new_evidence` 关掉，看 12.4 是否会在步数预算内继续重复调用。

### 五、自测题与答案

1. 问：`DefaultAgentMaxIterations`、落库 fallback 与 `UnlimitedMaxIterations` 三个步数取值分别是多少？0 是不是无限？
答：常量 `DefaultAgentMaxIterations=20`（`internal/agent/const.go#L25-L27`）；`EnsureDefaults` 落库时 `MaxIterations == 0` 填 10（`internal/types/custom_agent.go#L616-L618`）；`UnlimitedMaxIterations=-1`。0 表示未设置，不是无限；只有负值才归一为无限。

2. 问：旧工具名 `knowledge_search`、`grep_chunks` 折叠到哪个新工具？旧 allowlist 靠什么机制兼容？
答：折叠到 `search_knowledge`；`list_knowledge_chunks`、`get_document_info`、`wiki_read_source_doc` 折叠到 `read_document`。旧配置不做数据迁移，注册时由 `NormalizeAllowedTools` 经 `legacyToolSuccessors` 映射到新工具（`internal/agent/tools/definitions.go#L240-L260`）。

3. 问：真实侧 `toolLoopGuard` 判定「无新证据」的比较条件是什么？失败和首次成功算不算新证据？
答：从最近一轮往前找，工具调用名相同且输出摘要结果相同才判无新证据；失败与首次成功都算新证据，图片与输出文件分别纳入摘要哈希（`internal/agent/tool_loop.go#L30-L38`）。

4. 问：demo_12 中 `max_steps=1` 场景的 status 与 answer 分别是什么？
答：status 为 `max_steps`，answer 为空串；单步 `kb_search` 观察是「## 报销材料与流程；## 出差申请与审批权限」（快照 `outputs/expected/demo_12_react_agent.txt` 12.3 段）。

5. 问：`AgentRun.status` 五个取值分别是什么？哪一个在当前 mini 链路中是预留态、不主动产出？
答：`completed`、`max_steps`、`no_new_evidence`、`pending_approval`、`failed`；`failed` 是预留终止态，当前 mini 链路不主动产出（`mini_weknora/agent.py#L115-L130`，快照 12.6 段）。

## 第 13 章 Wiki 生成：实体/概念/关系抽取成相互链接的 Markdown

### 一、本章目标与前置

读完本章你应当能够：说清 WeKnora 真实侧 Wiki 六类页面的划分，哪四类由摄取流水线自动产出、哪两类只能由 Agent 经工具生成；讲清 `WikiPage` 主结构上 Slug、PageType、Status、Content、Summary、Aliases、SourceRefs/ChunkRefs、InLinks/OutLinks 等字段各自承担什么职责；解释实体与概念抽取提示词的 JSON 契约、slug 连续性规则与抽取粒度三档；对照 mini 侧 `WikiBuilder`，理解规则化抽取如何把 chunk 标题词与同块共现沉淀成互链页面、目录与图谱节点边。

前置知识：第 5 章分块与知识建模讲了 chunk 结构与 metadata，第 6 章讲了索引存储；本章的输入是已经入库的 chunk，输出是 Wiki 页面与图谱。真实侧 Wiki 类型定义在 `internal/types/wiki_page.go`，抽取提示词族在 `internal/agent/prompts_wiki.go`，摄取编排入口在 `internal/application/service/wiki_ingest.go`；mini 侧对应 `mini_weknora/wiki.py`，抽取是词表与共现规则，不是 NER 模型。

本章刻意不展开页面维护、版本回滚、冲突检测与图谱浏览，那些属于第 14 章。本章聚焦「生成」这一段：从一批制度文档 chunk 出发，抽实体、抽概念、抽关系，写成相互链接的 Markdown 页面，并沉淀目录与图谱。需要先建立的认知是：Wiki 不是把文档原文重新排版一遍，而是把跨文档重复出现的主题抽象成独立页面，页面之间用双向链接组织成可浏览的知识网络。

放到成本工程场景里看，六篇制度文档里反复出现「审批权限」「三单匹配」「OA」「数据分级」这类跨文档概念。Wiki 生成要做的是把这些概念各自成页，把原文档中对应的段落挂到页面下，并在页面之间建立相关条目链接；后续无论是 Agent 问答还是人工查阅，都可以沿链接从一个制度走到关联制度，而不是在六篇全文里翻找。实体页与概念页的区别是：实体对应具体名词（组织、产品、系统、制度名），概念对应规则、流程、类别；mini 镜像不区分两者，统一作为标题词成页，真实侧按提示词契约分别归入 entity 与 concept。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| Wiki 页面类型 | summary/entity/concept/index/synthesis/comparison 六类；前四类由摄取流水线自动产出，后两类只能由 Agent 经 wiki_write_page 生成 | `internal/types/wiki_page.go` |
| WikiPage | 页面主结构：Slug 库内唯一、Title、PageType、Status、Content、Summary、Aliases、来源与链接字段 | `internal/types/wiki_page.go` |
| 实体抽取 | 从文档抽取具名实体（人、组织、产品、地点、技术等），带 slug、别名、描述、细节 | `internal/agent/prompts_wiki.go` |
| 概念抽取 | 从文档抽取主题概念页，与实体同批以 entities/concepts 两数组 JSON 返回 | `internal/agent/prompts_wiki.go` |
| slug 连续性 | 同一实体跨文档复用旧 slug；消失实体不保留；只有真正新出现的实体才生成新 slug | `internal/agent/prompts_wiki.go` |
| 抽取粒度 | focused/standard/exhaustive 三档；focused 合计 3–7 项；未知值 Normalize 回落 standard | `internal/types/wiki_page.go` |
| Map/Reduce 摄取 | 逐文档抽取、摘要、块引用（Map）→ 按 slug 归并写页面（Reduce），并发由配置控制 | `internal/application/service/wiki_ingest.go` |
| ChunkRefs | 记录页面由哪些 chunk 构建；摘要页不带块引用；删除来源文档时按引用回收 | `internal/types/wiki_page.go` |
| WikiBuilder | mini 侧从 chunk 标题词与共现生成互链页面与图谱的规则化镜像 | `mini_weknora/wiki.py` |

### 三、真实源码逐段讲解

先看六类页面类型。`internal/types/wiki_page.go` 里 `summary` 是文档摘要页，`entity` 是实体页，`concept` 是概念页，`index` 是 Wiki 目录页；`synthesis` 综合分析页与 `comparison` 对比页明确标注 NOT auto-created by ingest——跨文档趋势、洞察、横向比较这类页面，只能由 Agent 在对话中通过 `wiki_write_page` 工具生成。`IsValidWikiPageType` 拒绝未知类型，避免类型过滤列表里静默消失。

**`internal/types/wiki_page.go · 第 137–155 行`（真实源码）**

```go
	// WikiPageTypeSummary represents a document summary page
	WikiPageTypeSummary = "summary"
	// WikiPageTypeEntity represents an entity page (person, organization, place, etc.)
	WikiPageTypeEntity = "entity"
	// WikiPageTypeConcept represents a concept/topic page
	WikiPageTypeConcept = "concept"
	// WikiPageTypeIndex represents the wiki index page (index.md)
	WikiPageTypeIndex = "index"
	// WikiPageTypeSynthesis represents a synthesis/analysis page.
	// NOT auto-created by ingest — Agent creates these via wiki_write_page tool
	// when it generates cross-document analysis, trends, or insights during conversations.
	WikiPageTypeSynthesis = "synthesis"
	// WikiPageTypeComparison represents a comparison page.
	// NOT auto-created by ingest — Agent creates these via wiki_write_page tool
	// when the user asks to compare entities, concepts, or approaches.
	WikiPageTypeComparison = "comparison"
)

// WikiPageStatus constants
```

页面状态有 draft、published、archived 三态，新行默认 published。`WikiPage` 主结构上，`Slug` 是知识库内唯一索引（形如 `entity/acme-corp`）；`Title` 是人读标题；`PageType` 即上面六类；`Content` 是完整 Markdown；`Summary` 是目录列表用的一句话摘要；`Aliases` 存别名、缩写、译名；`ParentSlug`、`FolderID`、`CategoryPath`、`WikiPath`、`Depth` 组织目录树层级；`SourceRefs` 挂来源知识 ID，`ChunkRefs` 挂构建页面的具体 chunk UUID。摘要页（document 级）不带 chunk 引用；来源文档被删除时，按 ChunkRefs 与 SourceRefs 回收引用。

抽取提示词 `WikiKnowledgeExtractPrompt` 要求返回 JSON 对象，含 `entities` 与 `concepts` 两个数组。实体字段包括 `name`、`slug`、`aliases`、`description`（15–40 词的目录摘要）、`details`（2–5 句关键事实）；slug 格式为 `entity/<lowercase-hyphenated-name>`。提示词明确：内容块为空、只剩图片引用或无实质信息时必须返回空数组，禁止从其他来源臆造实体。slug 连续性规则要求：前序 slug 列表中仍存在的实体必须复用旧 slug，消失的不保留，新出现的才生成新 slug，保证文档更新时页面地址稳定。

**`internal/agent/prompts_wiki.go · 第 177–195 行`（真实源码）**

```go
<previous_slugs>
{{.PreviousSlugs}}
</previous_slugs>

<instructions>
Return a JSON object with two arrays: "entities" and "concepts".
**IMPORTANT: Write ALL names, descriptions, and details in {{.Language}}**.

If the <content> block above is empty, contains only image references with no extracted text, or otherwise carries no substantive information, return {"entities": [], "concepts": []}. Do NOT invent entities or concepts from any other source.

### Slug Continuity Rules
If previous slugs are provided above, you MUST follow these rules:
- If an entity or concept from the previous extraction still exists in the current document, **reuse its exact slug** from the previous list. Do NOT generate a new slug for the same thing.
- If an entity or concept no longer appears in the document, **do NOT include it** in the output.
- Only generate new slugs for entities/concepts that are genuinely new (not present in the previous list).
- This ensures slug stability across document updates.

### Entities (people, organizations, products, places, technologies, events, etc.)
Each entity should have:
```

抽取粒度三档：`focused` 只保留主对象，合计 3–7 项；`standard` 是默认档，主对象加有实质段落的实体概念；`exhaustive` 最大召回，用于术语表场景；未知值 Normalize 回落 standard。粒度对应的 INCLUDE/EXCLUDE 清单由 `WikiGranularityGuidance` 按档位返回，注入候选 slug 模板。WikiConfig 可调项包括 AutoGenerate、SynthesisModelID（空则用 summary_model_id）、MaxPagesPerIngest（0–1000）、ExtractionGranularity、ContentInstructions、ExtractionInstructions，以及 Map/Reduce 批大小与并发。

摄取链路是 Map/Reduce 两阶段：`EnqueueWikiIngest` 把任务入队，`Handle` 消费 asynq 任务，按任务类型分流到 finalize 或 ingest；Map 阶段逐文档抽取实体、摘要与块引用，Reduce 阶段按 slug 归并写页面，并发由 IngestMapParallel、IngestReduceParallel 控制。

Wiki 生成配套一整族提示词，各管一段：WikiTaxonomyPlanPrompt 规划分类目录，WikiSummaryPrompt 生成文档摘要页，WikiSummarySegmentPrompt 与 WikiSummaryMergePrompt 分段生成再合并长摘要，WikiKnowledgeExtractPrompt 抽实体概念，WikiCandidateSlugPrompt 定夺候选 slug，WikiChunkCitationPrompt 标注块级引用，WikiPageModifySystemPrompt 与 WikiPageModifyUserPrompt 支撑 Agent 修改页面，WikiIndexIntroPrompt 与 WikiIndexIntroUpdatePrompt 维护目录页引言，WikiDeduplicationPrompt 跨页面归并同名实体。摘要页分段生成再合并，是为了避免单篇长文档一次超出生成预算；去重提示词保证同一实体不被拆成两个 slug。页面入库后同步为 ChunkTypeWikiPage 类型的可检索块，使生成的 Wiki 页面本身也能被后续问答与检索命中，而不是只挂在人工浏览路径上。

目录与层级字段上，真实 WikiPage 用 ParentSlug 与 FolderID 组织树，CategoryPath、WikiPath、Depth 是从目录链派生的缓存，SortOrder 控制兄弟页面排序；mini 镜像不建树目录，toc 顺序按实体出现次序生成，页面标题即一级节点。摘要页不带 ChunkRefs，实体概念页挂块引用；页面删除或来源文档回收时，SourceRefs 与 ChunkRefs 用于定位需要清理的引用关系。页面之间的 InLinks 与 OutLinks 在真实侧双向维护，mini 镜像只从关系边一端推导相关条目，反向链接由图谱浏览时两端收集。

抽取契约里还有几处容易被忽略的约束：aliases 只收官方缩写、全称简称变体、译名与公认别名，不收父类、相关产品、通用词或 broader concept；description 必须自包含，不读全文也能看懂这是什么；details 中若文档含图片元素，用 Markdown 图片语法引用，URL 作为不透明 token 原样复现，不改写、不截断、不归一化。内容块为空、只剩图片引用或无实质信息时，必须返回空数组，禁止臆造实体。这些约束都写在提示词里，由生成结果与校验层共同保障。

摄取批次与粒度控制上，WikiConfig 的 MaxPagesPerIngest 限制单批生成页面数，范围 0 到 1000；ExtractionGranularity 三档决定召回宽度，ContentInstructions 与 ExtractionInstructions 是注入提示词的额外要求；批大小与 Map、Reduce 并发分别可调。focused 档用于只需要主对象的摘要场景，standard 是默认中间档，exhaustive 面向术语表这类需要最大召回的场景；未知粒度值 Normalize 回落到 standard，避免配置脏值导致抽取宽度不确定。

**`internal/application/service/wiki_ingest.go · 第 574–585 行`（真实源码）**

```go
func EnqueueWikiIngest(
	ctx context.Context,
	task interfaces.TaskEnqueuer,
	pendingRepo interfaces.TaskPendingOpsRepository,
	tenantID uint64,
	kbID, knowledgeID string,
) (bool, error) {
	pendingOp, err := newWikiIngestPendingOp(ctx, tenantID, kbID, knowledgeID)
	// Persist the pending op. A re-ingest of the same knowledge id while
	// a previous op is still queued simply appends another row; the
	// peekPendingList consumer collapses by dedup_key (== knowledge_id),
	// keeping the LATEST op for each knowledge — matching the legacy
```

mini 侧 `WikiBuilder.build_wiki` 是规则化镜像。先从 store 取出知识库全部 chunk，空知识库抛 NotFoundError；`_entities_from_chunk` 取 heading_path 词项，再用正则补出大写词表词作为实体；同一 chunk 内相邻实体组成 `related_to` 关系。随后为每个实体建页面：正文拼接所属 chunk 内容，相关条目取关系另一端的实体排序去重，写成 `# 标题` 加正文加 `## 相关条目` 的 Markdown；页面版本号置 1，并落一条 initial 版本快照。图谱返回节点（实体与命中 chunk 数）与关系边列表。

**`mini_weknora/wiki.py · 第 46–85 行`（mini 内核）**

```python
    def build_wiki(self, tenant_id: str, kb_id: str) -> Dict[str, Any]:
        chunks = self.store.list_chunks(tenant_id, kb_id)
        if not chunks:
            raise NotFoundError(f"no chunks in kb {kb_id} for wiki generation")
        entity_to_chunks: Dict[str, List[Chunk]] = {}
        relations: List[Dict[str, str]] = []
        for chunk in chunks:
            ents = _entities_from_chunk(chunk)
            for ent in ents:
                entity_to_chunks.setdefault(ent, []).append(chunk)
            for a, b in zip(ents, ents[1:]):
                relations.append({"subject": a, "relation": "related_to", "object": b})

        pages: List[WikiPage] = []
        toc: List[Dict[str, str]] = []
        seq = 0
        for ent, ent_chunks in entity_to_chunks.items():
            seq += 1
            page_id = f"wiki-{seq}"
            body = "\n".join(f"- {c.content}" for c in ent_chunks)
            links = sorted({other for rel in relations for other in (rel["subject"], rel["object"]) if other != ent})
            linked = "\n".join(f"- [[{l}]]" for l in links)
            markdown = f"# {ent}\n\n{body}\n\n## 相关条目\n{linked}"
            page = WikiPage(
                id=page_id,
                tenant_id=tenant_id,
                kb_id=kb_id,
                title=ent,
                markdown=markdown,
                entities=list(entity_to_chunks.keys()),
                relations=relations,
                version=1,
            )
            self.store.add_wiki_page(page)
            self.store.save_wiki_version(page_id, markdown, note="initial")
            pages.append(page)
            toc.append({"id": page_id, "title": ent})

        graph = {"nodes": [{"id": e, "chunks": len(cs)} for e, cs in entity_to_chunks.items()], "edges": relations}
        return {"pages": [self._page_dict(p) for p in pages], "graph": graph, "toc": toc}
```

需要如实标注简化点：mini 的实体来自标题词与词表词，关系是同块共现，不接 NER 模型，也不做真实的 slug 去重与别名归并；真实侧由 LLM 按提示词契约抽取，slug 连续性、别名归并、描述字数约束都由提示词与校验层保障。读 mini 代码时对照的是「页面—实体—关系—链接」的数据形状，不是抽取质量。

本片 demo 语料为六篇制度文档：差旅费报销制度、采购管理办法、信息安全管理制度、考勤与休假管理制度、供应商准入与考核办法、研发项目立项管理办法。生成结果中 21 个页面由 6 个一级制度标题与 15 个二级概念标题组成；图谱节点的 chunks 计数表示该实体命中多少个 chunk，计数高的节点在 overview 图谱里更靠近画布中心；边统一为 `related_to` 关系，方向是 subject 到 object。页面末尾「相关条目」列表把关系另一端的实体排序去重后写成 `[[实体名]]` 互链；toc 目录与页面一一对应，id 从 wiki-1 顺序编号。页面 Markdown 正文拼接的是所属 chunk 的原文内容，mini 不做摘要压缩，因此表格与列表在页面里保持原文形状。

### 四、动手验证

运行命令：`.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_13_wiki_generate`，快照文件 `outputs/expected/demo_13_wiki_generate.txt`，共七段。

13.1 目录与计数：toc 共 21 条页面记录，page_count 为 21；标题从「差旅费报销制度」到「里程碑与验收」，覆盖六篇制度的一级标题与二级概念。

13.2 页面 Markdown：取前四页展示，页面由一级标题、正文段落与表格、以及末尾「## 相关条目」下的 `[[互链]]` 列表组成；例如「差旅费报销制度」页面的相关条目链接到 OA、三单匹配与付款、供应商准入与考核办法等其他页面。

13.3 图谱节点与边：nodes 共 21 个，每个节点带 id 与 chunks 计数；edges 为原始关系边，每条含 subject、relation（`related_to`）、object。

13.4 实体与关系沉淀：首页 entities 为 21 个标题词，relations 与图谱边一致；这些元数据挂在页面上，供后续图谱浏览与页面关联展示使用。

13.5 标题清单：21 个页面标题排序后输出，保证快照确定性；13.6 边去重排序后 edge_count 为 27。

13.7 口径边界快照原文：「mini 实体/关系来自 heading_path 与同块共现，规则化抽取；真实侧由 LLM 抽取，见 prompts_wiki.go#L169-L200」。

小实验（不改快照）：在 fixture 语料里新增一个包含新二级标题的 chunk，观察 WikiBuilder 是否为新标题生成页面；再观察同一实体在多个 chunk 出现时，页面正文是否拼接多段内容。

### 五、自测题与答案

1. 问：Wiki 六类页面中，哪两类不由摄取流水线自动创建？由什么路径生成？
答：`synthesis` 综合页与 `comparison` 对比页；只能由 Agent 在对话中通过 `wiki_write_page` 工具生成（`internal/types/wiki_page.go#L145-L155`）。

2. 问：抽取提示词要求返回什么 JSON 结构？实体 description 的字数约束是什么？
答：返回含 `entities` 与 `concepts` 两个数组的 JSON 对象；实体 description 是 15–40 词的目录摘要，details 是 2–5 句关键事实（`internal/agent/prompts_wiki.go#L177-L195`）。

3. 问：slug 连续性规则有哪三条？
答：前序 slug 列表中仍存在的实体复用旧 slug；已消失实体不再保留；只有真正新出现的实体才生成新 slug（`internal/agent/prompts_wiki.go#L187-L194`）。

4. 问：demo_13 快照中页面数与边数分别是多少？
答：page_count 为 21，13.6 段 edge_count 为 27（`outputs/expected/demo_13_wiki_generate.txt` 13.1、13.6 段）。

5. 问：mini WikiBuilder 的实体与关系来自哪里？与真实侧的抽取差异是什么？
答：实体来自 heading_path 词项与大写词表正则，关系来自同块相邻共现；mini 不接 NER 模型，真实侧由 LLM 按提示词契约抽取并做 slug 连续性与别名归并（`mini_weknora/wiki.py#L30-L37`，快照 13.7 段）。

## 第 14 章 Wiki 维护：更新、冲突、回滚、图谱浏览

### 一、本章目标与前置

读完本章你应当能够：说清 Wiki 版本快照 `WikiPageRevision` 的不可变结构与双层保留上限；区分 pipeline、agent、user、revert 四种编辑来源及其裁剪待遇；理解乐观锁冲突的三道快照核对（ContributionVersion、写入快照、进度快照）；讲清回滚的真实语义——不是恢复旧行，而是把目标版本字段作为一次新写入落库，EditSource 标为 revert；对照 mini 侧 `WikiMaintainer`，掌握来源更新、词表级冲突检测、按版本号回滚与图谱浏览的完整链路。

前置知识：第 13 章讲了 Wiki 页面的生成、类型与抽取契约；本章面向已存在的页面，处理来源文档更新后页面如何跟随、并发修改如何防撞、误改如何回到历史版本、人工与 Agent 编辑在历史里如何被保留。真实侧类型在 `internal/types/wiki_page.go`，写路径服务在 `internal/application/service/wiki_page.go`，文档级重试恢复在 `internal/application/service/wiki_recovery.go`；mini 侧对应 `mini_weknora/wiki.py` 的 `WikiMaintainer`。

本章刻意不展开前端页面抽屉、行级 diff 的渲染实现（前端只做结构引用），也不重复第 13 章的生成链路。本章聚焦维护态：版本怎么存、冲突怎么判、回滚怎么落、图谱怎么浏览。需要先纠正一个常见误解：很多系统的「回滚」是把旧版本行直接覆盖当前行；WeKnora 不是这样，回滚本身也是一次有版本号、有编辑来源、有快照记录的新写入，历史链条不被打断。

放到成本工程场景里看，制度文档会迭代：报销标准调整、采购档位变化、审批权限复核。Wiki 页面必须能跟随来源更新；更新时若新事实与页面既有结论正反冲突，要先暴露冲突而不是静默覆盖；人工修改或 Agent 写坏后，要能回到上一版；维护人员还要能沿图谱查看一个概念关联到哪些其他页面。

维护触发来源有三类：来源文档同步更新带来的页面跟随、Agent 经 wiki 工具写入的分析或对比页、人工在编辑器或 REST API 的修改。三类修改都落同一版本表，编辑来源字段区分其出处；机器写的快照可以被软上限裁剪，人工、Agent 与回滚产生的快照受硬上限保护。冲突检测在页面更新与 Agent 写页两个入口共用：新事实与既有结论正反相悖时先暴露冲突，而不是静默覆盖既有结论。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| WikiPageRevision | 不可变版本快照，含 Version、Title、PageType、Status、Content、Summary、Aliases、EditSource、EditorID、EditedAt | `internal/types/wiki_page.go` |
| EditSource | 编辑来源 pipeline/agent/user/revert；未知或空值 Normalize 回落 pipeline | `internal/types/wiki_page.go` |
| 双层保留 | 机器写快照软上限 50 条/页；user/agent/revert 硬上限 200 条/页 | `internal/types/wiki_page.go` |
| 乐观锁冲突 | UpdatePage 核对 ContributionVersion、写入快照、进度快照，任一不匹配返回 ErrWikiPageConflict | `internal/application/service/wiki_page.go` |
| RevertPageToVersion | 回滚把目标 revision 字段作为一次新写入落库，EditSource=revert，不是恢复旧行 | `internal/application/service/wiki_page.go` |
| pruneRevisions | 按 currentVersion-50（可裁剪来源）与 currentVersion-200（全部来源）两个阈值裁剪历史 | `internal/application/service/wiki_page.go` |
| 图谱模式 | overview 默认返回连接数最高的 Top-N 节点；ego 以中心页为起点 BFS，按 Depth 遍历 | `internal/types/wiki_page.go` |
| WikiMaintainer | mini 侧维护镜像：来源更新、词表级冲突检测、按版本号回滚、图谱浏览 | `mini_weknora/wiki.py` |

### 三、真实源码逐段讲解

先看版本快照结构。`WikiPageRevision` 与当前页面表分开存储：当前版本只存 `wiki_pages`，旧版本在同事务写入 `wiki_page_revisions`。快照字段含 Version、Title、PageType、Status、Content、Summary、Aliases、EditSource、EditorID、EditedAt；PageID 与 Version 有唯一索引，保证同一页面版本号不重复。快照是不可变的，后续修改不回写旧快照内容。

**`internal/types/wiki_page.go · 第 348–370 行`（真实源码）**

```go
	KnowledgeBaseID string      `json:"knowledge_base_id" gorm:"type:varchar(36);index:idx_wiki_page_revisions_kb_slug"`
	PageID          string      `json:"page_id" gorm:"type:varchar(36);uniqueIndex:idx_wiki_page_revisions_page_version"`
	Slug            string      `json:"slug" gorm:"type:varchar(255);index:idx_wiki_page_revisions_kb_slug"`
	Version         int         `json:"version" gorm:"uniqueIndex:idx_wiki_page_revisions_page_version" extensions:"x-agent"`
	Title           string      `json:"title" gorm:"type:varchar(512)" extensions:"x-agent"`
	PageType        string      `json:"page_type" gorm:"type:varchar(32)"`
	Status          string      `json:"status" gorm:"type:varchar(32)"`
	Content         string      `json:"content,omitempty" gorm:"type:text" extensions:"x-agent,x-agent-max-runes=8000"`
	Summary         string      `json:"summary" gorm:"type:text" extensions:"x-agent"`
	Aliases         StringArray `json:"aliases" gorm:"type:json"`
	// Author of THIS version (same semantics as WikiPage.LastEditSource).
	EditSource string `json:"edit_source" gorm:"type:varchar(16);default:''" extensions:"x-agent"`
	EditorID   string `json:"editor_id" gorm:"type:varchar(64);default:''"`
	// When this version was authored (the page's updated_at while current).
	EditedAt  time.Time `json:"edited_at" extensions:"x-agent"`
	CreatedAt time.Time `json:"created_at"`
}

// TableName specifies the database table name
func (WikiPageRevision) TableName() string {
	return "wiki_page_revisions"
}

```

编辑来源枚举四种：`pipeline` 是 Wiki 摄取流水线写的，也是旧行空值的回落默认；`agent` 是 Agent 经 wiki 工具写的；`user` 是人工经编辑器或 REST API 写的；`revert` 是回滚产生的。`NormalizeWikiEditSource` 把未知或空值映射回 pipeline，让历史脏数据和遗漏调用方退化为「机器写的」历史行为。

双层保留是因为两类历史价值不同：热门枢纽页每批摄取都会被流水线重写，机器快照若不设上限会挤掉少量人工与 Agent 编辑——而版本保护功能本来主要保护后者。`WikiMaxRevisionsPerPage = 50` 是可裁剪来源的软上限；`WikiMaxRevisionsHardCap = 200` 是不分来源的绝对硬上限；`WikiPrunableEditSources` 只含空串与 pipeline，user/agent/revert 快照存活到硬上限。

**`internal/types/wiki_page.go · 第 375–388 行`（真实源码）**

```go
const (
	// WikiMaxRevisionsPerPage is how many recent versions are kept for
	// prunable (machine-authored) snapshots.
	WikiMaxRevisionsPerPage = 50
	// WikiMaxRevisionsHardCap is the absolute per-page ceiling, applied
	// regardless of author, so a page edited only by hand still has bounded
	// storage.
	WikiMaxRevisionsHardCap = 200
)

// WikiPrunableEditSources lists the edit sources whose snapshots may be
// dropped by the soft cap. Everything else (user / agent / revert) survives
// until the hard cap. Legacy rows carry an empty source, hence "".
var WikiPrunableEditSources = []string{"", WikiEditSourcePipeline}
```

写路径的乐观锁分三道核对。`UpdatePage` 先核对 `ContributionVersion`：处理器读到页面后、提交写入前若有并发修改又没 bump 版本号，直接返回 `ErrWikiPageConflict`。带写入快照时再核对 `WikiPageWriteSnapshot`；进度提交路径核对 `ProgressSnapshot`。仓储会在短事务内再次核对，覆盖这里检查之后的写入竞态。

写路径还共享一道摄入截断保护：机器整页写入若丢失行身份即拒写；Agent 整页 writer 的身份损失上限为 0；Ingest 路径容忍严格高于 wikiWriteIngestRowIdentityLossLimit 的身份损失；人工删除、回滚与显式 shrink 豁免这条保护。检查放在所有调用方共享的写路径上，避免每类调用各自判断一遍造成口径分裂。所谓行身份，指 Markdown 行在重写前后可对应的锚点；身份丢失意味着重写把原有段落拆散、错配，后续 diff 与回滚会失去定位基准，因此写前先校验身份保持率，而不是写入后再人工发现错位。

回滚语义是本章最关键的机制事实。`RevertPageToVersion` 先取当前页面，若目标版本就是当前版本返回 `ErrWikiRevertToCurrentVersion`；取出目标 revision 后，把它的 Title、Content、Summary、PageType、Status、Aliases 复制到目标结构，再以 `WikiEditSourceRevert` 作为编辑来源走一次普通 `UpdatePage`。也就是说，回滚不是把当前行改回旧字段就结束，旧版本字段被落成一条新版本记录，页面版本号继续递增；历史链条里能看到「v1 初版 → v2 修改 → v3 回滚到 v1 内容」这样的完整轨迹。

回滚前后的差异由版本 diff 呈现：真实侧按字段（标题、正文、摘要、别名、状态、类型）逐段比对，行级 diff 在前端抽屉里按 Markdown 行展示；快照表与当前页表分开存储，回滚不删除 v2 记录，因此从 v3 还能再回到 v2，历史链条不被单向截断。回滚到当前版本被明确拒绝，返回 ErrWikiRevertToCurrentVersion，避免把一次无变化的操作落成新版本。人工编辑、Agent 写页与回滚三类快照都不计入可裁剪来源，即使页面经历多次流水线重写，这些人工与 Agent 痕迹也保留到硬上限。

**`internal/application/service/wiki_page.go · 第 502–517 行`（真实源码）**

```go
	if version == page.Version {
		return nil, ErrWikiRevertToCurrentVersion
	}
	rev, err := s.repo.GetRevision(ctx, kbID, page.ID, version)
	if err != nil {
		return nil, err
	}

	target := *page
	target.Title = rev.Title
	target.Content = rev.Content
	target.Summary = rev.Summary
	target.PageType = rev.PageType
	target.Status = rev.Status
	target.Aliases = append(types.StringArray(nil), rev.Aliases...)

```

历史裁剪 `pruneRevisions` 用两个阈值：`KeepFromVersion = currentVersion - 50` 只裁剪可裁剪来源；`HardKeepFromVersion = currentVersion - 200` 对全部来源生效；两个阈值都 ≤0 时不裁剪。裁剪只作用于历史快照，当前页面内容不受影响；被裁掉的是超出软上限的机器写旧版本，user、agent、revert 快照即使超过 50 条也保留到 200 条硬上限。版本号本身单调递增，裁剪历史行不会回退或复用版本号，回滚定位仍按版本号唯一索引查找。文档级还有 `WikiRecoveryService`，提供 ListDocuments 与 RetryDocuments，对摄取失败或挂起的 Wiki 文档重新入队。

图谱查询两种模式：`overview` 默认返回连接数最高的 Top-N 节点；`ego` 以中心页为起点 BFS，Depth ≥1 向外扩；可按 page_type 过滤；Limit ≤0 为不封顶（内部调用方口径，HTTP 层会夹到安全区间）。`GetGraph` 取全量页面后交给纯函数 `computeGraphSubset` 计算子集；index 页默认不进画布——它是整个 Wiki 的导航目录，不出链，只作孤立节点；邻接关系从 in_links 与 out_links 两端收集。

图谱节点与边的结构有明确字段：WikiGraphNode 带 Slug、Title、PageType、LinkCount、Familiar；边是有向边 Source 到 Target；Meta 记录 Total、Returned、Truncated、Center、Depth、FamiliarCount。Familiar 表示与中心页的熟悉度或邻近度，ego 遍历中按距离更新；Truncated 标记返回结果是否被 Limit 截断。文档级恢复由 WikiRecoveryService 承载：ListDocuments 列出摄取失败或挂起的 Wiki 文档，RetryDocuments 把这些文档重新入队，避免失败任务停留在挂起状态无人接手。前端 Wiki 浏览器、图谱视图、版本抽屉、Markdown 正文与侧栏位于 `frontend/src/views/knowledge/wiki/`，引用工具在 `frontend/src/api/wiki/index.ts`，行级与版本 diff 在 `frontend/src/utils/wikiRevisionDiff.ts` 与 `wikiLineDiff.ts`；本章只做结构引用，不精读前端渲染逻辑。

mini 侧 `WikiMaintainer` 把这套链路压缩成内存实现。`update_from_sources` 把新事实追加到 Markdown 末尾「## 更新」段，先存一条版本快照再递增页面版本；`detect_conflicts` 是词表级比对，页面既有行与新事实命中固定反义词对（禁止/允许、开始/结束）即记为冲突；`rollback` 按版本号找到目标快照，把页面 Markdown 还原为快照内容，并落一条 `rollback to vN` 版本记录；`wiki_graph` 汇总页面与关系边返回节点列表。

**`mini_weknora/wiki.py · 第 105–146 行`（mini 内核）**

```python
    def update_from_sources(self, page_id: str, facts: List[str], note: str = "updated") -> WikiPage:
        page = self.store.wiki_pages.get(page_id)
        if page is None:
            raise NotFoundError(f"wiki page {page_id} not found")
        addition = "\n".join(f"- {fact}" for fact in facts)
        new_markdown = f"{page.markdown}\n\n## 更新\n{addition}"
        self.store.save_wiki_version(page_id, new_markdown, note=note)
        page.markdown = new_markdown
        page.version += 1
        return page

    def detect_conflicts(self, page_md: str, new_facts: List[str]) -> List[str]:
        """检测新事实与页面已陈述内容冲突（词表级：同一主题正反关键词）。"""
        conflicts: List[str] = []
        for fact in new_facts:
            for existing in page_md.splitlines():
                if fact and fact in existing:
                    continue
                if self._opposite(fact, existing):
                    conflicts.append(fact)
        return conflicts

    @staticmethod
    def _opposite(a: str, b: str) -> bool:
        opposites = {"禁止": "允许", "允许": "禁止", "开始": "结束", "结束": "开始"}
        for x, y in opposites.items():
            if x in a and y in b:
                return True
        return False

    def rollback(self, page_id: str, version: int) -> WikiPage:
        versions = self.store.list_wiki_versions(page_id)
        target = next((v for v in versions if v.version == version), None)
        if target is None:
            raise NotFoundError(f"version {version} of page {page_id} not found")
        page = self.store.wiki_pages.get(page_id)
        if page is None:
            raise NotFoundError(f"wiki page {page_id} not found")
        page.markdown = target.markdown
        page.version = version
        self.store.save_wiki_version(page_id, target.markdown, note=f"rollback to v{version}")
        return page
```

简化点如实标注：mini 冲突检测只识别固定反义词对，不做语义矛盾判断；版本表存内存，不做 50/200 双层裁剪；回滚版本号在 mini 中按快照记录值还原，真实侧回滚产生递增的新版本号。前端 Wiki 浏览器、图谱视图、版本抽屉与行级 diff 在 `frontend/src/views/knowledge/wiki/` 与 `frontend/src/utils/wikiRevisionDiff.ts`，只做结构引用，不在本章精读。

### 四、动手验证

运行命令：`.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_14_wiki_maintain`，快照文件 `outputs/expected/demo_14_wiki_maintain.txt`，共五段。

14.1 来源更新：对「差旅费报销制度」页面追加事实「补充：紧急采购可先放行，5 个工作日内补齐材料」，页面 version 变为 2；version_count 为 2；version_history 排序后为 `[{"note": "initial", "version": 1}, {"note": "source-update", "version": 2}]`。

14.2 冲突检测：页面正文为「## 禁止事项 - 禁止拆分单据规避审批权限。」，新事实「允许拆分单据规避审批权限」命中反义词对，conflicts 返回两条相同记录；对照事实「交通住宿须与出差申请单一致」无冲突，no_conflict 为空列表。

14.3 版本回滚：`rollback(page_id, version=1)` 回到 v1，rolled_back 的 version 为 1，Markdown 为初版正文；按真实侧口径，这次回滚在真实服务中会落一条 EditSource=revert 的新版本记录，mini 快照只展示还原后的页面内容。

14.4 图谱浏览（维护视角）：node_titles 为 21 个页面标题排序清单；edges 汇总页面关系边，按 subject/relation/object 三元组排序输出。14.4 与 13.3 的图谱形状一致：节点对应 Wiki 页面，边对应相关条目；维护视角下图谱用于定位被更新页面影响到的相邻页面，检查互链是否仍指向有效页面。真实侧图谱可按页面类型过滤，ego 模式围绕中心页逐层展开；mini 镜像返回全部页面与全部关系边，不做模式与深度过滤。

14.5 口径边界快照原文：「mini 冲突检测只识别固定反义词对；版本为不可变快照，回滚生成新版本记录，见 wiki_page.go#L375-L388」。

小实验（不改快照）：在 14.1 之后再追加一条事实，观察 version 是否继续递增；再连续回滚两个版本，检查 mini 版本表里 initial、source-update、rollback 三类 note 是否都保留。

### 五、自测题与答案

1. 问：Wiki 历史双层保留的两个上限分别是多少？哪些编辑来源受软上限裁剪？
答：机器写快照软上限 50 条/页（WikiMaxRevisionsPerPage），不分来源硬上限 200 条/页（WikiMaxRevisionsHardCap）；可裁剪来源仅空串与 pipeline，user/agent/revert 存活到硬上限（`internal/types/wiki_page.go#L375-L388`）。

2. 问：回滚为什么不是「恢复旧行」？真实侧落库时 EditSource 标为什么？
答：`RevertPageToVersion` 把目标 revision 的字段复制为目标结构，走一次普通 UpdatePage 新写入；旧版本字段落成新版本记录，页面版本号继续递增，EditSource 标为 revert（`internal/application/service/wiki_page.go#L502-L517`）。

3. 问：UpdatePage 的乐观锁核对哪三道快照？
答：ContributionVersion 版本号、WikiPageWriteSnapshot 写入快照、ProgressSnapshot 进度快照；任一不匹配返回 ErrWikiPageConflict，仓储短事务内再次核对竞态（`internal/application/service/wiki_page.go#L189-L203`）。

4. 问：demo_14 中 14.2 冲突检测的 conflicts 与 no_conflict 分别是什么？
答：conflicts 为两条「允许拆分单据规避审批权限」，no_conflict 为空列表（`outputs/expected/demo_14_wiki_maintain.txt` 14.2 段）。

5. 问：图谱 overview 与 ego 两种模式的区别是什么？index 页为什么默认不进画布？
答：overview 返回连接数最高的 Top-N 节点；ego 以中心页为起点 BFS 按 Depth 遍历。index 页是整个 Wiki 的导航目录，不出链，只作孤立节点，因此默认排除出画布（`internal/types/wiki_page.go#L706-L737`，`internal/application/service/wiki_page.go#L797-L805`）。

## 第 15 章 三模式共用底座：共享检索与推理，差异在编排

### 一、本章目标与前置

读完本章你应当能够：说清 RAG 问答、ReAct Agent、Wiki 生成三种模式在 WeKnora 真实侧共享哪些底座——混合检索接口、重排降级、模型路由、引用协议、检索引擎装配；讲清三者编排层的差异：RAG 是管线插件顺序执行，Agent 是 ReAct 循环按需调工具，Wiki 是后台批量 Map/Reduce；对照 mini 侧 `retrieve`、`format_citations`、`answer_with_evidence` 三个共用函数，理解同一批证据如何驱动三种轨迹；能从调用轨迹表指出哪一步属于共享底座、哪一步属于编排差异。

前置知识：第 8 章查询链路、第 9 章混合检索融合、第 10 章引用与可信回答、第 11 章 RAG 问答、第 12 章 Agent 循环、第 13–14 章 Wiki 生成与维护都已讲完。本章是第二篇收口章，不再展开任一组件内部实现，而是把三模式放在同一视角下对照。真实侧共享接口在 `internal/types/interfaces/knowledgebase.go`，管线召回在 `internal/application/service/chat_pipeline/search.go`，Agent 检索工具在 `internal/agent/tools/search_knowledge.go`；mini 侧对应 `mini_weknora/retrieval.py`、`dialog.py`、`agent.py`、`wiki.py`。

本章刻意不做选型建议，也不评价哪种模式效果更好。需要先建立的认知是：三模式不是三套独立检索系统，而是同一套知识底座被三种不同编排方式消费；底座换引擎、换模型、改引用协议，三种模式同时受益；编排层的差异决定了证据是一次备好、逐轮索取，还是批量沉淀。

放到成本工程场景里看，同一份制度文档可以服务三种问法：直接问「审批权限怎么划分」走 RAG 一次作答；问「查报销标准再联网核对」走 Agent 循环；把六篇制度沉淀成可浏览 Wiki 走批量生成。三种问法背后查的是同一批 chunk、同一套阈值与重排、同一套引用句柄，差别只在证据如何被组织成回答或页面。判断一个新需求落在哪种模式，看三个问题：证据是否需要一次性备好直接作答、是否需要模型多轮自主选择工具、产出是即时回答还是可沉淀的页面。固定问答走 RAG，多步工具组合走 Agent，知识沉淀与浏览走 Wiki；三者也可以组合使用，例如 Agent 检索比较后把分析结论经 wiki 工具写回 Wiki 页面，再由后续问答命中。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| HybridSearch | 共享混合检索接口，RAG 管线与 Agent 工具都经此接口取数 | `internal/types/interfaces/knowledgebase.go` |
| answer_with_evidence | mini 三模式共用回答入口：证据为空拒答，否则带证据生成答案 | `mini_weknora/retrieval.py` |
| SearchParams | 检索入参：KnowledgeIDs/TagIDs/KBIDs、DisableVectorMatch/DisableKeywordsMatch、MatchCount | `internal/types/search.go` |
| 检索模式 | Agent 工具 hybrid/semantic/keyword 三模式，非法 mode 报错；limit 默认 10、封顶 30 | `internal/agent/tools/search_knowledge.go` |
| 重排降级 | 重排不可用时沿用检索原顺序；管线 rerank 与 Agent 工具策略一致 | `internal/agent/tools/search_knowledge.go` |
| 共享引用协议 | 句柄 chunk://N/url://N/doc://N/kb://N，由 modelcontext.Registry 生成提示与编码 | `internal/modelcontext/citations.go` |
| 编排差异 | RAG 管线插件顺序执行；Agent ReAct 循环按需调工具；Wiki 后台批量 Map/Reduce | `internal/application/service/session_knowledge_qa.go`；`internal/application/service/wiki_ingest.go` |
| RagService | mini 标准 RAG 问答编排，承载会话、消息与追问改写 | `mini_weknora/dialog.py` |

### 三、真实源码逐段讲解

先看共享检索接口。`KnowledgeBaseService` 暴露 `HybridSearch(ctx, id, params)`、`HybridSearchWithRerank`、`GetQueryEmbedding`、`ResolveEmbeddingModelKeys`、`ReadChunkImage` 等方法。RAG 管线插件与 Agent 检索工具都面向这个接口取数，不直接触达向量库或关键词存储；换检索引擎、换索引实现，对上游编排透明。

**`internal/types/interfaces/knowledgebase.go · 第 97–104 行`（真实源码）**

```go
	HybridSearch(ctx context.Context, id string, params types.SearchParams) ([]*types.SearchResult, error)

	// HybridSearchWithRerank is HybridSearch plus the optional rerank stage
	// requested by params.Rerank, returning rerank diagnostics beside the
	// results. It serves the hybrid-search API; internal callers rerank on
	// their own and use HybridSearch.
	HybridSearchWithRerank(ctx context.Context, id string, params types.SearchParams) (*types.RetrievalResult, error)

```

管线侧召回在 `chat_pipeline/search.go`：按目标 KB 分组并发调用 `HybridSearch`，参数里 `SkipContextEnrichment=true`，上下文充实交给后续 merge 阶段；阈值与 TopK 取自 ChatManage。Agent 工具侧召回在 `search_knowledge.go`：同样调 `HybridSearch`；检索失败但部分成功时不谎称「知识库无答案」；检索全失败返回 Success=false，并明确说明这「不是知识库缺少答案的证据」。重排失败时两边策略一致：管线 rerank 插件跳过重排保留检索原顺序，Agent 工具记录 Warnf 后沿用检索顺序；重排被阈值全拒时统计 rerankRejected 数量。

**`internal/application/service/chat_pipeline/search.go · 第 594–602 行`（真实源码）**

```go
						VectorThreshold:       chatManage.VectorThreshold,
						KeywordThreshold:      chatManage.KeywordThreshold,
						MatchCount:            chatManage.EmbeddingTopK,
						SkipContextEnrichment: true,
						DisableVectorMatch:    disableVector,
						DisableKeywordsMatch:  chatManage.DisableKeywordsMatch,
					}
					res, err := p.knowledgeBaseService.HybridSearch(ctx, fullKBIDs[0], params)
					if err != nil {
```

Agent 检索工具支持三模式：`hybrid`（默认）、`semantic`、`keyword`；非法 mode 报错「mode must be one of hybrid, semantic, keyword」；limit 默认 10，受上下文窗口约束封顶 30。共享模型解析 `selectChatModelID` 优先取 KB 配置的远程 SummaryModelID，再退第一个可访问 KB 的模型，最后从 ListModels 里 PickChatModel；权限按 OrgRoleViewer 过滤不可见 KB。网页搜索开关在 Agent 侧合并：`WebSearchEnabled = customAgent.Config.WebSearchEnabled && req.WebSearchEnabled`；WebSearchMaxResults 缺省 5，可被租户 WebSearchConfig.MaxResults 覆盖；ProviderID 空时取租户 is_default 后端。

模型路由在三模式之间也是共享的。`selectChatModelID` 解析顺序为：优先 KB 配置的远程 SummaryModelID，再退到第一个可访问 KB 绑定的模型，最后从 ListModels 里 PickChatModel；权限按 OrgRoleViewer 过滤不可见 KB。RAG 问答、Agent 执行、Wiki 摘要生成走同一套模型解析与失败回退链，某个模型不可用时的降级顺序不因编排模式改变。检索引擎装配同样统一：CreateRetrieveEngineForKB 与 CreateRetrieveEngineFromPayload 按 KB 绑定构造引擎实例，注册表记录 store 生成状态与失败冷却，三模式复用同一套索引引擎，不需要为问答、Agent、Wiki 分别维护检索后端实例。

引用与上下文协议也是共享的。RAG 管线 `references.go` 与 Agent 输出共用 `modelcontext.Registry` 生成的句柄协议提示、来源编码与泄漏检测；证据不可用时的告诫文案同源。句柄为 `chunk://N`、`url://N`、`doc://N`、`kb://N`，模型在答案里写 `<ref id="..."/>`，公共输出层再展开为 `<kb/>`、`<web/>` 标签。检索引擎装配走统一工厂/注册表：`CreateRetrieveEngineForKB` 按 KB 绑定构造引擎，注册表记录 store 生成、失败冷却等状态，三模式复用同一套索引引擎。

编排层差异由三处入口体现。RAG 入口 `session_knowledge_qa.go` 按「是否有 KB、是否开网页搜索、是否有多轮」动态拼装管线 EventType 序列，插件顺序执行；Agent 入口 `internal/agent/engine.go` 的 `Execute` 跑 ReAct 循环，工具按需调用；Wiki 入口 `wikiIngestService.Handle` 消费后台任务，批量 Map/Reduce 写页面。三者底座（HybridSearch、reranking、模型路由、引用协议、检索引擎）相同，差异只在编排。

从工程落地角度看，这种共享带来的直接收益是升级收益：检索阈值、重排模型、引用句柄、模型路由在底座层调整，RAG 答案、Agent 工具结果与 Wiki 摘要同时受益，不需要在三条编排路径各改一遍。编排层各自的复杂度集中在自己的关注点：RAG 关注管线阶段顺序与上下文拼装，Agent 关注循环决策、工具契约与终止保护，Wiki 关注批量抽取、归并与页面组织。底座能力不随编排模式分叉，是 WeKnora 作为知识平台而不是单一问答应用的结构性特征。

mini 侧把共享底座压到 `retrieval.py` 三个函数。`understand_query` 做查询理解与关键词抽取；`retrieve` 并行 keyword 与 vector 两路、RRF 融合、可选词法重排、阈值过滤；`format_citations` 生成带句柄的引用条目；`answer_with_evidence` 是统一回答入口：证据为空返回拒答文案，否则拼 prompt 交模型生成，回填 citations 与 used_chunks。RAG 服务直接调用它；Agent 把 `retrieve` 包成工具；Wiki 直接消费 chunk 列表做抽取。

mini 侧三种编排的消费方式可以对照代码看。`RagService`（dialog.py）持有会话与消息，`ask` 路径先走追问改写理解本轮问题，调用共享 retrieve 取回证据，再交 answer_with_evidence 收口；历史上下文按轮次注入 prompt，不产生工具循环。`ReActAgent`（agent.py）把检索函数包成 `kb_search` 工具，brain 决策每轮决定是否调用、调用哪个工具，观察回填后继续，检索只是可组合能力之一。`WikiBuilder`（wiki.py）不经过问答入口，直接从 store 取 chunk 列表做实体概念抽取与页面构建，输出是页面与图谱而不是即时答案。三条路径共用 understand_query、retrieve、format_citations、answer_with_evidence 这组函数，差异在于谁来触发、触发几次、证据最终变成回答还是页面。

多轮上下文也是共享底座的一部分：RAG 问答按 MaxRounds 加载历史，历史片段再注入有词项重叠阈值与分数折扣；Agent 配置 HistoryTurns 缺省 5；Wiki 不消费对话历史。追问改写把代词、省略补全为可检索的查询，改写结果同时供两路检索使用。真实侧历史消息里的 KnowledgeReferences 用于回放展示，AgentSteps 只存展示、不进 LLM 上下文，避免冗余；这些上下文契约在三模式之间保持一致。

三模式在失败路径上也共享口径：检索全空走正常空信号触发 fallback，而不是硬失败；检索部分失败不谎称知识库无答案；模型调用失败按 fallback 链逐级降级。RAG 管线、Agent 工具、Wiki 摘要生成各自的证据不足判定对齐到同一套阈值与兜底策略，区别只在兜底文案由管线插件还是 Agent 循环输出。证据不可用时，共享告诫文案禁止模型引用不可用证据、发明句柄；这道约束在 RAG 答案与 Agent 答案上同样生效。

**`mini_weknora/retrieval.py · 第 151–182 行`（mini 内核）**

```python
def answer_with_evidence(
    model: Any,
    question: str,
    hits: Sequence[RetrievedChunk],
    config: RetrievalConfig,
) -> Dict[str, Any]:
    """三模式共用的统一回答入口：证据为空则拒答，否则带证据生成答案。

    ``model`` 需提供 ``respond(prompt, evidence)`` 或 ``call(kind, prompt, evidence)``。
    """
    citations = format_citations(hits)
    if not hits:
        return {
            "answer": "未找到相关资料，无法回答该问题。",
            "citations": [],
            "used_chunks": 0,
            "refused": True,
        }
    evidence = [hit.text for hit in hits]
    prompt = build_prompt(question, hits, config.max_prompt_chars)
    if hasattr(model, "respond"):
        answer = model.respond(prompt, evidence)
    elif hasattr(model, "call"):
        answer = model.call("chat", prompt, evidence)
    else:
        raise ValidationError("model must expose respond() or call()")
    return {
        "answer": answer,
        "citations": citations,
        "used_chunks": len(hits),
        "refused": False,
    }
```

**`mini_weknora/retrieval.py · 第 75–109 行`（mini 内核）**

```python
def retrieve(
    index: Any,
    embedder: HashEmbedding,
    plan: QueryPlan,
    config: RetrievalConfig,
    filters: Optional[Dict[str, Any]] = None,
) -> List[RetrievedChunk]:
    """并行检索（keyword + vector）→ RRF → 可选词法重排 → 阈值过滤。"""
    vector = embedder.embed(plan.expanded)
    keyword_hits = index.search_keyword(plan.rewritten, top_k=config.top_k, filters=filters)
    vector_hits = index.search_vector(vector, top_k=config.top_k, filters=filters)
    fused = index.rrf_fuse([keyword_hits, vector_hits], k=config.rrf_k)

    if config.use_rerank and fused:
        texts = [h["text"] for h in fused]
        reranker = LexicalReranker()
        scores = reranker.rerank(plan.rewritten, texts)
        # 按位置回填：重排分的 idx 即 fused 中的下标，避免相等记录互相串分。
        by_pos = {idx: score for score, idx in scores}
        for pos, hit in enumerate(fused):
            hit["score"] += by_pos.get(pos, 0.0)

    hits = [h for h in fused if h["score"] >= config.min_score][: config.top_k]
    return [
        RetrievedChunk(
            chunk_id=h["id"],
            kb_id=h["kb_id"],
            knowledge_id=h["metadata"].get("knowledge_id", ""),
            text=h["text"],
            score=round(h["score"], 6),
            metadata=h["metadata"],
            parent_id=h.get("parent_id", ""),
        )
        for h in hits
    ]
```

需要如实标注：mini 的检索两路是 keyword 加 vector，省略元数据专项；重排是词法覆盖率加首现位置加权，不是神经重排；embedding 是词哈希分桶，无语义相似度。这些简化只影响检索结果质量，不影响三模式共享同一函数的编排结构。读 demo_15 轨迹时，要能把每一步归位到共享底座或编排差异：understand_query、retrieve、format_citations、answer_with_evidence 属于底座；工具包装、循环决策、批量抽取属于编排。

### 四、动手验证

运行命令：`.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_15_shared_foundation`，快照文件 `outputs/expected/demo_15_shared_foundation.txt`，共五段。

15.1 共用底座：对问题「审批权限如何划分」先 `understand_query` 再 `retrieve`，shared_hits 为 5 条证据，shared_citations 为 5 条引用条目，每条带 `chunk://<chunk_id>` 句柄、kb_id、doc_id 与 score；这一批证据视图同时供后续三种编排使用。

15.2 模式一 RAG：轨迹为 `["understand_query", "retrieve", "format_citations", "answer_with_evidence"]`，answer 基于五条证据拼装，used_chunks 为 5；历史会话上下文进 prompt，没有工具循环。

15.3 模式二 Agent：轨迹为 `["brain.decide", "tool.kb_search", "retrieve", "observation", "收口"]`，status 为 `completed`，used_tools 为 `["kb_search"]`；检索被封装成可组合工具，可继续接 web_search、MCP、沙箱，证据面按工具调用轮次取。

15.4 模式三 Wiki：轨迹为 `["list_chunks", "实体/共现抽取", "build pages", "graph"]`，page_count 为 21，edge_count 为 27；Wiki 不做即时问答，产出可检索页面与图谱。

15.5 三模式对照三行：RAG 编排「检索→引用→一次生成」，evidence 5，差异「历史会话上下文进 prompt，无工具循环」；Agent 编排「Thought/Action/Observation 循环」，evidence 1，差异「检索是可组合工具，可接 web_search/MCP/沙箱」；Wiki 编排「批量 chunk → 实体/关系 → 页面」，evidence 26，差异「产出可检索页面与图谱，不做即时问答」。

对照三条轨迹可以看清底座与编排的分界：RAG 轨迹四轮，understand_query、retrieve、format_citations、answer_with_evidence 完整依次出现；Agent 轨迹五轮，retrieve 包在 tool.kb_search 调用之下，外面多了 brain.decide 与 observation 环节；Wiki 轨迹四轮，从 list_chunks 起步，不经过问答与引用环节。同一份 shared_hits 在 RAG 中直接成为答案证据，在 Agent 中是单轮工具观察，在 Wiki 中被打散后重新组织成页面。

小实验（不改快照）：把 RetrievalConfig 的 top_k 从 5 调到 10，观察 RAG used_chunks 与 Agent 工具观察条数如何变化；再对照快照 15.5 的 evidence 口径，确认 Wiki 行的 26 是 chunk 总数，不是检索命中数。

### 五、自测题与答案

1. 问：真实侧 RAG 管线与 Agent 工具共同调用的检索接口是什么？
答：`KnowledgeBaseService.HybridSearch(ctx, id, params)`，管线插件与 Agent 检索工具都面向该接口取数，不直接触达向量库（`internal/types/interfaces/knowledgebase.go#L97`）。

2. 问：Agent 检索工具支持哪几种模式？limit 默认值与封顶值是多少？
答：hybrid（默认）、semantic、keyword；非法 mode 报错「mode must be one of hybrid, semantic, keyword」；searchKnowledgeDefaultLimit=10，searchKnowledgeMaxLimit=30（`internal/agent/tools/search_knowledge.go#L26-L33`）。

3. 问：重排失败时真实侧两边的降级策略是什么？
答：管线 rerank 插件跳过重排保留检索原顺序，Agent 工具记录 Warnf 后沿用检索顺序；重排被阈值全拒时统计 rerankRejected 数量（`internal/agent/tools/search_knowledge.go#L307-L318`）。

4. 问：demo_15 快照中三模式的 evidence 数分别是多少？Wiki 行的 26 代表什么？
答：RAG evidence 5、Agent evidence 1、Wiki evidence 26；Wiki 行的 26 是 chunk 总数，不是检索命中数（`outputs/expected/demo_15_shared_foundation.txt` 15.5 段）。

5. 问：三模式编排差异分别是什么？共享底座包含哪些？
答：RAG 管线插件顺序执行、检索→引用→一次生成；Agent 跑 Thought/Action/Observation 循环、按需调工具；Wiki 后台批量 Map/Reduce 产出页面与图谱。共享底座为 HybridSearch、重排降级、模型路由、引用句柄协议与检索引擎装配（锚点 `session_knowledge_qa.go#L195-L225`、`engine.go#L380-L395`、`wiki_ingest.go#L768`）。

# 第三篇 Agent 与工具

前两篇把知识摄取、索引编译、检索召回与三种问答编排讲完，本篇下沉到 Agent 的执行层：外部系统如何通过 MCP 把知识库与工具暴露出来，Agent 产出的命令在什么隔离边界内执行，工具与技能如何注册、校验、审批，以及跨会话的长期记忆如何在审批后才进入上下文。这一层是 Agent 从「会检索」走向「会行动」的关键，也是风险边界最密集的一层：每一次工具调用都要经过身份、范围、审批与沙箱策略四道约束。本篇继续沿用双轨口径：真实侧为 Go 服务与 Python 脚本的只读源码锚点，mini 侧为可离线运行的纯 Python 镜像，二者简化点在对应章节如实标注。

## 第 16 章 MCP 接入：知识库/工具暴露与边界

### 一、本章目标与前置

读完本章你应当能够：说清 WeKnora 真实侧 MCP 接入的两条独立形态——Go 内置服务端与外置 Python mcp-server——各自承担什么角色、工具目录分别是多少；解释内置 MCP 端点的身份合成、知识库范围、工具白名单与限流契约；说明出向 MCP 服务连接在持久化与构造客户端两个阶段的 SSRF 校验位置；对照 mini 侧 `MCPServer` 与 `MCPClient` 的内存注册表镜像，能区分协议层行为与教学占位行为。

前置知识：第二篇 ReAct Agent 已经讲过 Agent 内部工具（检索知识库、阅读文档、搜网页等）的编排位置；本章讲的是 MCP 这层外部契约：一端把平台能力以标准协议暴露给外部客户端，另一端把外部 MCP 服务发现进 Agent 的工具目录。真实侧代码分布在 `internal/mcpserver/`（内置服务端）、`internal/mcp/`（出向客户端管理器与安全校验）、`internal/types/mcp_endpoint*.go`（端点与工具目录类型）以及 `mcp-server/`（外置 Python 服务端）；mini 侧对应 `mini_weknora/agent.py` 中的 `MCPServer`、`MCPClient`。

本章刻意不展开 MCP 协议的 JSON-RPC 报文格式、stdio 进程生命周期细节与 OAuth 流程编排，这些属于协议实现层；本章聚焦平台侧的边界设计：哪些能力被暴露、暴露给谁、以什么身份、受什么范围约束。需要先建立的认知是：MCP 在 WeKnora 里同时是出向和入向两条边——入向是平台作为服务端被外部调用，出向是平台作为客户端接入第三方 MCP 服务；两条边的安全策略不同，不能混为一谈。

放到成本工程场景里看，MCP 的价值是把制度知识库、文档阅读、Wiki 检索这些能力以标准接口开放给飞书机器人、内部助手或其他 Agent 流程调用；而边界设计决定了开放出去之后，外部调用方只能读到允许的知识库、只能调用允许的工具，令牌泄露后可轮换，跨知识库的访问被端点范围与 principal 授权双重收紧。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| MCP 端点（MCPEndpoint） | 入向暴露的信任单元：绑定租户、知识库范围、工具白名单与限流策略，令牌只存哈希 | `internal/types/mcp_endpoint.go` |
| 端点工具目录 | 外部客户端可见的工具名集合，分 retrieve/chat/wiki/ingest 四组，与 Agent 内部工具名刻意不同 | `internal/types/mcp_endpoint_tools.go` |
| 机器身份 | 端点认证后合成的 `mcp-<epID>` 伪用户，固定 Viewer 角色，能力由 scope 派生 | `internal/middleware/mcp_endpoint_auth.go` |
| 出向 MCP 服务 | 平台作为客户端接入的第三方 MCP 服务配置，含 URL、传输类型与鉴权元数据 | `internal/mcp/manager.go` |
| SSRF 校验 | 对出向 URL 在持久化与构造客户端前分别做地址合法性校验，阻断内网与元数据地址探测 | `internal/mcp/security.go` |
| 工具过滤器与调用中间件 | 内置服务端共享一个 mcp-go 实例，按端点过滤 tools/list，并在 tools/call 前经过 guard 中间件 | `internal/mcpserver/server.go` |
| MCPServer | mini 侧内存 MCP 服务端，登记可暴露的 Tool，不跑真实 JSON-RPC | `mini_weknora/agent.py` |
| MCPClient | mini 侧对接一个 MCPServer 的客户端，接口对齐真实 list_tools/call 两步 | `mini_weknora/agent.py` |

### 三、真实源码逐段讲解

先看内置服务端的工具目录。现行形态是 Go 内置的 `/mcp/<endpoint_id>` HTTP 端点，全部端点共享一个 mcp-go 服务实例，per-endpoint 的可见性由工具过滤器和调用中间件两道完成：过滤器决定 tools/list 返回什么，中间件在 tools/call 之前拦截；服务以无状态模式挂载到 Streamable HTTP 服务上，任意副本都能应答同一请求。服务名固定 `weknora`，版本号 `1.0.0` 是 MCP 协议层版本，不随产品 VERSION 走；限流键前缀为 `mcp:endpoint:ratelimit:`，端点最近使用时间按分钟粒度触达。

目录层面，内置服务端一共注册 12 个工具：9 个读类工具与 3 个写类工具。读类覆盖知识库列表、知识检索、分块 grep、文档列表、文档阅读、问答、Wiki 搜索、Wiki 阅读与 Wiki 目录；写类只有文档新增、更新、删除三个。外部客户端看到的工具名与 Agent 内部工具名刻意不同——外部契约被简化为一个查询入口，会话由服务端管理，这是类型层注释里明确说明的设计取舍。

**`internal/mcpserver/server.go · 第 207–222 行`（真实源码）**

```go
func (s *Server) toolCatalog() []server.ServerTool {
	return []server.ServerTool{
		{Tool: listKnowledgeBasesTool(), Handler: s.handleListKnowledgeBases},
		{Tool: searchKnowledgeTool(), Handler: s.handleSearchKnowledge},
		{Tool: grepChunksTool(), Handler: s.handleGrepChunks},
		{Tool: listDocumentsTool(), Handler: s.handleListDocuments},
		{Tool: readDocumentTool(), Handler: s.handleReadDocument},
		{Tool: askTool(), Handler: s.handleAsk},
		{Tool: wikiSearchTool(), Handler: s.handleWikiSearch},
		{Tool: wikiReadPageTool(), Handler: s.handleWikiReadPage},
		{Tool: wikiIndexTool(), Handler: s.handleWikiIndex},
		{Tool: addDocumentTool(), Handler: s.handleAddDocument},
		{Tool: updateDocumentTool(), Handler: s.handleUpdateDocument},
		{Tool: deleteDocumentTool(), Handler: s.handleDeleteDocument},
	}
}
```

端点的默认开放策略是只读优先。工具目录中每个条目带 `Destructive` 标记，新建端点的初始白名单由 `DefaultMCPEndpointTools` 遍历目录、只挑出非破坏性工具生成；add/update/delete 三个写工具默认不勾选，必须在端点配置里显式授权才出现在该端点的 tools/list 中。这个默认值与平台整体的 fail-closed 取向一致：开放读能力是低成本默认，写能力需要额外决策。

**`internal/types/mcp_endpoint_tools.go · 第 80–90 行`（真实源码）**

```go
// DefaultMCPEndpointTools is the allowlist a new endpoint starts with: every
// read-only tool, nothing that writes.
func DefaultMCPEndpointTools() []string {
	out := make([]string, 0, len(mcpEndpointToolCatalog))
	for _, def := range mcpEndpointToolCatalog {
		if !def.Destructive {
			out = append(out, def.Name)
		}
	}
	return out
}
```

端点类型本身承载四组边界字段：令牌哈希、知识库范围、工具白名单、限流。令牌只保存 SHA-256 摘要，明文仅在创建或轮换时展示一次；`KnowledgeBaseIDs` 为空表示不限制知识库，非空则每个 ID 都要在调用时按 principal 重新授权；`Tools` 只接受目录内已知工具名，未知名写入时被丢弃；默认限流为每分钟 60 次。令牌前缀为 `mcp_`，与租户 API Key 的 `sk-`、嵌入发布令牌的 `em_` 区分开。

认证通过后，中间件不会把端点当作真人用户，而是合成一个机器身份：ID、用户名、邮箱均为 `mcp-<端点ID>` 形式，归属端点所属租户，`IsActive` 置真，角色固定为 `TenantRoleViewer`；调用主体是端点 principal，API-key 风格 scope 由端点配置派生，认证来源标记为 MCP 端点。也就是说，端点的权限边界不来自它自己的角色等级，而来自 Tools 与 KnowledgeBaseIDs 两个字段派生出的 scope；Viewer 角色是最保守的兜底。令牌只接受 `Authorization: Bearer mcp_...` 形式，拒绝 query string 令牌，避免凭证进入访问日志。

知识库范围校验在服务端再次执行，而不是信任端点白名单本身。当端点限制了知识库范围时，服务端逐个遍历 `KnowledgeBaseIDs`，用 `authorizedKnowledgeBase` 按 Viewer 组织角色重新授权；引用了陈旧 ID 或已越权 ID 的知识库被跳过并记 warn 日志，不会抛错中断整个列表。这样设计是因为端点配置可能先于知识库删除而存在，静默丢弃陈旧引用比把不存在的资源暴露给外部客户端更安全。文档级查询还有数量上限：显式传入的 knowledge_ids 最多 100 个，超量直接报错；显式传空列表同样被该校验拒绝，整库搜索需要在更上层省略该参数。

出向一侧的安全重点是 SSRF。平台接入第三方 MCP 服务时，服务 URL 与 OAuth 元数据 URL 都要过地址校验；校验发生在两个时机：持久化端点（导入旧配置、更新配置）与实际构造出向客户端之前。被导入的历史行不能绕过当前 SSRF 策略，因此读侧与写侧都要校验，避免旧记录在新建连接时被放行。

传输类型上有一条必须讲清的实测口径：内置 Go MCP 客户端对 stdio 传输做了代码级禁用。管理器在服务启用检查之后判断传输类型，若为 stdio 直接返回错误，提示改用 SSE 或 HTTP Streamable；stdio 常量仍保留在类型定义里，但代码路径拒绝。原因是 stdio 会在服务进程内拉起本地子进程，把本地进程纳入出向面属于安全风险，因此默认排除。

**`internal/mcp/manager.go · 第 175–183 行`（真实源码）**

```go
	// Check if service is enabled
	if !service.Enabled {
		return nil, fmt.Errorf("MCP service %s is not enabled", service.Name)
	}

	// Stdio transport is disabled for security reasons
	if service.TransportType == types.MCPTransportStdio {
		return nil, fmt.Errorf("stdio transport is disabled for security reasons; please use SSE or HTTP Streamable transport instead")
	}
```

这里需要区分仓库里的另一条线：`mcp-server/` 目录是一套独立的 Python MCP 服务端，包内 26 个 `.py` 文件、34 个 `@mcp.tool()` 工具，通过 REST/gRPC 回连 WeKnora 主服务；README 已标注该 Python mcp-server 为 deprecated。它的 CLI 传输参数默认取环境变量 `MCP_TRANSPORT`，缺省为 stdio，可选 stdio/sse/http。讲义中不得把这 34 个工具当成内置 Go 服务端的工具目录——两者是新旧两条形态，工具数量、传输默认值与生命周期都不同。

端点行的字段契约还包括：`Name` 与 `Description` 是展示用元数据，`Enabled` 默认 true；`DefaultAgentID` 供 ask 工具在调用方未指定 Agent 时回退，为空则用工作区内置 Agent；`LastUsedAt` 按分钟粒度更新，用于展示最近调用时间。令牌前缀 `mcp_` 与租户 API Key 的 `sk-`、嵌入发布令牌的 `em_` 分属三套凭证体系，轮换时互不影响。

mini 侧把这套契约压缩成内存注册表。`MCPServer` 持有名字到 Tool 的字典，`list_tools` 返回名称与描述，`call` 取工具处理器并直接调用；`MCPClient` 只做一层转发，接口对齐真实 MCP 的 list_tools 与 call 两步。mini 不做协议帧编码、不做端点身份合成、不做范围重授权，参数校验放在 Agent 层完成；这些简化点对应真实侧中间件、服务端过滤器与 guard 中间件的位置。

**`mini_weknora/agent.py · 第 355–385 行`（mini 内核）**

```python
class MCPServer:
    """内存 MCP 服务端：登记可暴露给 Agent 的工具。"""

    def __init__(self, name: str) -> None:
        self.name = name
        self._tools: Dict[str, Tool] = {}

    def register_tool(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def list_tools(self) -> List[Dict[str, Any]]:
        return [{"name": t.name, "description": t.description} for t in self._tools.values()]

    def call(self, name: str, args: Dict[str, Any]) -> Any:
        tool = self._tools.get(name)
        if tool is None:
            raise NotFoundError(f"mcp tool {name} not found")
        return tool.handler(**args) if tool.handler else None


class MCPClient:
    """MCP 客户端：对接一个 :class:`MCPServer`，接口对齐真实 MCP list_tools/call。"""

    def __init__(self, server: MCPServer) -> None:
        self.server = server

    def list_tools(self) -> List[Dict[str, Any]]:
        return self.server.list_tools()

    def call(self, name: str, args: Dict[str, Any]) -> Any:
        return self.server.call(name, args)
```

### 四、动手验证

运行命令（在 `weknora_tutorial` 工程根目录，Windows 环境）：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_16_mcp_integration
```

对应快照 `outputs/expected/demo_16_mcp_integration.txt`。演示先在 mini 服务端登记两个工具：`kb_search`（检索制度知识库）与 `list_docs`（列出已入库制度文档）。16.1 段客户端列出的工具目录为 `["kb_search", "list_docs"]`；16.2 段调用 `kb_search` 查询「审批权限」，返回 `"## 出差申请与审批权限；## 禁止事项"`，调用 `list_docs` 返回六篇制度文档名，顺序为差旅费报销制度、采购管理办法、信息安全管理制度、考勤与休假管理制度、供应商准入与考核办法、研发项目立项管理办法。

16.3 段演示边界：调用未注册的 `nonexistent_tool`，抛出 `NotFoundError`，文案为 `"mcp tool nonexistent_tool not found"`。16.4 段固化只读优先口径：新端点默认只开放只读工具，写工具需显式授权；同时注明 mini MCP 为内存占位，不走真实 JSON-RPC，工具参数校验由调用方在 Agent 层完成。

可做一个不改快照的小实验：在服务端再登记一个声明为写操作的工具，观察 mini 目录列表是否照常出现；对照真实侧可知，mini 不实现 `Destructive` 标记与默认只读过滤，该策略只存在于真实源码。

### 五、自测题与答案

1. 真实侧内置 Go MCP 服务端一共暴露多少个工具？读类与写类各是多少？
答：共 12 个工具，见 `internal/mcpserver/server.go#L207-L222`；读类 9 个（知识库列表、知识检索、grep 分块、文档列表、阅读文档、问答、Wiki 搜索、Wiki 阅读、Wiki 目录），写类 3 个（add/update/delete_document）。

2. 外置 Python `mcp-server/` 的工具数量与废弃状态是什么？为什么不能把它的工具目录当成内置目录？
答：`mcp-server/` 含 26 个 `.py` 文件、34 个 `@mcp.tool()`，README 标注 deprecated；它是独立进程、经 REST/gRPC 回连主服务的另一条旧形态，与 Go 内置 `/mcp/<endpoint_id>` 的工具目录、传输默认值与生命周期均不同，见 `mcp-server/weknora_mcp_server.py` 与 `mcp-server/main.py#L92-L95`。

3. 内置 MCP 端点认证后合成的机器身份有哪些字段特征？角色固定为什么？
答：ID/用户名/邮箱均为 `mcp-<端点ID>` 形式，邮箱域名为 `mcp.local`，归属端点租户，`IsActive` 为真；角色固定 `TenantRoleViewer`，调用主体为端点 principal，权限边界由 Tools 与 KnowledgeBaseIDs 派生的 scope 约束，见 `internal/middleware/mcp_endpoint_auth.go#L60-L77`。

4. 内置 Go MCP 客户端为什么禁用 stdio 传输？允许的传输类型是什么？
答：stdio 会在服务进程内拉起本地子进程，把本地进程纳入出向面存在安全风险，代码判断 `MCPTransportStdio` 后直接返回错误 `"stdio transport is disabled for security reasons; please use SSE or HTTP Streamable transport instead"`；允许 SSE 与 HTTP Streamable，见 `internal/mcp/manager.go#L175-L183`。

5. 端点知识库白名单中的 ID 为什么在服务端还要重新授权？陈旧或越权的 ID 如何处理？
答：不信任白名单本身：端点配置可能先于知识库删除而存在，服务端逐个用 `authorizedKnowledgeBase` 按 Viewer 组织角色重新授权，失败的 ID 记 warn 日志后静默丢弃，不中断列表，见 `internal/mcpserver/scope.go#L38-L53`。

## 第 17 章 沙箱执行：Docker/E2B/Cube 等后端

### 一、本章目标与前置

读完本章你应当能够：说清真实侧沙箱后端的类型常量、命名取舍与各后端的隔离形态；解释出向 URL 策略中私网、回环、链路本地地址的放行口径，以及部署层 Docker 与私网端点的双层 opt-in；说明脚本静态校验的三类危险模式与受控拨号器的防 DNS rebinding 设计；对照 mini 侧 `Sandbox` 的教学占位行为，能讲清哪些能力是真实隔离、哪些只是契约镜像。

前置知识：第 16 章讲了 MCP 出向连接的 SSRF 校验；本章的沙箱是 Agent 执行命令与脚本的运行边界，策略对象从「连接第三方服务」变成「在隔离环境内跑命令、访问网络」。真实侧代码分布在 `internal/sandbox/`（后端类型、URL 守卫、脚本校验、受控拨号器）、`internal/localsandbox/`（host 本地后端）与 `internal/ipclass/`（地址分类）；mini 侧对应 `mini_weknora/agent.py` 的 `Sandbox` 与 `mini_weknora/security.py` 的 `check_command`。

本章刻意不展开各后端的镜像构建、容器编排细节与 MicroVM 内部实现；本章聚焦沙箱的接口契约与默认策略：后端如何选择、命令如何静态过滤、出向网络默认拒绝到什么程度、哪些开关必须由部署方显式打开。

理解沙箱可以拆成两层：下层是执行后端，负责把命令跑在隔离环境里，持久状态、镜像、调度由后端决定；上层是策略层，负责命令白名单、URL 守卫、拨号控制与静态校验，对所有后端统一生效。后端可以从 Docker 换成 E2B 或 Cube，策略约束不随后端变化；反过来，后端隔离再强，也不能省略策略层的默认拒绝。

从失败路径看，沙箱的默认取向是拒绝优先：命令不在白名单拒绝，URL 不在策略内拒绝，后端类型未识别拒绝；只有显式配置的后端与策略才允许进入执行。这一取向与全平台 fail-close 的安全基线一致，区别在于沙箱把拒绝点前移到命令进入后端之前，静态校验失败不产生任何执行副作用。

放到成本工程场景里看，沙箱承担的是「Agent 跑一段数据处理脚本」这类动作的安全边界：脚本可能读取制度文档、汇总报价表，但不应触达内网其他服务、不应读取宿主机敏感文件；隔离层级越弱，外围策略就要越严。本章的每一个默认值，都是在可用性与隔离强度之间做出的取舍。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 沙箱后端类型 | 执行命令的隔离环境：docker/cube/e2b/host/disabled，命名刻意避免沿用旧 Local 后端名 | `internal/sandbox/sandbox.go` |
| OutboundURLPolicy | 出向 URL 策略，仅一个 `AllowPrivate` 开关，控制是否放宽回环与私网地址 | `internal/sandbox/url_guard.go` |
| 链路本地地址 | 169.254.0.0/16 及 IPv6 嵌入形态，承载云元数据服务，即使 opt-in 私网也永久拒绝 | `internal/sandbox/url_guard.go` |
| ScriptValidator | 脚本静态校验器，维护危险命令、危险正则模式与参数注入模式三类规则 | `internal/sandbox/validator.go` |
| 受控拨号器 | 白名单前置加 DialControl 的拨号器，拨号瞬间再判内核将连接的具体 IP，防 DNS rebinding | `internal/sandbox/url_guard.go` |
| host 本地后端 | 在用户本机 OS 强制限制下运行的后端，macOS 走 seatbelt，Windows 走受限令牌 | `internal/localsandbox/` |
| Sandbox | mini 侧命令执行沙箱，local 只做白名单与策略判定，不 spawn 进程、不实际计时 | `mini_weknora/agent.py` |
| check_command | mini 侧命令白名单校验，只看首段可执行名，其余参数不参与判断 | `mini_weknora/security.py` |

### 三、真实源码逐段讲解

先看后端类型常量。真实侧定义了五个类型：docker 在长生命周期 Docker 容器内执行，经 Docker Engine API 驱动，共享宿主机内核但单 daemon 调度；cube 是腾讯 CubeSandbox，E2B 兼容的 MicroVM 隔离；e2b 是 E2B 托管 MicroVM 服务；host 在用户本机 OS 限制下运行；disabled 表示脚本执行整体关闭。历史上曾有过一个无隔离的 bare Local 后端，已经删除；现 host 后端刻意不叫 local，避免名字让人误读为无隔离进程。

**`internal/sandbox/sandbox.go · 第 15–38 行`（真实源码）**

```go
const (
	// SandboxTypeDocker runs each session in its own long-lived Docker
	// container, driven through the Docker Engine API. Like the MicroVM
	// backends it keeps session state between executions; unlike them it
	// shares the host kernel and lives on a single daemon.
	SandboxTypeDocker SandboxType = "docker"
	// SandboxTypeCube uses Tencent CubeSandbox (E2B-compatible) MicroVM for isolation.
	// Like Docker and E2B it keeps session-scoped persistent sandboxes: multiple
	// executions bound to the same SessionID share one instance and preserve
	// installed packages, created files, running services, etc.
	SandboxTypeCube SandboxType = "cube"
	// SandboxTypeE2B uses E2B's hosted MicroVM sandbox service.
	SandboxTypeE2B SandboxType = "e2b"
	// SandboxTypeHost runs commands on the user's own machine under
	// OS-enforced restrictions (macOS Seatbelt, Windows restricted token).
	// It is deliberately not named "local": the removed Local backend ran
	// bare host processes with no isolation at all, and reusing that name
	// would misrepresent this one.
	SandboxTypeHost SandboxType = "host"
	// SandboxTypeDisabled means script execution is disabled
	SandboxTypeDisabled SandboxType = "disabled"
)

// IsNamedSandboxBackendType reports whether raw is a user-facing named sandbox
```

各后端的会话持久性不同：Docker、Cube、E2B 都保留会话级持久沙箱，同一 SessionID 的多次执行共享一个实例，已装包、已建文件、运行中的服务都保留；区别在于隔离强度与调度方式——Docker 共享宿主机内核、由单 daemon 调度，Cube 与 E2B 走 MicroVM 隔离。disabled 形态下脚本执行整体关闭，Agent 拿不到任何执行环境。

命名取舍背后是一段迁移历史：被删除的 Local 后端直接跑裸宿主机进程，没有任何隔离；新 host 后端依赖操作系统级强制限制（macOS Seatbelt、Windows 受限令牌），隔离强度完全取决于 OS 机制。`IsNamedSandboxBackendType` 只把 cube/e2b/docker 识别为有名字的命名后端，host 与 disabled 属于特殊形态。后端默认镜像与应用镜像解耦：Cube 模板镜像、桌面环境镜像、桌面 Cube 模板镜像各自独立，桌面环境来自 desktop 镜像，MicroVM 模板来自 cube 镜像。

出向网络策略默认 fail-closed。`OutboundURLPolicy` 只有一个 `AllowPrivate` 布尔字段，默认零值即默认策略：不放宽任何私网地址。`AllowPrivate` 只允许回环地址、RFC1918 私网与 CGNAT 地址，且永远不允许链路本地地址——后者承载云元数据服务，一旦被访问会泄露实例凭据。

**`internal/sandbox/url_guard.go · 第 43–53 行`（真实源码）**

```go
type OutboundURLPolicy struct {
	// AllowPrivate permits loopback and RFC1918 addresses. It never permits
	// link-local (169.254.0.0/16), which carries the cloud metadata service.
	AllowPrivate bool
}

// DefaultOutboundURLPolicy is the fail-closed policy used by callers that do
// not carry a workspace configuration.
func DefaultOutboundURLPolicy() OutboundURLPolicy {
	return OutboundURLPolicy{}
}
```

URL 校验分多道：scheme 白名单只允许 http 与 https，其余协议直接拒绝；mDNS 后缀 `.local` 主机名拒绝；localhost 与 `.localhost` 主机名在 `AllowPrivate` 未开启时拒绝，开启后放行。主机名解析得到的每个 IP 都要再过 IP 分类校验，不能有一个地址安全就算安全；链路本地地址与翻译后的嵌入形态（6to4/Teredo/NAT64 等 IPv6 嵌入公网形式）在策略层永久拒绝，即使部署方打开私网开关也不会放行。

部署层是第二道开关。Docker 后端默认关闭，本机 docker.sock 等同宿主机 root 权限，不能作为默认形态；私网端点访问也默认关闭，需要「部署 env 允许私网端点」与「空间配置允许私网端点」两层同时满足才放行；Docker 并发容器上限默认 16，留空或无效时取该值。也就是说，外围策略既受全局部署 env 控制，又受工作空间配置约束，二者取交集：部署 env 关闭时，即使工作空间配置允许私网也不放行；工作空间关闭时，部署全局放开也不够。Docker 上限 16 是并发容器数而非总执行次数，超出后新请求如何排队或拒绝取决于后端实现。

脚本静态校验在命令进入执行后端之前完成。`ScriptValidator` 维护三类规则：危险命令清单是永远不应执行的 shell 命令；危险正则模式匹配危险操作；参数注入正则探测参数中的注入特征。校验失败产生 `ValidationError`，类型分 dangerous_command、dangerous_pattern、arg_injection、shell_injection 四类，分别对应命令本身、模式命中、参数注入与 shell 注入。校验时机上，命令文本先过危险命令清单，再匹配危险正则与参数注入正则，命中即记录类型与命中模式；静态校验只覆盖文本层面，真实进程隔离仍依赖后端本身，不能把文本过滤当成沙箱替代。

**`internal/sandbox/validator.go · 第 11–24 行`（真实源码）**

```go
// ScriptValidator validates scripts and arguments for security
type ScriptValidator struct {
	// DangerousCommands are shell commands that should never be executed
	dangerousCommands []string
	// DangerousPatterns are regex patterns that indicate dangerous operations
	dangerousPatterns []*regexp.Regexp
	// ArgPatterns are regex patterns to detect injection in arguments
	argInjectionPatterns []*regexp.Regexp
}

// ValidationError represents a security validation failure
type ValidationError struct {
	Type    string // "dangerous_command", "dangerous_pattern", "arg_injection", "shell_injection"
	Pattern string // The pattern that matched
```

host 本地后端有平台限制，且选择点是编译标签而非运行时分支。`backend_other.go` 用 `!darwin && !windows` 编译标签兜底：非 macOS、非 Windows 平台下 `NewBackend` 返回 unsupported platform 错误；`backend_darwin.go` 在 darwin 下用 seatbelt 后端，`backend_windows.go` 在 Windows 下用 winhost 受限令牌。需要注意一处实测口径：兜底文件的错误文案仍写着 "only macOS is supported today"，尚未同步 Windows 后端已落地的事实，属于文案滞后，代码路径上 Windows 已有独立实现。README 同时注明旧的 host-process 本地后端已移除，不要把历史形态与现 host 后端混为一谈。

host 后端与命名后端的另一区别是不保留跨会话实例：它直接在本机受限令牌下执行，没有容器或 MicroVM 的实例生命周期，文件与进程状态不跨调用持久化；这与 Docker、Cube、E2B 的会话级持久沙箱形成对照。

出向拨号是最后一道运行时关卡。`GuardedDialContext` 返回一个受控拨号器：拨号前先用白名单校验主机名，未命中白名单直接拒绝；拨号瞬间由 `DialControl` 在内核将要连接的具体 IP 上再判策略，堵住 DNS rebinding——域名解析先后给出公网与内网地址时，不能只信探测时刻的解析结果。拨号器超时 10 秒、KeepAlive 30 秒；URL 校验只挡持久化与探测时刻，拨号控制挡的是实际连接时刻，两层配合覆盖解析到连接的窗口。

mini 侧的沙箱是教学占位。`SANDBOX_BACKENDS` 为 local/docker/e2b/cube 四值；`Sandbox` 构造时先校验后端名是否在集合内，network 只允许 deny；`run` 先过 `check_command` 白名单，非 local 后端返回声明式占位串，local 后端按命令头返回确定性 stub 输出。`timeout` 字段仅为契约保留，mini 不做真实超时中断，也不拉起子进程；这些简化必须在讲义中如实标注，不能说成真实隔离。

**`mini_weknora/agent.py · 第 312–347 行`（mini 内核）**

```python
class Sandbox:
    """命令执行沙箱（教学占位）。

    local 后端只做命令白名单校验与策略判定：**不 spawn 子进程、不实际计时**，
    命令在内存里按白名单返回确定性 stub 输出；其余后端（docker/e2b/cube）同为
    声明式占位。``timeout`` / ``network`` 字段仅为契约保留，不做真实超时中断
    或网络隔离。
    """

    def __init__(
        self,
        backend: str = "local",
        allowlist: Sequence[str] = ("ls", "cat", "echo"),
        timeout: float = 5.0,
        network: str = "deny",
    ) -> None:
        if backend not in SANDBOX_BACKENDS:
            raise ValidationError(f"unknown sandbox backend: {backend}")
        self.backend = backend
        self.allowlist = list(allowlist)
        self.timeout = timeout
        if network != "deny":
            raise ValidationError("mini sandbox only allows network=deny")

    def run(self, cmd: str) -> str:
        check_command(cmd, self.allowlist)
        if self.backend != "local":
            return f"[{self.backend} sandbox] command accepted: {cmd}"
        head = cmd.strip().split()[0]
        if head == "echo":
            return cmd.strip()[len("echo"):].strip()
        if head == "ls":
            return "."
        if head == "cat":
            return "[sandbox] cat output stub"
        return "[sandbox] ok"
```

### 四、动手验证

运行命令（在 `weknora_tutorial` 工程根目录，Windows 环境）：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_17_sandbox_exec
```

对应快照 `outputs/expected/demo_17_sandbox_exec.txt`。17.1 段列出 mini 支持的后端为 `["local", "docker", "e2b", "cube"]`；17.2 段在 local 后端用白名单 `echo/ls/cat`、超时 5.0 秒、network deny 运行命令：`echo hello policy` 返回 `"hello policy"`，`ls` 返回 `"."`，`cat policy.md` 返回 `"[sandbox] cat output stub"`。

17.3 段演示非 local 后端为声明式占位：docker、e2b、cube 分别返回 `"[docker sandbox] command accepted: echo placeholder"`、`"[e2b sandbox] command accepted: echo placeholder"`、`"[cube sandbox] command accepted: echo placeholder"`，不真实执行。17.4 段配置快照为 `{"allowlist": ["echo", "ls", "cat"], "backend": "local", "network": "deny", "timeout": 5.0}`。

17.5 段白名单校验：`rm -rf /` 被拒，文案 `"command rm not in sandbox allowlist"`；`curl http://internal/secret` 被拒，文案 `"command curl not in sandbox allowlist"`——校验只看首段可执行名。17.6 段边界：未知后端 `unknown-backend` 抛 `"unknown sandbox backend: unknown-backend"`；network 非 deny 抛 `"mini sandbox only allows network=deny"`；末尾注明真实侧私网放宽需显式 opt-in。

可做一个不改快照的小实验：把白名单加上 `cat`，观察 local 后端对未知命令头返回的 stub 与已知命令头的差异；对照真实侧可知，mini 不实现命令危险模式正则与参数注入检测，这些规则只存在于真实 `ScriptValidator`。

### 五、自测题与答案

1. 真实侧沙箱后端类型常量有哪几个？历史 bare Local 后端为什么被删除，host 后端为什么不沿用 local 命名？
答：常量为 docker/cube/e2b/host/disabled，见 `internal/sandbox/sandbox.go#L15-L38`；旧 Local 后端跑无隔离裸宿主机进程，已删除；host 后端依赖 OS 强制限制，刻意不叫 local，避免名字让人误读为无隔离形态。

2. `AllowPrivate` 开关放宽哪些地址类别？哪类地址即使打开私网开关也永久拒绝？
答：只放宽回环、RFC1918 私网与 CGNAT 地址；链路本地地址（169.254.0.0/16 及 IPv6 嵌入形态）承载云元数据服务，永久拒绝，见 `internal/sandbox/url_guard.go#L43-L53` 与 IP 分类规则。

3. Docker 后端与私网端点在部署层默认处于什么状态？为什么 docker.sock 不能作为默认形态？
答：`WEKNORA_SANDBOX_DOCKER_ENABLED=false`、`WEKNORA_SANDBOX_ALLOW_PRIVATE_ENDPOINTS=false`，均为 opt-in；私网放行需部署 env 与空间配置两层同时满足；本机 docker.sock 等同宿主机 root 权限，因此默认关闭，Docker 容器并发上限默认 16。

4. host 本地后端支持哪些操作系统？兜底错误文案存在什么滞后？
答：macOS 走 seatbelt 后端，Windows 走 winhost 受限令牌；非两者平台经 `backend_other.go` 返回 unsupported platform。兜底文件文案仍写 "only macOS is supported today"，未同步 Windows 已落地，属文案滞后，见 `internal/localsandbox/backend_other.go` 与 `backend_darwin.go`、`backend_windows.go`。

5. 受控拨号器如何防 DNS rebinding？URL 校验与拨号控制分别挡在什么时刻？
答：拨号前白名单前置校验主机名，`DialControl` 在拨号瞬间再判内核将连接的具体 IP；URL 校验挡持久化与探测时刻，拨号控制挡实际连接时刻，两层覆盖解析到连接窗口；拨号器超时 10 秒、KeepAlive 30 秒，见 `internal/sandbox/url_guard.go#L140-L156`。

## 第 18 章 工具与技能：注册、调用、审批

### 一、本章目标与前置

读完本章你应当能够：说清真实侧 Agent 工具目录的三类划分——可勾选工具、开关托管工具、默认放行工具——各自的注册语义；解释审批闸门的超时默认值、fail-close 取向与决策结构字段；说明技能来源接口的五个方法与三级披露机制；对照 mini 侧 `ToolRegistry`、`ApprovalGate`、`SkillCatalog`，能讲清 schema 校验、人审状态机与技能来源约束的镜像位置。

前置知识：第 12 章 ReAct Agent 已讲过 Thought/Action/Observation 循环与步数上限；本章讲循环之内每一步工具调用的登记契约与审批关卡。真实侧代码分布在 `internal/agent/tools/`（工具定义、注册、MCP 调用 guard）、`internal/agent/approval/`（审批闸门）、`internal/agent/hitl/`（人审持久层）与 `internal/agent/skills/`（技能来源与元数据）；mini 侧对应 `mini_weknora/agent.py` 的 `Tool`、`ToolRegistry`、`ApprovalGate`、`SkillCatalog`。

本章刻意不展开前端工具勾选 UI、技能包解包流程与人审通知渠道编排；本章聚焦工具从声明到执行的后端契约：目录怎么组织、参数怎么校验、什么条件下挂起等待人审、决策结果如何回写。需要先建立的认知是：工具目录不是一张平铺清单，而是按「谁能决定启用」分层的——用户可勾选的、由独立开关托管的、默认放行的，三层各有注册路径；混层会导致不该出现的工具出现在目录里，或不该生效的工具被白名单覆盖。

放到成本工程场景里看，工具审批对应「Agent 要创建工单、写 Wiki、执行脚本」这类有副作用的动作：检索类工具默认可用，写类动作需要人确认；技能则是可安装的能力包，来源必须受控，避免任意第三方脚本进入执行环境。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| AvailableTool | 出现在 Agent 工具勾选目录中的工具，含名称、标签、描述与分组，危险工具打 Danger 标记 | `internal/agent/tools/definitions.go` |
| SwitchManagedTool | 不由勾选列表决定、由独立设置注册或卸载的工具，写在 allowed_tools 也不生效 | `internal/agent/tools/definitions.go` |
| DefaultAllowedTools | 新建 Agent 默认放行的工具集合，刻意不含记忆检索等受开关控制的工具 | `internal/agent/tools/definitions.go` |
| ApprovalGate | 审批闸门：需要确认的工具挂起等待人审，超时按 fail-close 处理，决策结构带回审批范围与收窄 | `internal/agent/approval/gate.go` |
| Decision | 审批决策结构：含批准与否、修改后参数、原因、超时/取消标记、会话级授权与挂起状态 | `internal/agent/approval/gate.go` |
| HITL 持久层 | 人审提示的仓储，生产接 GORM 仓库，内存实现仅供单进程与测试同路径运行 | `internal/agent/hitl/store.go` |
| SkillSource | 技能来源接口，五个方法覆盖发现、指令加载、文件读取、文件列表与基路径 | `internal/agent/skills/source.go` |
| ToolRegistry | mini 侧工具注册表，schema 校验必填项与基础类型后再调 handler | `mini_weknora/agent.py` |
| SkillCatalog | mini 侧技能安装目录，来源限定 zip/git/clawhub，记录技能名与来源 | `mini_weknora/agent.py` |

### 三、真实源码逐段讲解

可勾选工具目录由 `AvailableToolDefinitions` 给出，共 19 个工具，分六组：base 基础组（思考、制定计划、向用户提问、回顾历史对话）、rag 检索组（检索知识库、阅读文档、浏览文档列表、查询知识图谱）、wiki_read 只读组（搜索 Wiki、读取 Wiki 页面、标记 Wiki 问题）、wiki_edit 编辑组（创建/覆盖 Wiki、局部替换、重命名、删除 Wiki）、wiki_issue 问题组、data 数据组。其中四个 Wiki 写工具打 `Danger: true` 标记，在编辑器高亮提示风险。分组的作用是在勾选界面按能力域聚合成组，便于管理员按基础能力、检索能力、Wiki 读写、问题跟踪与数据分析逐项放开；危险标记不改变注册路径，只影响展示与提示强度，真正的执行约束仍由审批闸门与后端策略把关。

**`internal/agent/tools/definitions.go · 第 122–178 行`（真实源码）**

```go
func AvailableToolDefinitions() []AvailableTool {
	return []AvailableTool{
		{Name: ToolThinking, Label: "思考", Description: "动态和反思性的问题解决思考工具", Group: ToolGroupBase},
		{Name: ToolTodoWrite, Label: "制定计划", Description: "创建结构化的研究计划", Group: ToolGroupBase},
		{Name: ToolAskUser, Label: "向用户提问", Description: "需要用户补充信息或做选择时，弹出卡片等待回答", Group: ToolGroupBase},
		{
			Name:        ToolSearchConversations,
			Label:       "回顾历史对话",
			Description: "在用户自己的历史会话中查找之前聊过的内容",
			Group:       ToolGroupBase,
		},
		{Name: ToolSearchKnowledge, Label: "检索知识库", Description: "语义、关键词或混合检索知识库分块", Group: ToolGroupRAG},
		{Name: ToolReadDocument, Label: "阅读文档", Description: "读取文档元数据与分块内容，支持分页和文内查找", Group: ToolGroupRAG},
		{Name: ToolListDocuments, Label: "浏览文档列表", Description: "分页列出知识库中的文档", Group: ToolGroupRAG},
		{Name: ToolQueryKnowledgeGraph, Label: "查询知识图谱", Description: "从知识图谱中查询关系", Group: ToolGroupRAG},
		{Name: ToolWikiSearch, Label: "搜索Wiki", Description: "在Wiki中搜索页面", Group: ToolGroupWikiRead},
		{Name: ToolWikiReadPage, Label: "读取Wiki页面", Description: "读取指定的Wiki页面内容", Group: ToolGroupWikiRead},
		{
			Name:        ToolWikiFlagIssue,
			Label:       "标记Wiki问题",
			Description: "标记页面中存在的事实错误或合并冲突问题",
			Group:       ToolGroupWikiRead,
		},
		{
			Name:        ToolWikiWritePage,
			Label:       "创建/覆盖Wiki",
			Description: "创建新页面或完全覆盖已有页面",
			Group:       ToolGroupWikiEdit,
			Danger:      true,
		},
		{
			Name:        ToolWikiReplaceText,
			Label:       "局部替换Wiki",
			Description: "替换Wiki页面中的特定文本",
			Group:       ToolGroupWikiEdit,
			Danger:      true,
		},
		{
			Name:        ToolWikiRenamePage,
			Label:       "重命名Wiki",
			Description: "重命名Wiki页面并自动更新关联链接",
			Group:       ToolGroupWikiEdit,
			Danger:      true,
		},
		{
			Name:        ToolWikiDeletePage,
			Label:       "删除Wiki",
			Description: "删除Wiki页面并自动清理关联死链",
			Group:       ToolGroupWikiEdit,
			Danger:      true,
		},
		{Name: ToolWikiReadIssue, Label: "查看Wiki问题", Description: "查看特定的Wiki页面问题详情", Group: ToolGroupWikiIssue},
		{Name: ToolWikiUpdateIssue, Label: "更新Wiki问题状态", Description: "更新特定的Wiki页面问题状态", Group: ToolGroupWikiIssue},
		{Name: ToolQueryTable, Label: "数据分析", Description: "筛选、分组和汇总 CSV 或 Excel 表格中的数据", Group: ToolGroupData},
		{Name: ToolDataSchema, Label: "查看数据元信息", Description: "获取表格文件的元信息", Group: ToolGroupData},
	}
}
```

第二类是开关托管工具，由 `SwitchManagedTools` 列出：网页搜索、网页抓取、记忆检索、shell 执行与异步执行、沙箱文件读写、技能文件读写、MCP 工具发现与调用、安全表单、浏览器填密文等。这些工具不出现在勾选目录，写进 allowed_tools 也不会生效；它们的注册与卸载由 web_search、memory、skills、sandbox、MCP 等独立开关决定，避免用户通过白名单绕过对应能力开关。

这些托管工具与对应开关一一对应：web_search 与 web_fetch 由网页搜索开关控制，search_memory 由记忆开关控制，shell_exec 系列由沙箱开关控制，技能文件读写由技能开关控制，MCP 发现与调用由 MCP 接入开关控制，安全表单与浏览器填密文由凭据填充能力控制。把它们从勾选目录移除，是为了避免管理员在工具白名单里绕过能力总开关直接放开。

第三类是默认放行工具集。`DefaultAllowedTools` 默认包含检索知识库、阅读文档、浏览文档列表、回顾历史对话、向用户提问五个；记忆检索刻意不在默认集合里——是否注入记忆由工作区、用户、Agent 三级开关共同决定，不能被旧白名单覆盖。这与网页搜索的处理思路一致：受独立开关控制的工具不允许被勾选清单间接启用。历史工具名另有折叠口径：`knowledge_search`、`grep_chunks` 等旧名映射到 `search_knowledge`，`list_knowledge_chunks`、`get_document_info`、`wiki_read_source_doc` 折叠到 `read_document`；旧白名单不做数据迁移，靠注册时的名字规范化映射完成，新写入直接用新名。

Agent 侧访问外部 MCP 服务用两个固定工具名：`discover_mcp_tools` 先发现远端工具目录，`call_mcp_tool` 再调用发现到的工具；出向连接生命周期由 MCP 管理器管理。MCP 调用前还有一层 guard：`MCPCallGuard` 类型在审批与连服务之前拦截，guard 不授予任何权限，拿到的身份与参数是解析后的原生目标，不是代理输入；guard 只做前置拦截，不改变授权判定。

审批闸门是有副作用工具的关卡。`NewGate` 构造时默认超时 10 分钟；配置中的 `ToolApprovalTimeoutSeconds` 大于 0 时覆盖默认值，环境变量对应 `WEKNORA_AGENT_TOOL_APPROVAL_TIMEOUT=600`。失败取向是默认 fail-close：检查器出错时要求审批，这对 HITL 功能更安全；只有显式设置 `WEKNORA_AGENT_TOOL_APPROVAL_FAIL_OPEN=true` 才翻转为 fail-open。

**`internal/agent/approval/gate.go · 第 174–189 行`（真实源码）**

```go
func NewGate(cfg *config.Config, checker Checker, broker *hitl.Broker) *Gate {
	timeout := 10 * time.Minute
	hotWait := config.DefaultPromptHotWait
	if cfg != nil && cfg.Agent != nil {
		if cfg.Agent.ToolApprovalTimeoutSeconds > 0 {
			timeout = time.Duration(cfg.Agent.ToolApprovalTimeoutSeconds) * time.Second
		}
		hotWait = cfg.Agent.PromptHotWait()
	}
	if broker == nil {
		broker = hitl.NewBroker(nil, nil)
	}
	broker.RegisterKind(types.AgentPromptKindToolApproval, validateToolApprovalResponse)
	broker.RegisterKind(types.AgentPromptKindMCPOAuth, validateMCPOAuthResponse)
	broker.RegisterKind(types.AgentPromptKindAskUser, types.ValidateAskUserResponse)
	broker.RegisterKind(types.AgentPromptKindPageAction, types.ValidatePageActionResponse)
```

决策结构承载审批的完整结果。`Decision` 含待决 ID、批准标记、可修改的参数、原因、超时标记、上下文取消标记、会话内授权标记、早期已授标记、挂起状态、审批范围与访问收窄。范围 `Scope` 为 once 或 session，once 只批本次调用，session 允许同 grant 后续调用；`Access` 可把 host 授权收窄为 read；`Suspended` 表示决策在内存等待期内未到、提示已超出本次运行，该调用不得执行。`ModifiedArgs` 在批准时可替换原始参数，说明审批人不仅能放行，还能改参数后放行。

人审持久层有两种实现：生产接线传 GORM 仓储作为真源，内存实现只保持单进程调用者与测试走同一代码路径。内存 store 是进程本地的，无法跨副本协调；多副本场景靠 Redis pub/sub 唤醒加上行轮询兜底。闸门内 Broker 注册四类提示校验器：工具审批、MCP OAuth、向用户提问、页面动作，每类决策有各自的响应格式校验器。这意味着审批状态的一致性依赖仓储层，闸门本身只负责等待与决策回写，不承担跨副本同步。

技能侧由 `SkillSource` 接口定义来源契约，五个方法对应 Progressive Disclosure 的不同层级：`DiscoverSkills` 列出技能元数据，`LoadSkillInstructions` 加载 SKILL.md 正文，`LoadSkillFile` 按需读取技能资源文件，`ListSkillFiles` 列文件清单，`GetSkillBasePath` 取基路径。落地实现有宿主机目录 Loader（测试用）与已装入沙箱快照镜像的 TenantSkillSource（原地执行）；镜像技能来源额外暴露远程脚本路径。两个实现各有适用场景：Loader 直接读宿主机目录，供本地开发与测试使用；TenantSkillSource 把技能装进沙箱快照镜像，在隔离环境中原地执行，避免技能文件落到宿主机。

**`internal/agent/skills/source.go · 第 11–17 行`（真实源码）**

```go
type SkillSource interface {
	DiscoverSkills() ([]*SkillMetadata, error)
	LoadSkillInstructions(name string) (*Skill, error)
	LoadSkillFile(name, relativePath string) (*SkillFile, error)
	ListSkillFiles(name string) ([]string, error)
	GetSkillBasePath(name string) (string, error)
}
```

技能元数据有硬约束：名称最长 64 字符，描述最长 1024 字符，技能指令文件名固定为 `SKILL.md`；名称保留词包含 anthropic 与 claude，不允许出现在技能名中；名称正则限定单段路径字符，不能穿越技能根目录。三级披露对应接口方法：L1 元数据常驻 system prompt，L2 SKILL.md 正文按需加载，L3 资源文件按需读取，避免技能包内容一次性挤占上下文。

mini 侧把工具注册与审批压成两个小类。`Tool` 声明名称、描述、参数 schema、处理器与是否需要审批；`ToolRegistry.register` 重名抛校验错误，`call` 先取工具、跑 schema 校验、确认 handler 存在再调用处理器。校验只做必填项存在性与 string/number 基础类型判断，不做完整 JSON Schema 校验。三类失败分别对应不同位置：重名登记是注册期错误，工具不存在是调用期错误，handler 缺失是配置期错误，错误类型在 mini 侧分别落到 ValidationError 与 NotFoundError。

**`mini_weknora/agent.py · 第 47–92 行`（mini 内核）**

```python
class ToolRegistry:
    """工具注册表：schema 校验后再调用 handler。"""

    def __init__(self) -> None:
        self._tools: Dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValidationError(f"tool {tool.name} already registered")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool:
        tool = self._tools.get(name)
        if tool is None:
            raise NotFoundError(f"tool {name} not found")
        return tool

    def list_specs(self) -> List[Dict[str, Any]]:
        return [
            {"name": t.name, "description": t.description, "parameters_schema": t.parameters_schema}
            for t in self._tools.values()
        ]

    def call(self, name: str, args: Dict[str, Any]) -> Any:
        tool = self.get(name)
        self._validate(tool, args)
        if tool.handler is None:
            raise ValidationError(f"tool {name} has no handler")
        return tool.handler(**args)

    @staticmethod
    def _validate(tool: Tool, args: Dict[str, Any]) -> None:
        schema = tool.parameters_schema or {}
        required = schema.get("required", [])
        for key in required:
            if key not in args:
                raise ValidationError(f"tool {tool.name} missing required argument: {key}")
        props = schema.get("properties", {})
        for key, value in args.items():
            spec = props.get(key)
            if spec is None:
                continue
            if spec.get("type") == "string" and not isinstance(value, str):
                raise ValidationError(f"argument {key} of tool {tool.name} must be string")
            if spec.get("type") == "number" and not isinstance(value, (int, float)):
                raise ValidationError(f"argument {key} of tool {tool.name} must be number")
```

`ApprovalGate` 是最小状态机：`request` 生成 approval 编号并置 pending，`approve`/`reject` 写终态，`state` 查询当前状态；编号按计数器生成，不依赖时间戳。`SkillCatalog.install` 先校验来源是否在 zip/git/clawhub 集合内，不支持的来源抛校验错误，安装结果记录技能名与来源。mini 不实现会话级授权、参数修改与挂起状态，这些是真实决策结构中的字段。

### 四、动手验证

运行命令（在 `weknora_tutorial` 工程根目录，Windows 环境）：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_18_tools_skills
```

对应快照 `outputs/expected/demo_18_tools_skills.txt`。18.1 段注册两个工具：`kb_search`（检索知识库，必填 query 字符串）与 `create_ticket`（创建工单，必填 title 字符串、可选 priority 数字，标记需审批）；目录规格以列表形式输出，含 name、description、parameters_schema。

18.2 段 schema 校验：`kb_search` 缺必填 query 抛 `"tool kb_search missing required argument: query"`；`create_ticket` 的 priority 传字符串 `"high"` 抛 `"argument priority of tool create_ticket must be number"`。18.3 段审批闸门：`create_ticket` 请求生成 `approval-1`，初始状态 pending；批准后状态为 `"approved"`；另一请求 `reject` 后状态为 `"rejected"`。

18.4 段技能目录：来源集合为 `["zip", "git", "clawhub"]`，三个来源各安装一个技能，安装结果含 name 与 source；用 `docker-image` 安装时抛 `"unsupported skill source: docker-image"`。

可做一个不改快照的小实验：把 `create_ticket` 的 `requires_approval` 改为 False，观察 `ToolRegistry.call` 是否绕过闸门直接执行；对照真实侧可知，mini 审批挂起后不实现超时自动 fail-close 与会话级授权，该取向只存在于真实 `ApprovalGate`。

### 五、自测题与答案

1. 真实侧工具目录分哪三类？SwitchManagedTools 为什么写进 allowed_tools 也不生效？
答：三类为可勾选 AvailableTool、开关托管 SwitchManagedTool、默认放行 DefaultAllowedTool；托管工具由 web_search/memory/skills/sandbox/MCP 等独立开关注册卸载，白名单不能绕过开关启用，见 `internal/agent/tools/definitions.go#L187-L202`。

2. `DefaultAllowedTools` 默认包含哪五个工具？记忆检索为什么刻意不在其中？
答：检索知识库、阅读文档、浏览文档列表、回顾历史对话、向用户提问；记忆检索是否注入由工作区/用户/Agent 三级开关共同决定，不能被旧白名单覆盖，见 `internal/agent/tools/definitions.go#L208-L222`。

3. 审批闸门默认超时多少？失败取向是什么，什么环境变量能翻转为 fail-open？
答：默认超时 10 分钟，`ToolApprovalTimeoutSeconds` 大于 0 可覆盖；默认 fail-close，检查器出错也要求审批；仅 `WEKNORA_AGENT_TOOL_APPROVAL_FAIL_OPEN=true` 才放行，见 `internal/agent/approval/gate.go#L174-L189`。

4. `Decision` 结构中 Scope、Access、Suspended 分别表示什么？ModifiedArgs 的作用是什么？
答：Scope 为 once/session，控制单次批准还是会话内同 grant 复用；Access 可把 host 授权收窄为 read；Suspended 表示决策未到、提示超出本次运行，调用不得执行；ModifiedArgs 在批准时替换原始参数，见 `internal/agent/approval/gate.go#L34-L56`。

5. 技能来源接口有哪五个方法？三级披露分别对应哪一层内容？
答：`DiscoverSkills`/`LoadSkillInstructions`/`LoadSkillFile`/`ListSkillFiles`/`GetSkillBasePath`；L1 元数据常驻 system prompt，L2 SKILL.md 正文按需加载，L3 资源文件按需读取；技能名最长 64、描述最长 1024、文件名固定 SKILL.md，保留词 anthropic/claude，见 `internal/agent/skills/source.go#L11-L17` 与 `internal/agent/skills/skill.go#L13-L25`。

## 第 19 章 长期记忆：可选记忆、记忆审批、与知识库的区别

### 一、本章目标与前置

读完本章你应当能够：说清真实侧长期记忆的条目状态机、写入模式与配置字段；解释 pending 条目的语义边界——只进管理端、永不注入 prompt；说明三级记忆开关的 opt-out 取向与召回预算口径；对照 mini 侧 `MemoryStore`、`MemoryService` 的 propose/approve/reject/recall 流程，能讲清记忆与知识库在主体、生命周期、召回条件与用途上的本质区别。

前置知识：第 18 章讲了工具审批闸门；本章的记忆审批是同构的人审取向在记忆侧的落地，只不过审批对象是「系统推断出的用户事实」而不是工具调用。真实侧代码分布在 `internal/application/service/memory/`（记忆服务与错误定义）、`internal/types/memory.go`（状态、写入模式、配置、预算常量）、`internal/application/repository/memory.go`（双键隔离仓储）与 `internal/types/custom_agent.go`（Agent 级开关）；mini 侧对应 `mini_weknora/agent.py` 的 `MemoryStore`、`MemoryService`。

本章刻意不展开记忆向量化、后台蒸馏任务调度与记忆合并冲突的算法细节；本章聚焦记忆的准入边界：什么条目可以被记住、什么状态才能进入上下文、记忆按什么主体隔离、它与知识库各承担什么角色。需要先建立的认知是：记忆是 per-user 的个人事实集合，知识库是 per-tenant 的共享文档集合；二者存储位置、召回路径、审批要求都不同，把个人偏好写进知识库或把制度条款记成个人记忆都是边界错误。

记忆功能的设计出发点是降低重复陈述成本：用户不必每轮都重复偏好与背景，但进入上下文的个人事实必须经过把关。这与工具审批的取向一致——默认不相信自动推断的内容，确认后才参与回答；区别只在于审批对象是事实条目而不是动作调用。

放到成本工程场景里看，长期记忆对应的是「这个用户习惯要中文回答、偏好引用制度条款编号、常用某类差旅标准作参照」这类个性化事实；它影响回答风格与取舍，不构成回答证据。证据仍然来自知识库，记忆只做上下文个性化。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 记忆条目状态 | active/superseded/archived/pending 四种；pending 为系统推断，待确认，不进 prompt | `internal/types/memory.go` |
| 写入模式 | explicit_only 只记用户明确要求记住的内容，auto 额外后台蒸馏会话 | `internal/types/memory.go` |
| MemoryConfig | 工作区级记忆配置：启用开关、写入模式、抽取模型、条数上限、抽取延迟与阈值 | `internal/types/memory.go` |
| Agent 级记忆开关 | 可单独 opt-out 的 Agent 级布尔指针，不存在覆盖工作区的 on 开关 | `internal/types/custom_agent.go` |
| 召回预算 | rune 预算与条目上限，用 rune 而非 token 计数，避免读路径依赖分词器 | `internal/types/memory.go` |
| 双键隔离 | 仓储按 tenant_id 加 subject_id 限定范围，跨用户探测与不存在返回同一错误 | `internal/application/repository/memory.go` |
| MemoryService | mini 侧记忆服务：写入 pending、批准/拒绝、召回仅取 approved 条目 | `mini_weknora/agent.py` |
| MemoryStore | mini 侧内存记忆表，保存条目主体、内容与 pending/approved/rejected 状态 | `mini_weknora/agent.py` |

### 三、真实源码逐段讲解

先看服务层错误与隔离口径。记忆服务定义四类错误：作用域关闭、条目不存在、曾被遗忘、敏感内容。四类错误在写路径与读路径各有用处：`ErrMemoryDisabled` 用于工作区或用户层级关闭记忆时的写操作；`ErrItemNotFound` 同时覆盖跨主体探测，响应上不暴露条目是否存在；`ErrPreviouslyForgotten` 表示条目匹配已被用户删除的历史记忆，调用方按幂等无事处理；`ErrSensitiveContent` 用于整句脱敏后为空，凭据、证件号这类内容不落库。条目不存在与跨用户探测返回同一个错误，ID 不能被跨用户枚举。

**`internal/application/service/memory/service.go · 第 17–34 行`（真实源码）**

```go
)

// ErrMemoryDisabled is returned by write operations when memory is off at the
// workspace or user level.
var ErrMemoryDisabled = errors.New("memory: disabled for this scope")

// ErrItemNotFound is returned when an item id does not exist in the caller's
// own memory space. Scope mismatch and genuine absence deliberately produce
// the same error so an id cannot be probed for existence across users.
var ErrItemNotFound = errors.New("memory: item not found")

// ErrPreviouslyForgotten means the statement matches one the user deleted.
// Callers on the write path treat it as "nothing to do", not as a failure.
var ErrPreviouslyForgotten = types.ErrMemoryPreviouslyForgotten

// ErrSensitiveContent means the statement was almost entirely credentials or
// identity numbers, so redacting it left nothing worth remembering.
var ErrSensitiveContent = errors.New("memory: statement was sensitive material")
```

条目状态机有四个：active 是生效记忆，superseded 是被新记忆取代的旧条目，archived 是归档条目，pending 是系统推断而非被告知的条目。矛盾条目不直接删除而是置 superseded，便于管理端解释「记忆什么时候变了、为什么变」；pending 条目只在记忆管理端可见，等待用户确认，注释明确写明它永不注入 prompt。设计取舍是：猜错角色或偏好的风险高于少记一条，静默断言错误猜测会长期损害记忆功能的可信度。状态流转上，pending 经确认转 active，新蒸馏出的更优条目把旧条目标记 superseded，不再召回但保留可解释；archived 是主动归档，退出上下文但可恢复；被拒绝的条目不进管理端可见集合，也不会再次出现在召回候选。

**`internal/types/memory.go · 第 45–55 行`（真实源码）**

```go
// deleted, so the memory manager can still explain what changed and when.
const (
	MemoryStatusActive     = "active"
	MemoryStatusSuperseded = "superseded"
	MemoryStatusArchived   = "archived"
	// MemoryStatusPending is a memory the system inferred rather than was told.
	// It is visible in the memory manager and waits for the user to confirm it;
	// it is never injected into a prompt. Guessing someone's role from the
	// questions they ask is valuable and often right, but asserting a wrong
	// guess silently is how a memory feature loses trust for good.
	MemoryStatusPending = "pending"
```

写入模式分两种：`explicit_only` 只记录用户明确要求记住的内容，不跑后台 LLM 调用；`auto` 额外由后台任务从会话中蒸馏记忆。两种模式共享同一套审批与召回路径，差异只在条目的产生来源。explicit_only 下后台不跑蒸馏 LLM，记忆只来自用户显式陈述；auto 模式下后台任务在一轮结束后按抽取延迟与最小间隔产出候选，抽取模型可独立指定，兴趣阈值控制哪些陈述值得进入候选。即使在 auto 模式下，后台蒸馏的候选也先进入 pending，不自动成为 active，确认环节是两种模式共同的收口点。模式选择影响后台蒸馏任务是否启动，也影响 pending 条目的产生频率——explicit_only 下待审条目少，auto 下推断条目多。

配置层 `MemoryConfig` 字段包括：启用开关 `Enabled`，默认 false——记忆会跨会话保留用户陈述，必须由工作区管理员主动打开；写入模式 `WriteMode`；抽取模型 `ExtractModelID`，为空时回退到会话所用模型，抽取任务不能因为该字段空白而失败；条目上限 `MaxItems`；抽取延迟与最小间隔；抽取指令；兴趣阈值。配置存租户 JSONB，按工作区生效。

开关是三级结构：工作区 → 用户 → Agent。Agent 级 `MemoryEnabled` 是可空指针：nil 继承工作区设置，false 让单个 Agent 在工作区开启时退出记忆；不存在「Agent 单独打开、覆盖工作区关闭」的 on 开关。取向与工具默认集一致：记忆可以逐级收紧，不能由下级越级放开。

召回预算用 rune 而不是 token 计数。常驻块预算 900 rune，检索式查询召回预算 600 rune，单轮召回条目上限 5 条；用 rune 是因为常驻块由短单行条目渲染，精确 token 计数需要读路径上挂分词器，而 rune 预算不依赖分词器实现。常驻记忆块每轮进 system prompt，走检索式查询的记忆才用更宽松的预算。

仓储层隔离是双键：所有读写先经 `scoped` 限定 `tenant_id` 与 `subject_id` 两个谓词，缺谓词的查询不可能出现。subject 是个人主体，记忆按人隔离；这与知识库按租户共享的存储模型形成本质区别。记忆条目在写入时即绑定 tenant 与 subject，后续 approve、reject、recall 都沿同一主体定位，脱离主体的操作找不到条目，也无法跨主体枚举。

**`internal/application/repository/memory.go · 第 32–34 行`（真实源码）**

```go
func (r *memoryRepository) scoped(ctx context.Context, scope interfaces.MemoryScope) *gorm.DB {
	return r.db.WithContext(ctx).
		Where("tenant_id = ? AND subject_id = ?", scope.TenantID, scope.SubjectID)
```

记忆与知识库的区别可以沿四个维度展开。内容上，记忆是用户偏好、习惯、上下文；知识库是制度文档、条款、案例。生命周期上，记忆走 pending/approved/rejected 状态流，可被新记忆 superseded；知识库走文档版本与 chunk 生命周期。召回条件上，记忆要审批通过且命中主体或内容，知识库走检索打分、过滤与重排。用途上，记忆注入对话做个性化，知识库作为回答证据与引用来源。一句话概括：记忆影响「怎么说」，知识库提供「说什么有据」。工程落地中还有两条配套区别：记忆条目受条数上限与 rune 预算双重约束，知识库 chunk 受检索 topK 与重排阈值约束；记忆变更有独立审计动作，包括确认、拒绝、清空、设置更新，知识库变更走文档版本与 chunk 生命周期。个人偏好误写入知识库会被同租户成员检索到，制度条款误记为个人记忆则不会成为回答证据，两类误写的后果方向完全不同。

mini 侧把记忆流程压成最小闭环。`MemoryStore.add` 生成 `mem-<序号>` 条目，初始状态 pending，记录 tenant、subject、content；`MemoryService.propose` 写入，`approve`/`reject` 改状态，`recall` 只挑同租户、approved、关键词命中主体或内容的条目；状态找不到条目抛 NotFoundError。mini 召回是子串匹配，关键词同时命中主体名与条目内容即入选，无记忆向量化，也不实现 rune 预算与条目上限截断；真实侧召回除 approved 条件外，还受预算与条数上限截断，候选排序由真实检索路径完成。mini 不区分 active/superseded/archived 状态，被拒绝条目与 pending 条目在召回集合中同样不可见。

**`mini_weknora/agent.py · 第 414–454 行`（mini 内核）**

```python
class MemoryStore:
    """内存记忆表（pending/approved/rejected）。"""

    def __init__(self) -> None:
        self._items: List[Dict[str, Any]] = []
        self._seq = 0

    def add(self, tenant_id: str, subject: str, content: str) -> Dict[str, Any]:
        self._seq += 1
        item = {"id": f"mem-{self._seq}", "tenant_id": tenant_id, "subject": subject, "content": content, "status": "pending"}
        self._items.append(item)
        return item

    def all(self) -> List[Dict[str, Any]]:
        return list(self._items)

    def by_status(self, status: str) -> List[Dict[str, Any]]:
        return [m for m in self._items if m["status"] == status]


class MemoryService:
    """记忆写入 → 审批 → 召回；approved 后才进入可召回集合。"""

    def __init__(self, store: Optional[MemoryStore] = None) -> None:
        self.store = store or MemoryStore()

    def propose(self, tenant_id: str, subject: str, content: str) -> Dict[str, Any]:
        return self.store.add(tenant_id, subject, content)

    def approve(self, memory_id: str) -> None:
        self._set_status(memory_id, "approved")

    def reject(self, memory_id: str) -> None:
        self._set_status(memory_id, "rejected")

    def recall(self, tenant_id: str, keyword: str) -> List[Dict[str, Any]]:
        return [
            m for m in self.store.all()
            if m["tenant_id"] == tenant_id and m["status"] == "approved"
            and keyword in m["subject"] + m["content"]
        ]
```

### 四、动手验证

运行命令（在 `weknora_tutorial` 工程根目录，Windows 环境）：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_19_long_term_memory
```

对应快照 `outputs/expected/demo_19_long_term_memory.txt`。19.1 段写入三条记忆，初始均为 pending：`mem-1`（主体 contributor，内容「偏好中文回答，引用制度条款编号」）、`mem-2`（主体 contributor，内容「常用差旅标准作为回答参照」）、`mem-3`（主体 viewer，内容「仅查看，不参与审批」）。19.2 段审批结果：`mem-1` 批准为 approved，`mem-2` 拒绝为 rejected，`mem-3` 保留 pending。

19.3 段召回：按 contributor 主体召回只命中 `mem-1`；按 viewer 主体召回为空数组，pending 的 `mem-3` 不进入召回集合；按关键词「中文」召回命中 `mem-1`，证明 pending 与 rejected 条目都不会被召回。19.4 段跨租户召回：对照租户主体查询返回空数组，双键隔离在 mini 内存表上按 tenant_id 过滤。

19.5 段给出记忆与知识库四维对比：内容、生命周期、召回条件、用途；快照中知识库 chunk 数为 26。两组条目的生命周期方向不同：记忆被取代或归档后退出上下文，知识库 chunk 随文档版本与索引更新而重编译，不会因单条事实被修正而整体失效。末尾注明 mini 记忆为租户加 approved 加子串匹配，无记忆向量化，真实侧召回预算与条目上限见 `internal/types/memory.go#L68-L76`。

可做一个不改快照的小实验：把一条 rejected 条目重新 approve，再按其主体召回，观察召回集合变化；对照真实侧可知，mini 不实现 superseded 取代关系与 archived 归档状态，冲突条目不做历史保留。

### 五、自测题与答案

1. pending 条目的语义是什么？它会不会进入 prompt？
答：pending 是系统推断而非被告知的记忆，只在记忆管理端可见、等待用户确认，永不注入 prompt；猜错偏好的风险高于少记一条，见 `internal/types/memory.go#L45-L55`。

2. 记忆写入模式 explicit_only 与 auto 的区别是什么？
答：explicit_only 只记用户明确要求记住的内容，不跑后台 LLM；auto 额外由后台任务从会话蒸馏记忆，见 `internal/types/memory.go#L58-L65`。

3. 工作区、用户、Agent 三级记忆开关中，Agent 级为什么不能单独打开记忆？
答：`MemoryEnabled *bool` 为 nil 继承工作区，false 仅退出；不存在覆盖工作区关闭的 on 开关，取向是记忆可逐级收紧、不能越级放开，见 `internal/types/custom_agent.go#L328-L330`。

4. 召回预算为什么用 rune 而不是 token？三个预算常量各是多少？
答：常驻块由短单行条目渲染，精确 token 计数需要读路径挂分词器，rune 预算不依赖分词器；`MemoryBlockRuneBudget=900`、`MemoryRecallRuneBudget=600`、`MemoryRecallMaxItems=5`，见 `internal/types/memory.go#L68-L76`。

5. 记忆与知识库在主体隔离上有何不同？仓储层用什么谓词隔离？
答：记忆是 per-user 个人事实，知识库是 per-tenant 共享文档；仓储按 `tenant_id` 加 `subject_id` 双键限定，跨用户探测与条目不存在返回同一错误，ID 不可枚举，见 `internal/application/repository/memory.go#L32-L34` 与服务层错误定义。

# 第四篇 工程化与治理

前三篇走完了摄取、检索、生成与 Agent 主链路，本篇把视线从「一条问答链路」抬到「一套可私有化交付的多用户服务平台」：多租户与两套正交角色模型如何做资源隔离与授权判定，审计留痕、凭据加密与 gRPC 链路安全如何落地，异步队列、任务状态与可观测体系如何支撑多副本运行，IM 渠道如何归一化接入，Compose/Helm/迁移/版本锁定如何支撑部署扩展，最后是越权、注入、Wiki 污染、MCP 与 SSRF 构成的安全边界。真实侧这些能力分散在 `internal/types`、`internal/application/access`、`internal/utils`、`internal/tracing`、`internal/im`、`internal/container`、`internal/utils/security.go` 与 `docker/`、`helm/`、`migrations/` 等位置；mini 侧用内存仓储、内存队列、规则化校验与教学封装复刻同一套契约语义。六部分按「目标前置—术语卡—真实源码逐段讲解—动手验证—自测题」五段式展开。

## 第 20 章 多租户与 RBAC：四级角色、资源隔离

一套知识平台同时服务多个部门、多个外部供应商与多个终端用户，权限模型必须回答三个问题：身份是谁（用户、成员关系、组织归属）、能访问哪一族资源（租户、知识库、文档、会话）、对该资源拥有哪一档操作（读、写、管理、归属）。WeKnora 的真实做法是把权限拆成两套正交体系：租户角色管租户内部权限，组织角色管跨租户共享知识库；访问层把已认证的调用方与资源所属租户分开解析，中间件再按角色档位做门禁。跨租户访问在真实侧返回与「不存在」同形的响应，避免通过错误差异泄漏资源是否存在。本章对照 mini 的内存仓储隔离路径，讲清两套角色的等级数值、访问判定的合并规则、403 与 404 的区分口径，以及共享知识库的授权封顶。

### 一、本章目标与前置

读完本章应当能够：背出租户四级角色及其等级 owner=40、admin=30、contributor=20、viewer=10，组织三级角色及其等级 admin=3、editor=2、viewer=1；说明两套体系为什么是正交的——租户角色回答「在本租户内能做什么」，组织角色回答「对跨租户共享的知识库拥有哪一档访问」；讲清访问层四个错误哨兵各自映射的响应语义，以及读解析为什么不能铸造写授权；说明共享知识库的授权结果如何与租户角色、组织角色、RBAC 上限取最低；解释为什么跨租户探测资源统一返回 NotFound 而不是 Forbidden，避免把存在性信息泄漏给调用方。

前置知识：第 1 章的领域对象（KnowledgeBase、Knowledge、Chunk、Session 都带 `tenant_id` 字段），第 16 章 MCP 端点合成机器身份固定 Viewer 角色的门禁口径。本章假定读者知道 GORM 实体如何声明主键与索引，也理解「角色档位比较」与「资源属主判定」是两个独立判定步骤。

mini 侧的隔离比真实侧薄：`MemoryStore` 把租户不匹配统一抛 `NotFoundError`，权限判定是纯函数，没有成员邀请流程、没有悬挂/停用状态行、也没有数据库中间件链。读 mini 代码时要明确它演示的是「归属校验加档位比较」的最小闭环，成员生命周期、API Key scope、superuser 闸门这些真实侧厚度在源码锚点处对照。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 租户角色 | 租户内身份档位四档：owner/admin/contributor/viewer，等级 40/30/20/10，间隔 10 便于未来插入中间角色 | 真实 `internal/types/tenant_member.go` |
| 组织角色 | 跨租户共享知识库上的三档角色：admin/editor/viewer，等级 3/2/1，与租户角色正交 | 真实 `internal/types/organization.go` |
| 成员关系 | 用户与租户之间的关联记录，携带租户内角色； invited 未接受前按非成员处理，suspended 保留行供审计但不能登录 | 真实 `internal/types/tenant_member.go` |
| 访问层哨兵 | 知识库访问解析层的四个错误值：unauthorized/not found/forbidden/invalid agent source，分别映射不同 HTTP 响应 | 真实 `internal/application/access/knowledgebase.go` |
| KBAccess | 绑定已解析知识库、调用方、生效租户、读权限与写权限的结构；读解析不得铸造写授权 | 真实 `internal/application/access/knowledgebase.go` |
| MinOrgRole | 共享授予、租户角色、RBAC 上限三层取较低者的封顶规则，防止共享授权越过租户本身档位 | 真实 `internal/types/organization.go` |
| fail-closed 默认 | 鉴权上下文缺失租户角色时默认落到 Viewer，凡要求高于 Viewer 的操作一律拒绝，而不是匿名放行 | 真实 `internal/middleware/rbac.go` |
| 跨租户隔离 | 仓储与查询都按 tenant_id 谓词过滤；跨租户探测返回 NotFound，不泄漏目标是否存在 | mini `mini_weknora/store.py` |

### 三、真实源码逐段讲解

先看租户四级角色的定义。真实侧把角色字符串与其等级映射放在同一份类型文件里：四个角色之间间隔 10，注释明确说明留出差额是为将来在两档之间插入新角色预留空间；未知角色的等级按 0 处理，严格低于任何已知角色。`HasPermission` 的判定是 `Level() >= required.Level()`，即等级达到门槛即放行，而不是角色字符串精确相等。

**`internal/types/tenant_member.go · 第 18–48 行`（真实源码）**

```go
const (
	// TenantRoleOwner has full control over the tenant, including tenant
	// deletion, ownership transfer, and managing tenant API keys.
	TenantRoleOwner TenantRole = "owner"
	// TenantRoleAdmin manages users, integrations, and tenant-scoped
	// configuration such as model providers, vector stores, MCP services
	// and IM channels, but cannot delete the tenant or change Owners.
	TenantRoleAdmin TenantRole = "admin"
	// TenantRoleContributor can create knowledge bases and agents, and edit
	// the ones they created. They have read access to everything else in
	// the tenant.
	TenantRoleContributor TenantRole = "contributor"
	// TenantRoleViewer has read-only access to tenant resources and can
	// run agents that are explicitly marked as runnable by viewers.
	TenantRoleViewer TenantRole = "viewer"
)

// tenantRoleLevel maps each role to a numeric level used for hierarchy
// comparisons. Higher means more privileged. Levels are spaced by 10 so
// new roles can be inserted between existing ones if needed.
var tenantRoleLevel = map[TenantRole]int{
	TenantRoleOwner:       40,
	TenantRoleAdmin:       30,
	TenantRoleContributor: 20,
	TenantRoleViewer:      10,
}

// IsValid reports whether r is one of the four defined tenant roles.
func (r TenantRole) IsValid() bool {
	_, ok := tenantRoleLevel[r]
	return ok
```

各角色的职责边界写在注释里：owner 掌握租户删除、所有权转移与租户 API Key 管理；admin 管理用户、集成与租户级配置（模型提供商、向量库、MCP 服务、IM 渠道），但不能删除租户或变更 Owner；contributor 可以创建知识库与 Agent，并编辑自己创建的对象，其余只读；viewer 只读，只能运行显式标记为可被 viewer 使用的 Agent。成员生命周期另有 active/invited/suspended 三态，invited 在接受邀请前不构成有效成员，suspended 保留行供审计但阻断登录。

再看组织三角色。它管的是跨租户共享出来的知识库，文件注释明确这一体系与租户角色正交：admin 对组织与共享知识库有全部控制，editor 可以编辑共享知识库内容但不能管理设置，viewer 只能查看与检索共享知识库。

**`internal/types/organization.go · 第 11–36 行`（真实源码）**

```go

const (
	// OrgRoleAdmin has full control over the organization and shared knowledge bases
	OrgRoleAdmin OrgMemberRole = "admin"
	// OrgRoleEditor can edit shared knowledge base content but cannot manage settings
	OrgRoleEditor OrgMemberRole = "editor"
	// OrgRoleViewer can only view and search shared knowledge bases
	OrgRoleViewer OrgMemberRole = "viewer"
)

// IsValid checks if the role is valid
func (r OrgMemberRole) IsValid() bool {
	switch r {
	case OrgRoleAdmin, OrgRoleEditor, OrgRoleViewer:
		return true
	default:
		return false
	}
}

// HasPermission checks if this role has at least the required permission level
func (r OrgMemberRole) HasPermission(required OrgMemberRole) bool {
	roleLevel := map[OrgMemberRole]int{
		OrgRoleAdmin:  3,
		OrgRoleEditor: 2,
		OrgRoleViewer: 1,
```

组织侧的封顶规则是理解共享授权的关键：一条知识库被共享给某用户时，授权档位要同时参考共享授予档位、该用户在属主租户内的租户角色，以及租户侧 RBAC 上限，三层取较低者。也就是说，即使共享授予给到 editor，如果用户在属主租户内只是 viewer，最终生效档位仍按 viewer 封顶；共享关系不能把一个人提升成他在租户内本不具备的权限。`MinOrgRole` 正是这一取最低语义的承载点。

访问层把调用方身份与资源租户分开保存。`KBRequest` 携带已认证调用方与显式 Agent 来源租户；`KBAccess` 在解析完成后绑定知识库、调用方、生效租户、读权限与独立的写权限。这里最容易误解的一点是读权限与写权限分开字段：一次只读解析得到的结果，不能被后续流程当成写授权使用；共享知识库的文档物理上存在属主租户，执行上下文切到属主租户后再走仓储谓词。

**`internal/application/access/knowledgebase.go · 第 13–38 行`（真实源码）**

```go

// Resource access errors retain distinct adapter response mappings.
var (
	ErrUnauthorized       = errors.New("kb_access: unauthorized")
	ErrNotFound           = errors.New("kb_access: not found")
	ErrForbidden          = errors.New("kb_access: forbidden")
	ErrInvalidAgentSource = errors.New("kb_access: invalid agent source")
)

// KBRequest keeps the authenticated caller separate from the resource tenant.
// AgentSourceTenantID is parsed only when the explicit-agent fallback is used.
type KBRequest struct {
	Caller              types.Caller
	AgentID             string
	AgentSourceTenantID string
}

// KBAccess binds a resolved resource permission to its original caller.
type KBAccess struct {
	KnowledgeBase     *types.KnowledgeBase
	Caller            types.Caller
	EffectiveTenantID uint64
	Permission        types.OrgMemberRole
	// A read resolution must not mint a write grant even for the KB owner.
	operationPermission types.OrgMemberRole
}
```

访问层四个哨兵各有归属：`ErrUnauthorized` 是缺少有效身份，`ErrNotFound` 是资源在调用方可见集合内不存在，`ErrForbidden` 是身份有效但档位不足，`ErrInvalidAgentSource` 是显式 Agent 来源解析非法。中间件层的门禁默认 fail-closed：鉴权中间件总会写入一个租户角色，若因异常缺失，`TenantRoleFromContext` 兜底为 Viewer，凡要求高于 Viewer 的操作都拒绝；配置上 RBAC 开关在灰度窗口内可以只记日志不放行，开关翻开后同一条代码路径才开始拒绝。跨租户 superuser（`User.CanAccessAllTenants`）可以自动满足角色门槛，但这一逃逸口仍被既有 `canAccessTenant` 闸门约束，中间件不额外授予可达范围。

403 与 404 的区分是隔离口径的最后一环：路由查找返回的 `ErrResourceNotFound` 哨兵会继续走到 handler，由 handler 返回 404，而不是伪装成 403；属主匹配才授权，资源属主为空（租户拥有）时再走角色门槛。瞬时故障在 enforcement 开启时返回 503，不并入权限拒绝。

成员生命周期是角色判定之外的另一道闸门。`TenantMemberStatusActive` 是正常成员，`TenantMemberStatusInvited` 是邀请已发但未接受，接受前按非成员处理，不能借邀请关系获得任何访问；`TenantMemberStatusSuspended` 保留行供审计回溯，但登录与访问同时被阻断。RBAC 拒绝事件本身也留痕：`rbac.access_denied` 动作落审计表，并带一分钟滑动去重，防止探测型请求把审计表刷成噪声。组织侧的 `MinOrgRole` 在合并授予时取最低，这一规则同时约束 API Key 能力与 Agent 来源身份：一条被共享出来的知识库，调用方在每条链路上得到的档位都不能超过其在属主租户内的实际档位。

mini 侧把两套角色等级表直接落成字典，比较函数做等级数值比较，`AccessContext` 聚合用户、租户、租户角色与组织角色，强校验在档位不足时抛固定文案的 `PermissionDeniedError`。

**`mini_weknora/rbac.py · 第 27–49 行`（mini 内核）**

```python
TENANT_ROLE_LEVEL: dict[str, int] = {
    "owner": 40,
    "admin": 30,
    "contributor": 20,
    "viewer": 10,
}

#: 组织角色等级表。
ORG_ROLE_LEVEL: dict[str, int] = {
    "admin": 3,
    "editor": 2,
    "viewer": 1,
}


def has_tenant_permission(actual: str, required: str) -> bool:
    """actual 角色等级是否达到 required。"""
    return TENANT_ROLE_LEVEL.get(actual, 0) >= TENANT_ROLE_LEVEL.get(required, 0)


def has_org_permission(actual: str, required: str) -> bool:
    """组织角色等级比较。"""
    return ORG_ROLE_LEVEL.get(actual, 0) >= ORG_ROLE_LEVEL.get(required, 0)
```

mini 的知识库访问规则按「owner/admin 全量；contributor 命中创建人或共享名单才放行；viewer 只在可访问集合内只读」实现，`write=True` 时 viewer 再追加一道只读拒绝。它不做数据库查询，也不实现三层取最低，组织角色只参与 `has_org_permission` 的等级比较演示。

**`mini_weknora/rbac.py · 第 77–103 行`（mini 内核）**

```python
def can_access_kb(ctx: AccessContext, kb: KnowledgeBase) -> bool:
    """判定上下文能否访问知识库。

    规则：
    - owner / admin：全量可访问；
    - contributor：KB 创建人是本人，或 KB 共享给本人；
    - viewer：仅在上述可访问集合内只读（本函数只判可访问，不判读写）。
    """
    if ctx.tenant_role in ("owner", "admin"):
        return True
    if ctx.user_id == kb.creator_id:
        return True
    if ctx.user_id in kb.shared_with:
        return True
    return False


def require_kb_access(ctx: AccessContext, kb: KnowledgeBase, write: bool = False) -> None:
    """访问知识库的强校验；write=True 时 viewer 不可写。"""
    if not can_access_kb(ctx, kb):
        raise PermissionDeniedError(
            f"permission denied: user {ctx.user_id} cannot access kb {kb.id}"
        )
    if write and ctx.tenant_role == "viewer":
        raise PermissionDeniedError(
            f"permission denied: role viewer is read-only on kb {kb.id}"
        )
```

仓储层的隔离由谓词完成：`get_kb` 先按 id 取行，行不存在或 `tenant_id` 不匹配都抛同一个 `NotFoundError`，文案固定为 `kb {kb_id} not found`；`get_member` 同构，文案为 `member of user {user_id} in tenant {tenant_id} not found`。这一口径与真实侧一致：跨租户探测不返回「无权访问」，避免调用方枚举存在的资源。共享名单挂在知识库行的 `shared_with` 上，`share_kb` 把用户追加进去后，访问判定再命中共享分支。

### 四、动手验证

对应 demo 为 `demos/demo_20_multitenant_rbac.py`，快照为 `outputs/expected/demo_20_multitenant_rbac.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_20_multitenant_rbac
```

快照实测要点：两个租户 `tenant-a` 与 `tenant-b`，主租户配齐 owner/admin/contributor/viewer 四级用户；角色等级表租户侧为 `{"admin": 30, "contributor": 20, "owner": 40, "viewer": 10}`，组织侧为 `{"admin": 3, "editor": 2, "viewer": 1}`。

| 场景 | 快照实测结果 | 边界与说明 |
| --- | --- | --- |
| owner 访问受控知识库 | `{"can_access": true, "org_level": 3, "tenant_level": 40}` | owner/admin 分支全量放行 |
| admin 访问 | `{"can_access": true, "org_level": 2, "tenant_level": 30}` | admin 全量可访问 |
| contributor 访问 | `{"can_access": true, "org_level": 2, "tenant_level": 20}` | 命中创建人分支放行 |
| viewer 访问 | `{"can_access": false, "org_level": 1, "tenant_level": 10}` | 未命中属主或共享名单 |
| 等级比较 | `admin_ge_contributor: true`；`viewer_ge_contributor: false` | 数值达到门槛才为真 |
| 强校验拒绝 | `permission denied: role viewer < required contributor` | `PermissionDeniedError`，文案固定 |
| 组织等级比较 | `org_editor_ge_viewer: true` | editor 等级 2 ≥ viewer 等级 1 |
| 跨租户读知识库 | `NotFoundError: kb kb-1 not found` | 不泄漏存在性 |
| 跨租户读成员 | `NotFoundError: member of user user-3 in tenant tenant-2 not found` | 仓储谓词不匹配 |
| 共享后放行 | `viewer_after_share: true` | 追加进 `shared_with` 后命中共享分支 |

小实验（不改快照）：把 contributor 从知识库创建人移除、也不加入共享名单，再观察其访问判定是否回落为 false；对照真实侧 `MinOrgRole` 的三层取最低，理解 mini 目前只实现了属主与共享两个分支，组织角色封顶尚未落到知识库访问判定里。另可尝试用同名知识库分属两个租户，确认隔离依据是 `tenant_id` 而不是名称。

### 五、自测题与答案

1. 租户四级角色的字符串与等级分别是什么？等级之间为什么留 10 的间隔？
答：owner=40、admin=30、contributor=20、viewer=10；间隔 10 是为将来在两档之间插入中间角色预留空间；未知角色等级按 0 处理，严格低于任何已知角色。证据：`internal/types/tenant_member.go#L18-L48`。

2. 组织三角色与租户角色的分工有何不同？共享授权在真实侧如何封顶？
答：租户角色管租户内部权限，组织角色管跨租户共享知识库；共享授予档位、用户在属主租户内的租户角色、租户侧 RBAC 上限三层经 `MinOrgRole` 取较低者，共享关系不能把用户提升到租户内本不具备的档位。证据：`internal/types/organization.go#L11-L36`、`internal/application/access/kb_shares.go`。

3. `KBAccess` 为什么要把读权限与写权限拆成两个字段？
答：`operationPermission` 与 `Permission` 独立保存，一次只读解析得到的读授权不能被后续流程当成写授权使用，防止读路径铸造写权限。证据：`internal/application/access/knowledgebase.go#L24-L38`。

4. 鉴权上下文缺失租户角色时真实侧兜底到哪一档？为什么？
答：兜底为 Viewer，这是最安全的 fail-closed 值：凡要求高于 Viewer 的操作一律拒绝，而不是按匿名身份放行；RBAC 开关在灰度窗口内可只记日志，翻开后同一路径才开始拒绝。证据：`internal/middleware/rbac.go#L50-L70`。

5. 跨租户访问为什么返回 NotFound 而不是 Forbidden？mini 仓储层用什么文案实现这一口径？
答：返回与「不存在」同形的响应，避免调用方通过错误差异枚举资源是否存在；mini `get_kb` 在行不存在或租户不匹配时统一抛 `NotFoundError: kb {kb_id} not found`，`get_member` 抛 `member of user {user_id} in tenant {tenant_id} not found`。证据：`internal/middleware/rbac.go#L18-L33`、`mini_weknora/store.py#L105-L140`。

## 第 21 章 审计与凭据：租户审计、AES-256-GCM、gRPC TLS

治理平台必须回答「谁在什么时候对什么资源做了什么、结果如何」，这是审计日志的职责；同时平台要把外部系统凭据（模型 API Key、向量库连接串、渠道密钥、数据源令牌）落库存储，不能以明文写入数据库。WeKnora 真实侧审计表是 append-only 结构，单调主键同时作主键与分页游标；凭据对称加密使用 AES-256-GCM，密钥从 `SYSTEM_AES_KEY` 解析，支持原始 32 字节、64 位十六进制与 base64 三种形态，解码后必须正好 32 字节；DocReader gRPC 链路另有令牌与双向 TLS 两层认证，TLS 配置加载失败走 fail-fast，不静默降级到明文。本章讲清审计行结构、结果枚举、密钥校验的失败模式、GCM 信封封装格式，以及 mini 教学封装与真实 AES-GCM 的边界。

### 一、本章目标与前置

读完本章应当能够：列出审计日志行的关键字段（租户、操作者、角色、动作、作用域、目标、结果、请求路径与方法、细节、时间戳）；说明 append-only 表为什么不设 UpdatedAt 与软删列，单调 ID 如何兼作分页游标；背出审计结果枚举 success/accepted/denied/failed/partial/canceled 的语义，区分 accepted（请求已建、后台未到终态）与终态；讲清 `SYSTEM_AES_KEY` 三种合法形态与「未设置允许、设置了解码不出 32 字节则启动致命」的失败模式；描述 GCM 封装里 nonce、密文、认证 tag 与附加数据（AAD）的位置关系，并指出真实侧附加数据传 nil、不参与认证；说明 DocReader 的 `GRPC_AUTH_TOKEN` 与 mTLS 各自的优先级与 fail-fast 口径。

前置知识：第 20 章 RBAC 动作留痕（`rbac.access_denied` 这类审计动作），第 4 章 DocReader gRPC 服务形态。本章假定读者理解 AEAD（带认证的对称加密）、nonce 不可复用、认证 tag 防篡改等基本概念；真实侧加密与审计的具体实现位于 `internal/utils`、`internal/types` 与 `docreader/`。

mini 侧的加密是教学封装：用 HMAC-SHA256 派生 keystream 与 tag，只保留「32 字节密钥 + 随机 nonce + 独立 tag + AAD 参与校验」的契约结构，**不是 AES-256-GCM，不具备真实 AEAD 安全性，不可用于生产**。掩码在真实侧没有跨后端/前端共用的统一函数，属分散实现：后端 `internal/handler/system.go#L213-L218` `maskManagedAPIKey`（≤12 位回 `***`，否则前 7 + `...` + 后 4）；前端 `frontend/src/views/integrations/ApiIntegrationSettings.vue#L1572-L1574` `maskAPIKey`（≤12 位全星，否则前 8 + 8 星 + 后 6），两处分档规则并不一致；mini 采用前后各留若干位的常见惯例，统一函数是否存在仍列为已登记待核项。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 审计动作命名空间 | 点分层级的动作标识，如 `rbac.member_added`、`memory.subject_confirmed`、`kb.created`，前缀区划分业务域 | 真实 `internal/types/audit_log.go` |
| append-only 审计表 | 只追加、不更新、不软删的日志表；单调 ID 兼作主键与分页游标 | 真实 `internal/types/audit_log.go` |
| AuditOutcome | 操作结果枚举：success/accepted/denied/failed/partial/canceled，accepted 表示已排队未到终态 | 真实 `internal/types/audit_log.go` |
| AES-256-GCM | 真实侧凭据对称加密算法：随机 nonce 前置，GCM tag 随密文 base64url 编码，附加数据（AAD）传 nil、不参与认证 | 真实 `internal/utils/crypto.go` |
| SYSTEM_AES_KEY | 凭据加密主密钥环境变量，接受原始 32B / 64 hex / base64，解码后必须正好 32 字节 | 真实 `internal/utils/crypto.go` |
| enc:v1: 前缀 | 密文落库前缀；无前缀按 legacy 明文处理，解密侧据此区分旧数据 | 真实 `internal/utils/crypto.go` |
| fail-fast 启动校验 | 密钥被设置但解码不出 32 字节时，进程在写任何凭据前直接拒绝启动 | 真实 `internal/runtime/startup.go` |
| gRPC mTLS | DocReader 链路双向证书认证；令牌与 TLS 至少满足其一，TLS 配置缺失或加载失败抛异常不降级明文 | 真实 `docreader/auth.py` |
| 凭据掩码 | 响应展示时遮蔽敏感字段；GET 回 `***`，PUT 收到空串或 `***` 视为保留原值 | 真实 `internal/types/secret.go` |

### 三、真实源码逐段讲解

先看审计行结构。真实侧 `AuditLog` 表把「谁、对什么、做了什么、结果如何」拆成职责清晰的列：租户列用于隔离与索引，操作者用户 ID 与角色留痕，动作用点分字符串，作用域类型与目标类型/ID 定位被操作对象，请求路径与方法记录来源，结果枚举与 JSON 细节记录判定过程，时间戳落库。注释明确这张表只追加：没有 UpdatedAt 列，也没有软删标记列；单调递增的主键同时作为「按最新在前翻页」的游标，查询形如 `WHERE id < AfterID ORDER BY id DESC`。

**`internal/types/audit_log.go · 第 225–250 行`（真实源码）**

```go
// source/target ids, aggregate counts, and operation-specific mode/attempt.
//
// Rows are append-only — no UpdatedAt, no soft-delete column. The
// monotonic ID acts as both primary key and pagination cursor (newest-
// first is `WHERE id < AfterID ORDER BY id DESC`).
type AuditLog struct {
	ID            uint64       `json:"id"             gorm:"primaryKey;autoIncrement;index:idx_audit_logs_tenant_scope_desc,priority:4,sort:desc" extensions:"x-agent=event_id"`
	TenantID      uint64       `json:"tenant_id"      gorm:"not null;index:idx_audit_logs_tenant_id_desc,priority:1;index:idx_audit_logs_tenant_action,priority:1;index:idx_audit_logs_tenant_scope_desc,priority:1"`
	ActorUserID   string       `json:"actor_user_id"  gorm:"type:varchar(64);default:'';index:idx_audit_logs_actor"`
	ActorRole     string       `json:"actor_role"     gorm:"type:varchar(32);default:''" extensions:"x-agent"`
	Action        AuditAction  `json:"action"         gorm:"type:varchar(64);not null;index:idx_audit_logs_tenant_action,priority:2" extensions:"x-agent"`
	ScopeType     string       `json:"scope_type"     gorm:"type:varchar(32);default:'';index:idx_audit_logs_tenant_scope_desc,priority:2"`
	ScopeID       string       `json:"scope_id"       gorm:"type:varchar(64);default:'';index:idx_audit_logs_tenant_scope_desc,priority:3"`
	TargetType    string       `json:"target_type"    gorm:"type:varchar(32);default:''" extensions:"x-agent"`
	TargetID      string       `json:"target_id"      gorm:"type:varchar(64);default:''"`
	TargetUserID  string       `json:"target_user_id" gorm:"type:varchar(36);default:''"`
	RequestPath   string       `json:"request_path"   gorm:"type:varchar(512);default:''"`
	RequestMethod string       `json:"request_method" gorm:"type:varchar(16);default:''"`
	Outcome       AuditOutcome `json:"outcome"        gorm:"type:varchar(16);default:success" extensions:"x-agent"`
	Details       JSON         `json:"details"        gorm:"type:jsonb;default:'{}'" extensions:"x-agent,x-agent-keys=title|trigger|via|processing_status"`
	CreatedAt     time.Time    `json:"created_at"     gorm:"index:idx_audit_logs_tenant_id_desc,priority:2,sort:desc" extensions:"x-agent"`
}

// TableName pins the table name even if a future GORM convention
// pluralisation refactor would otherwise rename it.
func (AuditLog) TableName() string { return "audit_logs" }
```

审计动作按业务域用点分层级：记忆域有 subjects_listed、subject_inspected、item_confirmed、item_rejected、subject_cleared、subject_settings_updated；RBAC 域有 member_added、member_removed、member_role_changed、member_left、access_denied、invitation_sent。其中 `rbac.access_denied` 带一分钟滑动去重，防止探测型刷请求把审计表打满。结果枚举里 `accepted` 值得单独强调：持久化请求已经建立、后台处理尚未到终态，界面上不能把排队中的操作展示成已完成；`partial` 表示部分成功，`canceled` 表示被取消。

凭据加密的第一步是密钥解析。`GetAESKey` 读环境变量 `SYSTEM_AES_KEY`，空串直接返回 nil（对应全新安装、有意不启用静态加密的场景）；非空时按顺序尝试：长度正好 32 按原始字节采用，长度 64 且全十六进制按 hex 解码，再依次尝试标准 base64、原始标准 base64、URL base64、原始 URL base64；任何一条路径解码后正好 32 字节才采用，全部失败返回 nil。

**`internal/utils/crypto.go · 第 32–56 行`（真实源码）**

```go
func GetAESKey() []byte {
	raw := os.Getenv("SYSTEM_AES_KEY")
	if raw == "" {
		return nil
	}
	if len(raw) == 32 {
		return []byte(raw)
	}
	if len(raw) == 64 {
		if decoded, err := hex.DecodeString(raw); err == nil && len(decoded) == 32 {
			return decoded
		}
	}
	for _, decode := range []func(string) ([]byte, error){
		base64.StdEncoding.DecodeString,
		base64.RawStdEncoding.DecodeString,
		base64.URLEncoding.DecodeString,
		base64.RawURLEncoding.DecodeString,
	} {
		if decoded, err := decode(raw); err == nil && len(decoded) == 32 {
			return decoded
		}
	}
	return nil
}
```

启动校验把「设了密钥但不可用」判为致命：`ValidateStartupEnv` 在进程启动早期、写任何凭据之前执行，只要环境变量非空而 `GetAESKey()` 返回 nil，就直接返回致命错误，拒绝以明文写凭据；错误信息里给出三种合法密钥形态（原始 32 字节、`openssl rand -hex 16` 生成的 32 字符十六进制、64 字符 hex、32 字节的 base64）。旧变量 `TENANT_AES_KEY`、`CRYPTO_MASTER_KEY`、`CRYPTO_SALT` 已废弃不再读取。空密钥场景是被允许的：全新安装或有意不用静态加密时，解密路径对无前缀的 legacy 明文原样返回。

封装格式上，真实侧 `sealAESGCM` 先由 AES 新建分组密码，再构造 GCM 实例，用密码学随机数生成 nonce（长度取 GCM 实例的 NonceSize），`Seal` 输出密文与 tag 的组合，nonce 前置拼接后整体 base64url 编码，前面加 `enc:v1:` 前缀。解密时先认前缀：无前缀按 legacy 明文返回；有前缀但密钥缺失或长度错误，热路径抛 `ErrEncryptedDataMissingKey`  loud fail；GORM Scan 的宽松版本在坏一行时不拖垮整表加载。

凭据在响应层的口径由 `internal/types/secret.go` 约束：固定占位符 `***` 表示已遮蔽，`IsRedactedOrEmpty` 判定空串或占位符，`PreserveIfRedacted` 在 PUT 收到遮蔽值或空串时保留原值——也就是说前端拿不到明文密钥，回传时填回 `***` 或空串都不会覆盖已有凭据。这条回环规则与审计层互补：审计行只记动作与结果，不复制凭据明文；任何响应透出的密钥字段都必须先经过遮蔽。

审计动作按业务域插件化扩展：新领域接入时新增自己的点分前缀，不会与既有命名空间冲突。结果枚举的六个取值各自对应不同的界面状态：`success` 终态成功，`accepted` 已建排队，`denied` 被策略拒绝，`failed` 执行失败，`partial` 部分成功，`canceled` 被取消；把 accepted 误展示成已完成，是治理界面上最常见的状态失真。解密侧的 legacy 兼容是迁移口径：历史上未落前缀的旧数据按明文原样返回，新写入一律带 `enc:v1:` 前缀；一旦启用密钥，旧明文凭据在下次回写时才会被加密，不会在启动时批量重算。

DocReader 的令牌文件在 Compose 侧生成：初始化脚本写出 32 字节十六进制令牌，文件权限置 0444，Go 主服务与 Python 解析服务两个消费者以不同 UID 只读挂载，令牌不出现在环境变量列表里。Go 侧 DocReaderConfig 只持 Addr 与 Transport，认证细节封装在连接层；Python 侧 `GRPC_AUTH_TOKEN` 显式令牌优先，未给令牌时要求令牌或双向 TLS 满足其一，证书加载失败直接 fail-fast。

DocReader 链路是另一条认证面：Go 主服务通过 gRPC 调用 Python 解析服务，`GRPC_AUTH_TOKEN` 显式令牌优先；未显式给令牌时，默认要求令牌或双向 TLS 满足其一。`GRPC_TLS_ENABLED=true` 时证书、私钥、CA 任一缺失或加载失败，模块直接抛异常触发 fail-fast，避免静默降级到明文；mTLS 是否要求客户端证书可显式设置，未设置时按 CA 是否存在自动判断。Compose 侧令牌文件为 32 字节十六进制、权限 0444，两个消费者以不同 UID 只读挂载。

mini 侧的审计日志是只追加的内存列表：`AuditLogger.log` 生成递增序号 ID，记录租户、操作者、动作、资源、细节与结果，`list(tenant_id)` 按租户过滤。序号单调递增、不落 UpdatedAt 列的设计与真实审计表一致；mini 没有滑动去重，也没有保留天数清理，拒绝事件逐条落表。

加密封装在 mini 侧只复刻密钥长度、nonce、认证 tag 与封装前缀这组契约：`enc:v1:` 前缀、固定长度 nonce、随密文保存的 tag；算法本体是教学封装，不能当作生产 AEAD。演示里构造一条凭据、封装、解封装、校验篡改，密钥与 AAD 任一不符都在 tag 校验处失败；掩码规则只服务展示场景，不参与鉴权决策。

**`mini_weknora/governance.py · 第 24–55 行`（mini 内核）**

```python
class AuditLogger:
    """租户审计日志：只追加，按租户读取。"""

    def __init__(self) -> None:
        self._records: List[AuditRecord] = []
        self._seq = 0

    def log(
        self,
        tenant_id: str,
        actor: str,
        action: str,
        resource: str,
        detail: Optional[Dict[str, Any]] = None,
        result: str = "success",
    ) -> AuditRecord:
        self._seq += 1
        record = AuditRecord(
            id=f"audit-{self._seq}",
            tenant_id=tenant_id,
            actor=actor,
            action=action,
            resource=resource,
            detail=dict(detail or {}),
            result=result,
            created_seq=self._seq,
        )
        self._records.append(record)
        return record

    def list(self, tenant_id: str) -> List[AuditRecord]:
        return [r for r in self._records if r.tenant_id == tenant_id]
```

mini 密钥校验与真实侧同形：原始 32 字节、64 位 hex、标准/原始/URL base64 依次尝试，解码不到 32 字节抛 `ValidationError`，文案为 `system key must decode to 32 bytes (raw / 64 hex / base64), got N chars`。

**`mini_weknora/crypto.py · 第 40–73 行`（mini 内核）**

```python
def validate_system_key(hex_or_b64: str) -> bytes:
    """把 ``SYSTEM_AES_KEY`` 解码为恰好 32 字节的密钥。

    支持顺序与真实侧一致：原始 32 字节字符串 → 64 hex → 标准/原始/URL base64。
    任何形式都解码不到 32 字节时抛 :class:`ValidationError`。
    """
    if hex_or_b64 is None:
        raise ValidationError("system key is empty")
    raw = str(hex_or_b64)
    if len(raw) == SYSTEM_KEY_BYTES:
        return raw.encode("utf-8")
    if len(raw) == 64 and re.fullmatch(r"[0-9a-fA-F]{64}", raw):
        try:
            decoded = bytes.fromhex(raw)
        except ValueError as exc:
            raise ValidationError(f"system key hex decode failed: {exc}") from exc
        if len(decoded) == SYSTEM_KEY_BYTES:
            return decoded
    for decoder in (
        base64.b64decode,
        base64.b64decode,
        base64.urlsafe_b64decode,
        base64.urlsafe_b64decode,
    ):
        try:
            decoded = decoder(raw)
            if len(decoded) == SYSTEM_KEY_BYTES:
                return decoded
        except ValueError:
            continue
    raise ValidationError(
        "system key must decode to 32 bytes (raw / 64 hex / base64), "
        f"got {len(raw)} chars"
    )
```

封装盒 `CredentialBox` 的 `seal` 返回 nonce、密文、tag 三段字典，`open` 先按常量时间比较校验 tag，AAD 不匹配即抛 `credential tag verification failed: wrong key or aad`，校验通过后才解异或流。需要再次强调：mini 的 keystream 是 SHA256 计数器块、tag 是 HMAC-SHA256 截断，仅用于讲清信封结构；真实侧 GCM 的 nonce 随机性、tag 长度与认证强度都由 Go 标准库密码学原语保证。掩码函数按长度分档：不少于 8 位留前 4 加星加后 4，5–7 位只留后 4，不足 5 位全星。授权签名 `sign_grant`/`verify_grant` 用 HMAC-SHA256 加 base64url，对齐真实侧 Agent grant 的签名校验语义，比较走常量时间函数。

### 四、动手验证

对应 demo 为 `demos/demo_21_audit_crypto.py`，快照为 `outputs/expected/demo_21_audit_crypto.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_21_audit_crypto
```

快照实测要点：审计记录按租户隔离读取；64 个零字符 hex 解码出恰好 32 字节密钥；教学封装 seal/open 往返一致，AAD 不符被 tag 校验拒绝；掩码按长度分档；授权签名验签通过、篡改载荷验签失败。

| 场景 | 快照实测结果 | 边界与说明 |
| --- | --- | --- |
| 审计记录 | `audit-1` `kb.created` user-3 success；`audit-2` `rbac.access_denied` user-4 denied | 第三条落租户 B，租户 A 列表不可见 |
| 密钥校验 | `key_bytes: 32`；`bad_key` `system key must decode to 32 bytes (raw / 64 hex / base64), got 13 chars` | 13 字符串三种形态均解码失败 |
| AEAD 往返 | `roundtrip: true`；`wrong_aad` `credential tag verification failed: wrong key or aad` | AAD 参与 tag 计算，不进入密文 |
| 掩码 | `mask_long: "sk-1****cdef"`；`mask_short: "***"` | 长串留前 4 后 4，3 字符全星 |
| 授权签名 | `verify_ok: true`；`verify_tampered: false` | 载荷改为 agent-2 后签名不匹配 |

小实验（不改快照）：把 `CredentialBox` 实例的密钥换成另一个 32 字节串，再尝试 open 旧 token，观察 tag 校验是否同样失败；对照真实侧 `ErrEncryptedDataMissingKey`，理解密钥轮换后旧密文在 mini 教学封装里没有兼容路径。另可把审计记录的 `result` 改成 `denied` 落库，确认审计列表原样保留结果枚举值。

### 五、自测题与答案

1. 审计表为什么不设 UpdatedAt 与软删列？单调 ID 在这里承担什么职责？
答：审计是 append-only 事件流，行一旦落库不可改不可删；单调递增主键同时作主键与按最新在前翻页的游标，查询用 `WHERE id < AfterID ORDER BY id DESC`。证据：`internal/types/audit_log.go#L225-L250`。

2. `AuditOutcome` 中 `accepted` 与 `success` 的区别是什么？
答：`accepted` 表示持久化请求已建立、后台处理尚未到终态，界面不得展示成已完成；`success` 是操作终态成功；其余还有 denied/failed/partial/canceled。证据：`internal/types/audit_log.go#L210-L219`。

3. `SYSTEM_AES_KEY` 有哪三种合法形态？空密钥与非法密钥的处理分别是什么？
答：原始 32 字节字符串、64 字符 hex 编码、32 字节的标准/原始/URL base64 编码；空串允许（全新安装可不启用静态加密），设置了解码不出 32 字节则启动致命，拒绝在写凭据前继续运行。证据：`internal/utils/crypto.go#L32-L56`、`internal/runtime/startup.go#L183-L192`。

4. 真实侧 GCM 封装里 nonce、密文、tag 是如何落库的？前缀起什么作用？
答：随机 nonce 前置，与 GCM Seal 输出的密文加 tag 拼接后 base64url 编码，整体加 `enc:v1:` 前缀；解密侧按前缀区分 legacy 明文与加密数据，无前缀原样返回。证据：`internal/utils/crypto.go#L16-L17`、`internal/utils/crypto.go#L81-L99`。

5. mini 的 `CredentialBox` 与真实 AES-256-GCM 差别在哪？哪些契约被保留了下来？
答：mini 用 HMAC-SHA256 派生 keystream 与 tag，不是 AES-GCM，不可用于生产；保留的契约是 32 字节密钥、随机 nonce、独立 tag、AAD 参与校验、tag 失败拒绝、常量时间比较。证据：`mini_weknora/crypto.py#L76-L140`、`_work/KERNEL_NOTES.md` 第 3 节。

## 第 22 章 异步与可观测：asynq 队列、任务状态、Langfuse

摄取、摘要、问题生成、图谱抽取、记忆蒸馏、数据源同步这些工作都不能阻塞 HTTP 请求：上传即返回任务句柄，worker 异步认领、执行、续租、结算。真实侧以 asynq 作为调度框架，按六个工作池硬隔离并发，队列与任务类型登记在同一份注册表；可观测体系在 OTLP/HTTP 之上对接 Langfuse/LiteFuse，把模型生成与周围的 Agent、HTTP、asynq span 串成一条 trace，链路上下文经 traceparent 跨副本传播。用量计量按租户、模型、类型累计 token 与调用次数；审计保留清理是独立后台 goroutine，不挂在 cron 或队列体系里。本章讲清工作池与队列的对应关系、任务类型命名、跨副本 trace 传播、用量计量口径，以及 mini 内存队列与本地 span 树的对应位置。

### 一、本章目标与前置

读完本章应当能够：列出六个工作池 core/postprocess/enrichment/maintenance/shared/wiki 及其默认并发（8/2/12/4/6/8）；说明 shared 池如何借调 core 与 enrichment 的空闲容量；背出队列清单，并指出维护队列常量 `QueueMaintenance` 的物理 Redis 名保留旧值 `"low"`、归属工作池名 `WorkerPoolMaintenance` 为 `"maintenance"` 的兼容原因；讲清任务类型命名「域:动作」的约定与载荷自带租户/主体作用域的原因；说明 Langfuse 集成是 opt-in，默认关闭时所有公开入口是廉价 no-op；描述 traceparent 如何从 HTTP 根 span 注入 asynq 载荷、worker 侧重新提取成同一 trace 的子节点；区分内存流状态与 Redis 流状态两种部署形态的选择条件。

前置知识：第 3 章上传与异步链路的五阶段管线、第 21 章审计留痕。本章假定读者知道消息队列中认领、续租、重试、死信、租约过期回收等概念，也理解 OpenTelemetry span 与 traceparent 的基本传播模型。

多副本运行下，队列与观测都必须不依赖单机内存：任务状态存 Redis，trace 上下文随任务载荷跨副本传递，用量汇总按租户与模型在后端累计；如果用内存实现，副本重启或扩容后任务与用量都会丢失，这是选型时要先排除的反模式。

任务状态在真实侧还有一条评测与流水线旁路：评测任务、Wiki 维护、记忆蒸馏等后台动作各自有状态机，失败重试受同一套 MaxRetry 与总预算约束；状态从 pending 到 processing、success、dead 的流转不跨队列共享，worker 认领后持有的租约是并发安全的关键。

mini 侧队列是内存 dict 加可注入时钟：claim/heartbeat/ack/fail/reclaim_expired 构成状态机，重试到上限进 dead；Tracer 是内存 span 树，UsageMeter 在内存累计用量，`langfuse_export` 只生成本地 dict 结构不外发。它们是契约与状态机的可运行镜像，没有网络 broker、没有持久化、没有退避序列。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 工作池 | 独立 asynq.Server 的并发隔离单元，六个池各自默认并发上限，互不抢占 | 真实 `internal/types/task.go` |
| Queue | asynq 投递队列，挂在某个工作池上并带权重；维护队列物理键名兼容旧值 low | 真实 `internal/types/task.go` |
| 任务类型 | 「域:动作」字符串，如 `document:process`、`wiki:ingest`、`memory:extract`，载荷自带租户与主体作用域 | 真实 `internal/types/task.go` |
| asynq | 基于 Redis 的 Go 异步任务框架，承载入队、重试、超时、租约与并发控制 | 真实 `internal/application/service` |
| Langfuse/LiteFuse | LLM 观测后端；经 OTLP/HTTP 上报 chat/embedding/rerank/VLM/ASR 生成与周边 span | 真实 `internal/tracing/langfuse` |
| traceparent | W3C trace 上下文载体；HTTP 根 span 注入队列载荷，worker 重新提取拼到同一 trace | 真实 `internal/tracing/langfuse/asynq.go` |
| 用量计量 | 按租户、模型、模型类型累计 token 与调用次数，用于成本归集与配额 | mini `mini_weknora/governance.py` |
| 流状态管理器 | 流式输出与 live-run 状态的存储后端；memory 为进程内，redis 跨副本共享 | 真实 `internal/stream/factory.go` |
| 审计保留清理 | 独立 Ticker 后台 goroutine，按保留天数清理过期审计行；非正值配置表示有意关闭 | 真实 `internal/application/service/audit_log_retention.go` |

### 三、真实源码逐段讲解

先看工作池与并发登记。真实侧六个池常量与默认并发写在类型文件里：core 8、postprocess 2、enrichment 12、maintenance 4、shared 6、wiki 8。注释说明 shared 是弹性池：可以消费 core 与 enrichment 队列，这两个阶段的空闲容量可以被借调，同时不牺牲各专用池的保底并发；上游默认并发合计是 core、postprocess、enrichment、maintenance、shared 五个池默认值之和。

**`internal/types/task.go · 第 7–26 行`（真实源码）**

```go
	WorkerPoolCore        = "core"
	WorkerPoolPostProcess = "postprocess"
	WorkerPoolEnrichment  = "enrichment"
	WorkerPoolMaintenance = "maintenance"
	WorkerPoolShared      = "shared"
	WorkerPoolWiki        = "wiki"

	// Upstream defaults are explicit guarantees plus an elastic pool. The
	// shared pool may consume core and enrichment queues, so idle capacity in
	// either stage can be borrowed without sacrificing the dedicated minimums.
	DefaultCoreWorkerConcurrency        = 8
	DefaultPostProcessWorkerConcurrency = 2
	DefaultEnrichmentWorkerConcurrency  = 12
	DefaultMaintenanceWorkerConcurrency = 4
	DefaultSharedWorkerConcurrency      = 6
	DefaultWikiWorkerConcurrency        = 8
	DefaultUpstreamWorkerConcurrency    = DefaultCoreWorkerConcurrency +
		DefaultPostProcessWorkerConcurrency + DefaultEnrichmentWorkerConcurrency +
		DefaultMaintenanceWorkerConcurrency + DefaultSharedWorkerConcurrency
)
```

队列与任务类型在同一份注册表内定义。`QueueDefinition` 携带队列名、所属池、权重、共享权重与任务类型清单，工作池服务器与运行时检视都消费这一份注册表，避免调度权重与实际配置漂移。队列清单里 `QueueMaintenance` 常量名是业务语义命名，但物理 Redis 名仍是旧值 `"low"`（归属工作池 `WorkerPoolMaintenance = "maintenance"`），这是为了滚动部署期间旧版本入队的任务仍可被消费；`QueueMemory` 承载防抖后的长期记忆蒸馏，挂在 enrichment 池，因为它是无人等待结果的后台 LLM 调用。任务类型共 23 个，命名一律「域:动作」，如 `chunk:extract`、`document:process`、`faq:import`、`question:generation`、`summary:generation`、`knowledge:post_process`、`datasource:sync`、`wiki:ingest`、`wiki:finalize`、`memory:extract`。载荷必须自带租户与主体作用域，因为 asynq 与 Lite 执行器都是从裸上下文启动，不能依赖进程内会话状态。

任务入队选项携带队列、超时与重试预算：主文档任务默认最大重试 3 次，单文档处理总预算 2 小时；DocReader RPC 单独设 30 分钟上限，防止 hung 解析服务烧穿整个任务预算；postprocess 队列独立 30 分钟超时。重试计数在 asynq 上下文里读取，Lite 执行器不提供这一计数时由注入的 TaskRetryMetadata 兜底；知识记录已不存在时 worker 直接 ack 丢弃，保证幂等。状态机上，摄取任务经历 pending、processing、completed、failed，mini 另把 retrying 与 dead 显式建模；真实侧死信由仓储层维护，超限任务不再自动重入队。

**`internal/types/task.go · 第 31–47 行`（真实源码）**

```go
const (
	QueueDefault = "default"
	// QueueChatAttachment carries session-scoped chat attachment parsing. It
	// lives in the core pool but with a higher weight than QueueDefault so
	// interactive chat uploads are not starved by knowledge-base batch imports.
	QueueChatAttachment = "chat_attachment"
	QueuePostProcess    = "postprocess"
	QueueSummary        = "summary"
	QueueMultimodal     = "multimodal"
	QueueGraph          = "graph"
	QueueQuestion       = "question"
	QueueSync           = "sync"
	QueueMaintenance    = "low"
	QueueWiki           = "wiki"
	// QueueMemory carries debounced long-term memory distillation. It sits in
	// the enrichment pool because it is a background LLM call whose latency
	// nobody is waiting on.
```

可观测体系的入口是 Langfuse 客户端包。它构建在 OpenTelemetry Go SDK 之上，记录 chat、embedding、rerank、VLM、ASR 五类生成，以及周围的 Agent、HTTP、asynq span，以 OTLP/HTTP 上报到 Langfuse v3+ 或 LiteFuse 后端的 `/api/public/otel/v1/traces`。

**`internal/tracing/langfuse/config.go · 第 1–12 行`（真实源码）**

```go
// Package langfuse implements WeKnora's Langfuse/LiteFuse LLM tracing client on
// top of the OpenTelemetry Go SDK. It records chat/embedding/rerank/VLM/ASR
// generations plus the surrounding agent/HTTP/asynq spans as OTLP/HTTP spans
// to a Langfuse v3+ or LiteFuse backend (POST /api/public/otel/v1/traces).
//
// The integration is fully opt-in: when disabled (the default), every public
// entry point is a cheap no-op, so callers can wire them unconditionally. A
// W3C traceparent propagated from upstream callers (e.g. sop3) is inherited so
// WeKnora's trace shares the upstream trace id — correlating runs across
// services in the LiteFuse UI.
package langfuse

```

关键取舍是 fully opt-in：默认关闭时每个公开入口都是廉价 no-op，调用方可以无条件接线；上游传入的 W3C traceparent 会被继承，使 WeKnora 的 trace 与上游服务共享 trace id，便于在观测界面跨服务串联。配置全部走环境变量：`LANGFUSE_HOST`、`PUBLIC_KEY`、`SECRET_KEY`、`ENABLED`、`RELEASE`、`ENVIRONMENT`、`FLUSH_AT`、`FLUSH_INTERVAL`。

跨副本传播靠 asynq 载荷注入。`InjectTracing` 从当前活跃 OTel span 用 propagator 产出 traceparent，写进任务载荷；worker 侧在消费时重新提取，使 worker 端 span 成为同一 trace 的子节点，于是 LiteFuse 界面上 HTTP 请求与异步处理是拼在一起的一棵树；没有 traceparent 时 worker 另起一条 trace。中间件 `AsynqMiddleware` 挂在 asynq 任务链上完成这段传播。即使可选追踪关闭，模型归属等归因信息仍照常传播。

可观测的另一半是用量计量：真实侧按租户、模型、模型类型累计 token 与调用次数，作为成本归集、配额限制与账单核对的依据；慢任务与失败任务再回灌审计与任务状态体系，形成「链路可串、成本可算、失败可查」的闭环。配置项全走 env：`LANGFUSE_HOST`、`PUBLIC_KEY`、`SECRET_KEY`、`ENABLED`、`RELEASE`、`ENVIRONMENT`、`FLUSH_AT`、`FLUSH_INTERVAL`，刷新批次与刷写间隔都可调整。评测任务的状态机另成体系：pending/running/success/failed 四态，注意类型名在历史代码里拼写为 `EvaluationStatue`，是遗留命名而非笔误；评测结果详情在真实侧落进程内内存 map，进程重启后历史结果取不到，这一限制在评测章节展开。

流状态后端的选择在 `internal/stream/factory.go`：显式 `STREAM_MANAGER_TYPE=memory` 强制进程内内存管理器；显式 `redis` 走 Redis 管理器；未设置时，只要配置了 Redis 地址就自动选 Redis，避免多副本部署静默回退到进程内内存流。Redis 模式下流与 live-run 键带 TTL（默认 1 小时），直播过程中追加事件、读取事件、转向写入都会续期，长任务不会被误判为空闲。

审计保留清理与异步队列体系分离：`AuditLogRetentionRunner` 是一个自包含的后台 goroutine，每天扫一次审计表，删除超过 `retentionDays` 的行；它不用 robfig/cron，也不用 asynq，因为保留清理没有墙钟对齐要求；保留天数非正值时 Start 为 no-op，表示有意关闭保留策略。

mini 侧队列把上面的状态机落成可运行最小实现：`TaskQueue` 持有任务 dict、最大重试、租约时长与可注入时钟，enqueue 生成递增 task id，claim 按优先级与 id 排序领取，heartbeat 续租，ack 落完成，fail 累加重试计数、达到上限置 dead，reclaim_expired 回收租约过期的 processing 任务回 pending。

**`mini_weknora/tasks.py · 第 76–118 行`（mini 内核）**

```python
    def claim(self, worker: str) -> Optional[Dict[str, Any]]:
        pending = [t for t in self._tasks.values() if t["status"] == "pending"]
        pending.sort(key=lambda t: (-t["priority"], t["id"]))
        if not pending:
            return None
        task = pending[0]
        task["status"] = "processing"
        task["leased_by"] = worker
        task["lease_expires"] = self._now() + self.lease_seconds
        return dict(task)

    def heartbeat(self, task_id: str) -> None:
        task = self._get(task_id)
        if task["status"] != "processing":
            raise NotFoundError(f"task {task_id} is not processing")
        task["lease_expires"] = self._now() + self.lease_seconds

    def ack(self, task_id: str) -> None:
        task = self._get(task_id)
        task["status"] = "completed"
        task["leased_by"] = ""

    def fail(self, task_id: str, error: str) -> None:
        task = self._get(task_id)
        task["retry"] += 1
        task["error"] = error
        if task["retry"] >= self.max_retry:
            task["status"] = "dead"
        else:
            task["status"] = "retrying"
            task["leased_by"] = ""
            task["lease_expires"] = 0

    def reclaim_expired(self) -> List[str]:
        """回收租约过期的 processing 任务，回到 pending。返回被回收的 task id。"""
        now = self._now()
        reclaimed: List[str] = []
        for task in self._tasks.values():
            if task["status"] == "processing" and task["lease_expires"] < now:
                task["status"] = "pending"
                task["leased_by"] = ""
                reclaimed.append(task["id"])
        return reclaimed
```

观测部分，`Tracer` 用上下文管理器维护 span 树：进入 span 时取栈顶为父 span，退出时弹栈，异常置 error 状态；`UsageMeter` 以 `(tenant, model, kind)` 为键累计 token 与调用次数，summary 按排序后的行输出；`langfuse_export` 取根 span 生成一条 trace 字典，spans 附在其后，字段对齐概念而非 Langfuse SDK 结构。mini 的时钟与序号都是确定性序数：span_id 按进入顺序递增，token 与调用次数在内存 dict 内累加，重启后清空；这与真实侧 asynq 持久化、Redis 共享与 OTLP 上报形成明确分界——demo 能跑通状态机与数据结构，但不产生跨副本链路与外部观测记录。

**`mini_weknora/governance.py · 第 68–105 行`（mini 内核）**

```python
class Tracer:
    """内存链路追踪器：span 树，支持上下文管理器。"""

    def __init__(self) -> None:
        self._spans: List[_Span] = []
        self._next_id = 0
        self._stack: List[int] = []

    @contextmanager
    def start_span(self, name: str, **attrs: Any) -> Iterator[_Span]:
        self._next_id += 1
        parent = self._stack[-1] if self._stack else None
        span = _Span(name=name, span_id=self._next_id, parent_id=parent, attrs=dict(attrs))
        self._spans.append(span)
        if parent is not None:
            self._spans[parent - 1].children.append(span.span_id)
        self._stack.append(span.span_id)
        try:
            yield span
        except Exception:
            span.status = "error"
            raise
        finally:
            self._stack.pop()

    def export(self) -> List[Dict[str, Any]]:
        """导出 span 列表（字典形式，确定性顺序）。"""
        return [
            {
                "span_id": s.span_id,
                "parent_id": s.parent_id,
                "name": s.name,
                "attrs": dict(s.attrs),
                "children": list(s.children),
                "status": s.status,
            }
            for s in self._spans
        ]
```

队列与观测的对应关系值得再强调一层：真实侧每个任务类型挂在固定队列、固定池上，worker 的并发上限由池决定；mini 队列只有一个内存 dict，没有池与权重概念，`max_retry` 与 `lease_seconds` 在构造时给定。任务载荷自带租户与主体作用域这一约束，在 mini 里体现在 payload dict 与审计记录的 tenant_id 字段上；真实侧如果载荷丢失作用域，worker 无法在裸上下文里推断出归属，任务只能拒绝执行。用量计量在真实侧还与配额、成本归集联动：token 按模型类型拆分，chat 与 embedding 分别统计，超出配额时进入拒绝或限流分支；mini 只做累加，不做配额判定。

### 四、动手验证

对应 demo 为 `demos/demo_22_async_observability.py`，快照为 `outputs/expected/demo_22_async_observability.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_22_async_observability
```

快照实测要点：租约过期任务被回收回 pending；失败三次达到 max_retry 进 dead；三层 span 树父子嵌套；用量按租户/模型/类型累计；审计留痕与 Langfuse 风格本地导出一并打印。

| 场景 | 快照实测结果 | 边界与说明 |
| --- | --- | --- |
| 租约回收 | `reclaimed: ["task-1"]`；任务 `{"leased_by": "", "retry": 0, "status": "pending"}` | 时钟推进到租约之外，回收后清空持有方 |
| 重试进死信 | `dead_task: {"error": "parse timeout", "retry": 3, "status": "dead"}` | 连续三次 fail，达到 max_retry=3 |
| span 树 | 根 `rag-turn`（tenant=tenant-a）→ `retrieve` → `rerank`；`span_count: 3` | 父子 span_id 与 children 指针闭合 |
| 用量汇总 | tenant-a/scripted-1/chat 200 tokens calls 2；tenant-b/hash-1/embedding 64 tokens calls 1；`total_tokens: 264` | 同键累加，跨键分列 |
| 审计与导出 | 审计 `ingest.task_failed` worker-1 failure；导出 `trace-1` 含三条 span | 本地 dict 结构，不外发 |

小实验（不改快照）：把 `max_retry` 改成 2 再跑三次 fail，观察 dead 阈值随之变化；在 Tracer 里再嵌套一层 span，确认 children 指针自动挂到最近父 span。对照真实侧 asynq 的退避序列与 Redis 持久化，mini 目前没有指数退避与死信回查 API。

### 五、自测题与答案

1. 六个工作池及默认并发分别是多少？shared 池的弹性语义是什么？
答：core 8、postprocess 2、enrichment 12、maintenance 4、shared 6、wiki 8；shared 可借调 core 与 enrichment 的空闲容量，同时不牺牲专用池保底并发。证据：`internal/types/task.go#L7-L26`。

2. 维护队列的常量名与物理 Redis 键名为什么不一致？
答：队列常量 `QueueMaintenance` 物理值为旧名 `"low"`，新代码引用常量而非字面量；`"maintenance"` 只是其所属工作池常量 `WorkerPoolMaintenance` 的值。物理键名保留 `"low"` 是为了兼容滚动部署期间旧版本入队的任务仍可被新 worker 消费。证据：`internal/types/task.go#L31-L47`。

3. Langfuse 集成在什么条件下工作？关闭时调用方为什么可以无条件接线？
答：集成 fully opt-in，默认关闭时所有公开入口是廉价 no-op，因此调用方可以无条件接线；开启后经 OTLP/HTTP 上报五类模型生成与 Agent/HTTP/asynq span，配置全部走 env。证据：`internal/tracing/langfuse/config.go#L1-L12`。

4. traceparent 如何跨 HTTP 与 asynq 副本传播？
答：HTTP 根 span 用 propagator 产出 traceparent 注入 asynq 载荷，worker 消费时重新提取，worker 端 span 成为同一 trace 的子节点；无 traceparent 时 worker 另起 trace。证据：`internal/tracing/langfuse/asynq.go#L18-L26`。

5. 流状态后端在真实侧如何选择？Redis 模式下 live-run 键的 TTL 如何续期？
答：显式 `STREAM_MANAGER_TYPE=memory` 强制内存，显式 `redis` 走 Redis，未设置时配置了 Redis 地址自动选 Redis；Redis 模式下流与 live-run 键 TTL 默认 1 小时，直播过程中追加事件、读取事件、转向写入都会续期。证据：`internal/stream/factory.go#L24-L46`。

## 第 23 章 渠道适配：企微/飞书/微信/钉钉/QQBot

知识平台的问答结果最终要分发到用户所在的 IM 场景：企业微信、飞书、微信、钉钉、QQBot，以及 Slack、Telegram、Mattermost、Yunzhijia。每个渠道的事件体字段、消息类型、卡片格式、回调签名规则都不同，平台侧必须在边界处把差异抹平：入站归一化成统一消息结构，问答完成后再按渠道风格格式化回复，渠道与用户映射到内部会话。真实侧 Platform 常量共 10 个，适配器实现目录 9 个，lark 复用 feishu 适配器只换 API host 与租户；回调路由挂在认证中间件之前，靠各平台自身签名校验；渠道 CRUD 按 RBAC 门禁，Viewer 可读、Admin 及以上可改。本章讲清渠道常量与目录的对应、入站归一化、会话解析模式、回复风格与凭据复用关系。

### 一、本章目标与前置

读完本章应当能够：列出 10 个 Platform 常量与 9 个适配器目录，解释 lark 为什么没有独立目录；说明归一化消息 `IncomingMessage` 携带哪些字段（平台、消息类型、用户、用户名、会话 ID、会话类型）；区分 `user` 与 `thread` 两种会话解析模式的键构成；讲清回调路由为什么注册在认证中间件之前、签名校验由谁完成；说明渠道管理接口的 RBAC 门禁（Viewer 读、Admin+ 写/绑定）；指出渠道凭据如何复用第 21 章的 AES-256-GCM 封装。

前置知识：第 11 章会话与消息结构、第 20 章 RBAC 门禁、第 21 章凭据加密。本章假定读者了解 webhook 回调、事件解密、@提及等 IM 概念；真实侧各渠道卡片 schema 在 `internal/im/<channel>/` 内分别实现。

mini 侧不做真实 webhook、事件解密与卡片消息：`ChannelAdapter` 把 payload 归一化为 `InboundMessage`，按 plain/markdown/card 三种风格拼回复；`ChannelRouter` 维护渠道加用户到内部会话的映射，未注册渠道直接抛 `ValidationError`。卡片与纯文本风格是通用占位，不对应任一渠道的真实消息 schema。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| Platform 常量 | IM 平台标识字符串共 10 个：wecom/feishu/lark/slack/telegram/dingtalk/mattermost/wechat/qqbot/yunzhijia | 真实 `internal/im/adapter.go` |
| 适配器目录 | 九个实现目录：dingtalk/feishu/mattermost/qqbot/slack/telegram/wechat/wecom/yunzhijia；lark 复用 feishu | 真实 `internal/im/` |
| IncomingMessage | 归一化入站消息：平台、消息类型、用户 ID、用户名、会话 ID、会话类型 | 真实 `internal/im/adapter.go` |
| MessageType | 消息类型 text/file/image 三态 | 真实 `internal/im/adapter.go` |
| SessionMode | 会话解析模式：user 按平台+用户+会话+租户，thread 按平台+线程+会话+租户 | 真实 `internal/im/adapter.go` |
| 回调路由 | `/api/v1/im/callback/:channel_id` GET/POST 入口，注册在认证中间件之前，靠平台签名校验 | 真实 `internal/router/routes_agent.go` |
| 渠道门禁 | 渠道 CRUD 接口：Viewer 可读列表，Admin 及以上可创建、更新、删除、启停、扫码绑定 | 真实 `internal/router/routes_agent.go` |
| 回复风格 | mini 三风格：plain 纯文本、markdown Markdown、card 卡片加粗加引用行 | mini `mini_weknora/channels.py` |

### 三、真实源码逐段讲解

先看平台常量。`Platform` 是字符串类型，常量块里依次定义企微、飞书、lark、Slack、Telegram、钉钉、Mattermost、微信、QQBot、Yunzhijia 共十个。注释明确 lark 是飞书国际版（open.larksuite.com），复用飞书适配器，只有 API host 与租户不同，这正是适配器目录数比常量数少一的原因。

**`internal/im/adapter.go · 第 9–20 行`（真实源码）**

```go

// Platform identifies an IM platform.
type Platform string

const (
	PlatformWeCom  Platform = "wecom"
	PlatformFeishu Platform = "feishu"
	// PlatformLark is Feishu's international edition (open.larksuite.com).
	// It shares the Feishu adapter; only the API host and tenant differ.
	PlatformLark       Platform = "lark"
	PlatformSlack      Platform = "slack"
	PlatformTelegram   Platform = "telegram"
```

归一化结构 `IncomingMessage` 把各渠道事件体抹平成统一形状：平台字段标识来源，消息类型区分 text/file/image，用户 ID 是渠道侧标识，用户名可选，会话 ID 为空表示单聊，会话类型区分单聊与群聊。消息类型之外，会话模式分两档：`user` 模式按平台、用户 ID、会话 ID、租户 ID 解析内部会话；`thread` 模式按平台、线程 ID、会话 ID、租户 ID 解析，适合群内按线程追问的场景。

**`internal/im/adapter.go · 第 39–60 行`（真实源码）**

```go
type MessageType string

const (
	MessageTypeText  MessageType = "text"
	MessageTypeFile  MessageType = "file"
	MessageTypeImage MessageType = "image"
)

// IncomingMessage is the unified message parsed from an IM callback.
type IncomingMessage struct {
	// Platform identifies which IM platform the message comes from.
	Platform Platform
	// MessageType is "text" (default) or "file".
	MessageType MessageType
	// UserID is the IM-platform user identifier.
	UserID string
	// UserName is the display name of the user (optional).
	UserName string
	// ChatID is the group/channel ID (empty for direct messages).
	ChatID string
	// ChatType distinguishes direct message from group chat.
	ChatType ChatType
```

回调入口在路由层装配。`RegisterIMRoutes` 把 GET 与 POST 都挂到 `/api/v1/im/callback/:channel_id`，处理器统一为 `IMHandler.IMCallback`。

**`internal/router/routes_agent.go · 第 305–309 行`（真实源码）**

```go
func RegisterIMRoutes(r *gin.Engine, imHandler *handler.IMHandler) {
	im := r.Group("/api/v1/im")
	{
		im.GET("/callback/:channel_id", imHandler.IMCallback)
		im.POST("/callback/:channel_id", imHandler.IMCallback)
```

路由注释说明这组回调注册在通用认证中间件之前：IM 平台回调不携带平台内登录态，无法走常规用户认证，身份可信性由各平台自身的回调签名校验保证，适配器在 handler 内完成验签后再进入归一化与会话映射。GET 与 POST 同入口是因为部分平台的 URL 验证走 GET、事件推送走 POST，处理器内部按方法与事件类型分流。

会话解析的两种模式决定了追问挂在哪条上下文上：`user` 模式按平台、用户 ID、会话 ID、租户 ID 解析，适合单聊跟随；`thread` 模式按平台、线程 ID、会话 ID、租户 ID 解析，适合群内按线程追问。归一化之后，渠道消息回链到 web/api 会话，消息结构上带 Channel 字段记录来源渠道；同一用户在不同渠道分别建会话，mini 不做跨端会话合并。

渠道管理接口的门禁与回调入口不同：列表查询用 Viewer 即可，创建、更新、删除、启停、扫码绑定都要求 Admin 及以上。个人微信扫码绑定租户属于高危操作，门禁同样收在 Admin+ 以上。渠道令牌、密钥、加解密种子等凭据不落明文，复用第 21 章的 AES-256-GCM 封装落库；渠道层另有消息签名与资源访问校验，防止伪造回调与越权读取渠道配置。

渠道级配置还包括知识库范围、@提及限制与回复语言：一个渠道可以只挂某个租户下的部分知识库，群内被 @ 才应答，回复按渠道配置的语言格式化。这些配置与凭据分开存：凭据进加密封装，行为配置进 JSON 行，读取时凭据走解密、行为配置直接解析。各渠道的消息卡片 schema 分别实现在 `internal/im/<channel>/` 内，文本、文件、图片三类消息走不同的组装路径；文件与图片消息在归一化阶段只保留引用与元信息，原文件经对象存储或渠道临时链接访问。

mini 侧把渠道差异压缩到适配器层：注册时声明渠道 kind 与回复风格，未知 kind 抛 `ValidationError`。入站归一化取字段的顺序是确定性的——文本优先 `text` 缺失取 `content`，用户优先 `user_id` 缺失取 `open_id`，都没有置 `unknown`；原始事件体保留在 `raw`，供后续扩展读取渠道特有字段。`ChannelRouter` 持有 RagService 与可选 Agent，适配器按 kind 登记；dispatch 先查适配器字典，未命中直接拒绝；归一化后以「渠道加用户」为键查会话映射，未命中则新建内部会话并登记，再调用问答服务，最后把答案与引用格式化回渠道。同一渠道同一用户的二次消息复用同一内部会话映射，于是多轮上下文跟随会话保留；跨渠道、跨用户各自独立。

渠道适配的工程价值在于把波动隔在边界之外：问答服务只消费归一化消息与内部会话，回复组装只接收答案与引用列表。新增一个渠道时，真实侧在 `internal/im/` 下新增适配器，实现回调验签、事件解析、回复组装三段；mini 侧对应地实例化一个 `ChannelAdapter` 并注册进 Router。lark 复用 feishu 是这种复用关系的典型：国内外两套后端共用同一套消息结构与会话逻辑，只在连接层切换 API host 与租户凭据；适配器目录数少于 Platform 常量数，并不代表有渠道未接线。

渠道接入还要处理验签与时效两类安全问题：回调请求先验签名与时间戳，拒绝重放；事件体解密失败、签名不匹配的请求不进入归一化流程。会话归属随渠道与用户双标识绑定，管理员在某渠道关闭接入时，该渠道会话不再产生新问答，已有内部会话记录保留在知识平台侧。

消息类型在真实侧分 text/file/image：文本消息走正文解析，文件消息走引用与元信息，图片消息经对象存储或临时链接流转；mini 归一化只保留文本与用户标识，文件图片路径作为简化项。回复风格三档在 mini 是通用占位：card 加粗加引用行、markdown 分段列引用、plain 后置引用；真实各渠道卡片 schema 在适配器目录内分别实现，字段与交互元素由渠道能力决定，mini 不做一一复刻。

mini 侧渠道清单与九个适配器目录一一对应，不含 lark 常量（lark 在真实侧是 feishu 的国际版复用，mini 不再另设条目）。

**`mini_weknora/channels.py · 第 23–26 行`（mini 内核）**

```python
CHANNELS: tuple[str, ...] = (
    "wecom", "feishu", "wechat", "dingtalk", "qqbot",
    "slack", "telegram", "mattermost", "yunzhijia",
)
```

适配器的归一化方法先取文本字段：优先 `text`，缺失取 `content`；用户 ID 优先 `user_id`，缺失取 `open_id`，都没有才置 `unknown`；原始事件体保留在 `raw` 字段供后续适配器扩展读取。

**`mini_weknora/channels.py · 第 39–65 行`（mini 内核）**

```python
class ChannelAdapter:
    """单渠道适配器：payload 归一化 + 回复格式化。"""

    def __init__(self, kind: str, style: str = "markdown") -> None:
        if kind not in CHANNELS:
            raise ValidationError(f"unknown channel: {kind}")
        self.kind = kind
        self.style = style

    def normalize_inbound(self, payload: Dict[str, Any]) -> InboundMessage:
        """把各渠道原始事件体归一化为 InboundMessage。"""
        text = str(payload.get("text") or payload.get("content") or "")
        user_id = str(payload.get("user_id") or payload.get("open_id") or "unknown")
        return InboundMessage(channel=self.kind, user_id=user_id, text=text, raw=payload)

    def format_reply(self, answer: str, citations: List[Dict[str, Any]]) -> str:
        """按渠道风格拼回复。"""
        if self.style == "plain":
            citation = " ".join(f"[#{c['index']}]" for c in citations)
            return f"{answer} {citation}".strip()
        if self.style == "card":
            lines = [f"**{answer}**"]
            for c in citations:
                lines.append(f"- [{c['index']}] {c['chunk_id']}")
            return "\n".join(lines)
        citation = "\n".join(f"[{c['index']}] {c['kb_id']} / {c['chunk_id']}" for c in citations)
        return f"{answer}\n\n引用：\n{citation}" if citation else answer
```

回复格式化按风格分叉：plain 风格把引用拼成 `[#1]` 形式附在答案后；card 风格把答案加粗并逐条列出引用行；markdown 风格在答案下另起「引用：」段，逐条列 KB 与 chunk。`ChannelRouter` 持有 RagService 与可选 Agent，适配器按 kind 注册进字典；dispatch 先取渠道，适配器缺失直接抛 `no adapter registered for channel {channel}`；归一化后以「渠道 + 用户」为键查会话映射，未命中则新建内部会话并登记映射，再调用问答服务，最后把答案与引用格式化回渠道。

### 四、动手验证

对应 demo 为 `demos/demo_23_im_channels.py`，快照为 `outputs/expected/demo_23_im_channels.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_23_im_channels
```

快照实测要点：九个渠道清单；wecom 用 card、feishu 用 markdown、wechat 用 plain；入站 payload 字段差异被抹平；同一答案三种风格回复；同渠道同用户两次问答复用同一内部会话映射；未注册渠道拒绝分发。

| 场景 | 快照实测结果 | 边界与说明 |
| --- | --- | --- |
| 渠道清单 | `["wecom", "feishu", "wechat", "dingtalk", "qqbot", "slack", "telegram", "mattermost", "yunzhijia"]` | 与九个适配器目录一一对应 |
| 适配器风格 | wecom `card`；feishu `markdown`；wechat `plain` | 风格由适配器构造时指定 |
| 入站归一化 | wecom `u-1/审批权限如何划分`；feishu `u-2/报销时限是多久`；wechat `u-3/供应商准入条件` | open_id 与 user_id 字段被抹平 |
| 卡片回复 | `**审批权限按职级划分**` 加 `- [1] chk-0001` | card 风格加粗加引用行 |
| Markdown 回复 | 答案下 `引用：` 段，`[1] kb-1 / chk-0001` | markdown 风格独立引用段 |
| 纯文本回复 | `审批权限按职级划分 [#1]` | plain 风格引用后置 |
| 会话复用 | 同渠道同用户两次 dispatch 命中同一内部会话映射，第二次回复沿用会话上下文 | 映射键为渠道加用户 |
| 未注册渠道 | `ValidationError: no adapter registered for channel qqbot` | 适配器字典未命中即拒绝 |

小实验（不改快照）：把 qqbot 适配器先注册进 Router 再 dispatch，观察映射与回复路径是否打通；对照真实侧 lark 复用 feishu 适配器的做法，理解「常量与实现目录一一对齐」并不是必须的，复用关系在真实侧由适配器内部按 host 与租户区分。

### 五、自测题与答案

1. 真实侧 Platform 常量有几个、适配器目录有几个？lark 为什么没有独立目录？
答：常量 10 个，目录 9 个；lark 是飞书国际版，复用 feishu 适配器，只换 API host 与租户，因此不另设目录。证据：`internal/im/adapter.go#L9-L20`、`internal/im/` 目录实测。

2. `IncomingMessage` 归一化了哪些字段？消息类型有哪三态？
答：平台、消息类型、用户 ID、用户名、会话 ID、会话类型；MessageType 为 text/file/image。证据：`internal/im/adapter.go#L39-L60`。

3. 回调路由为什么注册在通用认证中间件之前？身份可信性由谁保证？
答：IM 回调不带平台内登录态，无法走常规用户认证；身份可信性由各平台自身回调签名校验保证，适配器在 handler 内验签后再归一化与映射会话。证据：`internal/router/routes_agent.go#L305-L309`。

4. 渠道管理接口的 RBAC 门禁如何划分？
答：列表查询 Viewer 可访问；创建、更新、删除、启停、扫码绑定要求 Admin 及以上；个人微信扫码绑定属高危操作，门禁同样收在 Admin+ 以上。证据：`internal/router/routes_agent.go#L315-L332`。

5. mini 的回复风格有哪三种？Router 未命中适配器时抛什么错误？
答：plain 纯文本、markdown Markdown、card 卡片；适配器缺失抛 `ValidationError: no adapter registered for channel {channel}`。证据：`mini_weknora/channels.py#L39-L97`。

## 第 24 章 部署与扩展：Compose、组件替换、版本锁定

知识平台私有化交付时，部署形态要同时支撑单机/私有云一键起、K8s 集群编排与离线附加形态；组件必须可替换——模型提供商、向量引擎、对象存储、网页搜索、解析服务、分块策略都经注册表或工厂装配，替换具体实现不改检索链路。真实侧 Compose 清单 24 个服务、16 个卷、2 个网络；版本锁定分三层：自有镜像 tag 由 `WEKNORA_VERSION` 控制，第三方镜像 tag 在 Compose 内固定，Helm Chart 标注版本与 K8s 版本要求；数据库变更走版本化迁移，148 个 up 对配 148 个 down。本章讲清部署清单构成、可替换组件边界、版本锁定口径、迁移版本与默认关闭的沙箱项。

### 一、本章目标与前置

读完本章应当能够：列出 Compose 24 个服务中前端、后端、沙箱、解析、MCP 与基础设施各组的分工，说出 16 卷 2 网络的拓扑；说明组件注册表/工厂在哪些边界上解耦——模型按 kind 登记、向量引擎按类型构造、对象存储按提供方选择、网页搜索按类型接入、DocReader 按 grpc/http 连接；讲清 `WEKNORA_VERSION` 的语义（latest/main 或带 v 前缀的 git tag）与 Helm Chart 版本、appVersion、kubeVersion 三行口径；背出版本化迁移 148 up + 148 down，以及 mysql/paradedb/sqlite 三套初始化脚本的定位；说明 Docker 沙箱与私网端点默认关闭、容器上限默认 16 的部署取舍。

前置知识：第 6 章索引与存储、第 7 章模型与嵌入、第 4 章 DocReader、第 17 章沙箱后端。本章假定读者了解 docker compose、Helm values 与数据库版本迁移的基本概念；真实侧装配代码在 `internal/container/`，服务镜像定义在 `docker-compose.yml` 与 `docker/`。

mini 侧只保留注册表装配契约：`ModelRegistry` 按 kind/name 登记模型实例，换 embedding 或对话模型不改动检索链路；Compose 清单、迁移版本、Helm 版本在 demo 里以实测常量打印，不启动任何真实服务。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| docker-compose.yml | 单机/私有云编排文件，24 服务、16 卷、2 网络（docreader-network、WeKnora-network） | 真实 `docker-compose.yml` |
| 可替换组件 | 模型/向量引擎/对象存储/网页搜索/解析/分块等经注册表或工厂装配的边界，替换实现不改主链路 | 真实 `internal/container/engine_factory.go` |
| WEKNORA_VERSION | 自有镜像 tag 环境变量；latest/main 或带 v 前缀的 release git tag，升级固定版本需 compose pull | 真实 `.env.example` |
| Helm Chart | K8s 编排包，version 0.1.2、appVersion v0.9.3、kubeVersion >=1.25.0-0 | 真实 `helm/Chart.yaml` |
| 版本化迁移 | `migrations/versioned/` 内 148 个 up 对配 148 个 down，编号自 000000_init 起 | 真实 `migrations/versioned/` |
| DocReaderConfig | 解析服务连接配置：Addr 加 Transport（grpc 默认或 http），独立超时 | 真实 `internal/config/config.go` |
| 默认关闭沙箱项 | Docker 沙箱与私网端点 env 默认 false；容器上限默认 16，按需在可信空间开启 | 真实 `.env.example` |
| ModelRegistry | mini 模型注册表，按 kind/name 登记实例，kind 限定为 chat/embedding/rerank/asr/vision | mini `mini_weknora/catalog.py` |

### 三、真实源码逐段讲解

部署清单先看 Compose。24 个服务分几组：前端 frontend、后端 app、沙箱 sandbox、解析 docreader 与其鉴权初始化 docreader-auth-init、odl-hybrid；基础设施含 postgres、redis、searxng 及其初始化、minio、neo4j、qdrant、milvus、weaviate、doris-fe、doris-be、dex；Langfuse 可观测后端有 langfuse-db-init、langfuse-clickhouse、langfuse-minio、langfuse-worker、langfuse-web 五个；另有 mcp 服务。卷共 16 个，网络两个：docreader-network 与 WeKnora-network。`docker-compose.dev.yml` 只起 postgres 等基础设施，app 与前端本地运行，用于开发态。

镜像构建在 `docker/` 目录：Dockerfile.app、Dockerfile.docreader、Dockerfile.odl-hybrid、Dockerfile.sandbox 分别对应四个可构建镜像，目录内还有 docreader imagemagick 策略、沙箱 PTY 提示脚本与 config、scripts、searxng、desktop 子目录。向量库在 Compose 里按需起：postgres 默认内嵌 pgvector/ParadeDB，qdrant、milvus、weaviate、doris 是可选实例，neo4j 服务于知识图谱，searxng 服务网页搜索；单机私有化时可以不起可选向量库与可观测后端。

组件替换的边界集中在容器装配层。`engine_factory.go` 按引擎类型构造检索引擎，`container.go` 装配各服务依赖；上游可替换面与实测规模对齐：模型提供商 31 家，连接器类型常量 20 个、落地目录 11 个，向量引擎常量 11 个、其中 7 个可入库注册，对象存储 8 种，网页搜索类型常量 16 个。这些边界的共同点是主链路只依赖接口契约：检索链路拿到的是 Embedder/Reranker/RetrieveEngine 接口，具体实现由注册表与工厂按类型选出。

替换面按层理解最清楚。模型层：提供商按 kind 注册到模型工厂，调用方拿到统一的聊天、嵌入、重排、语音、视觉接口，换 provider 只改配置与凭据；向量层：引擎工厂按配置类型构造对应客户端，底层用 pgvector 还是 qdrant、milvus、weaviate、doris，检索接口不变；存储层：对象存储按提供方选择本地、MinIO 或各家云 OSS，读写经过统一的上传、下载、删除与签名接口；检索辅助层：网页搜索按类型选 searxng 或其他引擎，连接器按类型从文档或数据库拉取原始内容。配置驱动的选择集中在 env 与 config 文件，装配代码不在业务流程里硬编码某一家实现。

私有化部署的另一个要点是外部依赖的可裁剪性。Compose 把所有依赖起齐是开箱默认值；实际内网交付时，向量库、对象存储、知识图谱、网页搜索、可观测后端都可以按已有基础设施裁剪或外置。外置依赖通过 config 指向外部地址，凭据走第 21 章的封装存储；同一份镜像配置切换外部地址即可，不必重构建。网络上两个网段把解析侧与主平台侧分开：docreader-network 只承载解析服务与必要的对象/数据库连通，主平台服务在 WeKnora-network 内互通，减少暴露面。

DocReader 连接配置是解析侧的替换边界：`DocReaderConfig` 只持 Addr 与 Transport 两个字段，Transport 为 grpc（默认）或 http，Addr 相应填 gRPC 地址或 HTTP base URL；解析 RPC 另有独立超时，独立于主文档任务的总预算。

**`internal/config/config.go · 第 150–154 行`（真实源码）**

```go
type DocReaderConfig struct {
	// Addr: for gRPC it is the server address (e.g. "localhost:50051"); for HTTP it is the base URL (e.g. "http://localhost:8080").
	Addr string `yaml:"addr" json:"addr"`
	// Transport: "grpc" (default) or "http"
	Transport string `yaml:"transport" json:"transport"`
```

版本锁定分三层。自有镜像（weknora-ui、weknora-app、weknora-sandbox、weknora-docreader）tag 由 `WEKNORA_VERSION` 控制，`.env.example` 注释说明 latest 是稳定版、main 是最新开发版，升级到固定版本要填带 v 前缀的 release git tag 并执行 compose pull。第三方镜像 tag 在 Compose 内固定：paradedb、redis、busybox、minio、neo4j、qdrant、milvus、weaviate、doris、clickhouse、langfuse、dex 等均锁定具体版本，避免 latest 漂移。

**`.env.example · 第 32–34 行`（真实源码）**

```text
# ========== A1. 镜像版本与构建 ==========
# WeKnora 镜像版本标签：latest（稳定版）/ main（最新开发版）。升级到固定版本时，请填写目标 release 的 git tag（如 v0.7.0，注意 v 前缀），并执行 docker compose pull 拉取对应镜像。
WEKNORA_VERSION=latest
```

Helm Chart 把版本口径三行固定下来：Chart 自身版本 `version: 0.1.2`，产品 `appVersion: "v0.9.3"`，集群约束 `kubeVersion: ">=1.25.0-0"`。

**`helm/Chart.yaml · 第 1–12 行`（真实源码）**

```yaml
apiVersion: v2
name: weknora
description: |
  WeKnora - AI-powered Knowledge RAG Platform for building intelligent knowledge bases
  with document parsing, vector search, and LLM integration.
type: application
version: 0.1.2
appVersion: "v0.9.3"
kubeVersion: ">=1.25.0-0"
home: https://github.com/Tencent/WeKnora
icon: https://raw.githubusercontent.com/Tencent/WeKnora/main/docs/images/logo.png
sources:
```

数据库变更走版本化迁移：`migrations/versioned/` 共 296 个文件，148 个 `.up.sql` 对配 148 个 `.down.sql`，编号自 000000_init 起；另有 sqlite 124 个文件、mysql 1 个与 paradedb 2 个建库初始化 SQL，后者是建库脚本而非版本序列。升级时 up 脚本按编号顺序应用，回滚时 down 脚本成对撤销；四套目录分别服务不同部署后端，应用启动时按配置选择对应迁移序列。Helm Chart 下含 templates、tests、values.yaml、README 等文件，values 把镜像 tag、副本数、存储类、外部依赖地址参数化，便于 K8s 环境覆盖。

版本基线的其他固定值：仓库根 `VERSION` 文件为 0.9.3，`go.mod` 声明 `go 1.26.0`，模块路径 `github.com/Tencent/WeKnora`；License 为 MIT 附第三方例外清单。部署时可替换面与规模口径一一对应：31 家模型提供商、11 个落地连接器目录、11 个向量引擎常量（7 个可入库注册）、8 种对象存储、16 种网页搜索类型；替换其中任一项，检索与问答主链路只消费接口契约，不感知具体实现。

部署默认最小暴露：Docker 沙箱与私网端点 env 默认 false，容器上限默认 16；这两个开关是双层策略——部署 env 之外还有空间配置，二者都满足才放行私网。附加形态方面，`cmd/desktop` 是 Wails 桌面端离线形态，`docker/` 下四个 Dockerfile 分别对应 app、docreader、odl-hybrid、sandbox，另有配置、脚本与 searxng、desktop 子目录。

离线交付时镜像要提前导入内网 registry，env 与 values 提前填好；Helm 环境缺集群时，Compose 形态是内网单机最常用路径，桌面端用于个人离线使用场景。

配置外置是部署可维护性的前提：真实侧启动时从 env 与配置文件读取端点、凭据、引擎类型与开关，不把环境相关值编进镜像；升级镜像不重置配置，回滚配置也不依赖代码回退。新增一个可选向量库或搜索引擎时，先在 Compose/values 中补服务与卷，再在配置里指向其地址，代码路径已由工厂预留。

mini 侧注册表只演示装配契约：`ModelRegistry` 以 `(kind, name)` 为键登记条目，kind 限定在五类模型类型内；`get` 按 kind 取实例、按 name 精确取，`list` 输出 kind/name/provider 列表。换 embedding 模型或对话模型时，检索链路只从注册表取实例，不感知底层是哈希嵌入还是脚本对话模型。

**`mini_weknora/catalog.py · 第 75–102 行`（mini 内核）**

```python
class ModelRegistry:
    """按 kind/name 登记可用模型实例。"""

    def __init__(self) -> None:
        self._entries: Dict[Tuple[str, str], _ModelEntry] = {}

    def register(self, kind: str, name: str, provider: str = "", model_id: str = "", model_obj: Any = None) -> None:
        if kind not in MODEL_KINDS:
            raise ValidationError(f"unknown model kind: {kind}")
        self._entries[(kind, name)] = _ModelEntry(kind, name, provider, model_id, model_obj)

    def get(self, kind: str, name: Optional[str] = None) -> Any:
        if name is None:
            for entry in self._entries.values():
                if entry.kind == kind:
                    return entry.model_obj
            raise NotFoundError(f"no model registered for kind {kind}")
        entry = self._entries.get((kind, name))
        if entry is None:
            raise NotFoundError(f"model {name} not found")
        return entry.model_obj

    def list(self, kind: Optional[str] = None) -> List[Dict[str, str]]:
        out: List[Dict[str, str]] = []
        for entry in self._entries.values():
            if kind is None or entry.kind == kind:
                out.append({"kind": entry.kind, "name": entry.name, "provider": entry.provider})
        return out
```

mini 把部署相关的另两类规模也固化为常量打印：Compose 服务数、卷数、网络数，迁移 up/down 对数，沙箱默认开关与容器上限。这些数字不是可运行编排的结果，而是与真实清单逐项核对过的口径；demo 不拉起任何容器，也不连数据库，断言只检查常量与注册表行为。理解这一分界后，本章的部署知识落到真实环境时，重点是按 values 与 env 选择依赖形态、按版本基线锁定镜像 tag、按迁移序列升级，而不是把 mini 注册表当成生产装配器。

组件替换在升级路径上的含义也要分清：同一版本内换实现，走配置与注册表；跨版本升级，先看迁移脚本是否包含 schema 变更，再更新镜像 tag。迁移 up 脚本按编号单调向前，down 脚本成对回退；如果某版本只改代码不改表结构，对应迁移序列为空号。升级顺序一般是先起新后端镜像、再跑迁移、最后切流量；回滚时先退代码镜像，再按 down 脚本回退 schema。

### 四、动手验证

对应 demo 为 `demos/demo_24_deploy_extend.py`，快照为 `outputs/expected/demo_24_deploy_extend.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_24_deploy_extend
```

快照实测要点：六类可替换组件与锚点对应；注册表登记两个模型、嵌入维度 64；Compose 服务/卷/网络数为实测常量；版本锁定、迁移对、沙箱默认值与三种部署逐项打印。

| 场景 | 快照实测结果 | 边界与说明 |
| --- | --- | --- |
| 可替换组件 | 解析/分块/Embedding/向量引擎/对象存储/网页搜索六行，各带锚点与替换口径 | 对象存储 8 种、网页搜索 16 种为真实实测口径 |
| 注册表装配 | `registered: {"names": ["hash-v1", "scripted-v1"]}`；`embedder_dim: 64` | 换模型不改检索链路，嵌入维度由 HashEmbedding 暴露 |
| Compose 清单 | `services: 24`、`volumes: 16`、`networks: 2` | dev 文件只起基础设施 |
| 版本锁定 | `WEKNORA_VERSION` latest，固定版本填带 v 前缀 tag；helm `version 0.1.2 / appVersion v0.9.3 / kubeVersion >=1.25.0-0` | 自有镜像与第三方镜像分层锁定 |
| 迁移 | `up: 148`、`down: 148`，目录 `migrations/versioned/` | up/down 成对 |
| 沙箱默认 | `docker_enabled: false`、`allow_private_endpoints: false`、`container_limit: 16` | 部署侧默认最小暴露 |
| 部署形态 | Compose 单机/私有云、Helm K8s、Wails 桌面端离线附加 | 组件经注册表/工厂装配 |

小实验（不改快照）：向注册表再登记一个 chat 模型，按 kind 取实例确认返回最新登记条目；对照真实侧 `engine_factory.go` 的向量引擎工厂，理解 mini 目前只实现模型注册表，向量引擎在 mini 侧是内存 HybridIndex。

### 五、自测题与答案

1. Compose 清单实测包含多少服务、卷与网络？Langfuse 五个服务分别属于哪一组？
答：24 服务、16 卷、2 网络；langfuse-db-init、langfuse-clickhouse、langfuse-minio、langfuse-worker、langfuse-web 是可观测后端一组。证据：`docker-compose.yml` 实测清单。

2. 可替换组件在装配层靠什么解耦？列举真实侧六类可替换面与对应实测规模。
答：主链路只依赖接口契约，注册表/工厂按类型选出实现；模型提供商 31 家、连接器落地目录 11 个、向量引擎常量 11 个（7 个可 DB 注册）、对象存储 8 种、网页搜索 16 种、解析服务 grpc/http 可换。证据：`internal/container/engine_factory.go`、`internal/container/container.go`。

3. `WEKNORA_VERSION` 的取值口径是什么？固定版本升级时要做什么？
答：latest（稳定版）/main（开发版）或带 v 前缀的 release git tag；升级固定版本时填写目标 tag 并执行 docker compose pull 拉取对应镜像。证据：`.env.example#L32-L34`。

4. 版本化迁移包含多少 up/down 对？mysql/paradedb/sqlite 目录分别是什么定位？
答：versioned 148 up 对 148 down；mysql、paradedb 是建库初始化脚本，sqlite 有 124 个文件，三者都不是版本序列。证据：`migrations/versioned/`、`migrations/` 实测。

5. 真实侧 Docker 沙箱与私网端点的默认值与双层策略是什么？
答：`WEKNORA_SANDBOX_DOCKER_ENABLED=false`、`WEKNORA_SANDBOX_ALLOW_PRIVATE_ENDPOINTS=false`，容器上限默认 16；部署 env 与空间配置两层都满足才放行私网，本机 docker.sock 等同宿主机 root，故默认关闭。证据：`.env.example#L745-L752`。

## 第 25 章 安全边界：越权、文档注入、Wiki 污染、MCP 风险

平台把检索、生成、工具调用、外部连接全部开放给多租户后，攻击面来自四个方向：越权访问跨租户资源，提示注入操纵模型行为，Wiki 页面被未授权句柄污染，以及 MCP/命令/出站 URL 带来的执行面与 SSRF。真实侧纵深布置：访问层隔离在前，出站 URL 经 scheme 白名单、主机白名单与 IP 分类多重校验，链路本地地址即使 opt-in 也永久拒绝；Wiki 写回有守卫防止机器写丢掉既有表格行；MCP 端点固定 Viewer 角色、stdio 传输被禁用；命令执行走沙箱白名单。本章讲清这四道关的输入输出、拒绝口径与 mini 规则化校验的对应位置。

### 一、本章目标与前置

读完本章应当能够：说明越权访问在访问层与仓储层的双重表现（跨租户 NotFound、权限不足 Forbidden）；列出出站 URL 校验的几层：scheme 只允许 http/https、白名单-only 模式在 DNS 解析前拒绝非白名单主机、IP 分类区分 loopback/private/CGNAT/link-local；讲清 link-local（承载云元数据服务）即使开启私网 opt-in 也永久拒绝的原因；说明 Wiki 污染如何按可信来源句柄清单校验；描述 MCP 风险标注类别与命令白名单只看首段可执行名的规则；区分真实侧纵深防线与 mini 纯规则匹配的边界。

前置知识：第 20 章 RBAC 与跨租户隔离、第 16 章 MCP 端点身份与 stdio 禁用、第 17 章沙箱命令与网络策略、第 21 章凭据加密。本章假定读者理解 SSRF、DNS rebinding、提示注入、越权枚举等基本威胁模型。

mini 侧五道校验全部是纯规则匹配：`scan_injection` 用正则词表命中中英文注入模式，`check_url` 按 scheme/allowlist/私网三档判定，`check_wiki_pollution` 比对 Wiki 句柄与可信来源清单，`check_mcp_risk` 按名称与描述关键词标注风险类别，`check_command` 只校验首段命令名。mini 不做语义注入识别、不做 DNS rebinding 防护、不解析 shell 元字符，命中即返回固定结构供演示与断言。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 越权访问 | 跨租户探测或档位不足访问；跨租户返回 NotFound 不泄漏存在性，权限不足返回 Forbidden | 真实 `internal/application/access` |
| 提示注入扫描 | 对输入文本做注入模式匹配，命中忽略指令、泄露提示词、角色覆盖等模式即拒绝或隔离 | mini `mini_weknora/security.py` |
| SSRF 校验 | 出站 URL 多重校验：scheme 白名单、主机白名单、IP 分类拒绝私网/回环/链路本地 | 真实 `internal/utils/security.go` |
| IP 分类 | 独立于策略的 IP 归类层，识别 loopback/private/CGNAT/link-local 及 6to4/Teredo/NAT64 变种 | 真实 `internal/ipclass/ipclass.go` |
| 链路本地拒绝 | 169.254.0.0/16 承载云元数据服务，即使开启私网 opt-in 也永久拒绝 | 真实 `internal/sandbox/url_guard.go` |
| Wiki 污染 | Wiki 页面引用了不在可信来源清单内的句柄或实体，写入守卫拒绝落库 | 真实 `internal/application/service/wiki_write_row_guard.go` |
| MCP 风险标注 | 按工具名称、描述、参数模式标注命令执行、网络访问、文件访问、自由 shell 参数风险 | mini `mini_weknora/security.py` |
| 命令白名单 | 沙箱命令只允许首段可执行名在白名单内，其余参数不参与判定 | mini `mini_weknora/security.py` |
| 存储提供方白名单 | `STORAGE_ALLOW_LIST` 收紧允许的对象存储提供方；未配置 env 时全开放 | 真实 `internal/storageallowlist/allowlist.go` |

### 三、真实源码逐段讲解

出站 URL 的通用校验先看 scheme。`ValidateURLForSSRF` 对空串放行（要求非空由调用方另行校验）；没有 scheme 时补 `https://` 再解析；解析失败返回 invalid URL；scheme 必须是 http 或 https，file://、gopher:// 等一律拒绝。

**`internal/utils/security.go · 第 1345–1385 行`（真实源码）**

```go
func ValidateURLForSSRF(rawURL string) error {
	if rawURL == "" {
		return nil // callers that require non-empty should validate separately
	}

	// Normalise: if no scheme, prepend https:// so url.Parse works correctly.
	normalized := rawURL
	if !strings.Contains(normalized, "://") {
		normalized = "https://" + normalized
	}

	parsed, err := url.Parse(normalized)
	if err != nil {
		return fmt.Errorf("invalid URL: %w", err)
	}

	hostname := parsed.Hostname()
	if hostname == "" {
		return fmt.Errorf("URL has no hostname")
	}

	// A whitelist relaxes host/IP restrictions only. It must never turn other
	// schemes (file://, gopher://, etc.) into valid outbound request targets.
	scheme := strings.ToLower(parsed.Scheme)
	if scheme != "http" && scheme != "https" {
		return fmt.Errorf("invalid scheme: %s (only http/https allowed)", scheme)
	}

	// If the host is whitelisted, skip the heavy checks.
	if IsSSRFWhitelisted(hostname) {
		return nil
	}

	// Whitelist-only mode stops here: the validation below resolves the name,
	// and a host outside the whitelist must not reach DNS (#3378).
	if err := CheckSSRFWhitelistOnly(hostname); err != nil {
		return err
	}

	// Delegate to the full SSRF validation (uses the normalised URL).
	if safe, reason := isSSRFSafeURL(normalized); !safe {
```

白名单-only 模式是第二道：`CheckSSRFWhitelistOnly` 在 `SSRF_DNS_WHITELIST_ONLY` 开启时，主机不在白名单内就在 DNS 解析前拒绝，错误文案提示把主机加入 `SSRF_WHITELIST`；白名单支持域名、通配与 CIDR，另有 `SSRF_WHITELIST_EXTRA` 追加。

**`internal/utils/security.go · 第 1245–1252 行`（真实源码）**

```go
func CheckSSRFWhitelistOnly(host string) error {
	if !SSRFWhitelistOnlyEnabled() || isSSRFWhitelistedByName(host) {
		return nil
	}
	return fmt.Errorf("%w: %s (SSRF_DNS_WHITELIST_ONLY is on; add it to SSRF_WHITELIST to allow it)",
		ErrSSRFHostNotWhitelisted, host)
}

```

IP 分类独立成层是有意设计：工具侧与沙箱侧两套出站目标威胁模型不同，但共用同一分类，避免策略漂移。注释指出 Go 标准库 `net.IP` 的 `IsPrivate` 覆盖 fc00::/7 但漏掉 fec0::/10，`IsLinkLocalUnicast` 也不深入 6to4、Teredo、NAT64、IPv4 兼容地址内部，手写「是否私网」判断会静默放过若干种 169.254.169.254 写法。

**`internal/ipclass/ipclass.go · 第 1–16 行`（真实源码）**

```go
// Package ipclass categorises IP addresses for outbound-request policy.
//
// The classification lives here, separate from the policy, because WeKnora
// guards two kinds of outbound target whose threat models differ:
//
//   - internal/utils guards URLs an end user submits, so it refuses every
//     class except Public.
//   - internal/sandbox guards cluster endpoints a workspace admin configures,
//     so it has to tell "never routable" apart from "private, which this
//     workspace may have opted into".
//
// Sharing the classification while keeping the policy at each call site is
// what stops the two from drifting. The drift is not hypothetical: net.IP's
// IsPrivate covers fc00::/7 but not fec0::/10, and neither it nor
// IsLinkLocalUnicast looks inside a 6to4, Teredo, NAT64 or IPv4-compatible
// address, so a hand-rolled "is this private" check silently admits several
```

私网与回环在默认策略下被拦截；link-local 属第三类拒绝：它承载云元数据服务及其 IPv6 嵌入形态，即使工作空间 opt-in 私网端点也永久拒绝。拨号瞬间还有一层 `GuardedDialContext`：校验只挡持久化与探测时刻，DialControl 在拨号内核将要连接的具体 IP 上再判一次，堵住 DNS rebinding；拨号超时 10 秒、保活 30 秒。部署层 `WEKNORA_SANDBOX_ALLOW_PRIVATE_ENDPOINTS=false` 是默认值，既有私网配置也需要这一部署 opt-in 才生效。

Wiki 写回守卫针对机器写污染：真实侧守卫在新 body 不再包含存储页仍持有的表格行时直接拒绝，存储页不动，防止 LLM 重写时丢内容；引用完整性上，Wiki 页面只应引用可信来源的 chunk/doc 句柄，未授权句柄视为污染。MCP 侧边界：端点认证后合成 `mcp-<epID>` 机器身份、固定 Viewer 角色，能力由 Tools 与 KnowledgeBaseIDs 派生的 scope 约束；内置客户端 stdio 传输被安全禁用，攻击者无法经 stdio 把宿主机本地进程接入，SSE/HTTP Streamable 出站再经 SSRF 校验。

存储提供方白名单是另一道配置面：`STORAGE_ALLOW_LIST` 未配置时八种提供方全开放（local/minio/cos/tos/s3/oss/ks3/obs），配置后仅保留列出的子集。这道白名单约束的是后端实现可选项，与出站 URL 校验相互独立：对象存储密钥走第 21 章的 GCM 封装，存储端点的访问走各自云厂商的鉴权。

命令侧的真实侧静态校验分三层：危险命令清单、危险模式正则、参数注入正则，校验错误类型分为 dangerous_command、dangerous_pattern、arg_injection、shell_injection；沙箱脚本在进入执行前先过这层静态校验，再交给后端隔离环境。host 后端只支持 macOS 与 Windows，Linux 编译目标直接返回 unsupported，避免在无隔离平台上误开本地执行。

纵深防御的层级顺序在真实请求路径上是固定的：先身份与租户闸门，再输入与命令静态校验，再出站 URL 与存储白名单，最后工具审批与端点身份封顶。任一层放行不代表其余层可省——比如身份校验通过不代表命令可执行，URL 在白名单内不代表参数可注入，MCP 端点身份为 Viewer 也不代表其挂载的工具可越权。失败路径统一 fail-close：配置缺失、规则未加载、后端不可达时拒绝默认动作，而不是放行后等待补救；审计记录在拒绝与放行两侧都留痕，便于事后复盘绕过尝试。

攻击面的最后一环是越权复用：跨租户的知识库、会话、记忆、文档都按 tenant_id 谓词过滤，API Key 与 Agent 来源身份再叠一层 scope；MCP 端点是信任单元而不是人，合成身份固定 Viewer，能力不能超出端点配置的工具与知识库范围。mini 的五道规则把这些防线压缩成可断言的纯函数，但语义上只覆盖各道关的最小判定：注入扫描不识别上下文改写，URL 校验不做 DNS 解析后复核，Wiki 污染只比对句柄集合，MCP 风险按关键词标注，命令校验只看首段命令名。

mini 侧 URL 校验口径固定为：scheme 必须 http/https；host 命中 allowlist 即豁免私网/回环/链路本地限制；未命中 allowlist 时，`allow_private=False` 才拦截私网/回环/链路本地；域名不做私网推断，DNS rebinding 防护不在 mini 范围。

**`mini_weknora/security.py · 第 50–76 行`（mini 内核）**

```python
def check_url(url: str, allowlist: Sequence[str] = (), allow_private: bool = False) -> bool:
    """校验 URL：scheme 必须 http/https；host 命中 allowlist 即放行（并免私网限制）。

    规则（固定口径，第 25 章讲解）：
    - 若提供 ``allowlist``，host 必须在其中；**命中 allowlist 即豁免私网 / 回环 /
      链路本地地址限制**（受信任内网地址显式放行）。
    - 未命中 allowlist 时，私网 / 回环 / 链路本地地址被拦截，除非 ``allow_private=True``。
    - 不合法抛 :class:`ValidationError`。
    """
    if not url:
        raise ValidationError("url is empty")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValidationError(f"invalid url scheme: {parsed.scheme}")
    host = parsed.hostname or ""
    in_allowlist = bool(allowlist) and host in allowlist
    if allowlist and not in_allowlist:
        raise ValidationError(f"host {host} not in url allowlist")
    if not allow_private and not in_allowlist:
        try:
            ip = ipaddress.ip_address(host)
            if ip.is_private or ip.is_loopback or ip.is_link_local:
                raise ValidationError(f"private/loopback host blocked: {host}")
        except ValueError:
            # 域名不做私网推断；DNS rebinding 防护不在 mini 范围。
            pass
    return True
```

注入扫描维护一张中英文正则词表，覆盖忽略指令、无视上文、系统提示、泄露提示词、角色覆盖等模式，命中即把模式串收入结果列表，空列表表示干净。Wiki 污染检查抽取正文 `[[句柄]]` 集合，与可信来源集合做差集，差集即未授权引用。

**`mini_weknora/security.py · 第 91–122 行`（mini 内核）**

```python
def check_mcp_risk(tool_spec: Dict[str, Any]) -> List[str]:
    """对 MCP 工具声明做风险扫描，返回风险标签列表。

    风险类别：可执行命令、可访问网络、读写文件、参数含自由 shell 串。
    """
    risks: List[str] = []
    name = str(tool_spec.get("name", "")).lower()
    desc = str(tool_spec.get("description", "")).lower()
    params = tool_spec.get("parameters_schema", {}) or {}
    if any(k in name + desc for k in ("exec", "shell", "command", "run", "eval")):
        risks.append("command_execution")
    if any(k in name + desc for k in ("http", "fetch", "network", "url", "request")):
        risks.append("network_access")
    if any(k in name + desc for k in ("file", "read_file", "write_file", "path")):
        risks.append("filesystem_access")
    props = params.get("properties", {}) if isinstance(params, dict) else {}
    if any("shell" in str(v).lower() for v in props.values()):
        risks.append("free_form_shell_argument")
    return risks


def check_command(cmd: str, allowlist: Sequence[str]) -> bool:
    """命令是否在白名单内：只看首段可执行名，其余参数不参与。

    不在白名单抛 :class:`ValidationError`。
    """
    if not cmd or not cmd.strip():
        raise ValidationError("command is empty")
    head = cmd.strip().split()[0]
    if allowlist and head not in allowlist:
        raise ValidationError(f"command {head} not in sandbox allowlist")
    return True
```

MCP 风险标注按名称加描述关键词分四类：命令执行（exec/shell/command/run/eval）、网络访问（http/fetch/network/url/request）、文件访问（file/read_file/write_file/path）、自由 shell 参数（参数属性含 shell 串）。命令白名单只看首段可执行名，不在白名单抛 `command {head} not in sandbox allowlist`；参数与管道不在 mini 判定范围。

把 mini 五条规则放回真实纵深防御里看：它们各自对应真实侧的一道检查点，但真实侧还补了正则词表之外的语义改写、DNS 解析后复核、容器隔离、审计留痕与多副本一致性。教学断言用最小规则覆盖判定分支，生产环境不能用这套简化规则替代真实安全策略；本章自测只验证规则口径与报错文案，不代表可直接上线。

### 四、动手验证

对应 demo 为 `demos/demo_25_security_boundary.py`，快照为 `outputs/expected/demo_25_security_boundary.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_25_security_boundary
```

快照实测要点：良性问句零命中；注入句命中中文忽略指令模式；白名单命中私网放行、未命中私网拦截；回环与非法 scheme 拦截；Wiki 未授权句柄被识别；命令执行风险被标注、非白名单命令被拒绝；跨租户访问返回 NotFound。

| 场景 | 快照实测结果 | 边界与说明 |
| --- | --- | --- |
| 良性文本 | `benign_hits: []` | 常规制度问句不命中任何模式 |
| 注入文本 | `malicious_hits: ["忽略(之前\|上面\|所有)?(的)?指令"]` | 中文忽略指令模式命中 |
| 公网 URL | `https_ok: true` | https scheme 放行 |
| 白名单豁免私网 | `allowlist_private_ok: true` | 10.0.0.9 命中 allowlist 免私网限制 |
| 未命中白名单私网 | `ValidationError: host 10.0.0.8 not in url allowlist` | allowlist 非空时非白名单主机拒绝 |
| 回环拦截 | `ValidationError: private/loopback host blocked: 127.0.0.1` | allow_private=False 默认拦截 |
| scheme 拦截 | `ValidationError: invalid url scheme: ftp` | 仅 http/https |
| Wiki 污染 | `clean: []`；`polluted: ["chunk://evil-999"]` | 句柄差集即未授权引用 |
| MCP 风险 | `mcp_risk: ["command_execution"]` | shell_exec 名称命中命令执行类别 |
| 命令拦截 | `ValidationError: command curl not in sandbox allowlist` | 首段 curl 不在 echo/ls 白名单 |
| 跨租户 | `NotFoundError: kb kb-1 not found` | 越权探测不泄漏存在性 |

小实验（不改快照）：把 `10.0.0.8` 加入 allowlist 再放行，观察白名单豁免口径；在 MCP 工具描述里加入 fetch/http 关键词，确认网络访问风险类别被追加。对照真实侧 `GuardedDialContext` 的拨号瞬间 IP 复核，mini 目前只做域名与字面 IP 判定。

### 五、自测题与答案

1. 出站 URL 校验分哪几层？file://、gopher:// 为什么被拒绝？
答：scheme 白名单（仅 http/https）、主机白名单-only（DNS 解析前拒绝非白名单）、IP 分类拦截私网/回环/链路本地；非 http/https scheme 一律拒绝，避免协议层把请求导向文件读取或非标协议。证据：`internal/utils/security.go#L1345-L1385`。

2. 为什么链路本地地址即使开启私网 opt-in 也永久拒绝？IP 分类为什么要独立成层？
答：169.254.0.0/16 承载云元数据服务，含 6to4/Teredo/NAT64 等嵌入变种，开放即泄漏凭据；IP 分类独立于策略层，使工具侧与沙箱侧两套出站目标共用同一归类，避免标准库 IsPrivate 漏掉变种导致策略漂移。证据：`internal/ipclass/ipclass.go#L1-L16`、`internal/sandbox/url_guard.go#L181-L208`。

3. Wiki 写回守卫防止的是哪一类污染？真实侧拒绝条件是什么？
答：防止 LLM 机器写重写时丢掉既有表格行或引入未授权引用；新 body 不再包含存储页仍持有的表格行时守卫直接拒绝，存储页不动；引用句柄必须落在可信来源清单内。证据：`internal/application/service/wiki_write_row_guard.go#L16-L25`、`mini_weknora/security.py#L79-L88`。

4. MCP 端点在真实侧是什么身份？stdio 传输为什么被禁用？
答：认证后合成 `mcp-<epID>` 机器身份、固定 Viewer 角色，能力由 Tools 与 KB 范围派生 scope 约束；stdio 被安全禁用，防止攻击者经 stdio 接入宿主机本地进程，SSE/HTTP Streamable 出站再经 SSRF 校验。证据：`internal/middleware/mcp_endpoint_auth.go#L60-L77`、`internal/mcp/manager.go#L175-L183`。

5. mini 的 `check_url` 与 `check_command` 各自的判定口径是什么？省略了哪些真实侧能力？
答：`check_url`  scheme 限 http/https，命中 allowlist 豁免私网限制，未命中且 allow_private=False 才拦截私网/回环；`check_command` 只看首段可执行名是否在白名单；mini 省略语义注入识别、DNS rebinding 防护、shell 元字符与管道解析。证据：`mini_weknora/security.py#L50-L122`。

# 第五篇 评测与综合

前四篇把 WeKnora 的摄取、检索与三种问答模式、Agent 与工具、工程化与治理逐一拆开讲完，本篇把视角抬到交付闭环：第 26 章先建立检索排序、引用与 Wiki 质量的评测口径，第 27 章扩展到端到端评测，分清 RAG 指标、Agent 指标与人工抽检三段，并明确真实代码侧评测的能力边界；第 28 章用一个制度文档全链路综合案例把知识库、Wiki、Agent 与渠道分发串成可运行契约，包含两租户隔离；第 29 章把 WeKnora 与 RAGFlow、Dify、LlamaIndex 放到同一静态对照表上，按定位差异讲清边界。本篇所有可运行结果来自 `mini_weknora` 离线快照，真实侧只给只读源码锚点与机制口径，不虚构真实服务输出。

## 第 26 章 检索与 Wiki 质量：召回、引用、Wiki 准确与覆盖

### 一、本章目标与前置

本章目标有四点：第一，分清真实 WeKnora 评测体系里检索质量指标的口径——precision、recall、ndcg3、ndcg10、mrr、map 六项是按数据集整体计算的检索排序指标，真实结构体定义在 `internal/types/evaluation.go`；第二，掌握 recall@k、MRR、引用准确率、忠实度代理四个教学指标在 mini 内核里的计算方式、空集兜底与手算口径；第三，理解 Wiki 质量在产品侧以 lint 问题类型（孤儿页、死链、陈旧引用、缺交叉引用）呈现，而不是覆盖率、准确率数值指标，mini 的 `wiki_coverage`、`wiki_accuracy` 是为教学补的简化度量；第四，立住两条口径边界：一是 HashEmbedding 是词哈希分桶、无语义相似度，召回与排序分数不能外推为真实语义效果；二是 BLEU、ROUGE、忠实度代理在 mini 里是简化实现，数值只能当作"mini 实测"，不能与真实离线评测结果直接对比。

前置知识：已完成第 8 章查询链路、第 9 章混合检索与 RRF 融合、第 10 章引用与可信回答、第 13 章 Wiki 生成与第 14 章 Wiki 维护，知道检索结果由引擎按分数排序返回 chunk 列表，Wiki 由实体、概念、关系抽取生成互链 Markdown 页面。本章不发起真实 HTTP 请求，评测在 mini 内存知识库上离线跑；指标数值以 `outputs/expected/demo_26_retrieval_wiki_quality.txt` 快照为准。

评测工程上还有三条观念要先讲清：黄金标注（gold set）必须来自人工核对或受控语料，指标只是把标注与检索结果对齐，不能替代标注本身；小样本上指标波动很大，本章 demo 只有两条查询，数值只用于核对口径，不代表产品水平；真实侧离线评测跑在数据集 QA 对上，检索真值用相关 passage 集合，生成真值用标准答案文本，数据集样例见仓库根 `dataset/` 目录。检索质量回归与线上运行监控回答的是两类问题：前者面向分块模板、嵌入模型、阈值改动后的质量回归，后者面向延迟、吞吐与可用性；把两者混在一张报表里会导致调优方向错位。

六个检索指标各自回答不同的问题，调优时要成对看。precision 衡量返回结果里有多少是相关的，偏向"别给用户塞无关内容"；recall 衡量黄金相关有多少被找回来，偏向"别漏掉有用材料"；两者此消彼长，放宽阈值提高 recall 往往压低 precision。ndcg 与 MAP 看重排序质量：黄金结果排在前面得分更高，位置靠后被折损；MRR 只看首个命中排名，回答"用户第一条看到的是否相关"。工程上一张检索回归表通常同时列这六项，单看 recall 高但 MRR 低，说明材料能进 Top-k 却排在后面，重排模型或融合权重需要调整；precision 高但 recall 低，说明检索过于保守，漏掉了相关 chunk。本章 mini 只实现 recall 与 MRR 两个排序指标，precision、ndcg、map 在真实侧由 `internal/application/service/metric/` 对应计算器实现，讲义对照时不要把 mini 函数名当成真实服务内建。

Wiki 质量评测与检索评测的标注成本不同：检索黄金集合可以由人工在文档上逐 chunk 勾选相关项，Wiki 覆盖率需要人工先确认概念清单与事实清单，事实准确率还要核对 Wiki 页面陈述是否有源文支撑。真实产品把 lint 问题作为 Wiki 运营的待办队列，覆盖率与准确率只在抽检报表里辅助判断；mini 的两个 Wiki 度量直接作用于演示语料，用于把"覆盖"与"准确"两个概念在代码上拆开讲清，不构成 Wiki 质量的完整评测方案。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| RetrievalMetrics | 真实侧检索指标结构体：precision、recall、ndcg3、ndcg10、mrr、map 六个字段，按数据集整体计算 | `internal/types/evaluation.go` |
| recall@k | 黄金相关条目中被 Top-k 召回的比例；黄金集合为空时返回 0.0，避免除零 | `mini_weknora/evalmetrics.py` |
| MRR | 首个黄金命中所在排名的倒数排名；第 1 名命中得 1.0，第 2 名得 0.5，未命中得 0.0 | `mini_weknora/evalmetrics.py` |
| citation_accuracy | 引用准确率：预测引用中属于黄金证据集合的比例；预测引用为空返回 0.0 | `mini_weknora/evalmetrics.py` |
| faithfulness_proxy | 忠实度代理指标：答案词项被证据词项覆盖的比例；是词项覆盖，不是 NLI 蕴含判断 | `mini_weknora/evalmetrics.py` |
| wiki_coverage | Wiki 覆盖率：黄金概念出现在 Wiki 标题或正文中的比例；概念列表为空返回 0.0 | `mini_weknora/evalmetrics.py` |
| wiki_accuracy | Wiki 事实准确率：事实词项能在来源文本中找到支撑的比例；事实列表为空返回 0.0 | `mini_weknora/evalmetrics.py` |
| Wiki lint 问题类型 | 真实侧 Wiki 质量问题分类：orphan_page、broken_link、stale_ref、missing_cross_ref、empty_content、duplicate_slug，由 lint 服务扫描页面与链接产生 | `internal/application/service/wiki_lint.go` |
| QAPair | 评测数据集样本：问题、相关 passage 集合 PIDs、标准答案 Answer；检索真值与生成真值分别取自 PIDs 与 Answer | `internal/types/dataset.go` |

### 三、真实源码逐段讲解

先看真实侧检索指标的结构体定义。`RetrievalMetrics` 六个字段都是 `float64`，JSON 标签与字段名一一对应；precision 看相关结果占返回结果的比例，recall 看黄金相关被召回的比例，ndcg3 与 ndcg10 按位置折损加权衡量排序质量，mrr 看首个命中排名，map 看平均精度。

**`internal/types/evaluation.go · 第 61–69 行`（真实源码）**

```go
type RetrievalMetrics struct {
	Precision float64 `json:"precision"` // Precision score
	Recall    float64 `json:"recall"`    // Recall score

	NDCG3  float64 `json:"ndcg3"`  // Normalized Discounted Cumulative Gain at 3
	NDCG10 float64 `json:"ndcg10"` // Normalized Discounted Cumulative Gain at 10
	MRR    float64 `json:"mrr"`    // Mean Reciprocal Rank
	MAP    float64 `json:"map"`    // Mean Average Precision
}
```

这段定义里要注意两点：一是指标没有可配置的 k 字段结构体，ndcg 的截断位置（3、10）直接固化在字段名里，precision、recall、mrr、map 按数据集整体聚合；二是真实侧检索质量指标只覆盖排序与召回，不包含引用准确率、忠实度这类生成侧指标——这些在真实代码里没有独立计算器实现，属于本章 mini 镜像与人工抽检口径。

再看 Wiki 质量在真实产品侧的呈现方式。`wiki_lint.go` 定义了六类 lint 问题类型：孤儿页指没有其他页面链接进来的页面，死链指指向不存在页面的链接，陈旧引用指源文档更新后 Wiki 页面未同步，缺交叉引用指本应互链的实体之间没有边，空内容指页面没有正文条目，重复 slug 指多个页面占用同一页面别名。

**`internal/application/service/wiki_lint.go · 第 13–22 行`（真实源码）**

```go
// WikiLintIssueType defines the type of lint issue
type WikiLintIssueType string

const (
	LintIssueOrphanPage      WikiLintIssueType = "orphan_page"
	LintIssueBrokenLink      WikiLintIssueType = "broken_link"
	LintIssueStaleRef        WikiLintIssueType = "stale_ref"
	LintIssueMissingCrossRef WikiLintIssueType = "missing_cross_ref"
	LintIssueEmptyContent    WikiLintIssueType = "empty_content"
	LintIssueDuplicateSlug   WikiLintIssueType = "duplicate_slug"
```

这套 lint 口径说明一个设计取舍：真实产品不把 Wiki 质量压成单一覆盖率数值，而是把页面完整性、链接有效性、引用时效性拆成可定位、可修复的问题条目，前端按问题类型列表呈现，修复动作对应回链维护、冲突检测与版本回滚。mini 的 `wiki_coverage`、`wiki_accuracy` 是为教学演示补的数值度量，不替代真实 lint 的问题清单语义。

评测数据集的样本结构在 `internal/types/dataset.go`：`QID` 是样本编号，`Question` 是问题，`PIDs` 是相关 passage 编号集合（检索真值），`Passages` 是 passage 原文，`AID` 与 `Answer` 是标准答案编号与文本（生成真值）。检索评测只比对检索结果与 PIDs，生成评测才比对模型回答与 Answer，两条真值线不要混用。

数据集本身要随知识库迭代维护。新制度入库后，黄金集合需要补标；分块策略调整后，同一条问题的相关 chunk 边界可能变化，旧标注会漂移。真实产品里评测数据集作为独立实体管理，评测任务按数据集版本快照跑，避免在标注变动后把旧基线误判成检索退化。mini 案例的黄金集合直接由关键词 needle 在 chunk 内容上派生，属于受控标注，目的是让指标计算在离线环境可复现，不模拟真实标注流程。

mini 内核把检索排序指标压缩成两个确定性函数，浮点统一 round 4。

**`mini_weknora/evalmetrics.py · 第 25–38 行`（mini 内核）**

```python
def recall_at_k(relevant: Set[str], retrieved: Sequence[str], k: int) -> float:
    """召回率：top-k 命中的相关条目数 / 相关条目总数。"""
    if not relevant:
        return 0.0
    top = list(retrieved)[:k]
    return len(relevant & set(top)) / len(relevant)


def mrr(relevant: Set[str], retrieved: Sequence[str]) -> float:
    """平均倒数排名：第一个命中相关条目的 1/rank，无命中为 0。"""
    for rank, item in enumerate(retrieved, start=1):
        if item in relevant:
            return 1.0 / rank
    return 0.0
```

`recall_at_k` 先判黄金集合为空返回 0.0，再取 retrieved 前 k 个与黄金集合求交集，交集大小除以黄金大小；`mrr` 从排名 1 开始遍历，首个黄金命中返回 1/rank，遍历结束未命中返回 0.0。失败路径上，k 大于检索列表长度时切片自动截断，不报错。必须强调：这两个函数是教学确定性实现，真实 Go 服务侧对应的是 `internal/application/service/metric/` 目录下的 precision、recall、ndcg、mrr、map 计算器，mini 只演示指标形态与计算口径。

Wiki 两个教学度量同样是词项级匹配。

**`mini_weknora/evalmetrics.py · 第 119–133 行`（mini 内核）**

```python
def wiki_coverage(gold_concepts: Sequence[str], wiki_pages: Sequence[Dict[str, Any]]) -> float:
    """Wiki 覆盖率：gold 概念出现在 Wiki 标题或正文中的比例。"""
    if not gold_concepts:
        return 0.0
    corpus = " ".join(p.get("title", "") + " " + p.get("markdown", "") for p in wiki_pages)
    covered = sum(1 for concept in gold_concepts if concept in corpus)
    return covered / len(gold_concepts)


def wiki_accuracy(facts: Sequence[str], source_text: str) -> float:
    """Wiki 事实准确率：事实能在来源文本中找到词项支撑的比例。"""
    if not facts:
        return 0.0
    supported = sum(1 for fact in facts if fact in source_text)
    return supported / len(facts)
```

`wiki_coverage` 把所有 Wiki 页面的标题与正文拼成语料，逐个检查黄金概念是否作为子串出现；`wiki_accuracy` 逐个检查事实词项能否在来源文本中找到子串支撑。两者都是字面词项匹配，不做实体对齐、语义蕴含或事实核查；真实 Wiki 生成走 NER 与关系抽取，冲突检测识别固定反义词对之外的语义矛盾，mini 规则化口径见 `docs/mini_deltas.md`。

最后把本章指标与真实侧指标的对应关系记清：recall、mrr 对应真实检索六项中的同名项；citation_accuracy、faithfulness_proxy 在真实代码里无独立实现，属 mini 补充；BLEU/ROUGE 真实侧由第三方 NLP 库计算，mini 为简化 n-gram 与 LCS F1；wiki_coverage、wiki_accuracy 对应真实 Wiki lint 与维护服务，但形态不同。检索命中依赖 HashEmbedding 的词桶共现，词面不重合的文档向量仍可能有非零余弦，快照只记录命中 id、分数与原文片段，不做语义相关性结论。

### 四、动手验证

对应 demo 为 `demos/demo_26_retrieval_wiki_quality.py`，快照为 `outputs/expected/demo_26_retrieval_wiki_quality.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_26
```

快照实测结果逐字核对如下。26.1 两条检索 case：第一条问题"审批权限如何划分"，黄金相关集合 10 个 chunk（chk-0003、chk-0006、chk-0009、chk-0010、chk-0013、chk-0014、chk-0016、chk-0017、chk-0018、chk-0025），Top5 命中为 chk-0006、chk-0003、chk-0009、chk-0018、chk-0026，recall@3 为 0.3，mrr 为 1.0；第二条问题"报销时限是多久"，黄金集合 4 个 chunk（chk-0001、chk-0002、chk-0003、chk-0005），Top5 命中为 chk-0005、chk-0003、chk-0004、chk-0001、chk-0002，recall@3 为 0.5，mrr 为 1.0。

26.2 引用与忠实度：`citation_accuracy` 为 0.8，`faithfulness_proxy` 为 0.6471。26.3 Wiki 质量：`wiki_coverage` 为 1.0，`wiki_accuracy` 为 1.0。26.4 口径边界备注逐字为："忠实度代理是词项覆盖，非 NLI 判断；BLEU/ROUGE 为简化实现，不能替代真实离线评测"。

需要如实说明三处口径：其一，recall@3 分母是黄金集合大小，第一条黄金 10 个、Top3 命中 3 个故为 0.3，第二条黄金 4 个、Top3 命中 2 个故为 0.5；其二，mrr 两条都为 1.0 表示首个黄金命中都排在第 1 位，与 recall 高低无关；其三，wiki_coverage 为 1.0 只表示三个黄金概念（审批、报销、供应商）在 Wiki 标题或正文中出现，wiki_accuracy 为 1.0 只表示三个事实词项在来源文本中有子串支撑，均不代表 Wiki 页面无事实错误。可做的小实验（不改快照）：把第一条黄金集合缩减为 Top5 已命中的三个 chunk，观察 recall@3 是否变为 1.0；再把检索列表顺序整体倒序，观察 MRR 是否下降。

### 五、自测题与答案

1. 真实侧 `RetrievalMetrics` 结构体包含哪六个检索指标字段？截断位置固化在哪里？
答：precision、recall、ndcg3、ndcg10、mrr、map 六个字段；ndcg 的截断位置 3 与 10 直接固化在字段名里，结构体没有可配置 k 字段（见 `internal/types/evaluation.go#L61-L69`）。

2. `recall_at_k` 在黄金相关集合为空时返回什么？为什么？
答：返回 0.0；函数先判 `if not relevant: return 0.0`，避免交集大小除以黄金大小造成除零（`mini_weknora/evalmetrics.py` recall_at_k）。

3. MRR 指标如何对命中排名计分？黄金命中排在第 2 名、第 1 名未命中时 MRR 是多少？
答：遍历检索列表从排名 1 开始，首个黄金命中返回 1/rank，未命中返回 0.0；第 2 名命中时 MRR 为 0.5。快照两条 case 的 mrr 均为 1.0，对应首个黄金命中都在第 1 位。

4. 真实产品侧 Wiki 质量以哪四类 lint 问题呈现？mini 的 wiki 覆盖率与准确率数值度量与它们是什么关系？
答：六类为 orphan_page、broken_link、stale_ref、missing_cross_ref、empty_content、duplicate_slug（孤儿页、死链、陈旧引用、缺交叉引用、空内容、重复 slug）；mini 的 `wiki_coverage`、`wiki_accuracy` 是为教学补的词项级数值度量，不替代真实 lint 的可定位问题清单（`internal/application/service/wiki_lint.go#L13-L22`）。

5. 为什么本章快照里的召回率、忠实度代理数值不能外推为真实语义效果？
答：嵌入是 HashEmbedding 词哈希分桶、无语义相似度，词面不重合的文档仍可能非零余弦；faithfulness_proxy 是词项覆盖而非 NLI 判断，BLEU/ROUGE 为简化实现。指标数值只作为 mini 实测口径，不能与真实离线评测结果直接对比（DEMO_ISSUES ISSUE-04、ISSUE-14）。

## 第 27 章 端到端评测：RAG 与 Agent 两套指标、人工抽检

### 一、本章目标与前置

本章目标有四点：第一，分清真实 WeKnora 端到端评测的两套指标——RAG 检索六项与生成六项，生成指标为 BLEU-1、BLEU-2、BLEU-4、ROUGE-1、ROUGE-2、ROUGE-L，结构体定义在 `internal/types/evaluation.go`；第二，理解 mini 侧补充的 Agent 评测指标（工具成功率）与忠实度代理、拒答准确率属于教学镜像口径，真实代码侧没有对应的 Agent 评测实现；第三，掌握端到端评测的三段式组织：RAG 批次指标、Agent 运行指标、人工抽检表，以及三段各自回答的问题；第四，明确一个现状限制：真实侧评测结果存进程内内存 map，不落库，进程重启后历史评测详情取不到，讲义与面试表达都要把这一点讲成现状限制，而不是缺陷推断。

前置知识：已完成第 11 章 RAG 问答模式、第 12 章 ReAct Agent 模式、第 26 章检索与 Wiki 质量指标，知道标准 RAG 问答走检索→拼 prompt→脚本模型生成，Agent 走 Thought/Action/Observation 循环调用工具。本章 demo 仍在 mini 内存环境离线跑，快照为 `outputs/expected/demo_27_e2e_eval.txt`。

端到端评测与单段评测的差别在于：检索评测只看命中排序，生成评测只看回答与标准答案的重合，端到端评测要把"检索证据是否足够、系统是否拒答、Agent 工具是否成功、回答是否可信"串成一条流水线记录。真实侧评测流程是加载数据集 QA 对 → 选知识库与聊天、重排模型 → 跑检索 → 重排 → 生成 → 按计算器逐项打分；评测任务有 pending、running、success、failed 四个状态，记录总数与已完成数。需要特别强调：真实代码 `internal/application/service/metric/` 目录只实现了 bleu、common、map、mrr、ndcg、precision、recall、rouge、rouge_score 九个计算器，没有工具成功率、任务完成率、轨迹打分、忠实度、引用准确率等 Agent 或生成可信度指标，这些在 mini 内核里由教学函数与人工抽检表承担。

三段式评测在工程上各自对应不同的回归动作。RAG 批次指标回归检索与拼装链路：检索召回不足看 recall，回答与标准答案偏离看 BLEU、ROUGE；Agent 指标回归工具链路：工具调用是否成功、是否在步数内收口；人工抽检兜底指标看不见的部分：回答是否越界、引用是否对得上、证据是否被曲解。真实项目中三段要分别设基线与告警阈值，单看生成重合度上升，可能只是模型学会套标准答案措辞，检索证据其实更差。mini 案例把三段压成三张表：批次行记录问题、拒答判定与 recall@3，Agent 行记录状态与使用工具，抽检行记录回答与引用数、人工结论占位。

评测任务状态机还有两个细节：类型名在真实代码里写作 `EvaluationStatue`，是历史遗留拼写，不是新引入的 typo；EvalState 阶段机从 Begin 经 QA 对加载、数据集处理、嵌入、向量检索、重排到 Complete，评测详情记录每个阶段进度。任务状态与评测详情是两层：任务行可持久化，详情指标留在内存 map，这也是重启后历史详情取不到、但任务记录仍在的原因。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| GenerationMetrics | 真实侧生成指标结构体：BLEU1、BLEU2、BLEU4、ROUGE1、ROUGE2、ROUGEL 六个字段 | `internal/types/evaluation.go` |
| BLEU | n-gram 精度指标：BLEU-1/2/4 分别看一元、二元、四元重合度；真实侧用第三方 NLP 库计算，mini 为简化精度几何平均 | `internal/application/service/metric/bleu.go` / `mini_weknora/evalmetrics.py` |
| ROUGE-L | 最长公共子序列 F1，衡量回答与标准答案的最长公共序列覆盖；mini 为 LCS 的 F1 简化实现 | `internal/application/service/metric/rouge.go` / `mini_weknora/evalmetrics.py` |
| refusal_accuracy | 拒答准确率：预测拒答与标注拒答一致的比例；预测与标注列表为空返回 0.0 | `mini_weknora/evalmetrics.py` |
| agent_tool_success | Agent 工具成功率：成功工具调用数除以工具调用总数；是 mini 补充指标，真实代码无对应实现 | `mini_weknora/evalmetrics.py` |
| evaluationMemoryStorage | 真实侧评测详情的进程内内存 map，按任务 ID 存取 EvaluationDetail；不落库，重启丢失 | `internal/application/service/evaluation.go` |
| EvaluationTask | 评测任务记录：任务 ID、租户、数据集 ID、开始时间、状态、错误信息、总数与已完成数 | `internal/types/evaluation.go` |
| 人工抽检表 | 人工判定列留待标注的抽检记录：问题、回答、引用数、忠实度初判、人工结论；mini 以占位口径演示表格形态 | `mini_weknora` / `demos/demo_27_e2e_eval.py` |

### 三、真实源码逐段讲解

先看真实侧生成指标结构体。`GenerationMetrics` 六个字段对应六个生成质量计算器，BLEU 三个粒度、ROUGE 两个粒度加长公共序列，全部 `float64`。

**`internal/types/evaluation.go · 第 72–84 行`（真实源码）**

```go
type GenerationMetrics struct {
	BLEU1 float64 `json:"bleu1"` // BLEU-1 score
	BLEU2 float64 `json:"bleu2"` // BLEU-2 score
	BLEU4 float64 `json:"bleu4"` // BLEU-4 score

	ROUGE1 float64 `json:"rouge1"` // ROUGE-1 score
	ROUGE2 float64 `json:"rouge2"` // ROUGE-2 score
	ROUGEL float64 `json:"rougel"` // ROUGE-L score
}

// EvalState represents different stages of evaluation process
type EvalState int

```

这段定义与检索结构体对称：生成指标只度量回答与标准答案的文本重合度，不判断回答是否忠实于本轮证据、引用是否准确、Agent 任务是否完成。真实侧评测路由上，触发评测需要 Admin 角色，读取评测结果允许 Viewer，评测驱动 LLM 调用有成本，因此纳入独立 API key 能力 `apiKeyRunEvaluations`；POST 触发、GET 取结果，两条权限线分开。

再看评测结果的存储形态。`evaluationMemoryStorage` 持有一个 `map[string]*types.EvaluationDetail` 与读写锁，`register` 按任务 ID 写入详情，`get` 按任务 ID 读取，找不到返回 `task not found`。

**`internal/application/service/evaluation.go · 第 60–77 行`（真实源码）**

```go
type evaluationMemoryStorage struct {
	store map[string]*types.EvaluationDetail // Map of taskID to evaluation details
	mu    *sync.RWMutex                      // Read-write lock for concurrent access
}

func newEvaluationMemoryStorage() *evaluationMemoryStorage {
	res := &evaluationMemoryStorage{
		store: make(map[string]*types.EvaluationDetail),
		mu:    &sync.RWMutex{},
	}
	return res
}

func (e *evaluationMemoryStorage) register(params *types.EvaluationDetail) {
	e.mu.Lock()
	defer e.mu.Unlock()
	logger.Infof(context.Background(), "Registering evaluation task: %s", params.Task.ID)
	e.store[params.Task.ID] = params
```

这里必须讲清现状取舍：评测详情是进程内内存结构，不写数据库表，多副本之间也不共享；进程重启后历史评测结果取不到，评测任务状态记录可以持久化，但详细指标详情随内存消亡。讲义引用这一点时表述为"现状限制：评测结果不落库"，不能写成"评测结果被数据库持久化"，也不能推断真实侧评测能力弱于其他产品——这是该版本的实现选择，后续版本可能调整。

指标计算器以注册表方式装配：`metricCalculators` 是计算器与字段访问器的结构体切片，检索六项在前、生成六项在后，新增指标加一个 calculator 与对应字段访问器即可。真实目录下没有 Faithfulness、CitationAccuracy、AgentToolSuccess、TaskCompletion 这类计算器，第 26 章提到的引用准确率、忠实度代理，以及本章的工具成功率，都不在这个注册表内。

mini 侧补的拒答准确率与工具成功率是两个确定性布尔比对函数。

**`mini_weknora/evalmetrics.py · 第 59–64 行`（mini 内核）**

```python
def refusal_accuracy(predicted_refusal: Sequence[bool], gold_refusal: Sequence[bool]) -> float:
    """拒答准确率：预测拒答与标注拒答一致的比例。"""
    if not predicted_refusal:
        return 0.0
    correct = sum(1 for p, g in zip(predicted_refusal, gold_refusal) if p == g)
    return correct / len(predicted_refusal)
```

`refusal_accuracy` 把预测拒答列表与标注拒答列表逐一对齐，相等计数除以总数，列表为空返回 0.0；它回答的是"系统在该拒答时是否拒答、不该拒答时是否硬答"，与回答质量无关。Agent 工具成功率函数同样是布尔序列平均。

**`mini_weknora/evalmetrics.py · 第 136–140 行`（mini 内核）**

```python
def agent_tool_success(tool_results: Sequence[bool]) -> float:
    """Agent 工具成功率：成功工具调用数 / 工具调用总数。"""
    if not tool_results:
        return 0.0
    return sum(1 for ok in tool_results if ok) / len(tool_results)
```

`agent_tool_success` 接收每条工具调用是否成功的布尔序列，成功数除以总数；它只覆盖工具调用成功这一个侧面，不度量任务完成度、规划合理性、轨迹长度或证据充分性。必须明确：真实 WeKnora 代码侧没有 Agent 评测指标，mini 的工具成功率、忠实度代理、引用准确率、拒答准确率都是教学镜像，用于在离线 demo 里把端到端评测的三段结构演示出来；面试或项目汇报中不能表述为"真实平台内置 Agent 评测"。

人工抽检是第三段，且不可由指标替代。模型生成的回答是否忠实于证据、引用编号是否对得上、措辞是否越界，离线指标难以判定，需要人工按抽检表逐条核对；mini 抽检表的人工判定列以"待人工核""待标注"占位，演示表格字段形态，不预填人工结论。

三段评测在迭代中的分工也不同：检索六项指标用于回归摄取、分块、嵌入与检索排序的变化，回答一旦变差先看召回是否下滑；生成六项指标用于回归提示拼装与脚本或模型措辞，重合度下降不直接等同于检索退化；Agent 与人工抽检用于兜底工具可用性、证据忠实性与边界表达。真实侧任务状态机把这些阶段串在一次评测运行里，mini 则用三张表分别承载，便于离线复现每一段的输入输出契约。理解这一分工后，再看任何评测报告都应先问清楚指标属于哪一段、真值由谁标注、结果是否随重启保留，而不是只看总分升降。

### 四、动手验证

对应 demo 为 `demos/demo_27_e2e_eval.py`，快照为 `outputs/expected/demo_27_e2e_eval.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_27
```

快照实测结果逐字核对如下。27.1 RAG 批次评测两条样本：第一条问题"审批权限如何划分"，gold_refusal 为 false、pred_refusal 为 false，recall@3 为 0.3；第二条问题"和本制度无关的外星法律"，gold_refusal 为 true、pred_refusal 为 true，recall@3 为 0.0；`refusal_accuracy` 为 1.0。27.2 Agent 工具成功率：两次运行状态均为 completed，使用工具均为 ["kb_search"]，`tool_success` 为 1.0。27.3 人工抽检表两条：问题"审批权限如何划分"，回答"按职级与金额分级审批"，引用数 1，faithfulness 为"待人工核"，human_verdict 为"待标注"；问题"报销时限是多久"，回答"费用发生后规定时限内提交"，引用数 1，faithfulness 为"待人工核"，human_verdict 为"待标注"。

需要说明三处口径：其一，第二条样本 recall@3 为 0.0 是因为查询词"外星"在制度语料中无相关 chunk，检索为空与拒答判定一致；其二，`tool_success` 为 1.0 只表示两次 Agent 运行的工具调用均返回了内容，不代表回答内容正确，Agent 运行状态 completed 只表示循环正常收口；其三，抽检表两条记录的人工结论留空，快照不承载人工判定结果，真实项目中抽检结论需要人工填写后再汇总。人工抽检在真实项目中的落地方式是一张评审表：每行绑定问题、检索证据、模型回答与引用 chunk，评审人按证据对应、措辞越界、事实错误、拒答恰当四类勾选；抽检样本从批次指标分布里分层抽取，召回低的问题、拒答边界样本、高分样本都要覆盖。评审结论回流后再决定是补标注、调分块、修检索还是改回答提示。mini 抽检表把人工列留成占位，因为离线环境没有评审人也不接标注库；表结构本身对应真实评测里"指标之外的可信度复核"这一环，不能把占位行误读成真实人工已标注结论。

可做的小实验（不改快照）：把第一条样本的 pred_refusal 改为 true，观察 refusal_accuracy 是否从 1.0 降到 0.5；再构造一次工具抛错的运行，观察工具成功率随成功布尔序列如何变化。

### 五、自测题与答案

1. 真实侧生成指标 `GenerationMetrics` 包含哪六个字段？它们度量的是什么重合度？
答：BLEU1、BLEU2、BLEU4、ROUGE1、ROUGE2、ROUGEL；度量模型回答与标准答案之间的 n-gram 与最长公共序列重合度，不判断忠实性或引用准确性（`internal/types/evaluation.go#L72-L84`）。

2. 真实侧评测结果存在哪里？进程重启后会发生什么？
答：存在 `evaluationMemoryStorage` 的进程内内存 map，按任务 ID 存取 EvaluationDetail；不落库，进程重启后历史评测详情取不到（`internal/application/service/evaluation.go#L60-L77`）。

3. 触发评测与读取评测结果分别需要什么角色？为什么评测调用被纳入独立 API key 能力？
答：POST 触发评测为 Admin 角色，GET 读取结果为 Viewer 角色；评测驱动 LLM 调用有成本，因此纳入 `apiKeyRunEvaluations` 独立 API key 能力（`internal/router/routes_infra.go#L96-L99`）。

4. mini 的 `agent_tool_success` 度量什么？为什么它不能表述为真实平台内置的 Agent 评测指标？
答：度量成功工具调用数除以工具调用总数；真实代码 `internal/application/service/metric/` 目录只有检索与生成六项计算器，没有工具成功率、任务完成率、轨迹打分等 Agent 指标，该函数是 mini 教学镜像（`mini_weknora/evalmetrics.py#L136-L140`）。

5. 人工抽检表在端到端评测中承担什么作用？为什么离线指标不能替代人工抽检？
答：抽检表逐条记录问题、回答、引用数、忠实度初判与人工结论，覆盖指标难以判定的证据忠实性、引用对应与措辞越界；忠实度、引用准确等需要对照证据与人工判断，离线 n-gram 重合指标无法替代，mini 抽检表人工列以"待人工核""待标注"占位。

## 第 28 章 综合案例：制度文档→知识库→Wiki→Agent 问答→渠道分发

### 一、本章目标与前置

本章目标有四点：第一，把前面各章的摄取链路、Wiki 生成、Agent 编排与渠道分发串成一条完整的企业制度问答闭环，看清每一段在真实产品里对应的路由入口与服务模块；第二，在案例中落实两租户隔离：两个租户各自拥有独立知识库，跨租户读取对方知识库返回未找到，不泄漏目标是否存在；第三，掌握综合案例的领域对象归属：制度文档挂在知识库下，Chunk 挂在文档下，Wiki 页面挂在知识库下，会话挂在用户与租户下，Agent 工具绑定知识库检索能力，渠道会话映射到对应问答服务；第四，理解案例中哪些是真实源码锚点、哪些是 mini 离线镜像，快照数字只来自 mini 运行结果。

前置知识：已完成第 3 章上传与异步链路、第 5 章分块与知识建模、第 13/14 章 Wiki 生成与维护、第 12 章 ReAct Agent、第 20 章多租户与 RBAC、第 23 章渠道适配。案例语料为 6 篇企业制度文档：差旅费报销制度、采购管理办法、信息安全管理制度、考勤与休假管理制度、供应商准入与考核办法、研发项目立项管理办法，逐字原文见 `_work/CORPUS.md` 与 `demos/_support.py` 的 `POLICY_CORPUS`。快照为 `outputs/expected/demo_28_capstone_policy_docs.txt`。

综合案例回答的是一个典型私有化部署诉求：企业内部制度分散在多个文档里，员工需要按制度条文问答，管理方需要维护一套可溯源、可分发、可隔离的知识平台。真实产品链路是：文档经文件、URL 或手工三个入口进入知识库，异步完成解析、分块、嵌入、入库；Wiki 由知识库 chunk 抽取实体、概念、关系生成互链页面；问答分标准 RAG 与会话式 Agent 两条 POST 入口；外部 IM 渠道经回调归一化后映射到会话，复用同一套问答编排；同一知识库内容也可经 MCP 端点暴露给外部客户端。mini 案例用内存仓储、脚本模型与内存适配器把这条链路压缩为可离线运行的契约演示。

案例按职能部门把六篇制度归到两个租户：租户 A 对应制度一部，收差旅费报销、采购管理、信息安全、考勤休假、供应商准入、研发项目立项六篇；租户 B 对应制度二部，只收信息安全一篇作为隔离对照。这样设计有两个教学目的：一是让摄取、Wiki、Agent、渠道四段在同一知识库上连续跑通，看清对象如何逐级挂接；二是把跨租户隔离作为第五段单独验证，避免多租户只在权限矩阵里出现而不在真实读取链路上落地。案例不接真实 LLM、不接真实向量库，所有打分由脚本嵌入与词桶共现给出，链路顺序与对象归属与真实产品对齐，数值只用于演示指标计算与隔离行为。

六篇制度各自覆盖不同问答域：差旅费报销回答出差申请、交通住宿与时限；采购管理回答采购方式、报价评审与流程；信息安全回答账号权限、数据分级与传输；考勤休假回答请假流程与休假规则；供应商准入回答考核与退出；研发项目立项回答里程碑与验收。问答时检索命中的 chunk 可能跨篇，引用编号按命中顺序列出，回答正文按证据段落拼装，不编造语料之外的政策金额与天数。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 摄取链路 | 文档从进入知识库到可被检索的阶段序列：parse、chunk、embed、index、publish | `mini_weknora/tasks.py` |
| 知识库归属 | 知识库绑定租户与创建者，文档、Chunk、Wiki 页面都挂在知识库之下，跨租户按归属隔离 | `mini_weknora/store.py` |
| 上传三入口 | 真实侧知识库下文件上传、URL 导入、手工录入三个 POST 入口，均过 KB 写权限校验 | `internal/router/routes_knowledge.go` |
| Wiki 页面与图谱 | 由 chunk 抽取实体与共现关系生成的互链 Markdown 页面，图谱由节点与边构成 | `mini_weknora/wiki.py` |
| ReAct Agent 挂载工具 | Agent 注册知识库检索工具，循环中调用工具取回证据，按步数与无新证据条件收口 | `mini_weknora/agent.py` |
| 渠道适配器 | 把各 IM 原始事件归一化为入站消息，把回答与引用格式化为渠道卡片或纯文本 | `mini_weknora/channels.py` |
| 跨租户隔离 | 跨租户读取对方知识库返回 NotFoundError，不泄漏资源存在性；仓储查询先按 tenant_id 过滤 | `mini_weknora/store.py` |
| MCP 对外分发 | 同一知识库内容可经内置 MCP 端点暴露给外部客户端，ask 工具复用服务端会话与默认 Agent | `internal/mcpserver/server.go` |

### 三、真实源码逐段讲解

先看真实侧知识库的三个上传入口。文件、URL、手工三条 POST 都挂在 `/knowledge-bases/:id/knowledge` 组下，前面先过属主或 Admin 校验，再过 KB 写权限校验；手工入口对应手工录入条目，URL 入口对应网页抓取后入库，文件入口对应本地上传。

**`internal/router/routes_knowledge.go · 第 70–75 行`（真实源码）**

```go
	kb := g.apiKeyGroup(r.Group("/knowledge-bases/:id/knowledge"), apiKeyIngest(apiKeyFullAccess()))
	kbRead := kb.With(apiKeyRetrieve(apiKeyFullAccess()))
	{
		kb.POST("/file", g.OwnedKBOrAdmin(), g.KBAccessWrite("id"), handler.CreateKnowledgeFromFile)
		kb.POST("/url", g.OwnedKBOrAdmin(), g.KBAccessWrite("id"), handler.CreateKnowledgeFromURL)
		kb.POST("/manual", g.OwnedKBOrAdmin(), g.KBAccessWrite("id"), handler.CreateManualKnowledge)
```

这组路由之后进入第 3 章讲过的异步链路：任务入队，DocReader 解析，分块嵌入，索引入库，文档状态沿 pending、processing、finalizing、completed 流转。案例里 6 篇制度文档一次性走完这条链路，mini 侧由 `_support.ingest_policy` 逐篇调用 parse、chunk、embed、index、publish 五个阶段，Chunk 归属到各自独立的 Knowledge，不跨文档复用 knowledge_id。

再看问答侧两条入口。标准 RAG 问答与 Agent 问答是两个独立 POST 路由，同一会话上下文可选择走标准检索问答，也可选择走 ReAct Agent 编排；另有无会话的纯检索入口。

**`internal/router/routes_chat.go · 第 154–162 行`（真实源码）**

```go
	{
		knowledgeChat.POST("/:session_id", handler.KnowledgeQA)
	}

	// Agent-based chat
	agentChat := g.apiKeyGroup(r.Group("/agent-chat", g.Viewer()), apiKeyChat(apiKeyFullAccess()))
	{
		agentChat.POST("/:session_id", handler.AgentQA)
	}
```

真实侧 KnowledgeQA 走检索证据拼装回答，AgentQA 走工具循环；会话先经 `/sessions` 创建，消息归属会话与租户。案例中 Agent 挂载 `kb_search` 工具，工具内部调检索链路取回 chunk 首句作为观察；标准 RAG 服务则直接拼证据 prompt 由脚本模型生成回答。两条入口共用同一套检索与引用函数，差异在编排方式。

mini 侧 Wiki 生成把 chunk 按实体归并，同一实体下的 chunk 正文汇成页面，共现关系汇成互链与图谱边。

**`mini_weknora/wiki.py · 第 44–88 行`（mini 内核）**

```python
        self.retriever = retriever

    def build_wiki(self, tenant_id: str, kb_id: str) -> Dict[str, Any]:
        chunks = self.store.list_chunks(tenant_id, kb_id)
        if not chunks:
            raise NotFoundError(f"no chunks in kb {kb_id} for wiki generation")
        entity_to_chunks: Dict[str, List[Chunk]] = {}
        relations: List[Dict[str, str]] = []
        for chunk in chunks:
            ents = _entities_from_chunk(chunk)
            for ent in ents:
                entity_to_chunks.setdefault(ent, []).append(chunk)
            for a, b in zip(ents, ents[1:]):
                relations.append({"subject": a, "relation": "related_to", "object": b})

        pages: List[WikiPage] = []
        toc: List[Dict[str, str]] = []
        seq = 0
        for ent, ent_chunks in entity_to_chunks.items():
            seq += 1
            page_id = f"wiki-{seq}"
            body = "\n".join(f"- {c.content}" for c in ent_chunks)
            links = sorted({other for rel in relations for other in (rel["subject"], rel["object"]) if other != ent})
            linked = "\n".join(f"- [[{l}]]" for l in links)
            markdown = f"# {ent}\n\n{body}\n\n## 相关条目\n{linked}"
            page = WikiPage(
                id=page_id,
                tenant_id=tenant_id,
                kb_id=kb_id,
                title=ent,
                markdown=markdown,
                entities=list(entity_to_chunks.keys()),
                relations=relations,
                version=1,
            )
            self.store.add_wiki_page(page)
            self.store.save_wiki_version(page_id, markdown, note="initial")
            pages.append(page)
            toc.append({"id": page_id, "title": ent})

        graph = {"nodes": [{"id": e, "chunks": len(cs)} for e, cs in entity_to_chunks.items()], "edges": relations}
        return {"pages": [self._page_dict(p) for p in pages], "graph": graph, "toc": toc}

    @staticmethod
    def _page_dict(page: WikiPage) -> Dict[str, Any]:
```

`build_wiki` 先列出知识库 chunk，按实体归并到 `entity_to_chunks`，相邻实体构成 related_to 关系；每个实体生成一个 WikiPage，正文汇聚相关 chunk，相关条目列出互链；图谱节点带 chunk 计数，边为关系列表。空知识库直接抛 NotFoundError。案例 6 篇制度文档经此产出 21 个 Wiki 页面、27 条图谱边。需要注意：mini 实体来自标题词与共现规则，不是 NER 模型，冲突检测只识别固定反义词对，Wiki 抽取的覆盖有限（DEMO_ISSUES ISSUE-08）。

渠道分发在 mini 侧由适配器与路由完成。适配器把入站消息归一化，回复按 plain、card、markdown 三种风格格式化；案例使用企业微信卡片风格，答案加粗，引用逐条列出版本与 chunk id。

**`mini_weknora/channels.py · 第 39–67 行`（mini 内核）**

```python
class ChannelAdapter:
    """单渠道适配器：payload 归一化 + 回复格式化。"""

    def __init__(self, kind: str, style: str = "markdown") -> None:
        if kind not in CHANNELS:
            raise ValidationError(f"unknown channel: {kind}")
        self.kind = kind
        self.style = style

    def normalize_inbound(self, payload: Dict[str, Any]) -> InboundMessage:
        """把各渠道原始事件体归一化为 InboundMessage。"""
        text = str(payload.get("text") or payload.get("content") or "")
        user_id = str(payload.get("user_id") or payload.get("open_id") or "unknown")
        return InboundMessage(channel=self.kind, user_id=user_id, text=text, raw=payload)

    def format_reply(self, answer: str, citations: List[Dict[str, Any]]) -> str:
        """按渠道风格拼回复。"""
        if self.style == "plain":
            citation = " ".join(f"[#{c['index']}]" for c in citations)
            return f"{answer} {citation}".strip()
        if self.style == "card":
            lines = [f"**{answer}**"]
            for c in citations:
                lines.append(f"- [{c['index']}] {c['chunk_id']}")
            return "\n".join(lines)
        citation = "\n".join(f"[{c['index']}] {c['kb_id']} / {c['chunk_id']}" for c in citations)
        return f"{answer}\n\n引用：\n{citation}" if citation else answer


```

真实侧渠道回调在认证中间件之前注册，靠各平台自身签名校验，入站消息归一化后按 user 或 thread 模式解析会话；适配器目录 9 个，lark 复用 feishu 适配器只换 API host。mini 适配器不做 webhook 解密与卡片 schema，card/plain/markdown 三风格是通用占位。案例的渠道回复复用租户 A 的 RAG 服务与 Agent，不另建一套检索。

对外分发的另一条路径是 MCP。真实侧内置 MCP server 注册 12 个工具：9 个只读工具（列知识库、列文档、按文档取 chunk、列 Wiki、取页面、页面图谱、检索 chunk、问知识库、取页面版本历史）加 3 个写工具（文档条目增改删，即 add/update/delete document）；ask 工具内部复用服务端会话与默认 Agent，外部客户端拿到的知识与界面问答同源。写工具对应 Wiki 页面变更，受属主或 Admin 与 KB 写权限约束，对外暴露前还要做凭据白名单与审批闸门配置。案例不直接演示 MCP 工具调用，但渠道分发与 MCP 分发共享同一套知识库、Wiki 与 Agent 服务，这是知识平台区别于单点问答脚本的关键：内容维护一次，多条出口复用。

### 四、动手验证

对应 demo 为 `demos/demo_28_capstone_policy_docs.py`，快照为 `outputs/expected/demo_28_capstone_policy_docs.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_28
```

快照实测结果逐字核对如下。28.1 租户 A 全链路摄取：知识库名"制度一部知识库"，6 篇文档，26 个 Chunk。28.2 Wiki 页面与图谱：21 个页面，27 条边。28.3 Agent 挂载知识库检索工具：运行状态 completed，步数 2，使用工具 ["kb_search"]。28.4 渠道分发（企业微信卡片风格）：答案正文由禁止事项、出差申请与审批权限、采购方式与报价评审、请假流程、里程碑与验收等制度段落拼成，引用五条：[1] chk-0006、[2] chk-0003、[3] chk-0009、[4] chk-0018、[5] chk-0026。

28.5 租户 B 隔离：知识库名"制度二部知识库"，1 篇文档（信息安全管理制度），4 个 Chunk；租户 B 读取租户 A 知识库被拦截，异常类型 NotFoundError，文案"kb kb-1 not found"；租户 B 自身检索命中 4 个 chunk，均属 kb-2、文档 doc-7：chk-0030 分数 1.327056，chk-0029 分数 2.944177，chk-0028 分数 0.763738，chk-0027 分数 0.015625，命中内容覆盖账号与权限、数据分级与传输、适用范围、标题段。

需要说明三处口径：其一，租户 B 只摄取信息安全管理制度一篇，其命中 chunk 与租户 A 的 26 个 chunk 在索引内按 kb_id 过滤，分数差异来自词桶共现，不代表真实语义相关度；其二，跨租户拦截抛 NotFoundError 而非 PermissionDeniedError，设计上不泄漏对方知识库存在与否，与真实侧访问解析的 404/403 区分原则一致；其三，渠道回复正文是脚本模型按证据拼装的演示文本，引用 chunk id 与检索命中一致，回答措辞不代表真实大模型生成质量。可做的小实验（不改快照）：让租户 B 直接检索租户 A 相关查询词，观察命中集合是否仍只落在 kb-2 的四个 chunk；再把渠道适配器风格改为 plain，观察回复格式如何变化。

回看这条闭环可以按对象归属逐层追踪：六篇文档先挂到租户 A 的知识库下，分块后的 Chunk 归属到具体 Knowledge，Wiki 页面归属到知识库与实体，Agent 会话归属到用户与租户，渠道会话映射回同一 RagService。任何一层归属断裂都会表现为检索为空、引用丢失或跨租户不可见，而不是接口报错。案例把两租户并排运行，正是为了在同一份 demo 里同时演示正向链路与隔离边界；读者复现时若只跑单租户，能看到问答与 Wiki，但隔离行为需要租户 B 的对照用例才能验证。

### 五、自测题与答案

1. 综合案例中 6 篇制度文档在租户 A 侧各摄取为多少文档与多少 Chunk？Wiki 产出多少页面与多少图谱边？
答：6 篇文档、26 个 Chunk；Wiki 产出 21 个页面、27 条边（快照 `demo_28_capstone_policy_docs.txt` 28.1、28.2）。

2. 真实侧知识库文档上传的三个 POST 入口分别是什么？入口前经过哪两道权限校验？
答：文件上传 CreateKnowledgeFromFile、URL 导入 CreateKnowledgeFromURL、手工录入 CreateManualKnowledge；前面先过属主或 Admin 校验（OwnedKBOrAdmin），再过 KB 写权限校验（KBAccessWrite）（`internal/router/routes_knowledge.go#L70-L75`）。

3. 标准 RAG 问答与 Agent 问答在真实侧分别对应哪个路由？两者复用什么底座？
答：KnowledgeQA 挂在 knowledgeChat 组 `/:session_id`，AgentQA 挂在 agentChat 组 `/:session_id`；两者共用同一套检索、证据拼装与引用函数，差异在编排方式，标准 RAG 直接拼证据回答，Agent 走工具循环（`internal/router/routes_chat.go#L154-L162`）。

4. 案例中跨租户读取对方知识库抛什么异常、文案是什么？为什么不用权限不足错误？
答：抛 NotFoundError，文案"kb kb-1 not found"；跨租户访问统一按未找到处理，不泄漏目标资源是否存在，避免跨租户枚举探测。

5. mini 渠道适配器支持哪几种回复风格？真实侧渠道回调与 mini 有什么边界差异？
答：plain、card、markdown 三种；真实侧回调在认证中间件之前注册、靠平台签名校验，9 个适配器目录、lark 复用 feishu；mini 不做 webhook 解密与真实卡片 schema，三风格为通用占位。

## 第 29 章 横向对比：RAGFlow（解析）、WeKnora（知识运营）、Dify（流程）、LlamaIndex（库）

### 一、本章目标与前置

本章目标有四点：第一，按"库、平台、产品"三个定位层级区分 LlamaIndex、Dify、RAGFlow 与 WeKnora 的角色，避免把不同层级的组件放在同一张功能清单上比高低；第二，把 WeKnora 一侧的能力清单逐条挂到真实源码锚点上，区分"类型常量"与"落地实现"、"README 对外口径"与"引擎常量"、"目录文件数"与"注册家数"；第三，理解 RAGFlow、Dify、LlamaIndex 一侧在本教程中只做能力维度静态对照，未核验的单元格统一标 NA，不写具体版本号与未实测数字；第四，形成一张可用于求职讲述的边界对照表，能说清 WeKnora 作为知识运营平台的差异面：摄取与连接器、Wiki 运营、Agent 治理、渠道分发、多租户与部署形态。

前置知识：已完成第一篇到第四篇全部章节，理解 WeKnora 的领域模型、检索链路、Agent 工具、RBAC、审计、加密与部署。RAGFlow 一侧口径引用本系列前一教程《RAGFlow 工程化教程》已锁定的基线：服务端完成 Go 化，DeepDoc 深度解析、Canvas 编排与 Agentic RAG 为其主要特征；本教程不重新核验 RAGFlow 新版本行为。快照为 `outputs/expected/demo_29_compare_products.txt`。

横向对比最容易犯的错误是拿"库"去比"产品"。LlamaIndex 是检索应用开发库，提供文档加载、索引、检索、合成等组件与组合 API，最终应用由开发者编写；Dify 是低代码应用搭建平台，以可视化流程编排连接模型、知识库与工具，面向运营与产品同学配置应用；RAGFlow 是面向深度文档理解的 RAG 产品，解析版面与表格能力是其主要差异面；WeKnora 是知识运营平台，在检索问答之外覆盖 Wiki 生成与维护、Agent 工具与审批、多租户治理、渠道分发与私有化部署。四者可以分层共存，而不是互相替代。

对比口径分两层处理。第一层是定位层级，库、平台、产品的职责边界可以直接讲：库提供可组合构件，平台提供装配与运行环境，产品提供面向业务的完整形态。第二层是能力数量，只有本教程读过源码、数过目录或常量表的一侧才填具体数字；RAGFlow 一侧沿用前一教程已锁定的定性特征，不重新测版本；Dify 与 LlamaIndex 一侧只保留定位描述，厂商数、连接器数、模型支持数等未核验单元格一律标 NA。这样写的好处是讲义可复算：读者按锚点能回到仓库复核每一个数字，未核验部分不会被当成结论传播。

本章对照的十个维度覆盖模型接入、数据源、向量检索、对象存储、渠道、网页搜索、Agent、Wiki、权限与部署，基本对应一套企业知识平台的横向采购清单。学习时要注意每个维度内部仍有口径拆分：厂商目录区分内置家数与 OpenAI 兼容兜底；连接器区分类型常量与落地适配器；向量库区分 README 对外口径与引擎常量；存储区分可枚举提供方与白名单收紧后的子集。把这些拆分写进对照表，比笼统地写"支持多种"更能体现工程判断力。

对比时还要警惕三种常见误读。一是把概念支持当成开箱即用，类型常量只代表产品规划了该类型，目录下没有实现就不能计入可用能力。二是把目录文件数当成接入家数，模型厂商家数要按目录条目核对，不能用前端文件或配置文件数量替代。三是把其他产品的宣传口径写进自己的结论，本教程未核验的三方列统一标 NA，落地选型前应回到官方文档与源码再确认。带着这三条读本章对照表，既能看懂 WeKnora 一侧的实测锚点，也能理解为什么对照表里大量单元格保留 NA。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 定位层级 | 库（提供组件与 API）、平台（提供装配与运行环境）、产品（提供完整业务形态）三级对比口径 | 本章对照口径 |
| Provider 目录 | 模型厂商注册表：31 家内置厂商加 generic OpenAI 兼容兜底；目录文件数不等于注册家数 | `internal/models/catalog/data/models.generated.json` |
| 连接器类型常量 | 数据源类型字符串常量共 20 个，含未实现占位；与落地实现目录分开统计 | `internal/types/datasource.go` |
| 落地适配器 | 连接器目录中真正有实现的 11 个：confluence、dingtalk、feishu、gitlab、ima、nextcloud、notion、rss、seafile、wecomdrive、yuque | `internal/datasource/connector/` |
| 向量引擎常量 | 检索引擎类型常量共 11 个，其中 legacy/experimental 不计入可注册后端；README 对外口径 8 种 | `internal/types/retriever.go` |
| 对象存储提供方 | local、minio、cos、tos、s3、oss、ks3、obs 共 8 种，可由 env 收紧为白名单子集 | `internal/storageallowlist/allowlist.go` |
| 渠道平台常量 | IM 平台常量 10 个，适配器实现目录 9 个，lark 复用 feishu 适配器 | `internal/im/adapter.go` |
| 知识 Wiki | 实体、概念、关系抽取生成互链 Markdown 页面，配套版本维护、冲突检测与 lint 问题清单 | `internal/application/service/wiki_page.go` |
| RBAC 两级体系 | 租户角色四级 owner/admin/contributor/viewer（40/30/20/10）与组织角色三级 admin/editor/viewer（3/2/1）正交叠加 | `internal/types/tenant_member.go`、`internal/types/organization.go` |

### 三、真实源码逐段讲解

先看连接器的真实口径。`datasource.go` 定义 20 个连接器类型常量，其中 GitHub、GoogleDrive、OneDrive、WebCrawler、Slack、IMAP 等在连接器目录下没有实现，属于预留类型；落地实现目录 11 个。

**`internal/types/datasource.go · 第 21–47 行`（真实源码）**

```go
	ConnectorTypeFeishu = "feishu"
	// ConnectorTypeLark is Feishu's international edition (open.larksuite.com).
	// It shares the Feishu connector; only the API host and tenant differ.
	ConnectorTypeLark = "lark"
	// ConnectorTypeFeishuDrive is the Feishu Drive (云盘) mode: syncs documents
	// under a user-supplied Drive folder_token, as opposed to a Wiki space.
	// Shares the feishu connector package; only resource enumeration + fetch differ.
	ConnectorTypeFeishuDrive = "feishu_drive"
	// ConnectorTypeLarkDrive is the Lark (international) Drive mode, the
	// international counterpart of ConnectorTypeFeishuDrive.
	ConnectorTypeLarkDrive   = "lark_drive"
	ConnectorTypeNotion      = "notion"
	ConnectorTypeConfluence  = "confluence"
	ConnectorTypeYuque       = "yuque"
	ConnectorTypeGitHub      = "github"
	ConnectorTypeGoogleDrive = "google_drive"
	ConnectorTypeOneDrive    = "onedrive"
	ConnectorTypeDingTalk    = "dingtalk"
	ConnectorTypeWecomDrive  = "wecom_drive"
	ConnectorTypeWebCrawler  = "web_crawler"
	ConnectorTypeSlack       = "slack"
	ConnectorTypeIMAP        = "imap"
	ConnectorTypeRSS         = "rss"
	ConnectorTypeGitLab      = "gitlab"
	ConnectorTypeIMA         = "ima"
	ConnectorTypeSeafile     = "seafile"
	ConnectorTypeNextcloud   = "nextcloud"
```

对比时必须把"类型常量"与"落地实现"分开：常量表是产品规划的类型边界，目录实现是当前可用能力；README 列示的 10 到 11 类连接器与实测目录对齐。mini 的 `CONNECTORS` 只收录 11 个落地目录，FakeConnector 对任意 kind 产出确定性条目，不访问真实 HTTP API。

再看 IM 渠道口径。`adapter.go` 定义 10 个平台常量，注释明确 lark 是 feishu 的国际版，复用同一适配器，只换 API host 与租户；适配器目录因此比常量数少一个。

**`internal/im/adapter.go · 第 10–20 行`（真实源码）**

```go
// Platform identifies an IM platform.
type Platform string

const (
	PlatformWeCom  Platform = "wecom"
	PlatformFeishu Platform = "feishu"
	// PlatformLark is Feishu's international edition (open.larksuite.com).
	// It shares the Feishu adapter; only the API host and tenant differ.
	PlatformLark       Platform = "lark"
	PlatformSlack      Platform = "slack"
	PlatformTelegram   Platform = "telegram"
```

mini 侧渠道常量与落地适配器对齐为 9 个，不含 lark 独立条目；真实侧另有 slack、telegram、mattermost、yunzhijia 等适配器实现。渠道在 WeKnora 体系内是分发层：问答编排复用 RAG 与 Agent 服务，适配器只负责事件归一化、会话映射与回复格式化。

mini 连接器与渠道常量与真实落地目录对照。

**`mini_weknora/datasource.py · 第 27–33 行`（mini 内核）**

```python
CONNECTORS: tuple[str, ...] = (
    "confluence", "dingtalk", "feishu", "gitlab", "ima",
    "nextcloud", "notion", "rss", "seafile", "wecomdrive", "yuque",
)


@dataclass
```

**`mini_weknora/channels.py · 第 23–28 行`（mini 内核）**

```python
CHANNELS: tuple[str, ...] = (
    "wecom", "feishu", "wechat", "dingtalk", "qqbot",
    "slack", "telegram", "mattermost", "yunzhijia",
)


```

这两组常量用于在 demo 里演示注册表与渠道选择的形态，数值与真实落地目录对齐；真实侧还包含连接器鉴权方式、增量能力标签、渠道签名校验等 mini 未建模的部分。

其余 WeKnora 能力清单按锚点逐项展开。模型厂商来自 `models.generated.json`，31 家内置厂商之外另有 generic 条目走 OpenAI 兼容协议兜底，厂商凭据按租户加密存储；不要把目录文件数或配置条数直接当成厂商家数。向量引擎在 `retriever.go` 定义 11 个类型常量，其中 legacy 与 experimental 不计入当前可注册后端，README 对外口径为 8 种可用引擎；neo4j 属于图检索后端，不是向量库，对照时不要并入向量引擎清单。

对象存储在 `storageallowlist/allowlist.go` 枚举 8 种：local、minio、cos、tos、s3、oss、ks3、obs，环境变量 `STORAGE_ALLOW_LIST` 可把可用子集收紧为白名单；本地存储在生产环境只适合演示。网页搜索在 `web_search_provider.go` 定义 16 个类型常量，含内置搜索与外部服务接入占位，具体密钥按服务商单独配置。Agent 形态在 `internal/agent/` 与 `internal/mcpserver/`：ReAct 工具循环负责观察与决策，MCP 接入外部工具，技能目录预置领域提示词与流程，审批闸门在写操作、记忆写入等节点暂停等待确认。

知识 Wiki 在 `internal/application/service/wiki_page.go`：由 chunk 抽取实体、概念与共现关系，生成互链 Markdown 页面，配套页面版本维护、冲突检测与 lint 问题清单；Wiki 不是静态文档，而是随知识库更新的运营产物。RBAC 在 `tenant_member.go` 与 `organization.go`：租户角色 owner、admin、contributor、viewer 对应分值 40、30、20、10，组织角色 admin、editor、viewer 对应 3、2、1，两套体系正交叠加，取两者中允许的最小权限。部署形态在 `docker-compose.yml`、`helm/Chart.yaml` 与 `cmd/desktop`：Compose 编排 24 个服务、16 卷、2 网络，Helm chart 面向 Kubernetes，桌面端基于 Wails 打包。三方产品侧在本教程中未独立核验，对照表中统一标 NA（本教程未核验），不做优劣判断。

### 四、动手验证

对应 demo 为 `demos/demo_29_compare_products.py`，快照为 `outputs/expected/demo_29_compare_products.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_29
```

快照 29.1 静态对照表十行逐字核对：模型厂商，WeKnora 为"31 家 + OpenAI 兼容兜底"，锚点 models.generated.json；数据源连接器为"类型常量 20 / 落地实现 11"，锚点 datasource.go#L21-L47；向量引擎为"README 8 种 / 引擎常量 11"，锚点 retriever.go#L8-L26；对象存储为"8 种（local/minio/cos/tos/s3/oss/ks3/obs）"，锚点 allowlist.go#L7；IM 渠道为"10 常量 / 9 适配器"，锚点 adapter.go#L9-L20；网页搜索为"16 类型常量"，锚点 web_search_provider.go#L19-L34；Agent 形态为"ReAct 工具循环 + MCP + 技能目录 + 审批闸门"，锚点 internal/agent/；知识 Wiki 为"实体/概念/关系抽取 + 互链页面 + 版本维护"，锚点 internal/application/service/wiki_page.go；多租户 RBAC 为"租户四级 40/30/20/10 + 组织三级 3/2/1"，锚点 tenant_member.go#L18-L48；部署形态为"Compose 24 服务 / Helm chart / Wails 桌面端"，锚点 docker-compose.yml。RAGFlow、Dify、LlamaIndex 三列均为 NA（本教程未核验）。

29.2 对比口径声明逐字为：scope" WeKnora 侧只引用仓库实测；三方产品侧 NA 不做优劣判断，避免把未核验信息写进讲义"；note"不把文件数当厂商数；连接器区分类型常量与已实现适配器；向量库区分 README 口径与引擎常量"。

读这张对照表时要按"业务诉求—层级选择—能力核对"三步走。先判断诉求：如果只是在自己的应用里拼检索链路，库层构件就够；如果需要让非开发同学配置应用流程，选平台；如果需要现成的知识运营、渠道与治理形态，再看产品。层级定了之后，能力核对只对同层产品做，跨层比较数量没有意义。再看未核验列：NA 不是否定该能力，而是本教程没有在该版本上读到证据，落地前需要自行核验官方文档与源码。

定位差异可以这样讲：LlamaIndex 是库，开发者用它组装检索链路，不自带多租户、渠道与运营界面；Dify 是流程平台，以可视化节点编排应用，知识库与工具挂在流程节点上；RAGFlow 是解析导向的 RAG 产品，差异面在 DeepDoc 版面、表格与阅读顺序解析；WeKnora 是知识运营平台，差异面在摄取连接器、Wiki 生成维护、Agent 治理、渠道分发与私有化治理。需要避免的表述包括：称 LlamaIndex 为"企业知识库产品"，称 Dify 为"检索算法框架"，或在未核验时为三方产品填写厂商数量、连接器数量等具体数字。可做的小实验（不改快照）：在对照表新增一行"评测体系"，WeKnora 侧填检索六项加生成六项，三方侧保持 NA，体会"只对核验过的一侧下结论"的写法。

### 五、自测题与答案

1. 按定位层级，LlamaIndex、Dify、RAGFlow、WeKnora 分别处于哪一层？
答：LlamaIndex 是检索应用开发库，Dify 是低代码流程编排平台，RAGFlow 是深度文档理解导向的 RAG 产品，WeKnora 是覆盖摄取、Wiki、Agent、渠道与治理的知识运营平台。

2. WeKnora 连接器的 20 个类型常量与 11 个落地实现目录是什么关系？哪些类型属于预留占位？
答：20 个是产品类型边界，11 个是目录中真正有实现的适配器；GitHub、GoogleDrive、OneDrive、WebCrawler、Slack、IMAP 等为预留占位，目录下无实现（`internal/types/datasource.go#L21-L47`、`internal/datasource/connector/`）。

3. IM 渠道为什么常量 10 个、适配器目录 9 个？
答：lark 是 feishu 的国际版，复用 feishu 适配器，只换 API host 与租户，没有独立目录；其余 9 个平台各有适配器目录（`internal/im/adapter.go#L10-L20`）。

4. 对照表中 RAGFlow、Dify、LlamaIndex 三列为什么标 NA？
答：本教程只核验 WeKnora 一侧的仓库实测事实，三方产品未独立核验；未核验单元格统一标 NA，不填版本号、厂商数或能力数字，避免把未核验信息写进讲义。

5. WeKnora 部署形态的三个真实锚点分别是什么？
答：docker-compose.yml 24 个服务，helm/Chart.yaml 为 Helm chart（version 0.1.2、appVersion v0.9.3），cmd/desktop 为 Wails 桌面端形态；快照部署形态行锚点为 docker-compose.yml。

# 第六篇 求职

本篇把前五篇的工程知识转成可被面试官追问的表达能力。目标不是背诵功能清单，而是能按"项目定位—技术链路—治理取舍—个人边界"四段讲清一套知识平台工程，并且每一个说法都能回到源码锚点或 demo 证据。本片只讲 WeKnora 教程内已经核验的内容；未实测、未接入真实 LLM 与真实向量库的部分，明确列为待补项，不在面试中包装成生产经验。

## 第 30 章 对比要点与求职表达：如何讲清“知识平台”与“RAG 问答”的差别、项目里怎么体现治理与运营

### 一、本章目标与前置

本章目标有四点：第一，能用一句话讲清"知识平台"与"RAG 问答"的定位差别，避免把整套平台说成一个问答脚本；第二，把项目里的治理与运营能力逐条落到代码证据，覆盖权限模型、审计留痕、Wiki 版本、租户隔离、凭据加密与出向策略；第三，形成一套可复用的知识点卡清单与自评打分，面试时先讲结论再举证；第四，明确个人经验边界：哪些是教程内可复现的链路，哪些是真实 LLM 决策循环、真实 trace 与离线评测等尚待补的部分。

前置知识：已完成第一篇到第五篇全部章节，熟悉领域模型、摄取链路、检索问答、Agent 编排、Wiki 生成、RBAC、审计、加密、渠道与评测。对应 demo 为 `demos/demo_30_interview_playbook.py`，快照为 `outputs/expected/demo_30_interview_playbook.txt`。本章不引入新的真实源码能力，只做归纳与表达组织；引用的锚点行号在前五章已逐一复核。

面试叙事建议分三段。第一段讲项目定位：这是一套面向企业内部制度问答的知识运营平台，而不是单次检索问答脚本。第二段讲链路：文档摄取入库、Wiki 沉淀、检索问答、Agent 工具循环、渠道分发与多租户治理依次跑通。第三段讲取舍与边界：评测结果不落内存之外的存储、mini 指标是离线简化口径、Agent 决策循环尚未接真实 LLM。三段都要能接住追问：被问权限就回到 RBAC 锚点，被问可追溯就回到审计日志锚点，被问数据安全就回到加密与出向策略锚点。

讲述时要主动把"做过的"和"理解的"分开。教程内可复现的部分包括链路顺序、对象归属、权限判定、异常分支、指标计算与快照比对，这些可以讲成自己动手跑通的工程经验；真实 LLM 决策、真实向量库近邻检索、真实 trace 链路与离线评测标注属于理解但未在本机落地的部分，表达为待补能力。自我评价不使用"精通""全面掌握"这类无证据词汇，每个分数都附对应 demo 或章节；被追问未落地部分时，直接说明现状与补齐路径，比泛泛展示架构图更有说服力。

面试问答还要准备好"项目难点"这一类问题。本教程语境下的难点不是调通某个模型，而是把摄取、检索、Agent、Wiki 与治理几条线的对象归属对齐：文档进知识库后 Chunk、引用、Wiki 页面、会话与记忆分别挂在哪一级，权限校验在哪一层生效，审计记录覆盖哪些动作，边界样本如何被拒答。回答难点时按现象、根因、处理、验证四步说：先描述异常表现，再定位到所属层级与锚点，再讲对应规则或机制，最后用 demo 快照或自测题说明可复现的验证方式。

### 二、术语卡

| 术语 | 定义 | 所属模块 |
| --- | --- | --- |
| 知识平台 | 覆盖摄取、Wiki、检索问答、Agent、渠道、治理与部署的完整系统，内容维护一次、多出口复用 | `internal/` 整体 |
| RAG 问答 | 检索加生成的单点链路：取证据、拼提示、生成回答；不含多租户、运营界面与治理体系 | `internal/application/service/chat_pipeline/` |
| 治理 | 约束谁能访问什么、操作如何留痕、敏感凭据如何保护、出向请求是否安全的一整套规则 | `internal/types/`、`internal/utils/` |
| 运营 | 知识库与 Wiki 内容的持续维护：版本回滚、冲突检测、lint 问题清单、知识更新与删除传播 | `internal/application/service/wiki_page.go` |
| RBAC 两级体系 | 租户角色四级与组织角色三级正交叠加，权限取两者允许的最小值 | `internal/types/tenant_member.go` |
| 审计日志 | append-only 事件记录，访问被拒绝也记录行为主体、动作、目标与结果，表名 audit_logs | `internal/types/audit_log.go` |
| 凭据加密 | 模型与数据源密钥以 enc:v1 前缀封装，随机 nonce 前置、GCM tag 随密文落盘，响应层以固定占位符掩码 | `internal/utils/crypto.go`、`internal/types/secret.go` |
| 审批闸门 | Agent 循环中在写操作、记忆写入等节点暂停等待确认，未批准不执行 | `internal/agent/`、`mini_weknora/agent.py` |
| 评测不落库 | 评测任务记录可持久化，指标详情存进程内内存 map，重启后详情丢失 | `internal/application/service/evaluation.go` |
| 自评证据 | 面试打分必须附 demo 或章节证据，不做空泛的"熟悉""精通"自评 | `outputs/expected/demo_30_interview_playbook.txt` |

### 三、真实源码逐段讲解

先把定位差别讲透。RAG 问答是一条纵向链路：问题进来，检索证据，重排，拼提示，模型生成回答，返回引用 chunk。它回答的是"这一轮怎么把问题答好"，默认操作者可信、知识库单一、无需留痕与回滚。知识平台在这条链路之上增加横向能力：多来源连接器把文档同步进知识库，解析分块嵌入入库，Wiki 把chunk 沉淀成互链页面，Agent 用工具循环解决多步问题，渠道把回答分发到 IM，治理层约束权限、审计、加密与出向安全。面试时若被问"你的项目和一个 RAG demo 有什么不同"，就按这条纵向链路加横向治理的结构回答，而不是罗列支持多少种模型。

权限模型是治理的第一道锚点。租户侧四个角色 owner、admin、contributor、viewer 对应分值 40、30、20、10，分值间距留空便于插入新角色；组织侧 admin、editor、viewer 对应 3、2、1，两套体系正交叠加。角色不足时返回固定格式文案，拒绝的是角色层级比较，而不是笼统的"无权访问"。

**`internal/types/tenant_member.go · 第 18–48 行`（真实源码）**

```go
const (
	// TenantRoleOwner has full control over the tenant, including tenant
	// deletion, ownership transfer, and managing tenant API keys.
	TenantRoleOwner TenantRole = "owner"
	// TenantRoleAdmin manages users, integrations, and tenant-scoped
	// configuration such as model providers, vector stores, MCP services
	// and IM channels, but cannot delete the tenant or change Owners.
	TenantRoleAdmin TenantRole = "admin"
	// TenantRoleContributor can create knowledge bases and agents, and edit
	// the ones they created. They have read access to everything else in
	// the tenant.
	TenantRoleContributor TenantRole = "contributor"
	// TenantRoleViewer has read-only access to tenant resources and can
	// run agents that are explicitly marked as runnable by viewers.
	TenantRoleViewer TenantRole = "viewer"
)

// tenantRoleLevel maps each role to a numeric level used for hierarchy
// comparisons. Higher means more privileged. Levels are spaced by 10 so
// new roles can be inserted between existing ones if needed.
var tenantRoleLevel = map[TenantRole]int{
	TenantRoleOwner:       40,
	TenantRoleAdmin:       30,
	TenantRoleContributor: 20,
	TenantRoleViewer:      10,
}

// IsValid reports whether r is one of the four defined tenant roles.
func (r TenantRole) IsValid() bool {
	_, ok := tenantRoleLevel[r]
	return ok
```

审计留痕是第二道锚点。`AuditLog` 结构体只含创建时间、不含更新时间，对应 append-only 语义；字段覆盖租户、行为主体与角色、动作、作用对象、目标、请求路径与方法、结果 outcome 与细节 JSON。访问被拒绝的事件同样落审计，记录 actor、action、target 与 outcome；表名固定为 `audit_logs`，避免 GORM 复数化重构改表名。

**`internal/types/audit_log.go · 第 229–250 行`（真实源码）**

```go
// first is `WHERE id < AfterID ORDER BY id DESC`).
type AuditLog struct {
	ID            uint64       `json:"id"             gorm:"primaryKey;autoIncrement;index:idx_audit_logs_tenant_scope_desc,priority:4,sort:desc" extensions:"x-agent=event_id"`
	TenantID      uint64       `json:"tenant_id"      gorm:"not null;index:idx_audit_logs_tenant_id_desc,priority:1;index:idx_audit_logs_tenant_action,priority:1;index:idx_audit_logs_tenant_scope_desc,priority:1"`
	ActorUserID   string       `json:"actor_user_id"  gorm:"type:varchar(64);default:'';index:idx_audit_logs_actor"`
	ActorRole     string       `json:"actor_role"     gorm:"type:varchar(32);default:''" extensions:"x-agent"`
	Action        AuditAction  `json:"action"         gorm:"type:varchar(64);not null;index:idx_audit_logs_tenant_action,priority:2" extensions:"x-agent"`
	ScopeType     string       `json:"scope_type"     gorm:"type:varchar(32);default:'';index:idx_audit_logs_tenant_scope_desc,priority:2"`
	ScopeID       string       `json:"scope_id"       gorm:"type:varchar(64);default:'';index:idx_audit_logs_tenant_scope_desc,priority:3"`
	TargetType    string       `json:"target_type"    gorm:"type:varchar(32);default:''" extensions:"x-agent"`
	TargetID      string       `json:"target_id"      gorm:"type:varchar(64);default:''"`
	TargetUserID  string       `json:"target_user_id" gorm:"type:varchar(36);default:''"`
	RequestPath   string       `json:"request_path"   gorm:"type:varchar(512);default:''"`
	RequestMethod string       `json:"request_method" gorm:"type:varchar(16);default:''"`
	Outcome       AuditOutcome `json:"outcome"        gorm:"type:varchar(16);default:success" extensions:"x-agent"`
	Details       JSON         `json:"details"        gorm:"type:jsonb;default:'{}'" extensions:"x-agent,x-agent-keys=title|trigger|via|processing_status"`
	CreatedAt     time.Time    `json:"created_at"     gorm:"index:idx_audit_logs_tenant_id_desc,priority:2,sort:desc" extensions:"x-agent"`
}

// TableName pins the table name even if a future GORM convention
// pluralisation refactor would otherwise rename it.
func (AuditLog) TableName() string { return "audit_logs" }
```

治理清单的其余四项在面试中可逐条举证。Wiki 版本：页面版本只在用户可见字段变化时递增，历史版本可 diff、可回滚；锚点 `wiki_page.go#L273-L278`。租户隔离：记忆与知识库按 tenant_id 加 subject_id 双键查询，跨租户访问抛 NotFound，不泄漏目标是否存在；锚点 `memory.go#L32-L34`。凭据加密：`enc:v1:` 前缀标识加密版本，随机 12B nonce 前置、GCM tag 随密文 base64url 落盘，响应层以固定占位符掩码展示，附加数据（AAD）传 nil；锚点 `crypto.go#L16-L17`、`secret.go#L13-L25`。出向策略：回环、私网、CGNAT 默认拒绝，link-local 即使显式 opt-in 也永久拒绝；锚点 `url_guard.go#L181-L208`。这六项合起来就是项目里"治理"的具体落点，而不是一句"做了权限控制"。

Agent 侧的闸门与收口是 mini 教学镜像中可讲的部分。ReActAgent 循环为 brain 决策、闸门审批、工具调用、观察，直到收口或步数上限；终止状态包括 completed、max_steps、no_new_evidence、pending_approval、failed。闸门开启时，写操作类动作挂起等待批准；无新证据开关开启时，新一轮观察与上一轮完全相同即提前收口。需要说明：mini 脑是脚本决策，真实 LLM 决策循环属于待补经验。

**`mini_weknora/agent.py · 第 243–311 行`（mini 内核）**

```python
class ReActAgent:
    """ReAct 编排：brain 决策 → 闸门审批 → 工具调用 → 观察，循环到收口或步数上限。

    终止状态见 :class:`AgentRun.status`；``stop_on_no_new_evidence`` 开启时，
    新一轮观察与上一轮完全相同即判定无新证据，以 ``no_new_evidence`` 提前收口。
    """

    def __init__(
        self,
        registry: ToolRegistry,
        brain: Optional[ScriptedBrain] = None,
        max_steps: int = 8,
        stop_on_no_new_evidence: bool = True,
        approval_gate: Optional[ApprovalGate] = None,
    ) -> None:
        self.registry = registry
        self.brain = brain or ScriptedBrain()
        self.max_steps = max_steps
        self.stop_on_no_new_evidence = stop_on_no_new_evidence
        self.gate = approval_gate or ApprovalGate()

    def run(self, question: str) -> AgentRun:
        run = AgentRun()
        observations: List[str] = []
        prev_observation: Optional[str] = None
        for _ in range(self.max_steps):
            decision = self.brain.decide(question, observations)
            if "final" in decision:
                run.answer = str(decision["final"])
                run.steps.append(AgentStep(thought=decision["thought"]))
                break
            call: ToolCall = decision["action"]
            step = AgentStep(thought=decision["thought"], action=call.action, args=call.args)
            try:
                tool = self.registry.get(call.action)
                approval_id: Optional[str] = None
                if tool.requires_approval:
                    approval_id = self.gate.request(call.action, call.args)
                    if self.gate.state(approval_id) != "approved":
                        run.pending_tool = call.action
                        run.status = "pending_approval"
                        step.observation = f"pending approval {approval_id}"
                        run.steps.append(step)
                        return run
                observation = str(self.registry.call(call.action, call.args))
            except Exception as exc:  # noqa: BLE001 - 失败进观察，继续循环
                observation = f"tool failed: {exc}"
            step.observation = observation
            observations.append(observation)
            run.steps.append(step)
            if call.action not in run.used_tools:
                run.used_tools.append(call.action)

            # 无新证据：连续两轮观察相同，提前收口。
            if self.stop_on_no_new_evidence and observation == prev_observation:
                run.status = "no_new_evidence"
                run.answer = observation
                break
            prev_observation = observation
        else:
            run.status = "max_steps"
        return run


# ---------------------------------------------------------------------------
# 沙箱
# ---------------------------------------------------------------------------


```

mini 侧角色不足文案与真实侧权限校验对齐，供 rbac 模块复用。

**`mini_weknora/errors.py · 第 101–103 行`（mini 内核）**

```python
def role_denied(actual: str, required: str) -> str:
    """生成固定格式的角色不足文案（供 rbac 模块复用）。"""
    return f"permission denied: role {actual} < required {required}"
```

运营能力在项目中的体现集中在 Wiki 与知识生命周期：chunk 抽取实体概念关系生成互链页面，lint 检查 orphan 页面、断链、陈旧引用与缺失互链；文档删除沿 chunk 与索引传播，连接器同步支持 cursor 增量与去重；知识库更新后 Wiki 与引用随之维护。这些在真实代码中分别对应连接器、索引、Wiki 与 lint 服务，面试时按"内容如何进入、如何沉淀、如何变更、如何下线"四段讲。

面试问答常见追问与应对：被问"权限粒度到哪一层"，答到租户、知识库、文档、Wiki 页面与操作类型，角色四级加组织三级叠加；被问"误删了怎么办"，答 Wiki 版本可 diff、可回滚，文档删除沿 chunk 与索引传播，审计记录变更链路；被问"密钥放在哪"，答 enc:v1: 前缀封装、nonce 前置、GCM tag 随密文落盘，列表以固定占位符掩码展示，附加数据（AAD）传 nil；被问"Agent 乱调写工具怎么办"，答审批闸门在写操作与记忆写入节点暂停，未批准不执行；被问"评测能证明效果吗"，答真实侧只有检索六项与生成六项，指标详情不落库，可信性还要人工抽检兜底。每个追问都先给结论，再给锚点，再说明边界。

### 四、动手验证

对应 demo 为 `demos/demo_30_interview_playbook.py`，快照为 `outputs/expected/demo_30_interview_playbook.txt`。运行命令：

```
.\.venv\Scripts\python.exe demos\run_all.py --check --only demo_30
```

快照 30.1 知识点卡共 12 张，按章节排列：领域模型（租户/知识库/文档/Chunk/会话/Wiki 页面的归属与存储分工）、数据源同步（连接器注册、cursor 增量、去重与删除传播）、摄取链路（parse/chunk/embed/index/publish 五阶段与任务状态重试）、解析（md/html/表格/图片/OCR/错误兜底解析）、分块（五种策略加 heading_path 加 parent_child）、索引（写入/删除/过滤/三路检索/stats 与 BM25/向量/RRF 融合）、模型层（provider 目录、模型注册、hash embedding、rerank、failover）、查询链路（understand→retrieve→rerank→prompt→stream）、引用可信（chunk:// 句柄、阈值拒答、引用准确率）、Agent（ReAct 步数上限、无新证据停止、审批闸门、MCP 与技能）、Wiki（实体/概念/关系抽取、互链页面、版本维护与冲突回滚）、治理（RBAC、审计、加密、隔离、安全边界与可观测性）。每张卡都是一句话命题，面试官可顺着任一卡追问实现细节。

快照 30.2 治理清单 6 项，逐项带锚点：权限模型（tenant_member.go#L36-L48，租户四级 40/30/20/10 加组织三级 3/2/1）、审计留痕（audit_log.go#L225-L250，append-only，访问拒绝也记录 actor/action/target/outcome）、Wiki 版本（wiki_page.go#L273-L278，用户可见字段变化才递增版本，历史版本 diffable/revertable）、租户隔离（memory.go#L32-L34，记忆/知识库按 tenant 加 subject 双键，跨租户 NotFound 不泄漏）、凭据加密（crypto.go#L16-L17，enc:v1: 前缀 + nonce 前置 + GCM tag 随密文落盘 + 占位符掩码展示；AAD 传 nil）、出向策略（url_guard.go#L181-L208，私网/回环默认拒绝，link-local 即使 opt-in 也拒绝）。

快照 30.3 自评打分 5 维，1 到 5 分，附证据：RAG 链路理解 4 分（demo_08/09/10/11 全链路可讲）、Agent 工程 3 分（demo_12/16/17/18，真实 LLM 决策循环待补）、多租户治理 4 分（demo_20/21/25，RBAC 与加密可举证）、可观测与评测 3 分（demo_22/26/27，真实 trace/离线评测待补）、部署扩展 3 分（demo_24，组件注册表与 Compose 清单可讲）；总分 17，满分 25。

自评口径要守住：4 分表示链路可讲清且 demo 可复现，3 分表示框架理解到位但生产链路待补；不把 mini 离线镜像的运行结果说成真实生产指标，不把脚本模型的决策说成真实 LLM 编排。可做的小实验（不改快照）：任选一张知识点卡，按"概念—真实锚点—mini 演示—边界"四段写成三分钟口述稿，再请人按治理清单逐条追问。

### 五、自测题与答案

1. 一句话区分"知识平台"与"RAG 问答"。
答：RAG 问答是纵向的检索加生成单点链路，回答这一轮如何把问题答好；知识平台在问答链路之上横向覆盖连接器摄取、Wiki 沉淀、Agent 工具循环、渠道分发与多租户治理，内容维护一次、多出口复用。

2. 治理清单六项分别是什么？各挂哪个真实锚点？
答：权限模型 tenant_member.go#L36-L48；审计留痕 audit_log.go#L225-L250；Wiki 版本 wiki_page.go#L273-L278；租户隔离 memory.go#L32-L34；凭据加密 crypto.go#L16-L17；出向策略 url_guard.go#L181-L208（快照 30.2）。

3. 审计日志为什么是 append-only？结构体上体现为哪个设计？
答：审计事件只追加不修改，因此结构体只有 CreatedAt 没有 UpdatedAt；访问被拒绝同样记录 actor、action、target、outcome，表名固定 audit_logs（`internal/types/audit_log.go#L229-L250`）。

4. demo_30 自评五维得分与总分是多少？哪些维度标了待补？
答：RAG 链路理解 4、Agent 工程 3、多租户治理 4、可观测与评测 3、部署扩展 3，总分 17/25；Agent 工程的真实 LLM 决策循环、可观测与评测的真实 trace 与离线评测标注待补（快照 30.3）。

5. 面试中如何避免把 mini 教学镜像包装成真实生产经验？
答：区分链路归属与数值口径：链路顺序、对象归属与真实代码对齐，指标数值只称 mini 实测；hash 嵌入无语义、脚本模型不接真实 LLM、评测详情不落库，未接入真实 LLM 决策循环与真实 trace 的部分明确列为待补。

# 附录

本附录汇总环境基线、mini 内核 API、demo 与章节对照、异常体系与术语延伸阅读，供讲义与自测检索使用。附录表格不套五段式，行号锚点对应真实源码只读快照或 mini 离线镜像。

## 附录 A 环境与版本锁定

本教程锁定 Tencent/WeKnora main 分支的提交 `97f5362a8b4ab3fa6dbe0856c5fd9cce91311b05`（提交信息 "docs(website): restore full product screenshots for the v0.9.3 release gallery"，2026-12-25 16:06:51 +0800），`VERSION` 文件内容为单行版本号。

**`VERSION（整文件）`（真实源码）**

```text
0.9.3
```

构建与运行基线如下：真实服务端 `go.mod` 为 `module github.com/Tencent/WeKnora`、`go 1.26.0`；mini_weknora 为纯 Python 3.12 标准库实现，零第三方依赖，`__version__ = "0.1.0"`；Windows 教程侧 `.venv` 为 Python 3.14.0，仅安装 python-docx 用于生成讲义。真实服务需要 PostgreSQL/ParadeDB、Redis、对象存储、DocReader 与大模型，本教程不启动真实服务，demo 只跑 mini 离线镜像，快照只记录 mini 实测输出。

Windows 侧若只需要精读 Go 服务、DocReader、迁移、编排与文档目录，可按稀疏检出方式获取同 commit 源码：

```
git clone --depth 1 --filter=blob:none --sparse https://github.com/Tencent/WeKnora.git
cd WeKnora
git sparse-checkout set internal cmd docreader migrations docker docs config mcp-server
```

仓库实测规模（锁定 commit，非测试文件与测试文件分开统计）：`internal/` 3700 个 `.go`、909,341 行（非测试 1572 个、`*_test.go` 2128 个）；`cmd/` 19 个 `.go`、2,602 行；`docreader/` 135 个 `.py`、28,680 行；`mcp-server/` 26 个 `.py`、3,745 行；`frontend/src/` 1023 个 `.ts`/`.vue`、350,392 行，不计入精读范围；`cli/` 306 个 `.go`、`client/` 72 个 `.go`；迁移目录 versioned 共 148 个 up 与 148 个 down；Compose 编排 24 个服务、16 卷、2 网络；Helm Chart version 0.1.2、appVersion v0.9.3、kubeVersion >=1.25.0-0。许可证为 MIT，`LICENSE` 附带第三方组件例外声明。

复现教程实验时不需要安装真实服务端依赖：`mini_weknora/` 在 Python 3.12 以上标准库即可运行，`demos/run_all.py --check` 会把当前运行结果与 `outputs/expected/` 快照逐行比对；讲义生成侧 `.venv` 只需要 python-docx。真实源码只读用于行号锚点与类型对照，不被 demo import，因此源码目录路径更换不会影响离线实验；若在 Windows 侧换用不同路径，只需把 `WEKNORA_SRC_ROOT` 环境变量指向只读快照目录。版本锁定要同时看三处：`VERSION` 文件、`go.mod` 的 go 指令、`mini_weknora/__init__.py` 的 `__version__`；三者分别对应真实产品版本、真实服务端工具链与教学镜像版本，不要混用。

评测口径在环境基线上也要说明：mini 指标是离线简化实现，哈希嵌入无语义，脚本模型不接真实 LLM；快照中的召回率、重合度、工具成功率等数值只用于演示指标计算与链路行为，不能外推为真实产品的语义效果。真实侧评测结果详情存进程内内存 map，不落库，重启后历史详情丢失，这一取舍在附录 B 与正文第 27 章已对照说明。

## 附录 B mini_weknora API 速查

mini_weknora 共 21 个文件，纯标准库；下表行数与公开符号数由 AST 扫描 `mini_weknora/` 得到，语义取模块 docstring 首行。

阅读这张表时按模块职责分组：`entities.py` 与 `store.py` 是领域层，定义对象归属与内存仓储；`rbac.py`、`crypto.py`、`security.py` 是治理层；`docreader.py`、`chunker.py`、`embedding.py`、`index.py`、`catalog.py` 是摄取与索引层；`retrieval.py`、`dialog.py`、`agent.py`、`wiki.py` 是编排层；`datasource.py`、`tasks.py`、`channels.py` 是同步与分发层；`governance.py`、`evalmetrics.py` 是可观测与评测层。每个模块的公开符号都能在正文对应章节找到真实侧锚点；若表中符号在 mini 内为教学占位，其 docstring 与 `_work/KERNEL_NOTES.md` 会标注简化点，不代表真实侧缺少对应实现。

| 模块 | 行数 | 主要公开符号 | 语义 |
| --- | ---: | --- | --- |
| `errors.py` | 103 | WeKnoraError、NotFoundError、PermissionDeniedError、ValidationError、ConflictError、QuotaError、role_denied、ERROR_CODES | 业务异常基类与六类错误、固定文案 |
| `entities.py` | 326 | Tenant、User、TenantMember、KnowledgeBase、Knowledge、Chunk、Session、Message、Citation、ModelSpec、AgentConfig、WikiPage、WikiVersion、AuditRecord、DataSourceConfig、MemoryItem、TaskRecord 等 | 领域实体与取值枚举 |
| `store.py` | 317 | MemoryStore | 多租户内存仓储，RAG/Agent/Wiki/同步链路共用 |
| `rbac.py` | 103 | TENANT_ROLE_LEVEL、ORG_ROLE_LEVEL、has_tenant_permission、has_org_permission、AccessContext、require_tenant_role、can_access_kb、require_kb_access | 两级角色等级与访问校验 |
| `crypto.py` | 172 | validate_system_key、CredentialBox、mask、sign_grant、verify_grant | 教学版 AEAD、掩码与授权签名 |
| `security.py` | 122 | scan_injection、check_url、check_wiki_pollution、check_mcp_risk、check_command | 提示注入、URL、Wiki 污染、MCP 风险与命令白名单扫描 |
| `docreader.py` | 212 | ParsedDocument、ocr_fix、html_to_markdown、extract_tables、extract_images、parse_document | 解析入口与格式分派 |
| `chunker.py` | 249 | STRATEGIES、ChunkConfig、heading_path、faq_pairs_from_md、make_parent_child、chunk_document | 五种分块策略与父子回填 |
| `embedding.py` | 101 | HashEmbedding、cosine、LexicalReranker | 确定性词袋哈希嵌入与词法重排 |
| `index.py` | 201 | IndexRecord、HybridIndex | 倒排词表加向量表的内存混合索引 |
| `catalog.py` | 166 | ModelRegistry、ScriptedChatModel、ModelRouter | 模型目录、脚本模型与 failover 路由 |
| `retrieval.py` | 182 | RetrievalConfig、RetrievedChunk、QueryPlan、understand_query、retrieve、build_prompt、format_citations、answer_with_evidence | 查询理解、检索、拼装与统一回答入口 |
| `dialog.py` | 112 | RagSession、RagService | 会话视图与标准 RAG 问答编排 |
| `agent.py` | 461 | Tool、ToolRegistry、ToolCall、AgentStep、AgentRun、ScriptedBrain、ApprovalGate、ReActAgent、Sandbox、MCPServer、MCPClient、SkillCatalog、MemoryService 等 | Agent 编排、闸门、沙箱、MCP、技能与记忆 |
| `wiki.py` | 155 | WikiBuilder、WikiMaintainer | Wiki 生成与维护、冲突检测、版本回滚、图谱 |
| `datasource.py` | 118 | ConnectorConfig、SyncResult、FakeConnector、SyncEngine | 连接器配置、伪连接器与增量同步 |
| `tasks.py` | 189 | TaskQueue、run_ingest | 内存任务队列与五阶段摄取 |
| `governance.py` | 147 | AuditLogger、Tracer、UsageMeter、langfuse_export | 审计、链路追踪、用量计量与导出 |
| `channels.py` | 96 | InboundMessage、ChannelAdapter、ChannelRouter | 渠道归一化、格式化与会话映射 |
| `evalmetrics.py` | 140 | recall_at_k、mrr、citation_accuracy、faithfulness_proxy、refusal_accuracy、bleu、rouge_l、wiki_coverage、wiki_accuracy、agent_tool_success | 检索、生成、Agent 与 Wiki 简化指标 |
| `__init__.py` | 176 | 包导出 `__all__` 157 项 | 统一再导出各模块公开符号 |

## 附录 C 32 个 demo 与 30 章对照表

快照文件位于 `outputs/expected/`，stem 与 demo 文件 stem 一致；prelude 两个示例对应第零篇小节。

| demo 文件 | 对应章 | 主题 | 快照文件 |
| --- | --- | --- | --- |
| `prelude_01_first_ingest_to_answer.py` | 0.4 | 一份文档进入后的 RAG 问答、ReAct Agent、Wiki 生成三种去向 | `prelude_01_first_ingest_to_answer.txt` |
| `prelude_02_repo_map.py` | 0.1 | WeKnora 仓库地图统计：三语言目录文件数与关键常量 | `prelude_02_repo_map.txt` |
| `demo_01_platform_domain.py` | 1 | 平台架构与领域对象：Tenant/KB/Knowledge/Chunk/Model/Session | `demo_01_platform_domain.txt` |
| `demo_02_datasource_sync.py` | 2 | 数据源与连接器：注册、cursor 增量、去重与删除传播 | `demo_02_datasource_sync.txt` |
| `demo_03_ingest_async.py` | 3 | 上传与异步链路：入队、解析、分块、嵌入、入库五阶段 | `demo_03_ingest_async.txt` |
| `demo_04_docreader_parse.py` | 4 | DocReader 解析：Markdown/HTML、表格、图片、OCR stub | `demo_04_docreader_parse.txt` |
| `demo_05_chunk_knowledge_model.py` | 5 | 分块与知识建模：五策略、heading path、metadata、FAQ 对 | `demo_05_chunk_knowledge_model.txt` |
| `demo_06_index_storage.py` | 6 | 索引与存储：三路检索、按 KB 隔离、写入删除过滤 | `demo_06_index_storage.txt` |
| `demo_07_models_embedding.py` | 7 | 模型与嵌入：provider 目录、三类注册、哈希嵌入、重排 | `demo_07_models_embedding.txt` |
| `demo_08_query_pipeline.py` | 8 | 查询链路：理解、并行检索、RRF、rerank、拼 prompt、流式生成 | `demo_08_query_pipeline.txt` |
| `demo_09_hybrid_fusion.py` | 9 | 混合检索与融合：BM25 加向量、RRF、重排权重、父子归并 | `demo_09_hybrid_fusion.txt` |
| `demo_10_citations_trust.py` | 10 | 引用与可信回答：编号、来源展示、阈值拒答、证据不足判定 | `demo_10_citations_trust.txt` |
| `demo_11_rag_qa.py` | 11 | RAG 问答模式：会话、追问改写、多轮上下文、流式输出 | `demo_11_rag_qa.txt` |
| `demo_12_react_agent.py` | 12 | ReAct Agent：Thought/Action/Observation 循环、工具、步数上限 | `demo_12_react_agent.txt` |
| `demo_13_wiki_generate.py` | 13 | Wiki 生成：实体概念关系抽取、互链页面、图谱与目录 | `demo_13_wiki_generate.txt` |
| `demo_14_wiki_maintain.py` | 14 | Wiki 维护：来源更新、冲突检测、版本 diff、回滚、图谱浏览 | `demo_14_wiki_maintain.txt` |
| `demo_15_shared_foundation.py` | 15 | 三模式共用底座：同一检索与引用函数驱动 RAG/Agent/Wiki | `demo_15_shared_foundation.txt` |
| `demo_16_mcp_integration.py` | 16 | MCP 接入：client 发现调用、内置 mcpserver 暴露 KB 检索 | `demo_16_mcp_integration.txt` |
| `demo_17_sandbox_exec.py` | 17 | 沙箱执行：后端接口、命令白名单、超时与网络策略 | `demo_17_sandbox_exec.txt` |
| `demo_18_tools_skills.py` | 18 | 工具与技能：注册表、schema 校验、审批、技能来源 | `demo_18_tools_skills.txt` |
| `demo_19_long_term_memory.py` | 19 | 长期记忆：写入、审批、召回注入，与知识库的区别 | `demo_19_long_term_memory.txt` |
| `demo_20_multitenant_rbac.py` | 20 | 多租户与 RBAC：四级加组织三级、跨租户隔离、权限不足错误 | `demo_20_multitenant_rbac.txt` |
| `demo_21_audit_crypto.py` | 21 | 审计与凭据：审计落库、加密封装、掩码、签名授权 | `demo_21_audit_crypto.txt` |
| `demo_22_async_observability.py` | 22 | 异步与可观测：队列重试租约、Trace span、用量计量 | `demo_22_async_observability.txt` |
| `demo_23_im_channels.py` | 23 | 渠道适配：适配器注册、入站归一化、会话映射、回复格式化 | `demo_23_im_channels.txt` |
| `demo_24_deploy_extend.py` | 24 | 部署与扩展：组件注册表、Compose 服务清单、版本锁定 | `demo_24_deploy_extend.txt` |
| `demo_25_security_boundary.py` | 25 | 安全边界：越权、注入、Wiki 污染、MCP 与 SSRF 风险 | `demo_25_security_boundary.txt` |
| `demo_26_retrieval_wiki_quality.py` | 26 | 检索与 Wiki 质量：recall@k、MRR、引用准确、Wiki 覆盖与准确 | `demo_26_retrieval_wiki_quality.txt` |
| `demo_27_e2e_eval.py` | 27 | 端到端评测：RAG 指标、Agent 指标口径、人工抽检表 | `demo_27_e2e_eval.txt` |
| `demo_28_capstone_policy_docs.py` | 28 | 综合案例：制度文档到知识库、Wiki、Agent、渠道分发与两租户隔离 | `demo_28_capstone_policy_docs.txt` |
| `demo_29_compare_products.py` | 29 | 横向对比：WeKnora 与 RAGFlow/Dify/LlamaIndex 静态对照 | `demo_29_compare_products.txt` |
| `demo_30_interview_playbook.py` | 30 | 求职表达：知识点卡、治理清单、自评打分 | `demo_30_interview_playbook.txt` |

## 附录 D 错误与异常速查表

mini 异常体系以 `WeKnoraError` 为基类，携带固定文案、字符串码、HTTP 风格状态码与数字码；下表文案为可断言的固定格式，运行时不拼接变量导致漂移。真实侧错误类型集中在 `internal/types/errors.go` 与 `internal/errors/`，RBAC 拒绝对应 `internal/middleware/rbac.go` 的审计动作。

| 异常类 | 触发条件 | 典型文案 / 错误码 | 出处模块 |
| --- | --- | --- | --- |
| `WeKnoraError` | 所有业务异常基类，内部错误兜底 | internal_error，500，1000 | `mini_weknora/errors.py` L34 |
| `NotFoundError` | 资源不存在；跨租户访问统一抛此异常，不泄漏目标是否存在 | not_found，404，1001；如 `kb kb-1 not found` | L61 |
| `PermissionDeniedError` | 角色等级不足、越权访问或只读资源被写入 | permission_denied，403，1002 | L69 |
| `ValidationError` | 入参、配置、凭据或参数 schema 校验失败 | validation_error，400，1003 | L77 |
| `ConflictError` | 重复键、版本冲突、并发修改等资源状态冲突 | conflict，409，1004 | L85 |
| `QuotaError` | 知识库数量、token 用量等配额或限流超限 | quota_exceeded，429，1005 | L93 |
| `role_denied` | RBAC 角色不足时生成固定文案 | `permission denied: role viewer < required contributor` | L101 |

异常基类字段定义见下。

**`mini_weknora/errors.py · 第 34–58 行`（mini 内核）**

```python
class WeKnoraError(Exception):
    """所有 mini_weknora 业务异常的基类。

    Attributes:
        message: 固定文案，可直接断言。
        code: 机器可读字符串码（见 ``ERROR_CODES``）。
        status: 对应的 HTTP 风格状态码。
        details: 附加结构化上下文（不参与消息文案）。
    """

    code: str = "internal_error"
    status: int = 500
    numeric: int = 1000

    def __init__(self, message: str, details: Dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details: Dict[str, Any] = dict(details or {})

    @property
    def code_tuple(self) -> tuple[int, str]:
        return self.numeric, self.code

    def __str__(self) -> str:  # pragma: no cover - 直接委托 message
        return self.message
```

## 附录 E 术语中英对照与延伸阅读

下表为讲义与源码中反复出现的中英术语对照，便于阅读 Go 侧类型与接口时定位概念。

| 中文 | English | 说明 |
| --- | --- | --- |
| 知识库 | Knowledge Base | 一组文档与 Chunk 的归属单元，绑定租户与创建者 |
| 文档 | Knowledge / Document | 知识库下的一份源文档，对应 Chunk 的父级 |
| 分块 | Chunk | 文档解析后的可检索段落，携带位置与元数据 |
| 嵌入 | Embedding | 文本向量化表示；mini 为词袋哈希，无语义相似度 |
| 重排器 | Reranker | 对初筛结果按相关度二次打分的组件 |
| 词法检索 | Lexical Retrieval / BM25 | 基于词项权重的全文检索 |
| 倒数排名融合 | RRF (Reciprocal Rank Fusion) | 多路排序结果按倒数排名融合 |
| 引用 | Citation | 回答中绑定来源 Chunk 的编号与句柄 |
| 忠实度 | Faithfulness | 回答被证据支撑的程度；mini 为词项覆盖代理 |
| 推理-行动循环 | ReAct | 决策、工具调用、观察的 Agent 编排循环 |
| 工具 | Tool | 暴露给 Agent 的可调用函数与参数 schema |
| 模型上下文协议 | MCP (Model Context Protocol) | 外部工具与上下文接入协议 |
| 技能 | Skill | 预置提示词、流程与领域知识的安装目录 |
| 长期记忆 | Long-term Memory | 跨会话记忆条目，经审批后进入可召回集合 |
| 基于角色的访问控制 | RBAC | 按角色等级判定资源访问与写权限 |
| 租户 | Tenant | 多租户隔离的顶层归属单元 |
| 审计日志 | Audit Log | 只追加的事件记录，含主体、动作、目标与结果 |
| 静态加密 | Encryption at Rest | 凭据等敏感数据落盘前封装加密 |
| 服务端请求伪造 | SSRF | 出向 URL 访问私网/回环地址的风险 |
| 混合索引 | Hybrid Index | 词表倒排与向量表并存的内存索引 |
| 检索器 | Retriever | 按查询从索引取回相关 Chunk 的组件 |
| 向量库 | Vector Store | 存储向量并提供近邻检索的后端 |

真实侧评测类型字段对照见下。

**`internal/types/evaluation.go · 第 61–69 行`（真实源码）**

```go
type RetrievalMetrics struct {
	Precision float64 `json:"precision"` // Precision score
	Recall    float64 `json:"recall"`    // Recall score

	NDCG3  float64 `json:"ndcg3"`  // Normalized Discounted Cumulative Gain at 3
	NDCG10 float64 `json:"ndcg10"` // Normalized Discounted Cumulative Gain at 10
	MRR    float64 `json:"mrr"`    // Mean Reciprocal Rank
	MAP    float64 `json:"map"`    // Mean Average Precision
}
```

延伸阅读按真实源码目录组织：`README.md`、`README_CN.md` 给出产品定位、功能概览与快速启动；`CHANGELOG.md` 记录各版本变更；`internal/` 为 Go 服务端领域类型、服务、路由、仓储与安全策略；`docreader/` 为 Python gRPC 解析服务；`mcp-server/` 为 Python MCP 服务端（deprecated）；`cmd/` 为服务端与桌面端入口；`migrations/` 为数据库版本迁移；`docker-compose.yml` 与 `docker/` 为 Compose 服务编排；`helm/` 为 Kubernetes chart；`config/` 为配置样例；`LICENSE` 为 MIT 许可证附第三方例外。教程侧源码与文档见本工程 `mini_weknora/`、`demos/`、`tests/`、`docs/` 与 `OUTLINE.md`。阅读真实源码前先确认 commit 与附录 A 的版本锁定；未在本教程核验的三方产品能力，不与 WeKnora 实测数字并列比较。

使用这份术语表的方式是先按中文概念定位到英文术语，再到真实源码目录找同名或近名类型：例如检索器对应 `retriever.go` 与 `retrieval` 相关服务，RBAC 对应 `tenant_member.go`、`organization.go` 与中间件目录，审计日志对应 `audit_log.go`，Wiki 对应 `internal/application/service/wiki_page.go`。延伸阅读顺序建议为：先读 README 建立产品全貌，再按 `internal/types/` 读领域类型，再沿路由与服务目录读链路，最后回到 `docreader/` 与编排模块看摄取与回答细节。CHANGELOG 用于核对版本演进，不作为行为基线；教学镜像 `mini_weknora/` 用于离线复现链路顺序与对象归属，行为细节以正文各章锚点为准。
