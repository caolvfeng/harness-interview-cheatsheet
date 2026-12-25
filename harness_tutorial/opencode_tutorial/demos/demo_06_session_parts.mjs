// 第 6 章：Session / Message / Part 的数据形状，以及 fork 的隔离语义。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '06_session_parts';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({ initialFiles: { '/project/README.md': '# doc' } });
  rt.registerProvider(new ScriptedProvider({
    id: 'main',
    models: ['scripted/x'],
    script: [
      { text: '先读一下文件', toolCalls: [{ name: 'read', input: { path: 'README.md' } }] },
      { text: '读完了：这是 doc' },
    ],
  }));
  const session = rt.store.create({ title: 'parts', model: 'scripted/x' });
  await rt.runner.send(session.id, '看看 README');

  const shape = rt.store.get(session.id).messages.map((message) => ({
    role: message.role,
    parts: message.parts.map((part) => (part.type === 'tool_call' ? `tool_call:${part.name}` : part.type === 'tool_result' ? `tool_result:${part.name}` : part.type)),
  }));

  const forked = rt.store.fork(session.id);
  const original = rt.store.get(session.id);
  const originalText = original.messages[0].parts[0].text;
  forked.messages[0].parts[0].text = 'mutated in fork';
  const payloadIsolated = original.messages[0].parts[0].text === originalText;

  const upToFork = rt.store.fork(session.id, original.messages[1].id);

  return {
    shape,
    messageCount: original.messages.length,
    forked: {
      parentID: forked.parentID,
      messageCount: forked.messages.length,
      newMessageIDs: forked.messages[0].id !== original.messages[0].id,
      payloadIsolated,
    },
    forkUpToAssistant: {
      messageCount: upToFork.messages.length,
      lastRole: upToFork.messages[upToFork.messages.length - 1].role,
    },
    storedInRealOpenCode: 'SQLite: session_v2 / message / part 表，WAL 模式',
  };
}