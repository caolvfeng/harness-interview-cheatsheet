// 第 12 章：工具执行管线——快照 → 权限 → before hook → 执行 → after hook → result part。
import { createMiniOpenCode, ScriptedProvider, installPlugin, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '12_tool_pipeline';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({ initialFiles: { '/project/a.txt': 'alpha' } });

  // 权限：本次会话 deny 掉 webfetch（所以它会在 permission 阶段失败，不会进 hook 与 execute）
  const session = rt.store.create({ title: 'pipeline', model: 'scripted/x', permissionRules: [{ action: 'webfetch', resource: 'https://example.com', effect: 'deny' }] });

  // 插件：在 context 域把 read 从本轮工具列表里删掉 —— 调用它只会让这一个调用失败
  installPlugin(rt.hooks, {
    id: 'hide-read',
    setup(ctx) {
      ctx.on('session', 'context', (payload) => {
        payload.tools = payload.tools.filter((tool) => tool.name !== 'read');
      });
    },
  });
  installPlugin(rt.hooks, {
    id: 'trace',
    setup(ctx) {
      ctx.on('tool', 'execute.before', (payload) => { payload.input.__traced = true; });
      ctx.on('tool', 'execute.after', (payload) => { payload.metadata.traced = true; });
    },
  });

  rt.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      {
        toolCalls: [
          { name: 'read', input: { path: 'a.txt' } }, // 不在快照里
          { name: 'shell', input: { command: 'echo ok' } }, // 正常
          { name: 'webfetch', input: { url: 'https://example.com' } }, // 权限拒绝
        ],
      },
      { text: 'pipeline finished' },
    ],
  }));

  await rt.runner.send(session.id, 'call three tools');

  const results = rt.store.get(session.id).messages
    .flatMap((message) => message.parts)
    .filter((part) => part.type === 'tool_result')
    .map((part) => ({ name: part.name, isError: Boolean(part.isError), output: part.output, stage: part.metadata?.stage, traced: Boolean(part.metadata?.traced) }));

  return {
    results,
    shellSucceededWhileOthersFailed: results.find((r) => r.name === 'shell').isError === false,
    permissionRequested: rt.approval.requests.length,
    hookCalls: rt.hooks.calls,
    requestTools: rt.runner.deps.getProvider('scripted/x').requests[0].tools,
    lesson: '管线顺序：快照（删掉的工具不可见）→ 权限（deny/ask）→ before（改输入/拒绝）→ execute → after（改输出）→ 写 result part',
  };
}