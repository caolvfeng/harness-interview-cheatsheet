import { Session } from '../mini_dsh/session.ts';

export const name = '08_Session事件投影';

export async function run() {
  const session = new Session('session_demo');
  session.append('system/message', { content: 'system' });
  session.append('user/message', { content: 'hello' });
  session.append('assistant/message', { content: 'thinking', toolCalls: [] });
  session.append('tool/result', {
    toolCallId: 'tool_call_1',
    toolName: 'echo',
    content: 'echo result',
  });
  return {
    eventTypes: session.events.map((event) => event.type),
    messages: session.deriveMessages(),
  };
}
