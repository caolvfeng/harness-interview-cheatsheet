// 第 26 章：同一个 Router，两种前端接入——embedded 进程内（toWebHandler/fetch 注入）与真实 HTTP 服务器。
import { createMiniOpenCode, createClient, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '26_embedded';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({ initialFiles: { '/project/a.txt': 'alpha' } });
  rt.registerProvider(new ScriptedProvider({
    id: 'main', models: ['scripted/x'],
    script: [{ toolCalls: [{ name: 'read', input: { path: 'a.txt' } }] }, { text: 'read done' }],
  }));
  const session = rt.store.create({ model: 'scripted/x' });
  await rt.runner.send(session.id, 'read a.txt');

  // ---------- A. embedded：不监听端口，fetch 被注入到 handler，不碰全局 fetch ----------
  const embedded = rt.embedded();
  const originalFetch = globalThis.fetch;
  let globalFetchCalls = 0;
  globalThis.fetch = ((...args) => { globalFetchCalls += 1; return originalFetch(...args); });
  let embeddedHealth;
  let embeddedAgents;
  let embeddedTools;
  let embeddedMessages;
  try {
    embeddedHealth = await embedded.call('health', {});
    embeddedAgents = await embedded.call('agent.list', {});
    embeddedTools = await embedded.call('tool.list', { sessionID: session.id });
    embeddedMessages = await embedded.call('session.messages', { id: session.id });
  } finally {
    globalThis.fetch = originalFetch;
  }

  // ---------- B. 真实 HTTP server + 普通 fetch 客户端 ----------
  const server = await rt.listen();
  const remote = createClient({ baseUrl: server.baseUrl });
  const remoteHealth = await remote.call('health', {});
  const remoteAgents = await remote.call('agent.list', {});
  const remoteTools = await remote.call('tool.list', { sessionID: session.id });
  const remoteMessages = await remote.call('session.messages', { id: session.id });
  await server.close();

  const sameParts = {
    health: JSON.stringify(embeddedHealth) === JSON.stringify(remoteHealth),
    agents: JSON.stringify(embeddedAgents) === JSON.stringify(remoteAgents),
    tools: JSON.stringify(embeddedTools) === JSON.stringify(remoteTools),
    messages: JSON.stringify(embeddedMessages) === JSON.stringify(remoteMessages),
  };
  const same = Object.values(sameParts).every(Boolean);

  return {
    embedded: {
      health: embeddedHealth.result,
      agentCount: embeddedAgents.result.length,
      nativeToolCount: embeddedTools.result.native.length,
      messageCount: embeddedMessages.result.length,
      globalFetchCallsDuringEmbedded: globalFetchCalls,
    },
    remote: {
      baseUrl: 'http://127.0.0.1:<ephemeral-port>',
      health: remoteHealth.result,
      agentCount: remoteAgents.result.length,
      nativeToolCount: remoteTools.result.native.length,
      messageCount: remoteMessages.result.length,
    },
    responsesIdentical: same,
    sameParts,
    lesson: 'embedded 与网络客户端走同一份 createHandler(router,hub)；区别只是 fetch 从哪来。TUI 用进程内调用，Web/远程用 HTTP+SSE',
  };
}