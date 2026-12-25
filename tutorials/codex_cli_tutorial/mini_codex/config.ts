// 配置分层：默认值 → 用户 config.toml → 项目 .codex → 托管/requirements → 会话覆盖。
// 对应真实 codex：
//   - codex-rs/core/src/config/mod.rs:734（model）、:1044（mcp_servers）、:1026（cwd）
//   - codex-rs/config/src/config_layer_source.rs:9（ConfigLayerSource：默认/系统/企业/用户/项目/会话）
//   - codex-rs/config/src/mcp_types.rs:232（McpServerConfig：command/args/enabled）
//   - codex-rs/config/src/hook_config.rs:13（HooksFile：事件 → handler 配置）
//   - docs/config.md:11（allow_managed_hooks_only 只在 requirements.toml 生效）
//
// 教学取舍：真实 codex 用 toml crate 解析、按 Constrained<T> 校验、把 hook 配置组织成
// 「事件 → matcher 组 → handler」的嵌套结构；这里只实现 TOML 子集与四层合并，hook 用
// 扁平的数组表 [[hooks]]（{event, command, enabled?}）表达，便于读 provenance。

import type { HookName } from './hook_types.ts';
import type { AskForApproval, SandboxMode } from './approval_types.ts';

// ---- 配置类型（字段契约见任务说明，名字不可改）----

export interface McpServerConfig {
  command: string;
  args?: string[];
  enabled?: boolean;
}

export interface HookConfig {
  event: HookName;
  command: string;
  enabled?: boolean;
}

export interface CodexConfig {
  model: string;
  approvalPolicy: AskForApproval;
  sandbox: SandboxMode;
  cwd: string;
  modelProvider: string;
  hooks: HookConfig[];
  mcpServers: Record<string, McpServerConfig>;
  writableRoots: string[];
  features: Record<string, boolean>;
  allowManagedHooksOnly: boolean;
}

// 真实 codex 的默认配置散落在 core/src/config/mod.rs 与 config crate；这里给一份教学基线。
export const DEFAULT_CONFIG: CodexConfig = {
  model: 'codex-mini',
  approvalPolicy: 'on-request',
  sandbox: 'workspace-write',
  cwd: '/workspace',
  modelProvider: 'builtin',
  hooks: [],
  mcpServers: {},
  writableRoots: [],
  features: {},
  allowManagedHooksOnly: false,
};

// CodexConfig 已知顶层键：出现在配置里但不在此集合中的键进 warnings（真实 codex 是 deny_unknown_fields）。
const KNOWN_KEYS: ReadonlySet<string> = new Set([
  'model',
  'approvalPolicy',
  'sandbox',
  'cwd',
  'modelProvider',
  'hooks',
  'mcpServers',
  'writableRoots',
  'features',
  'allowManagedHooksOnly',
]);

// ---- TOML 子集解析 ----
// 支持：注释（#）、[section]、[section.sub]、[[hooks]] 数组表、字符串、整数、布尔、
// 字符串/整数数组、行尾注释。不支持内联表、多行字符串、日期；遇到不支持语法抛带行号错误。

// 去掉行尾注释：# 只有在字符串引号外才算注释起点。
function stripComment(line: string): string {
  let inString = false;
  for (let index = 0; index < line.length; index += 1) {
    const char = line[index];
    if (char === '"') inString = !inString;
    if (char === '#' && !inString) return line.slice(0, index);
  }
  return line;
}

function unescapeString(raw: string): string {
  let out = '';
  for (let index = 1; index < raw.length - 1; index += 1) {
    const char = raw[index];
    if (char === '\\' && index + 1 < raw.length - 1) {
      const next = raw[index + 1];
      if (next === 'n') out += '\n';
      else if (next === 't') out += '\t';
      else if (next === '"') out += '"';
      else if (next === '\\') out += '\\';
      else out += next;
      index += 1;
    } else {
      out += char;
    }
  }
  return out;
}

