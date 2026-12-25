// 第 29 章：综合案例——读代码 → 定位 bug → 编辑 → 跑测试失败 → 再编辑 → 测试通过 → 事件回放。
import { createMiniOpenCode, ScriptedProvider, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '29_capstone_fix_bug';

export async function run() {
  resetIdCounter();
  let holder = null;
  const rt = await createMiniOpenCode({
    model: 'scripted/x',
    initialFiles: {
      '/project/src/math.js': 'export function add(a, b) {\n  return a - b;\n}\n\nexport function mul(a, b) {\n  return a * b;\n}\n',
      '/project/test.js': "import { add } from './src/math.js';\nif (add(2, 3) !== 5) { console.error('FAIL: add(2,3)=' + add(2, 3)); process.exit(1); }\nconsole.log('PASS');\n",
    },
    lspRules: [
      { test: (path, content) => path.endsWith('math.js') && content.includes('a - b'), message: 'TS2365: add() 里写成了减法', severity: 'error' },
    ],
    shellHandlers: {
      'npm test': () => {
        const source = holder.fs.read('/project/src/math.js');
        if (source.includes('return a + b;')) return { stdout: 'PASS\n', stderr: '', exitCode: 0 };
        return { stdout: '', stderr: 'FAIL: add(2,3)=-1\n', exitCode: 1 };
      },
    },
  });
  holder = rt;

  rt.registerProvider(new ScriptedProvider({
    id: 'main', models: ['scripted/x'],
    script: [
      // 第 1 轮：并发读文件 + 搜可疑行
      { toolCalls: [{ name: 'read', input: { path: 'src/math.js' } }, { name: 'grep', input: { pattern: 'return a - b' } }] },
      // 第 2 轮：先改一次 -> 跑测试
      { toolCalls: [{ name: 'edit', input: { path: 'src/math.js', oldString: 'return a - b;', newString: 'return a + b;' } }] },
      { toolCalls: [{ name: 'shell', input: { command: 'npm test' } }] },
      // 第 3 轮：顺手补 README 说明并收尾
      { toolCalls: [{ name: 'write', input: { path: 'src/index.js', content: "export * from './math.js';\n" } }] },
      { text: '已修复 add()：把减法改成加法，npm test 通过。' },
    ],
  }));

  const session = rt.store.create({ model: 'scripted/x' });
  const drain = await rt.runner.send(session.id, 'add(2, 3) 返回 -1，帮我修好并跑测试');

  const messages = rt.store.get(session.id).messages;
  const toolResults = messages.flatMap((message) => message.parts).filter((part) => part.type === 'tool_result')
    .map((part) => ({ name: part.name, isError: Boolean(part.isError), output: String(part.output).split('\n')[0].slice(0, 80) }));
  const events = rt.hub.log.map((event) => event.type);
  const replayed = rt.hub.since(0, session.id);

  return {
    drain: { finish: drain.finish, steps: drain.steps, toolCalls: drain.toolCalls, assistantText: drain.assistantText },
    toolResults,
    bugFixed: rt.fs.read('/project/src/math.js').includes('return a + b;'),
    lspDiagnosticsRemaining: rt.lsp.diagnose(rt.fs).length,
    entryFileWritten: rt.fs.exists('/project/src/index.js'),
    eventTypes: events.filter((type, index) => events.indexOf(type) === index),
    replay: {
      sessionEvents: replayed.length,
      seqsContiguous: replayed.every((event, index) => index === 0 || event.seq > replayed[index - 1].seq),
      lastType: replayed[replayed.length - 1]?.type,
    },
    tests: { passed: toolResults.filter((r) => r.name === 'shell' && !r.isError).length, failedReading: toolResults.find((r) => r.name === 'grep')?.output },
    lesson: 'Harness 的全部零件在同一条轨迹里咬合：工具快照/管线 → 权限 → 工作区 → LSP 诊断 → 事件流可回放',
  };
}