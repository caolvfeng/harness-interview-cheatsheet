// 第 24 章：Skills——SKILL.md 发现、frontmatter 解析、目录预算、$ 提及识别与按需注入。
// 不依赖其他组的 context.ts：目录文本由本案例自己包成 ContextBuilder 注入模型指令。
import {
  resetIdCounter,
  EventLog,
  ThreadStore,
  ProviderRegistry,
  ToolRegistry,
  ScriptedModel,
  ThreadManager,
  modelInputFromItems,
} from '../mini_codex/index.ts';
import {
  parseSkillMd,
  discoverSkillsWithReport,
  skillsCatalog,
  mentionedSkills,
  projectSkillForPrompt,
} from '../mini_codex/skills.ts';

export const name = '24_skills';

const FILES = {
  '/workspace/.codex/skills/pdf-tools/SKILL.md': [
    '---',
    'name: "pdf-tools"',
    'description: 抽取、合并与拆分 PDF，处理文本层与页面范围',
    '---',
    '# PDF Tools',
    '按页面范围抽取文本，合并多份 PDF，拆分单页。',
  ].join('\n'),
  '/workspace/.codex/skills/convert-doc/SKILL.md': [
    '---',
    'name: convert-doc',
    'description: 在 Markdown、Word 与纯文本之间转换文档',
    '---',
    '# Convert Doc',
    '文档格式转换与表格保留。',
  ].join('\n'),
  '/home/user/.codex/skills/web-search/SKILL.md': [
    '---',
    'description: 检索公开网页并汇总来源（frontmatter 故意不写 name，用目录名兜底）',
    '---',
    '# Web Search',
    '按关键词检索公开网页，回传标题与摘要。',
  ].join('\n'),
  '/workspace/.codex/skills/broken/SKILL.md': '这一份没有 frontmatter 分隔线，应被记入 skipped。',
};

const ROOTS = ['/workspace/.codex/skills', '/home/user/.codex/skills'];

export async function run() {
  resetIdCounter();

  // 1) 发现：先 root 顺序、再名称字典序；坏文件进 skipped，不打断整体加载
  const discovered = discoverSkillsWithReport(FILES, ROOTS);

  // 2) parseSkillMd 三例：引号 name、目录名兜底、坏文件
  const parsedNamed = parseSkillMd(FILES['/workspace/.codex/skills/pdf-tools/SKILL.md'], '/workspace/.codex/skills/pdf-tools/SKILL.md');
  const parsedFallback = parseSkillMd(FILES['/home/user/.codex/skills/web-search/SKILL.md'], '/home/user/.codex/skills/web-search/SKILL.md');
  const parsedBad = parseSkillMd(FILES['/workspace/.codex/skills/broken/SKILL.md'], '/workspace/.codex/skills/broken/SKILL.md');

  // 3) 目录：默认预算全部放下；再给一个很紧的预算演示 omitted 截断
  const catalog = skillsCatalog(discovered.skills);
  const tightCatalog = skillsCatalog(discovered.skills, { budgetChars: 60 });

  // 4) 提及识别：$skill-name 与显式名称都能命中
  const mentioned = mentionedSkills('use $pdf-tools to extract the report, then pass it to convert-doc', discovered.skills);

  // 5) 按需注入片段
  const pdfSkill = discovered.skills.find((skill) => skill.name === 'pdf-tools');
  const projected = pdfSkill ? projectSkillForPrompt(pdfSkill) : '';

  // 6) 端到端：目录文本由本案例自包 ContextBuilder，ScriptedModel 的指令里应能看到 <available_skills>
  const events = new EventLog();
  const store = new ThreadStore();
  const models = new ProviderRegistry();
  const tools = new ToolRegistry();
  const model = new ScriptedModel({ id: 'provider-skills', models: ['codex-skills'], script: [{ text: 'catalog noted' }] });
  models.register(model);

  const context = {
    build(thread) {
      return { instructions: catalog.text, input: modelInputFromItems(thread.turns.flatMap((turn) => turn.items)) };
    },
  };
  const manager = new ThreadManager({ store, events, models, tools, context, maxIterations: 4 });
  const thread = manager.startThread({ model: 'codex-skills' });
  const outcome = await manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: 'what skills are available?' }] });
  const firstRequest = model.requests[0];

  return {
    discover: {
      skills: discovered.skills.map((skill) => ({ name: skill.name, description: skill.description, path: skill.path })),
      skipped: discovered.skipped,
    },
    parse: {
      named: parsedNamed.ok ? { name: parsedNamed.skill.name, description: parsedNamed.skill.description } : { error: parsedNamed.error },
      fallback: parsedFallback.ok ? { name: parsedFallback.skill.name, description: parsedFallback.skill.description } : { error: parsedFallback.error },
      bad: parsedBad.ok ? { name: parsedBad.skill.name } : { error: parsedBad.error },
    },
    catalog: {
      listed: catalog.listed,
      omitted: catalog.omitted,
      truncated: catalog.truncated,
      tight: { listed: tightCatalog.listed, omitted: tightCatalog.omitted, truncated: tightCatalog.truncated },
    },
    mentioned,
    projectedSnippet: projected,
    endToEnd: {
      status: outcome.status,
      finalText: outcome.finalText,
      instructionsContainCatalog: firstRequest.instructions.includes('<available_skills>'),
      instructionsContainPdf: firstRequest.instructions.includes('pdf-tools'),
      instructionsLength: firstRequest.instructions.length,
    },
    lesson: 'Skills 是「按需挂载的能力包」：多 root 发现、坏文件跳过、目录按预算取舍，$ 提及或显式名称触发命中；命中后才把 SKILL.md 正文包成 <skill> 片段注入指令，避免把全部技能塞进上下文',
  };
}
