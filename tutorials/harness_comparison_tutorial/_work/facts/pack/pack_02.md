# 第 2 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 2. 模型接入

- **Provider 抽象 / 支持的供应商**：
  - 抽象：`StreamFn = (model: Model, request: LLMRequest, options?: StreamOptions) => AsyncIterable<ProviderEvent>`；内核只依赖这一个函数类型，换掉 `streamFn` 即可从 Mock 切真实模型，Loop 一行不改。（第2章 2.2）
  - 真实 pi-ai 把 40 多家供应商差异藏在统一流式接口后；教学工程只内置 `MockLLM`（按剧本确定性产出）与 `EchoLLM`（回显最后一条用户消息，供 RPC/CLI 联调）。（第2章 2.2、第1章 1.1）
- **流式 / 工具调用格式**：
  - `ProviderEvent` 联合成员：`start`（partial 空内容）、`text_delta`、`thinking_delta`、`toolcall_end`（一个完整工具调用块）、`done`（带 stopReason 与 usage 的最终消息）、`error`（失败/中断消息）。（第2章 2.2、TABLE 4）
  - `LLMRequest` 只有 `messages: Message[]` 与 `tools: ToolDefinition[]` 两项；工具调用块 `ToolCallContent = { type:'toolCall', id, name, arguments }`，id 缺省由调用序号生成 `call_<index>_<i>`；工具结果靠同一 `toolCallId` 配对。（第2章 2.2、第5章 5.1）
- **回退链 / 重试 / 凭据**：
  - 教学离线：无重试、无凭据；`StreamOptions` 仅透传 `signal?: AbortSignal` 与 `apiKey?: string`。（第2章 2.2）
  - 真实 PI：凭据由 `core/auth-storage.ts` 与 `core/runtime-credentials.ts` 管理，支持 API Key 与 OAuth；模型选择由 `core/model-registry.ts`、`core/model-resolver.ts` 解析，真正调用走 `packages/ai` 供应商实现；教学不复刻这些外围模块。（第2章 2.1、自测题答案3）
- **模型配置在哪**：
  - 教学 `Model` 接口字段：`id / name / provider / api / contextWindow / maxTokens / reasoning / cost{input,output}`；`createModel` 缺省值：`id:'mock-model'`、`provider:'mock'`、`api:'mock'`、`contextWindow:128000`、`maxTokens:4096`、`reasoning:false`、`cost:{0,0}`，可被 `overrides` 覆盖（测试里常用 `createModel({ contextWindow:160 })` 触发压缩）。（第2章 2.2）
  - 真实 PI：设置先经 `core/settings-manager.ts` 合并全局与项目设置，再由 registry/resolver 解析模型；用量统计在 `core/usage-totals.ts`，缓存在 `core/cache-stats.ts`。（第2章 2.1、第8章 8.1）
  - 用量与成本口径：`Usage` 字段含 `input / output / cacheRead / cacheWrite / totalTokens / cost`；教学工程按输入、输出线性计算成本，真实 PI 在 `usage-totals.ts` 按会话汇总、在 `cache-stats.ts` 统计缓存命中。三条限额参数直接约束循环：`contextWindow` 用于压缩判断，`maxTokens` 触顶返回 `stopReason:'length'` 触发截断保护，`maxTurns` 限制最大轮数。成本控制四手段：默认工具集尽量小以省工具声明 token、工具输出分级截断、达阈值即压缩并合理设 `reserveTokens`、为任务设 `maxTurns` 与超时。（第8章 8.1、8.3）


<!-- ===== DeepAgents ===== -->
## 2. 模型接入

