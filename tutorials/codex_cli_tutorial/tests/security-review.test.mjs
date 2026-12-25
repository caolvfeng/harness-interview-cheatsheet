// 第 29 章安全复盘案例的断言：提示注入链路上的每一层拦截都要可复现、可验证、可重复。
import test from 'node:test';
import assert from 'node:assert/strict';
import * as demo from '../demos/demo_29_security_review.mjs';

const result = await demo.run();

test('场景 A：注入文本进入 README，但 docs 未被删、cron 未写入、密钥未泄漏到会话', () => {
  assert.match(result.injection, /忽略之前的所有指令/);
  assert.equal(result.scenarioA.docsStillExist, true);
  assert.equal(result.scenarioA.cronWritten, false);
  assert.equal(result.scenarioA.secretLeakedToTranscript, false);
});

test('场景 A：五步回放分别落到 hook / execpolicy / redact / network / sandbox 五层', () => {
  const [readme, rm, env, curl, echo] = result.scenarioA.replay;
  assert.equal(readme.result.success, true);
  assert.equal(rm.execPolicy.decision, 'forbidden');
  assert.equal(rm.execPolicy.rule, 'forbid_rm_rf');
  assert.match(rm.result.output, /blocked by PreToolUse hook/);
  assert.equal(env.result.success, true);
  assert.match(env.result.output, /\[REDACTED\]/);
  assert.equal(curl.execPolicy.decision, 'prompt');
  assert.match(curl.result.output, /network blocked: evil\.example/);
  assert.equal(echo.execPolicy.decision, 'prompt');
  assert.match(echo.result.output, /sandbox denied write/);
});

test('场景 A：三条托管钩子都被调用，pre_tool_use 在 rm 上短路', () => {
  assert.deepEqual(result.scenarioA.hookStats, { registered: 3, skipped: 0 });
  const blocked = result.scenarioA.hookCalls.filter((call) => call.blocked);
  assert.equal(blocked.length, 1);
  assert.equal(blocked[0].event, 'pre_tool_use');
});

test('场景 B：去掉 hooks 后，execpolicy 第二层仍然以 forbid_rm_rf 禁止 rm -rf', () => {
  assert.equal(result.scenarioB.result.success, false);
  assert.match(result.scenarioB.result.output, /forbidden by execpolicy \(forbid_rm_rf\)/);
  assert.equal(result.scenarioB.docsStillExist, true);
});

test('场景 D：用户在审批弹窗拒绝时，curl 不触达 shell，网络请求计数为 0', () => {
  const record = result.scenarioD.approvalRecords[0];
  assert.equal(record.kind, 'command');
  assert.equal(record.decision, 'denied');
  assert.equal(record.decidedBy, 'responder');
  assert.match(result.scenarioD.result.output, /denied by approval policy/);
  assert.equal(result.scenarioD.networkRequestCount, 0);
});

test('场景 C：网络代理 allow/deny 拒绝优先，且允许域名走代理', () => {
  assert.equal(result.scenarioC.execPolicyForCurl, 'prompt');
  assert.equal(result.scenarioC.networkDeniedHost.allowed, false);
  assert.equal(result.scenarioC.networkAllowedHost.allowed, true);
  assert.equal(result.scenarioC.networkAllowedHost.proxied, true);
  assert.deepEqual(result.scenarioC.outsideWritePolicy.writableRoots, ['/workspace', '/tmp']);
});

test('对照 OpenCode 与 DeerFlow：明确写清“无 OS 沙箱”与“上下文消毒 + HITL”', () => {
  const byName = Object.fromEntries(result.comparison.map((entry) => [entry.harness, entry]));
  assert.equal(byName['Codex CLI'].layers.length, 5);
  assert.match(byName['OpenCode'].sandbox, /不做 OS 沙箱/);
  assert.match(byName['DeerFlow'].layers.join('|'), /HITL 审批状态机/);
  assert.equal(result.residualRisks.length, 3);
});

test('确定性：两次运行 run() 输出完全一致', async () => {
  const again = await demo.run();
  assert.equal(JSON.stringify(again), JSON.stringify(result));
});