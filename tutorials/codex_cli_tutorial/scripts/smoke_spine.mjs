// 冒烟脚本：验证脊梁（protocol/thread/model/tools/loop/thread_manager）能被 Node 22 直接运行。
import { EventLog, ThreadStore, ProviderRegistry, ToolRegistry, ScriptedModel, ThreadManager, resetIdCounter, toolOk, toolError, VirtualFS } from '../mini_codex/index.ts';

resetIdCounter();
const events = new EventLog();
const store = new ThreadStore();
const models = new ProviderRegistry();
const tools = new ToolRegistry();

tools.register(
  { name: 'echo', description: 'echo text', kind: 'function', inputSchema: { type: 'object', properties: { text: { type: 'string' } } } },
  async (args) => (typeof args.text === 'string' ? toolOk(String(args.text)) : toolError('text is required')),
);

const model = new ScriptedModel({
  id: 'scripted',
  models: ['codex-mini'],
  script: [{ toolCalls: [{ name: 'echo', arguments: { text: 'hello' } }] }, { text: 'done' }],
});
models.register(model);

const manager = new ThreadManager({ store, events, models, tools });
const thread = manager.startThread({ cwd: '/workspace' });
const outcome = await manager.submit(thread.id, { type: 'user_input', items: [{ type: 'text', text: 'say hello' }] });
console.log(JSON.stringify({ outcome, types: events.log.map((event) => event.type), items: store.items(thread.id).map((item) => item.type) }, null, 2));
console.log('vfs', new VirtualFS({ 'a.txt': 'x' }).list('/').join(','));