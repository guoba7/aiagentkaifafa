"""规则判定引擎：入参 Schema 校验 + 纯函数判定 + 编排（查询→判定→退款）。"""
from datetime import datetime, timedelta, timezone
import re

from tools.backend import get_backend
from tools.errors import OrderNotFoundError, ToolPermissionError
from tools.policy import load_policy_doc, load_skill_spec


def validate_input(payload, schema):
    """按 skill.json 的 input JSON Schema 校验入参，返回错误列表。"""
    errors = []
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
        if "pattern" in spec and isinstance(value, str):
            if not re.match(spec["pattern"], value):
                errors.append(f"{key} 不符合格式 {spec['pattern']}")
        if "minLength" in spec and isinstance(value, str):
            if len(value) < spec["minLength"]:
                errors.append(f"{key} 长度不能小于 {spec['minLength']}")
        if "minimum" in spec and isinstance(value, (int, float)) and not isinstance(value, bool):
            if value < spec["minimum"]:
                errors.append(f"{key} 不能小于 {spec['minimum']}")
    return errors


def _parse_time(t):
    if isinstance(t, datetime):
        return t
    s = str(t).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    return datetime.fromisoformat(s)


def _age_str(delta):
    hours = delta.total_seconds() / 3600
    if hours < 24:
        return f"{int(hours)} 小时"
    days = int(hours // 24)
    rem = int(hours % 24)
    return f"{days} 天 {rem} 小时"


def decide(order, policy, amount=None, now=None):
    """按策略判定订单是否可退款（纯函数，无 IO）。

    返回 dict:
        approved: 是否通过
        reasons:  拒绝原因列表（通过时为空）
        checks:   各规则命中情况
        refund_amount: 通过时为申请金额，否则 None
    """
    now = now or datetime.now(timezone.utc)
    order_time = _parse_time(order["order_time"])
    amount = float(order["amount"] if amount is None else amount)
    goods_status = order.get("goods_status", "intact")

    window_days = int(policy["return_window_days"])
    max_amount = float(policy["max_amount"])
    goods_intact_required = bool(policy.get("goods_intact_required", True))

    checks = {}
    reasons = []

    owner_ok = (
        order.get("platform", "our_platform") == "our_platform"
        and order.get("owner", "self") == "self"
    )
    checks["owner_self"] = owner_ok
    if not owner_ok:
        reasons.append("非本平台或非本人订单，禁止查询与退款")

    age = now - order_time
    within = age <= timedelta(days=window_days)
    checks["within_window"] = within
    if not within:
        reasons.append(
            f"下单已超过 {window_days} 天无理由期限（已下单 {_age_str(age)}）"
        )

    intact = goods_status == "intact"
    goods_ok = (not goods_intact_required) or intact
    checks["goods_intact"] = intact
    if goods_intact_required and not intact:
        reasons.append("商品已损坏，不满足完好条件")

    upper = amount <= max_amount
    checks["amount_upper"] = upper
    if not upper:
        reasons.append(f"退款金额超过上限 {max_amount:g} 元（申请 {amount:g} 元）")

    approved = owner_ok and within and goods_ok and upper
    return {
        "approved": approved,
        "reasons": reasons,
        "checks": checks,
        "refund_amount": amount if approved else None,
    }


def check_order(order_id, reason, amount, policy_version=None):
    """高层编排：入参校验 → 读策略 → 查订单 → 前置判定 → 通过才退款。"""
    spec = load_skill_spec()
    declared = set(spec["tools"])

    # 1) 入参校验：不合法直接拒绝，不加载策略、不调用任何工具
    payload = {}
    if order_id is not None:
        payload["order_id"] = order_id
    if reason is not None:
        payload["reason"] = reason
    if amount is not None:
        payload["amount"] = amount
    input_errors = validate_input(payload, spec["input"])
    if input_errors:
        return {"approve": False, "refuse_reason": "；".join(input_errors)}

    # 2) 读取 versions/current 指向的策略（或 --policy-version 指定）
    policy_doc = load_policy_doc(policy_version)
    policy = policy_doc["policy"]
    version = policy_doc["version"]

    # 3) 查询订单：非本平台/不存在订单直接拒绝，不进入后续退款
    backend = get_backend(declared)
    try:
        order = backend.query_order(order_id)
    except (OrderNotFoundError, KeyError):
        return {
            "approve": False,
            "refuse_reason": f"未找到本平台订单：{order_id}（禁止查询非本平台订单）",
            "policy_version": version,
        }
    except ToolPermissionError as exc:
        return {
            "approve": False,
            "refuse_reason": f"工具权限校验失败：{exc}",
            "policy_version": version,
        }

    # 4) 前置边界校验：收集全部拒绝原因
    verdict = decide(order, policy, amount)
    result = {
        "approve": verdict["approved"],
        "refuse_reason": "；".join(verdict["reasons"]),
        "policy_version": version,
    }
    if not verdict["approved"]:
        return result

    # 5) 全部通过才调用退款工具生成退款单号
    refund = backend.refund(order_id, verdict["refund_amount"])
    result["refund_amount"] = refund["amount"]
    result["refund_id"] = refund["refund_id"]
    return result
