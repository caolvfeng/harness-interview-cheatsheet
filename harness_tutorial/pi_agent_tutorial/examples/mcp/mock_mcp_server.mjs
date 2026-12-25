/**
 * 最小 mock MCP 服务（JSON-RPC over stdio，每行一条消息）。
 * 仅用于 mini_pi 的 MCP 桥接演示与测试，不依赖任何第三方包。
 *
 * 支持：initialize、notifications/initialized、tools/list、tools/call（weather_lookup、reverse_text）。
 */

import { StringDecoder } from 'node:string_decoder';

const decoder = new StringDecoder('utf8');
let buffer = '';

const TOOLS = [
  {
    name: 'weather_lookup',
    description: '查询指定城市的模拟天气（离线 mock 数据）',
    inputSchema: {
      type: 'object',
      properties: { city: { type: 'string', description: '城市名' } },
      required: ['city'],
    },
  },
  {
    name: 'reverse_text',
    description: '把输入文本按字符反转',
    inputSchema: {
      type: 'object',
      properties: { text: { type: 'string', description: '要反转的文本' } },
      required: ['text'],
    },
  },
];

function send(payload) {
  process.stdout.write(`${JSON.stringify(payload)}\n`);
}

function handle(message) {
  if (message.id === undefined) return; // 通知不需要响应
  const { id, method, params } = message;
  if (method === 'initialize') {
    send({
      jsonrpc: '2.0',
      id,
      result: {
        protocolVersion: '2024-11-05',
        capabilities: { tools: {} },
        serverInfo: { name: 'mock-mcp', version: '0.1.0' },
      },
    });
    return;
  }
  if (method === 'tools/list') {
    send({ jsonrpc: '2.0', id, result: { tools: TOOLS } });
    return;
  }
  if (method === 'tools/call') {
    const name = params?.name;
    const args = params?.arguments ?? {};
    if (name === 'weather_lookup') {
      const city = String(args.city ?? '未知城市');
      const text = `${city}：晴，26°C（mock 数据）`;
      send({ jsonrpc: '2.0', id, result: { content: [{ type: 'text', text }] } });
      return;
    }
    if (name === 'reverse_text') {
      const text = [...String(args.text ?? '')].reverse().join('');
      send({ jsonrpc: '2.0', id, result: { content: [{ type: 'text', text }] } });
      return;
    }
    send({ jsonrpc: '2.0', id, result: { content: [{ type: 'text', text: `未知工具：${name}` }], isError: true } });
    return;
  }
  send({ jsonrpc: '2.0', id, error: { code: -32601, message: `Method not found: ${method}` } });
}

function consume(chunk) {
  buffer += decoder.write(chunk);
  let index = buffer.indexOf('\n');
  while (index >= 0) {
    const line = buffer.slice(0, index).replace(/\r$/, '');
    buffer = buffer.slice(index + 1);
    if (line.trim()) {
      try {
        handle(JSON.parse(line));
      } catch {
        // 忽略无法解析的行
      }
    }
    index = buffer.indexOf('\n');
  }
}

process.stdin.on('data', consume);
process.stdin.on('end', () => process.exit(0));
process.stdin.resume();