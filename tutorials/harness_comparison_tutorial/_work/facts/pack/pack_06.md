# 第 6 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 6. 系统提示装配

- **分层 / 来源（base、developer、AGENTS.md、skills 目录、环境上下文…）**：
  - 教学装配顺序：基础提示（`DEFAULT_SYSTEM_PROMPT`：「你是一个严谨的工程助手。先理解目标，再决定是否调用工具；只根据工具返回的事实作答，不确定就明确说明。」）→ 追加规则（`APPEND_SYSTEM.md`）→ 项目约定（AGENTS.md 等渲染段）→ 技能索引。（第4章 4.1、第12章 12.2、第21章 21.2、第22章 22.1）
  - 项目记忆来源：`CONTEXT_FILE_CANDIDATES = ['AGENTS.override.md','AGENTS.md','AGENTS.MD','CLAUDE.md','CLAUDE.MD']`，每个目录取第一个命中；渲染标题 `## 项目约定（从 AGENTS.md 等文件自动加载）`。（第12章 12.1、12.2）
  - 真实 PI：`core/system-prompt.ts` 把系统提示拆成基础规则、工具说明、项目上下文、技能索引、追加规则等 section，按稳定顺序拼装。（第21章 21.2）
- **静态 vs 动态 / 缓存稳定性的处理**：提示缓存要求请求前缀稳定，故系统提示与工具声明在会话中尽量不变；动态加工具走 `declareToolChanges` 追加增量声明，而不是悄悄重排系统提示；压缩摘要追加在历史前部、保留区保持稳定；每次请求都会变的内容（时间戳、随机数）不要进前缀。教学未实现缓存计费，但 `Usage.cacheRead/cacheWrite` 预留了统计口径。（第8章 8.2、第21章 21.2）
- **具体文件或函数**：`agent.ts` 的 `DEFAULT_SYSTEM_PROMPT`；`memory.ts` 的 `loadProjectMemory / renderProjectMemory / buildSystemPromptWithMemory`；`resources.ts` 的 `ResourceLoader.reload`（产出 `systemPrompt`、`appendSystemPrompt`、`extensions/skills/prompts/diagnostics`）、`parseSkillMarkdown`、`renderPromptTemplate`。`reload` 扫描两个根目录：`extensions` 下 `.ts/.mjs/.js` 入集合并按文件名排序；`skills/<name>/SKILL.md` 解析后按技能名入 Map（同名后者覆盖，缺 `SKILL.md` 记一条 diagnostics）；`prompts/*.md` 取首个非空行作描述（截 100 字）；`SYSTEM.md` 项目覆盖全局，`APPEND_SYSTEM.md` 追加。加载器不缓存结果，每次 `reload` 重读磁盘；模板占位符 `{{args}}`、`{{$ARGUMENTS}}` 等价替换为调用参数，其余 `{{key}}` 用 vars 填充，未知变量原样保留。（第12章 12.2、第21章 21.1、第22章 22.1）


<!-- ===== DeepAgents ===== -->
## 6. 系统提示装配

- 分层 / 来源（base、developer、AGENTS.md、skills 目录、环境上下文…）：
  - 基础提示词 `final_system_prompt`；profile 可定制基础提示词与工具描述覆盖（`tool_description_overrides`）；Skills 目录块（`## Skills System`）；Memory 的 `<agent_memory>` 块；pinned 技能全文消息（第2、16、18章）。
  - 记忆位于中间件栈尾部，使记忆变化不破坏前面的提示缓存前缀（第2、18章）。
- 静态 vs 动态 / 缓存稳定性的处理：
  - 真实 `MemoryMiddleware` 支持 `add_cache_control=True`，在 Anthropic 模型下给记忆块加缓存断点，减少重复系统提示成本（第18章）。
  - 教学版用 `<agent_memory>`、`## Skills System`、`extra_skill` 标记做幂等去重，避免多轮请求重复拼接（第16、18章）。
- 具体文件或函数：`MemoryMiddleware.before_agent / modify_request`；`SkillsMiddleware._catalog`；`create_deep_agent` 的 `final_system_prompt`（第2、16、18章）。


<!-- ===== DSH / Cordis ===== -->
## 6. 系统提示装配

- **分层 / 来源（base、developer、AGENTS.md、skills 目录、环境上下文…）**：
  - mini_dsh 由 `SystemPromptService`（prompt.ts，第 7 章）按 id 注册提示词片段；插件可分别贡献 persona、工作目录、Plan Mode、技能说明并按优先级组合。
  - 变量插值：`render(variables)` 把片段中 `{{var}}` 替换为传入值；Loop 每轮传入 `{ cwd: '/workspace', model: 默认模型名 }`（loop.ts，第 9 章）。
  - 教程未涉及 AGENTS.md / MEMORY.md 等文件来源，也未区分 base/developer 分层；Skill 目录块注入在教学版缺失（第 22 章）。
