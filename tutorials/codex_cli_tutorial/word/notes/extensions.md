# 扩展组 · 源码锚点笔记（rollout / codemode / skills / agents）

> 基线：openai/codex commit `6d81c1ff938eb52a6984cbe0e7f5de7938a2c6c2`。
> 真实 Rust 源码只读对照，mini_codex 为教学确定性复刻；行号均按该 commit 核对。

## 1. 模块对照表

| mini 模块 | 职责 | 真实源码锚点（codex-rs/...:行号） |
| --- | --- | --- |
| `rollout.ts` | JSONL 会话记录、坏行容错读取、Thread/事件重建、fork 复制、生命周期回调挂钩 | `rollout/src/recorder.rs:1`（模块说明：.jsonl 持久化用于回放/排查）、`:117`（`RolloutRecorderParams::Create/Resume`）、`:234`（`RolloutRecorderParams::new`）、`:2275`（`append_rollout_item_to_path`）、`:2288`（`open_rollout_for_append`，append 打开文件）；`rollout/src/lib.rs:48`（`parse_rollout_item`）、`:63`（`decode_rollout_line`：剥离 timestamp/ordinal/images 后解码 tagged enum）、`:90`（`parse_rollout_line`：逐行容错入口） |
| `codemode.ts` | code-mode 工具目录预算、`tools`/`search` 沙箱执行、结果截断、超时与异常兜底、`execute` 工具注册 | `code-mode/src/tool_catalog.rs:12`（`Catalog`：revision + 缓存快照 + namespace 指令）、`:26`（`prepare`：按内容相等性决定是否换快照）、`:60`（`accepted`：host 确认后落定新快照）；`tools/src/code_mode.rs:43`（`augment_tool_spec_for_code_mode`：把工具声明增强为 code-mode 定义）；`code-mode/src/grpc_session/mod.rs:103`（HTTP/2 gRPC 连接的 code-mode 会话）、`:118`（惰性连接 `http/https/unix` 端点）；`code-mode/src/disabled.rs:1`（宿主关闭时的不可用 provider） |
| `skills.ts` | SKILL.md frontmatter 解析、多 root 发现与坏文件跳过、目录预算、`$`/显式名称提及、按需注入片段 | `skills/src/parser.rs:44`（`parse_skill_frontmatter_metadata`：name 兜底、description 必需、长度校验）、`:200`（`extract_frontmatter`：顶部 `---` 到下一个 `---`）；`skills/src/loading.rs:24`（`LoadedSkillRoot`：单 root 加载结果）、`:34`（`LoadedSkills`：skills + errors）、`:114`（`SkillRootLoader` trait：根顺序、优先级、快照复用）；`skills/src/selection.rs:44`（`collect_explicit_skill_mentions`：显式提及选择）、`:121`（`select_skills_from_mentions`：按目录顺序匹配）；`skills/src/mentions.rs:87`（`extract_tool_mentions`）、`:113`（`extract_tool_mentions_with_sigil`：`$` 签名）、`:250`（`is_mention_name_char`：`a-zA-Z0-9_-`）；`core/src/plugins/injection.rs:15`（`build_plugin_injections`：技能/插件正文注入指令）、`core/src/plugins/discoverable.rs:11`（可发现插件列举） |
| `agents.ts` | 角色定义、子代理线程登记、深度守卫、消息板、spawn/send/wait 工具面 | `core/src/agent/registry.rs:85`（`session_depth`：从 SessionSource 取深度）、`:93`（`next_thread_spawn_depth`：饱和 +1）、`:97`（` exceeds_thread_spawn_depth_limit`：`depth > max_depth`）；`core/src/agent/role.rs:30`（`DEFAULT_ROLE_NAME = "default"`）、`:48`（`apply_role_to_config`：角色受限覆盖父会话配置）；`core/src/agent/control.rs:122`（`LocalAgentControl`：经 manager state 派生/消息）、`:145`（`send_input`：向子线程投递输入）；`core/src/tools/handlers/multi_agents.rs:1`（委派工具面总览）、`:88-92`（spawn/send/wait/close/resume 处理器）；`core/src/tools/handlers/multi_agents_spec.rs:76`（`create_spawn_agent_tool_v1`）、`:100`（工具名 `spawn_agent`）；`message-board/src/in_memory.rs:47`（`InMemoryMessageBoards`）、`:76`（`InMemoryAgentMessageBoard`：单代理消息板） |

## 2. Rollout 机制要点（rollout.ts）

