// 第 19 章：配置分层——defaults / user / project / managed 四层合并、provenance 与托管 hook 约束
import { resetIdCounter } from '../mini_codex/index.ts';
import { parseToml, loadConfig, resolveHooks } from '../mini_codex/config.ts';

const DEFAULTS_TOML = `
# 内置默认值
model = "codex-mini"
approval_policy = "on-request"
sandbox = "workspace-write"
cwd = "/workspace"
writable_roots = ["/workspace"]
`;

const USER_TOML = `
# 用户级 config.toml
model = "gpt-5-codex"
model_provider = "openai"
`;

const PROJECT_TOML = `
# 项目级 .codex/config.toml
approval_policy = "on-request"

[mcp_servers.docs]
command = "node"
args = ["scripts/fake_mcp_server.mjs"]
enabled = true

[[hooks]]
event = "user_prompt_submit"
command = "audit"
`;

const MANAGED_TOML = `
# 托管层 requirements.toml（企业/MDM 下发）
approval_policy = "untrusted"
allow_managed_hooks_only = true
# 未知顶层键应进入 warnings
telemetry = "on"

[[hooks]]
event = "pre_tool_use"
command = "block-rm"
`;

export const name = '19_config_layers';

export async function run() {
  resetIdCounter();

  const defaults = parseToml(DEFAULTS_TOML);
  const user = parseToml(USER_TOML);
  const project = parseToml(PROJECT_TOML);
  const managed = parseToml(MANAGED_TOML);

  const layers = [
    { name: 'user', source: 'user', data: user },
    { name: 'project', source: 'project', data: project },
    { name: 'managed', source: 'managed', data: managed },
  ];

  const { config, provenance, warnings } = loadConfig({ defaults, layers });

  // allowManagedHooksOnly 生效时，非托管 hook 被忽略；托管 hook 保留。
  const { hooks, ignored } = resolveHooks(config, layers);

  // 错误 TOML：不支持的值类型，应抛带行号错误。
  let badToml = { error: null };
  try {
    parseToml('model = "ok"\nfeature = { inline = true }');
  } catch (thrown) {
    badToml = { error: thrown instanceof Error ? thrown.message : String(thrown) };
  }

  return {
    lesson: '配置按 defaults→user→project→managed 顺序后值覆盖，provenance 记录每个顶层键的来源；托管层可收紧策略，且 allow_managed_hooks_only 只保留托管 hook。',
    effective: {
      model: config.model,
      approvalPolicy: config.approvalPolicy,
      sandbox: config.sandbox,
      cwd: config.cwd,
      modelProvider: config.modelProvider,
      writableRoots: config.writableRoots,
      allowManagedHooksOnly: config.allowManagedHooksOnly,
      mcpServers: config.mcpServers,
    },
    provenance,
    warnings,
    resolvedHooks: hooks,
    ignoredHooks: ignored,
    badToml,
  };
}
