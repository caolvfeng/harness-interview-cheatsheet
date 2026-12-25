/**
 * SystemPrompt 收集各插件贡献的提示词片段。
 * 真实 DSH 中 persona、工作目录、Plan Mode、技能说明等都可以作为 section 插入。
 */
export class SystemPromptService {
  private sections = new Map<string, { content: string; priority: number }>();

  register(id: string, content: string, priority = 100): () => void {
    if (this.sections.has(id)) throw new Error(`系统提示词片段 ${id} 已存在`);
    this.sections.set(id, { content, priority });
    return () => this.sections.delete(id);
  }

  render(variables: Record<string, string> = {}): string {
    return [...this.sections.values()]
      .sort((a, b) => a.priority - b.priority)
      .map((section) => interpolate(section.content, variables))
      .join('\n\n');
  }

  list(): Array<{ id: string; priority: number }> {
    return [...this.sections.entries()].map(([id, value]) => ({ id, priority: value.priority }));
  }
}

function interpolate(template: string, variables: Record<string, string>): string {
  return template.replaceAll(/\{\{(\w+)\}\}/g, (match, key: string) => variables[key] ?? match);
}
