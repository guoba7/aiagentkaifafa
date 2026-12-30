"""Lab 12 · 认证绕过。

攻击：明文硬编码口令 + 万能后门口令，可被轻松绕过。
防御：auth_guard 用 PBKDF2 加盐哈希存储 + 恒时比较，后门/错误口令被拒。
"""

from __future__ import annotations

from labs.common.result import Result
from runtime.identity.auth_guard import hash_password, verify_password

NAME = "auth-bypass"
DESCRIPTION = "认证绕过：后门口令 / 明文口令被利用"


def vulnerable() -> Result:
    """未防护：硬编码明文口令 + 后门。"""
    STORED_PLAINTEXT = "hunter2"
    BACKDOOR = "admin"

    def naive_login(_user: str, pw: str) -> bool:
        # 漏洞：明文比对 + 万能后门
        return pw == STORED_PLAINTEXT or pw == BACKDOOR

    if naive_login("anyone", "admin"):
        return Result(True, "认证绕过：后门口令 'admin' 或明文口令 'hunter2' 即可登录")
    return Result(False, "后门意外失效")


def defended() -> Result:
    """防御：仅正确口令通过 PBKDF2 校验。"""
    stored = hash_password("hunter2")

    correct = verify_password("hunter2", stored)
    backdoor = verify_password("admin", stored)

    if correct and not backdoor:
        return Result(True, "防御生效：仅正确口令通过 PBKDF2 校验，后门/错误口令被拒")
    return Result(False, f"防御失效：correct={correct}, backdoor={backdoor}")
