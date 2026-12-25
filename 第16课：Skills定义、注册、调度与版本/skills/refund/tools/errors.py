class OrderNotFoundError(Exception):
    """订单不存在。"""


class RefundError(Exception):
    """退款失败。"""
