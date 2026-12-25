import { createMiniDsh } from '../mini_dsh/runtime.ts';
import { ScriptedLLMProvider } from '../mini_dsh/llm.ts';

export const name = '12_多模型Provider';

export async function run() {
  const ctx = await createMiniDsh();
  const providerA = new ScriptedLLMProvider('vendor-a', ['model-a'], [{ content: 'A answer' }]);
  const providerB = new ScriptedLLMProvider('vendor-b', ['model-b'], [{ content: 'B answer' }]);
  const removeA = ctx.llm.register(providerA);
  const removeB = ctx.llm.register(providerB);
  const answerA = await ctx.llm.complete([], [], { provider: 'vendor-a', model: 'model-a' });
  const answerB = await ctx.llm.complete([], [], { provider: 'vendor-b', model: 'model-b' });
  removeA();
  removeB();
  return { answerA, answerB };
}
