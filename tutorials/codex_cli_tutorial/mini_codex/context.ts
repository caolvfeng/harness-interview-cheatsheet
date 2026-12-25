// 上下文装配：把 base 指令 + 环境上下文 + AGENTS.md + skills + 用户指令组装成系统指令，
// 并把线程历史投影成模型输入；处理 context_compaction 摘要的注入位置。
// 对应真实 codex：
//   - codex-rs/core/src/context/base_instructions.rs:10（BaseInstructionsFragment，developer 角色）
//   - codex-rs/prompts/src/model_messages.rs:99（instructions_template：模型目录覆盖基础指令）
//   - codex-rs/core/src/context/developer_instructions.rs、user_instructions.rs（具名指令片段）

import { sha } from './util.ts';
import type { Thread, Turn, ModelInputItem } from './thread.ts';
import { modelInputFromItems } from './thread.ts';
import type { ContextBundle } from './loop.ts';
import type { EnvironmentContext } from './environment.ts';
import { formatEnvironmentContext } from './environment.ts';

// 教学改写自 prompts/src/model_messages.rs 的结构，非原文照抄：
// 真实 base instructions 由模型目录的 instructions_template 提供，工具规则、审批与沙箱
// 说明散落在 permissions_instructions 等片段里；这里按同等结构自拟一份要点清单。
export const BASE_INSTRUCTIONS: string = [
  'You are a coding agent working inside an isolated workspace.',
  'Use the registered tools to inspect files, run commands, and edit code. Do not claim actions you did not take.',
  'Prefer small, verifiable steps: run a test or read the relevant file before changing code.',
  'File edits must go through the apply_patch tool. Use the patch syntax: *** Begin Patch, *** Add File / Update File / Delete File, *** End Patch.',
  'Keep patch hunks minimal; only touch the files and lines the current task requires.',
  'Shell commands run under the sandbox described in the environment context. Paths outside the writable roots are read-only.',
  'A command or patch that needs elevation will request approval; explain what it does before asking.',
  'If a tool fails, read the error output, adjust the approach, and retry instead of repeating the same call.',
  'Track multi-step work with the plan tool; report the current step and any blocking issue clearly.',
  'Do not install new global tools or modify configuration outside the workspace without explicit approval.',
  'Cite file paths and command names when summarizing what was done.',
  'Keep the final answer concise: state the change, the verification result, and what remains open.',
].join('\n');

export interface ContextOptions {
  environment?: EnvironmentContext | (() => EnvironmentContext);
  agentsMd?: string;
  skills?: string;
  userInstructions?: string;
  extraSections?: Array<{ name: string; text: string }>;
}

export interface ContextSource {
  name: string;
  hash: string;
  chars: number;
}

// 实现 loop.ts 的 ContextBuilder 接口：build() 返回系统指令与历史投影。
export class ContextService {
  private options: ContextOptions;
  private baseline: Record<string, string> = {};

  constructor(options?: ContextOptions) {
    this.options = options ?? {};
  }

  // environment 可以是函数：环境在运行中可能变化（cwd 切换、沙箱调整），
  // 每次装配时现取，reconcile 再用哈希检测它有没有变。
  private resolveEnvironment(): EnvironmentContext | undefined {
    const raw = this.options.environment;
    if (typeof raw === 'function') return raw();
    return raw;
  }

  private sections(): Array<{ name: string; text: string }> {
    const sections: Array<{ name: string; text: string }> = [{ name: 'base', text: BASE_INSTRUCTIONS }];
    const env = this.resolveEnvironment();
    if (env) sections.push({ name: 'environment', text: formatEnvironmentContext(env) });
    if (this.options.agentsMd) sections.push({ name: 'agents_md', text: this.options.agentsMd });
    if (this.options.skills) sections.push({ name: 'skills', text: this.options.skills });
    if (this.options.userInstructions) sections.push({ name: 'user_instructions', text: this.options.userInstructions });
    for (const extra of this.options.extraSections ?? []) sections.push({ name: extra.name, text: extra.text });
    return sections;
  }

  // 每个指令源的内容指纹（FNV 哈希）与字符数，供变更检测与快照断言。
  sources(): ContextSource[] {
    return this.sections().map((section) => ({ name: section.name, hash: sha(section.text), chars: section.text.length }));
  }

  // 装配一轮请求的系统指令与历史输入。
  build(thread: Thread, _turn: Turn): ContextBundle {
    const sections = this.sections();
    const instructions = sections
      .map((section) =>
        section.name === 'base' ? section.text : `<source name="${section.name}">\n${section.text}\n</source>`,
      )
      .join('\n\n');
    for (const section of sections) this.baseline[section.name] = sha(section.text);
    return { instructions, input: this.buildInput(thread) };
  }

  // 增量检测：对比当前指令源哈希与上次 build 的基线，返回变化的源；
  // 若 AGENTS.md 变了，附一条追加给模型的更新提示。
  reconcile(_thread: Thread): { changed: string[]; appended?: string } {
    const changed: string[] = [];
    for (const section of this.sections()) {
      const hash = sha(section.text);
      if (this.baseline[section.name] !== undefined && this.baseline[section.name] !== hash) changed.push(section.name);
    }
    const appended = changed.includes('agents_md')
      ? 'Project instructions (AGENTS.md) changed since the last turn; follow the updated <source name="agents_md"> section.'
      : undefined;
    return { changed, appended };
  }

  // 历史投影：若存在 context_compaction，先放一条 developer 摘要消息，
  // 再接压缩点之后（最后一条被替换 item 之后）的尾部 item。
  private buildInput(thread: Thread): ModelInputItem[] {
    const items = thread.turns.flatMap((entry) => entry.items);
    const lastCompaction = [...items].reverse().find((item) => item.type === 'context_compaction');
    if (!lastCompaction) return modelInputFromItems(items);

    const replacedIds = lastCompaction.replacedItemIds ?? [];
    const afterId = replacedIds.length > 0 ? replacedIds[replacedIds.length - 1] : undefined;
    const projected = afterId
      ? modelInputFromItems(items, { afterItemId: afterId })
      : modelInputFromItems(items);
    return [
      { type: 'message', role: 'developer', text: `<compacted_summary>\n${lastCompaction.summary ?? ''}\n</compacted_summary>` },
      ...projected,
    ];
  }

  // 演示/测试用：运行中更新 AGENTS.md 文本，reconcile 下一轮即可检出。
  refreshAgentsMd(text: string): void {
    this.options.agentsMd = text;
  }
}

// 工厂函数：与 thread_manager 注入的 ContextBuilder 对接。
export function createContextBuilder(options?: ContextOptions): ContextService {
  return new ContextService(options);
}
