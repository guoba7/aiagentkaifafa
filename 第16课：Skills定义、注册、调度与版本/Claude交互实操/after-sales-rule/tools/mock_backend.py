"""Mock 后端：内置课程 6 个标准用例订单，覆盖各拒绝原因与边界场景，演练/测试用。"""
from datetime import datetime, timedelta, timezone
import json
import uuid

from tools.backend import authorize
from tools.errors import OrderNotFoundError

# 下单时间按“当前时间 - days_ago 天”动态生成，保证样例不会随日期推移而过期
MOCK_ORDERS = {
    "OK-2001": {"days_ago": 5, "goods_status": "intact", "amount": 1000.0},
    "OK-2002": {"days_ago": 3, "goods_status": "intact", "amount": 500.0},
    "OK-2003": {"days_ago": 6, "goods_status": "intact", "amount": 1999.0},
    "OK-2004": {"days_ago": 8, "goods_status": "intact", "amount": 1000.0},
    "OK-2005": {"days_ago": 3, "goods_status": "damaged", "amount": 1000.0},
    "OK-2006": {"days_ago": 2, "goods_status": "intact", "amount": 2500.0},
}

# 兼容别名（供回滚演练遍历样例订单）
SAMPLE_ORDERS = MOCK_ORDERS


def _ago(days=0):
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()


def sample_order(order_id):
    """返回按当前时间生成的订单快照。"""
    item = MOCK_ORDERS[order_id]
    return {
        "order_id": order_id,
        "order_time": _ago(item["days_ago"]),
        "days_ago": item["days_ago"],
        "goods_status": item["goods_status"],
        "amount": item["amount"],
        "platform": "our_platform",
        "owner": "self",
    }


class MockBackend:
    def __init__(self, declared_tools=None):
        self._declared_tools = declared_tools
        self._counter = 0

    def query_order(self, order_id):
        authorize("order_query", self._declared_tools)
        if order_id not in MOCK_ORDERS:
            raise OrderNotFoundError(f"未找到本平台订单：{order_id}（禁止查询非本平台订单）")
        return sample_order(order_id)

    def refund(self, order_id, amount):
        authorize("refund_tool", self._declared_tools)
        self._counter += 1
        return {
            "success": True,
            "refund_id": "RF-" + uuid.uuid4().hex[:8].upper(),
            "order_id": order_id,
            "amount": float(amount),
            "status": "success",
        }


def order_query(order_id, declared_tools=None):
    """原子能力：订单查询（兼容入口）。"""
    authorize("order_query", declared_tools)
    if order_id not in MOCK_ORDERS:
        raise OrderNotFoundError(f"未找到本平台订单：{order_id}（禁止查询非本平台订单）")
    return sample_order(order_id)


def refund_tool(order_id, amount, declared_tools=None):
    """原子能力：退款执行（兼容入口）。"""
    authorize("refund_tool", declared_tools)
    return {
        "refund_id": "RF-" + uuid.uuid4().hex[:8].upper(),
        "order_id": order_id,
        "amount": float(amount),
        "status": "success",
    }


if __name__ == "__main__":
    print(json.dumps({"orders": sorted(MOCK_ORDERS)}, ensure_ascii=False))