- **记录结构**：`RolloutLine` 的 `type ∈ session_meta / turn / item / event / compaction`，与真实 `RolloutItem` tagged enum 对应。真实实现里每条记录还带 `timestamp`、`ordinal`、images 信封（lib.rs:63-87）；教学版只保留 `ts` + 类型化载荷。
- **写入**：真实 `RolloutRecorder` 是后台 writer task（recorder.rs:157 `RolloutCmd` 队列），先入 `pending_items`，persist/flush 成功后才弹出（recorder.rs:2164），并带 writer lock 与压缩落盘；教学版逐条 `appendFileSync` 到 `<threadId>.jsonl`，无缓冲、无后台任务。
- **容错读取**：`RolloutRecorder.read` 逐行 `JSON.parse`，坏行跳过并计数（`badLines`），对应 lib.rs:63 `decode_rollout_line` 在解析边界捕获 serde 错误的容错思路；真实实现另有 `reverse_jsonl_scanner` 从尾部扫断点。
- **重建**：`threadFromRollout` 由 `session_meta` 复原身份与环境，`turn` start/end 复原状态与 tokenUsage，`item` 复原历史；`replayRollout` 额外把 `event` 记录还原成事件数组。真实 codex 从 rollout 恢复还会重建 ResponseItem 历史与模型序号（`codex_history::InitialHistory/ResumedHistory`，lib.rs:32-35）。
- **分叉**：`forkFromRollout` 深拷贝历史、换线程 id、`parentThreadId` 指回原线程、turn id 重新生成、item 内容不变；真实 fork 还会在 rollout 写分叉记录并保留 `forked_from_id`（recorder.rs:118-131）。
- **挂钩方式**：ThreadManager 构造后不能替换 options 回调，因此 `createRolloutCallbacks(dir)` 返回 `onThreadStart / onTurnFinish / recorderFor / files`，由调用方在 `new ThreadManager({ ..., onThreadStart, onTurnFinish })` 时传入；`attachRollout(manager, dir)` 是保留旧名称的包装，内部就是 `createRolloutCallbacks`，返回 `{ hooks, recorderFor, files }`。

## 3. Code Mode 机制要点（codemode.ts）

- **目录协商**：真实 Catalog 在每次会话准入（admission）时缓存一份工具快照，内容相等就复用旧 revision（tool_catalog.rs:26-49）；教学版 `catalog()` 按注册顺序遍历，`budgetTokens`（默认 2000，4 字符/token）内能放下的进 `listed`，其余进 `hidden` 并提示 `search("keyword")`。
- **纳入判定**：教学版把 `kind ∈ {mcp, code_mode}` 的工具视为 code-mode 可用；真实 codex 中 MCP 工具默认进入 code mode，工具描述会经 `augment_tool_spec_for_code_mode` 附加调用样本（tools/src/code_mode.rs:43）。
- **沙箱执行**：真实 code-mode 在独立 gRPC 沙箱进程里跑 JS（grpc_session/mod.rs:103）；教学版用 `node:vm` 同进程隔离，只注入：
  - `tools.<name>(args)` 代理：按名查注册表处理器，拿回 `outcome.output`，调用轨迹记入 `calls`；
  - `search(keyword)`：返回名字包含关键词的工具名数组；
  - `console`：no-op，禁止沙箱代码污染主进程输出。
- **边界**：`vm.Script` 的 `timeout` 只保护同步执行；`await` 悬挂由外层 `Promise.race` 兜底，超时返回 `ok:false, error:'code mode timeout'`。结果 `String()` 后截断到 `maxResultChars`；跨 realm 的异常没有 `instanceof Error`，取 `thrown.message` 兜底。
- **工具注册**：`install()` 幂等注册唯一名为 `execute` 的 `code_mode` 工具；`buildCodeModeSpec(host)` 生成声明，description 写明 `await tools.<name>({...})` 与 `search("keyword")` 语法。

## 4. Skills 机制要点（skills.ts）

