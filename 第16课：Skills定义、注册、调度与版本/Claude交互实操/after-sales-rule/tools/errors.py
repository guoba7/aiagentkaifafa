class OrderNotFoundError(Exception):
    """订单不存在。"""


class RefundError(Exception):
    """退款失败。"""


class ToolPermissionError(RuntimeError):
    """工具不在系统白名单或未在 Skill 所需工具中声明。"""
