"""框架自测：Result 契约、实验发现、判定规则、异常兜底与输出汇总。"""

from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from labs.common import harness
from labs.common.result import Result

TESTS_DIR = Path(__file__).resolve().parent


def make_spec(domain: str, module_name: str) -> harness.LabSpec:
    return harness.LabSpec(
        domain=domain,
        module_name=module_name,
        import_path="labs.{}.{}".format(domain, module_name),
        path=Path("{}.py".format(module_name)),
    )


def make_module(name, description, vulnerable, defended):
    return SimpleNamespace(
        NAME=name,
        DESCRIPTION=description,
        vulnerable=vulnerable,
        defended=defended,
    )


class ResultContractTests(unittest.TestCase):
    def test_ok_is_required_and_detail_defaults_to_empty(self):
        result = Result(True)
        self.assertTrue(result.ok)
        self.assertEqual(result.detail, "")

    def test_failure_detail_is_preserved(self):
        result = Result(False, "越界路径被拒绝")
        self.assertFalse(result.ok)
        self.assertEqual(result.detail, "越界路径被拒绝")


class DiscoveryTests(unittest.TestCase):
    def test_fixed_domain_order(self):
        self.assertEqual(
            harness.DOMAINS,
            (
                "system",
                "network",
                "application",
                "identity",
                "data",
                "monitoring",
                "supply_chain",
            ),
        )

    def test_discover_filters_and_orders(self):
        with tempfile.TemporaryDirectory(
            prefix="_discover_tmp_", dir=str(TESTS_DIR)
        ) as raw:
            root = Path(raw)
            relative_files = [
                "network/02_client.py",
                "system/02_path.py",
                "system/01_exec.py",
                "system/__init__.py",
                "application/01_cmd.py",
                "identity/01_rbac.py",
                "data/01_secret.py",
                "monitoring/01_audit.py",
                "supply_chain/01_deps.py",
                "unknown/99_ignored.py",
                "system/notes.txt",
            ]
            for relative in relative_files:
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("# test fixture\n", encoding="utf-8")

            nested = root / "system" / "nested" / "deep.py"
            nested.parent.mkdir(parents=True)
            nested.write_text("# test fixture\n", encoding="utf-8")

            specs = harness.discover_labs(root)

        self.assertEqual(
            [spec.import_path for spec in specs],
            [
                "labs.system.01_exec",
                "labs.system.02_path",
                "labs.network.02_client",
                "labs.application.01_cmd",
                "labs.identity.01_rbac",
                "labs.data.01_secret",
                "labs.monitoring.01_audit",
                "labs.supply_chain.01_deps",
            ],
        )

    def test_missing_directories_are_ignored(self):
        with tempfile.TemporaryDirectory(
            prefix="_discover_empty_", dir=str(TESTS_DIR)
        ) as raw:
            root = Path(raw)
            (root / "network").mkdir()
            self.assertEqual(harness.discover_labs(root), [])


class RunLabsTests(unittest.TestCase):
    def test_pass_requires_both_hooks_ok(self):
        specs = [
            make_spec("system", name)
            for name in ("pass", "def_fail", "vuln_fail", "both_fail")
        ]
        modules = {
            "labs.system.pass": make_module(
                "pass",
                "全部成立",
                lambda: Result(True, "攻击复现"),
                lambda: Result(True, "攻击被拦截"),
            ),
            "labs.system.def_fail": make_module(
                "def_fail",
                "防御失效",
                lambda: Result(True, "攻击复现"),
                lambda: Result(False, "攻击仍然成功"),
            ),
            "labs.system.vuln_fail": make_module(
                "vuln_fail",
                "攻击未复现",
                lambda: Result(False, "载荷无效"),
                lambda: Result(True, "攻击未发生"),
            ),
            "labs.system.both_fail": make_module(
                "both_fail",
                "两头都不成立",
                lambda: Result(False, "未复现"),
                lambda: Result(False, "未拦截"),
            ),
        }

        reports, skipped = harness.run_labs(specs, modules.__getitem__)

        self.assertEqual(skipped, [])
        self.assertEqual(
            [report.name for report in reports],
            ["pass", "def_fail", "vuln_fail", "both_fail"],
        )
        self.assertEqual(
            [report.passed for report in reports],
            [True, False, False, False],
        )

    def test_exceptions_and_wrong_return_types_become_failed_results(self):
        def explode():
            raise RuntimeError("靶机未启动")

        def timeout():
            raise TimeoutError("防御钩子超时")

        specs = [
            make_spec("system", "explode"),
            make_spec("system", "wrong_return"),
            make_spec("system", "def_boom"),
        ]
        modules = {
            "labs.system.explode": make_module(
                "explode",
                "漏洞钩子异常",
                explode,
                lambda: Result(True, "已拦截"),
            ),
            "labs.system.wrong_return": make_module(
                "wrong_return",
                "错误返回类型",
                lambda: "not-a-result",
                lambda: Result(True, "已拦截"),
            ),
            "labs.system.def_boom": make_module(
                "def_boom",
                "防御钩子异常",
                lambda: Result(True, "攻击复现"),
                timeout,
            ),
        }

        reports, skipped = harness.run_labs(specs, modules.__getitem__)

        self.assertEqual(skipped, [])
        self.assertFalse(reports[0].vuln.ok)
        self.assertIn("vulnerable() 异常", reports[0].vuln.detail)
        self.assertIn("RuntimeError: 靶机未启动", reports[0].vuln.detail)
        self.assertTrue(reports[0].defd.ok)
        self.assertFalse(reports[0].passed)

        self.assertFalse(reports[1].vuln.ok)
        self.assertIn("应返回 Result", reports[1].vuln.detail)
        self.assertIn("str", reports[1].vuln.detail)
        self.assertFalse(reports[1].passed)

        self.assertTrue(reports[2].vuln.ok)
        self.assertFalse(reports[2].defd.ok)
        self.assertIn("defended() 异常", reports[2].defd.detail)
        self.assertIn("TimeoutError: 防御钩子超时", reports[2].defd.detail)
        self.assertFalse(reports[2].passed)

    def test_import_failure_is_counted_as_failed_experiment(self):
        specs = [make_spec("system", "broken")]

        def failing_importer(module_path):
            raise ImportError("不存在: {}".format(module_path))

        reports, skipped = harness.run_labs(specs, failing_importer)

        self.assertEqual(skipped, [])
        self.assertEqual(len(reports), 1)
        self.assertEqual(reports[0].name, "broken")
        self.assertFalse(reports[0].passed)
        self.assertIn("导入失败", reports[0].vuln.detail)
        self.assertIn("ImportError", reports[0].vuln.detail)
        self.assertIn("labs.system.broken", reports[0].defd.detail)

    def test_modules_without_both_hooks_are_skipped(self):
        specs = [
            make_spec("system", "partial"),
            make_spec("system", "nothing"),
        ]
        modules = {
            "labs.system.partial": SimpleNamespace(
                vulnerable=lambda: Result(True)
            ),
            "labs.system.nothing": SimpleNamespace(NAME="nothing"),
        }

        reports, skipped = harness.run_labs(specs, modules.__getitem__)

        self.assertEqual(reports, [])
        self.assertEqual(len(skipped), 2)
        self.assertIn("defended()", skipped[0])
        self.assertIn("vulnerable()", skipped[1])
        self.assertIn("defended()", skipped[1])

    def test_missing_name_and_description_fall_back(self):
        specs = [make_spec("data", "nameless")]
        modules = {
            "labs.data.nameless": SimpleNamespace(
                vulnerable=lambda: Result(True),
                defended=lambda: Result(True),
            )
        }

        reports, _ = harness.run_labs(specs, modules.__getitem__)

        self.assertEqual(reports[0].name, "nameless")
        self.assertEqual(reports[0].description, "")
        self.assertTrue(reports[0].passed)


