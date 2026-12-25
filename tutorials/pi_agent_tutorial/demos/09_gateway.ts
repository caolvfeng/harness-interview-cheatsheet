/**
 * demo 09：网关模式 —— 一个本地 Socket 网关，多客户端、多会话路由。
 *
 * 运行：npm run demo:09
 * 观察点：
 *   1. 同一会话的多个客户端都会收到 Agent 事件广播（命令响应只回发起方）；
 *   2. attach 可以把客户端切到另一个会话，会话之间完全隔离（各自的 Agent 实例）；
 *   3. list_sessions 查看会话与在线客户端（网关层扩展命令）。
 */

import { pathToFileURL } from 'node:url';
import { Agent, EchoLLM } from '../src/mini_pi/index.ts';
import { SocketRpcClient } from '../src/rpc/client.ts';
import { Gateway } from '../src/rpc/gateway.ts';

export async function run(log: (line: string) => void): Promise<void> {
  const gateway = new Gateway({
    createAgent: (sessionId) => new Agent({ streamFn: new EchoLLM(`[${sessionId}]`).streamFn }),
  });
  await gateway.listen({ kind: 'tcp', host: '127.0.0.1', port: 0 });

  const clientA = await SocketRpcClient.connect(gateway.address!);
  const clientB = await SocketRpcClient.connect(gateway.address!);
  try {
    // ── 共享会话：两个客户端都在 default ──
    const eventsA = clientA.collectEvents();
    const eventsB = clientB.collectEvents();
    await clientA.prompt('共享会话消息');
    const [fromA, fromB] = await Promise.all([eventsA, eventsB]);
    log(`共享会话：A 收到 ${fromA.length} 条事件；B（非发起方）收到 ${fromB.length} 条事件`);
    log(`B 收到的事件含 agent_end=${fromB.some((e) => e.type === 'agent_end')}，含 agent_settled=${fromB.some((e) => e.type === 'agent_settled')}`);
    log(`B 读到的回答: "${await clientB.getLastAssistantText()}"`);

    // ── 会话隔离：B 切到新会话 other ──
    log('');
    const attached = await clientB.request<{ sessionId: string; messageCount: number }>({ type: 'attach', sessionId: 'other' });
    log(`B attach 到新会话: sessionId=${attached.sessionId}，初始 messageCount=${attached.messageCount}`);
    await clientB.promptAndWait('隔离会话消息');
    log(`B 在新会话的回答: "${await clientB.getLastAssistantText()}"，该会话 messageCount=${(await clientB.getState()).messageCount}`);
    log(`A 仍在 default 会话: 回答="${await clientA.getLastAssistantText()}"，messageCount=${(await clientA.getState()).messageCount}`);

    const listed = await clientA.request<{ sessions: string[]; clients: number }>({ type: 'list_sessions' });
    log(`list_sessions → 会话列表=[${listed.sessions.join(', ')}]，在线客户端=${listed.clients}`);
  } finally {
    clientA.close();
    clientB.close();
    await gateway.close();
  }
}

if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}