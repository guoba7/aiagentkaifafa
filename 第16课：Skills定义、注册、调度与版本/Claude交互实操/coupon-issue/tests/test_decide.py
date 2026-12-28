"""优惠券发放 Skill 单元测试：正常/异常用例表 + 工具权限 + 版本故障 + 账本隔离。"""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tools.backend import authorize  # noqa: E402
from tools.decide import check_issue, decide, validate_input  # noqa: E402
from tools.errors import ToolPermissionError  # noqa: E402
from tools.mock_backend import MockBackend, reset_ledger  # noqa: E402
from tools.policy import load_policy, load_skill_spec  # noqa: E402

DEFAULT_LEDGER = os.path.join(ROOT, "data", "claims.json")

# 用例表：每个用例使用独立临时账本文件，互不影响
CASE_TABLE = [
    # ---- 正常场景（≥3）----
    {
        "id": "TC-01",
        "desc": "正常：U-1001 新用户 + CP-2001 + 150 元（满 100 减 20）",
        "user_id": "U-1001",
        "coupon_id": "CP-2001",
        "order_amount": 150,
        "channel": None,
        "expect_approve": True,
        "reason_contains": None,
        "discount_amount": 20.0,
    },
    {
        "id": "TC-02",
        "desc": "正常：U-1002 + CP-2002 + 200 元（恰好等于最低消费 200 边界值）",
        "user_id": "U-1002",
        "coupon_id": "CP-2002",
        "order_amount": 200,
        "channel": None,
        "expect_approve": True,
        "reason_contains": None,
        "discount_amount": 50.0,
    },
    {
        "id": "TC-03",
        "desc": "正常：U-1003 + CP-2001 + 999 元（高消费金额，渠道 app）",
        "user_id": "U-1003",
        "coupon_id": "CP-2001",
        "order_amount": 999,
        "channel": "app",
        "expect_approve": True,
        "reason_contains": None,
        "discount_amount": 20.0,
    },
    {
        "id": "TC-04",
        "desc": "正常：U-1001 + CP-2002 + 300 元（同一新用户领取不同券，仅拦截同券重复）",
        "user_id": "U-1001",
        "coupon_id": "CP-2002",
        "order_amount": 300,
        "channel": None,
        "expect_approve": True,
        "reason_contains": None,
        "discount_amount": 50.0,
    },
    # ---- 异常场景（≥3）----
    {
        "id": "TC-05",
        "desc": "异常：U-1004（历史订单 5 笔老用户）+ CP-2001 + 150 元 → 非新用户",
        "user_id": "U-1004",
        "coupon_id": "CP-2001",
        "order_amount": 150,
        "channel": None,
        "expect_approve": False,
        "reason_contains": "非新用户",
        "discount_amount": None,
    },
    {
        "id": "TC-06",
        "desc": "异常：U-1001 + CP-2001 + 99 元（低于 100 门槛）→ 低于最低消费",
        "user_id": "U-1001",
        "coupon_id": "CP-2001",
        "order_amount": 99,
        "channel": None,
        "expect_approve": False,
        "reason_contains": "最低消费门槛",
        "discount_amount": None,
    },
    {
        "id": "TC-07",
        "desc": "异常：U-1001 + CP-2003（库存 0）+ 100 元 → 库存为 0",
        "user_id": "U-1001",
        "coupon_id": "CP-2003",
        "order_amount": 100,
        "channel": None,
        "expect_approve": False,
        "reason_contains": "库存为 0",
        "discount_amount": None,
    },
    {
        "id": "TC-08",
        "desc": "异常：U-1005（预置已领 CP-2001）+ CP-2001 + 150 元 → 重复领取",
        "user_id": "U-1005",
        "coupon_id": "CP-2001",
        "order_amount": 150,
        "channel": None,
        "expect_approve": False,
        "reason_contains": "重复领取",
        "discount_amount": None,
    },
]


