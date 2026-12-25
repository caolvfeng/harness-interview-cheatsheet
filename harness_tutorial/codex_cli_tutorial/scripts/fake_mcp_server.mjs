// 假 MCP 服务器：零依赖 Node，按行读写 stdin/stdout 的 JSON-RPC 2.0。
// 教学用途：确定性结果，供 demo_22 与 MCP 测试离线握手/调用，不联网、不读时钟。
// 协议对齐真实 MCP：initialize → notifications/initialized → tools/list → tools/call；
// 另实现 resources/list 与 resources/read。stdout 只输出协议帧，不打调试日志。

import { stdin } from 'node:process';

const TOOLS = [
  {
    name: 'docs_search',
    description: '在本地文档库中按关键词检索，返回命中文本。',
    inputSchema: {
      type: 'object',
      properties: { query: { type: 'string', description: '检索关键词' } },
      required: ['query'],
      additionalProperties: false,
    },
  },
  {
    name: 'calc_add',
    description: '返回两个整数之和。',
    inputSchema: {
      type: 'object',
      properties: {
        a: { type: 'number', description: '加数 a' },
        b: { type: 'number', description: '加数 b' },
      },
      required: ['a', 'b'],
      additionalProperties: false,
    },
  },
  {
    name: 'note_append',
    description: '把一条笔记追加到本地备忘（教学版只回显）。',
    inputSchema: {
      type: 'object',
      properties: { text: { type: 'string', description: '笔记内容' } },
      required: ['text'],
      additionalProperties: false,
    },
  },
];

const RESOURCES = [{ uri: 'notes://guide', name: '使用指南' }];

function reply(id, result) {
  process.stdout.write(`${JSON.stringify({ jsonrpc: '2.0', id, result })}\n`);
}

function replyError(id, code, message) {
  process.stdout.write(`${JSON.stringify({ jsonrpc: '2.0', id, error: { code, message } })}\n`);
}

function handleCall(toolName, args) {
  if (toolName === 'docs_search') {
    const query = String(args.query ?? '');
    return {
      content: [
        {
          type: 'text',
          text: `命中文档（query=${query}）：\n1. Codex 配置分层：defaults → user → project → managed\n2. MCP stdio 握手：initialize 后发送 initialized 通知`,
        },
      ],
      isError: false,
    };
  }
  if (toolName === 'calc_add') {
    const a = Number(args.a ?? 0);
    const b = Number(args.b ?? 0);
    return {
      content: [{ type: 'text', text: `${a} + ${b} = ${a + b}` }],
      isError: false,
    };
  }
  if (toolName === 'note_append') {
    return {
      content: [{ type: 'text', text: `笔记已记录：${String(args.text ?? '')}` }],
      isError: false,
    };
  }
  return { content: [{ type: 'text', text: `unknown tool: ${toolName}` }], isError: true };
}

stdin.setEncoding('utf8');
let buffer = '';

stdin.on('data', (chunk) => {
  buffer += chunk;
  const frames = buffer.split('\n');
  buffer = frames.pop() ?? '';
  for (const frame of frames) {
    const trimmed = frame.trim();
    if (!trimmed) continue;
    let message;
    try {
      message = JSON.parse(trimmed);
    } catch {
      continue;
    }
    const { id, method, params } = message;

    if (method === 'initialize') {
      reply(id, {
        protocolVersion: '2024-11-05',
        serverInfo: { name: 'fake-docs', version: '0.1.0' },
        instructions: '假文档服务器：提供文档检索、整数求和与备忘追加，结果均为确定性文本。',
        capabilities: {},
      });
    } else if (method === 'notifications/initialized') {
      // 通知无 id，不需要回复。
    } else if (method === 'tools/list') {
      reply(id, { tools: TOOLS });
    } else if (method === 'tools/call') {
      const toolName = String(params.name ?? '');
      const args = params.arguments ?? {};
      if (!TOOLS.some((tool) => tool.name === toolName)) {
        replyError(id, -32601, `tool not found: ${toolName}`);
      } else {
        reply(id, handleCall(toolName, args));
      }
    } else if (method === 'resources/list') {
      reply(id, { resources: RESOURCES });
    } else if (method === 'resources/read') {
      const uri = String(params.uri ?? '');
      if (uri === 'notes://guide') {
        reply(id, {
          contents: [{ uri, text: '指南：先完成 initialize 握手，再用 tools/list 发现工具；资源经 resources/read 读取。' }],
        });
      } else {
        replyError(id, -32602, `resource not found: ${uri}`);
      }
    } else if (id !== undefined) {
      replyError(id, -32601, `unknown method: ${method}`);
    }
  }
});

stdin.on('end', () => process.exit(0));
