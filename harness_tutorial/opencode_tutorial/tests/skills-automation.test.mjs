import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import {
  parseSkillMd, createMiniOpenCode, ScriptedProvider, PolicyService, SharedKv, ScheduleService, GoalService, resetIdCounter,
} from '../mini_opencode/index.ts';

describe('Skills：发现、目录块、按需加载', () => {
  it('parseSkillMd 取 frontmatter 的 name/description，正文为 body', () => {
    const skill = parseSkillMd('---\nname: release\ndescription: 发布流程\n---\nSteps: tag', '/p/skills/release/SKILL.md');
    assert.deepEqual({ name: skill.name, description: skill.description, body: skill.body }, { name: 'release', description: '发布流程', body: 'Steps: tag' });
  });

  it('只发现 skills/.claude/.agents 目录下的 SKILL.md；availableBlock 不含正文；policy 隐藏并拒绝加载', async () => {
    resetIdCounter();
    const rt = await createMiniOpenCode({
      initialFiles: {
        '/project/skills/release/SKILL.md': '---\nname: release\ndescription: 发布流程 desc\n---\nBODY-SECRET',
        '/project/.claude/skills/changelog/SKILL.md': '---\nname: changelog\ndescription: 变更日志 desc\n---\nCHANGELOG-BODY',
        '/project/docs/release/SKILL.md': '---\nname: fake\ndescription: 不该被扫描\n---\nX',
      },
    });
    assert.deepEqual(rt.skills.available().map((skill) => skill.name).sort(), ['changelog', 'release']);
    const block = rt.skills.availableBlock();
    assert.ok(block.includes('- release: 发布流程 desc'));
    assert.equal(block.includes('BODY-SECRET'), false);

    rt.policy.deny({ skills: ['release'] });
    assert.equal(rt.skills.availableBlock(rt.policy).includes('release'), false);
    assert.ok(rt.skills.availableBlock(rt.policy).includes('changelog'));

    rt.registerProvider(new ScriptedProvider({
      id: 'p', models: ['scripted/x'],
      script: [{ toolCalls: [{ name: 'skill', input: { name: 'release' } }] }, { text: 'done' }],
    }));
    const session = rt.store.create({ model: 'scripted/x' });
    await rt.runner.send(session.id, 'load release');
    const provider = rt.runner.deps.getProvider('scripted/x');
    assert.equal(provider.requests[0].system.includes('release:'), false);
    const result = rt.store.get(session.id).messages.flatMap((message) => message.parts).find((part) => part.type === 'tool_result');
    assert.equal(result.isError, true);
    assert.ok(result.output.includes('技能被策略禁用'));
  });

  it('SkillService 本身不认识 policy：available(policy) 过滤，但 load 仍返回正文（拦截在工具层）', async () => {
    const { SkillService } = await import('../mini_opencode/index.ts');
    const service = new SkillService();
    service.register({ name: 'x', description: 'desc', body: 'BODY', path: '/p/skills/x/SKILL.md' });
    const policy = new PolicyService();
    policy.deny({ skills: ['x'] });
    assert.deepEqual(service.available(policy), []);
    assert.equal(service.available().length, 1);
    assert.deepEqual(service.load('x'), { ok: true, body: 'BODY' });
    assert.equal(service.load('missing').ok, false);
  });
});

describe('Goal 与 Schedule', () => {
  it('GoalService：continue → continue → done 三轮后 status=done', () => {
    const goals = new GoalService();
    goals.set('s1', 'finish checklist');
    const verdicts = ['continue', 'continue', 'done'];
    const trace = [0, 1, 2].map((i) => goals.onIdle('s1', () => verdicts[i]));
    const goal = goals.goals.get('s1');
    assert.deepEqual(trace, ['continue', 'continue', 'done']);
    assert.equal(goal.status, 'done');
    assert.equal(goal.rounds, 3);
    assert.equal(goal.noProgress, 2);
  });

  it('连续 continue 达到 maxNoProgress(3) 熔断为 paused；noteProgress 重置计数', () => {
    const goals = new GoalService();
    goals.set('s1', 'x');
    const waiting = [0, 1].map(() => goals.onIdle('s1', () => 'continue'));
    assert.deepEqual(waiting, ['continue', 'continue']);
    goals.noteProgress('s1');
    assert.equal(goals.goals.get('s1').noProgress, 0);
    const again = [0, 1, 2].map(() => goals.onIdle('s1', () => 'continue'));
    assert.deepEqual(again, ['continue', 'continue', 'paused']);
    assert.equal(goals.goals.get('s1').status, 'paused');
    assert.equal(goals.onIdle('s1', () => 'continue'), 'wait');
    assert.equal(goals.onIdle('no-goal', () => 'done'), 'wait');
  });

  it('blocked 与 paused 判决直接改状态', () => {
    const goals = new GoalService();
    goals.set('a', 'x');
    assert.equal(goals.onIdle('a', () => 'blocked'), 'blocked');
    assert.equal(goals.goals.get('a').status, 'blocked');
    goals.set('b', 'y');
    assert.equal(goals.onIdle('b', () => 'paused'), 'paused');
    assert.equal(goals.goals.get('b').status, 'paused');
  });

  it('ScheduleService：两个进程共用 KV 时 lease 保证同一时刻只有一个触发', () => {
    resetIdCounter();
    const kv = new SharedKv();
    const inbox = { items: [], add(item) { this.items.push(item); }, pending() { return []; } };
    const svcA = new ScheduleService({ owner: 'proc-A', kv, inbox: inbox });
    const svcB = new ScheduleService({ owner: 'proc-B', kv, inbox: inbox });
    svcA.create({ sessionID: 's1', everyMs: 60000, prompt: 'health check', startAt: 1000 });
    svcB.create({ sessionID: 's1', everyMs: 60000, prompt: 'health check', startAt: 1000 });

    assert.deepEqual(svcA.tick(1000), { fired: ['sch_001'], skipped: [] });
    assert.deepEqual(svcB.tick(1000), { fired: [], skipped: ['sch_001:proc-A'] });
    assert.equal(inbox.items.length, 1);
    assert.deepEqual({ delivery: inbox.items[0].delivery, source: inbox.items[0].source }, { delivery: 'queue', source: 'schedule:sch_001' });
    assert.equal(kv.get('schedule:sch_001:lease', 1000), 'proc-A');
    assert.equal(kv.get('schedule:sch_001:lease', 49000), undefined);

    // lease 过期后（proc-A 的下个周期在 61000），proc-B 可以接手
    assert.deepEqual(svcB.tick(50000), { fired: ['sch_001'], skipped: [] });
    assert.deepEqual(svcA.tick(50000), { fired: [], skipped: [] });
    assert.deepEqual(svcA.tick(62000), { fired: [], skipped: ['sch_001:proc-B'] });
    assert.equal(inbox.items.length, 2);
  });
});