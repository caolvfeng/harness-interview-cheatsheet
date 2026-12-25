import type { MCPServerDefinition } from './types.ts';

/**
 * 最小 MCP 客户端模拟。
 * 真实 MCP 可通过 stdio、HTTP/SSE 等传输暴露 tools/resources；
 * 教学版用进程内对象表达相同的注册和发现关系。
 */
export class MCPClientService {
  private servers = new Map<string, MCPServerDefinition>();

  connect(server: MCPServerDefinition): () => void {
    if (this.servers.has(server.name)) throw new Error(`MCP Server 已连接：${server.name}`);
    this.servers.set(server.name, server);
    return () => this.servers.delete(server.name);
  }

  listTools(): Array<{ server: string; name: string }> {
    const result: Array<{ server: string; name: string }> = [];
    for (const [server, definition] of this.servers) {
      for (const tool of definition.tools) result.push({ server, name: tool.name });
    }
    return result;
  }

  readResource(uri: string): string {
    for (const definition of this.servers.values()) {
      const resource = definition.resources?.find((item) => item.uri === uri);
      if (resource) return resource.content;
    }
    throw new Error(`MCP 资源不存在：${uri}`);
  }

  listServers(): string[] {
    return [...this.servers.keys()];
  }
}