- **静态 vs 动态 / 缓存稳定性的处理**：
  - 片段冲突时没有结构化合并，只是字符串拼接；优先级相同则注册顺序取决于 Map 插入顺序（prompt.ts，第 7 章）。
  - 系统提示每轮都 append 新事件而不是覆盖第一条：会话日志只追加，模型每轮看到的 system 是什么必须可审计；覆盖会丢失历史版本（第 7 章自测题）。
  - 变量未提供时 interpolate 保留原 `{{key}}` 占位符、不抛错，缺失变量会在输出中可见，也可能把占位符发给模型（第 7 章自测题）。
- **具体文件或函数**：`prompt.ts` / `SystemPromptService.register(id, content, priority = 100)`（同名 id 抛 `系统提示词片段 ${id} 已存在`，返回删除函数）、`render(variables)`、`list()`（返回 `{ id, priority }[]`）；渲染按 `priority` 升序、空行连接。


<!-- ===== OpenCode ===== -->
## 6. 系统提示装配

- 分层 / 来源（base、developer、AGENTS.md、skills 目录、环境上下文…）：`buildRequest` 拼两段 system——`base`（`agent.system ?? DEFAULT_BASE_PROMPT`）与 `instructions`（context baseline + `extraSystem` 动态部分）。指令源具名：内置 base 提示词、`AGENTS.md:<path>`（从当前目录一路向上收集，越靠近项目排越后，后写覆盖感更强）、`date`、`mcp:<server>:instructions`；技能目录块 `<available_skills>` 与 Code Mode 工具目录由 `extraSystem` 每次请求动态生成，不进静态 context 源（第9章「系统上下文：AGENTS.md 指令源与 per-model 提示词」、runtime.ts）。
- 静态 vs 动态 / 缓存稳定性的处理：指令源按哈希存值，首次请求不发更新消息；之后源哈希变化才在 step 边界追加一条 `role=system` 的 `[context update]` 消息，不改写历史（保护前缀缓存、可审计）。per-model 提示词由 `session.context` hook 注册（`registerPerModelPromptPlugin`，owner `builtin:optimize`）：模型串含 `gpt` 且不含 `oss`/`gpt-4` 时把主提示词替换为 `GPT_PROMPT`（优先 patch 工具、减少工具调用）；含 `claude` 时追加 `ANTHROPIC_EXTRA`（编辑前先说明意图）；`gpt-4.1` 不动。
- 具体文件或函数：`mini_opencode/context.ts`（`ContextService.set/remove/list/collectAgentsMd/renderBaseline/reconcile`）、`plugin.ts`（`registerPerModelPromptPlugin`、`GPT_PROMPT`）；`DEFAULT_BASE_PROMPT` 文案以「You are OpenCode, a coding agent running in a terminal」为基础（第9章 demo_09 快照）。
- 指令源顺序与哈希：`collectAgentsMd` 从 cwd 逐级向上，收集到的路径按「越靠近项目排越后」入库，后写覆盖感更强；每条源以 `AGENTS.md:<path>` 为 key，内容哈希存在 `context.meta`。`reconcile` 首次请求只把源写入 baseline、不发更新消息；后续任何源哈希变化，才在会话末尾追加 `[context update]` 系统消息并刷新哈希。`date` 源在装配时写入 `context.set('date','2026-12-23')`，进入静态 baseline（第9章、runtime.ts）。


<!-- ===== DeerFlow ===== -->
## 6. 系统提示装配

- **分层 / 来源**：真实系统提示保持静态；动态上下文（当前日期 + 可选记忆）由 `DynamicContextMiddleware` 作为 `<system-reminder>` 注入首条 HumanMessage，以复用前缀缓存（第 5 章）。记忆文本落在 `<memory>` 块 element-text 位置，后端必须 HTML 转义 `<`、`>`、`&`（否则 `</memory>` 闭合注入块）（第 27 章）。技能经 `SkillActivationMiddleware`：`/skill-name` 开头确定性加载完整 SKILL.md；`slash_source_owner_token=secrets.token_urlsafe(24)`（第 5 章）。
- **静态 vs 动态 / 缓存稳定性**：系统消息每回合重建，固定 `SYSTEM_MESSAGE_ID`；运行时数据块单独成 HumanMessage；保持系统提示静态以复用前缀缓存（第 5 章）。`durable_context_snapshot` 是冻结持久上下文视图，重放时套用当前 PII 策略；稳定策略保留提示前缀，后续变更以追加隐藏消息 ride 上（0.2、ThreadState 注释）。
- **具体文件或函数**：`DynamicContextMiddleware`、`SkillActivationMiddleware`、`DeferredToolPromotionAuditMiddleware`（有 deferred_names 时）、`DurableContextMiddleware`（摘要前捕获已完成委派与已加载技能，再注入持久上下文通道）（第 5 章）；mini 运行时数据块用 `RUNTIME_DATA_TAG` 包裹（第 5 章代码段）。
- **分层来源中的 AGENTS.md / 项目记忆文件**：教程未涉及该类静态项目指令文件。


