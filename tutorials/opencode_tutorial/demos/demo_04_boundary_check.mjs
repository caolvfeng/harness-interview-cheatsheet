// 第 4 章：架构约束用测试守住——Client/协议层不许 import 运行时/core。
import { readFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const name = '04_boundary_check';

// 纯函数：给定“文件名 → 源码”，返回违反边界的 import。
export function checkBoundaries(files) {
  const rules = [
    // 协议/客户端层不依赖任何运行时模块
    { files: ['transport.ts'], forbid: ['runtime.ts', 'session.ts', 'loop.ts', 'tools.ts', 'workspace.ts'] },
    // 模型层是叶子：不认识工具与循环
    { files: ['models.ts'], forbid: ['runtime.ts', 'loop.ts', 'tools.ts', 'session.ts'] },
    // 技能/代理/自动化是纯数据服务
    { files: ['skills.ts', 'agents.ts', 'automation.ts'], forbid: ['runtime.ts', 'loop.ts', 'transport.ts'] },
  ];
  const violations = [];
  let checkedFiles = 0;
  for (const rule of rules) {
    for (const file of rule.files) {
      const source = files[file];
      if (!source) continue;
      checkedFiles += 1;
      const imports = [...source.matchAll(/from\s+'\.\/([^']+)'/g)].map((m) => m[1]);
      for (const forbidden of rule.forbid) {
        if (imports.includes(forbidden)) violations.push(`${file} -> ${forbidden}`);
      }
    }
  }
  return { checkedFiles, violations };
}

export async function run() {
  const here = dirname(fileURLToPath(import.meta.url));
  const srcDir = join(here, '..', 'mini_opencode');
  const files = {};
  for (const file of readdirSync(srcDir).filter((f) => f.endsWith('.ts'))) {
    files[file] = readFileSync(join(srcDir, file), 'utf8');
  }
  const actual = checkBoundaries(files);
  const fake = checkBoundaries({
    'transport.ts': "import { x } from './runtime.ts';\nexport const y = x;",
  });

  return {
    repository: actual, // 期望 violations 为空
    injectedViolation: fake, // 故意塞一条违规，验证检查器真的会报
    lesson: '分层不是口号：真实仓库用 import-boundary 测试保证 Client 永不导入 Core/Server，才能安全打包进浏览器',
  };
}