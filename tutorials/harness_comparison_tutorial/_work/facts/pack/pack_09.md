# 第 9 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 9. 记忆

- **项目记忆文件（AGENTS.md / MEMORY.md / USER.md …）**：候选顺序 `AGENTS.override.md → AGENTS.md → AGENTS.MD → CLAUDE.md → CLAUDE.MD`；从 cwd 向上扫描，`maxDepth` 默认 `32` 层防无限循环；用 `realpath` 去重（同一文件经不同路径只算一次，应对嵌套 worktree/符号链接）；结果顺序「根目录在前、cwd 在后」，越靠近工作目录的约定越靠后、权重越高；读取去 BOM。（第12章 12.1、12.2）
- **会话记忆 / 跨会话检索（FTS5 / session_search / 长期记忆）**：
  - 教学会话记忆 = 内存消息数组；真实 PI 为 SessionManager JSONL 会话树（见第4、13章）。（第13章 13.1、13.2）
  - 长期记忆：PI 无内置向量记忆；扩展示例在扩展加载时读主目录/工作区 `.pi-memory.json`，把偏好注入系统提示，注册 `remember` 工具显式写新事实，并用 `appendEntry('memory_update', …)` 记录变更。（第14章 14.2）
- **写入机制（审批 / 冲突更新 / 有界大小）**：教学项目记忆只读加载；长期记忆生产需考虑：写入是否人工确认、事实冲突如何更新而非无限追加、敏感信息过滤、检索用全文匹配还是向量；先有结构化字段（事实、来源、时间、作用域）再谈检索技术。教学未实现写入审批、冲突去重与有界大小。（第14章 14.2）
- **代价**：方法/检查清单类内容应放 Skill 按需加载，写进 AGENTS.md 会导致每次请求都注入大量步骤文本；长期记忆需要额外存储与检索成本。（第14章 14.1）


<!-- ===== DeepAgents ===== -->
## 9. 记忆

- 项目记忆文件（AGENTS.md / MEMORY.md / USER.md …）：`MemoryMiddleware` 通过 `sources` 接收后端中的文件路径（如 `/AGENTS.md`）；`before_agent` 读取并 `strip_html_comments` 正则剥离 `<!-- ... -->`，`modify_request` 包进 `<agent_memory>`、`<file path="...">` 块追加到系统提示末尾（第18章「Memory：AGENTS.md 注入与注释剥离」，memory.py 全文 47 行）。
- 会话记忆 / 跨会话检索（FTS5 / session_search / 长期记忆）：教程未涉及 FTS5、session_search 或外部长期记忆存储；会话历史经 `/conversation_history/` 文件按需回查（第9、18章）。
- 写入机制（审批 / 冲突更新 / 有界大小）：记忆文件由调用方 / profile 经 `sources` 传入；文件不存在静默跳过，不阻塞启动；注入只追加一次（标记去重）；教学版 `state.memory_contents` 键为规范化路径、值为剥离注释后内容（第18章）。
- 代价：AGENTS.md 是持久项目约定，不等于记住用户上一轮说了什么；技能/记忆/外部工具输出本质都是可影响模型行为的提示文本，不可信来源必须靠权限、沙箱、审批兜底（第17、18章）。


<!-- ===== DSH / Cordis ===== -->
## 9. 记忆

- **项目记忆文件（AGENTS.md / MEMORY.md / USER.md …）**：教程未涉及任何项目记忆文件；mini_dsh 只有 `MemoryService` 内存 KV（memory.ts，第 14 章）。
- **会话记忆 / 跨会话检索（FTS5 / session_search / 长期记忆）**：`remember(key, value)` / `recall(key)` / `entries()`；无跨会话检索、无 FTS5 / SQLite 全文搜索；会话内历史即 Session 事件日志（第 14 章 / 第 28 章）。真实口径有 `dsh-session-query-sqlite` 等包（base 包 package.json）。
- **写入机制（审批 / 冲突更新 / 有界大小）**：KV 直接 `set`，无审批、无冲突更新策略、无大小上限（memory.ts，第 14 章）。
- **代价**：纯内存、无持久化；压缩摘要依赖字符预算而非真实 token 计量；`retained` 未接线（第 14 章）。


<!-- ===== OpenCode ===== -->
## 9. 记忆

