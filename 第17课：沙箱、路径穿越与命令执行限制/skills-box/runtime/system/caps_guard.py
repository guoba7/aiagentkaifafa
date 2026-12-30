"""最小权限 / 能力（Capability）收敛。

实现流程：

    进程初始权限集合
      → least_privilege() 收敛到最小集合
      → can(perm) 在每次敏感操作前做能力校验

理念：
- 默认拒绝（deny-by-default）：未显式授予的能力一律视为没有。
- 最小权限：进程只获得完成任务所需的最小能力，降低被攻破后的横向移动面。
- 本模块是「能力模型」的纯逻辑实现，与底层载体无关：
  Linux 对应 capabilities(7)，macOS 对应 Seatbelt 授权，Docker 对应 --cap-drop。
"""

from __future__ import annotations

from typing import Iterable


# 能力枚举（语义化，与具体 OS 解耦）
READ_FS = "read_fs"            # 读文件
WRITE_FS = "write_fs"          # 写文件
EXEC = "exec"                  # 执行进程
NET_BIND = "net_bind"          # 绑定端口
NET_CONNECT = "net_connect"    # 出站连接
CHOWN = "chown"                # 修改文件属主
PTRACE = "ptrace"              # 调试/注入其它进程
MOUNT = "mount"                # 挂载文件系统


class Principal:
    """一个运行主体（进程）及其持有的能力集合。

    allowed: 该主体当前被授予的能力集合（白名单语义）。
    """

    def __init__(self, name: str, allowed: Iterable[str]) -> None:
        self.name = name
        self._allowed = frozenset(allowed)

    def can(self, perm: str) -> bool:
        """校验是否具备某项能力——所有敏感操作前必须先问这里。"""
        return perm in self._allowed

    def permissions(self) -> frozenset:
        return self._allowed

    def __repr__(self) -> str:  # pragma: no cover - 便于调试输出
        return f"Principal({self.name!r}, caps={sorted(self._allowed)})"


def root_principal() -> Principal:
    """root 全权主体——反例：持有全部能力，被攻破即失守。"""
    return Principal(
        "root",
        [READ_FS, WRITE_FS, EXEC, NET_BIND, NET_CONNECT, CHOWN, PTRACE, MOUNT],
    )


def least_privilege(required: Iterable[str]) -> Principal:
    """按「最小权限」原则构造主体：只授予完成任务所需的能力。"""
    return Principal("least-privileged", set(required))


def check(principal: Principal, perm: str) -> bool:
    """能力校验入口：不具备则返回 False 并说明原因。"""
    return principal.can(perm)