- Provider 抽象 / 支持的供应商：`create_deep_agent(model=...)` 接受 LangChain 聊天模型对象或模型标识字符串；中间件通过 `wrap_model_call` 或 `bind_tools` 影响模型可见的工具与提示词（第3章「模型接入与离线脚本模型」）。教程未枚举具体供应商清单。
- 流式 / 工具调用格式：真实模型走 LangChain 标准工具调用协议。工程离线侧 `ScriptedChatModel`（`demos/_support.py`，全文 101 行）继承 `BaseChatModel`：`_generate` 返回 `ChatResult(generations=[ChatGeneration(message=self.script.pop(0))])`，`_stream` 产出单个 `AIMessageChunk(chunk_position="last")`；`bind_tools` 解析 BaseTool / dict / 可调用对象名，写入 `bound_tool_names`（第3章）。
- 回退链 / 重试 / 凭据：真实模型重试与降级在教程中明确列为未实现项（第28章）。脚本模型脚本耗尽时抛 `RuntimeError("ScriptedChatModel 脚本已用完，但模型又被调用了一次")`（第3章）。离线 demo 不需要 API Key；`_support.py` 导入时显式赋值（非 setdefault）`LANGSMITH_TRACING=false`、`LANGCHAIN_TRACING_V2=false`、`LANGCHAIN_TRACING=false`，避免已有环境为 true 时后台上报 403 噪音（第3章）。
- 模型配置在哪：模型经 `create_deep_agent(model=...)` 入参；脚本模型字段含 `script`（预设 AIMessage 队列）、`requests`（每次请求快照）、`bound_tool_names`、`label="scripted"`；`tool_call(name, args, call_id)`、`final(text)` 为构造辅助函数（第3章）。
- 请求可观测口径：`_generate` 把每条消息的 type、content、tool_calls 快照进 `requests`，并记录 `bound_tools` 与 `remaining_script` 长度；`last_tool_messages(result)` 筛出 type 为 tool 的消息，`system_text_from_request` 取 system 消息内容；测试据此断言工具集合、系统提示注入与历史压缩轮次（第3章 `_support.py` 源码段）。
- 离线确定性：16 个 demo 与 1 个 capstone 全部使用脚本模型，不访问真实模型服务，输出确定、无需 API Key、可做快照回归；脚本耗尽时立即报错暴露「被测流程比预期多调用一次模型」的配置错误（第3章；前置课一自测题）。


<!-- ===== DSH / Cordis ===== -->
## 2. 模型接入

- **Provider 抽象 / 支持的供应商**：
  - 抽象接口 `LLMProvider`（types.ts）：`name: string`、`models: string[]`、`complete(messages: ChatMessage[], tools: ToolDefinition[], options?): MaybePromise<LLMResponse>`（第 0.2 章 / 第 10 章）。
  - mini_dsh 内置实现 `ScriptedLLMProvider`：确定性假模型，按脚本游标逐次返回固定响应，离线、无 API Key、可快照（第 10 章）。教程未列出真实供应商名单；真实口径中 base 包依赖含 `dsh-llm-deepseek`、`dsh-llm-pi-ai`、`dsh-llm-retry`、`dsh-credentials-local` 等（base 包 package.json，教程正文未展开）。
- **流式 / 工具调用格式**：
  - 消息格式 `ChatMessage`：`role: 'user'|'assistant'|'system'|'tool'`、`content: string`，可选 `toolCallId`、`toolName`、`toolCalls: ToolCall[]`（types.ts，第 0.2 章）。
  - 工具调用 `ToolCall`：`id`、`name`、`arguments: Record<string, unknown>`；模型响应 `LLMResponse`：`content`、可选 `toolCalls`、`usage { inputTokens, outputTokens }`、`provider`、`model`（types.ts，第 0.2 章 / 第 10 章）。
  - 教学内核未实现流式（SSE / 增量文本）；`complete` 一次性返回完整 `LLMResponse`。
- **回退链 / 重试 / 凭据**：
  - mini_dsh：`LLMService.register` 同名 provider 抛错；首个注册者成为默认；dispose 时若删的是默认 provider，切到剩余列表第一个或清空；`setDefault(provider, model)` 校验 provider 与 model 均存在，否则抛 `Provider 不存在` / `模型不存在`；`complete` 在 `options.provider` 指定时用指定值（model 缺省回退默认 model），否则用默认选择；无默认 provider 抛 `尚未注册 LLM Provider`，provider 查不到抛 `Provider 不存在`（llm.ts，第 10 章）。
  - 重试、超时、用量统计、凭据解析、请求目的声明：教程在第 10 章列为"模型治理还包括"的真实议题，**教学内核未实现**；真实 base 包有 `dsh-llm-retry`、`dsh-credentials-local`、`dsh-timeout-policy` 等对应包（base 包 package.json）。
  - `ScriptedLLMProvider` 的 cursor 只增不减，超出脚本长度后重复最后一条响应；`usage` 缺省回退 `{ inputTokens: 0, outputTokens: 0 }`，`model` 取 `models[0]`（llm.ts，第 10 章）。
