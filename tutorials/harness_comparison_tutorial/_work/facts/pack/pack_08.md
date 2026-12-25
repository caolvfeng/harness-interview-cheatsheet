# 第 8 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 8. 工具输出治理

- **截断 / 落盘 / spill / 预算**：
  - 教学 `read` 工具：单行超 `MAX_LINE_CHARS=2000` 字符截断并附 `…[单行超长已截断]`；默认 `DEFAULT_READ_LINES=2000` 行，用 `offset`（起始行，0 开始）/ `limit` 分页；返回 `truncated: offset+limit < lines.length` 与 `totalLines/returnedLines`。（第7章 7.1、第15章 15.1）
  - 教学 bash：`exec` 带 `timeout`（默认 `30000` ms）、`maxBuffer: 1024*1024`（1MB）、`windowsHide:true`；失败返回错误结果文本。（第15章 15.1）
- **具体阈值与函数**：`resolveInWorkspace` 做路径边界；真实 PI 在 `core/tools/truncate.ts` 提供 `truncateHead / truncateTail / truncateLine`，bash 工具用 `output-accumulator.ts` 在上限内按策略保留头部或尾部，并在结果里写明原始大小与截断说明。（第7章 7.2、第15章 15.1）
- **目的与代价**：原则是截断必须让模型知道「内容被截断了、怎么拿剩余部分」，不能悄悄丢数据；代价是大文件/长输出需要模型显式分页再次读取。教学工具结果只有文本块，无图片/附件块。（第7章 7.2、第23章 23.2）


<!-- ===== DeepAgents ===== -->
## 8. 工具输出治理

- 截断 / 落盘 / spill / 预算：真实目录含 `_blob_offload.py`（大块内容外置）、`_overflow_clip.py`（溢出裁剪）、`_message_eviction.py`（消息淘汰），与摘要中间件配合形成分级上下文治理（第10章「工具输出卸载与长上下文保护」）。
- 具体阈值与函数：教学 `ToolOutputSlimMiddleware(backend, max_chars=300, preview_chars=120)`：结果标记错误或长度 ≤ `max_chars` 原样返回；否则计算内容 sha256 前 12 位 digest，写入 `/artifacts/{tool_name}-{digest}.txt`，记入 `offloaded_paths`；返回 stub 含总字符数、artifact 路径、头尾 `preview_chars` 预览、省略字符数；`metadata` 合并 `offloaded_to`（第10章）。
- 目的与代价：避免大输出挤占窗口、降低 token 成本与噪声，模型按需回读原文；错误结果不卸载——错误信息需模型立即完整阅读修正，卸载反而增加一次读取成本（第10章）。
- 分级顺序与风险：先局部降噪（blob offload / overflow clip）→ 再全局压缩（摘要）→ 最后消息淘汰（message eviction）；digest 48 bit 截断存在碰撞可能、并发写语义未定义（教学版直接覆盖，生产应临时文件 + 原子 rename）、工具输出可能含密钥/内网地址/隐私，落盘前应脱敏或禁止外置（第10章「进阶追问」）。


<!-- ===== DSH / Cordis ===== -->
## 8. 工具输出治理

- **截断 / 落盘 / spill / 预算**：mini_dsh 未实现输出截断、落盘 spill 或输出预算；工具结果原样进入 `tool/result` 事件并投影为 tool 消息（第 8 章 / 第 14 章）。Spill 机制见第 7 节（第 14 章）。
- **具体阈值与函数**：
  - 注册表 `ToolRegistryService`（tools.ts，第 8 章）：`register(tool)` 同名抛 `工具 ${name} 已注册`，并用 `ctx.effect` 登记删除 Map 项的清理；`get/list/schemas`；`schemas()` 只导出 `name/description/inputSchema`，不泄露 execute 实现。
  - 执行管线 `execute(call: ToolCall)`：查表 → `tools/pre-execute` waterfall → 检查 `payload.denied` → 审批 → `tools/execute` waterfall → 无 result 报 `工具未返回结果` → `tools/post-execute` waterfall → 返回 `postPayload.result ?? payload.result`。
  - 默认执行器（构造函数内 effect 注册，监听器名 `default-tool-executor`）：审批通过时 `approvedArgs = structuredClone(payload.args)`；执行前比对 `JSON.stringify(approvedArgs)` 与 `JSON.stringify(args)`，不一致返回 `工具参数在审批后被修改，拒绝执行`（isError）；`tool.execute` 抛错转 `工具执行失败：${message}`（isError）。
- **目的与代价**：目的是把失败标准化为 isError，让 Loop 能把失败作为下一轮模型上下文；代价是 `post-execute` 可改写结果，模型看到的可能不是工具真实输出，审计基线必须保留原始 result 并记录改写者——本教学版未单独存 originalResult，生产应补（第 8 章）。


<!-- ===== OpenCode ===== -->
## 8. 工具输出治理

