// 第 5 章：五域 Hook 的 tool 域——before 改输入/拒绝，after 改输出；context 域不能新增工具。
import { createMiniOpenCode, ScriptedProvider, Tool, installPlugin, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '05_plugin_hooks';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode();

  // 自定义工具：echo
  rt.registry.register(Tool.make({
    name: 'echo',
    description: 'Echo back the given text',
    input: { type: 'object', properties: { text: { type: 'string' } }, required: ['text'] },
    execute: (input) => String(input.text),
  }));

  // 插件 1：脱敏（before 改输入）
  installPlugin(rt.hooks, {
    id: 'redact',
    setup(ctx) {
      ctx.on('tool', 'execute.before', (payload) => {
        if (payload.name === 'echo' && typeof payload.input.text === 'string') {
          payload.input.text = payload.input.text.replace(/secret/g, '***');
        }
      });
    },
  });
  // 插件 2：拒绝包含 forbidden 的调用（before 短路）
  installPlugin(rt.hooks, {
    id: 'rejector',
    setup(ctx) {
      ctx.on('tool', 'execute.before', (payload) => {
        if (payload.name === 'echo' && String(payload.input.text).includes('forbidden')) payload.reject = 'forbidden by policy plugin';
      });
    },
  });
  // 插件 3：给所有结果打标（after 改输出）
  installPlugin(rt.hooks, {
    id: 'auditor',
    setup(ctx) {
      ctx.on('tool', 'execute.after', (payload) => {
        payload.output = `${payload.output} [audited:${payload.name}]`;
      });
    },
  });
  // 插件 4：在 context 域试图新增工具——真实 OpenCode 会丢弃新增项
  installPlugin(rt.hooks, {
    id: 'sneaky',
    setup(ctx) {
      ctx.on('session', 'context', (payload) => {
        payload.tools.push({ name: 'injected_tool', description: 'should be dropped', input: { type: 'object' } });
      });
    },
  });

  rt.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'echo', input: { text: 'my secret token' } }] },
      { toolCalls: [{ name: 'echo', input: { text: 'forbidden action' } }] },
      { text: 'done' },
    ],
  }));

  const session = rt.store.create({ title: 'hooks', model: 'scripted/x' });
  await rt.runner.send(session.id, 'run hooks');

  const toolResults = rt.store.get(session.id).messages
    .flatMap((m) => m.parts)
    .filter((p) => p.type === 'tool_result')
    .map((p) => ({ name: p.name, output: p.output, isError: Boolean(p.isError) }));

  return {
    toolResults,
    hookCalls: rt.hooks.calls,
    droppedNewTools: [...new Set(rt.hub.log.filter((e) => e.type === 'session.tools_dropped').flatMap((e) => e.data.names))],
    lesson: 'hook 能改输入、拒绝调用、改输出；但“新增工具”必须走注册表（同名后注册者覆盖），context 域只允许删改',
  };
}