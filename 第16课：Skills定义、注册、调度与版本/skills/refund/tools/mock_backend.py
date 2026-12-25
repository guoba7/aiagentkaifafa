"""Mock 后端：内置样例订单，覆盖各拒绝原因与边界场景，演练/测试用。"""
from datetime import datetime, timedelta, timezone

from tools.errors import OrderNotFoundError


def _ago(days=0, hours=0):
    return (datetime.now(timezone.utc) - timedelta(days=days, hours=hours)).isoformat()


SAMPLE_ORDERS = {
    "OK-1001": {"order_id": "OK-1001", "order_time": _ago(days=3), "goods_status": "intact", "amount": 1000.0},
    "OK-1002": {"order_id": "OK-1002", "order_time": _ago(days=6), "goods_status": "intact", "amount": 1501.0},
    "OK-1003": {"order_id": "OK-1003", "order_time": _ago(days=2), "goods_status": "damaged", "amount": 1000.0},
    "OK-1004": {"order_id": "OK-1004", "order_time": _ago(days=2), "goods_status": "intact", "amount": 3000.0},
    "OK-1005": {"order_id": "OK-1005", "order_time": _ago(days=2), "goods_status": "intact", "amount": 300.0},
    "OK-1006": {"order_id": "OK-1006", "order_time": _ago(days=9), "goods_status": "damaged", "amount": 3000.0},
    "OK-1007": {"order_id": "OK-1007", "order_time": _ago(days=6), "goods_status": "intact", "amount": 6000.0},
    "OK-1008": {"order_id": "OK-1008", "order_time": _ago(days=1), "goods_status": "intact", "amount": 500.0},
}


class MockBackend:
    def __init__(self):
        self._counter = 0

    def query_order(self, order_id):
        if order_id not in SAMPLE_ORDERS:
            raise OrderNotFoundError(f"订单 {order_id} 不存在")
        return dict(SAMPLE_ORDERS[order_id])

    def refund(self, order_id, amount):
        self._counter += 1
        return {
            "success": True,
            "refund_id": f"REF-{order_id}-{self._counter}",
            "order_id": order_id,
            "amount": float(amount),
        }
