"""验证执行边界，不需要 pytest 或外部服务。"""
import unittest
from dataclasses import replace
from planning_runtime import *


class RuntimeTests(unittest.TestCase):
    def test_normal_result_scope_and_money(self):
        e = Engine(); self.assertEqual(e.run()["status"], "SUCCEEDED")
        self.assertEqual(e.records["analyze"].output["total_cents"], 64700)
        self.assertEqual(e.records["analyze"].output["source_ids"], ["S-101", "S-102", "S-103"])

    def test_missing_dependency(self):
        p = make_plan(); p[1] = replace(p[1], deps=("absent",))
        with self.assertRaisesRegex(ValueError, "MISSING_DEPENDENCY"): validate_plan(p)

    def test_duplicate_id(self):
        p = make_plan(); p[1] = replace(p[1], id="read")
        with self.assertRaisesRegex(ValueError, "DUPLICATE"): validate_plan(p)

    def test_unknown_tool(self):
        p = make_plan(); p[-1] = replace(p[-1], tool="send_email")
        with self.assertRaisesRegex(ValueError, "TOOL_NOT_ALLOWED"): validate_plan(p)

    def test_weakened_criterion(self):
        p = make_plan(); p[-1] = replace(p[-1], success="anything")
        with self.assertRaisesRegex(ValueError, "INVALID_STEP_CONTRACT"): validate_plan(p)

    def test_unverified_literal(self):
        p = make_plan(); p[-1] = replace(p[-1], deps=(), args={"stats": {"total_cents": 1}})
        with self.assertRaisesRegex(ValueError, "VERIFIED_REFERENCE_REQUIRED"): validate_plan(p)

    def test_skip_quality(self):
        p = make_plan(); p[2] = replace(p[2], deps=("read",), args={"table": {"$ref": "read"}})
        with self.assertRaisesRegex(ValueError, "UPSTREAM_CONTRACT_MISMATCH"): validate_plan(p)

    def test_changed_goal(self):
        p = make_plan(); p[0] = replace(p[0], args={"period": "2026-08"})
        with self.assertRaisesRegex(ValueError, "GOAL_CHANGED"): validate_plan(p)

    def test_reference_and_edge_disagree(self):
        p = make_plan(); p[2] = replace(p[2], args={"table": {"$ref": "read"}})
        with self.assertRaisesRegex(ValueError, "REFERENCE_DEPENDENCY_MISMATCH"): validate_plan(p)

    def test_repeated_call_stops_before_second_dispatch(self):
        p = make_plan(); p.insert(1, replace(p[0], id="read_again"))
        e = Engine(p); self.assertEqual(e.run()["status"], "REPEAT_BLOCKED")
        self.assertEqual(e.calls, 1)

    def test_permission_denied_no_downstream(self):
        e = Engine(auth=Auth(permissions=frozenset()))
        self.assertEqual(e.run()["status"], "STOPPED")
        self.assertEqual(e.records["read"].error, "PERMISSION_DENIED")
        self.assertNotIn("analyze", e.records)

    def test_empty_rows_are_valid(self):
        e = Engine(auth=Auth(tenant_id="empty")); e.run()
        self.assertEqual(e.status, "SUCCEEDED")
        self.assertEqual(e.records["analyze"].output["order_count"], 0)

    def test_timeout_does_not_invent_summary(self):
        e = Engine(faults={"read_table": "timeout"}); e.run()
        self.assertEqual(e.status, "NEEDS_REPLAN")
        self.assertNotIn("summary", e.records)

    def test_wrong_fact_is_rejected(self):
        e = Engine(faults={"generate_summary": "wrong_total"}); e.run()
        self.assertEqual(e.records["summary"].state, "FAILED")
        self.assertIsNone(e.records["summary"].output)

    def test_tail_repair_preserves_verified_work(self):
        e = Engine(faults={"generate_summary": "wrong_total"}); e.run()
        old = deepcopy(e.records); old_deadline = e.deadline
        fallback_summary(e); e.run()
        self.assertEqual(e.status, "SUCCEEDED")
        for sid in ("read", "quality", "analyze"): self.assertEqual(e.records[sid], old[sid])
        self.assertEqual(e.calls, 5); self.assertEqual(e.deadline, old_deadline)

    def test_outside_patch_is_rejected_and_counted(self):
        e = Engine(faults={"generate_summary": "wrong_total"}); e.run()
        with self.assertRaisesRegex(ValueError, "PATCH_OUTSIDE"): e.replan({"read": make_plan()[0]})
        self.assertEqual(e.replans, 1); self.assertEqual(e.revision, 1)

    def test_no_budget_reset(self):
        e = Engine(max_calls=4, faults={"generate_summary": "wrong_total"}); e.run()
        fallback_summary(e)
        self.assertEqual(e.status, "BUDGET_EXHAUSTED"); self.assertEqual(e.calls, 4)

    def test_only_one_replan(self):
        e = Engine(faults={"generate_summary": "wrong_total", "render_summary": "wrong_total"})
        e.run(); fallback_summary(e); e.run()
        self.assertEqual(e.status, "NEEDS_REPLAN")
        fallback_summary(e); self.assertEqual(e.status, "BUDGET_EXHAUSTED")

    def test_clock_boundary(self):
        now = [0.0]; e = Engine(clock=lambda: now[0], wall_seconds=1)
        now[0] = 1.0; self.assertEqual(e.run()["status"], "BUDGET_EXHAUSTED")
        self.assertEqual(e.calls, 0)

    def test_dependency_impact(self):
        p = make_plan()
        self.assertEqual(descendants(p, "quality"), {"quality", "analyze", "summary"})
        self.assertEqual(descendants(p, "summary"), {"summary"})

    def test_run_twice_does_not_execute_twice(self):
        e = Engine(); e.run(); before = e.calls; e.run(); self.assertEqual(e.calls, before)

    def test_bool_is_not_quantity(self):
        e = Engine(); e.run(); t = deepcopy(e.records["read"].output); t["rows"][0]["qty"] = True
        self.assertFalse(table_valid(t, e.goal, e.auth))


if __name__ == "__main__":
    unittest.main(verbosity=2)
