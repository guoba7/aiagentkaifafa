"""系统层最小权限能力守卫（capability guard）。

模型非常简单：

- **能力（capability）**：主体可以请求执行的原子动作，例如 ``read_fs``、
  ``exec``、``net_bind``、``chown``、``sudo``。
- **主体（subject）**：发起动作的身份名称，例如 ``sandbox``、``runner``。
- **策略（policy）**：``subject -> 显式授权的动作集合`` 的白名单映射。

判定函数 ``least_privilege(subject, action)`` 采用**默认拒绝**：只有主体存在
且动作被策略显式列入该主体的授权集合时才返回 ``True``；未知主体、未知动作、
空集合或空字符串一律返回 ``False``。默认策略不会把 ``chown``、``sudo`` 等
提权能力授予任何主体，用于演示拒绝 ``sudo`` / 权限提升。
"""

from __future__ import annotations

from types import MappingProxyType
from typing import FrozenSet, Iterable, Mapping, Optional

__all__ = [
    "CAPABILITIES",
    "PRIVILEGED_CAPABILITIES",
    "DEFAULT_POLICY",
    "least_privilege",
]

# 本项目定义的最小权限能力全集。
CAPABILITIES: FrozenSet[str] = frozenset(
    {
        "read_fs",   # 读取沙箱根目录内的文件
        "write_fs",  # 写入沙箱根目录内的文件
        "exec",      # 执行白名单内的本地命令
        "net_bind",  # 绑定网络端口（本课程仅允许 127.0.0.1）
        "chown",     # 修改文件属主
        "sudo",      # 提权执行
    }
)

# 需要额外审查的高权限能力。
PRIVILEGED_CAPABILITIES: FrozenSet[str] = frozenset({"net_bind", "chown", "sudo"})

# 不可变的默认白名单策略。注意：没有任何主体被默认授予 chown 或 sudo。
DEFAULT_POLICY: Mapping[str, FrozenSet[str]] = MappingProxyType(
    {
        "guest": frozenset(),
        "sandbox": frozenset({"read_fs"}),
        "runner": frozenset({"read_fs", "exec"}),
        "service": frozenset({"read_fs", "write_fs", "net_bind"}),
    }
)


def least_privilege(
    subject: str,
    action: str,
    policy: Optional[Mapping[str, Iterable[str]]] = None,
) -> bool:
    """判断 ``subject`` 是否被显式授权执行 ``action``。

    默认使用 ``DEFAULT_POLICY``，也可以通过 ``policy`` 传入自定义白名单，
    便于实验演示“显式授权才放行”。匹配区分大小写且要求完全相等；没有通配符、
    没有前缀匹配，也不会因为 ``action`` 属于 ``CAPABILITIES`` 就自动放行。
    """
    if not isinstance(subject, str) or not isinstance(action, str):
        return False
    if not subject or not action:
        return False

    grants = DEFAULT_POLICY if policy is None else policy
    try:
        allowed = grants.get(subject)
    except AttributeError:
        # 传入的对象不是映射，按默认拒绝处理。
        return False
    if not allowed:
        return False

    # 允许策略值写成单个字符串，但按“一个能力”处理，避免子串匹配绕过。
    if isinstance(allowed, str):
        allowed_set = {allowed}
    else:
        try:
            allowed_set = set(allowed)
        except TypeError:
            return False

    return action in allowed_set