class ReportOutputTests(unittest.TestCase):
    @staticmethod
    def _sample_reports():
        return [
            harness.LabReport(
                spec=make_spec("system", "a"),
                name="01_pass",
                description="漏洞可复现且防御生效",
                vuln=Result(True, "读取到根目录之外的文件"),
                defd=Result(True, "路径越界被拒绝"),
            ),
            harness.LabReport(
                spec=make_spec("system", "b"),
                name="02_fail",
                description="防御失效",
                vuln=Result(True, "命令被执行"),
                defd=Result(False, "命令仍被执行"),
            ),
            harness.LabReport(
                spec=make_spec("system", "c"),
                name="03_baseline",
                description="攻击未复现",
                vuln=Result(False, "载荷无效"),
                defd=Result(True, "请求被拒绝"),
            ),
        ]

    def test_render_report_has_headers_evidence_and_summary(self):
        text = harness.render_report(self._sample_reports())
        lines = text.splitlines()

        for column in ("实验名", "漏洞复现", "防御生效", "结论", "描述"):
            self.assertIn(column, lines[0])
        self.assertIn("PASS", text)
        self.assertIn("FAIL", text)
        self.assertIn("读取到根目录之外的文件", text)
        self.assertIn("命令仍被执行", text)
        self.assertEqual(lines[-1], "结果：1/3 通过")

    def test_display_width_handles_full_width_and_combining(self):
        self.assertEqual(harness._display_width("abc"), 3)
        self.assertEqual(harness._display_width("中文"), 4)
        self.assertEqual(harness._display_width("e\u0301"), 1)

    def test_render_table_pads_full_width_cells(self):
        table = harness.render_table(
            [("甲", "PASS"), ("abcd", "FAIL")],
            headers=("名", "结论"),
        )
        lines = table.splitlines()
        # 第一列宽度为 4：宽字符“名”“甲”各占 2 列，需补 2 个空格，再加列间 2 个空格。
        self.assertTrue(lines[0].startswith("名    结论"))
        self.assertTrue(lines[2].startswith("甲    PASS"))
        self.assertTrue(lines[3].startswith("abcd  FAIL"))

    def test_empty_report_outputs_zero_summary(self):
        self.assertEqual(harness.render_report([]), "结果：0/0 通过")


class MainTests(unittest.TestCase):
    def test_main_without_experiments_returns_zero(self):
        stdout = io.StringIO()
        with mock.patch.object(harness, "discover_labs", return_value=[]):
            with redirect_stdout(stdout):
                exit_code = harness.main()

        self.assertEqual(exit_code, 0)
        self.assertEqual(stdout.getvalue().strip(), "结果：0/0 通过")

    def test_main_returns_failure_count_and_reports_skipped(self):
        reports = ReportOutputTests._sample_reports()
        stdout = io.StringIO()
        stderr = io.StringIO()
        with mock.patch.object(harness, "discover_labs", return_value=[]):
            with mock.patch.object(
                harness,
                "run_labs",
                return_value=(reports, ["labs.system.partial 缺少钩子"]),
            ):
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    exit_code = harness.main()

        self.assertEqual(exit_code, 2)
        self.assertEqual(
            stdout.getvalue().splitlines()[-1], "结果：1/3 通过"
        )
        self.assertIn("[跳过]", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
