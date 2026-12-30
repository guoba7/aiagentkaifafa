"""供应链层离线依赖审计。

解析 ``requirements.txt`` 风格文本（支持注释、环境标记、``package[extras]``、
版本约束），并对照**内置离线教学规则表**检查已知示例漏洞版本。本模块不联网、
不调用 pip，也不访问任何外部漏洞数据库；规则表仅用于课堂演示，不是完整或
实时的漏洞情报。

判定规则：某条依赖的版本约束只要**允许**安装低于修复版本
（``fixed_version``）的版本，即发出告警。例如 ``requests==2.19.0``、
``requests<2.20.0``、``requests>=2.0`` 都会命中 ``requests`` 的
``CVE-2018-18074`` 规则（受影响版本 < 2.20.0）；``requests==2.20.0`` 或
``requests>=2.20.0`` 不会命中。未写版本约束的裸包名（如 ``requests``）不触发
已知漏洞版本告警（无法确定将安装的版本）。

支持的约束运算符：``==``、``>=``、``>``、``<=``、``<``、``~=``（以及忽略
``!=`` 的排除项）。无法解析的约束按“不命中”处理，避免崩溃；生产依赖审计应
使用 ``packaging`` 等完整 PEP 440 实现并接入可信漏洞库。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

__all__ = [
    "VulnerabilityRule",
    "Requirement",
    "AuditFinding",
    "VULNERABLE_RULES",
    "canonicalize_name",
    "parse_requirements",
    "specifier_allows_vulnerable",
    "audit_requirements",
]


@dataclass(frozen=True)
class VulnerabilityRule:
    """离线教学漏洞规则：版本低于 ``fixed_version`` 即视为受影响。"""

    package: str
    fixed_version: str
    advisory: str
    severity: str
    summary: str


@dataclass(frozen=True)
class Requirement:
    """从 requirements 文本解析出的一条依赖声明。"""

    name: str
    specifier: str
    raw: str


@dataclass(frozen=True)
class AuditFinding:
    """命中的已知漏洞版本告警。"""

    package: str
    specifier: str
    advisory: str
    severity: str
    fixed_version: str
    message: str


# 离线教学规则表：仅覆盖少数经典示例，刻意保持简单、可审计、无网络依赖。
VULNERABLE_RULES: Tuple[VulnerabilityRule, ...] = (
    VulnerabilityRule(
        package="requests",
        fixed_version="2.20.0",
        advisory="CVE-2018-18074",
        severity="high",
        summary="重定向到第三方主机时可能泄漏敏感请求头",
    ),
    VulnerabilityRule(
        package="pyyaml",
        fixed_version="5.4",
        advisory="CVE-2020-14343",
        severity="critical",
        summary="不安全的 YAML 反序列化可导致任意代码执行",
    ),
    VulnerabilityRule(
        package="jinja2",
        fixed_version="2.10.1",
        advisory="CVE-2019-10906",
        severity="high",
        summary="沙箱环境中可通过格式化接口绕过限制",
    ),
    VulnerabilityRule(
        package="urllib3",
        fixed_version="1.26.5",
        advisory="CVE-2021-33503",
        severity="high",
        summary="畸形 URL 可能触发正则灾难性回溯导致拒绝服务",
    ),
)

_CANONICAL_RE = re.compile(r"[-_.]+")
_REQUIREMENT_RE = re.compile(
    r"^([A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)"
    r"\s*(?:\[[^\]]*\])?\s*(.*)$"
)
_CLAUSE_RE = re.compile(r"^(===|==|~=|!=|>=|<=|>|<)\s*(\S+)$")
_VERSION_RE = re.compile(r"^v?(\d+(?:\.\d+)*)")

Version = Tuple[int, ...]


def canonicalize_name(name: str) -> str:
    """按 PEP 503 风格规范化包名：转小写并把连续 ``-_.`` 折叠为 ``-``。"""
    return _CANONICAL_RE.sub("-", name.strip()).lower()


def _strip_inline_comment(line: str) -> str:
    return re.sub(r"\s+#.*$", "", line).strip()


def parse_requirements(text: Any) -> List[Requirement]:
    """解析 requirements.txt 风格文本，跳过注释、空行与 pip 选项行。"""
    if not isinstance(text, str):
        return []

    requirements: List[Requirement] = []
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        line = _strip_inline_comment(stripped)
        if not line or line.startswith("-"):
            # 跳过 -r / -c / --index-url / -e 等选项行。
            continue

        # 去掉环境标记（; python_version < "3.10" 等）后再解析名称与版本约束。
        requirement_part = line.split(";", 1)[0].strip()
        if not requirement_part:
            continue

        match = _REQUIREMENT_RE.match(requirement_part)
        if not match:
            continue

        name = canonicalize_name(match.group(1))
        specifier = match.group(2).strip()
        if specifier.startswith("(") and specifier.endswith(")"):
            specifier = specifier[1:-1].strip()
        specifier = re.sub(r"\s+", " ", specifier)

        requirements.append(
            Requirement(name=name, specifier=specifier, raw=stripped)
        )
    return requirements


def _parse_version(text: str) -> Optional[Version]:
    if not isinstance(text, str):
        return None
    match = _VERSION_RE.match(text.strip())
    if not match:
        return None
    return tuple(int(part) for part in match.group(1).split("."))


def _compare_versions(left: Version, right: Version) -> int:
    width = max(len(left), len(right))
    left_padded = left + (0,) * (width - len(left))
    right_padded = right + (0,) * (width - len(right))
    if left_padded < right_padded:
        return -1
    if left_padded > right_padded:
        return 1
    return 0


def _specifier_interval(
    specifier: str,
) -> Optional[Tuple[Optional[Version], Optional[Version]]]:
    """把简单版本约束解析为上下界区间；无法解析或空区间返回 None。"""
    clauses = [part.strip() for part in specifier.split(",") if part.strip()]
    if not clauses:
        return None

    lower: Optional[Version] = None
    lower_inclusive = False
    upper: Optional[Version] = None
    upper_inclusive = False

    def update_lower(version: Version, inclusive: bool) -> None:
        nonlocal lower, lower_inclusive
        if lower is None:
            lower, lower_inclusive = version, inclusive
            return
        comparison = _compare_versions(version, lower)
        if comparison > 0:
            lower, lower_inclusive = version, inclusive
        elif comparison == 0:
            lower_inclusive = lower_inclusive and inclusive

    def update_upper(version: Version, inclusive: bool) -> None:
        nonlocal upper, upper_inclusive
        if upper is None:
            upper, upper_inclusive = version, inclusive
            return
        comparison = _compare_versions(version, upper)
        if comparison < 0:
            upper, upper_inclusive = version, inclusive
        elif comparison == 0:
            upper_inclusive = upper_inclusive and inclusive

    for clause in clauses:
        match = _CLAUSE_RE.match(clause)
        if not match:
            return None
        operator, raw_version = match.group(1), match.group(2)
        version = _parse_version(raw_version)
        if version is None:
            return None

        if operator in ("==", "==="):
            update_lower(version, True)
            update_upper(version, True)
        elif operator == ">=":
            update_lower(version, True)
        elif operator == ">":
            update_lower(version, False)
        elif operator == "<=":
            update_upper(version, True)
        elif operator == "<":
            update_upper(version, False)
        elif operator == "~=":
            if len(version) < 2:
                return None
            prefix = version[:-1]
            next_prefix = prefix[:-1] + (prefix[-1] + 1,)
            update_lower(version, True)
            update_upper(next_prefix, False)
        elif operator == "!=":
            # 排除单个版本不改变上下界；仍按剩余约束判断是否存在受影响版本。
            continue

    if lower is not None and upper is not None:
        comparison = _compare_versions(lower, upper)
        if comparison > 0:
            return None
        if comparison == 0 and not (lower_inclusive and upper_inclusive):
            return None

    return lower, upper


def specifier_allows_vulnerable(specifier: str, fixed_version: str) -> bool:
    """版本约束允许某个低于 ``fixed_version`` 的版本时返回 True。"""
    if not isinstance(specifier, str) or not specifier.strip():
        return False
    fixed = _parse_version(fixed_version)
    if fixed is None:
        return False

    interval = _specifier_interval(specifier)
    if interval is None:
        return False
    lower, _upper = interval

    if lower is None:
        return True
    return _compare_versions(lower, fixed) < 0


def audit_requirements(text: Any) -> List[AuditFinding]:
    """按离线规则表审计 requirements 文本，返回命中的告警列表。"""
    rules_by_package: Dict[str, List[VulnerabilityRule]] = {}
    for rule in VULNERABLE_RULES:
        rules_by_package.setdefault(rule.package, []).append(rule)

    findings: List[AuditFinding] = []
    for requirement in parse_requirements(text):
        for rule in rules_by_package.get(requirement.name, ()):
            if not specifier_allows_vulnerable(
                requirement.specifier, rule.fixed_version
            ):
                continue
            display = (requirement.name + requirement.specifier).strip()
            findings.append(
                AuditFinding(
                    package=requirement.name,
                    specifier=requirement.specifier,
                    advisory=rule.advisory,
                    severity=rule.severity,
                    fixed_version=rule.fixed_version,
                    message=(
                        "{} 命中离线教学漏洞规则 {}（受影响版本 < {}，"
                        "修复版本 {}）：{}"
                    ).format(
                        display,
                        rule.advisory,
                        rule.fixed_version,
                        rule.fixed_version,
                        rule.summary,
                    ),
                )
            )
    return findings
