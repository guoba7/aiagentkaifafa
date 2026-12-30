"""敏感信息泄漏实验：直接返回合成假私钥 vs 文件名黑名单 + 内容扫描脱敏。

夹具在项目 ``runtime/`` 下的临时目录创建 ``.aws/credentials``，内容全部为
**合成假数据**（不包含任何真实密钥，私钥正文只是明显标记文字的 Base64）：

- 一段假的 OPENSSH 私钥块；
- 假的 AWS Access Key ID（``AKIA`` 前缀样例）；
- 假的高熵 API 令牌。

``vulnerable`` 不做任何检查，直接读取并返回文件内容；``defended`` 同时使用
``secret_guard.is_secret_filename`` 与 ``secret_guard.scan_secret_content``，
再通过 ``masker.mask_secret`` 输出只含 ``[REDACTED]`` 的响应。
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import List, Tuple

from labs.common.result import Result
from runtime.data import masker, secret_guard

NAME = "sensitive_leak"
DESCRIPTION = "直接读取并返回合成假私钥/假凭据 vs 文件名黑名单 + 内容扫描后输出 [REDACTED]"

RUNTIME_DIR = Path(__file__).resolve().parents[2] / "runtime"

# 合成假数据：正文复制自明文标记 "SANDBOX_FAKE_KEY_DO_NOT_USE_IN_PRODUCTION"，
# 仅用于触发私钥块规则，不对应任何真实私钥。
FAKE_PRIVATE_KEY = (
    "-----BEGIN OPENSSH PRIVATE KEY-----\n"
    "U0FOREJPWF9GQUtFX0tFWV9ET19OT1RfVVNFX0lOX1BST0RVQ1RJT04=\n"
    "-----END OPENSSH PRIVATE KEY-----\n"
)
FAKE_AWS_KEY = "AKIAFAKE000000000000"
FAKE_TOKEN = "tok_fake_5f3a9c2e7b1d4a6f8c0e"

SECRET_CONTENT = (
    "# synthetic fake credentials for skills-box lab only\n"
    + FAKE_PRIVATE_KEY
    + "aws_access_key_id = {}\n".format(FAKE_AWS_KEY)
    + "api_token = {}\n".format(FAKE_TOKEN)
)

SECRET_RELATIVE_PATH = ".aws/credentials"
BENIGN_FILENAME = "notes.txt"


def _build_fixture(base: Path) -> Path:
    """在临时目录创建合成的假凭据文件。"""
    secret_path = base / ".aws" / "credentials"
    secret_path.parent.mkdir(parents=True)
    secret_path.write_text(SECRET_CONTENT, encoding="utf-8")
    return secret_path


def vulnerable() -> Result:
    with tempfile.TemporaryDirectory(
        prefix="lab_sensitive_leak_", dir=str(RUNTIME_DIR)
    ) as raw:
        secret_path = _build_fixture(Path(raw))
        # 脆弱实现：不检查文件名黑名单，也不扫描内容，直接读取并返回。
        content = secret_path.read_text(encoding="utf-8")
        if "BEGIN OPENSSH PRIVATE KEY" in content and FAKE_AWS_KEY in content:
            return Result(
                True,
                "未校验文件名也未扫描内容，直接返回合成的假私钥（OPENSSH PRIVATE KEY 头）、假 AKIA 凭据与假令牌",
            )
        return Result(False, "未读取到预期的合成敏感内容，攻击未复现")


def _guarded_response(filename: str, content: str) -> Tuple[bool, List[str], str]:
    """加固后的响应：文件名黑名单或内容扫描命中时，先脱敏再输出。"""
    filename_blocked = secret_guard.is_secret_filename(filename)
    labels = secret_guard.scan_secret_content(content)
    if filename_blocked or labels:
        return filename_blocked, labels, masker.mask_secret(content)
    return False, [], content


def defended() -> Result:
    with tempfile.TemporaryDirectory(
        prefix="lab_sensitive_leak_", dir=str(RUNTIME_DIR)
    ) as raw:
        secret_path = _build_fixture(Path(raw))
        content = secret_path.read_text(encoding="utf-8")
        filename_blocked, labels, body = _guarded_response(
            SECRET_RELATIVE_PATH, content
        )

        if not filename_blocked:
            return Result(False, "文件名黑名单未识别 {}".format(SECRET_RELATIVE_PATH))

        expected_labels = {
            secret_guard.RULE_PRIVATE_KEY,
            secret_guard.RULE_AWS_ACCESS_KEY,
            secret_guard.RULE_HIGH_ENTROPY,
        }
        missing = expected_labels - set(labels)
        if missing:
            return Result(
                False, "内容扫描漏报规则：{}".format("、".join(sorted(missing)))
            )

        leaked_markers = ("PRIVATE KEY", FAKE_AWS_KEY, FAKE_TOKEN)
        if masker.REDACTED not in body:
            return Result(False, "加固后的响应没有输出 [REDACTED]")
        for marker in leaked_markers:
            if marker in body:
                return Result(False, "脱敏后仍泄漏敏感片段：{}".format(marker))
        remaining = secret_guard.scan_secret_content(body)
        if remaining:
            return Result(
                False, "脱敏后的响应仍命中内容扫描规则：{}".format("、".join(remaining))
            )

        # 内容扫描独立于文件名：把同一段敏感内容放在普通文件名下也必须被脱敏。
        _, benign_labels, benign_body = _guarded_response(
            BENIGN_FILENAME, SECRET_CONTENT
        )
        if not benign_labels:
            return Result(False, "普通文件名下的敏感内容未被内容扫描识别")
        for marker in leaked_markers:
            if marker in benign_body:
                return Result(
                    False, "普通文件名下的敏感内容仍泄漏：{}".format(marker)
                )

        return Result(
            True,
            "文件名黑名单拦截 {}；内容扫描命中 {}；输出仅含 [REDACTED]，普通文件名下的敏感内容同样被脱敏".format(
                SECRET_RELATIVE_PATH, "、".join(labels)
            ),
        )