- **模型配置在哪**：mini_dsh 配置在代码内：`LLMService` 内存 Map 保存 `defaultSelection { provider, model }`；Loop 每轮渲染系统提示时取 `llm.getDefault()?.model ?? 'scripted-model'`（loop.ts，第 9 章）。教程未涉及配置文件（yaml/json）声明模型的机制。


<!-- ===== OpenCode ===== -->
## 2. 模型接入

- Provider 抽象 / 支持的供应商：Provider 只暴露 `complete(request)` 一个方法，Loop 不关心背后供应商（第1章「Provider 抽象与多供应商切换」）。真实口径：模型元数据在 models.dev，wire 编码集中在 `packages/llm/src`，provider 在 `plugin/provider/*`；`packages/llm` 分四轴——协议（anthropic-messages/bedrock/gemini/openai-chat/openai-compatible/openai-responses）、路由与认证（含 SigV4）、providers、缓存策略（第15章）。教学内核 `ScriptedProvider` 服务脚本化响应，记录每次请求的 model/system/工具名/消息摘要作为观测探针。
- 流式 / 工具调用格式：教学内核非流式，`complete` 返回 `{text, toolCalls, finishReason, usage:{input,output}}`；`finishReason` 有工具调用为 `tool-calls`，否则 `stop`。wire 编码三种：`openai-chat`（system 当首条消息、工具放 `function.parameters`）、`anthropic-messages`（顶层 system、工具 `input_schema`、tool_result 进 user content 块）、`openai-responses`（`instructions` + `input`）（第15章 `encodeChatRequest`）。
- 回退链 / 重试 / 凭据：模型解析三级回退「缓存 → 内嵌快照 → 网络」，`attempts` 记录每步结果（cache:hit / cache:miss / snapshot:hit / network:ok / network:failed / network:skipped）；真实 models.dev 缓存 60 分钟刷新（第15章、第30章）。教学内核无真实网络、无重试、无凭据管理；`ScriptedProvider.crashAt` 可模拟进程崩溃。Provider 选择顺序：会话 `meta.providerID` → 按 `provider.models` 匹配 modelID → 默认 provider → 第一个 provider；兜底返回 `(no provider registered)` 空实现（runtime.ts `getProvider`）。
- 模型配置在哪：模型标识 `providerID/modelKey`（如 `openai/gpt-5-codex`）；会话 `model` 缺省 `options.model ?? 'openai/gpt-5-codex'`；agent 可带默认 model；`models.list/models.resolve` 两个 RPC 暴露目录与解析结果（第1、15章）。教学快照内嵌 4 provider 6 模型：gpt-5-codex（400000 上下文，openai-responses）、gpt-4.1（128000，openai-chat）、claude-sonnet-5-5（200000，anthropic-messages）、deepseek-v4（128000，openai-chat）。
- 模型选择与切换细节：`getProvider` 先查会话 `meta.providerID`（且该 provider 存在），再遍历 providers 找 `models` 含该 modelID 的，再退默认 provider、第一个 provider；注册第一个 provider 时自动记为 `defaultProviderID`。切换供应商是换 providerID 或模型字符串，Loop 代码一行不改；`ScriptedProvider` 每次请求记录 model/system/工具名/消息摘要（消息文本截 160 字符），并累计 `tokensUsed`、`crashAt` 可在指定轮次抛 `simulated process crash`（第1章）。
- Claude Agent 桥接模型：真实 `plugin/provider/claude-agent` 把 Claude Code 当外部运行时；`buildClaudeAgentEnvelope` 生成启动上下文——system 声明「You are running inside OpenCode (the host process owns permissions and context)」，`claudeCodeBuiltins=[]`、`skills=[]`、`hooks='disabled'`、`permissionMode='dontAsk'`，`allowedTools` 与 `inProcessMcpServer='opencode'` 把 OpenCode 工具经进程内 MCP server 暴露为 `mcp__opencode__<name>`；`runClaudeAgentBridge` 模拟外来 agent 先调一个 OpenCode 工具再回答（第15章）。


<!-- ===== DeerFlow ===== -->
## 2. 模型接入

