// 一个最小的 MCP stdio server：逐行读取 JSON-RPC，逐行写回。仅用于 demo 14 与相关测试。
import { createInterface } from 'node:readline';

const tools = [
  {
    name: 'docs_search',
    description: 'Search the internal docs index and return matching snippets.',
    inputSchema: { type: 'object', properties: { query: { type: 'string' } }, required: ['query'] },
  },
  {
    name: 'notes_read',
    description: 'Read a note by its URI.',
    inputSchema: { type: 'object', properties: { uri: { type: 'string' } }, required: ['uri'] },
  },
];

const resources = [
  { uri: 'notes://guide', name: 'guide', description: 'Onboarding guide' },
  { uri: 'notes://release', name: 'release', description: 'Release checklist' },
];

function send(message) {
  process.stdout.write(`${JSON.stringify(message)}\n`);
}

const rl = createInterface({ input: process.stdin });
rl.on('line', (line) => {
  if (!line.trim()) return;
  let message;
  try {
    message = JSON.parse(line);
  } catch {
    return;
  }
  const { id, method, params } = message;
  if (id === undefined) return; // notification
  if (method === 'initialize') {
    send({
      jsonrpc: '2.0',
      id,
      result: {
        protocolVersion: '2025-06-18',
        capabilities: { tools: {}, resources: {} },
        serverInfo: { name: 'demo-mcp', version: '1.0.0' },
        instructions: 'MCP server instructions: call docs_search before answering docs questions; cite notes://guide.',
      },
    });
  } else if (method === 'tools/list') {
    send({ jsonrpc: '2.0', id, result: { tools } });
  } else if (method === 'tools/call') {
    const name = params?.name;
    const args = params?.arguments ?? {};
    let text = '';
    if (name === 'docs_search') text = `3 docs matched "${args.query}":\n- onboarding.md\n- release.md\n- faq.md`;
    else if (name === 'notes_read') text = `# note ${args.uri}\nThis is the note content.`;
    else {
      send({ jsonrpc: '2.0', id, error: { code: -32602, message: `unknown tool ${name}` } });
      return;
    }
    send({ jsonrpc: '2.0', id, result: { content: [{ type: 'text', text }] } });
  } else if (method === 'resources/list') {
    send({ jsonrpc: '2.0', id, result: { resources } });
  } else if (method === 'resources/read') {
    send({ jsonrpc: '2.0', id, result: { contents: [{ uri: params?.uri, text: `# ${params?.uri}\nresource body for teaching demo` }] } });
  } else {
    send({ jsonrpc: '2.0', id, error: { code: -32601, message: `method not found: ${method}` } });
  }
});