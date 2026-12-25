import { createMiniDsh } from '../mini_dsh/runtime.ts';
import { ScriptedLLMProvider } from '../mini_dsh/llm.ts';

export const name = '05_注册表型服务';

export async function run() {
  const ctx = await createMiniDsh();
  const p1 = new ScriptedLLMProvider('provider-a', ['model-a'], [{ content: 'A' }]);
  const p2 = new ScriptedLLMProvider('provider-b', ['model-b'], [{ content: 'B' }]);
  const removeA = ctx.llm.register(p1);
  const removeB = ctx.llm.register(p2);
  ctx.llm.setDefault('provider-b', 'model-b');
  const result = {
    providers: ctx.llm.listProviders(),
    default: ctx.llm.getDefault(),
  };
  removeB();
  removeA();
  return result;
}
