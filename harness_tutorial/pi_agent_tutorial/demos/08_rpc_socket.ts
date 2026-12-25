/**
 * demo 08：工程增强 —— 同一套协议跑在独立 Socket 上（Windows 命名管道 / Unix socket / TCP 兜底）。
 *
 * 运行：npm run demo:08
 * 观察点：
 *   1. 服务端与客户端进程内各跑一个 Agent 与 ProtocolClient，只把 Transport 从 stdio 换成 socket；
 *   2. 协议层（RPC 命令 / 事件 / 分帧）零改动；
 *   3. 两个客户端连同一个服务端，共享同一个 Agent 会话。
 */

import { pathToFileURL } from 'node:url';
import { Agent, EchoLLM } from '../src/mini_pi/index.ts';
import { SocketRpcClient } from '../src/rpc/client.ts';
import { createRpcServer } from '../src/rpc/rpc_server.ts';
import { defaultAddress, listenSocket } from '../src/rpc/transport.ts';

export async function run(log: (line: string) => void): Promise<void> {
  const agent = new Agent({ streamFn: new EchoLLM('sock').streamFn });
  const server = await listenSocket(defaultAddress('pi-demo'), (transport) => {
    createRpcServer(agent, transport, { sessionName: 'socket-demo' });
  });
  const kindLabel =
    server.address.kind === 'pipe' ? 'Windows 命名管道' : server.address.kind === 'unix' ? 'Unix domain socket' : 'TCP';
  log(`默认地址类型: ${server.address.kind}（${kindLabel}）`);

  const clientA = await SocketRpcClient.connect(server.address);
  const clientB = await SocketRpcClient.connect(server.address);
  try {
    const events = await clientA.promptAndWait('来自 Socket 客户端的问候');
    log(`客户端 A：收到 ${events.length} 条事件，首=${events[0]?.type}，末=${events.at(-1)?.type}`);
    log(`客户端 B（同一会话）读到的最后回答: "${await clientB.getLastAssistantText()}"`);
    log(`共享会话 messageCount: ${(await clientB.getState()).messageCount}`);
  } finally {
    clientA.close();
    clientB.close();
    await server.close();
  }

  log('');
  log('== TCP 回环兜底（port=0 自动分配端口） ==');
  const tcpServer = await listenSocket({ kind: 'tcp', host: '127.0.0.1', port: 0 }, (transport) => {
    createRpcServer(new Agent({ streamFn: new EchoLLM('tcp').streamFn }), transport, { sessionName: 'tcp-demo' });
  });
  log(`TCP 地址类型=${tcpServer.address.kind}，端口已由系统分配: ${tcpServer.address.kind === 'tcp' && tcpServer.address.port > 0}`);
  const tcpClient = await SocketRpcClient.connect(tcpServer.address);
  try {
    await tcpClient.promptAndWait('走 TCP 回环');
    log(`TCP 客户端最后回答: "${await tcpClient.getLastAssistantText()}"`);
  } finally {
    tcpClient.close();
    await tcpServer.close();
  }
}

if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}