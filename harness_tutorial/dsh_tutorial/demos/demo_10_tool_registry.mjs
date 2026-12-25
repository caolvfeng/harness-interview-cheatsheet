import { createMiniDsh } from '../mini_dsh/runtime.ts';

export const name = '10_工具注册表';

export async function run() {
  const ctx = await createMiniDsh();
  const customTool = {
    name: 'add',
    description: '两个整数相加',
    inputSchema: {
      type: 'object',
      properties: {
        a: { type: 'number' },
        b: { type: 'number' },
      },
      required: ['a', 'b'],
    },
    async execute(args) {
      if (typeof args.a !== 'number' || typeof args.b !== 'number') {
        return { content: '参数必须是数字', isError: true };
      }
      return { content: String(args.a + args.b) };
    },
  };
  const remove = ctx.tools.register(customTool);
  const schema = ctx.tools.schemas().find((item) => item.name === 'add');
  const ok = await ctx.tools.execute({ id: 'call_ok', name: 'add', arguments: { a: 1, b: 2 } });
  const bad = await ctx.tools.execute({ id: 'call_bad', name: 'add', arguments: { a: 1 } });
  remove();
  return { schema, ok, bad, stillRegistered: Boolean(ctx.tools.get('add')) };
}
