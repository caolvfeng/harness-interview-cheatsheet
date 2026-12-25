/**
 * 工具层（对照 packages/agent 的 AgentTool 与 pi-ai 的 validateToolArguments）。
 *
 * 一个工具 = 给模型看的声明（name / description / parameters）+ 给运行时执行的函数。
 * 参数校验、错误结果构造都在这里统一收口，Agent Loop 不信任模型传来的任何参数。
 */

import type { TextContent } from './messages.ts';

/** 教学用的极简 JSON Schema 子集。 */
export interface JsonSchema {
  type?: 'object' | 'string' | 'number' | 'integer' | 'boolean' | 'array';
  description?: string;
  properties?: Record<string, JsonSchema>;
  required?: string[];
  items?: JsonSchema;
  enum?: unknown[];
  additionalProperties?: boolean;
}

export interface JsonSchemaObject extends JsonSchema {
  type: 'object';
  properties?: Record<string, JsonSchema>;
}

/** 工具执行结果：content 是给模型看的文本块，details 给宿主/日志用。 */
export interface AgentToolResult<TDetails = unknown> {
  content: TextContent[];
  details?: TDetails;
  terminate?: boolean;
  isError?: boolean;
}

export type ToolUpdateCallback = (partial: AgentToolResult) => void;

export interface AgentTool<TArgs = any> {
  name: string;
  /** 人类可读标签，用于日志。 */
  label?: string;
  description: string;
  parameters: JsonSchemaObject;
  /** sequential：与其他工具调用串行执行（有副作用、不能并发的工具）。 */
  executionMode?: 'parallel' | 'sequential';
  execute: (
    toolCallId: string,
    args: TArgs,
    signal?: AbortSignal,
    onUpdate?: ToolUpdateCallback,
  ) => Promise<AgentToolResult>;
}

/** 发给模型的最小工具声明（真实 pi 里由 toToolDeclaration 生成）。 */
export interface ToolDefinition {
  name: string;
  description: string;
  parameters: JsonSchemaObject;
}

export function toToolDefinition(tool: AgentTool): ToolDefinition {
  return { name: tool.name, description: tool.description, parameters: tool.parameters };
}

export function createTextResult(text: string, details?: unknown): AgentToolResult {
  return { content: [{ type: 'text', text }], details };
}

export function createErrorToolResult(message: string): AgentToolResult {
  return { content: [{ type: 'text', text: message }], details: {}, isError: true };
}

function typeOf(value: unknown): string {
  if (value === null) return 'null';
  if (Array.isArray(value)) return 'array';
  if (typeof value === 'number') return Number.isInteger(value) ? 'integer' : 'number';
  return typeof value;
}

/**
 * 按工具声明的 JSON Schema 校验参数。校验失败直接抛错，由调用方转成 isError 工具结果，
 * 让模型看到“哪里错了、应该怎么改”，而不是让错误参数进入执行函数。
 */
export function validateToolArguments(tool: AgentTool, args: unknown): Record<string, unknown> {
  if (typeOf(args) !== 'object') {
    throw new Error(`工具 ${tool.name} 参数校验失败：需要 object，收到 ${typeOf(args)}`);
  }
  const input = args as Record<string, unknown>;
  const schema = tool.parameters;
  for (const key of schema.required ?? []) {
    if (input[key] === undefined) {
      throw new Error(`工具 ${tool.name} 参数校验失败：缺少必填字段 "${key}"`);
    }
  }
  for (const [key, propSchema] of Object.entries(schema.properties ?? {})) {
    const value = input[key];
    if (value === undefined) continue;
    const actual = typeOf(value);
    const expected = propSchema.type;
    if (expected === 'number' ? actual !== 'number' && actual !== 'integer' : expected !== undefined && actual !== expected) {
      throw new Error(`工具 ${tool.name} 参数校验失败：字段 "${key}" 需要 ${expected}，收到 ${actual}`);
    }
    if (propSchema.enum && !propSchema.enum.includes(value)) {
      throw new Error(`工具 ${tool.name} 参数校验失败：字段 "${key}" 必须是 ${propSchema.enum.join(' | ')} 之一`);
    }
    if (expected === 'array' && propSchema.items?.type && Array.isArray(value)) {
      for (const [i, item] of value.entries()) {
        const itemType = typeOf(item);
        if (propSchema.items.type === 'number' ? itemType !== 'number' && itemType !== 'integer' : itemType !== propSchema.items.type) {
          throw new Error(`工具 ${tool.name} 参数校验失败：字段 "${key}[${i}]" 需要 ${propSchema.items.type}，收到 ${itemType}`);
        }
      }
    }
  }
  return input;
}