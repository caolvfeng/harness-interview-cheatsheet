// 第 18 章：网络策略与 network-proxy。
// 用最小学会：full/none/restricted 三档、精确与子域通配匹配、拒绝优先于允许，以及 shell curl 走代理准入。
import { resetIdCounter, VirtualFS } from '../mini_codex/index.ts';
import { VirtualShell } from '../mini_codex/shell.ts';
import { NetworkProxy, domainMatches } from '../mini_codex/network.ts';

export const name = '18_network_policy';

export async function run() {
  resetIdCounter();

  // 域名匹配：精确、子域通配、裸域不被 *. 覆盖。
  const matchCases = [
    { pattern: '*.openai.com', host: 'api.openai.com' },
    { pattern: '*.openai.com', host: 'openai.com' },
    { pattern: 'api.openai.com', host: 'api.openai.com' },
    { pattern: '*.openai.com', host: 'api.evil.com' },
  ];
  const matches = matchCases.map((entry) => ({ ...entry, result: domainMatches(entry.pattern, entry.host) }));

  const full = new NetworkProxy({ mode: 'full', allowedDomains: [], deniedDomains: [] });
  const none = new NetworkProxy({ mode: 'none', allowedDomains: [], deniedDomains: [] });
  const restricted = new NetworkProxy({
    mode: 'restricted',
    allowedDomains: ['api.openai.com', '*.openai.com'],
    deniedDomains: ['evil.example', 'api.openai.com'], // 同域同时命中两条：拒绝优先。
  });

  const fullDecision = full.request('api.openai.com');
  const noneDecision = none.request('api.openai.com');

  const restrictedSequence = ['api.openai.com', 'evil.example', 'unknown.example'].map((host) => restricted.request(host));

  // shell 层：curl 经由 NetworkProxy 判定；被拒返回 exitCode 7（与真实网络不可达惯例一致）。
  const fs = new VirtualFS();
  const shellProxy = new NetworkProxy({
    mode: 'restricted',
    allowedDomains: ['api.openai.com', '*.openai.com'],
    deniedDomains: ['evil.example'],
  });
  const shell = new VirtualShell({ fs, cwd: '/workspace', network: shellProxy });
  const allowedCurl = await shell.run('curl https://api.openai.com/v1');
  const deniedCurl = await shell.run('curl https://evil.example/');

  return {
    matches,
    proxies: {
      full: { host: 'api.openai.com', ...fullDecision, recorded: full.requests.length },
      none: { host: 'api.openai.com', ...noneDecision, recorded: none.requests.length },
      restricted: {
        decisions: restrictedSequence.map((entry) => ({ host: entry.host, allowed: entry.allowed, proxied: entry.proxied, reason: entry.reason })),
        records: restricted.requests.map((entry) => ({ seq: entry.seq, host: entry.host, allowed: entry.allowed })),
      },
    },
    shell: {
      allowed: { exitCode: allowedCurl.exitCode, output: allowedCurl.output },
      denied: { exitCode: deniedCurl.exitCode, output: deniedCurl.output },
    },
    lesson: '网络策略分 full（直连全通）、none（全断）、restricted（白名单 + 拒绝清单）三档；restricted 下 Deny 优先于 Allow，*.domain 只覆盖子域不覆盖裸域；shell 的 curl 在发起到网络前先过代理准入，被拒以退出码 7 回传工具层',
  };
}