- 项目记忆文件（AGENTS.md / MEMORY.md / USER.md …）：项目指令记忆为 AGENTS.md；`collectAgentsMd` 从当前目录向上收集各级 `/AGENTS.md`，按路径具名入库；教学内核未实现 MEMORY.md / USER.md（第9章）。
- 会话记忆 / 跨会话检索（FTS5 / session_search / 长期记忆）：会话内记忆即消息历史与 `meta.todos`；跨会话长期检索、FTS5、session_search、长期记忆库在教程中**未涉及**。输入持久化仅 `InputJournal`（崩溃恢复用），不是记忆检索层（第8章）。
- 写入机制（审批 / 冲突更新 / 有界大小）：AGENTS.md 由装配时扫描入 context，无运行时审批写入；`todo` 工具直接覆写 `session.meta.todos`；指令源哈希变更以追加系统消息同步，不做全文冲突合并（第9章）。
- 教学内核现存「记忆」载体：会话内偏好与指令来自 context 指令源、消息历史与 `meta.todos`；崩溃现场由 `InputJournal` 落盘；除此之外没有用户画像、长期笔记或跨会话检索库。fork 复制源会话到指定消息为止，新会话不继承父会话后续记忆（第6、8、16章）。
- 代价：指令源越多哈希比较与上下文拼接成本越高；教学版无长期记忆，跨会话偏好不沉淀。


<!-- ===== DeerFlow ===== -->
## 9. 记忆

- **项目记忆文件**：教程未涉及 AGENTS.md / MEMORY.md / USER.md 式项目记忆文件；长期记忆走后端可插拔的 MemoryManager 抽象（第 27 章）。
- **会话记忆 / 跨会话检索**：真实 `MemoryManager`（pydantic BaseModel + 抽象方法），按 `(agent_name, user_id)` 分桶；`user_id=None` 表示全局记忆；`thread_id` 对齐对话线程。Tier-1 必实现 `add / get_context`；`search` 为 Tier-2 可选，后端必须显式置 `supports_search=True` 才能被工具模式使用；`search(query, top_k=5, user_id, agent_name, category)`，category 过滤发生在 top_k 切片之前（第 27 章）。后端可替换：DeerMem、Honcho、Mem0、OpenViking、Noop；契约不假设后端存储“事实”（第 27 章）。
  - mini `MemoryMiddleware`：取最近一条用户消息作 query，`build_context_block(user_id, human, k=3)` 构造数据块追加；命中数按 `block.count("- [mem-")` 统计；`enable_memory` 关闭或无记忆时返 `{enabled: False, hits: 0}`（第 27 章）。mini 检索为词项重叠，非向量召回（第 31 章）。
- **写入机制**：`add(thread_id, messages, *, agent_name, user_id, trace_id)` 把原始对话消息排队（生产后端防抖、异步落库）；用户输入与最终回复的筛选是后端私有行为，不进契约；过滤/纠错/强化检测均为后端私有（第 27 章）。mini `remember(user_id, text, *, tags, source="conversation", confidence=0.7, supersedes)`：无 user_id 拒绝；敏感内容（`sk-`/密码/password/token）记 `rejected: sensitive_content` 返 None；写入后记 `remembered` 或 `deduped`（第 27 章）。`MemoryItem` 字段 `id/user_id/text/tags/source/confidence/created_seq/supersedes`（第 27 章）。
- **代价**：记忆可信度梯度与误沉淀风险；记忆是抽取后稳定可复用的偏好/事实，不等同聊天历史；直接把历史当记忆会膨胀上下文、混淆时效、放大注入面（第 31 章、附录 D.4 题 25）。


<!-- ===== Codex CLI ===== -->
## 9. 记忆

- 项目记忆文件（AGENTS.md / MEMORY.md / USER.md …）：
  - 仅 AGENTS.md。scope 三级：home=`~/.codex/AGENTS.md`；repo-root=最靠外且存在该文件的祖先目录；其余 subdir；外层基线、内层细化。
  - 教学 `maxBytes` 默认 8192 字符，超预算截断并打 `truncated` 标记；`bytes` 记原始长度，`kept` 为进入模型的字符数。合并标题 `## Source: <path> (<scope>)`，条目间 `--- project-doc ---`（第 8 章）。
  - 真实：`core/src/agents_md.rs:49` `DEFAULT_AGENTS_MD_FILENAME`、`:55` `AGENTS_MD_SEPARATOR`、`:184` 截断告警（带 remaining/size/路径）、`:218` paths、`:488` `text()`；并发探测祖先目录上限 256；预算按 UTF-8 字节；`project_root_markers`（如 .git）判项目根；多环境走 `environment_labeled_text` 加环境标签。
