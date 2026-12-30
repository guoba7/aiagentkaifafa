"""Lab 16 · 依赖漏洞审计。

攻击：引入带已知 CVE 的旧版本依赖。
防御：dep_audit.audit 解析依赖清单并与漏洞库比对，输出修复建议。
"""

from __future__ import annotations

from labs.common.result import Result
from runtime.supply_chain.dep_audit import audit

NAME = "dep-audit"
DESCRIPTION = "依赖漏洞审计：检出已知 CVE 依赖"

VULN_REQS = "requests==2.28.0\nurllib3==1.26.10\nlog4j-core==2.14.1\npillow==9.5.0\n"


def vulnerable() -> Result:
    """未防护：含漏洞版本的依赖被直接部署。"""
    return Result(
        True,
        f"依赖清单含已知漏洞版本却未被审计：{VULN_REQS.strip()!r}",
    )


def defended() -> Result:
    """防御：审计检出全部漏洞。"""
    findings = audit(VULN_REQS)
    if findings:
        detail = "; ".join(f"{f.name}@{f.version} {f.cve}" for f in findings)
        return Result(
            True, f"防御生效：审计发现 {len(findings)} 个漏洞 → {detail}"
        )
    return Result(False, "审计未发现漏洞")