- 截断 / 落盘 / spill / 预算：`ToolOutputStore.process(text, {maxLines, maxBytes})`；默认 `maxLines=2000`、`maxBytes=50*1024`（50KB）。超限后头尾各留一半（`half=floor(maxLines/2)`），中间写 `outputs/spill/<toolout_XXXX>.log`，给模型的文本为 `head ... [N lines omitted; full output spilled to <displayPath>] ... tail`；未超限原样返回（第10章）。
- 具体阈值与函数：`MAX_LINES=2000`、`MAX_BYTES=50KB`、保留 7 天（策略声明，教学版无定时清理）；`dir` 与 `displayPrefix` 可配置，记录 `{id, displayPath, bytes, lines}`。事件里 assistant 文本截到 120 字符；`ScriptedProvider` 请求消息摘要截到 160 字符；摘要各字段截断 60/80/100/120 字符（第10章、第1章、loop.ts）。
- 目的与代价：省上下文又不丢数据，模型可按需 read/grep 回中间段；失败模式是模型只看头尾以为掌握全文，缓解为 stub 写明省略行数与关键提示（如「含 3 处 ERROR」），提示词要求修改前回读原文。教学版 spill 文件用独立计数器，路径前缀可换，方便测试与真实目录隔离。


<!-- ===== DeerFlow ===== -->
## 8. 工具输出治理

- **截断 / 落盘 / spill / 预算**：`truncate_tool_output` 头半尾半保留，标记 `...[truncated N chars]...`，返 `{truncated, original_chars, kept_chars, omitted_chars}`；`clip_tool_message` 回写元数据（第 8 章）。真实工具输出预算由 Layer1 工具输出预算中间件控制；write_file 按模型有效输出预算在描述尾部追加预算提示，让模型不把流式 80 KB 上限误当成单次补全上限；该适配通过克隆工具改描述完成，不就地修改模块级单例（第 11 章）。
- **具体阈值与函数**：mini 工具输出预算 `tool_output_max_chars=600`（ContextBudget）；真实流式上限注释为 80 KB（第 11 章）。会话内文件展示限额：`_MAX_FILES_PER_CONTEXT_SECTION=10`、`_MAX_DISPLAY_FILE_SIZE_BYTES=1024**4`（第 9 章）。
- **目的与代价**：目的是控制上下文膨胀与注意力稀释；代价是截断后细节不可恢复，需要时重新查询（第 8、31 章）。


<!-- ===== Codex CLI ===== -->
## 8. 工具输出治理

- 截断 / 落盘 / spill / 预算：
  - 教学路由层头尾保留截断，末尾追加截断标记，轨迹记 `output truncated` 备注；demo 中 200 字符输出截到 80 字符预算、最终长度 89、头部仍是前 20 个 x（第 13 章 demo_13 longOutput 段）。
  - 真实：`core/src/unified_exec/mod.rs:77` 输出上限 1 MiB，`:78` token 上限 = 字节 / 4；`utils/output-truncation/src/lib.rs:54` `formatted_truncate_text` 头尾截断。
  - 轨迹留痕：调用号、工具名、成败、耗时、批次序号、备注；教学耗时固定 10ms 阶梯，不读真实时钟，保证快照稳定（第 13 章）。
- 具体阈值与函数：教学截断预算在 ToolRouter 输出包装；超时见第 15 章 shell（教学 1000ms / 真实 10_000ms，退出码 124）；Code Mode 返回值另截 500 字符（第 23 章）。
- 目的与代价：头尾信息最有价值，截掉中间；教学版不做真实字节/ token 双预算折算，截断口径为确定性字符预算（第 13、15 章）。


<!-- ===== Hermes Agent ===== -->
## 8. 工具输出治理

- **截断 / 落盘 / spill / 预算**：
  - 终端工具 `TerminalTool` `max_output_chars=2000`；未超长原样返回；超长按「60% 头部 + 尾部」切分：`head=int(2000*0.6)`，`tail=2000-head-40`，中间插截断标记，记录 `truncated` 标志；每条命令写进 `process_log` 供排障与回放。（第 19 章 19.4）
  - 未配置后端直接返回退出码 127 与 stderr 说明，不抛异常；本地后端超时按 `TimeoutExpired` 归成退出码 124。（第 19 章 19.3、19.4）
  - 会话检索摘要 `max_chars=1200`（真实单条 `max_content_len=1200` 发现性上限），超长截断补省略号。（第 13 章 13.3）
- **具体阈值与函数**：
  - 回填模型上下文的工具错误体上限 `_MAX_TOOL_ERROR_CHARS=2048`（`tools/registry.py:50`）；日志保留更长前缀 `_MAX_LOGGED_ERROR_CHARS=8192`；截断标记 `… [truncated]`；真实另有 `_bound_json_error_result` 扫 JSON 结果里的 `error` 字段（防 handler 直接 `json.dumps({"error":...})` 绕过截断，错误跨重试一轮轮堆叠）。（第 18 章 18.2、附录 B 第 18 章）
  - `ExecResult` 统一信封：`command/backend/exit_code/stdout/stderr/cwd/duration_ms/truncated/env_keys`；`one_line()` 把 stdout 压成单行摘要。（第 19 章 19.2）
- **目的与代价**：异常堆栈可能很长且重试跨回合堆叠，有界截断保证错误体始终占固定上下文预算；日志留长前缀供排障。代价是回填给模型的上下文看不到完整错误细节。（第 18 章 18.2）
