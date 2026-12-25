// 第 1 章：同一套 Loop，换两个 Provider，代码一行不改。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '01_provider_swap';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({ initialFiles: { '/project/README.md': '# OpenCode demo\nprovider agnostic' } });

  // Provider A：会先调用一次 read 工具，再给出最终回答
  rt.registerProvider(new ScriptedProvider({
    id: 'provider-a',
    models: ['scripted/a'],
    script: [
      { toolCalls: [{ name: 'read', input: { path: 'README.md' } }] },
      { text: 'Provider A: README 已读取，内容是 OpenCode demo。' },
    ],
  }));
  // Provider B：直接回答，不调用工具
  rt.registerProvider(new ScriptedProvider({
    id: 'provider-b',
    models: ['scripted/b'],
    script: [{ text: 'Provider B: 不需要读文件也能回答。' }],
  }));

  const sessions = [];
  for (const model of ['scripted/a', 'scripted/b']) {
    const session = rt.store.create({ title: `swap-${model}`, model });
    await rt.runner.send(session.id, '请介绍一下这个项目');
    const last = rt.store.get(session.id).messages.filter((m) => m.role === 'assistant').pop();
    sessions.push({
      model,
      providerUsed: rt.runner.deps.getProvider(model, session.id).id,
      messageRoles: rt.store.get(session.id).messages.map((m) => m.role),
      finalText: last.parts.filter((p) => p.type === 'text').map((p) => p.text).join(''),
    });
  }

  return {
    sessions,
    loopChanged: false,
    lesson: '模型选择顺序：session → agent → config 默认；Loop 只依赖 complete() 这个契约',
  };
}