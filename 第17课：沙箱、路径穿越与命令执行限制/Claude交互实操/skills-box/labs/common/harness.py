"""skills-box 实验编排器（harness）。

自动发现 ``labs/<domain>/`` 下除 ``__init__.py`` 外的所有 ``.py`` 模块，按固定
安全域顺序导入；对同时提供 ``vulnerable()`` 与 ``defended()`` 的模块分别调用，
输出对齐表格，并以失败实验数作为进程退出码。

运行::

    python3 -m labs.common.harness

模块约定::

    NAME = "01_path_traversal"
    DESCRIPTION = "一句话描述实验目标"

    def vulnerable() -> Result: ...
    def defended() -> Result: ...

判定规则：只有 ``vuln.ok and defd.ok`` 才计为 PASS。任一钩子抛出异常或返回
非 ``Result`` 对象时，按 ``Result(False, ...)`` 兜底；模块导入失败也按一条
失败实验记录，避免损坏的实验被静默忽略。缺少任一钩子的模块不计入统计，并在
标准错误输出提示。
"""

from __future__ import annotations

import importlib
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, List, Optional, Sequence, Tuple

from .result import Result

# 固定安全域顺序：发现与执行都严格按此顺序进行。
DOMAINS: Tuple[str, ...] = (
    "system",
    "network",
    "application",
    "identity",
    "data",
    "monitoring",
    "supply_chain",
)

LABS_DIR = Path(__file__).resolve().parent.parent
TABLE_HEADERS: Tuple[str, ...] = ("实验名", "漏洞复现", "防御生效", "结论", "描述")

Importer = Callable[[str], Any]


@dataclass(frozen=True)
class LabSpec:
    """已发现的一个实验模块。"""

    domain: str
    module_name: str
    import_path: str
    path: Path


@dataclass
class LabReport:
    """一个实验模块的完整评测结果。"""

    spec: LabSpec
    name: str
    description: str
    vuln: Result
    defd: Result

    @property
    def passed(self) -> bool:
        """仅当漏洞复现成功且防御生效时通过。"""
        return bool(self.vuln.ok and self.defd.ok)


def discover_labs(labs_dir: Optional[Path] = None) -> List[LabSpec]:
    """按固定安全域顺序、域内按文件名排序发现实验模块。"""
    root = Path(labs_dir) if labs_dir is not None else LABS_DIR
    discovered: List[LabSpec] = []
    for domain in DOMAINS:
        domain_dir = root / domain
        if not domain_dir.is_dir():
            continue
        for path in sorted(domain_dir.iterdir(), key=lambda item: item.name):
            if (
                path.is_file()
                and path.suffix == ".py"
                and path.name != "__init__.py"
            ):
                discovered.append(
                    LabSpec(
                        domain=domain,
                        module_name=path.stem,
                        import_path="labs.{}.{}".format(domain, path.stem),
                        path=path,
                    )
                )
    return discovered


def _format_exception(exc: BaseException) -> str:
    name = type(exc).__name__
    message = str(exc).strip()
    return "{}: {}".format(name, message) if message else name


def _safe_call(hook: Callable[[], Result], hook_name: str) -> Result:
    """调用实验钩子；异常与错误返回类型统一兜底为 Result(False, ...)。"""
    try:
        result = hook()
    except Exception as exc:  # 单个实验失败不应拖垮整个 harness
        return Result(
            False,
            "{}() 异常：{}".format(hook_name, _format_exception(exc)),
        )
    if not isinstance(result, Result):
        return Result(
            False,
            "{}() 应返回 Result，实际返回 {}".format(
                hook_name, type(result).__name__
            ),
        )
    return result


def _evaluate_module(spec: LabSpec, module: Any) -> LabReport:
    raw_name = getattr(module, "NAME", spec.module_name)
    if isinstance(raw_name, str) and raw_name.strip():
        name = raw_name.strip()
    else:
        name = spec.module_name

    raw_description = getattr(module, "DESCRIPTION", "")
    description = (
        raw_description.strip()
        if isinstance(raw_description, str)
        else str(raw_description)
    )

    return LabReport(
        spec=spec,
        name=name,
        description=description,
        vuln=_safe_call(module.vulnerable, "vulnerable"),
        defd=_safe_call(module.defended, "defended"),
    )


