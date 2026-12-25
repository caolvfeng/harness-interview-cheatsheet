# 第 13 节 · 七样本横向素材


<!-- ===== PI Agent ===== -->
## 13. 执行环境与沙箱

- **Shell / PTY / 文件系统**：bash 工具走 `node:child_process` 的 `exec`（非 PTY），`cwd` 为 workspace，`timeout` 默认 30000 ms，`maxBuffer` 1MB，`windowsHide:true`；文件类工具用 `node:fs/promises`，全部限制在 workspace 内。（第15章 15.1）
- **沙箱后端 / 档位（如 Seatbelt、Landlock、三档权限…）**：教学无独立沙箱后端、无权限档位；路径边界由 `resolveInWorkspace` 解析相对路径，以 `..` 开头或是绝对路径即抛「路径越界」。真实 PI 有项目信任（`trust-manager.ts`：首次在某目录运行询问是否信任该项目及其配置）与沙箱环境变量（`bash-executor.ts`），在受限环境中运行 bash。（第15章 15.1、第25章 25.2）
- **路径边界 / 网络策略**：教学未实现网络隔离策略；越界路径在文件工具与 bash 工作区层面拒绝。（第15章 15.1）
- **它是否做沙箱（不做也要写清）**：mini_pi 不做系统级沙箱，只做工作区路径限制 + 工具调用拦截 + 输出检查三层；执行环境隔离（第四层）在教学中留作扩展方向。（第25章 25.2）


<!-- ===== DeepAgents ===== -->
## 13. 执行环境与沙箱

- Shell / PTY / 文件系统：教程内置工具集无 shell/execute 类工具；文件系统由后端抽象：`MemoryBackend`（内存字典）、`DiskBackend`（本地目录）、`CompositeBackend`（前缀路由）（第6、7章）。
- 沙箱后端 / 档位（Seatbelt、Landlock、三档权限…）：教程未实现任何沙箱后端或权限档位；0.7.37 文件权限 action 只有 `read`、`write` 两种 operation，没有按「目录外访问」单列的规则类型（第8、28章）。
- 路径边界 / 网络策略：`DiskBackend._resolve` 先 `normalize_path` 规范化，再 `(root_dir / rel).resolve()`，检查 `target == root_dir` 或 `root_dir in target.parents`，否则抛 `PermissionError("path escapes root")`；真实 `FilesystemBackend` 配置含 `root_dir`、`virtual_mode`，并处理符号链接、二进制、行号读取等（第7章）。网络策略：教程未涉及。
- 它是否做沙箱（不做也要写清）：DeepAgents 本身不做容器级沙箱；权限规则是交互护栏，真正隔离靠容器、低权限账号、工作区外只读挂载兜底（第8章）。


<!-- ===== DSH / Cordis ===== -->
## 13. 执行环境与沙箱

- **Shell / PTY / 文件系统**：
  - Shell：`ShellService` 独占型调度，`setProvider` 已有 provider 抛 `Shell Provider 已存在，请先卸载旧 Provider`，返回 disposer 按名字清空；`getProviderName()`；`execute(command)` 无 provider 抛 `尚未注册 Shell Provider`（shell.ts，第 4 章 / 第 12 章）。
  - 教学执行器 `VirtualShellProvider`（name `virtual-shell`）基于 VirtualFS，按空格切命令，只支持 `pwd`（stdout `/workspace`）、`echo`、`ls`、`cat`；未知命令返回 `exitCode 127` 与 stderr `命令不存在：${binary}`；不解析引号、管道与重定向（shell.ts，第 12 章）。
  - PTY：`TerminalService` 用 `Map<string, string[]>` 保存逐行输入，`open/write/read`；write 无会话抛 `终端不存在：${id}`；不代表真实伪终端（第 12 章）。
  - 文件系统：`VirtualFS`（fs.ts，第 11 章）内存 Map，`FileRecord { path, content, modifiedAt }`；read/write/delete 先过沙箱断言；`list(prefix = '/')` 只按 `path.startsWith(prefix)` 过滤；初始文件 `/workspace/README.md`（content `# mini_dsh workspace`）。
