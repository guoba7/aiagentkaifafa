class UserNotFoundError(Exception):
    """用户不存在（或非本平台用户）。"""


class CouponNotFoundError(Exception):
    """优惠券不存在。"""


class ToolPermissionError(RuntimeError):
    """工具不在系统白名单或未在 Skill 所需工具中声明。"""


class IssueError(Exception):
    """发券失败。"""