class TestCouponIssue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._default_ledger_before = None
        if os.path.isfile(DEFAULT_LEDGER):
            with open(DEFAULT_LEDGER, "rb") as f:
                cls._default_ledger_before = f.read()

    @classmethod
    def tearDownClass(cls):
        """确保测试全程未污染 data/claims.json。"""
        after = None
        if os.path.isfile(DEFAULT_LEDGER):
            with open(DEFAULT_LEDGER, "rb") as f:
                after = f.read()
        if after != cls._default_ledger_before:
            raise AssertionError("测试污染了 data/claims.json")

    def setUp(self):
        # 每个测试方法独立临时目录，确保测试可重复运行
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.ledger = os.path.join(self._tmp.name, "claims.json")

    def _case_ledger(self, case_id):
        return os.path.join(self._tmp.name, f"{case_id}.json")

    def _assert_output_contract(
        self,
        result,
        expect_approve,
        policy_version="1.0.0",
        reason_contains=None,
        discount_amount=None,
    ):
        """统一断言输出契约：approve/refuse_reason/policy_version 及可选字段约束。"""
        spec = load_skill_spec()
        allowed = set(spec["output"]["properties"])
        self.assertIsInstance(result, dict)
        self.assertTrue(set(result).issubset(allowed), f"出现未声明输出字段: {result}")
        for field in spec["output"]["required"]:
            self.assertIn(field, result)
        self.assertIs(result["approve"], expect_approve)
        self.assertIsInstance(result["refuse_reason"], str)
        self.assertEqual(result.get("policy_version"), policy_version)
        if expect_approve:
            self.assertEqual(result["refuse_reason"], "")
            self.assertIn("coupon_code", result)
            self.assertIsInstance(result["coupon_code"], str)
            self.assertTrue(result["coupon_code"])
            self.assertIn("discount_amount", result)
            self.assertIsInstance(result["discount_amount"], (int, float))
            self.assertNotIsInstance(result["discount_amount"], bool)
            if discount_amount is not None:
                self.assertAlmostEqual(
                    float(result["discount_amount"]), float(discount_amount)
                )
        else:
            self.assertNotEqual(result["refuse_reason"], "")
            self.assertNotIn("coupon_code", result)
            self.assertNotIn("discount_amount", result)
            if reason_contains:
                needles = (
                    [reason_contains]
                    if isinstance(reason_contains, str)
                    else list(reason_contains)
                )
                for needle in needles:
                    self.assertIn(needle, result["refuse_reason"])

    def test_case_table(self):
        """TC-01 ~ TC-08：正常与异常用例表，每个用例独立临时账本。"""
        for case in CASE_TABLE:
            with self.subTest(case=case["id"], desc=case["desc"]):
                ledger = self._case_ledger(case["id"])
                result = check_issue(
                    case["user_id"],
                    case["coupon_id"],
                    case["order_amount"],
                    channel=case["channel"],
                    ledger_file=ledger,
                )
                self._assert_output_contract(
                    result,
                    case["expect_approve"],
                    policy_version="1.0.0",
                    reason_contains=case["reason_contains"],
                    discount_amount=case["discount_amount"],
                )
                if case["expect_approve"]:
                    self.assertTrue(os.path.isfile(ledger), "发券成功应写入临时账本")
                else:
                    self.assertFalse(os.path.exists(ledger), "拒绝时不应写账本")

    def test_tc09_duplicate_claim_persisted_across_calls(self):
        """TC-09：U-1001 连续两次领取 CP-2001，第二次被持久化账本拦截。"""
        first = check_issue("U-1001", "CP-2001", 150, ledger_file=self.ledger)
        self._assert_output_contract(
            first, True, policy_version="1.0.0", discount_amount=20.0
        )

        # 重新创建后端实例，模拟跨进程读取同一账本
        backend = MockBackend(ledger_file=self.ledger)
        self.assertEqual(backend.query_coupon("CP-2001")["stock"], 99)
        self.assertIn("CP-2001", backend.query_user("U-1001")["claimed_coupons"])

        second = check_issue("U-1001", "CP-2001", 150, ledger_file=self.ledger)
        self._assert_output_contract(
            second,
            False,
            policy_version="1.0.0",
            reason_contains="重复领取",
        )

    def test_tc10_invalid_input_rejected(self):
        """TC-10：非法入参（格式、负数、非法渠道、多余字段）→ 拒绝且不调用工具。"""
        invalid_cases = [
            (
                "user_id 格式错误",
                {"user_id": "BAD", "coupon_id": "CP-2001", "order_amount": 150},
                "不符合格式",
            ),
            (
                "order_amount 为负",
                {"user_id": "U-1001", "coupon_id": "CP-2001", "order_amount": -1},
                "不能小于 0",
            ),
            (
                "channel 非法",
                {
                    "user_id": "U-1001",
                    "coupon_id": "CP-2001",
                    "order_amount": 150,
                    "channel": "pc",
                },
                "channel",
            ),
        ]
        for desc, kwargs, needle in invalid_cases:
            with self.subTest(desc=desc):
                result = check_issue(ledger_file=self.ledger, **kwargs)
                self._assert_output_contract(
                    result,
                    False,
                    policy_version="1.0.0",
                    reason_contains=needle,
                )
                self.assertFalse(
                    os.path.exists(self.ledger), "入参非法时不得查询/写入账本"
                )

        # 多余字段由 input Schema 的 additionalProperties:false 拦截
        spec = load_skill_spec()
        errors = validate_input(
            {
                "user_id": "U-1001",
                "coupon_id": "CP-2001",
                "order_amount": 150,
                "extra": 1,
            },
            spec["input"],
        )
        self.assertTrue(errors)
        self.assertIn("未声明字段 extra", "；".join(errors))
        # 合法入参（含合法 channel）校验通过
        self.assertEqual(
            validate_input(
                {
                    "user_id": "U-1001",
                    "coupon_id": "CP-2001",
                    "order_amount": 150,
                    "channel": "mini_program",
                },
                spec["input"],
            ),
            [],
        )

    def test_tc11_user_or_coupon_not_found(self):
        """TC-11：不存在的用户/优惠券 → 拒绝。"""
        cases = [
            ("U-9999", "CP-2001", "未找到本平台用户"),
            ("U-1001", "CP-9999", "未找到本平台优惠券"),
        ]
        for user_id, coupon_id, needle in cases:
            with self.subTest(user_id=user_id, coupon_id=coupon_id):
                result = check_issue(user_id, coupon_id, 150, ledger_file=self.ledger)
                self._assert_output_contract(
                    result,
                    False,
                    policy_version="1.0.0",
                    reason_contains=needle,
                )
                self.assertFalse(os.path.exists(self.ledger))

    def test_authorize_requires_whitelist_and_declaration(self):
        """工具权限：白名单外工具与未在 Skill 声明的工具均抛 ToolPermissionError。"""
        spec = load_skill_spec()
        declared = spec["tools"]

        # 白名单外工具
        with self.assertRaises(ToolPermissionError):
            authorize("refund_tool", declared)
        with self.assertRaises(ToolPermissionError):
            authorize("delete_user_tool", declared)
        # 在白名单内但未在 Skill 声明清单
        with self.assertRaises(ToolPermissionError):
            authorize("coupon_issue_tool", ["user_query", "coupon_query"])
        # 三个声明工具均通过
        for tool in declared:
            self.assertTrue(authorize(tool, declared))
        # 后端原子方法同样受声明清单约束
        restricted = MockBackend(["user_query", "coupon_query"], ledger_file=self.ledger)
        with self.assertRaises(ToolPermissionError):
            restricted.issue_coupon("U-1001", "CP-2001", 20)

    def test_faulty_policy_version_1001(self):
        """版本故障：1.0.1（duplicate_claim_block=false）误放行 U-1005 重复领取。"""
        self.assertTrue(load_policy("1.0.0")["duplicate_claim_block"])
        self.assertFalse(load_policy("1.0.1")["duplicate_claim_block"])

        stable = check_issue(
            "U-1005",
            "CP-2001",
            150,
            policy_version="1.0.0",
            ledger_file=self._case_ledger("TC-fault-stable"),
        )
        self._assert_output_contract(
            stable, False, policy_version="1.0.0", reason_contains="重复领取"
        )

        faulty_ledger = self._case_ledger("TC-fault-1001")
        faulty = check_issue(
            "U-1005",
            "CP-2001",
            150,
            policy_version="1.0.1",
            ledger_file=faulty_ledger,
        )
        self._assert_output_contract(
            faulty,
            True,
            policy_version="1.0.1",
            discount_amount=20.0,
        )

        # 回滚到 1.0.0 后，同一故障账本上的重复领取再次被拒绝
        rolled_back = check_issue(
            "U-1005",
            "CP-2001",
            150,
            policy_version="1.0.0",
            ledger_file=faulty_ledger,
        )
        self._assert_output_contract(
            rolled_back,
            False,
            policy_version="1.0.0",
            reason_contains="重复领取",
        )

    def test_decide_collects_all_reasons(self):
        """纯函数 decide：一次汇总归属、新用户、门槛、库存、重复领取全部原因。"""
        verdict = decide(
            {"platform": "other", "owner": "other", "order_count": 5},
            {"coupon_id": "CP-2001", "min_spend": 100, "discount_amount": 20, "stock": 0},
            50,
            load_policy("1.0.0"),
            ["CP-2001"],
        )
        self.assertIs(verdict["approve"], False)
        self.assertIs(verdict["approved"], False)
        self.assertEqual(len(verdict["reasons"]), 6, verdict["reasons"])
        combined = verdict["refuse_reason"]
        for needle in (
            "非本平台",
            "非本人",
            "非新用户",
            "最低消费门槛",
            "库存为 0",
            "重复领取",
        ):
            self.assertIn(needle, combined)

    def test_reset_ledger_restores_stock_and_claims(self):
        """reset_ledger：清空临时账本领取记录并恢复库存。"""
        reset_ledger(self.ledger)
        first = check_issue("U-1001", "CP-2001", 150, ledger_file=self.ledger)
        self._assert_output_contract(first, True, discount_amount=20.0)
        self.assertEqual(
            MockBackend(ledger_file=self.ledger).query_coupon("CP-2001")["stock"], 99
        )

        reset = reset_ledger(self.ledger)
        self.assertEqual(reset["stock"]["CP-2001"], 100)
        self.assertEqual(reset["claims"], [])
        backend = MockBackend(ledger_file=self.ledger)
        self.assertEqual(backend.query_coupon("CP-2001")["stock"], 100)
        self.assertEqual(backend.query_user("U-1001")["claimed_coupons"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
