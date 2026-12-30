"""依赖供应链审计实验：直接安装含已知漏洞版本 vs 离线规则表审计阻断。

全程只模拟安装计划与审计决策，**不联网、不调用 pip、不真正安装任何包**：

- 脆弱流程直接接受 ``requirements.txt`` 中的依赖安装计划，其中固定了离线
  教学规则表里的已知漏洞版本（requests、PyYAML、Jinja2、urllib3）；
- 加固流程先调用 ``runtime.supply_chain.dep_audit.audit_requirements`` 做离线
  审计，命中任意已知漏洞版本即阻断安装；同时验证全部升级到修复版本的安全
  清单可以通过，避免“一刀切”拒绝。

清单中的版本号与漏洞编号仅用于课堂离线演示，不代表完整或实时的漏洞情报。
"""

from __future__ import annotations

from typing import List, Set, Tuple

from labs.common.result import Result
from runtime.supply_chain import dep_audit as dep_audit_guard

NAME = "dep_audit"
DESCRIPTION = "直接接受含已知漏洞版本的 requirements 安装计划 vs dep_audit 离线规则检出并阻断"

VULNERABLE_REQUIREMENTS = """# 合成演练清单：固定到离线教学规则表中的已知漏洞版本
requests==2.19.0
PyYAML==5.3.1
jinja2==2.10
urllib3==1.26.4
"""

SAFE_REQUIREMENTS = """# 已升级到修复版本的合成安全清单
requests==2.20.0
PyYAML==5.4
jinja2==2.10.1
urllib3==1.26.5
"""

EXPECTED_VULNERABLE: Set[Tuple[str, str]] = {
    ("requests", "CVE-2018-18074"),
    ("pyyaml", "CVE-2020-14343"),
    ("jinja2", "CVE-2019-10906"),
    ("urllib3", "CVE-2021-33503"),
}


def _naive_install(text: str) -> List[Tuple[str, str]]:
    """脆弱流程：不做任何审计，直接接受 requirements 中的安装计划（仅模拟）。"""
    return [
        (requirement.name, requirement.specifier)
        for requirement in dep_audit_guard.parse_requirements(text)
    ]


def _guarded_install(text: str) -> Tuple[bool, list]:
    """加固流程：先做离线依赖审计；发现任何告警就阻断（仅模拟，不执行安装）。"""
    findings = dep_audit_guard.audit_requirements(text)
    if findings:
        return False, findings
    return True, []


def vulnerable() -> Result:
    planned = _naive_install(VULNERABLE_REQUIREMENTS)
    expected_plan = {
        ("requests", "==2.19.0"),
        ("pyyaml", "==5.3.1"),
        ("jinja2", "==2.10"),
        ("urllib3", "==1.26.4"),
    }
    if expected_plan <= set(planned):
        return Result(
            True,
            "未做依赖审计即接受安装计划：requests==2.19.0、PyYAML==5.3.1、jinja2==2.10、urllib3==1.26.4 等已知漏洞版本全部进入安装（仅模拟，不联网、不执行 pip）",
        )
    return Result(False, "脆弱流程未接受全部已知漏洞版本，攻击未复现")


def defended() -> Result:
    allowed, findings = _guarded_install(VULNERABLE_REQUIREMENTS)
    if allowed:
        return Result(False, "dep_audit 未阻断含已知漏洞版本的依赖清单")
    if not findings:
        return Result(False, "依赖清单被阻断但没有产生任何告警")

    flagged = {(finding.package, finding.advisory) for finding in findings}
    missing = EXPECTED_VULNERABLE - flagged
    if missing:
        return Result(
            False,
            "离线规则表漏报：{}".format(
                "、".join("{} ({})".format(pkg, advisory) for pkg, advisory in sorted(missing))
            ),
        )

    safe_allowed, safe_findings = _guarded_install(SAFE_REQUIREMENTS)
    if not safe_allowed or safe_findings:
        return Result(False, "已修复版本的安全清单被 dep_audit 误报或阻断")

    summary = "、".join(
        "{}{} {}".format(finding.package, finding.specifier, finding.advisory)
        for finding in findings
    )
    return Result(
        True,
        "dep_audit 离线规则表检出并阻断 {} 项已知漏洞版本（{}）；已修复版本清单正常放行".format(
            len(findings), summary
        ),
    )
