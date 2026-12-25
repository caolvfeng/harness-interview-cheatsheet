# 第 12 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 12. Skill

- **SKILL.md 格式 / frontmatter**：路径 `skills/<name>/SKILL.md`；front matter 由两行三个减号包起，声明 `name` 与 `description`；`parseSkillMarkdown` 无 front matter 时取一级标题后首段作描述（截断 120 字符）。示例 `examples/.pi/skills/code-review/SKILL.md`（30 行）。（第20章 20.1、第22章 22.1）
- **发现路径 / 来源优先级**：全局 `~/.pi/agent/{extensions,skills,prompts}` 与项目 `<cwd>/.pi/{extensions,skills,prompts}`；roots 顺序全局在前、项目在后，同名后者覆盖前者（项目优先）。（第22章 22.1）
- **渐进披露 / 目录预算 / 按需加载**：系统提示只注入技能索引（名称 + 描述），模型判断需要时再读 SKILL.md 全文，或经斜杠命令 `/skill:code-review` 加载；技能越多，避免全文塞入每次请求的收益越大。教学 demo 06 演示把技能索引拼进系统提示交给 Agent。（第20章 20.2、第22章 22.1）
- **自写技能 / 自进化 / Curator**：教程未涉及自进化技能与 Curator 机制。真实 PI `core/skills.ts` 校验名称长度、描述长度、名称与目录名一致，处理 `.gitignore/.ignore/.fdignore` 忽略规则，并支持 `disable-model-invocation` 字段。（第20章 20.1）


<!-- ===== DeepAgents ===== -->
## 12. Skill

- SKILL.md 格式 / frontmatter：路径 `<source>/<技能名>/SKILL.md`；frontmatter 至少含 `name`、`description`，且 `name` 必须与所在目录名一致；不符的文件被忽略并产生 warning（第16章「Skills 发现与渐进披露」，skills.py 共 113 行）。
- 发现路径 / 来源优先级：扫描 sources 下直接一层（`rel.count("/") != 1` 忽略）；后加载 source 的同名技能覆盖先加载版本（第16、17章「多来源覆盖」）。
- 渐进披露 / 目录预算 / 按需加载：系统提示只注入目录（名称、描述、路径，`## Skills System` 块），模型按需 `read_file(limit=1000)` 读全文；单技能大小上限 `MAX_SKILL_SIZE = 10*1024*1024` 字节，超限记 warning；`pinned_skills` 把指定技能全文作为带 `extra_skill` 标记的 HumanMessage 常驻并按标记去重（第16章）。
- 自写技能 / 自进化 / Curator（如有）：教程未涉及技能自进化或 Curator；技能本质是「给模型的说明书」自然语言说明，不是可执行代码插件（第17章）。
- 安全边界：技能正文可影响模型行为，来源不可信时等于让外部内容对 Agent 下指令；技能建议的 shell/写文件动作必须靠权限、沙箱、审批兜底，不能只信任提示词（第17章）。
- 目录文案与 pinned 副作用：目录块标题为 `## Skills System`，提示「按需使用 read_file 读取 SKILL.md 全文（limit=1000），不要凭名称猜测步骤」；pinned 技能全文作为 `<skill name="..." path="...">` HumanMessage 常驻，优点是模型一定看得到、不受压缩丢弃影响，缺点是每个请求都占全文 token，技能多了直接挤占工作上下文，只应 pinned 少量高频短技能（第16章；第17章「进阶追问」）。
- 同名冲突排查：加载器按 sources 顺序扫描，后扫到的同名技能覆盖前者；无效 frontmatter 走 warning 收集/打印，同名覆盖通常只留下最终字典一份；生产治理建议分层用户/组织来源、对同名覆盖发显式 warning、禁止不可信来源覆盖内置安全技能（第17章）。


<!-- ===== DSH / Cordis ===== -->
## 12. Skill

- **SKILL.md 格式 / frontmatter**：教学版 `SkillDefinition`（types.ts）：`name`、`description`、`instructions`、`metadata?`；**不校验 frontmatter**，skills.ts 本身也不生成系统提示目录（第 22 章）。
- **发现路径 / 来源优先级**：教程未涉及技能目录扫描、文件路径与来源优先级；`SkillService` 只有 `register/get/list` 三个方法（第 22 章）。
- **渐进披露 / 目录预算 / 按需加载**：概念上"常驻只有目录（名字+描述），正文在模型调用 `load_skill` 时按需加载"；教学版只实现 Map 注册与加载，**缺目录块注入、缺发现路径与优先级、缺 frontmatter 校验与 name 唯一性治理、缺加载后会话内去重与 pinned 机制、缺按 policy 屏蔽**（第 22 章）。
- **自写技能 / 自进化 / Curator（如有）**：教程未涉及自写技能、技能自进化或 Curator 机制。


