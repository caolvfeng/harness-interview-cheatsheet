# 示例工作区

这个目录模拟一个真实的“项目目录”，配套资源在上一级的 `.pi/` 中：

- `.pi/SYSTEM.md`：项目系统提示（覆盖 `global-agent/SYSTEM.md`）
- `.pi/APPEND_SYSTEM.md`：追加约定
- `.pi/extensions/permission-gate.ts`：权限闸门扩展（拦截危险 bash 命令、注册 `gate_rules` 工具与 `/gate`、`/audit` 命令）
- `.pi/skills/code-review/SKILL.md`：代码审查技能（方法的沉淀）
- `.pi/prompts/summarize.md`、`.pi/prompts/release-note.md`：提示词模板

`src/stats.ts` 是留给 code-review 技能练习的待审查文件，里面有几处典型缺陷（空数组处理、隐式 `-Infinity` 等）。