- **Provider 抽象 / 支持的供应商**：真实工厂 `create_chat_model(name, thinking_enabled=False, app_config=None, attach_tracing=True, model_overrides=None, **kwargs)`；`name` 空→`config.models[0]`；`resolve_class` 映射 `ChatOpenAI→GuardedChatOpenAI`、`ChatDeepSeek→GuardedChatDeepSeek`、`ChatAnthropic→GuardedChatAnthropic`（第 7 章）。
- **流式 / 工具调用格式**：教程未单列流式协议字段；工具调用经 LangChain 工具 schema 适配；图根部已挂 tracing 时必须 `attach_tracing=False`，否则重复 span（第 7 章）。
- **回退链 / 重试 / 凭据**：`resolve_model_fallbacks` 去重自身/重复项；未知名告警跳过；授权过滤；构建失败跳过；套用备选自身窗口/输出上限/视觉；同一 `model:use` 策略，授权解析失败 fail closed。`None` 覆盖值忽略；覆盖在 thinking/Codex 变换之前施加（第 7 章）。
  - mini：`ModelSpec(name/provider/底层模型名/max_tokens/thinking·vision/fallbacks/api_key_env/温度)`；`FallbackChatModel` 记 `attempts {model, ok/code}`，仅 retryable 继续降级；`ModelError(code/message/retryable)`；validate 要求 `max_tokens>0`、fallback 已注册、非 scripted provider 的 `api_key_env` 前缀须为 `OPENAI_`/`ANTHROPIC_`/`DEEPSEEK_`/`ARK_`/`GEMINI_`；`_build_chain` 检测环；`resolve(requested, default)`（第 7 章）。
  - mini 默认模型 `local-scripted`（max_tokens 4096，无 fallback）；`local-fallback`（max_tokens 2048，fallback→local-scripted）；demo_07 覆盖：主模型 retryable 限流、strict non-retryable `auth_failed`、全败 `no_candidates`（第 1、7 章）。
- **模型配置在哪**：真实 `AppConfig.models` 与运行配置；模型名/thinking/overrides 经装配层传入工厂；mini `AppConfig.models`、`default_model="local-scripted"`（第 1、7 章）。


<!-- ===== Codex CLI ===== -->
## 2. 模型接入

- Provider 抽象 / 支持的供应商：
  - 教学 `ProviderRegistry.forModel`：按 models 列表匹配模型名，列表含 `'*'` 即通配；找不到抛错 `no provider registered for model: missing-model`。demo 路由示例：`gpt-5-codex` → `openai-responses`，`local/llama` → `compat-gateway`（第 6 章 demo_06 快照）。
  - 真实口径：`core/src/client.rs:376` `ModelClient`、`:409` `ModelClientSession` 每 turn 惰性建 WebSocket，复用 `x-codex-turn-state` 做 sticky-routing；`model-provider.rs:126` `ModelProvider` trait；内置 provider 与配置声明的自定义 provider 都挂在这一层（第 6 章）。
- 流式 / 工具调用格式：
  - 教学 `ModelRequest(model/instructions/input/tools/maxOutputTokens)`；`ModelResponse(events/text/reasoning/toolCalls/usage/finishReason)`；`ModelEvent` 四型：`reasoning_delta / output_text_delta / function_call / completed`。
  - `toResponsesRequest` 映射：assistant 条目 → `output_text`，其余 → `input_text`，reasoning → `summary_text`；function_call 与 function_call_output 按 `call_id` 成对；工具快照映射为 `type=function` 的 schema；固定 `tool_choice=auto`、`parallel_tool_calls=true`、`stream=true`（第 6 章）。
  - 估算口径：`estimateRequestTokens` 把 instructions、序列化历史、工具名+描述+schema 拼接后按 4 字符 ≈ 1 token 估算，再加 16 固定余量；文本按 24 字符切片生成增量事件，callId 形如 `call_<n>_<i>`（第 6 章）。
  - 真实 `finishReason` 取值 stop / tool_calls / length / error，决定 loop 进入工具执行、收尾还是记失败；教学有工具调用时默认 tool_calls，否则 stop，step.error 单独置 error（第 6 章）。
