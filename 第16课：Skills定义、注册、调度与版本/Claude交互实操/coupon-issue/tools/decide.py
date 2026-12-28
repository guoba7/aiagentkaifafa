"""规则判定引擎：入参 Schema 校验 + 纯函数判定 + 编排（查询→判定→发券）。"""
import re

from tools.backend import get_backend
from tools.errors import (
    CouponNotFoundError,
    IssueError,
    ToolPermissionError,
    UserNotFoundError,
)
from tools.policy import load_policy_doc, load_skill_spec, read_current_version


def validate_input(payload, schema):
    """按 skill.json 的 input JSON Schema 校验入参，返回错误列表。"""
    errors = []
    if not isinstance(payload, dict):
        return ["入参必须是 object"]
    for key in schema.get("required", []):
        if key not in payload:
            errors.append(f"缺少必填字段 {key}")
    props = schema.get("properties", {})
    for key, value in payload.items():
        spec = props.get(key)
        if spec is None:
            if schema.get("additionalProperties") is False:
                errors.append(f"存在未声明字段 {key}")
            continue
        typ = spec.get("type")
        if typ == "string" and not isinstance(value, str):
            errors.append(f"{key} 必须是 string")
        elif typ == "number" and (
            isinstance(value, bool) or not isinstance(value, (int, float))
        ):
            errors.append(f"{key} 必须是 number")
        elif typ == "integer" and (
            isinstance(value, bool) or not isinstance(value, int)
        ):
            errors.append(f"{key} 必须是 integer")
        elif typ == "boolean" and not isinstance(value, bool):
            errors.append(f"{key} 必须是 boolean")
        if "pattern" in spec and isinstance(value, str):
            if not re.search(spec["pattern"], value):
                errors.append(f"{key} 不符合格式 {spec['pattern']}")
        if "enum" in spec and value not in spec["enum"]:
            errors.append(f"{key} 必须是以下值之一: {spec['enum']}")
        if "minLength" in spec and isinstance(value, str):
            if len(value) < spec["minLength"]:
                errors.append(f"{key} 长度不能小于 {spec['minLength']}")
        if (
            "minimum" in spec
            and isinstance(value, (int, float))
            and not isinstance(value, bool)
        ):
            if value < spec["minimum"]:
                errors.append(f"{key} 不能小于 {spec['minimum']}")
    return errors


def _normalize_claimed(claimed):
    if claimed is None:
        return set()
    if isinstance(claimed, str):
        return {claimed}
    result = set()
    for item in claimed:
        if isinstance(item, dict):
            coupon_id = item.get("coupon_id")
            if coupon_id:
                result.add(coupon_id)
        else:
            result.add(item)
    return result


def decide(user, coupon, order_amount, policy, claimed):
    """按策略判定是否可发放优惠券（纯函数，无 IO）。

    返回 dict:
        approve:  是否通过
        approved: 同 approve（兼容别名）
        refuse_reason: 拒绝原因（多条以「；」连接，通过时为空字符串）
        reasons:  拒绝原因列表（通过时为空）
        checks:   各规则命中情况
        discount_amount: 通过时为优惠金额，否则 None
    """
    user = user or {}
    coupon = coupon or {}
    policy = policy or {}
    amount = float(order_amount)
    coupon_id = coupon.get("coupon_id")
    claimed_set = _normalize_claimed(claimed)

    checks = {}
    reasons = []

    # 归属校验：仅本平台本人用户
    platform_ok = user.get("platform", "our_platform") == "our_platform"
    owner_ok = user.get("owner", "self") == "self"
    checks["owner_self"] = platform_ok and owner_ok
    if not platform_ok:
        reasons.append("非本平台用户，禁止发券")
    if not owner_ok:
        reasons.append("非本人用户（禁止代他人领券）")

    # 1) 新用户限定
    if policy.get("new_user_only", True):
        max_historical = int(policy.get("max_historical_orders", 0))
        order_count = int(user.get("order_count", 0))
        new_user_ok = order_count <= max_historical
        checks["new_user"] = new_user_ok
        if not new_user_ok:
            reasons.append(
                f"非新用户（已有 {order_count} 笔历史订单，超过上限 {max_historical}）"
            )

    # 2) 最低消费门槛
    if policy.get("min_spend_required", True):
        min_spend = float(coupon.get("min_spend", 0))
        min_spend_ok = amount >= min_spend
        checks["min_spend"] = min_spend_ok
        if not min_spend_ok:
            reasons.append(
                f"消费金额 {amount:g} 低于最低消费门槛 {min_spend:g} 元"
            )

    # 3) 库存检查
    if policy.get("stock_check_required", True):
        stock = int(coupon.get("stock", 0))
        stock_ok = stock > 0
        checks["stock"] = stock_ok
        if not stock_ok:
            reasons.append(f"优惠券 {coupon_id} 库存为 0")

    # 4) 重复领取拦截
    if policy.get("duplicate_claim_block", True):
        duplicate_ok = coupon_id not in claimed_set
        checks["duplicate_claim"] = duplicate_ok
        if not duplicate_ok:
            reasons.append(f"用户已领取过同券 {coupon_id}（重复领取）")

    approve = all(checks.values()) and not reasons
    return {
        "approve": approve,
        "approved": approve,
        "refuse_reason": "；".join(reasons),
        "reasons": reasons,
        "checks": checks,
        "discount_amount": float(coupon.get("discount_amount", 0)) if approve else None,
    }


