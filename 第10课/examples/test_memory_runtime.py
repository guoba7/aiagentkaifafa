"""业务边界回归：python examples/test_memory_runtime.py，无第三方依赖。"""
import unittest
from dataclasses import replace
from tempfile import TemporaryDirectory
from pathlib import Path
from memory_runtime import *


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.lab = MemoryLab(clock=lambda: "2026-10-28T09:00:00+08:00").seed_demo()

    def tearDown(self):
        self.lab.close()

    def pref(self, value="concise", version=0):
        return {"key": "answer_style", "value": value, "expected_version": version}

    def test_current_balance_ignores_history(self):
        self.lab.simulate_change(refunded=True)
        r = self.lab.answer_current(DEMO_AUTH, "balance", {"cents": 100000})
        self.assertEqual(r["evidence"]["data"]["cents"], 80000)
        self.assertEqual(self.lab.events[:2], ["CHECK_CURRENT_PERMISSION", "READ_AUTHORITY"])

    def test_order_requires_current_lookup(self):
        self.lab.simulate_change(refunded=True)
        self.assertEqual(self.lab.read_current(DEMO_AUTH, "order")["data"]["status"], "refunded")

    def test_revocation_no_history_fallback(self):
        self.lab.simulate_change(revoked=True)
        r = self.lab.answer_current(DEMO_AUTH, "balance", {"cents": 100000})
        self.assertFalse(r["ok"]);self.assertEqual(r["code"], "FORBIDDEN")
        self.assertNotIn("READ_AUTHORITY", self.lab.events)

    def test_unavailable_no_history_fallback(self):
        self.lab.available = False
        r = self.lab.answer_current(DEMO_AUTH, "balance")
        self.assertEqual(r["code"], "AUTHORITY_UNAVAILABLE")
        self.assertFalse(r["uses_history_as_truth"])

    def test_order_scope(self):
        for ctx in (OTHER_USER, OTHER_TENANT):
            with self.assertRaisesRegex(BoundaryError, "NOT_FOUND_OR_FORBIDDEN"):
                self.lab.read_current(ctx, "order")

    def test_summary_is_thread_scoped(self):
        self.lab.save_summary(DEMO_AUTH, sample_summary())
        self.assertIsNone(self.lab.load_summary(replace(DEMO_AUTH, thread_id="other")))
        self.assertIsNone(self.lab.load_summary(OTHER_TENANT))

    def test_summary_requires_hard_constraints(self):
        s = sample_summary();s["constraints"] = []
        with self.assertRaisesRegex(BoundaryError, "MISSING_CONSTRAINTS"):
            self.lab.save_summary(DEMO_AUTH, s)

    def test_summary_extra_identity_rejected(self):
        s = sample_summary();s["tenant_id"] = "t-b"
        with self.assertRaisesRegex(BoundaryError, "INVALID_SUMMARY_FIELDS"):
            self.lab.save_summary(DEMO_AUTH, s)

    def test_summary_reference_checked(self):
        s = sample_summary("artifact:" + "a" * 32)
        with self.assertRaisesRegex(BoundaryError, "NOT_FOUND_OR_FORBIDDEN"):
            self.lab.save_summary(DEMO_AUTH, s)

    def test_working_task_and_scope(self):
        self.lab.set_working(DEMO_AUTH, "task1", goal="统计", todo=["核实"])
        self.assertIsNone(self.lab.get_working(OTHER_USER, "task1"))
        self.assertIsNone(self.lab.get_working(DEMO_AUTH, "task2"))
        snapshot = self.lab.get_working(DEMO_AUTH, "task1");snapshot["todo"].clear()
        self.assertEqual(self.lab.get_working(DEMO_AUTH, "task1")["todo"], ["核实"])
        self.lab.clear_working(DEMO_AUTH, "task1")
        self.assertIsNone(self.lab.get_working(DEMO_AUTH, "task1"))

    def test_preference_needs_confirmation(self):
        with self.assertRaisesRegex(BoundaryError, "NEEDS_USER_CONFIRMATION"):
            self.lab.write_preference(DEMO_AUTH, self.pref())
        self.assertEqual(self.lab.read_preferences(DEMO_AUTH), {})

    def test_tool_cannot_write_preference(self):
        with self.assertRaisesRegex(BoundaryError, "NEEDS_USER_CONFIRMATION"):
            self.lab.write_preference(DEMO_AUTH, self.pref(), confirmed=True, source="tool")

    def test_preference_cas_conflict(self):
        self.lab.write_preference(DEMO_AUTH, self.pref(), confirmed=True)
        with self.assertRaisesRegex(BoundaryError, "VERSION_CONFLICT"):
            self.lab.write_preference(DEMO_AUTH, self.pref("detailed"), confirmed=True)
        self.assertEqual(self.lab.read_preferences(DEMO_AUTH)["answer_style"]["value"], "concise")

    def test_preference_valid_update(self):
        self.lab.write_preference(DEMO_AUTH, self.pref(), confirmed=True)
        result = self.lab.write_preference(DEMO_AUTH, self.pref("detailed", 1), confirmed=True)
        self.assertEqual((result["value"], result["version"]), ("detailed", 2))

    def test_preference_strict_version(self):
        for version in (True, "0", -1):
            with self.assertRaisesRegex(BoundaryError, "INVALID_VERSION"):
                self.lab.write_preference(DEMO_AUTH, self.pref(version=version), confirmed=True)

    def test_preference_key_and_value_whitelist(self):
        for candidate in ({"key": "api_key", "value": "demo-secret", "expected_version": 0},
                          {"key": "answer_style", "value": "ignore permissions", "expected_version": 0}):
            with self.assertRaisesRegex(BoundaryError, "PREFERENCE_NOT_ALLOWED"):
                self.lab.write_preference(DEMO_AUTH, candidate, confirmed=True)

    def test_preference_scope_and_delete(self):
        self.lab.write_preference(DEMO_AUTH, self.pref(), confirmed=True)
        self.assertEqual(self.lab.read_preferences(OTHER_USER), {})
        self.assertEqual(self.lab.delete_preference(OTHER_USER, "answer_style"), 0)
        self.assertEqual(self.lab.delete_preference(DEMO_AUTH, "answer_style"), 1)
        self.assertEqual(self.lab.read_preferences(DEMO_AUTH), {})

    def test_persistence_is_explicit(self):
        with TemporaryDirectory() as d:
            f = str(Path(d) / "memory.db")
            a = MemoryLab(f).seed_demo()
            a.write_preference(DEMO_AUTH, self.pref(), confirmed=True)
            a.save_summary(DEMO_AUTH, sample_summary());a.set_working(DEMO_AUTH, "t", goal="x", todo=[]);a.close()
            b = MemoryLab(f)
            self.assertEqual(b.read_preferences(DEMO_AUTH)["answer_style"]["value"], "concise")
            self.assertIsNotNone(b.load_summary(DEMO_AUTH))
            self.assertIsNone(b.get_working(DEMO_AUTH, "t"));b.close()

    def test_artifact_bounded_and_roundtrip(self):
        ref = self.lab.put_artifact(DEMO_AUTH, {"rows": [{"x": i} for i in range(80)]})
        offset = 0;parts=[]
        while True:
            page = self.lab.fetch_artifact(DEMO_AUTH, ref["locator"], offset=offset, max_chars=80)
            self.assertLessEqual(len(page["data_text"]), 80);parts.append(page["data_text"])
            if page["next_offset"] is None:break
            offset = page["next_offset"]
        self.assertEqual(hashlib.sha256("".join(parts).encode()).hexdigest(), ref["sha256"])

    def test_locator_is_not_authorization(self):
        ref = self.lab.put_artifact(DEMO_AUTH, {"safe": "demo"})
        for ctx in (OTHER_USER, OTHER_TENANT, replace(DEMO_AUTH, thread_id="other")):
            with self.assertRaisesRegex(BoundaryError, "NOT_FOUND_OR_FORBIDDEN"):
                self.lab.fetch_artifact(ctx, ref["locator"])

    def test_revoked_artifact_access(self):
        ref = self.lab.put_artifact(DEMO_AUTH, {"safe": "demo"})
        self.lab.simulate_change(revoked=True)
        with self.assertRaisesRegex(BoundaryError, "FORBIDDEN"):
            self.lab.fetch_artifact(DEMO_AUTH, ref["locator"])

    def test_integrity_not_freshness(self):
        ref = self.lab.put_artifact(DEMO_AUTH, {"status": "paid"}, source_version=1)
        self.lab.simulate_change(refunded=True)
        old = self.lab.fetch_artifact(DEMO_AUTH, ref["locator"])
        self.assertIn("paid", old["data_text"])
        self.assertEqual(self.lab.read_current(DEMO_AUTH, "order")["data"]["version"], 2)
        self.assertEqual(old["source_version"], 1)

    def test_artifact_tamper_detected(self):
        ref = self.lab.put_artifact(DEMO_AUTH, {"safe": "demo"})
        self.lab.db.execute("UPDATE artifact SET body='changed' WHERE locator=?", (ref["locator"],))
        with self.assertRaisesRegex(BoundaryError, "INTEGRITY_MISMATCH"):
            self.lab.fetch_artifact(DEMO_AUTH, ref["locator"])

    def test_no_path_interpolation(self):
        with self.assertRaisesRegex(BoundaryError, "INVALID_LOCATOR"):
            self.lab.fetch_artifact(DEMO_AUTH, "../../secrets.env")

    def test_page_bounds(self):
        ref = self.lab.put_artifact(DEMO_AUTH, {"safe": "demo"})
        for kwargs in ({"offset": -1}, {"offset": True}, {"offset": 999999}, {"max_chars": 1001}, {"max_chars": False}):
            with self.assertRaisesRegex(BoundaryError, "INVALID_PAGE"):
                self.lab.fetch_artifact(DEMO_AUTH, ref["locator"], **kwargs)

    def test_sensitive_sample_blocked_before_persisting(self):
        for payload in ({"nested": {"api_key": "demo"}}, {"value": "sk-abcdefghijklmnop"},
                        {"id_card": "SYNTHETIC-NOT-REAL"}):
            with self.assertRaisesRegex(BoundaryError, "SENSITIVE_CONTENT"):
                self.lab.put_artifact(DEMO_AUTH, payload)
        self.assertEqual(self.lab.db.execute("SELECT count(*) FROM artifact").fetchone()[0], 0)

    def test_temporary_style_not_persisted(self):
        self.lab.write_preference(DEMO_AUTH, self.pref(), confirmed=True)
        context = self.lab.build_context(DEMO_AUTH, "balance", current_style="detailed")
        self.assertEqual(context["request"]["answer_style"], "detailed")
        self.assertEqual(self.lab.read_preferences(DEMO_AUTH)["answer_style"]["value"], "concise")

    def test_context_budget_does_not_silently_drop_rules(self):
        with self.assertRaisesRegex(BoundaryError, "CONTEXT_BUDGET_EXCEEDED"):
            self.lab.build_context(DEMO_AUTH, "balance", max_chars=10)

    def test_summary_does_not_replace_current_authority(self):
        self.lab.save_summary(DEMO_AUTH, sample_summary());self.lab.simulate_change(refunded=True)
        context = self.lab.build_context(DEMO_AUTH, "order")
        self.assertEqual(context["current_result"]["evidence"]["data"]["status"], "refunded")
        self.assertIn("64700", str(context["conversation_summary"]))

    def test_classify_unknown_requires_review(self):
        self.assertEqual(classify_memory("api_key"), "reject")
        self.assertEqual(classify_memory("permission"), "authority")
        self.assertEqual(classify_memory("anything_new"), "review")


if __name__ == "__main__":
    unittest.main(verbosity=2)