- **沙箱后端 / 档位（如 Seatbelt、Landlock、三档权限…）**：三档 `SandboxMode`（types.ts / sandbox.ts，第 13 章）：`read-only`（禁止写入）、`workspace-write`（只允许写工作区）、`danger-full-access`（放开路径限制）。构造默认 `mode = 'workspace-write'`、`workspaceRoot = '/workspace'`，root 经 `posix.resolve` 规范化。
- **路径边界 / 网络策略**：`normalize` 要求绝对路径（否则抛 `非法路径：${path}`），再 `posix.resolve`；`isInsideWorkspace` 用 `posix.relative(root, target)` 判断，相对路径不以 `..` 开头且非绝对路径才放行；`assertRead` 只做规范化；`assertWrite` 按模式拒绝。本版已修复早期 `startsWith(root)` 绕过：`/workspace-other/a`、`/workspace/../etc/passwd` 被拒，`/workspace/sub/../a` 规范化为 `/workspace/a` 放行。未覆盖符号链接（realpath）解析与大小写不敏感文件系统；教程未涉及网络策略（第 13 章）。
- **它是否做沙箱**：教学版**只做策略层**约束经过它的组件；子进程自己写文件、Shell 里执行 `rm` 拦不住，真实隔离必须靠 OS 级隔离（教程点名 bwrap / Landlock / 容器）（第 13 章）。`list(prefix)` 当前未做读权限检查，属教学简化，生产应在枚举接口复用读权限检查（第 11 章自测题）。


<!-- ===== OpenCode ===== -->
## 13. 执行环境与沙箱

- Shell / PTY / 文件系统：`ShellService.run` 超时竞速（`timeoutMs` 兜底默认 10000ms；shell 工具入参 `timeoutMs ?? 5000`）；超时返回 `timedOut` 与退出码 **124**，非零退出带 exit code 与 stderr；`PtySession` 逐行 `write` 记录 `$ <line>` transcript。`VirtualFS` 路径归一化，`cwd=/project`；worktree 复制到 `/worktrees/<name>`（第19、20章）。
- 沙箱后端 / 档位（如 Seatbelt、Landlock、三档权限…）：**不做 OS 沙箱**。真实 SECURITY.md 立场相同：OpenCode 不是沙箱，请勿在不可信环境运行；企业版靠 managed policy 与外部隔离缓解（第18章「不做沙箱的安全模型：风险与缓解」）。
- 路径边界 / 网络策略：教学内核无路径硬边界（demo_18 默认规则下 `write ../../etc/evil.txt` 落到工作区外成功）；`external_directory` 是控制工作目录之外路径的特殊 action。联网由 `websearch` 开关与 provider 配置决定；教学 webfetch/websearch 返回教学占位文本。
- 虚拟执行器与 PTY：`createVirtualExecutor` 内置 `pwd/echo/ls/cat/sleep` 解析，未知命令返回 `command not found: <cmd>` 退出码 **127**；`shellHandlers`（extra 命令表）按完整命令名优先于内置解析。`ShellRequest` 字段 `{command, cwd, timeoutMs, shell, env}`；`shell.create.before` hook 可在执行器前改写这些字段。`PtySession` 逐行 `write`，buffer 记 `$ <line>` 与输出，`transcript()` 拼回完整终端记录；PTY 与一次性命令是两种使用形态（第19章 workspace.ts）。
- 编辑工具失败语义与 LSP 回路：`applyEdit` 0 匹配报错「未找到目标文本」；>1 匹配且未声明 replaceAll 拒绝写入（「匹配到 2 处，需要更多上下文或 replaceAll」）。patch 语法为 `*** Begin Patch / *** Add File: <path> / *** Update File: <path> / *** Delete File: <path> / *** End Patch`，update 段逐行减号替换加号，上下文行必须存在；新增行无减号则追加。`FakeLsp.diagnose(fs, path?)` 按规则扫文件给出诊断，形成「编辑 → 诊断 → 再编辑」反馈回路；worktree `create(name, from='/project')` 复制源目录下文件到 `/worktrees/<name>`，`remove` 整树删除（第20章 workspace.ts、demo_20）。
- 它是否做沙箱（不做也要写清）：明确不做。权限规则与审批是交互护栏而非 OS 隔离；插件/hook 运行在主进程与 OpenCode 同权限；真正隔离要外层兜底：容器/虚拟机、专用低权限账号、网络出口控制、工作区外设只读、API key 以环境变量托管（第18章三条企业落地建议）。


<!-- ===== DeerFlow ===== -->
## 13. 执行环境与沙箱

