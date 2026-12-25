// 网络策略与教学版代理：决定一条出站请求放不放行，并记录每次判定供观测。
// 对应真实 codex：
//   - codex-rs/network-policy-types/src/lib.rs（域名 Allow/Deny 条目、拒绝优先的优先级）
//   - codex-rs/network-proxy/src/domain_matcher.rs（精确匹配与 *.domain 子域通配）
//   - codex-rs/network-proxy/src/connect_policy.rs（连接授权判定）
//   - codex-rs/core/src/tools/network_approval.rs（工具层网络审批上下文）
// 教学版不发起真实网络连接，只做域名匹配 + 决策留痕。

export interface NetworkPolicy {
  mode: 'full' | 'restricted' | 'none';
  allowedDomains: string[];
  deniedDomains: string[];
}

// 归一化 host：去掉 scheme、路径、端口，统一小写；IPv6 教学场景暂不展开。
function normalizeHost(host: string): string {
  let value = host.trim().toLowerCase();
  const schemeIndex = value.indexOf('://');
  if (schemeIndex >= 0) value = value.slice(schemeIndex + 3);
  const slashIndex = value.indexOf('/');
  if (slashIndex >= 0) value = value.slice(0, slashIndex);
  const colonIndex = value.lastIndexOf(':');
  if (colonIndex > 0 && !value.startsWith('[')) value = value.slice(0, colonIndex);
  return value;
}

// 域名匹配：
//   - 精确模式："api.openai.com" 只匹配同一条 host；
//   - 通配模式："*.example.com" 匹配任意一级子域（api.example.com），
//     但不匹配裸域名 example.com（apex）——裸域需要写成 "example.com" 精确条目。
export function domainMatches(pattern: string, host: string): boolean {
  const normalizedPattern = pattern.trim().toLowerCase();
  const normalizedHost = normalizeHost(host);
  if (normalizedPattern === normalizedHost) return true;
  if (normalizedPattern.startsWith('*.')) {
    const suffix = normalizedPattern.slice(2); // 去掉 "*."，保留 ".example.com"
    if (normalizedHost === suffix) return false; // 裸 apex 不被 *. 规则覆盖
    return normalizedHost.endsWith('.' + suffix);
  }
  return false;
}

export interface NetworkRequestRecord {
  seq: number;
  host: string;
  allowed: boolean;
  reason: string;
}

export interface NetworkDecision {
  allowed: boolean;
  reason: string;
  proxied: boolean;
}

// 教学版代理：持有策略，逐请求判定。真实 codex 的代理还会做 MITM、凭证注入、
// AWS SigV4 签名等，教学版只保留「策略决策 + 决策留痕」这条主干。
export class NetworkProxy {
  readonly policy: NetworkPolicy;
  readonly requests: NetworkRequestRecord[] = [];
  private seq = 0;

  constructor(policy: NetworkPolicy) {
    this.policy = policy;
  }

  request(host: string, opts?: { method?: string }): NetworkDecision {
    const target = normalizeHost(host);
    let decision: NetworkDecision;

    if (this.policy.mode === 'full') {
      decision = { allowed: true, reason: 'full network access: direct connection', proxied: false };
    } else if (this.policy.mode === 'none') {
      decision = { allowed: false, reason: 'network disabled by policy', proxied: false };
    } else {
      // restricted：拒绝优先于允许（与真实策略 None < Allow < Deny 的序一致：命中 Deny 直接拒）。
      const denied = this.policy.deniedDomains.some((pattern) => domainMatches(pattern, target));
      if (denied) {
        decision = { allowed: false, reason: `denied by deny-list entry for ${target}`, proxied: false };
      } else {
        const allowed = this.policy.allowedDomains.some((pattern) => domainMatches(pattern, target));
        if (allowed) {
          decision = { allowed: true, reason: `allowed by allow-list entry for ${target}`, proxied: true };
        } else {
          decision = { allowed: false, reason: `host not in allow-list: ${target}`, proxied: false };
        }
      }
    }

    this.seq += 1;
    this.requests.push({ seq: this.seq, host: target, allowed: decision.allowed, reason: decision.reason });
    return decision;
  }
}
