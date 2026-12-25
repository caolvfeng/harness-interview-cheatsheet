// 运行时装配：把 transport / session / loop / tools / permission / workspace 组装成一台可调用的 OpenCode。
// 真实仓库里这件事由 packages/server 的 service layer 与 plugin/internal.ts 完成。
import { EventHub, Router, createClient, createEmbeddedClient, startHttpServer } from './transport.ts';
import type { RunningServer } from './transport.ts';
import { SessionStore, InboxService } from './session.ts';
import { ContextService, registerPerModelPromptPlugin } from './context.ts';
import { HookBus } from './plugin.ts';
import { Tool, ToolRegistry, executeTool } from './tools.ts';
import type { ToolDef, ToolContext } from './tools.ts';
import { ApprovalService, PolicyService, DEFAULT_RULES, deriveChildRules, evaluate } from './permission.ts';
import type { LspRule, ShellRequest, ShellResult } from './workspace.ts';
import { VirtualFS, ShellService, createVirtualExecutor, PtySession, WorktreeService, FakeLsp, applyEdit, applyPatch } from './workspace.ts';
import { ToolOutputStore, DEFAULT_COMPACTION } from './compaction.ts';
import type { CompactionSettings } from './compaction.ts';
import { SessionRunner, InputJournal } from './loop.ts';
import { loadModelsDev, resolveModel } from './models.ts';
import { SkillService } from './skills.ts';
import { builtinAgents, agentRules, parseAgentMarkdown, resolveAgent, sessionDepth } from './agents.ts';
import type { AgentDef } from './agents.ts';
import { GoalService } from './automation.ts';
import type { McpClient } from './mcp.ts';
import { buildCatalog, runCodeMode } from './codemode.ts';
import { globToRegExp, nextId, now } from './util.ts';

export interface MiniOptions {
  initialFiles?: Record<string, string>;
  model?: string;
  compaction?: { settings?: Partial<CompactionSettings>; window?: number };
  maxSteps?: number;
  journalFile?: string;
  subagentDepth?: number;
  spillDir?: string;
  spillDisplayPrefix?: string;
  lspRules?: LspRule[];
  shellHandlers?: Record<string, (request: ShellRequest) => ShellResult | Promise<ShellResult>>;
}

export interface Runtime {
  hub: EventHub;
  router: Router;
  store: SessionStore;
  inbox: InboxService;
  context: ContextService;
  hooks: HookBus;
  registry: ToolRegistry;
  approval: ApprovalService;
  policy: PolicyService;
  fs: VirtualFS;
  shell: ShellService;
  lsp: FakeLsp;
  worktree: WorktreeService;
  skills: SkillService;
  goals: GoalService;
  agents: Map<string, AgentDef>;
  runner: SessionRunner;
  journal: InputJournal;
  outputStore: ToolOutputStore;
  providers: Map<string, any>;
  models: any;
  subagentProviderID?: string;
  defaultProviderID?: string;
  registerProvider: (provider: any) => void;
  addAgent: (agent: AgentDef) => void;
  registerMcp: (serverName: string, client: McpClient) => string[];
  client: () => ReturnType<typeof createClient>;
  embedded: () => ReturnType<typeof createEmbeddedClient>;
  listen: (port?: number) => Promise<RunningServer>;
  startSubagent: (input: { parentSessionID: string; agent: string; prompt: string; description?: string; model?: string; providerID?: string }) => Promise<any>;
  runExecute: (ctx: ToolContext, code: string) => Promise<any>;
}

