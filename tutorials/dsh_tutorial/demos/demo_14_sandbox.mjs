import { SandboxService } from '../mini_dsh/sandbox.ts';
import { VirtualFS } from '../mini_dsh/fs.ts';

export const name = '14_沙箱三档模式';

export async function run() {
  const results = [];
  for (const mode of ['read-only', 'workspace-write', 'danger-full-access']) {
    const sandbox = new SandboxService(mode);
    const fs = new VirtualFS(sandbox);
    const item = { mode, attempts: {} };
    try {
      fs.write('/workspace/a.txt', 'workspace');
      item.attempts.workspace = 'allow';
    } catch (error) {
      item.attempts.workspace = error.message;
    }
    try {
      fs.write('/etc/system', 'outside');
      item.attempts.outside = 'allow';
    } catch (error) {
      item.attempts.outside = error.message;
    }
    results.push(item);
  }
  return { results };
}
