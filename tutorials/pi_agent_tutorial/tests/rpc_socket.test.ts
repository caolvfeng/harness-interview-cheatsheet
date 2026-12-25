import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Agent } from '../src/mini_pi/agent.ts';
import { EchoLLM } from '../src/mini_pi/llm.ts';
import { SocketRpcClient } from '../src/rpc/client.ts';
import { createRpcServer } from '../src/rpc/rpc_server.ts';
import { defaultAddress, listenSocket } from '../src/rpc/transport.ts';
import { sleep } from './helpers.ts';

test('默认地址（Windows 命名管道 / 其他平台 Unix socket）：服务端与客户端完成一次完整对话', async () => {
  const agent = new Agent({ streamFn: new EchoLLM('sock').streamFn });
  const address = defaultAddress('pi-test');
  const server = await listenSocket(address, (transport) => {
    createRpcServer(agent, transport, { sessionName: 'socket-test' });
  });
  assert.equal(server.address.kind, address.kind);

  const client = await SocketRpcClient.connect(server.address);
  try {
    const state = await client.getState();
    assert.equal(state.sessionName, 'socket-test');
    assert.equal(state.messageCount, 1);

    const events = await client.promptAndWait('你好');
    assert.equal(events[0].type, 'agent_start');
    assert.equal(events.at(-1)?.type, 'agent_settled');
    assert.equal(await client.getLastAssistantText(), 'sock: 你好');
    assert.equal((await client.getState()).messageCount, 3);

    // 第二个客户端可以同时连上来，共用同一个 Agent
    const client2 = await SocketRpcClient.connect(server.address);
    try {
      await client2.promptAndWait('第二个客户端');
      assert.equal(await client2.getLastAssistantText(), 'sock: 第二个客户端');
      assert.equal((await client.getState()).messageCount, 5);
    } finally {
      client2.close();
    }
  } finally {
    client.close();
  }
  await server.close();
});

test('TCP 回环兜底：port=0 自动分配端口，服务端回填实际端口', async () => {
  const agent = new Agent({ streamFn: new EchoLLM('tcp').streamFn });
  const server = await listenSocket({ kind: 'tcp', host: '127.0.0.1', port: 0 }, (transport) => {
    createRpcServer(agent, transport, { sessionName: 'tcp-test' });
  });
  assert.equal(server.address.kind, 'tcp');
  assert.ok(server.address.kind === 'tcp' && server.address.port > 0, '应拿到系统分配的端口');

  const client = await SocketRpcClient.connect(server.address);
  try {
    const state = await client.getState();
    assert.equal(state.sessionName, 'tcp-test');
    await client.promptAndWait('走 TCP');
    assert.equal(await client.getLastAssistantText(), 'tcp: 走 TCP');
  } finally {
    client.close();
  }
  await server.close();
});

test('服务端关闭连接后，客户端挂起的请求会立刻失败而不是永久等待', async () => {
  const server = await listenSocket({ kind: 'tcp', host: '127.0.0.1', port: 0 }, (transport) => {
    // 不创建 RPC 服务端，收到一行就直接把连接关掉
    transport.onLine(() => transport.close());
  });
  const client = await SocketRpcClient.connect(server.address);
  try {
    await assert.rejects(() => client.getState(), /RPC 连接已关闭/);
  } finally {
    client.close();
  }
  await server.close();
});

test('连接一个不存在的端口：connect 阶段直接拒绝', async () => {
  // 先绑一个临时端口拿到空闲端口号，再立刻关掉，确保这个端口上没有监听者
  const probe = await listenSocket({ kind: 'tcp', host: '127.0.0.1', port: 0 }, () => {});
  const port = probe.address.kind === 'tcp' ? probe.address.port : 0;
  await probe.close();
  await sleep(10);
  await assert.rejects(() => SocketRpcClient.connect({ kind: 'tcp', host: '127.0.0.1', port }));
});