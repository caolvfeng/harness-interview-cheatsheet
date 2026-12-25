# DeepSeek Harness 工程化教程

面向 Agent 算法工程师与 Agent 产品经理的机制级工程教程，围绕 Harness 的核心组成展开：Agent Loop、上下文、工具、MCP、Skill、记忆、任务规划、沙箱、审批、子代理、协议、可观测和自修改。

- 讲义：`DeepSeek_Harness_工程化教程_基于真实DSH与mini_dsh源码.md`（第零篇 4 节前置课 + 6 篇 30 章 + 附录 A–C）
- 基线：`@deepseek-ai/dsh` 0.3.0-rc.4 系列（不锁 commit）；教学内核零第三方依赖

## 目录结构

```text
mini_dsh/                 零第三方依赖 TypeScript 教学内核
demos/                    16 个独立 demo + 1 个插件化长任务 Capstone
tests/                    6 个测试文件（node:test）
outputs/expected/         17 份可复现快照
package.json / tsconfig.json
```

## 运行

环境：Node.js 22+（使用内置类型剥离，无需安装依赖，不需要 API Key）。

```powershell
npm run check        # = node demos/run_all.mjs --check，17 份快照
npm test             # = node --test tests/*.test.mjs，实测 49 项通过
node demos/run_all.mjs           # 跑全部 demo
node demos/run_all.mjs --write   # 确认输出变化合理后写入快照
```

## 验收结果

- 自动化测试：49 项全部通过（含沙箱绕过、工具异常标准化、pre-execute 参数一致性、审批后 tools/execute 改参拒绝、连续压缩保留旧摘要、max_iterations finish 标志）
- 快照回归：17 份全部通过
- 讲义覆盖：Agent Loop、上下文、工具、MCP、Skill、记忆、任务规划、沙箱、审批、子代理、协议、可观测、自修改

## 学习建议

先跑通 demo，再回到对应源码，按“输入、输出、副作用、事件、清理函数、替换代价”六个问题阅读。每章都要能解释组件为什么这样设计，而不是只记住类名或命令。