- **解析**：`parseSkillMd` 识别顶部 `---` 包裹的 frontmatter，行级 `key: value` 解析并剥除成对引号；`name` 缺省时用路径目录名兜底（对应 parser.rs:64-69 的 `default_name` 回调），`description` 必需、缺失判坏。真实 parser 走 serde_yaml 并有标量修复（parser.rs:98-181），教学版不做 YAML 容错。
- **发现**：`discoverSkillsWithReport` 在给定 roots 下匹配 `<root>/<name>/SKILL.md`，按 root 顺序 + 名称字典序返回，同名先发现者胜出；坏文件进 `skipped` 不打断整体加载，对应 loading.rs:24-37 的 root 级结果与错误收集。
- **目录预算**：`skillsCatalog` 输出 `<available_skills>` 块，`budgetChars`（默认 1200）放不下的进 `omitted` 并写提示；真实实现按上下文 token 预算选择注入哪些 skill（selection.rs:121-197）。
- **提及**：`mentionedSkills` 识别 `$skill-name`（mentions.rs:113、:250 的名字字符集）与正文显式名称，按目录顺序返回命中的已知 skill。
- **注入**：`projectSkillForPrompt` 把正文包成 `<skill name="...">` 片段；真实注入链路见 `core/src/plugins/injection.rs:15`，目录渲染见 `core/src/plugins/render.rs`。

## 5. 多代理机制要点（agents.ts）

- **角色**：`BUILTIN_ROLES` 含 `default`（继承父会话）、`explorer`（`read-only`、`never` 审批，只读调研）、`worker`（`workspace-write`，执行修改）。真实 `AgentRole` 还能覆盖模型、推理强度、人格、技能与 features（role.rs:33-45），教学版只保留沙箱/审批/指令字段。
- **深度守卫**：`AgentManager.spawn` 先算父线程深度（`depthOf`），子代理深度 = 父深度 +1，超过 `maxDepth`（默认 2）抛 `max depth exceeded`，对应 registry.rs:93-98 的 `next_thread_spawn_depth` 与 `exceeds_thread_spawn_depth_limit`。
- **子线程**：派生线程带 `parentThreadId`、`subagent:<role>` label，沙箱/审批取角色覆盖、缺省继承父线程；模型缺省继承父线程，工具调用里可显式给 `model`。真实子代理还继承 provider、cwd 与动态工具（multi_agents.rs:4-6）。
- **消息板**：`sendMessage` 只接受 `running` 状态的代理，`done/failed` 拒收返回 false；真实 `InMemoryAgentMessageBoard` 维护单代理消息序列（in_memory.rs:76）。
- **工具面**：`registerMultiAgentTools` 注册 `spawn_agent / send_message / wait_agent` 三个 `multi_agent` 工具；`spawn_agent` 以实际发起线程（`ctx.threadId`）为父做深度守卫，工具层把拒绝/异常回传成 `tool_result`，不崩掉父 turn。真实工具面还有 close/resume 与 v2 schema（multi_agents.rs:88-92、multi_agents_spec.rs:119+）。

## 6. 案例与测试映射

| 案例 / 测试 | 覆盖模块 | 快照 / 测试 |
| --- | --- | --- |
| `demos/demo_05_rollout_resume.mjs` | rollout.ts 落盘、读重建、replay、fork、坏行容错 | `outputs/expected/05_rollout_resume.json` |
| `demos/demo_23_codemode.mjs` | codemode.ts 目录预算、tools 调用、search、截断、异常、install 幂等 | `outputs/expected/23_codemode.json` |
| `demos/demo_24_skills.mjs` | skills.ts 解析/发现/目录/提及/注入，自包 ContextBuilder 端到端 | `outputs/expected/24_skills.json` |
| `demos/demo_25_subagent.mjs` | agents.ts 直接 spawn、端到端 spawn_agent、深度守卫、消息板拒收 | `outputs/expected/25_subagent.json` |
| `tests/rollout-extension.test.mjs` | 上述四组全部断言：写读/容错/重建/fork、目录/执行/搜索/截断/异常/超时、解析/发现/目录/提及、spawn/守卫/消息板/工具注册 | `node --test tests/rollout-extension.test.mjs`（21 条断言） |

## 7. 教学取舍备忘

- 真实 rollout 有后台 writer、writer lock、压缩落盘、图片信封、state_db 与 session index；教学版全部省略，只保留「只追加 JSONL + 容错读取 + 可重建/可分叉」主线。
- 真实 code-mode 是跨进程 gRPC 沙箱；教学版 `node:vm` 同进程隔离，无进程级隔离强度，仅用于演示编排模型与边界处理。
- 真实 skills 加载走真实文件系统、支持快照缓存与产品过滤；教学版用内存 `files` 映射。
- 真实多代理有角色配置文件、模型覆盖、spawn 配额与 v2 工具 schema；教学版只保留角色受限覆盖、深度守卫与消息板。
