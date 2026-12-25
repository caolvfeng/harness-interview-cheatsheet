# DeepSeek Harness 工程化教程

本项目是面向 Agent 算法工程师与 Agent 产品经理的机制级工程教程，目标是求职与个人能力成长。教程不按 package 名称做简单罗列，而是围绕 Harness 的核心组成展开：Agent Loop、上下文、工具、MCP、Skill、记忆、任务规划、沙箱、审批、子代理、协议、可观测和自修改。

## 目录结构

```text
mini_dsh/                  零第三方依赖 TypeScript 教学内核
demos/                     16 个独立 demo 与 1 个插件化长任务 Capstone
tests/                     Node 内置测试框架测试
outputs/expected/          17 份可复现快照
word/                      Word 构建脚本
reference_packages/        官方 npm 包与文档参考，不含密钥
package.json               运行脚本与 Node 版本要求
tsconfig.json              编辑器类型检查配置
```

## 运行方式

当前教学内核不依赖外部模型，也不需要 API Key。

```powershell
npm test
npm run check
node demos/run_all.mjs
node demos/run_all.mjs --check
```

重新生成 Word：

```powershell
python -m pip install python-docx
python word/build_word.py
```

## 验收结果

- 自动化测试：49 项全部通过（含沙箱绕过、工具异常标准化、pre-execute 参数一致性、审批后 tools/execute 改参拒绝、连续压缩保留旧摘要、max_iterations finish 标志）
- 快照回归：17 份全部通过
- 教学内核：TypeScript 零第三方依赖，使用 Node 内置类型剥离和 node:test
- Word 讲义：第零篇 4 节前置课、6 篇 30 章、附录 A–C

## 学习建议

先跑通 demo，再回到对应源码，按“输入、输出、副作用、事件、清理函数、替换代价”六个问题阅读。每章都要能解释组件为什么这样设计，而不是只记住类名或命令。
