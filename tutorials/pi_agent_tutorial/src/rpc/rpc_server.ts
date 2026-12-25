/**
 * RPC 服务端（对照 pi-coding-agent/src/modes/rpc/rpc-mode.ts）。
 *
 * 协议：一行一条 JSON。命令从客户端来，响应与事件往客户端去。
 * 关键语义：
 *   1. prompt 是异步的：先回执 { disposition: 'started' }，事件随后流式推送；
 *   2. 所有 Agent 事件原样转发（agent_start / message_* / tool_execution_* / agent_end / agent_settled）；
 *   3. 单条命令出错只回 error 响应，不切断连接；
 *   4. 命令分发逻辑（handleAgentCommand）与传输方式解耦，Gateway 也复用它。
 */

import type { Agent } from '../mini_pi/agent.ts';
import type { AgentEvent } from '../mini_pi/events.ts';
import { serializeJsonLine } from './jsonl.ts';
import type { RpcCommand, RpcResponse, RpcSessionState } from './protocol.ts';
import type { Transport } from './transport.ts';

export interface RpcServerOptions {
  sessionName?: string;
}

export interface RpcServerHandle {
  close(): void;
}

/** 命令执行环境：把“对一个 Agent 执行命令并把结果写回”所需的东西收拢在一起。 */
export interface CommandEnv {
  agent: Agent;
  /** 写出一条响应或事件（stdin/stdout 服务端写回同一传输；网关写到发起方连接）。 */
  output: (obj: unknown) => void;
  getSessionName: () => string | undefined;
  setSessionName: (name: string) => void;
  /** 收到 shutdown 命令时的回调。 */
  onShutdown?: () => void;
}

export function buildSessionState(agent: Agent, sessionName: string | undefined): RpcSessionState {
  return {
    model: { id: agent.state.model.id, provider: agent.state.model.provider },
    isStreaming: agent.isStreaming,
    ...(sessionName !== undefined ? { sessionName } : {}),
    messageCount: agent.getMessages().length,
    pendingMessageCount: agent.steeringQueue.length + agent.followUpQueue.length,
  };
}

const ok = (id: string | undefined, command: string, data?: unknown): RpcResponse =>
  data === undefined
    ? { id, type: 'response', command, success: true }
    : { id, type: 'response', command, success: true, data };
const fail = (id: string | undefined, command: string, message: string): RpcResponse => ({
  id,
  type: 'response',
  command,
  success: false,
  error: message,
});

/** 分发一条命令；返回 undefined 表示“响应已由异步路径（prompt 回执）发出”。 */
export async function handleAgentCommand(command: RpcCommand, env: CommandEnv): Promise<RpcResponse | undefined> {
  const { agent, output } = env;
  const id = command.id;
  switch (command.type) {
    case 'prompt': {
      if (agent.isStreaming) return fail(id, 'prompt', '当前有任务正在执行，请先 abort 或改用 steer/follow_up');
      // 先回执，再真正启动：保证客户端在事件洪流之前先拿到响应
      output(ok(id, 'prompt', { disposition: 'started' }));
      queueMicrotask(() => {
        agent
          .prompt(command.message)
          .then((result) => {
            if (result.commandOutput !== undefined) output({ type: 'command_output', output: result.commandOutput });
          })
          .catch((error: unknown) => {
            output({ type: 'rpc_error', command: 'prompt', message: error instanceof Error ? error.message : String(error) });
          });
      });
      return undefined;
    }
    case 'steer': {
      agent.steer(command.message);
      return ok(id, 'steer', { disposition: 'queued' });
    }
    case 'follow_up': {
      agent.followUp(command.message);
      return ok(id, 'follow_up', { disposition: 'queued' });
    }
    case 'abort': {
      agent.abort();
      return ok(id, 'abort');
    }
    case 'clear_queue': {
      return ok(id, 'clear_queue', agent.clearQueue());
    }
    case 'get_state': {
      return ok(id, 'get_state', buildSessionState(agent, env.getSessionName()));
    }
    case 'get_messages': {
      return ok(id, 'get_messages', { messages: agent.getMessages() });
    }
    case 'get_commands': {
      return ok(id, 'get_commands', { commands: agent.extensions?.listCommands() ?? [] });
    }
    case 'get_last_assistant_text': {
      return ok(id, 'get_last_assistant_text', { text: agent.getLastAssistantText() });
    }
    case 'set_session_name': {
      env.setSessionName(command.name);
      return ok(id, 'set_session_name');
    }
    case 'shutdown': {
      // 先回执，再由调用方决定何时关闭（延迟到响应写出之后）
      if (env.onShutdown) setTimeout(env.onShutdown, 0);
      return ok(id, 'shutdown');
    }
    default: {
      const unknownType = (command as { type?: string }).type;
      return fail(id, String(unknownType), `未知命令: ${String(unknownType)}`);
    }
  }
}

/** 把一个 Agent 接到任意 Transport 上，得到一个完整的 RPC 服务端。 */
export function createRpcServer(agent: Agent, transport: Transport, options: RpcServerOptions = {}): RpcServerHandle {
  let sessionName = options.sessionName;
  const output = (obj: unknown): void => transport.send(serializeJsonLine(obj));
  let closed = false;

  // ① 先订阅：Agent 的每个内核事件都变成一行 JSON 事件
  const unsubscribe = agent.subscribe((event: AgentEvent) => {
    output(event);
  });

  const env: CommandEnv = {
    agent,
    output,
    getSessionName: () => sessionName,
    setSessionName: (name) => {
      sessionName = name;
    },
    onShutdown: () => close(),
  };

  transport.onLine((line) => {
    let parsed: unknown;
    try {
      parsed = JSON.parse(line);
    } catch {
      output({ type: 'rpc_error', message: `无法解析 JSON 行: ${line.slice(0, 80)}` });
      return;
    }
    if (typeof parsed !== 'object' || parsed === null || !('type' in parsed)) {
      output({ type: 'rpc_error', message: '命令必须是带 type 字段的 JSON 对象' });
      return;
    }
    const command = parsed as RpcCommand;
    void (async () => {
      try {
        const response = await handleAgentCommand(command, env);
        if (response) output(response);
      } catch (error) {
        output({
          type: 'rpc_error',
          command: command.type,
          message: error instanceof Error ? error.message : String(error),
        });
      }
    })();
  });

  function close(): void {
    if (closed) return;
    closed = true;
    unsubscribe();
    transport.close();
  }
  transport.onClose(close);

  return { close };
}