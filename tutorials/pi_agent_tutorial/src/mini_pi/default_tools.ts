/**
 * PI 的四个默认工具：read / write / edit / bash（对照 pi-coding-agent 的默认工具集）。
 *
 * 真实 PI 默认只带四个工具，其余（grep/find/ls 等）按需启用。工具越少，
 * 系统提示与工具声明的 token 开销越小，模型选择也越稳定。
 *
 * 安全边界：所有文件类工具都被限制在 workspace 目录内，越界路径直接拒绝。
 */

import { exec } from 'node:child_process';
import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import { createErrorToolResult, createTextResult, type AgentTool, type AgentToolResult } from './tools.ts';

/** 把相对路径解析到 workspace 内，并拒绝任何越界（.. 或绝对路径跳出）。 */
export function resolveInWorkspace(workspace: string, inputPath: string): string {
  const root = path.resolve(workspace);
  const abs = path.resolve(root, inputPath);
  const rel = path.relative(root, abs);
  if (rel.startsWith('..') || path.isAbsolute(rel)) {
    throw new Error(`路径越界：${inputPath} 不在工作区 ${root} 内`);
  }
  return abs;
}

const MAX_LINE_CHARS = 2000;
const DEFAULT_READ_LINES = 2000;

export function createDefaultTools(workspace: string): AgentTool[] {
  const readTool: AgentTool<{ path: string; offset?: number; limit?: number }> = {
    name: 'read',
    label: '读取文件',
    description:
      '读取文件内容。文本按行返回，单行超过 2000 字符会被截断；可用 offset（起始行，从 0 开始）与 limit（最多行数，默认 2000）分页读取大文件。图片以附件形式返回。',
    parameters: {
      type: 'object',
      properties: {
        path: { type: 'string', description: '相对工作区的文件路径' },
        offset: { type: 'integer', description: '起始行号（0 开始）' },
        limit: { type: 'integer', description: '最多读取行数，默认 2000' },
      },
      required: ['path'],
    },
    executionMode: 'parallel',
    async execute(_toolCallId, args, signal) {
      void signal;
      const abs = resolveInWorkspace(workspace, args.path);
      const stat = await fs.stat(abs);
      if (!stat.isFile()) throw new Error(`不是文件：${args.path}`);
      const raw = await fs.readFile(abs, 'utf8');
      const lines = raw.split(/\r?\n/);
      const offset = args.offset ?? 0;
      const limit = args.limit ?? DEFAULT_READ_LINES;
      const slice = lines
        .slice(offset, offset + limit)
        .map((line) => (line.length > MAX_LINE_CHARS ? `${line.slice(0, MAX_LINE_CHARS)}…[单行超长已截断]` : line));
      return createTextResult(slice.join('\n'), {
        path: args.path,
        totalLines: lines.length,
        returnedLines: slice.length,
        truncated: offset + limit < lines.length,
      }) as AgentToolResult;
    },
  };

  const writeTool: AgentTool<{ path: string; content: string }> = {
    name: 'write',
    label: '写入文件',
    description: '写入或覆盖文件。父目录不存在时会自动创建。',
    parameters: {
      type: 'object',
      properties: {
        path: { type: 'string', description: '相对工作区的文件路径' },
        content: { type: 'string', description: '要写入的完整内容' },
      },
      required: ['path', 'content'],
    },
    executionMode: 'sequential',
    async execute(_toolCallId, args) {
      const abs = resolveInWorkspace(workspace, args.path);
      await fs.mkdir(path.dirname(abs), { recursive: true });
      await fs.writeFile(abs, args.content, 'utf8');
      return createTextResult(`已写入 ${args.path}（${Buffer.byteLength(args.content, 'utf8')} 字节）`, {
        path: args.path,
        bytes: Buffer.byteLength(args.content, 'utf8'),
      }) as AgentToolResult;
    },
  };

  const editTool: AgentTool<{ path: string; oldText: string; newText: string }> = {
    name: 'edit',
    label: '精确替换',
    description:
      '在文件中精确替换一段文本。oldText 必须与文件内容逐字符匹配（含空白），且只能出现一次：找不到或出现多次都会失败。',
    parameters: {
      type: 'object',
      properties: {
        path: { type: 'string', description: '相对工作区的文件路径' },
        oldText: { type: 'string', description: '要被替换的原文，必须唯一匹配' },
        newText: { type: 'string', description: '替换后的新文本' },
      },
      required: ['path', 'oldText', 'newText'],
    },
    executionMode: 'sequential',
    async execute(_toolCallId, args) {
      const abs = resolveInWorkspace(workspace, args.path);
      const raw = await fs.readFile(abs, 'utf8');
      const count = raw.split(args.oldText).length - 1;
      if (count === 0) throw new Error('未找到要替换的文本（oldText 必须逐字符匹配，包括空白）');
      if (count > 1) throw new Error(`要替换的文本出现了 ${count} 次，edit 要求唯一匹配，请提供更长的上下文`);
      await fs.writeFile(abs, raw.replace(args.oldText, args.newText), 'utf8');
      return createTextResult(`已在 ${args.path} 中替换 1 处`, { path: args.path, replaced: 1 }) as AgentToolResult;
    },
  };

  const bashTool: AgentTool<{ command: string; timeout?: number }> = {
    name: 'bash',
    label: '执行命令',
    description: '执行一条 shell 命令并返回 stdout / stderr。可用 timeout（毫秒，默认 30000）限制最长执行时间。',
    parameters: {
      type: 'object',
      properties: {
        command: { type: 'string', description: '要执行的命令' },
        timeout: { type: 'integer', description: '超时毫秒数，默认 30000' },
      },
      required: ['command'],
    },
    executionMode: 'sequential',
    async execute(_toolCallId, args) {
      const timeout = args.timeout ?? 30000;
      return await new Promise<AgentToolResult>((resolve) => {
        exec(
          args.command,
          { cwd: workspace, timeout, maxBuffer: 1024 * 1024, windowsHide: true },
          (err, stdout, stderr) => {
            if (err) {
              const detail = `${stderr || err.message}`.trim();
              resolve(createErrorToolResult(`命令执行失败：${detail}`));
              return;
            }
            const text = [stdout.trim(), stderr.trim() ? `[stderr]\n${stderr.trim()}` : ''].filter(Boolean).join('\n');
            resolve(createTextResult(text || '(无输出)', { timeout }));
          },
        );
      });
    },
  };

  return [readTool, writeTool, editTool, bashTool];
}