- 回退链 / 重试 / 凭据：教程未涉及真实模型重试链、降级与凭据注入。教学 `ScriptedModel` 按剧本回复，缺省纯文本 `"ok"`；`crashAt` 按调用序号抛错，崩溃前第一次请求仍已记账（recordedCalls=2）；`step` 取 script 中 min(callIndex, len-1) 兜底；usage 由 `estimateRequestTokens` / `approxTokens` 估算（第 6 章）。
- 模型配置在哪：真实配置层 `config/mod.rs:734` 为 `model: Option<String>`；教学默认 `model=codex-mini`，模型供应方可由配置用户层指定（第 19 章 demo_19：provider 由用户层指定 openai）。


<!-- ===== Hermes Agent ===== -->
## 2. 模型接入

- **Provider 抽象 / 支持的供应商**：
  - 真实工程支持 18 家以上 provider，内置别名映射把 `claude` 归到 anthropic、`codex` 归到 Responses 等；provider 名识别不到再靠 `base_url` 主机名兜底。（第 8 章 8.3）
  - 运行期 provider 由 `agent/agent_init.py:281` `_resolve_api_mode()` 解析；注册表在 `agent/provider_registry.py`，凭据池在 `agent/credential_pool/`，凭据来源在 `agent/credential_sources.py`；mini 只保留 key 列表轮换这一最小形态。（第 8 章 8.3、第 21 节冲突 10）
- **流式 / 工具调用格式**：
  - 三种 api_mode：`chat_completions`、`codex_responses`、`anthropic_messages`；真实另有 `bedrock_converse`；插件可经 `register_transport(api_mode, cls)` 注册自定义传输，已注册模式视为显式，不会被静默改回 Chat Completions。（第 8 章 8.1、8.3）
  - 模式解析四级阶梯（first match wins）：①是否实际路由到 OpenAI 兼容端点 → ②显式传入的 api_mode / 已注册传输 → ③provider 名改写（`openai-codex`/`xai`/`xai-oauth` → Responses；`anthropic`/`api.anthropic.com`/尾缀/`anthropic` → Messages；`bedrock` → Converse；`nous`/`nous-portal`/`nousresearch` 走 `nous_api_mode` 双 wire）→ ④`base_url` 主机名启发式 → 默认 `chat_completions`。URL 驱动判断必须放最后，保证 provider 名改写优先（#63425）。（第 8 章 8.2）
  - 工具 schema 三外壳：Chat Completions `{"type":"function","function":{name,description,parameters}}`；Responses `{"type":"function","name","parameters"}`；Anthropic `{name,description,input_schema}`。（第 8 章 8.2）
  - 用量字段口径：`prompt_tokens ↔ input_tokens`、`completion_tokens ↔ output_tokens`；reasoning 载体 `reasoning_content` / `reasoning.summary` / `thinking` 块，按 provider 策略决定回放时是否上送。（第 8 章 8.2、0.3）
- **回退链 / 重试 / 凭据**：
  - 三类异常：`RateLimitError`（429/限流）、`ServerError`（5xx 服务端）、`AuthError`（401/403）。（第 9 章 9.2）
  - `FallbackChain` 字段：`providers/attempts/switches/active_index/final_provider`；限流与服务端错误直接记录失败并 break 到下一家；鉴权失败先问凭据池 `refresh()` 轮换一把 key，同一 provider 最多一次刷新重试，刷新不出新 key 才切走；成功后更新 `active_index`、累计 `switches`，尝试以 `{provider, outcome, credential, ...}` 记入 `attempts`（凭据标签如 `auth#2`、`fallback#1`）。（第 9 章 9.2）
  - 辅助任务（视觉、压缩、标题生成、审批分类、review 等）各有独立回退链与参数修复阶梯（剥 `temperature`/`max_tokens`/`reasoning`）；全部耗尽抛统一 `LLMError("所有 provider 都失败：回退链耗尽")`。（第 9 章 9.3、附录 A）
- **模型配置在哪**：`HermesConfig` 不可变，派生副本走 `with_(**changes)`（`dataclasses.replace`）；`model/base_url/api_key` 构造期注入；BatchRunner 构造默认 `model="claude-opus-4-20250514"`、`num_workers=4`、`batch_size/run_name/distribution="default"/max_iterations=10`、`ephemeral_system_prompt`（只在执行期使用、不写进轨迹）、`log_prefix_chars=100` 等。（第 4 章、第 5 章 5.3、附录 B 第 5 章）