- 会话记忆 / 跨会话检索（FTS5 / session_search / 长期记忆）：教程未涉及 FTS5、session_search、长期记忆检索。会话记忆即 Thread 内 Item 历史 + 压缩摘要；跨会话身份经 rollout session_meta 恢复（第 5、11 章）。
- 环境上下文 diff：`compareEnvironment` 对 cwd / shell / approvalPolicy / sandbox / networkAccess 五个标量逐字段比较，writableRoots 排序后比较；输出变更字符串数组与 changed 标志，用于指令增量检测与审计。真实 `environment_context.rs:185` filesystem 块、`:472` network 块（allowed / denied）；`environment_selection.rs:58` `MAX_TURN_ENVIRONMENT_CWD_BYTES` 8KB 拦截病态超长 cwd（第 9 章）。
- 写入机制（审批 / 冲突更新 / 有界大小）：教程未涉及 AGENTS.md 自写、审批写入或冲突更新；教学侧只读装配。
- 代价：教学省略并发探测、marker 根判定、字节预算与多环境标签，只保留层级顺序、截断标记与来源标题主线（第 8 章）。


<!-- ===== Hermes Agent ===== -->
## 9. 记忆

- **项目记忆文件（AGENTS.md / MEMORY.md / USER.md …）**：
  - `memories_dir` 下两份人可读、agent 可写的 Markdown：`MEMORY.md`（自身长期事实记忆：环境事实、稳定偏好、流程口径，2200 字符/约 800 token）与 `USER.md`（用户画像：角色、职责、表达偏好，1375 字符/约 500 token），各占配额互不挤占。（第 12 章 12.1、附录 A）
  - `AGENTS.md`/`.hermes.md` 是仓库/项目约定文件，进 context 层，不是记忆配额。（第 26 章）
- **会话记忆 / 跨会话检索（FTS5 / session_search / 长期记忆）**：
  - `session_search` 是 agent 级工具：模型在当前会话想不起旧细节时主动调用，工具返回命中片段和出处 `[session_id:seq]` citation，不把全部历史塞进 prompt。（第 13 章 13.1）
  - FTS5 + bm25 排序；mini `search(query, *, limit=5, exclude_session=None)`，查询词逐词加引号、词间 OR，最多取前 12 个词，空查询退化 `""`；真实 `search_messages` `limit=20`，支持来源/角色/时间边界/会话白名单/分页/`SearchSort.RELEVANCE`。（第 13 章 13.2、13.3）
  - 兜底文案「没有找到与「…」相关的历史会话。」；压缩摘要前缀清单 `[CONTEXT COMPACTION`、`[CONTEXT SUMMARY]:`，浏览/检索不把摘要句当独立事实重复命中（mini 不做该排除）。（第 13 章 13.3）
  - 外部记忆提供者：`MemoryProvider` ABC（`agent/memory_provider.py:131`），钩子 `is_available/initialize/hermes_home 绑定/system_prompt_block/prefetch/sync_turn/on_turn_start/get_tool_schemas/handle_tool_call/shutdown`；`MemoryManager`（`agent/memory_manager.py:205`）内置记忆永远第一、外部最多一个、fan-out 异常隔离；mini `add_provider` 不可用直接拒、已有提供者再注册抛 `ProviderConflictError`。Honcho 式辩证用户建模定位：加深「你是谁」的模型，不替代 MEMORY.md 稳定事实配额。（第 16 章 16.1、16.2）
- **写入机制（审批 / 冲突更新 / 有界大小）**：
  - `MemoryStore` 每 AIAgent 一份，同时持有加载时冻结的 prompt 快照；条目用 `§` 分隔；`add` 校验非空、禁 `§`、去重；`_commit` 先拼候选整体算字符数，超限返回 `over_limit`、原文完整保留；`save()` 临时文件再 replace。（第 12 章 12.2、12.3）
  - **锁定源码动作**：`_STORE_ACTIONS` 含 `add/replace/remove/patch` + 批量 `operations`（一批操作作为全有或全无单元提交）；mini 实现 `add/replace/patch/remove`；没有 `read` 动作（内容已在 volatile 快照里）。`_MAX_CONSOLIDATION_FAILURES_PER_TURN=3`（issue #42405）。（第 12 章 12.2、第 21 节冲突 1）
- **代价**：写满时新信息进不来；超长条目压缩也救不回；过程细节必须回历史会话找；FTS5 不做语义向量检索，词面不重合会漏召，外部提供者可接向量式召回属另一条扩展路线。（第 13 章 13.4、第 29 章取舍 a）
