// 系统上下文：指令源 + 哈希增量 + per-model 提示词插件。
// 对应真实仓库 session/model-request.ts、core/src/system-context/、plugin/optimize.ts。
import type { HookBus } from './plugin.ts';
import { sha } from './util.ts';

export interface SourceValue {
  name: string;
  value: string;
  hash: string;
}

export const DEFAULT_BASE_PROMPT = 'You are OpenCode, a coding agent running in a terminal. Be concise and work in small verifiable steps.';
export const GPT_PROMPT = 'You are OpenCode driving a GPT model. Prefer the patch tool for file changes and keep tool calls minimal.';
export const ANTHROPIC_EXTRA = 'When editing, explain the intent before the tool call.';

export class ContextService {
  sources = new Map<string, SourceValue>();

  set(name: string, value: string): boolean {
    const hash = sha(value);
    const previous = this.sources.get(name);
    this.sources.set(name, { name, value, hash });
    return !previous || previous.hash !== hash;
  }

  remove(name: string): void {
    this.sources.delete(name);
  }

  list(): SourceValue[] {
    return [...this.sources.values()];
  }

  // 从当前目录一路向上收集 AGENTS.md，越靠近项目的越排在后面（后写覆盖感更强）。
  collectAgentsMd(files: Map<string, string>, directory: string): void {
    const segments = directory.split('/').filter(Boolean);
    for (let i = 0; i <= segments.length; i += 1) {
      const dir = `/${segments.slice(0, i).join('/')}`.replace(/\/$/, '') || '/';
      const path = dir === '/' ? '/AGENTS.md' : `${dir}/AGENTS.md`;
      const content = files.get(path);
      if (content !== undefined) this.set(`AGENTS.md:${path}`, content.trim());
    }
  }

  renderBaseline(): string {
    return this.list()
      .map((source) => `<source name="${source.name}">\n${source.value}\n</source>`)
      .join('\n');
  }

  // 对照真实实现：每个指令源按哈希存值，变了才在下一次请求里补一条系统消息。
  reconcile(sessionMeta: Record<string, any>): { changed: string[]; baseline: string } {
    const previous: Record<string, string> = sessionMeta.instructionHashes ?? {};
    const changed: string[] = [];
    const current: Record<string, string> = {};
    for (const source of this.list()) {
      current[source.name] = source.hash;
      if (previous[source.name] !== source.hash) changed.push(source.name);
    }
    sessionMeta.instructionHashes = current;
    return { changed, baseline: this.renderBaseline() };
  }
}

// 真实仓库里这段逻辑是一个插件（plugin/optimize.ts），通过 session.context hook 改 system parts。
export function registerPerModelPromptPlugin(hooks: HookBus): void {
  hooks.on('session', 'context', 'builtin:optimize', (payload: any) => {
    if (payload.agent?.system) return;
    const model = String(payload.model ?? '').toLowerCase();
    if (model.includes('gpt') && !model.includes('oss') && !model.includes('gpt-4')) {
      payload.systemParts[0].text = GPT_PROMPT;
    } else if (model.includes('claude')) {
      payload.systemParts.push({ kind: 'model-extra', text: ANTHROPIC_EXTRA });
    }
  });
}

export function pickModelPrompt(modelID: string): { template: string; extra: string[] } {
  const model = modelID.toLowerCase();
  if (model.includes('gpt') && !model.includes('oss') && !model.includes('gpt-4')) return { template: 'gpt.txt', extra: [] };
  if (model.includes('claude')) return { template: 'default', extra: ['anthropic.txt'] };
  if (model.includes('kimi')) return { template: 'kimi.txt', extra: [] };
  return { template: 'default', extra: [] };
}