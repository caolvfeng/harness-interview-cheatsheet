/**
 * 最小 JSON-RPC 网关。
 * 真实 DSH 的 Typert 会生成类型安全的远程调用；教学版用方法表解释调用路由。
 */
export class RPCGateway {
  private methods = new Map<string, (params: any) => unknown>();

  register(name: string, method: (params: any) => unknown): () => void {
    this.methods.set(name, method);
    return () => this.methods.delete(name);
  }

  async call(request: { method: string; params?: any }): Promise<{ ok: true; result: unknown } | { ok: false; error: string }> {
    const method = this.methods.get(request.method);
    if (!method) return { ok: false, error: `方法不存在：${request.method}` };
    try {
      return { ok: true, result: await method(request.params ?? {}) };
    } catch (error) {
      return { ok: false, error: (error as Error).message };
    }
  }
}
