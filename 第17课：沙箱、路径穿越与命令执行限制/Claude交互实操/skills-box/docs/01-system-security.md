# 01 · 系统安全

系统层直接面对文件系统、进程与操作系统接口，是沙箱边界、路径穿越与命令执行限制的落点。本域实验室位于 `labs/system/`，防护原语位于 `runtime/system/`。

## 1. 威胁模型

- **路径穿越**：输入包含 `../`、URL 编码形式或绝对路径，诱导程序读写根目录之外的文件。
- **软链逃逸**：根目录内的符号链接指向外部文件，仅做字符串前缀判断会被绕过。
- **命令执行滥用**：把不可信输入拼进命令，或让进程执行超出任务需要的程序与权限。
- **权限提升**：普通主体请求 `sudo`、`chown` 等提权能力，或因默认策略缺失而越权成功。
- **配置漂移**：沙箱 profile、防火墙或 seccomp 规则被误加载、过度授权或未经审查修改。

保护对象包括：受控根目录内的文件、进程可执行的动作、内核隔离配置以及审计记录。

## 2. 防御原理

### 2.1 路径边界：`runtime/system/fs_guard.py`

`normalize` 用 `os.path.realpath` 解析 `..` 与软链；`resolve_against_root` 与 `safe_read` 用 `os.path.realpath + os.path.commonpath` 校验解析后的真实路径是否仍位于 `root` 内。越界返回 `None`，URL 编码逐层探测同样拒绝，正常文件仍可读。

### 2.2 最小权限能力：`runtime/system/caps_guard.py`

`least_privilege(subject, action)` 采用默认拒绝：只有主体存在且动作被 `DEFAULT_POLICY` 显式列入白名单才放行。默认策略不向任何主体授予 `sudo` / `chown`，用最小能力集合演示拒绝提权。

### 2.3 只生成不加载：`runtime/system/sandbox_runner.py`

`build_profile` 生成默认拒绝的 SBPL 风格文本，`build_sandbox_exec_command` 只拼接 argv，`build_pfctl_syntax_check_command` 只生成 `pfctl -nf` 语法校验命令，`build_seccomp_profile` 只返回示意 JSON。模块不导入 `subprocess`，不主动加载 `sandbox-exec`、`pfctl` 或 `seccomp`。

### 2.4 规则素材：Seatbelt 与 seccomp

- `runtime/system/seatbelt/default.sb`：`(version 1)`、`(deny default)`，仅允许基础 process/ipc 与只读系统库，唯一可写 `/tmp/sandbox`，显式 `(deny network*)` 并拒绝 `sudo`/`su`/`doas`、系统目录写入与 `sysctl-write`。
- `runtime/system/seccomp/default.json`：`defaultAction=SCMP_ACT_ERRNO`、`defaultErrnoRet=1`，`archMap` 覆盖 x86_64/aarch64；常规只读/进程/网络调用以 `SCMP_ACT_ALLOW` 白名单放行，`ptrace`/`mount`/`reboot`/`init_module`/`bpf` 等显式 `SCMP_ACT_ERRNO`。

## 3. 实现流程讲解

1. **入口识别**：把请求中的路径、命令、主体动作都视为不可信输入。
2. **路径规范化与边界校验**：调用 `fs_guard.safe_read` 或 `resolve_against_root`，先 realpath 再 commonpath；越界直接返回 `None`，不进入 `open`。
3. **能力与命令校验**：`caps_guard.least_privilege` 校验动作是否在显式白名单；命令走 `input_guard`（见 03 篇）并避免 shell 解释。
4. **沙箱规则生成与人工审查**：需要沙箱素材时只调用 `sandbox_runner` 生成文本/argv，规则文件仅作阅读与语法参考，绝不由实验自动加载。
5. **实验闭环**：`labs/system/path_traversal.py`、`symlink.py` 演示 `vulnerable()` 越界读取成功，`defended()` 被 `fs_guard` 拦截；`privilege_escalation.py` 演示朴素放行与 `caps_guard` 默认拒绝的对比。

## 4. 上手

```bash
# 路径边界：越界返回 None，根内路径返回规范化绝对路径
python3 -c "from runtime.system import fs_guard; print(fs_guard.resolve_against_root('../../etc/passwd', 'runtime'))"

# 能力守卫：默认拒绝未知主体/sudo，显式白名单 read_fs 放行
python3 -c "from runtime.system import caps_guard; print(caps_guard.least_privilege('sandbox', 'read_fs'), caps_guard.least_privilege('sandbox', 'sudo'))"

# 查看沙箱命令生成边界说明（不会执行任何外部命令）
python3 -c "from runtime.system import sandbox_runner; print(sandbox_runner.BOUNDARY_NOTICE)"

# seccomp 规则文件仅做 JSON 合法性检查
python3 -m json.tool runtime/system/seccomp/default.json >/dev/null && echo SECCOMP_JSON_OK

# 相关单元测试
python3 -m unittest tests.test_guards.FsGuardTests tests.test_guards.CapsGuardTests tests.test_identity_monitoring_supply.SandboxRunnerTests -v
```
