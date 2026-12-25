import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Agent } from '../src/mini_pi/agent.ts';
import { EchoLLM } from '../src/mini_pi/llm.ts';
import { SocketRpcClient } from '../src/rpc/client.ts';
import { Gateway } from '../src/rpc/gateway.ts';
import type { RpcServerEvent } from '../src/rpc/protocol.ts';
import { sleep } from './helpers.ts';

test('网关：多客户端共享会话收到同一份事件广播，命令响应只回发起方', async () => {
  const gateway = new Gateway({
    createAgent: (sessionId) => new Agent({ streamFn: new EchoLLM(`[${sessionId}]`).streamFn }),
  });
  const server = await gateway.listen({ kind: 'tcp', host: '127.0.0.1', port: 0 });
  const a = await SocketRpcClient.connect(server.address);
  const b = await SocketRpcClient.connect(server.address);
  try {
    // 两个客户端都先挂上来（默认都加入 default 会话）
    const eventsA = a.collectEvents();
    const eventsB = b.collectEvents();
    await a.prompt('共享会话');

    const [fromA, fromB] = await Promise.all([eventsA, eventsB]);
    assert.equal(fromA.at(-1)?.type, 'agent_settled');
    assert.equal(fromB.at(-1)?.type, 'agent_settled');
    assert.ok(fromB.some((e) => e.type === 'agent_end'), '非发起方也应收到事件广播');

    // 任何一方都能读到同一个会话的状态与消息
    assert.equal(await b.getLastAssistantText(), '[default]: 共享会话');
    assert.equal((await b.getState()).messageCount, 3);
    assert.equal((await a.getMessages()).length, 3);

    const listed = await a.request<{ sessions: string[]; clients: number }>({ type: 'list_sessions' });
    assert.deepEqual(listed.sessions, ['default']);
    assert.equal(listed.clients, 2);
  } finally {
    a.close();
    b.close();
    await gateway.close();
  }
});

test('网关：attach 切到新会话后完全隔离——彼此收不到事件，消息互不串', async () => {
  const gateway = new Gateway({
    createAgent: (sessionId) => new Agent({ streamFn: new EchoLLM(`[${sessionId}]`).streamFn }),
  });
  const server = await gateway.listen({ kind: 'tcp', host: '127.0.0.1', port: 0 });
  const a = await SocketRpcClient.connect(server.address);
  const b = await SocketRpcClient.connect(server.address);
  try {
    // a 先在 default 会话里说一句
    await a.promptAndWait('default 会话的问题');
    assert.equal(await a.getLastAssistantText(), '[default]: default 会话的问题');

    // b 切到 other 会话（会话不存在时由 createAgent 动态创建）
    const attached = await b.request<{ sessionId: string; messageCount: number }>({ type: 'attach', sessionId: 'other' });
    assert.equal(attached.sessionId, 'other');
    assert.equal(attached.messageCount, 1, '新会话只有初始 system 消息');

    // b 在 other 会话发消息：a 不应该收到任何事件，a 的会话状态也不变
    const seenByA: RpcServerEvent[] = [];
    const off = a.onEvent((event) => seenByA.push(event));
    const eventsB = await b.promptAndWait('other 会话的问题');
    off();
    await sleep(50);

    assert.equal(eventsB.at(-1)?.type, 'agent_settled');
    assert.equal(seenByA.length, 0, 'a 不应收到 other 会话的事件');
    assert.equal(await b.getLastAssistantText(), '[other]: other 会话的问题');
    assert.equal((await b.getState()).messageCount, 3);
    assert.equal((await a.getState()).messageCount, 3);
    assert.equal(await a.getLastAssistantText(), '[default]: default 会话的问题');

    const listed = await b.request<{ sessions: string[]; clients: number }>({ type: 'list_sessions' });
    assert.deepEqual(listed.sessions, ['default', 'other']);
    assert.equal(listed.clients, 2);

    // 第三个客户端加入 default 会话：能看到 a 之前的对话（同一个 Agent 实例）
    const c = await SocketRpcClient.connect(server.address);
    try {
      const stateC = await c.getState();
      assert.equal(stateC.messageCount, 3);
      assert.equal(await c.getLastAssistantText(), '[default]: default 会话的问题');
    } finally {
      c.close();
    }
  } finally {
    a.close();
    b.close();
    await gateway.close();
  }
});

test('网关：同一会话创建一次 Agent，createAgent 对同一 id 不会重复调用', async () => {
  const created: string[] = [];
  const gateway = new Gateway({
    defaultSessionId: 'lobby',
    createAgent: (sessionId) => {
      created.push(sessionId);
      return new Agent({ streamFn: new EchoLLM(sessionId).streamFn });
    },
  });
  const server = await gateway.listen({ kind: 'tcp', host: '127.0.0.1', port: 0 });
  const c1 = await SocketRpcClient.connect(server.address);
  const c2 = await SocketRpcClient.connect(server.address);
  try {
    await c1.promptAndWait('一');
    await c2.promptAndWait('二');
    await c1.request({ type: 'attach', sessionId: 'lobby' });
    await c2.request({ type: 'attach', sessionId: 'lobby' });

    assert.deepEqual(created, ['lobby']);
    assert.equal(await c2.getLastAssistantText(), 'lobby: 二');
    assert.equal(gateway.sessions.size, 1);
  } finally {
    c1.close();
    c2.close();
    await gateway.close();
  }
});