- **Shell / PTY / 文件系统**：真实 `CommandScope`：`token/cancelled/cleaned/lock/processes`；`check()` 抛 `CommandScopeCancelled`；`CommandScopes`；`command_owner` ContextVar，ENV `DEERFLOW_COMMAND_OWNER`；取消的排队命令不能占锁等他者 IO（第 14 章）。mini `VirtualShell` 命令白名单 `{pwd, echo, ls, cat, mkdir, write, wc, grep, rm, cd, head}`；`FORBIDDEN_TOKENS=; | 反引号 $( &> 2>`；退出码 0 成功、1 越界/文件/用法错误、127 未知命令、2 解析错误；`execute` timeout 默认 5.0s；支持 `&&` 串联、`>>` 重定向；`ShellSecurityError`（第 14 章）。
- **沙箱后端 / 档位**：真实 `SandboxProvider` 能力字段 `uses_thread_data_mounts、supports_instance_recovery、needs_upload_permission_adjustment、supports_isolated_bash、supports_agent_skill_isolation、supports_lazy_agent_skill_isolation、supports_skill_view_pinning、require_isolated_skill_scope、can_preserve_skill_view`；后端档位本地/Docker/AIO（第 13、30 章）。生命周期：`acquire`（抽象，返 ID）、`acquire_async(asyncio.to_thread)`、`acquire_instance/report_failure/release_instance`、`sync_agent_skills`（bind-mount no-op）、`get、get_scoped`。`SandboxLeaseManager` 键 `(user_id, thread_id)`；`RLock + AcquireSerializer`；`_async_acquires` 在途分组共享创建；绑定/实例返回/失败记录分存（第 13 章）。
  - mini `LocalVirtualSandboxProvider`：`max_active` 类默认 8（demo_13 设 2，AppConfig 口径 4——两处口径不一致，见第 21 节）；`acquire` 复用 refcount++；满员 `SandboxCapacityError`；`release` 归零→`released=True`；`/mnt/skills` 只读，写入 `SandboxPathError`；`SandboxLease` `lease_id=lease-0001`（第 13 章）。
- **路径边界 / 网络策略**：`VirtualPathMapper`：physical_base `.deer-flow/threads/<thread_id>/user-data`；MOUNT_ROOTS 校验；越界 `SandboxPathError`；`to_physical` 分 `user-data/skills/home` 三支；挂载根 `/mnt/user-data/{workspace,uploads,outputs}`、`/mnt/skills`、`/home/user`（第 9、13、附录 D.2 题 11）。真实路径模式：`_SEGMENT_BOUNDARY (?=/|$|[^\w./-])`；`PATH_START_BOUNDARY` 左视后 `[\w.~-]`；尾部终止符 `"\"';&|<>():,`；已知假阴性：短选项紧贴值（`-o/data/x`）不识别，要求空格或 `=`（第 14 章）。网络策略教程未给具体档位；真实边界为容器/虚拟机隔离 + 最小化挂载 + 无网络/受限网络 + 资源限额，语法检查只是第一道（附录 D.2 题 12）。
- **它是否做沙箱**：真实做 Provider 抽象 + 租约 + 虚拟路径 + 命令/作用域管理；mini 用内存字典文件系统 + 白名单 shell 复刻契约，不提供真实隔离（第 13、14、31 章）。


<!-- ===== Codex CLI ===== -->
## 13. 执行环境与沙箱

- Shell / PTY / 文件系统：
  - 教学 `VirtualShell.run` 按 sessionId 共享 cwd 与历史；内置命令 pwd / cd / ls / cat / echo / mkdir / touch / rm / grep / wc / sleep / curl；复合命令按 `; && ||` 拆分，`&&` 短路；写操作被拒退出码 1，curl 被拒退出码 7（网络不可达惯例）；教学 `||` 按顺序执行（简化，第 15 章）。
  - 文件系统为 VirtualFS（教学虚拟文件系统），不写真实磁盘。
  - 真实进程侧：`unified_exec/mod.rs:119` `TerminalSession`（进程号与环境标识）、`:148` `ProcessStore` 进程表；教学用 sessions 映射保存会话 cwd / 历史，对应持久会话语义（第 15 章）。