<!-- ===== OpenCode ===== -->
## 12. Skill

- SKILL.md 格式 / frontmatter：`---` 包住的 `name`、`description`，正文为操作说明；`parseSkillMd` 缺省 name 取路径倒数第二段（第23章「Skills：SKILL.md 发现、目录块与按需加载」）。
- 发现路径 / 来源优先级：路径正则 `/(\/skills?\/|\/\.claude\/|\/\.agents\/)/` 且文件名 `SKILL.md`；其他目录同名文件不认；扫描结果按 name `localeCompare` 排序。
- 渐进披露 / 目录预算 / 按需加载：常驻上下文只有 `<available_skills>` 名字+描述块；正文靠 `skill` 工具 `load(name)` 按需读取，正文只在需要时进上下文。policy `deny({skills})` 后技能从目录块移除且 `skill` 工具拒绝加载；`SkillService` 本身不认识 policy，拦截发生在工具层。
- 自写技能 / 自进化 / Curator：教程未涉及 Curator、技能自进化或运行时自动生成技能；技能只由文件系统扫描静态发现。


<!-- ===== DeerFlow ===== -->
## 12. Skill

- **SKILL.md 格式 / frontmatter**：真实 `parse_skill_file`：文件名须 `SKILL.md`；frontmatter 正则；YAML 失败写 diagnostics 槽不打断扫描；`name/description` 非空必填；`license` 可选；`allowed-tools` 空格串或 YAML 序列（字符串形式做便携别名归一）；`required-secrets`、`secrets-autonomous`（第 15 章）。mini `NAME_RE`：小写字母/数字/连字符 2–64 位；`SkillValidationError`（第 15 章）。
- **发现路径 / 来源优先级**：真实 `SkillCatalog` 不可变；技能从沙箱技能投影目录扫描；mini 从 `/mnt/skills/<name>/SKILL.md`（`count("/")==4`）扫描（第 6、15 章）。
- **渐进披露 / 目录预算 / 按需加载**：三层——catalog（仅名+描述常驻）/ view（按需读正文）/ activate（完整指令+允许工具入本次 run）；`handle_slash` 激活（第 15 章）。真实 search 三形态：`select:a,b` 精确（无长度/结果上限）、`+required` 前缀必含、自由文本意图排序；普通查询截断到 `MAX_QUERY_CHARS`、返 `MAX_RESULTS` 条（具体数值教程未给出，仅给常量名）（第 15 章）。
- **自写技能 / 自进化 / Curator**：真实内置工具追加条件含“技能进化配置”开关（第 11 章）；教程未单列技能 Curator 自进化流程。mini 种子技能 `data-audit、research-brief`（第 6、15 章）。


<!-- ===== Codex CLI ===== -->
## 12. Skill

- SKILL.md 格式 / frontmatter：顶部 `---` 包裹 frontmatter，声明 name 与 description；name 缺省用目录名兜底，description 缺失判坏文件；教学 `parseSkillMd` 行级解析 key:value 并剥成对引号（第 24 章）。
- 发现路径 / 来源优先级：多 root 顺序遍历，同 root 内字典序，先发现者胜；坏文件进 skipped。真实 `skills/src/parser.rs:44 / :200`（serde_yaml 解析并修复冒号等标量问题）、`loading.rs:24 / :34 / :114`、`selection.rs:44 / :121`、`mentions.rs:87 / :113 / :250`（名字字符集字母数字下划线连字符）、`plugins/injection.rs:15`、`discoverable.rs:11`。
- 渐进披露 / 目录预算 / 按需加载：目录块只列 name + 一句 description，不携带正文；按字符预算顺序累加，某行放不下则后续全部进 omitted，不按描述长度或相关性挑选；提及方式为 `$skill-name` 签名或正文显式名称；`projectSkillForPrompt` 包 `<skill name="...">`。教学 demo 预算压到 60 字符时仅 convert-doc 进 listed，pdf-tools / web-search 进 omitted（第 24 章）。渐进披露的取舍是：先在上下文里放低成本能力清单，模型确定需要哪个技能后再取正文，避免一次性把全部技能正文塞进系统指令；顺序截断保证快照可复现，代价是不做语义检索，预算紧张时排在后面的技能即使相关也会被隐藏（第 24 章）。
- 自写技能 / 自进化 / Curator：教程未涉及。


