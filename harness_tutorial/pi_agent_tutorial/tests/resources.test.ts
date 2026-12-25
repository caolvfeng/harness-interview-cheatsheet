import assert from 'node:assert/strict';
import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import { test } from 'node:test';
import {
  ResourceLoader,
  parseSkillMarkdown,
  renderPromptTemplate,
} from '../src/mini_pi/resources.ts';
import { makeTempDir } from './helpers.ts';

async function writeText(file: string, content: string): Promise<void> {
  await fs.mkdir(path.dirname(file), { recursive: true });
  await fs.writeFile(file, content, 'utf8');
}

test('parseSkillMarkdown：优先 front matter，否则取一级标题后的首段', () => {
  const withFrontMatter = parseSkillMarkdown(
    'code-review',
    ['---', 'name: code-review', 'description: 按清单审查代码', '---', '# Code Review', '', '正文'].join('\n'),
  );
  assert.deepEqual(withFrontMatter, { name: 'code-review', description: '按清单审查代码' });

  const headingStyle = parseSkillMarkdown('doc-writer', '# Doc Writer\n\n面向用户文档的写作技能。\n\n第二段。\n');
  assert.deepEqual(headingStyle, { name: 'doc-writer', description: '面向用户文档的写作技能。' });

  // 名称缺省时回退为目录名；长描述截断到 120 字符
  const fallback = parseSkillMarkdown('dir-name', `# 标题\n\n${'长'.repeat(200)}\n`);
  assert.equal(fallback.name, 'dir-name');
  assert.equal(fallback.description.length, 120);
});

test('renderPromptTemplate：{{args}} / {{$ARGUMENTS}} / 命名变量 / 未知变量原样保留', () => {
  assert.equal(renderPromptTemplate('总结：{{args}}', '这段文本'), '总结：这段文本');
  assert.equal(renderPromptTemplate('翻译：{{$ARGUMENTS}}', 'hello'), '翻译：hello');
  assert.equal(renderPromptTemplate('你是{{role}}，请{{args}}', '输出JSON', { role: '评审' }), '你是评审，请输出JSON');
  assert.equal(renderPromptTemplate('保留 {{unknown}} 原样'), '保留 {{unknown}} 原样');
});

test('ResourceLoader：全局 + 项目两层发现，项目覆盖同名项，损坏技能进 diagnostics', async () => {
  const root = await makeTempDir();
  const agentDir = path.join(root, 'agent');
  const cwd = path.join(root, 'workspace');

  // 全局层
  await writeText(
    path.join(agentDir, 'skills/code-review/SKILL.md'),
    ['---', 'name: code-review', 'description: 按清单审查代码', '---', '# Code Review', '', '步骤...'].join('\n'),
  );
  await writeText(path.join(agentDir, 'prompts/summarize.md'), '# 总结\n\n请总结以下内容：{{args}}\n');
  await writeText(path.join(agentDir, 'extensions/audit.ts'), 'export default () => {};\n');
  await writeText(path.join(agentDir, 'SYSTEM.md'), '全局系统提示\n');
  await writeText(path.join(agentDir, 'APPEND_SYSTEM.md'), '\n追加全局约定\n');

  // 项目层
  await writeText(path.join(cwd, '.pi/skills/doc-writer/SKILL.md'), '# Doc Writer\n\n面向用户文档的写作技能。\n\n细节...\n');
  await writeText(path.join(cwd, '.pi/prompts/translate.md'), '# 翻译\n\n把下面内容翻译成英文：{{$ARGUMENTS}}\n');
  await writeText(path.join(cwd, '.pi/prompts/ignore.txt'), '不是 markdown，应被忽略');
  await writeText(path.join(cwd, '.pi/extensions/gate.mjs'), 'export default () => {};\n');
  await writeText(path.join(cwd, '.pi/extensions/notes.txt'), '不是扩展，应被忽略');
  await writeText(path.join(cwd, '.pi/SYSTEM.md'), '项目系统提示\n');
  // 损坏的技能目录：缺少 SKILL.md
  await fs.mkdir(path.join(cwd, '.pi/skills/broken'), { recursive: true });

  const loader = new ResourceLoader({ cwd, agentDir });
  const bundle = await loader.reload();

  assert.deepEqual(
    bundle.skills.map((s) => s.name),
    ['code-review', 'doc-writer'],
  );
  assert.equal(bundle.skills[0].description, '按清单审查代码');
  assert.equal(bundle.skills[1].description, '面向用户文档的写作技能。');
  assert.equal(bundle.skills[1].content.includes('细节...'), true);

  assert.deepEqual(
    bundle.prompts.map((p) => p.name),
    ['summarize', 'translate'],
  );
  assert.equal(bundle.prompts[0].description, '总结');
  assert.equal(bundle.prompts[0].content, '请总结以下内容：{{args}}');
  assert.equal(renderPromptTemplate(bundle.prompts[1].content, '你好'), '把下面内容翻译成英文：你好');

  assert.deepEqual(
    bundle.extensions.map((e) => path.basename(e)).sort(),
    ['audit.ts', 'gate.mjs'],
  );

  // 项目 SYSTEM.md 覆盖全局；APPEND_SYSTEM.md 只有全局层有
  assert.equal(bundle.systemPrompt, '项目系统提示');
  assert.equal(bundle.appendSystemPrompt, '追加全局约定');

  assert.equal(bundle.diagnostics.length, 1);
  assert.match(bundle.diagnostics[0].path.replaceAll('\\', '/'), /skills\/broken\/SKILL\.md$/);
  assert.equal(bundle.diagnostics[0].error, '技能目录缺少 SKILL.md');
});

test('ResourceLoader：目录不存在时返回空清单而不是抛错', async () => {
  const root = await makeTempDir();
  const loader = new ResourceLoader({ cwd: path.join(root, 'nope'), agentDir: path.join(root, 'also-nope') });
  const bundle = await loader.reload();
  assert.deepEqual(bundle.extensions, []);
  assert.deepEqual(bundle.skills, []);
  assert.deepEqual(bundle.prompts, []);
  assert.deepEqual(bundle.diagnostics, []);
  assert.equal(bundle.systemPrompt, '');
  assert.equal(bundle.appendSystemPrompt, '');
});