- 沙箱后端 / 档位（Seatbelt、Landlock、三档权限…）：
  - 三档：read-only（无可写根、网络 none）；workspace-write（可写根 /workspace、/tmp，网络 restricted）；danger-full-access（根 /、网络 full、allowedAll=true）。
  - 路径判定：先归一化（折 `..`、统一斜杠）再逐根前缀包含；`checkRead` 宽松放行 /etc、/usr、/bin、/lib、/tmp、/proc（第 17 章）。
  - 三后端：macOS=Seatbelt SBPL S-表达式（deny default + file-read* + 逐根 file-write* subpath）；Linux=bwrap bind mount argv + Landlock；Windows=受限令牌 + AppContainer + ACL。
  - 真实锚点：`sandboxing/src/manager.rs:53` `get_platform_sandbox(target_os)`、`:91` `SandboxCommand`；`seatbelt.rs:64` include_str、`:417` 读写类别、`:433` subpath；`bwrap.rs:31` 程序名、`:98` 探针 argv（`--unshare-user / --unshare-net / --ro-bind / /`）；`linux.rs:154` LegacyLandlock、`:347` `--use-legacy-landlock`；`windows.rs:39` WindowsToken、`:51` prepare（第 17 章）。
- 路径边界 / 网络策略：
  - 网络档位 full / none / restricted；restricted 白名单 + 拒绝清单，Deny 优先（None < Allow < Deny，`network-policy-types/lib.rs:38 / :41 / :89`）。
  - 教学 `*.example.com` 只匹配一级子域、不匹配 apex；真实另支持 `**.domain`（裸域 + 子域）、`?` 单字节通配、IP 字面量（`domain_matcher.rs:35 / :36 / :37 / :60`）。
  - 代理留痕 seq / host / allowed / reason；真实代理另做 MITM、凭证注入、AWS SigV4、JWT、请求取消（第 18 章）。
- 它是否做沙箱（不做也要写清）：做，OS 级强制隔离。教学简化为 `checkWrite / checkRead` 路径判定 + 三平台策略描述；对照 OpenCode 明确不做 OS 沙箱（第 29、30 章）。


<!-- ===== Hermes Agent ===== -->
## 13. 执行环境与沙箱

- **Shell / PTY / 文件系统**：终端工具编排可插拔后端；本地后端直接在本机进程树跑命令，工作目录可配置，环境变量以本机 `os.environ` 为底叠加调用方传入项；真实另有本地 Python 路径注入、本地密钥交接、本地环境策略等加厚件。（第 19 章 19.3）
- **沙箱后端 / 档位**：
  - 真实 `_ENV_BUILDERS` 内建 7 个：`local、docker、modal、daytona、vercel_sandbox、ssh、device`；**`singularity` 不在内建表，属插件目录注册后端**。mini `BACKENDS` 教学清单 = `("local","docker","ssh","daytona","modal","singularity","vercel_sandbox")`。（第 19 章 19.1、第 21 节冲突 7）
  - `LocalBackend` `isolated=False`：不做文件系统、网络或进程隔离，命令能读到本机一切可读文件，安全靠审批与工具策略兜底。（第 19 章 19.3）
  - 容器替身 `FakeContainerBackend` `isolated=True`：工作目录固定 `/workspace`；环境变量只透传白名单（替身 `HERMES_ENV、TZ`），未名单内变量丢弃并记 `dropped`；挂载 `host:/data → /workspace/data`。真实 Docker 后端加厚件含挂载守卫、挂载归属检查、出口策略、文件同步。（第 19 章 19.3）
- **路径边界 / 网络策略**：
  - 文件工具 `FileTool._resolve` 先 `resolve()` 归一化再比对根目录，越界 `PermissionError("路径越界")`；读不到返回 `{ok:False, error:"文件不存在"}`。（第 20 章 20.1）
  - 浏览器 `BrowserSupervisor.is_allowed` 只放行 `https://` 与 `http://`，`file:///etc/passwd` 一类本地文件直接拦；区分 `blocked:True`（策略拒绝）与 `blocked:False`（页面不存在）。（第 20 章 20.2）
- **它是否做沙箱（不做也要写清）**：审批层不提供沙箱；隔离下沉到可插拔执行后端，profile 隔离只限制单 HERMES_HOME 爆炸半径。云沙箱持久化文件系统 ≠ 存活进程（跨重建/空闲回收/退出不保证长驻进程）。（第 25 章 25.6、第 19 章）
- **代码执行（PTC）**：Programmatic Tool Calling：脚本经 RPC 调 Hermes 工具，仅 stdout 回填；本地内核 `code_kernel.py`（Unix 套接字，Windows 回环 TCP）、远端 `code_kernel_remote.py`。（第 20 章 20.3）
