import type { ToolDefinition, ToolResult } from './types.ts';

/** 内置工具插件：把底层服务包装成模型可见工具。 */
export const builtinToolsPlugin = {
  name: 'mini-dsh-builtin-tools',
  inject: ['tools', 'fs', 'skills'],
  apply(ctx: any) {
    const echoTool: ToolDefinition = {
      name: 'echo',
      description: '原样返回输入文本',
      inputSchema: {
        type: 'object',
        properties: { text: { type: 'string' } },
        required: ['text'],
      },
      async execute(args): Promise<ToolResult> {
        return { content: String(args.text ?? ''), metadata: { tool: 'echo' } };
      },
    };

    const readFileTool: ToolDefinition = {
      name: 'read_file',
      description: '读取虚拟文件系统中的文件',
      inputSchema: {
        type: 'object',
        properties: { path: { type: 'string' } },
        required: ['path'],
      },
      async execute(args): Promise<ToolResult> {
        try {
          return { content: ctx.fs.read(String(args.path)) };
        } catch (error) {
          return { content: (error as Error).message, isError: true };
        }
      },
    };

    const writeFileTool: ToolDefinition = {
      name: 'write_file',
      description: '向虚拟文件系统写入文件',
      inputSchema: {
        type: 'object',
        properties: {
          path: { type: 'string' },
          content: { type: 'string' },
        },
        required: ['path', 'content'],
      },
      async execute(args): Promise<ToolResult> {
        try {
          ctx.fs.write(String(args.path), String(args.content));
          return { content: `已写入 ${String(args.path)}` };
        } catch (error) {
          return { content: (error as Error).message, isError: true };
        }
      },
    };

    const listFilesTool: ToolDefinition = {
      name: 'list_files',
      description: '列出虚拟文件',
      inputSchema: {
        type: 'object',
        properties: { prefix: { type: 'string' } },
      },
      async execute(args): Promise<ToolResult> {
        const files = ctx.fs.list(String(args.prefix ?? '/workspace'));
        return { content: files.map((file: any) => file.path).join('\n') || '空' };
      },
    };

    const loadSkillTool: ToolDefinition = {
      name: 'load_skill',
      description: '加载技能说明',
      inputSchema: {
        type: 'object',
        properties: { name: { type: 'string' } },
        required: ['name'],
      },
      async execute(args): Promise<ToolResult> {
        const skill = ctx.skills.get(String(args.name));
        if (!skill) return { content: `技能不存在：${String(args.name)}`, isError: true };
        return { content: skill.instructions, metadata: { skill: skill.name } };
      },
    };

    for (const tool of [echoTool, readFileTool, writeFileTool, listFilesTool, loadSkillTool]) {
      ctx.tools.register(tool);
    }
  },
};