<!-- ===== Hermes Agent ===== -->
## 12. Skill

- **SKILL.md 格式 / frontmatter**：路径 `<home>/skills/<name>/SKILL.md`，frontmatter 含 `name/description`，正文按需加 `references/`；技能正文软预算真实约 24k 字符（mini 简化成 300 行提醒 W102），常驻规则留 SKILL.md、话题深度移 references/。（第 14 章 14.1、14.2）
- **发现路径 / 来源优先级**：`skills_dir` 扫描；真实记录来源标记 `agent/bundled/hub`；bundled 与 Hub 技能带 provenance，Curator 不对其归档或合并。（第 15 章 15.2、第 14 章）
- **渐进披露 / 目录预算 / 按需加载**：三层 `index_block`（只给 name + description）→ `load_body`（命中才加载正文）→ `read_reference`（打开 `references/<rel>`，resolve 后越界检查，必须仍在技能目录内）；`skill_view` 加载正文后后续每轮留在上下文。（第 14 章 14.1、第 15 章）
- **自写技能 / 自进化 / Curator**：
  - `skill_manage` 动作 `create/patch`（含批量 operations）；链路 lint → 审批挂起 → 落盘 → `registry.scan()` 重扫索引。（第 14 章 14.2）
  - linter 建议性：error 级不落盘、warning 级只提示；mini 编码 E001–E003 错误、W101–W105 警告；真实 `skill_linter.py` 227 行、`skill_manager_tool.py` 1076 行。（第 14 章 14.2、第 31 章 3.3）
  - `write_approval=True` 时写入进 pending 字典（`pend_NNN`），批准前不进索引、`index_block()` 看不到；audit 账本记录前后快照。（第 14 章 14.2、第 25 章 25.3）
  - `/learn` 从成功对话、目录、URL 或口述流程起草；`build_learn_prompt`（`agent/learn_prompt.py` L148–172）把请求拆成「要采集的来源」与「约束要求」，先查已有技能、能复用就 patch 扩展；Hub 技能落盘前独立扫描危险命令、外发脚本、明文凭据，命中即拦截。（第 14 章 14.3）
  - Curator 状态机 `active → stale → archived`：锚点 `last_activity_at` 缺失回退 `created_at`，再缺锚当前；`use_count=0` 新技能不误归档；跳过 pinned / cron 引用技能 / locked / bundled·hub。（第 15 章 15.1、15.2）
  - 合并：只在 agent 自写、未 pin、未 lock、active 的候选之间算描述字符二元组 Jaccard，≥0.55 视为重叠；保留较新者，被并入者正文附在保留者之后并打「合并自」标记，旧者归档。（第 15 章 15.2）
  - 备份：`snapshot_skills` tar.gz（`compresslevel=6`）打 `skills/`、排除顶层备份/归档目录，UTC 时间戳命名、同秒加 `-NN` 后缀；`_prune_old` 按 keep 份数修剪，`protect_ids` 保护；恢复走 `hermes curator restore`。（第 15 章 15.3）
  - `CuratorReport` 字段 `marked_stale/archived/reactivated/checked/seeded/skipped_pinned/skipped_locked/skipped_immutable/merged`；**`deleted` 永远是空列表**——从不自动删除，归档可恢复（#29912）。（第 15 章 15.1、附录 A）
  - `pin` 只防归档、合并仍可改；`lock` 拒绝一切写入路径（`skill_manage`/`write_file`/`patch`/`terminal`），含 `--yolo`、cron、子代理、curator；agent 不能自解锁，用户本人编辑器/CLI 修改不拦。（第 15 章 15.4、第 25 章 25.4）
  - 真实 `agent/curator.py` 1220 行（`apply_automatic_transitions` L210、`CURATOR_REVIEW_PROMPT` L293）、`agent/curator_backup.py` 529 行；dry-run 先出报告、人批准后 `hermes curator run` 实跑。（附录 B 第 15 章）
