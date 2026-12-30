"""依赖漏洞审计。

实现流程：

    audit(requirements_text)
      ├─ parse_requirements()   解析 "name==version" / "name>=version"
      ├─ load_advisory_db()     内置 CVE 表（name → 受影响版本区间 → 描述）
      ├─ 逐依赖做版本区间比对（纯标准库实现的精简 semver 比较）
      └─ 输出 findings[]（含修复建议），供 CI 阻断

生产环境建议对接 OSV API（osv.dev）获取实时漏洞数据；本项目为离线可复现，
内置一份示例 CVE 表 + 可选 fetch_osv() 联网查询。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# 内置示例漏洞库（name → 受影响版本区间 → 描述/修复建议）
_ADVISORY_DB: dict[str, list[dict]] = {
    "requests": [
        {"lt": "2.31.0", "cve": "CVE-2023-32681",
         "desc": "代理头信息泄露，升级到 2.31.0+"},
    ],
    "urllib3": [
        {"lt": "1.26.18", "cve": "CVE-2023-45803",
         "desc": "重定向时 Authorization 头泄露，升级到 1.26.18+"},
    ],
    "log4j-core": [
        {"lt": "2.17.0", "cve": "CVE-2021-44228",
         "desc": "Log4Shell RCE，升级到 2.17.0+"},
    ],
    "pillow": [
        {"lt": "10.0.0", "cve": "CVE-2023-44271",
         "desc": "图像解析多个漏洞，升级到 10.0.0+"},
    ],
}


@dataclass
class DepFinding:
    name: str
    version: str
    cve: str
    desc: str


def _parse_version(v: str) -> tuple[int, ...]:
    """把版本字符串解析为可比较的元组。"""
    nums = re.findall(r"\d+", v)
    return tuple(int(n) for n in nums)


def _version_lt(a: str, b: str) -> bool:
    """a < b（精简 semver 比较，逐段比较数字）。"""
    return _parse_version(a) < _parse_version(b)


def parse_requirements(text: str) -> dict[str, str]:
    """解析 requirements.txt 风格的依赖清单，返回 name → version。"""
    deps: dict[str, str] = {}
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()  # 去注释
        if not line or line.startswith(("-e", "git+", "http")):
            continue
        # 支持 name==version / name>=version / name
        m = re.match(r"^([A-Za-z0-9_.-]+)\s*[=<>~!]+\s*([^\s]+)", line)
        if m:
            deps[m.group(1).lower()] = m.group(2)
        else:
            deps[line.lower()] = "0"  # 无版本约束
    return deps


def audit(requirements_text: str) -> list[DepFinding]:
    """审计依赖，返回已知漏洞清单。"""
    deps = parse_requirements(requirements_text)
    findings: list[DepFinding] = []
    for name, version in deps.items():
        for adv in _ADVISORY_DB.get(name, []):
            if _version_lt(version, adv["lt"]):
                findings.append(
                    DepFinding(name, version, adv["cve"], adv["desc"])
                )
    return findings


def fetch_osv(package: str, version: str) -> list[dict]:
    """（可选）联网查询 OSV 实时漏洞库。"""
    import urllib.request
    import json as _json

    query = {
        "package": {"name": package, "ecosystem": "PyPI"},
        "version": version,
    }
    req = urllib.request.Request(
        "https://api.osv.dev/v1/query",
        data=_json.dumps(query).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return _json.load(resp).get("vulns", [])