function parseArray(valueRaw: string, lineNo: number): unknown[] {
  const inner = valueRaw.slice(1, valueRaw.length - 1).trim();
  if (!inner) return [];
  const parts: string[] = [];
  let depth = 0;
  let inString = false;
  let current = '';
  for (const char of inner) {
    if (char === '"') inString = !inString;
    if (!inString && (char === '[' || char === '{')) depth += 1;
    if (!inString && (char === ']' || char === '}')) depth -= 1;
    if (char === ',' && depth === 0 && !inString) {
      parts.push(current.trim());
      current = '';
    } else {
      current += char;
    }
  }
  if (current.trim()) parts.push(current.trim());
  return parts.map((part) => parseValue(part, lineNo));
}

function parseValue(valueRaw: string, lineNo: number): unknown {
  if (valueRaw.startsWith('"') && valueRaw.endsWith('"')) return unescapeString(valueRaw);
  if (valueRaw === 'true') return true;
  if (valueRaw === 'false') return false;
  if (/^-?\d+$/.test(valueRaw)) return Number(valueRaw);
  if (valueRaw.startsWith('[') && valueRaw.endsWith(']')) return parseArray(valueRaw, lineNo);
  throw new Error(`config line ${lineNo}: 不支持的值类型 "${valueRaw}"（教学版 TOML 子集仅支持字符串/整数/布尔/数组）`);
}

