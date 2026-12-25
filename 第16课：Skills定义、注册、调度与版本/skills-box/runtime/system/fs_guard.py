"""文件系统防护（路径穿越 / 软链攻击 / TOCTOU 防御）。

实现流程（规范化 → 软链解析 → 根目录约束）：

    is_safe_path(user_input, allowed_root)
      ├─ normalize()              消除 ../、.、多余斜杠、展开 ~、统一分隔符
      ├─ resolve_against_root()   os.path.realpath 同时消除软链与相对段
      └─ _is_subpath()            用 commonpath 判断最终真实路径是否仍在根内

关键点：
- 必须先规范化再校验，否则 `..%2f`、`%2e%2e` 等编码混淆可绕过。
- 软链要解析到最终目标：`/root/link -> /etc` 会让看似安全的路径指向敏感目录。
- 前缀判断不能用字符串 startswith（`/a/bc` 会误匹配 `/a/b`），必须用路径分量比较。
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class PathDecision:
    """文件系统访问决策结果。"""
    allowed: bool          # 是否放行
    resolved: str          # 规范化 + 软链解析后的真实绝对路径
    reason: str = ""       # 阻断原因（allowed=False 时给出）


def normalize(raw: str) -> str:
    """把用户输入统一成「干净的绝对路径」前的中间形态。

    - 展开 ~ 为用户主目录
    - 统一反斜杠为斜杠（兼容 Windows 风格输入）
    - 去除首尾空白
    """
    if not raw or not isinstance(raw, str):
        raise ValueError("path 必须是非空字符串")
    raw = raw.strip()
    raw = os.path.expanduser(raw)          # ~ → /Users/xxx
    raw = raw.replace("\\", "/")           # Windows 分隔符统一
    return raw


def resolve_against_root(raw: str, allowed_root: str) -> str:
    """把用户路径解析到 allowed_root 下的最终真实绝对路径。

    realpath 会同时完成两件事：消除 `..`/`.` 等相对段，以及解析所有符号链接。
    """
    # 若用户给的是绝对路径，去掉前导 / 使其相对化，强制约束在根内
    rel = raw.lstrip("/")
    # 拼接根目录后做 realpath：此时 ../ 会被抵消、软链会被解析成真实目标
    candidate = os.path.realpath(os.path.join(allowed_root, rel))
    return candidate


def _is_subpath(candidate: str, root: str) -> bool:
    """判断 candidate 是否仍位于 root 之内（含相等）。

    用 os.path.commonpath 而非字符串前缀比较，避免 /a/bc 误匹配 /a/b。
    """
    root_abs = os.path.realpath(root)
    try:
        common = os.path.commonpath([root_abs, candidate])
    except ValueError:
        # Windows 跨盘符等无法求公共路径的情况，直接拒绝
        return False
    return os.path.normpath(common) == os.path.normpath(root_abs)


def is_safe_path(user_input: str, allowed_root: str) -> PathDecision:
    """判断用户提供的路径是否安全（未逃出允许的根目录）。

    返回 PathDecision：allowed + 解析后的真实路径。
    """
    try:
        norm = normalize(user_input)
        resolved = resolve_against_root(norm, allowed_root)
    except (ValueError, OSError) as exc:
        return PathDecision(False, "", reason=f"路径解析失败: {exc}")

    if not _is_subpath(resolved, allowed_root):
        return PathDecision(
            False, resolved,
            reason=f"路径穿越被拦截: {user_input!r} 解析到根目录之外 {resolved!r}",
        )
    return PathDecision(True, resolved)


def safe_read(user_input: str, allowed_root: str) -> bytes | None:
    """安全读取文件：先经 is_safe_path 校验，通过后才真正 open。

    TOCTOU 说明：校验与读取之间理论上存在竞态窗口（攻击者换软链）。
    生产环境应配合 O_NOFOLLOW 或在打开后再次 fstat 校验 inode。
    """
    decision = is_safe_path(user_input, allowed_root)
    if not decision.allowed:
        return None
    with open(decision.resolved, "rb") as fh:
        return fh.read()
