"""实验框架：自动发现并驱动全部 16 个实验室。

约定（每个 lab 模块需导出）：
    NAME        实验名称
    DESCRIPTION 一句话描述
    vulnerable() -> Result   未防护靶机：攻击应成功（ok=True 表示漏洞复现）
    defended()   -> Result   加载防御：攻击应被拦截（ok=True 表示防御生效）

运行：
    python3 -m labs.common.harness
"""

from __future__ import annotations

import importlib
import pathlib

from labs.common.result import Result

DOMAINS = (
    "system",
    "network",
    "application",
    "identity",
    "data",
    "monitoring",
    "supply_chain",
)


def discover() -> list:
    """扫描 labs/<domain>/ 下所有 lab 模块并导入。"""
    labs_root = pathlib.Path(__file__).resolve().parent.parent
    modules = []
    for domain in DOMAINS:
        domain_dir = labs_root / domain
        if not domain_dir.is_dir():
            continue
        for py in sorted(domain_dir.glob("*.py")):
            if py.name == "__init__.py":
                continue
            mod_name = f"labs.{domain}.{py.stem}"
            modules.append(importlib.import_module(mod_name))
    return modules


def _call(fn) -> Result:
    """安全调用 lab 的 vulnerable/defended，异常转成失败结果。"""
    try:
        r = fn()
        if not isinstance(r, Result):
            return Result(False, "返回值不是 Result")
        return r
    except Exception as exc:  # noqa: BLE001 - 实验框架需兜底
        return Result(False, f"异常: {exc.__class__.__name__}: {exc}")


def run_all() -> int:
    """运行全部实验室，打印结果表。返回失败的实验数。"""
    modules = discover()
    rows = []
    failed = 0

    for m in modules:
        if not (hasattr(m, "vulnerable") and hasattr(m, "defended")):
            continue
        name = getattr(m, "NAME", m.__name__)
        vuln = _call(m.vulnerable)
        defd = _call(m.defended)

        # PASS 条件：漏洞被复现（vuln.ok）且防御生效（defd.ok）
        passed = vuln.ok and defd.ok
        if not passed:
            failed += 1

        rows.append((name, vuln.ok, defd.ok, passed,
                     getattr(m, "DESCRIPTION", ""), vuln.detail, defd.detail))

    # 打印结果表
    print(f"\n{'实验':<22}{'漏洞复现':<10}{'防御生效':<10}{'结论':<8}描述")
    print("-" * 100)
    for name, v, d, passed, desc, vdetail, ddetail in rows:
        mark = "PASS" if passed else "FAIL"
        print(f"{name:<22}{'是' if v else '否':<10}{'是' if d else '否':<10}"
              f"{mark:<8}{desc}")
        if not passed:
            if not v:
                print(f"    [漏洞阶段] {vdetail}")
            if not d:
                print(f"    [防御阶段] {ddetail}")

    total = len(rows)
    print("-" * 100)
    print(f"结果：{total - failed}/{total} 通过")
    return failed


if __name__ == "__main__":
    raise SystemExit(run_all())
