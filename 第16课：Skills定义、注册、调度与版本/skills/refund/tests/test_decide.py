"""规则判定引擎的单元测试，覆盖各拒绝原因与边界值。"""
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.decide import decide

POLICY = {
    "return_window_days": 7,
    "min_amount": 500,
    "max_amount": 2500,
    "goods_intact_required": True,
}
NOW = datetime(2026, 11, 14, 12, 0, 0, tzinfo=timezone.utc)


def order(days_ago, status, amount):
    return {
        "order_id": "T",
        "order_time": (NOW - timedelta(days=days_ago)).isoformat(),
        "goods_status": status,
        "amount": amount,
    }


class TestDecide(unittest.TestCase):
    def test_approve_normal(self):
        r = decide(order(3, "intact", 1000), POLICY, now=NOW)
        self.assertTrue(r["approved"])
        self.assertEqual(r["reasons"], [])
        self.assertEqual(r["refund_amount"], 1000.0)

    def test_approve_lower_boundary(self):
        self.assertTrue(decide(order(1, "intact", 500), POLICY, now=NOW)["approved"])

    def test_approve_upper_boundary(self):
        self.assertTrue(decide(order(1, "intact", 2500), POLICY, now=NOW)["approved"])

    def test_approve_exactly_7_days(self):
        self.assertTrue(decide(order(7, "intact", 1000), POLICY, now=NOW)["approved"])

    def test_reject_over_7_days(self):
        r = decide(order(7, "intact", 1000), POLICY, now=NOW + timedelta(seconds=1))
        self.assertFalse(r["approved"])
        self.assertIn("已超过 7 天", r["reasons"][0])

    def test_reject_below_min(self):
        r = decide(order(1, "intact", 499.99), POLICY, now=NOW)
        self.assertFalse(r["approved"])
        self.assertTrue(any("低于下限" in x for x in r["reasons"]))

    def test_reject_above_max(self):
        r = decide(order(1, "intact", 2500.01), POLICY, now=NOW)
        self.assertFalse(r["approved"])
        self.assertTrue(any("超出上限" in x for x in r["reasons"]))

    def test_reject_damaged(self):
        r = decide(order(1, "damaged", 1000), POLICY, now=NOW)
        self.assertFalse(r["approved"])
        self.assertTrue(any("不完好" in x for x in r["reasons"]))

    def test_reject_multiple_reasons(self):
        r = decide(order(9, "damaged", 3000), POLICY, now=NOW)
        self.assertFalse(r["approved"])
        self.assertGreaterEqual(len(r["reasons"]), 3)


if __name__ == "__main__":
    unittest.main()
