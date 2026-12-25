// 第 8 章：AGENTS.md 与项目指令发现——home → repo-root → 子目录逐层查找与预算截断
import { resetIdCounter } from '../mini_codex/index.ts';
import { discoverAgentsMd, mergeAgentsMd } from '../mini_codex/agents_md.ts';

export const name = '08_agents_md';

export async function run() {
  resetIdCounter();

  const files = {
    '/home/user/.codex/AGENTS.md': '全局规则：提交前先跑 lint。',
    '/workspace/AGENTS.md': '仓库规则：README 必须随功能更新。',
    '/workspace/pkg/AGENTS.md': '包规则：公开 API 要写注释。',
    '/workspace/pkg/sub/AGENTS.md': '子目录规则：只导出稳定接口。',
  };

  const found = discoverAgentsMd(files, '/workspace/pkg/sub', { home: '/home/user' });
  const merged = mergeAgentsMd(found);

  // 截断演示：单文件超过 maxBytes 时截断内容并打 truncated 标记。
  const hugeContent = 'Z'.repeat(1000);
  const truncated = discoverAgentsMd({ '/workspace/AGENTS.md': hugeContent }, '/workspace', { maxBytes: 120 });

  return {
    lesson:
      'AGENTS.md 按「用户主目录 → 仓库根 → 沿途子目录」由外到内发现；外层规则是基线，内层规则覆盖/补充；单文件受项目指令预算截断。',
    discovery: found.map((file) => ({
      path: file.path,
      scope: file.scope,
      bytes: file.bytes,
      truncated: file.truncated,
      preview: file.content,
    })),
    mergedText: merged.slice(0, 300),
    truncation: {
      path: truncated[0].path,
      bytes: truncated[0].bytes,
      truncated: truncated[0].truncated,
      keptBytes: truncated[0].content.length,
    },
  };
}