def run_labs(
    specs: Sequence[LabSpec],
    importer: Importer = importlib.import_module,
) -> Tuple[List[LabReport], List[str]]:
    """导入并执行实验，返回 ``(评测报告, 跳过提示)``。"""
    reports: List[LabReport] = []
    skipped: List[str] = []

    for spec in specs:
        try:
            module = importer(spec.import_path)
        except Exception as exc:
            reason = "导入失败：{}".format(_format_exception(exc))
            reports.append(
                LabReport(
                    spec=spec,
                    name=spec.module_name,
                    description="模块导入失败",
                    vuln=Result(False, reason),
                    defd=Result(False, reason),
                )
            )
            continue

        vulnerable = getattr(module, "vulnerable", None)
        defended = getattr(module, "defended", None)
        if not (callable(vulnerable) and callable(defended)):
            missing = []
            if not callable(vulnerable):
                missing.append("vulnerable()")
            if not callable(defended):
                missing.append("defended()")
            skipped.append(
                "{} 缺少 {}，未计入统计".format(
                    spec.import_path, "、".join(missing)
                )
            )
            continue

        reports.append(_evaluate_module(spec, module))

    return reports, skipped


def _one_line(value: object) -> str:
    """把单元格内容压成单行，避免破坏表格对齐。"""
    return " ".join(str(value).split())


def _display_width(text: str) -> int:
    """按终端显示宽度计算：全角/宽字符计 2，组合字符计 0。"""
    width = 0
    for char in text:
        if unicodedata.combining(char):
            continue
        width += 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
    return width


def _status_cell(
    ok: object, ok_text: str, fail_text: str, detail: str
) -> str:
    label = ok_text if ok else fail_text
    evidence = _one_line(detail)
    return "{}（{}）".format(label, evidence) if evidence else label


def build_rows(reports: Sequence[LabReport]) -> List[Tuple[str, ...]]:
    """把评测报告转换为表格行：实验名、漏洞复现、防御生效、结论、描述。"""
    rows: List[Tuple[str, ...]] = []
    for report in reports:
        rows.append(
            (
                _one_line(report.name) or report.spec.module_name,
                _status_cell(report.vuln.ok, "成功", "失败", report.vuln.detail),
                _status_cell(report.defd.ok, "生效", "失效", report.defd.detail),
                "PASS" if report.passed else "FAIL",
                _one_line(report.description) or "-",
            )
        )
    return rows


def render_table(
    rows: Sequence[Sequence[str]],
    headers: Sequence[str] = TABLE_HEADERS,
) -> str:
    """渲染按显示宽度对齐的纯文本表格。"""
    all_rows = [list(headers)] + [list(row) for row in rows]
    widths = [
        max(_display_width(row[index]) for row in all_rows)
        for index in range(len(headers))
    ]

    def format_row(row: Sequence[str]) -> str:
        cells = [
            cell + " " * (widths[index] - _display_width(cell))
            for index, cell in enumerate(row)
        ]
        return "  ".join(cells).rstrip()

    lines = [
        format_row(headers),
        "  ".join("-" * width for width in widths),
    ]
    lines.extend(format_row(row) for row in rows)
    return "\n".join(lines)


def render_report(reports: Sequence[LabReport]) -> str:
    """生成完整输出：有实验时先打印表格，末尾始终打印汇总行。"""
    lines: List[str] = []
    if reports:
        lines.append(render_table(build_rows(reports)))
        lines.append("")
    passed = sum(1 for report in reports if report.passed)
    lines.append("结果：{}/{} 通过".format(passed, len(reports)))
    return "\n".join(lines)


def main() -> int:
    """发现、执行并打印全部实验；返回失败实验数作为进程退出码。"""
    specs = discover_labs()
    reports, skipped = run_labs(specs)
    for message in skipped:
        print("[跳过] {}".format(message), file=sys.stderr)
    print(render_report(reports))
    passed = sum(1 for report in reports if report.passed)
    return len(reports) - passed


if __name__ == "__main__":
    sys.exit(main())