export async function createMiniOpenCode(options: MiniOptions = {}): Promise<Runtime> {
  const hub = new EventHub();
  const router = new Router();
  const emit = (type: string, data: any, sessionID?: string) => {
    hub.publish(type, data, sessionID);
  };
  const store = new SessionStore(emit);
  const inbox = new InboxService(emit);
  const context = new ContextService();
  const hooks = new HookBus();
  const registry = new ToolRegistry();
  const approval = new ApprovalService(emit);
  const policy = new PolicyService();
  const fs = new VirtualFS(options.initialFiles ?? {});
  const lsp = new FakeLsp(options.lspRules ?? []);
  const shell = new ShellService(createVirtualExecutor(fs, options.shellHandlers ?? {}));
  const worktree = new WorktreeService(fs);
  const skills = new SkillService();
  const goals = new GoalService();
  const agents = new Map<string, AgentDef>(builtinAgents().map((agent) => [agent.id, agent]));
  const journal = new InputJournal(options.journalFile);
  const outputStore = new ToolOutputStore({ dir: options.spillDir ?? 'outputs/spill', displayPrefix: options.spillDisplayPrefix ?? 'outputs/spill' });
  const providers = new Map<string, any>();

  registerPerModelPromptPlugin(hooks);

  // 可选：从虚拟文件系统里加载自定义 agent（.opencode/agents/*.md）。
  for (const [path, content] of fs.files) {
    const match = path.match(/\/\.opencode\/agents\/([^/]+)\.md$/);
    if (match) agents.set(match[1], parseAgentMarkdown(content, match[1]));
  }
  // Skills 与 AGENTS.md 的初始收集
  for (const [path, content] of fs.files) {
    if (path === '/AGENTS.md' || path.endsWith('/AGENTS.md')) context.set(`AGENTS.md:${path}`, content.trim());
  }
  // Skills 只在每次请求时由 extraSystem 动态生成 <available_skills> 目录（受 managed policy 影响），不进静态 context 源。
  skills.scan(fs);
  context.set('date', '2026-12-23');

  const compactionSettings: CompactionSettings = { ...DEFAULT_COMPACTION, ...(options.compaction?.settings ?? {}) };
  const compactionWindow = options.compaction?.window ?? 128000;

  const runtime: Runtime = {
    hub, router, store, inbox, context, hooks, registry, approval, policy, fs, shell, lsp, worktree, skills, goals, agents,
    runner: undefined as any, journal, outputStore, providers, models: null,
    registerProvider(provider: any) {
      providers.set(provider.id, provider);
      if (!runtime.defaultProviderID) runtime.defaultProviderID = provider.id;
    },
    addAgent(agent: AgentDef) {
      agents.set(agent.id, agent);
    },
    registerMcp(serverName: string, client: McpClient) {
      const names: string[] = [];
      for (const tool of client.tools) {
        const name = `mcp_${serverName}_${tool.name}`;
        registry.register(Tool.make({
          name,
          namespace: `mcp_${serverName}`,
          codemode: true,
          description: tool.description,
          input: tool.inputSchema,
          execute: async (input: any) => (await client.callTool(tool.name, input)).text,
        }));
        names.push(name);
      }
      if (client.instructions) context.set(`mcp:${serverName}:instructions`, client.instructions);
      return names;
    },
    client() { return createClient({ baseUrl: 'http://127.0.0.1:0' }); },
    embedded() { return createEmbeddedClient(router, hub); },
    async listen(port = 0) { return startHttpServer({ router, hub, port }); },
    startSubagent,
    runExecute,
  };

  function getProvider(modelID: string, sessionID?: string) {
    if (sessionID) {
      const pid = store.sessions.get(sessionID)?.meta?.providerID;
      if (pid && providers.has(pid)) return providers.get(pid);
    }
    for (const provider of providers.values()) {
      if (provider.models?.includes(modelID)) return provider;
    }
    return providers.get(runtime.defaultProviderID ?? '') ?? [...providers.values()][0] ?? { complete: async () => ({ text: '(no provider registered)', toolCalls: [] }) };
  }

  function lastAssistantText(sessionID: string): string {
    const messages = store.get(sessionID).messages;
    for (let i = messages.length - 1; i >= 0; i -= 1) {
      const message = messages[i];
      if (message.role !== 'assistant') continue;
      const text = message.parts.filter((part) => part.type === 'text').map((part: any) => part.text).join('\n');
      if (text) return text;
    }
    return '(subagent produced no text)';
  }

  async function startSubagent(input: { parentSessionID: string; agent: string; prompt: string; description?: string; model?: string; providerID?: string }) {
    const parent = store.get(input.parentSessionID);
    const parentRules = runtime.runner.effectiveRules(parent);
    if (evaluate(parentRules, 'subagent', input.agent) === 'deny') {
      throw Object.assign(new Error(`权限拒绝：subagent ${input.agent}`), { code: 'permission_denied' });
    }
    const depth = sessionDepth((id) => store.sessions.get(id)?.parentID, input.parentSessionID);
    if (depth >= (options.subagentDepth ?? 1)) {
      throw Object.assign(new Error(`subagent 深度超限：当前 ${depth}，上限 ${options.subagentDepth ?? 1}`), { code: 'subagent_depth' });
    }
    const agent = resolveAgent(agents, input.agent);
    if (agent.mode === 'primary') {
      throw Object.assign(new Error(`agent ${agent.id} 不能作为子代理运行`), { code: 'agent_not_subagent' });
    }
    const childRules = deriveChildRules(parentRules, agentRules(agent, DEFAULT_RULES));
    const child = store.create({
      title: `${agent.id}: ${input.description ?? 'subagent'}`,
      agent: agent.id,
      model: input.model ?? agent.model ?? parent.model,
      parentID: input.parentSessionID,
      permissionRules: childRules,
    });
    child.meta.subagent = true;
    child.meta.providerID = input.providerID ?? runtime.subagentProviderID ?? parent.meta.providerID;

    const job: any = { id: nextId('job'), childSessionID: child.id, parentSessionID: input.parentSessionID, status: 'running' };
    emit('session.subagent.started', { jobID: job.id, from: input.parentSessionID, to: child.id, agent: agent.id }, input.parentSessionID);
    job.done = (async () => {
      try {
        // 用 send 等子会话整次 drain 跑完，再取它的最后一段文本回传给父会话。
        await runtime.runner.send(child.id, `You are a subagent spawned by another session. Work on the task and report back.\n\n${input.prompt}`, { source: 'subagent' });
        const text = lastAssistantText(child.id);
        inbox.add({
          sessionID: input.parentSessionID,
          text: `<subagent agent="${agent.id}" session="${child.id}">\n${text}\n</subagent>`,
          delivery: 'steer',
          source: 'subagent',
        });
        job.status = 'done';
        emit('session.subagent.result', { jobID: job.id, from: child.id, to: input.parentSessionID, agent: agent.id, text }, input.parentSessionID);
        if (!runtime.runner.running.has(input.parentSessionID)) {
          await runtime.runner.drain(input.parentSessionID);
        }
      } catch (error: any) {
        job.status = 'failed';
        job.error = String(error?.message ?? error);
      }
      return job;
    })();
    return job;
  }

  async function runExecute(ctx: ToolContext, code: string) {
    const session = store.get(ctx.sessionID);
    const rules = runtime.runner.effectiveRules(session);
    const snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: true });
    const codeTools = snapshot.filter((tool) => tool.codemode);
    const result = await runCodeMode(code, {
      tools: codeTools,
      call: async (name, input) => {
        const executed = await executeTool({
          registry, name, input, ctx: { ...ctx, callID: nextId('call') }, rules, hooks, approval, policy, model: ctx.model, snapshot,
        });
        return executed.output;
      },
    });
    if (!result.ok) return { __error: `codemode error: ${result.error}` };
    return result.result;
  }

  // ---------------- 内置工具 ----------------
  function registerBuiltins() {
    const diagMeta = (path?: string) => {
      const diagnostics = lsp.diagnose(fs, path);
      return diagnostics.length ? { diagnostics } : {};
    };

    registry.register(Tool.make({
      name: 'read', codemode: false, description: 'Read a file, or list a directory when the path is a directory.',
      input: { type: 'object', properties: { path: { type: 'string' } }, required: ['path'] },
      execute: (input) => {
        const resolved = fs.resolve(String(input.path ?? '.'));
        if (fs.files.has(resolved)) {
          return outputStore.process(fs.read(resolved)).content;
        }
        const children = fs.list(resolved);
        if (children.length) return children.map((path) => path.slice(resolved.length + 1)).join('\n');
        return { __error: `文件不存在：${resolved}` };
      },
    }));

    registry.register(Tool.make({
      name: 'write', codemode: false, description: 'Create or replace a file.',
      input: { type: 'object', properties: { path: { type: 'string' }, content: { type: 'string' } }, required: ['path', 'content'] },
      execute: (input, ctx) => {
        const resolved = fs.write(String(input.path), String(input.content));
        emit('file.written', { path: resolved, by: ctx.agent }, ctx.sessionID);
        return `Wrote ${resolved} (${String(input.content).length} chars)`;
      },
    }));

    registry.register(Tool.make({
      name: 'edit', codemode: false, description: 'Replace exact text in a file.',
      input: { type: 'object', properties: { path: { type: 'string' }, oldString: { type: 'string' }, newString: { type: 'string' }, replaceAll: { type: 'boolean' } }, required: ['path', 'oldString', 'newString'] },
      execute: (input) => {
        const result = applyEdit(fs, String(input.path), String(input.oldString), String(input.newString), Boolean(input.replaceAll));
        if (!result.ok) return { __error: result.error };
        return `Edited ${result.path}: ${result.replacements} replacement(s)`;
      },
    }));

    registry.register(Tool.make({
      name: 'patch', codemode: false, description: 'Add, update or delete files with a patch grammar (GPT models use this instead of edit/write).',
      input: { type: 'object', properties: { patch: { type: 'string' } }, required: ['patch'] },
      execute: (input) => {
        const result = applyPatch(fs, String(input.patch));
        if (!result.ok) return { __error: result.error };
        return `Patched ${result.changed.join(', ')}`;
      },
    }));

    registry.register(Tool.make({
      name: 'glob', codemode: false, description: 'Find files by pattern.',
      input: { type: 'object', properties: { pattern: { type: 'string' } }, required: ['pattern'] },
      execute: (input) => {
        const pattern = String(input.pattern).replace(/^\*\*\//, '');
        const regex = globToRegExp(pattern);
        const matched = [...fs.files.keys()]
          .map((path) => path.replace('/project/', ''))
          .filter((path) => regex.test(path) || regex.test(path.split('/').pop()!));
        return matched.length ? matched.join('\n') : { __error: '没有匹配的文件' };
      },
    }));

    registry.register(Tool.make({
      name: 'grep', codemode: false, description: 'Search file contents.',
      input: { type: 'object', properties: { pattern: { type: 'string' } }, required: ['pattern'] },
      execute: (input) => {
        const regex = new RegExp(String(input.pattern));
        const hits: string[] = [];
        for (const [path, content] of fs.files) {
          content.split('\n').forEach((line, index) => {
            if (regex.test(line)) hits.push(`${path}:${index + 1}: ${line.trim()}`);
          });
        }
        return hits.length ? hits.join('\n') : { __error: '没有匹配的行' };
      },
    }));

    registry.register(Tool.make({
      name: 'shell', codemode: false, description: 'Run a shell command.',
      input: { type: 'object', properties: { command: { type: 'string' }, timeoutMs: { type: 'number' } }, required: ['command'] },
      execute: async (input, ctx) => {
        const payload: any = { command: String(input.command), cwd: fs.cwd, timeoutMs: Number(input.timeoutMs ?? 5000), shell: 'virtual-sh', env: {}, sessionID: ctx.sessionID };
        await hooks.run('shell', 'create.before', payload);
        const result = await shell.run({ command: payload.command, cwd: payload.cwd, timeoutMs: payload.timeoutMs, shell: payload.shell, env: payload.env });
        if (result.timedOut) return { __error: result.stderr.trim() };
        if (result.exitCode !== 0) return { __error: `exit ${result.exitCode}\n${(result.stderr || result.stdout).trim()}` };
        return result.stdout.trim();
      },
    }));

    registry.register(Tool.make({
      name: 'webfetch', codemode: false, description: 'Fetch a URL as markdown.',
      input: { type: 'object', properties: { url: { type: 'string' } }, required: ['url'] },
      execute: (input) => `# ${input.url}\n\n(fetched page content for teaching demo)`,
    }));

    registry.register(Tool.make({
      name: 'websearch', codemode: false, description: 'Search the web (requires a configured search provider).',
      input: { type: 'object', properties: { query: { type: 'string' } }, required: ['query'] },
      execute: (input) => `1. result for ${input.query}\n2. another result for ${input.query}`,
    }));

    registry.register(Tool.make({
      name: 'question', codemode: false, description: 'Ask the user a structured question.',
      input: { type: 'object', properties: { prompt: { type: 'string' } }, required: ['prompt'] },
      execute: (input) => `User answered: proceed (${input.prompt})`,
    }));

    registry.register(Tool.make({
      name: 'skill', codemode: false, description: 'Load the full text of a skill by name.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => {
        const skillName = String(input.name);
        if (policy.denied.skills.has(skillName)) return { __error: `技能被策略禁用：${skillName}` };
        const loaded = skills.load(skillName);
        if (!loaded.ok) return { __error: loaded.error };
        return loaded.body!;
      },
    }));

    registry.register(Tool.make({
      name: 'todo', codemode: false, description: 'Write the session todo list.',
      input: { type: 'object', properties: { todos: { type: 'array' } }, required: ['todos'] },
      execute: (input, ctx) => {
        store.get(ctx.sessionID).meta.todos = input.todos;
        return `Todo list updated: ${(input.todos as any[]).length} item(s)`;
      },
    }));

    registry.register(Tool.make({
      name: 'subagent', codemode: false, description: 'Start or resume a sub-agent in a child session. Always runs in the background.',
      input: { type: 'object', properties: { agent: { type: 'string' }, prompt: { type: 'string' }, description: { type: 'string' } }, required: ['agent', 'prompt'] },
      execute: async (input, ctx) => {
        const job = await startSubagent({ parentSessionID: ctx.sessionID, agent: String(input.agent), prompt: String(input.prompt), description: input.description });
        return JSON.stringify({ status: job.status, jobID: job.id, childSessionID: job.childSessionID });
      },
    }));

    registry.register(Tool.make({
      name: 'execute', codemode: false, description: 'Run JavaScript that calls Code Mode tools through tools.<namespace>.<method>() and search(keyword).',
      input: { type: 'object', properties: { code: { type: 'string' } }, required: ['code'] },
      execute: async (input, ctx) => runExecute(ctx, String(input.code)),
    }));

    // 插件类工具（默认进 Code Mode）：opencode 命名空间的会话/工作树工具。
    registry.register(Tool.make({
      name: 'worktree_create', namespace: 'opencode', codemode: true, description: 'Create an isolated worktree copy of the project.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => JSON.stringify(worktree.create(String(input.name))),
    }));
    registry.register(Tool.make({
      name: 'worktree_list', namespace: 'opencode', codemode: true, description: 'List worktrees.',
      input: { type: 'object', properties: {} },
      execute: () => JSON.stringify(worktree.list()),
    }));
    registry.register(Tool.make({
      name: 'worktree_remove', namespace: 'opencode', codemode: true, description: 'Remove a worktree.',
      input: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'] },
      execute: (input) => `removed: ${worktree.remove(String(input.name))}`,
    }));
    registry.register(Tool.make({
      name: 'session_rename', namespace: 'opencode', codemode: true, description: 'Rename the current session.',
      input: { type: 'object', properties: { title: { type: 'string' } }, required: ['title'] },
      execute: (input, ctx) => {
        store.get(ctx.sessionID).title = String(input.title);
        return `renamed to ${input.title}`;
      },
    }));
  }
  registerBuiltins();

  runtime.models = await loadModelsDev();

  runtime.runner = new SessionRunner({
    store, inbox, emit, context, hooks, registry, approval, policy, journal,
    getProvider,
    compaction: { settings: compactionSettings, window: compactionWindow },
    maxSteps: options.maxSteps ?? 12,
    websearch: true,
    agents,
    extraSystem: (sessionID: string, codeTools: ToolDef[]) => {
      const parts = [skills.availableBlock(policy)];
      if (codeTools.length) parts.push(buildCatalog(codeTools).text);
      return parts.filter(Boolean).join('\n\n');
    },
    onIdle: (sessionID: string) => goals.onIdle(sessionID, () => 'wait'),
    executeToolHook: (input) => executeTool({
      registry, name: input.name, input: input.input, ctx: input.ctx, rules: input.rules, hooks, approval, policy,
      model: input.ctx.model, snapshot: input.snapshot, websearch: runtime.runner ? true : true,
    }),
  });

  // ---------------- RPC 契约：18 组接口里的最小子集 ----------------
  router.register('health', () => ({ ok: true, time: now() }));
  router.register('session.create', (params) => {
    const session = store.create({ title: params.title, agent: params.agent, model: params.model ?? options.model ?? 'openai/gpt-5-codex' });
    if (params.providerID) session.meta.providerID = params.providerID;
    return { id: session.id, agent: session.agent, model: session.model };
  });
  router.register('session.get', (params) => {
    const session = store.get(params.id);
    return { id: session.id, title: session.title, agent: session.agent, model: session.model, parentID: session.parentID ?? null, messages: session.messages.length };
  });
  router.register('session.list', () => [...store.sessions.values()].map((session) => ({ id: session.id, title: session.title, parentID: session.parentID ?? null })));
  router.register('session.messages', (params) => store.get(params.id).messages);

  router.register('session.prompt', async (params) => {
    const result = await runtime.runner.prompt(params.sessionID, params.text, { delivery: params.delivery ?? 'steer', source: params.source ?? 'user' });
    if (result.done) await result.done;
    const session = store.get(params.sessionID);
    return { itemID: result.itemID, queued: result.queued, messages: session.messages.length };
  });
  router.register('session.fork', (params) => {
    const forked = store.fork(params.id, params.upTo);
    return { id: forked.id, messages: forked.messages.length };
  });
  router.register('permission.reply', (params) => ({ accepted: approval.reply(params.requestID, params.reply, params.message) }));
  router.register('permission.list', () => approval.requests);
  router.register('tool.list', (params) => {
    const session = store.get(params.sessionID);
    const rules = runtime.runner.effectiveRules(session);
    const snapshot = registry.snapshot({ rules, model: session.model, policy, websearch: true });
    return { native: snapshot.filter((tool) => !tool.codemode).map((tool) => tool.name), codemode: snapshot.filter((tool) => tool.codemode).map((tool) => tool.name) };
  });
  router.register('agent.list', () => [...agents.values()].map((agent) => ({ id: agent.id, mode: agent.mode, hidden: Boolean(agent.hidden), model: agent.model ?? null })));
  router.register('skill.list', () => skills.available(policy).map((skill) => ({ name: skill.name, description: skill.description, path: skill.path })));
  router.register('models.list', () => {
    const out: any[] = [];
    for (const provider of Object.values(runtime.models.data.providers) as any[]) {
      for (const model of Object.values(provider.models) as any[]) out.push({ id: `${provider.id}/${model.id}`, contextWindow: model.contextWindow, protocol: model.protocol });
    }
    return out;
  });
  router.register('models.resolve', (params) => {
    const resolved = resolveModel(runtime.models.data, params.model);
    return { protocol: resolved.protocol, npm: resolved.provider.npm, api: resolved.provider.api, contextWindow: resolved.model.contextWindow };
  });
  router.register('session.setProvider', (params) => {
    store.get(params.sessionID).meta.providerID = params.providerID;
    return { ok: true };
  });
  router.register('session.todos', (params) => store.get(params.sessionID).meta.todos ?? []);
  router.register('session.compaction', (params) => store.get(params.sessionID).compaction ?? null);

  void now;
  return runtime;
}