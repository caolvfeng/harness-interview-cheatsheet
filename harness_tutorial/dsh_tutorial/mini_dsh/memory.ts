import type { ChatMessage } from './types.ts';

/**
 * 记忆与压缩服务。
 * 真实 DSH 有更复杂的 token 预算、spill 和检索机制；这里用字符数演示核心思想。
 */
export class MemoryService {
  private kv = new Map<string, string>();
  compactionThreshold = 500;

  remember(key: string, value: string): void {
    this.kv.set(key, value);
  }

  recall(key: string): string | undefined {
    return this.kv.get(key);
  }

  entries(): Array<{ key: string; value: string }> {
    return [...this.kv.entries()].map(([key, value]) => ({ key, value }));
  }

  shouldCompact(messages: ChatMessage[]): boolean {
    return messages.reduce((sum, message) => sum + message.content.length, 0) > this.compactionThreshold;
  }

  compact(messages: ChatMessage[]): { summary: string; retained: ChatMessage[] } {
    // 连续压缩时，上一轮生成的“历史摘要”已经变成 messages 里的 system 消息。
    // 如果这里只拼 user 消息，旧摘要会被丢掉，信息随压缩次数逐轮衰减；
    // 因此把已有的“历史摘要：”消息一起作为输入，生成合并后的新摘要。
    const previousSummaries = messages
      .filter((message) => message.role === 'system' && message.content.startsWith('历史摘要：'))
      .map((message) => message.content.replace(/^历史摘要：/, ''));
    const userTopics = messages
      .filter((message) => message.role === 'user')
      .map((message) => message.content)
      .join('；');
    const combined = [...previousSummaries, userTopics ? `用户此前讨论过：${userTopics}` : '']
      .filter(Boolean)
      .join('；');
    const retained = messages.slice(-2);
    return {
      summary: `${combined || '无明确主题'}。旧细节已压缩。`,
      retained,
    };
  }
}
