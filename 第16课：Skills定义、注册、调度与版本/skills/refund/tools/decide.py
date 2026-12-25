"""规则判定引擎：输入订单 + 策略，输出通过/拒绝 + 原因（纯函数，无 IO）。"""
from datetime import datetime, timedelta, timezone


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


def decide(order, policy, now=None):
    """按策略判定订单是否可退款。

    返回 dict:
        approved: 是否通过
        reasons:  拒绝原因列表（通过时为空）
        checks:   各规则命中情况
        refund_amount: 通过时为订单金额，否则 None
    """
    now = now or datetime.now(timezone.utc)
    order_time = _parse_time(order["order_time"])
    amount = float(order["amount"])
    goods_status = order.get("goods_status", "intact")

    window_days = int(policy["return_window_days"])
    min_amount = float(policy["min_amount"])
    max_amount = float(policy["max_amount"])
    goods_intact_required = bool(policy.get("goods_intact_required", True))

    checks = {}
    reasons = []

    age = now - order_time
    within = age <= timedelta(days=window_days)
    checks["within_window"] = within
    if not within:
        reasons.append(f"已超过 {window_days} 天无理由期限（下单 {_age_str(age)} 前）")

    intact = goods_status == "intact"
    goods_ok = (not goods_intact_required) or intact
    checks["goods_intact"] = intact
    if goods_intact_required and not intact:
        reasons.append("商品不完好（已拆封/使用，影响二次销售）")

    lower = amount >= min_amount
    checks["amount_lower"] = lower
    if not lower:
        reasons.append(f"订单金额 {amount:g} 低于下限 {min_amount:g}")

    upper = amount <= max_amount
    checks["amount_upper"] = upper
    if not upper:
        reasons.append(f"订单金额 {amount:g} 超出上限 {max_amount:g}")

    approved = within and goods_ok and lower and upper
    return {
        "approved": approved,
        "reasons": reasons,
        "checks": checks,
        "refund_amount": amount if approved else None,  #  approved true amount false None
    }
