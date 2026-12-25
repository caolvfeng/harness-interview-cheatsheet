/**
 * 任务规划扩展（教学示例）：把“待办清单）做成可调用工具，并用 tool_call 拦截做计划闸门。
 *
 * 对应 Harness 的任务规划组成。PI 内核本身不内置 plan mode 或 todo 工具，
 * 这里演示一个插件如何补上：模型必须先调用 write_todos 登记待办并把当前项标为 in_progress，
 * 否则 write / edit / bash 这些有副作用的工具会被拦截。
 */

import type { ExtensionAPI } from '../../src/mini_pi/extensions.ts';

type TodoStatus = 'pending' | 'in_progress' | 'completed';

interface TodoItem {
  id: number;
  content: string;
  status: TodoStatus;
}

const SIDE_EFFECT_TOOLS = new Set(['write', 'edit', 'bash']);
const STATUSES: readonly TodoStatus[] = ['pending', 'in_progress', 'completed'];

function formatTodos(todos: readonly TodoItem[]): string {
  if (todos.length === 0) return '(暂无待办)';
  return todos.map((t) => `[${t.status === 'completed' ? 'x' : t.status === 'in_progress' ? '>' : ' '}] #${t.id} ${t.content}`).join('\n');
}

export default function planningExtension(pi: ExtensionAPI): void {
  const todos: TodoItem[] = [];

  pi.registerTool({
    name: 'write_todos',
    label: '更新待办清单',
    description:
      '写入或更新任务待办清单。每次传入完整列表，每项包含 content 与 status（pending、in_progress、completed）；同一时间最多一项处于 in_progress。执行写文件或命令前必须先在待办中有一项 in_progress。',
    parameters: {
      type: 'object',
      properties: {
        todos: {
          type: 'array',
          description: '完整待办列表',
          items: {
            type: 'object',
            properties: {
              content: { type: 'string' },
              status: { type: 'string', enum: [...STATUSES] },
            },
            required: ['content', 'status'],
          },
        },
      },
      required: ['todos'],
    },
    executionMode: 'sequential',
    async execute(_toolCallId, args: { todos: Array<{ content: string; status: TodoStatus }> }) {
      const list = Array.isArray(args.todos) ? args.todos : [];
      const inProgress = list.filter((t) => t.status === 'in_progress').length;
      if (inProgress > 1) {
        return { content: [{ type: 'text', text: '待办清单不合法：同一时间只允许一项 in_progress' }], isError: true };
      }
      todos.length = 0;
      let id = 1;
      for (const item of list) {
        if (!item || typeof item.content !== 'string' || !STATUSES.includes(item.status)) continue;
        todos.push({ id: id++, content: item.content, status: item.status });
      }
      pi.appendEntry('todos', todos.map((t) => ({ ...t })));
      return { content: [{ type: 'text', text: `已更新待办清单（${todos.length} 项）：\n${formatTodos(todos)}` }] };
    },
  });

  pi.registerCommand('todos', {
    description: '查看当前待办清单',
    handler: () => formatTodos(todos),
  });

  pi.on('tool_call', (event: { toolCall: { name: string } }) => {
    if (!SIDE_EFFECT_TOOLS.has(event.toolCall.name)) return undefined;
    const current = todos.find((t) => t.status === 'in_progress');
    if (current) return undefined;
    return {
      block: true,
      reason: '计划闸门：执行写文件或命令前，请先调用 write_todos 登记待办并把当前项标记为 in_progress',
    };
  });
}