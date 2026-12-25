import { ApprovalService } from '../mini_dsh/approval.ts';
import { MemoryService } from '../mini_dsh/memory.ts';

export const name = '15_压缩与审批';

export async function run() {
  const memory = new MemoryService();
  memory.compactionThreshold = 20;
  const messages = [
    { role: 'user', content: '这是一段很长的历史上下文，用来触发压缩' },
    { role: 'assistant', content: '收到' },
    { role: 'user', content: '最新问题' },
  ];
  const shouldCompact = memory.shouldCompact(messages);
  const compacted = memory.compact(messages);

  const approval = new ApprovalService('ask');
  approval.enqueueAnswer(true);
  approval.enqueueAnswer(false);
  const tool = { name: 'write_file', inputSchema: {}, description: '' };
  const first = await approval.request(tool, { path: '/workspace/a' });
  const second = await approval.request(tool, { path: '/workspace/b' });
  return { shouldCompact, compacted, approval: { first, second, requests: approval.requests } };
}
