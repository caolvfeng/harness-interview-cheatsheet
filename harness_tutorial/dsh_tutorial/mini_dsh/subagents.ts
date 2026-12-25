/**
 * 子代理注册表。
 * 真实 DSH 支持 spawn、fork、dsh SDK、ACP、Codex、Claude Code 六类 Provider；
 * 教学版用同一接口模拟进程内 spawn/fork，并保留外部 Provider 扩展点。
 */
export interface SubagentRunOptions {
  inheritEvents?: number;
  metadata?: Record<string, unknown>;
}

export interface SubagentResult {
  provider: string;
  sessionId: string;
  output: string;
}

export type SubagentRunner = (
  task: string,
  provider: string,
  options: SubagentRunOptions,
) => Promise<SubagentResult>;

export interface SubagentProvider {
  name: string;
  run(task: string, options: SubagentRunOptions): Promise<SubagentResult>;
}

export class SubagentRegistry {
  private providers = new Map<string, SubagentProvider>();

  register(provider: SubagentProvider): () => void {
    if (this.providers.has(provider.name)) throw new Error(`子代理 Provider 已存在：${provider.name}`);
    this.providers.set(provider.name, provider);
    return () => this.providers.delete(provider.name);
  }

  list(): string[] {
    return [...this.providers.keys()];
  }

  async run(providerName: string, task: string, options: SubagentRunOptions = {}): Promise<SubagentResult> {
    const provider = this.providers.get(providerName);
    if (!provider) throw new Error(`子代理 Provider 不存在：${providerName}`);
    return provider.run(task, options);
  }
}

export class InProcessSubagentProvider implements SubagentProvider {
  readonly name: string;
  private readonly runner: SubagentRunner;

  constructor(
    name: string,
    runner: SubagentRunner,
  ) {
    this.name = name;
    this.runner = runner;
  }

  run(task: string, options: SubagentRunOptions): Promise<SubagentResult> {
    return this.runner(task, this.name, options);
  }
}
