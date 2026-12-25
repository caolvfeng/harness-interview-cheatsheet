// 第 22 章：subagent——后台 job、子会话、权限收窄、深度上限、结果以用户消息回灌父会话。
import { createMiniOpenCode, ScriptedProvider, evaluate, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '22_subagent_task';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({
    initialFiles: {
      '/project/README.md': '# demo',
      '/project/.opencode/agents/reviewer.md': [
        '---',
        'description: Read-only code reviewer subagent',
        'mode: subagent',
        'model: scripted/reviewer',
        'permissions: [{"action":"edit","resource":"*","effect":"deny"},{"action":"write","resource":"*","effect":"deny"},{"action":"shell","resource":"*","effect":"deny"}]',
        '---',
        'You are a careful code reviewer.',
      ].join('\n'),
    },
  });

  const main = new ScriptedProvider({
    id: 'main-provider',
    models: ['scripted/main'],
    delayMs: 25,
    script: [
      { toolCalls: [{ name: 'subagent', input: { agent: 'reviewer', prompt: 'review README.md', description: 'README review' } }] },
      { text: 'waiting for the reviewer' },
      { text: 'got subagent result' },
    ],
  });
  const reviewerProvider = new ScriptedProvider({
    id: 'reviewer-provider',
    models: ['scripted/reviewer'],
    script: [
      { toolCalls: [{ name: 'read', input: { path: 'README.md' } }] },
      { text: 'review OK: no issues found' },
    ],
  });
  rt.registerProvider(main);
  rt.registerProvider(reviewerProvider);
  rt.subagentProviderID = 'reviewer-provider';

  const parent = rt.store.create({ title: 'parent', model: 'scripted/main' });
  const result = await rt.runner.send(parent.id, 'please review README');

  // 父消息里应当出现 <subagent ...> 结果回灌
  const parentMessages = rt.store.get(parent.id).messages.map((message) => ({
    role: message.role,
    text: message.parts.filter((part) => part.type === 'text').map((part) => part.text).join(' ').slice(0, 90),
  }));
  const injected = rt.store.get(parent.id).messages.find((message) => message.role === 'user' && message.parts.some((part) => String(part.text).startsWith('<subagent')));

  // 找子会话
  const child = [...rt.store.sessions.values()].find((session) => session.parentID === parent.id);
  const childRules = child.permissionRules;

  // 深度与角色校验
  let depthError = null;
  try { await rt.startSubagent({ parentSessionID: child.id, agent: 'general', prompt: 'nested' }); } catch (error) { depthError = error.code; }
  let primaryError = null;
  try { await rt.startSubagent({ parentSessionID: parent.id, agent: 'build', prompt: 'x' }); } catch (error) { primaryError = error.code; }

  const events = rt.hub.log.filter((event) => event.type.startsWith('session.subagent')).map((event) => event.type);

  return {
    parentDrainResult: { finish: result.finish, steps: result.steps, assistantText: result.assistantText },
    parentMessages,
    injectedUserMessage: injected ? String(injected.parts[0].text) : null,
    child: {
      agent: child.agent,
      model: child.model,
      parentID: child.parentID,
      title: child.title,
      systemStartsWith: reviewerProvider.requests[0].system.split('\n')[0].slice(0, 60),
      firstUserTextStartsWith: reviewerProvider.requests[0].messages[0].text.slice(0, 48),
    },
    childPermissionNarrowed: {
      shell: evaluate(childRules, 'shell', 'rm -rf /'),
      edit: evaluate(childRules, 'edit', '/project/README.md'),
      read: evaluate(childRules, 'read', '/project/README.md'),
    },
    guards: { nestedSubagentError: depthError, primaryAsSubagentError: primaryError },
    events,
    lesson: 'subagent 默认后台跑：子会话独立消息流与权限（父决策为天花板、子规则受限收窄），结果以 <subagent> 用户消息 steer 回父会话；深度默认 1',
  };
}