import type { SkillDefinition } from './types.ts';

/**
 * Skill 注册表。
 * Skill 更像可加载的操作说明书：模型可以在需要时读取指令，而不是始终塞满上下文。
 */
export class SkillService {
  private skills = new Map<string, SkillDefinition>();

  register(skill: SkillDefinition): () => void {
    if (this.skills.has(skill.name)) throw new Error(`Skill 已存在：${skill.name}`);
    this.skills.set(skill.name, skill);
    return () => this.skills.delete(skill.name);
  }

  get(name: string): SkillDefinition | undefined {
    return this.skills.get(name);
  }

  list(): SkillDefinition[] {
    return [...this.skills.values()];
  }
}
