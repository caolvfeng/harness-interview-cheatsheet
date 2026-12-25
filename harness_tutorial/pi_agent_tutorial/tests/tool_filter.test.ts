import assert from 'node:assert/strict';
import * as path from 'node:path';
import { test } from 'node:test';
import {
  createDefaultTools,
  hiddenToolNames,
  matchesToolPattern,
  selectTools,
} from '../src/mini_pi/index.ts';

const workspace = path.resolve(import.meta.dirname, '..', 'examples', 'workspace');

test('matchesToolPattern：* 匹配任意字符，其他字符按字面匹配', () => {
  assert.equal(matchesToolPattern('read', 'read'), true);
  assert.equal(matchesToolPattern('read', 'read_file'), false);
  assert.equal(matchesToolPattern('mcp__*', 'mcp__mock__weather'), true);
  assert.equal(matchesToolPattern('*weather*', 'mcp__mock__weather_lookup'), true);
  assert.equal(matchesToolPattern('a.b', 'axb'), false);
});

test('selectTools：include 限定候选，exclude 优先级更高', () => {
  const tools = createDefaultTools(workspace);
  assert.deepEqual(selectTools(tools).map((t) => t.name), ['read', 'write', 'edit', 'bash']);
  assert.deepEqual(selectTools(tools, { include: ['read', 'write', 'edit'], exclude: ['edit'] }).map((t) => t.name), ['read', 'write']);
  assert.deepEqual(selectTools(tools, { exclude: ['*'] }).map((t) => t.name), []);
});

test('selectTools：include 为空数组视为不限制', () => {
  const tools = createDefaultTools(workspace);
  assert.deepEqual(selectTools(tools, { include: [] }).map((t) => t.name), ['read', 'write', 'edit', 'bash']);
});

test('hiddenToolNames：返回被筛掉的工具名', () => {
  const tools = createDefaultTools(workspace);
  assert.deepEqual(hiddenToolNames(tools, { exclude: ['bash'] }), ['bash']);
  assert.deepEqual(hiddenToolNames(tools, { include: ['read'] }), ['write', 'edit', 'bash']);
});