function splitPath(path: string): string[] {
  return path.split('.').map((piece) => piece.trim().replace(/^["']|["']$/g, ''));
}

function ensureTable(root: Record<string, unknown>, path: string[]): Record<string, unknown> {
  let current = root;
  for (const key of path) {
    const next = current[key];
    if (next === undefined || typeof next !== 'object' || Array.isArray(next)) {
      const created: Record<string, unknown> = {};
      current[key] = created;
      current = created;
    } else {
      current = next as Record<string, unknown>;
    }
  }
  return current;
}

/** 解析 TOML 文本为普通对象；语法错误抛带行号的 Error。 */
export function parseToml(text: string): Record<string, unknown> {
  const lines = text.split(/\r?\n/);
  const root: Record<string, unknown> = {};
  let current: Record<string, unknown> = root;

  lines.forEach((raw, index) => {
    const lineNo = index + 1;
    const line = stripComment(raw).trim();
    if (!line) return;

    if (line.startsWith('[[') && line.endsWith(']]')) {
      // 数组表：如 [[hooks]]，在对应路径上追加一个新表并进入它。
      const path = splitPath(line.slice(2, -2).trim());
      const key = path[0];
      const rest = path.slice(1);
      const existing = root[key];
      if (!Array.isArray(existing)) root[key] = [];
      const list = root[key] as Record<string, unknown>[];
      const entry: Record<string, unknown> = {};
      list.push(entry);
      current = rest.length ? ensureTable(entry, rest) : entry;
      return;
    }

    if (line.startsWith('[') && line.endsWith(']')) {
      current = ensureTable(root, splitPath(line.slice(1, -1).trim()));
      return;
    }

    const eqIndex = line.indexOf('=');
    if (eqIndex < 0) throw new Error(`config line ${lineNo}: 缺少 "="`);
    const key = line.slice(0, eqIndex).trim().replace(/^["']|["']$/g, '');
    const valueRaw = line.slice(eqIndex + 1).trim();
    current[key] = parseValue(valueRaw, lineNo);
  });

  return root;
}

// ---- 深合并 ----

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/** 纯函数深合并：对象递归合并，数组与标量「后者覆盖前者」。 */
export function deepMerge(base: unknown, override: unknown): unknown {
  if (isPlainObject(base) && isPlainObject(override)) {
    const merged: Record<string, unknown> = { ...base };
    for (const key of Object.keys(override)) {
      merged[key] = deepMerge(base[key], override[key]);
    }
    return merged;
  }
  return override === undefined ? base : override;
}

// snake_case → camelCase（仅用于把 TOML 的下划线键名转成 TS 接口字段）。
function toCamel(key: string): string {
  return key.replace(/_([a-z])/g, (_match, letter: string) => letter.toUpperCase());
}

function camelizeDeep(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(camelizeDeep);
  if (isPlainObject(value)) {
    const out: Record<string, unknown> = {};
    for (const [key, child] of Object.entries(value)) out[toCamel(key)] = camelizeDeep(child);
    return out;
  }
  return value;
}

// ---- 分层加载 ----

export interface ConfigLayer {
  name: string;
  source: string;
  data: Record<string, unknown>;
}

export interface LoadedConfig {
  config: CodexConfig;
  provenance: Record<string, string>;
  warnings: string[];
}

/**
 * 按 defaults → layers 数组顺序逐层合并；provenance 记录每个顶层键最终来自哪个 layer.name；
 * 未知顶层键进 warnings。最后把缺失字段补齐到 DEFAULT_CONFIG。
 */
export function loadConfig(layers: { defaults?: Record<string, unknown>; layers: ConfigLayer[] }): LoadedConfig {
  const provenance: Record<string, string> = {};
  const warnings: string[] = [];
  let merged: Record<string, unknown> = {};

  const ordered: ConfigLayer[] = [
    { name: 'defaults', source: 'defaults', data: layers.defaults ?? {} },
    ...layers.layers,
  ];

  for (const layer of ordered) {
    const data = camelizeDeep(layer.data) as Record<string, unknown>;
    for (const key of Object.keys(data)) {
      merged = deepMerge(merged, { [key]: data[key] }) as Record<string, unknown>;
      provenance[key] = layer.name;
      if (!KNOWN_KEYS.has(key)) {
        warnings.push(`unknown config key "${key}" in layer "${layer.name}"`);
      }
    }
  }

  const config = deepMerge(DEFAULT_CONFIG, merged) as CodexConfig;
  // 规整类型：保证数组/对象字段存在，避免上层读到 undefined。
  config.hooks = Array.isArray(config.hooks) ? config.hooks : [];
  config.mcpServers = isPlainObject(config.mcpServers) ? config.mcpServers : {};
  config.writableRoots = Array.isArray(config.writableRoots) ? config.writableRoots : [];
  config.features = isPlainObject(config.features) ? config.features : {};
  return { config, provenance, warnings };
}

// ---- Hook 解析（含 managed-only 约束）----

export interface ResolvedHook {
  event: HookName;
  command: string;
  origin: string;
  managed: boolean;
}

export interface IgnoredHook {
  event: string;
  command: string;
  origin: string;
  reason: string;
}

/** 判断一层是否属于托管（managed/requirements）来源。真实 codex 由 ConfigLayerSource 区分。 */
function layerIsManaged(layer: ConfigLayer): boolean {
  return layer.source === 'managed' || layer.name === 'managed' || layer.name === 'requirements';
}

/**
 * 从各层配置里解析 hook 列表并标注来源；allowManagedHooksOnly 为 true 时只保留托管 hook，
 * 其余进 ignored（对应 docs/config.md:11：该约束只在 requirements.toml 生效）。
 */
export function resolveHooks(config: CodexConfig, layers: ConfigLayer[]): { hooks: ResolvedHook[]; ignored: IgnoredHook[] } {
  const hooks: ResolvedHook[] = [];
  const ignored: IgnoredHook[] = [];

  for (const layer of layers) {
    const data = camelizeDeep(layer.data) as Record<string, unknown>;
    const rawHooks = Array.isArray(data.hooks) ? (data.hooks as Record<string, unknown>[]) : [];
    const managed = layerIsManaged(layer);
    for (const raw of rawHooks) {
      const event = String(raw.event ?? '');
      const command = String(raw.command ?? '');
      const entry = { event, command, origin: layer.name, managed };
      if (raw.enabled === false) {
        ignored.push({ ...entry, reason: 'disabled in config' });
      } else if (config.allowManagedHooksOnly && !managed) {
        ignored.push({ ...entry, reason: 'managed-hooks-only: non-managed hook ignored' });
      } else {
        hooks.push(entry);
      }
    }
  }

  // 兜底：合并后 config.hooks 里没有标注来源的条目，按 defaults 来源登记。
  for (const raw of config.hooks) {
    const already = hooks.some((hook) => hook.command === raw.command && hook.event === raw.event);
    if (!already) hooks.push({ event: raw.event, command: raw.command, origin: 'defaults', managed: false });
  }

  return { hooks, ignored };
}
