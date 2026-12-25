// 第 12 章：工具注册表、ToolSpec 与 JSON Schema——模型能「看见」和「调用」的工具集合从哪来。
// 注册表是 name → (spec, handler) 的映射；每步请求前 snapshot() 生成当时的工具列表。
import {
  resetIdCounter,
  ToolRegistry,
  builtinSpecs,
  SHELL_SPEC,
  APPLY_PATCH_SPEC,
  parseArguments,
  toolOk,
  toolError,
} from '../mini_codex/index.ts';

export const name = '12_tool_registry';

export async function run() {
  resetIdCounter();
  const registry = new ToolRegistry();

  // 1) 注册 4 个内置工具（handler 用占位实现，真正的实现由 tool_router / shell / patch 提供）
  const placeholder = async () => toolOk('placeholder');
  for (const spec of builtinSpecs()) registry.register(spec, placeholder);

  // 2) 再注册一个「code mode 类」工具与一个普通自定义工具，观察快照过滤
  registry.register(
    { name: 'mcp__docs__search', description: 'search internal docs (mcp)', kind: 'mcp', inputSchema: { type: 'object', properties: { query: { type: 'string' } }, required: ['query'] } },
    async (args) => toolOk(`hit:${args.query}`),
  );
  registry.register(
    { name: 'clock', description: 'return the fixed demo clock', kind: 'function', inputSchema: { type: 'object', properties: {} } },
    async () => toolOk('2026-12-24T00:00:00.000Z'),
  );

  const allNames = registry.names();

  // 3) 每步快照：可按策略/模型过滤（这里演示「把 mcp 工具藏进 code mode」的过滤）
  const nativeSnapshot = registry.snapshot((spec) => spec.kind !== 'mcp');
  const fullSnapshot = registry.snapshot();

  // 4) 同名覆盖：后注册者胜出（插件/MCP 替换内置实现的机制）
  registry.register({ ...SHELL_SPEC, description: 'OVERRIDDEN shell spec' }, async () => toolOk('overridden'));
  const afterOverride = { sameCount: registry.names().length, description: registry.spec('shell').description };

  // 5) 注销：view_image 被移除，快照里不再出现
  const removed = registry.unregister('view_image');
  const removedAgain = registry.unregister('view_image');

  // 6) schema 检查：shell 的参数表是模型能否正确填参的依据
  const shellSchema = {
    properties: Object.keys(SHELL_SPEC.inputSchema.properties),
    required: SHELL_SPEC.inputSchema.required,
    additionalProperties: SHELL_SPEC.inputSchema.additionalProperties,
    patchRequired: APPLY_PATCH_SPEC.inputSchema.required,
  };

  // 7) 参数解析：模型给的 arguments 是字符串，解析失败要变成工具错误而不是异常
  const parsed = parseArguments('{"command":"ls"}');
  const badArgs = parseArguments('{"command":');
  const arrayArgs = parseArguments('[1,2,3]');
  const emptyArgs = parseArguments('');

  const missing = registry.handler('no_such_tool') === undefined;
  const probe = await registry.handler('mcp__docs__search')({ query: 'sandbox' }, {});

  return {
    registered: { count: allNames.length, names: allNames },
    snapshot: {
      full: fullSnapshot.map((spec) => spec.name),
      nativeOnly: nativeSnapshot.map((spec) => spec.name),
      hiddenByFilter: fullSnapshot.filter((spec) => !nativeSnapshot.some((item) => item.name === spec.name)).map((spec) => spec.name),
    },
    override: afterOverride,
    unregister: { first: removed, second: removedAgain, namesAfter: registry.names() },
    shellSchema,
    parseArguments: { parsed, bad: badArgs === undefined, array: arrayArgs === undefined, empty: JSON.stringify(emptyArgs) },
    missingHandlerIsUndefined: missing,
    probeOutput: probe.output,
    lesson: '注册表是唯一工具真相：快照决定这一步模型看得见什么，handler 决定调用时做什么；同名覆盖与注销让插件、MCP、动态工具都能走同一入口',
  };
}