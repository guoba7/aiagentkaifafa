# 01 · 系统安全

> 对应实现：`runtime/system/`（`fs_guard.py`、`caps_guard.py`、`sandbox_runner.py`、
> `seccomp/default.json`、`seatbelt/default.sb`）
> 对应实验：`labs/system/`（路径穿越、软链攻击、提权）

## 1. 威胁模型

系统层的攻击者目标通常是：**突破进程边界，读取/篡改宿主文件，或提升到更高权限**。
典型手法：

- **路径穿越（Path Traversal）**：用 `../`、绝对路径、编码混淆访问根目录之外的文件。
- **符号链接攻击（Symlink Attack）**：让一个看似安全的路径指向敏感文件（`/etc/passwd`）。
- **TOCTOU（Time-of-check to time-of-use）**：校验与使用之间有时间窗，攻击者用软链换掉目标。
- **提权 / 沙箱逃逸**：滥用过高权限、危险系统调用（`ptrace`、`mount`、`chmod` 等）逃出隔离。

## 2. 防御原理

### 2.1 进程隔离
- Linux：`namespace`（PID/mount/net/…）+ `cgroup`（资源限制）
- macOS：`sandbox-exec` + Seatbelt profile（声明式允许/拒绝文件、网络、IPC）
- 关键：隔离后进程看到的是**受限的世界**，不是真实宿主的全貌。

### 2.2 文件系统防护（fs_guard）
核心是「**根目录约束 + 规范化 + 软链解析**」三步：

```
用户输入路径
  → realpath 规范化（消除 ../、.、多余斜杠）
  → 解析软链，得到最终真实路径
  → 判断最终路径是否仍在允许根目录内（前缀匹配，注意 /a/bc 不能匹配 /a/b）
```

### 2.3 系统调用过滤（seccomp）
- 默认拒绝，只放行进程正常运行所需的最小系统调用集合（白名单）。
- `seccomp/default.json` 是一份 Docker 可加载的 seccomp profile，`syscalls` 列表即白名单。
- macOS 侧等价物是 Seatbelt 的 `(deny default)` 能力。

### 2.4 最小权限（caps_guard）
- 进程不应以 root 全权运行；只授予完成任务所需的**能力**（如仅 `NET_BIND_SERVICE`）。
- 提权实验演示：root 全权进程 vs 收敛后进程在「写系统文件」上的差异。

## 3. 实现流程讲解

`fs_guard.py` 的核心函数调用链：

```
is_safe_path(user_input, allowed_root)
  │
  ├─ normalize(user_input)      # 展开 ~、统一分隔符、strip
  ├─ resolve_against_root()     # 拼接根目录 + os.path.realpath 消除 ../ 与软链
  └─ _is_subpath()              # 用 os.path.commonpath 判断是否仍在根内
```

`caps_guard.py` 用一个 `Capability` 集合描述进程权限，`least_privilege()` 返回收敛后的权限，
`can(perm)` 做能力校验——lab 用它对比「root 全权」与「仅只读」的行为差异。

## 4. 上手

```bash
# 语法校验 seccomp profile（有 docker 时）
docker run --rm --security-opt seccomp=runtime/system/seccomp/default.json \
  --security-opt no-new-privileges alpine true

# 语法校验 Seatbelt profile（macOS）
sandbox-exec -p "$(cat runtime/system/seatbelt/default.sb)" /bin/true
```

详细攻击与拦截见 `labs/system/` 三个实验室。
