/**
 * 命令行入口（代替官方 pi-tui 的 TUI，聚焦 runtime 与 RPC 机制）。
 *
 * 用法：
 *   node --experimental-strip-types src/cli/main.ts rpc            # stdio JSONL RPC 服务端（官方形态）
 *   node --experimental-strip-types src/cli/main.ts rpc-socket     # 命名管道 / Unix socket / TCP 服务端
 *   node --experimental-strip-types src/cli/main.ts chat           # 极简交互式对话
 */

import * as readline from 'node:readline';
import { Agent, EchoLLM, createDefaultTools, createModel } from '../mini_pi/index.ts';
import { createRpcServer } from '../rpc/rpc_server.ts';
import { addressToString, defaultAddress, listenSocket, streamTransport } from '../rpc/transport.ts';

function buildAgent(): Agent {
  const llm = new EchoLLM();
  return new Agent({
    streamFn: llm.streamFn,
    model: createModel({ id: 'echo-1', name: 'Echo Model' }),
    tools: createDefaultTools(process.cwd()),
  });
}

async function runStdioRpc(): Promise<void> {
  const agent = buildAgent();
  const transport = streamTransport(process.stdin, process.stdout);
  createRpcServer(agent, transport, { sessionName: 'stdio' });
  // 服务端常驻：收到 shutdown 或 stdin 关闭（父进程退出）时 transport 触发 close
  await new Promise<void>((resolve) => {
    transport.onClose(() => resolve());
  });
  // 暂停 stdin，释放最后一个可能阻止进程退出的句柄
  process.stdin.pause();
}

async function runSocketRpc(): Promise<void> {
  const agent = buildAgent();
  const server = await listenSocket(defaultAddress('pi-cli'), (transport) => {
    createRpcServer(agent, transport, { sessionName: 'socket' });
  });
  // 第一行是机器可读的监听地址，其余日志不要写 stdout
  process.stdout.write(`LISTEN ${addressToString(server.address)}\n`);
  await new Promise<void>(() => {});
}

async function runChat(): Promise<void> {
  const llm = new EchoLLM('mini_pi');
  const agent = new Agent({ streamFn: llm.streamFn, model: createModel({ id: 'echo-1', name: 'Echo Model' }) });
  agent.subscribe((event) => {
    if (event.type === 'message_update' && event.kind === 'text') process.stdout.write(event.text);
    if (event.type === 'agent_settled') process.stdout.write('\n');
  });
  const rl = readline.createInterface({ input: process.stdin, output: process.stdout, prompt: 'you> ' });
  rl.prompt();
  for await (const line of rl) {
    const text = line.trim();
    if (text === 'exit' || text === 'quit') break;
    if (text.length > 0) await agent.prompt(text);
    rl.prompt();
  }
  rl.close();
}

async function main(): Promise<void> {
  const mode = process.argv[2] ?? 'help';
  switch (mode) {
    case 'rpc':
      await runStdioRpc();
      break;
    case 'rpc-socket':
      await runSocketRpc();
      break;
    case 'chat':
      await runChat();
      break;
    default:
      process.stdout.write('用法: main.ts <rpc | rpc-socket | chat>\n');
  }
}

void main();