<!-- ===== Codex CLI ===== -->
## 6. 系统提示装配

- 分层 / 来源（base、developer、AGENTS.md、skills 目录、环境上下文…）：
  - 固定顺序：`base → environment → agents_md → skills → user_instructions → extraSections`；base 直出，其余包 `<source name="...">` 片段，使模型区分规则来自全局 / 项目 / 用户追加（第 7 章）。
  - 上下文投影 `buildInput`：先放最后一条 context_compaction 的 developer `<compacted_summary>`，再投影 `replacedItemIds` 之后的尾部历史（第 7、11 章）。
- 静态 vs 动态 / 缓存稳定性的处理：
  - 内容指纹：对源文本算 FNV 短哈希 + 字符数；`reconcile` 返回 changed 源，仅 agents_md 变化时附追加提示，避免把全量历史指令重复解释一遍（第 7 章）。
  - `envHolder` 是 ContextService 持有的同一份引用：每次 build 前先用真实线程的 cwd/sandbox/审批覆盖，多线程各自不同沙箱也能在系统指令里如实呈现（runtime.ts 源码段；第 29 章）。
- 具体文件或函数：教学 `context.ts`（指令装配、指纹、reconcile）、`agents_md.ts`、`environment.ts`；真实 `core/src/context/base_instructions.rs:10`、`prompts/src/model_messages.rs:99` `instructions_template`、`core/src/context/developer_instructions.rs:8`（第 7 章）。


<!-- ===== Hermes Agent ===== -->
## 6. 系统提示装配

- **分层 / 来源（base、developer、AGENTS.md、skills 目录、环境上下文…）**：
  - 三层 `PromptTiers`：`stable`（身份、SOUL、工具指引、技能索引）→ `context`（AGENTS.md、`.hermes.md` 等上下文文件、调用方 `system_message`、工作区快照）→ `volatile`（技能索引、`MEMORY.md`、`USER.md`、外部记忆、时间戳行）；层间 `\n\n` 拼接。（第 10 章 10.1、附录 A）
  - 五份会变文件边界（`persona.py` `FILE_BOUNDARIES`）：`SOUL.md` 用户手写、很少变 → stable；`AGENTS.md` 仓库维护、随提交变 → context；`.hermes.md` 项目专属、优先于同目录 AGENTS.md → context；`MEMORY.md` 上限 2200 字符（约 800 token）；`USER.md` 上限 1375 字符（约 500 token），agent 自写 → volatile 快照。（第 26 章 26.1、第 12 章）
  - 上下文文件收集：`_find_git_root` 找最近含 `.git` 的祖先，找不到根只看 cwd（避免向上走到 `/tmp`、`/home` 捡到 planted 文件）；候选链 `AGENTS.override.md → AGENTS.md → agents.md`；类型优先级 `.hermes.md > AGENTS.md > CLAUDE.md > .cursorrules`；mini 文件读取上限 4000 字符，超长截断。（第 26 章 26.2）
- **静态 vs 动态 / 缓存稳定性的处理**：
  - `FrozenPrompt.from_sources` 会话开始取快照；会话中改写记忆不影响本轮，下一会话才生效。（第 10 章 10.2、prelude_frozen_prompt）
  - `rebuild_after_compaction` 深拷贝 tiers，仅替换 volatile 中 `# MEMORY.md` / `# USER.md` 两节，stable/context 逐字节不动，`build_count+1`。（第 10 章 10.2、第 29 章取舍 d）
  - 临时通知层（预算警告、上下文压力、本轮提醒）只在当次请求拼到最后一条 user 上，不写回系统提示、不落库。（第 6 章九步、第 10 章）
- **具体文件或函数**：真实 `agent/system_prompt.py` 1040 行；`build_system_prompt_parts` L850；`_skills_prompt` L369；`agent/prompt_builder.py` 2000 行（`_find_git_root` L138、`_agents_md_candidates` L1830–1846、`build_memory_guidance` L220）；`agent/prompt_caching.py:18` `PromptCachePlan`。（附录 B 第 10、26 章）
- **缓存断点**：`CachePlan` 在 stable 尾、context 尾各打断点，volatile 尾不打；`mark_messages` 在最后一条非 system 消息打移动断点；真实默认四断点（静态 system 前缀、system 尾、最后两条非 system 消息），共享同一 TTL（5m 或 1h）。（第 10 章 10.3、第 26 章）