def check_issue(
    user_id,
    coupon_id,
    order_amount,
    channel=None,
    policy_version=None,
    ledger_file=None,
):
    """高层编排：入参校验 → 读策略 → 查用户 → 查券与领取记录 → 前置判定 → 通过才发券。"""
    spec = load_skill_spec()
    declared = list(spec.get("tools", []))

    # 1) 入参校验：不合法直接拒绝，不加载策略、不调用任何工具
    payload = {}
    if user_id is not None:
        payload["user_id"] = user_id
    if coupon_id is not None:
        payload["coupon_id"] = coupon_id
    if order_amount is not None:
        payload["order_amount"] = order_amount
    if channel is not None:
        payload["channel"] = channel
    input_errors = validate_input(payload, spec["input"])
    if input_errors:
        result = {"approve": False, "refuse_reason": "；".join(input_errors)}
        try:
            version_for_error = policy_version or read_current_version()
        except OSError:
            version_for_error = None
        if version_for_error:
            result["policy_version"] = version_for_error
        return result

    # 2) 读取 versions/current 指向的策略（或 --policy-version 指定）
    policy_doc = load_policy_doc(policy_version)
    policy = policy_doc["policy"]
    version = policy_doc.get("version") or policy_version

    backend = get_backend(declared, ledger_file=ledger_file)

    # 3) 查询用户：不存在视为非本平台用户，直接拒绝
    try:
        user = backend.query_user(user_id)
    except UserNotFoundError:
        return {
            "approve": False,
            "refuse_reason": f"未找到本平台用户：{user_id}（禁止查询非本平台用户）",
            "policy_version": version,
        }
    except ToolPermissionError as exc:
        return {
            "approve": False,
            "refuse_reason": f"工具权限校验失败：{exc}",
            "policy_version": version,
        }

    # 4) 查询优惠券与领取记录
    try:
        coupon = backend.query_coupon(coupon_id)
    except CouponNotFoundError:
        return {
            "approve": False,
            "refuse_reason": f"未找到本平台优惠券：{coupon_id}",
            "policy_version": version,
        }
    except ToolPermissionError as exc:
        return {
            "approve": False,
            "refuse_reason": f"工具权限校验失败：{exc}",
            "policy_version": version,
        }
    claimed = user.get("claimed_coupons", [])

    # 5) 前置边界校验：收集全部拒绝原因
    verdict = decide(user, coupon, order_amount, policy, claimed)
    result = {
        "approve": verdict["approve"],
        "refuse_reason": verdict["refuse_reason"],
        "policy_version": version,
    }
    if not verdict["approve"]:
        return result

    # 6) 全部通过才调用发券工具
    try:
        issued = backend.issue_coupon(user_id, coupon_id, verdict["discount_amount"])
    except IssueError as exc:
        return {
            "approve": False,
            "refuse_reason": f"发券失败：{exc}",
            "policy_version": version,
        }
    except ToolPermissionError as exc:
        return {
            "approve": False,
            "refuse_reason": f"工具权限校验失败：{exc}",
            "policy_version": version,
        }
    result["coupon_code"] = issued["coupon_code"]
    result["discount_amount"] = float(issued["discount_amount"])
    return result
