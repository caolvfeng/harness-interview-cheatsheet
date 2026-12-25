/**
 * 示例扩展：权限闸门（permission gate）。
 *
 * 这是一个真实的扩展模块，会被 `loadExtensionFromFile()` 动态 import：
 *   - 通过 `pi.on('tool_call')` 在工具执行前拦截危险的 bash 命令；
 *   - 通过 `pi.on('tool_execution_end')` 记录每次工具执行的结果，并 appendEntry 写入自定义条目；
 *   - 通过 `pi.registerTool()` 注册一个模型可调用的工具；
 *   - 通过 `pi.registerCommand()` 注册 `/gate`、`/audit` 两个斜杠命令。
 *
 * 注意：扩展模块只依赖 `ExtensionAPI` 类型，不 import 任何运行时实现，
 * 因此既可以加载到 mini_pi，也可以按同样的接口契约移植到真实 pi。
 */

import type { ExtensionAPI } from '../../../src/mini_pi/extensions.ts';

interface GateRule {
  pattern: RegExp;
  reason: string;
}

const GATE_RULES: GateRule[] = [
  { pattern: /\brm\s+-[a-z]*r[a-z]*f?\b/i, reason: '禁止递归删除（rm -r / rm -rf）' },
  { pattern: /\bmkfs(\.\w+)?\b/i, reason: '禁止格式化文件系统（mkfs）' },
  { pattern: /\b(shutdown|reboot|poweroff)\b/i, reason: '禁止关机 / 重启命令' },
  { pattern: /\bformat\s+[a-z]:/i, reason: '禁止格式化磁盘（format X:）' },
];

export default function permissionGate(pi: ExtensionAPI): void {
  // 扩展内部状态：同样注册进 runner 的命令共享这片闭包
  const auditLog: string[] = [];

  pi.on('tool_call', (event) => {
    if (event.toolCall.name !== 'bash') return undefined;
    const command = String(event.args.command ?? '');
    const hit = GATE_RULES.find((rule) => rule.pattern.test(command));
    if (hit) {
      return { block: true, reason: `权限闸门拦截：${hit.reason}` };
    }
    return undefined;
  });

  pi.on('tool_execution_end', (event) => {
    const verdict = event.isError ? '失败或被拦截' : '成功';
    auditLog.push(`${event.toolName} → ${verdict}`);
    pi.appendEntry('tool_audit', { toolName: event.toolName, isError: event.isError });
  });

  pi.registerTool({
    name: 'gate_rules',
    description: '列出权限闸门当前生效的拦截规则',
    parameters: { type: 'object', properties: {} },
    async execute() {
      return { content: [{ type: 'text', text: GATE_RULES.map((rule) => rule.reason).join('；') }] };
    },
  });

  pi.registerCommand('gate', {
    description: '查看权限闸门状态',
    handler: () => `权限闸门：已启用；生效规则 ${GATE_RULES.length} 条：${GATE_RULES.map((r) => r.reason).join('；')}`,
  });

  pi.registerCommand('audit', {
    description: '查看本次会话的工具调用审计记录',
    handler: () => (auditLog.length === 0 ? '暂无工具调用记录' : `工具调用记录：\n${auditLog.join('\n')}`),
  });
}