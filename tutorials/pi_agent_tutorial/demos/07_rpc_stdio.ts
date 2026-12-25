/**
 * demo 07：官方形态的 stdio JSONL RPC —— 客户端 spawn 真实子进程，经 stdin/stdout 通信。
 *
 * 运行：npm run demo:07
 * 观察点：
 *   1. 子进程跑的是 src/cli/main.ts rpc（EchoLLM Agent + RPC Server），不依赖任何网络与密钥；
 *   2. 一次 prompt = 1 条带 id 的命令 + 1 条 response 回执 + 一串流式事件；
 *   3. 客户端以 agent_settled 作为“已空闲”信号；shutdown 后子进程以退出码 0 退出。
 */

import * as path from 'node:path';
import { pathToFileURL } from 'node:url';
import { StdioRpcClient } from '../src/rpc/client.ts';

function waitForExit(child: StdioRpcClient['child']): Promise<number | null> {
  if (child.exitCode !== null) return Promise.resolve(child.exitCode);
  return new Promise((resolve) => child.once('exit', (code) => resolve(code)));
}

export async function run(log: (line: string) => void): Promise<void> {
  const projectRoot = path.resolve(import.meta.dirname, '..');
  const client = StdioRpcClient.start({
    cliPath: path.join(projectRoot, 'src', 'cli', 'main.ts'),
    args: ['rpc'],
    cwd: projectRoot,
    nodeArgs: ['--experimental-strip-types', '--disable-warning=ExperimentalWarning'],
  });

  try {
    const state = await client.getState();
    log(`get_state → sessionName=${state.sessionName} model=${state.model.id} isStreaming=${state.isStreaming} messageCount=${state.messageCount}`);

    const events = await client.promptAndWait('你好，pi');
    const counts = new Map<string, number>();
    let text = '';
    for (const event of events) {
      counts.set(event.type, (counts.get(event.type) ?? 0) + 1);
      if (event.type === 'message_update' && event.kind === 'text') text += event.text;
    }
    log(`prompt("你好，pi") 共收到 ${events.length} 条事件:`);
    log(`  ${[...counts.entries()].map(([type, n]) => `${type}×${n}`).join(', ')}`);
    log(`  流式 text 拼接: "${text}"`);
    log(`  首事件=${events[0]?.type}，末事件=${events.at(-1)?.type}`);
    log(`get_last_assistant_text → "${await client.getLastAssistantText()}"`);
    log(`get_state → messageCount=${(await client.getState()).messageCount}，isStreaming=${(await client.getState()).isStreaming}`);
    log(`get_commands → [${(await client.getCommands()).map((c) => c.name).join(', ')}]`);

    await client.shutdown();
    log(`shutdown 后子进程退出码: ${await waitForExit(client.child)}`);
  } finally {
    client.close();
  }
}

if (process.argv[1] && import.meta.url.toLowerCase() === pathToFileURL(process.argv[1]).href.toLowerCase()) {
  await run((line) => console.log(line));
}