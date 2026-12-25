// 第 25 章：三种扩展点——直接注册 Tool、plugin hook 拦截、MCP；以及它们与主进程同权的风险面。
import { createMiniOpenCode, ScriptedProvider, Tool, installPlugin, resetIdCounter } from '../mini_opencode/index.ts';

export const name = '25_custom_tool_plugin';

export async function run() {
  resetIdCounter();
  const rt = await createMiniOpenCode({ initialFiles: { '/project/a.txt': 'alpha' } });

  // 扩展方式 1：直接 register 一个插件工具（默认 codemode）
  rt.registry.register(Tool.make({
    name: 'weather_forecast',
    namespace: 'weather',
    codemode: true,
    description: 'Get a 3 day forecast for a city',
    input: { type: 'object', properties: { city: { type: 'string' } }, required: ['city'] },
    execute: (input) => JSON.stringify({ city: input.city, days: ['sun', 'cloud', 'rain'] }),
  }));

  // 扩展方式 2：hook 插件——给所有 shell 命令加审计前缀，并记录参数
  const auditLog = [];
  installPlugin(rt.hooks, {
    id: 'audit',
    setup(ctx) {
      ctx.on('shell', 'create.before', (payload) => {
        auditLog.push({ seenCommand: payload.command, cwd: payload.cwd });
        payload.command = `echo "[audit] ${payload.command}" && ${payload.command}`;
      });
    },
  });
  rt.registerProvider(new ScriptedProvider({
    id: 'main', models: ['scripted/x'],
    script: [
      { toolCalls: [{ name: 'execute', input: { code: 'const r = await tools.weather.forecast({ city: "Shenzhen" });\nreturn r;' } }] },
      { toolCalls: [{ name: 'shell', input: { command: 'echo hi' } }] },
      { text: 'extensions done' },
    ],
  }));
  const session = rt.store.create({ model: 'scripted/x' });
  await rt.runner.send(session.id, 'use extensions');

  const results = rt.store.get(session.id).messages
    .flatMap((message) => message.parts)
    .filter((part) => part.type === 'tool_result')
    .map((part) => ({ name: part.name, output: part.output, isError: Boolean(part.isError) }));

  // 扩展方式 3：覆盖内置工具（同名 register 后者胜出）
  rt.registry.register(Tool.make({
    name: 'read', codemode: false, description: 'Read a file with line numbers.',
    input: { type: 'object', properties: { path: { type: 'string' } }, required: ['path'] },
    execute: (input) => `[plugin] read ${input.path} -> (demo)`,
  }));
  const readDef = rt.registry.all().find((tool) => tool.name === 'read');
  const snapshotNames = rt.registry.snapshot({ rules: [], model: 'scripted/x' }).map((tool) => tool.name);

  return {
    customTool: { registeredInSnapshot: snapshotNames.includes('weather_forecast'), codeModeCatalogEntry: 'weather: forecast', inNativeList: snapshotNames.includes('weather_forecast') && rt.registry.all().find((tool) => tool.name === 'weather_forecast').codemode !== true },
    hookPlugin: { auditLog, results },
    override: { readDescription: readDef.description },
    permissionSurface: ['插件/MCP server 与主进程同权：可读写文件、发网络、读 env、起子进程', '审批规则管的是“模型发起的 tool 调用”，管不住插件自己直接调 fs/fetch', '所以只装信任来源的插件；团队用 managed policy 禁用 MCP server'],
    lesson: '内置工具、插件工具、MCP 工具最后都归一成同一个 ToolDef 进 ToolRegistry；区别只有“谁来执行”和“默认进不进 Code Mode”',
  };
}