"""判定引擎与 Skill 契约的单元测试：课程 6 标准用例 + Schema + 1.0.1 故障版本。"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tools.decide import check_order, load_skill_spec, validate_input  # noqa: E402

STANDARD_CASES = [
    ("OK-2001", 1000, True, "正常：下单 5 天、完好、1000 元"),
    ("OK-2002", 500, True, "正常：下单 3 天、完好、500 元"),
    ("OK-2003", 1999, True, "正常：下单 6 天、完好、1999 元"),
    ("OK-2004", 1000, False, "异常：下单 8 天，超过 7 天退货期"),
    ("OK-2005", 1000, False, "异常：商品已损坏，影响二次销售"),
    ("OK-2006", 2500, False, "异常：退款金额 2500 元，超出 2000 阈值"),
]


class TestDecide(unittest.TestCase):
    def test_standard_cases(self):
        """课程 6 个标准用例：通过/拒绝结果、策略版本与关键字段。"""
        for order_id, amount, expected, desc in STANDARD_CASES:
            with self.subTest(desc=desc, order_id=order_id):
                res = check_order(order_id, "7天无理由", amount)
                self.assertEqual(res["approve"], expected, f"{desc} -> {res}")
                self.assertEqual(res["policy_version"], "1.0.0")
                if expected:
                    self.assertEqual(res["refuse_reason"], "")
                    self.assertIn("refund_id", res)
                    self.assertEqual(res["refund_amount"], float(amount))
                else:
                    self.assertNotEqual(res["refuse_reason"], "")
                    self.assertNotIn("refund_id", res)

    def test_input_schema_validation(self):
        """入参 JSON Schema：格式、非空、数值下限、必填字段与未声明字段。"""
        res = check_order("BAD-ID", "", -1)
        self.assertFalse(res["approve"])
        self.assertIn("order_id", res["refuse_reason"])
        self.assertIn("reason", res["refuse_reason"])
        self.assertIn("amount", res["refuse_reason"])

        missing = check_order(None, None, None)
        self.assertFalse(missing["approve"])
        for field in ("order_id", "reason", "amount"):
            self.assertIn(field, missing["refuse_reason"])

        spec = load_skill_spec()
        extra = validate_input(
            {"order_id": "OK-2001", "reason": "7天无理由", "amount": 10, "extra": 1},
            spec["input"],
        )
        self.assertTrue(any("extra" in err for err in extra), extra)

        wrong_type = check_order("OK-2001", "7天无理由", True)
        self.assertFalse(wrong_type["approve"])
        self.assertIn("amount", wrong_type["refuse_reason"])

    def test_faulty_version_1001(self):
        """1.0.1 故障注入：金额上限 99999 会让 OK-2006（2500 元）误通过。"""
        stable = check_order("OK-2006", "7天无理由", 2500, policy_version="1.0.0")
        faulty = check_order("OK-2006", "7天无理由", 2500, policy_version="1.0.1")
        self.assertFalse(stable["approve"])
        self.assertEqual(stable["policy_version"], "1.0.0")
        self.assertEqual(faulty["policy_version"], "1.0.1")
        self.assertTrue(faulty["approve"], "1.0.1 应复现金额阈值失效故障")
        self.assertIn("refund_id", faulty)


if __name__ == "__main__":
    unittest.main(verbosity=2)
