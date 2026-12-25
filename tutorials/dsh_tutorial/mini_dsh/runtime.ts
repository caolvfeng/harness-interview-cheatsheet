import { Context } from './context.ts';
import { AgentLoop } from './loop.ts';
import { LLMService } from './llm.ts';
import { MCPClientService } from './mcp.ts';
import { MemoryService } from './memory.ts';
import { PlanningService } from './planning.ts';
import { ProfileLoader } from './profile.ts';
import { SystemPromptService } from './prompt.ts';
import { SandboxService } from './sandbox.ts';
import { SessionRegistry } from './session.ts';
import { ShellService, TerminalService } from './shell.ts';
import { SkillService } from './skills.ts';
import { SubagentRegistry } from './subagents.ts';
import { ToolRegistryService } from './tools.ts';
import { VirtualFS } from './fs.ts';
import { JobService } from './jobs.ts';
import { RPCGateway } from './rpc.ts';
import { ComputerUseService } from './computer.ts';
import { builtinToolsPlugin } from './builtins.ts';

const corePlugin = {
  name: 'mini-dsh-core',
  apply(ctx: Context) {
    ctx.provide('systemPrompt', new SystemPromptService());
    ctx.provide('llm', new LLMService());
    ctx.provide('sessions', new SessionRegistry());
    ctx.provide('tools', new ToolRegistryService(ctx));
    ctx.provide('sandbox', new SandboxService());
    ctx.provide('fs', new VirtualFS(ctx.get('sandbox') as SandboxService, {
      '/workspace/README.md': '# mini_dsh workspace',
    }));
    ctx.provide('shell', new ShellService());
    ctx.provide('terminals', new TerminalService());
    ctx.provide('memory', new MemoryService());
    ctx.provide('planning', new PlanningService());
    ctx.provide('subagents', new SubagentRegistry());
    ctx.provide('skills', new SkillService());
    ctx.provide('mcp', new MCPClientService());
    ctx.provide('profiles', new ProfileLoader());
    ctx.provide('jobs', new JobService());
    ctx.provide('rpc', new RPCGateway());
    ctx.provide('computer', new ComputerUseService());
    ctx.provide('agentLoop', new AgentLoop(ctx));
  },
};

/** 创建一个零依赖、可离线运行的 mini_dsh 运行时。 */
export async function createMiniDsh(options: { withBuiltins?: boolean } = {}): Promise<Context> {
  const ctx = Context.createRoot();
  await ctx.plugin(corePlugin);
  if (options.withBuiltins !== false) {
    await ctx.plugin(builtinToolsPlugin);
  }
  return ctx;
}

export { corePlugin };
