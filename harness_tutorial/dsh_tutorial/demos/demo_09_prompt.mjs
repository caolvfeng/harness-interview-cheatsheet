import { SystemPromptService } from '../mini_dsh/prompt.ts';

export const name = '09_系统提示词组装';

export async function run() {
  const service = new SystemPromptService();
  const removeA = service.register('low-priority', '工作目录：{{cwd}}', 20);
  const removeB = service.register('high-priority', '你是 {{role}}', 10);
  const rendered = service.render({ cwd: '/workspace', role: '工程 Agent' });
  const sections = service.list();
  removeA();
  removeB();
  return { sections, rendered };
}
