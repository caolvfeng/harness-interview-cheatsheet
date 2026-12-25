import assert from 'node:assert/strict';
import * as path from 'node:path';
import { after, before, test } from 'node:test';
import { StdioRpcClient } from '../src/rpc/client.ts';
import type { RpcServerEvent } from '../src/rpc/protocol.ts';
import { projectRoot } from './helpers.ts';

let client: StdioRpcClient;

/** 从事件流里拼接流式文本，模拟客户端的渲染。 */
function joinedText(events: RpcServerEvent[]): string {
  return events
    .filter((e): e is Extract<RpcServerEvent, { type: 'message_update' }> => e.type === 'message_update' && e.kind === 'text')
    .map((e) => e.text)
    .join('');
}

function waitExit(child: StdioRpcClient['child'], timeoutMs = 5000): Promise<number | null> {
  return new Promise((resolve, reject) => {
    if (child.exitCode !== null) return resolve(child.exitCode);
    const timer = setTimeout(() => reject(new Error('等待子进程退出超时')), timeoutMs);
    child.once('exit', (code) => {
      clearTimeout(timer);
      resolve(code);
    });
  });
}

before(() => {
  client = StdioRpcClient.start({
    cliPath: path.join(projectRoot, 'src', 'cli', 'main.ts'),
    args: ['rpc'],
    cwd: projectRoot,
    nodeArgs: ['--experimental-strip-types', '--disable-warning=ExperimentalWarning'],
  });
});

after(() => {
  client.close();
});

test('stdio 子进程 RPC：get_state 返回初始会话状态', async () => {
  const state = await client.getState();
  assert.equal(state.isStreaming, false);
  assert.equal(state.sessionName, 'stdio');
  assert.equal(state.messageCount, 1); // 只有初始 system 消息
  assert.equal(state.pendingMessageCount, 0);
  assert.equal(state.model.id, 'echo-1');
});

test('prompt：先拿回执，再收到完整事件流（含流式文本与 agent_settled）', async () => {
  const events = await client.promptAndWait('你好');

  assert.equal(events[0].type, 'agent_start');
  assert.equal(events.at(-1)?.type, 'agent_settled');
  assert.equal(joinedText(events), '收到: 你好');
  const types = events.map((e) => e.type);
  assert.ok(types.includes('message_update'));
  assert.ok(types.includes('turn_end'));
  assert.ok(types.includes('agent_end'));

  const state = await client.getState();
  assert.equal(state.isStreaming, false);
  assert.equal(state.messageCount, 3); // system + user + assistant
  assert.equal(await client.getLastAssistantText(), '收到: 你好');
  const messages = await client.getMessages();
  assert.equal(messages.length, 3);
});

test('steer / follow_up 入队、get_state 反映排队数、clear_queue 取出并清空', async () => {
  await client.steer('插话一');
  await client.followUp('追问一');
  let state = await client.getState();
  assert.equal(state.pendingMessageCount, 2);

  const cleared = await client.clearQueue();
  assert.deepEqual(cleared, { steering: ['插话一'], followUp: ['追问一'] });
  state = await client.getState();
  assert.equal(state.pendingMessageCount, 0);

  await client.followUp('追问二');
  assert.equal((await client.clearQueue()).followUp.length, 1);
  assert.equal((await client.getState()).pendingMessageCount, 0);
});

test('set_session_name 生效；get_commands 在无扩展时返回空列表', async () => {
  await client.setSessionName('重命名会话');
  assert.equal((await client.getState()).sessionName, '重命名会话');
  assert.deepEqual(await client.getCommands(), []);
});

test('未知命令返回 success=false，客户端解包时抛错，但连接仍然可用', async () => {
  await assert.rejects(() => client.request({ type: 'no_such_command' }), /未知命令: no_such_command/);
  const state = await client.getState();
  assert.equal(state.sessionName, '重命名会话');
});

test('非 JSON 行不会让服务端崩溃（rpc_error 事件），后续命令照常工作', async () => {
  const errors: string[] = [];
  const off = client.onEvent((event) => {
    if (event.type === 'rpc_error') errors.push(event.message);
  });
  // 直接往传输层写一行坏数据（模拟协议被污染）
  (client as unknown as { transport: { send(line: string): void } }).transport.send('这不是 JSON\n');
  await new Promise((resolve) => setTimeout(resolve, 50));
  off();
  assert.equal(errors.length, 1);
  assert.match(errors[0], /无法解析 JSON 行/);
  assert.equal((await client.getState()).isStreaming, false);
});

test('shutdown：服务端回执后关闭传输，子进程以退出码 0 正常退出', async () => {
  await client.shutdown();
  const code = await waitExit(client.child);
  assert.equal(code, 0);
});