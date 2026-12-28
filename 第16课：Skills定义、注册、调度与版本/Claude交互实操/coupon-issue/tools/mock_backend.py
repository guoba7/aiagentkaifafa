"""Mock 后端：内置样例用户与优惠券，领取记录与库存扣减持久化到账本 JSON。"""
from datetime import datetime, timezone
import json
import os
import uuid

from tools.backend import SKILL_ROOT, authorize, load_settings
from tools.errors import CouponNotFoundError, IssueError, UserNotFoundError

# 样例用户：U-1001/1002/1003 新用户；U-1004 老用户；U-1005 新用户但已领取过 CP-2001
SAMPLE_USERS = {
    "U-1001": {"user_id": "U-1001", "platform": "our_platform", "owner": "self", "order_count": 0},
    "U-1002": {"user_id": "U-1002", "platform": "our_platform", "owner": "self", "order_count": 0},
    "U-1003": {"user_id": "U-1003", "platform": "our_platform", "owner": "self", "order_count": 0},
    "U-1004": {"user_id": "U-1004", "platform": "our_platform", "owner": "self", "order_count": 5},
    "U-1005": {"user_id": "U-1005", "platform": "our_platform", "owner": "self", "order_count": 0},
}

# 样例优惠券：CP-2001 门槛 100 减 20 库存 100；CP-2002 门槛 200 减 50 库存 3；CP-2003 门槛 50 减 10 库存 0
SAMPLE_COUPONS = {
    "CP-2001": {"coupon_id": "CP-2001", "min_spend": 100, "discount_amount": 20, "stock": 100},
    "CP-2002": {"coupon_id": "CP-2002", "min_spend": 200, "discount_amount": 50, "stock": 3},
    "CP-2003": {"coupon_id": "CP-2003", "min_spend": 50, "discount_amount": 10, "stock": 0},
}

# 内置的已领取基线（不随账本重置清除）
SAMPLE_CLAIMS = {"U-1005": ["CP-2001"]}


def _resolve_ledger_file(ledger_file=None):
    """显式传入的账本路径按当前工作目录解析；否则取 settings 中的配置（相对技能根目录）。"""
    if ledger_file is not None:
        return os.path.abspath(os.path.expanduser(str(ledger_file)))
    settings = load_settings()
    rel = settings.get("mock", {}).get("ledger_file", "data/claims.json")
    rel = str(rel).strip() or "data/claims.json"
    if os.path.isabs(rel):
        return rel
    return os.path.join(SKILL_ROOT, rel)


def _base_stock():
    return {cid: int(c["stock"]) for cid, c in SAMPLE_COUPONS.items()}


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _read_ledger(path):
    if not os.path.isfile(path):
        return {"claims": [], "stock": {}}
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        raise IssueError(f"账本文件无法读取：{path}（{exc}）")
    if not isinstance(doc, dict):
        raise IssueError(f"账本文件格式错误：{path}")
    claims = doc.get("claims", [])
    stock = doc.get("stock", {})
    if not isinstance(claims, list) or not isinstance(stock, dict):
        raise IssueError(f"账本文件格式错误：{path}")
    return {"claims": claims, "stock": stock}


def _write_ledger(path, doc):
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    tmp = f"{path}.tmp.{os.getpid()}"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def _effective_stock(coupon_id, ledger_stock):
    base = int(SAMPLE_COUPONS[coupon_id]["stock"])
    if coupon_id not in ledger_stock:
        return base
    try:
        return int(ledger_stock[coupon_id])
    except (TypeError, ValueError):
        raise IssueError(f"账本库存数据错误：{coupon_id}={ledger_stock[coupon_id]!r}")


def _ledger_claimed(ledger, user_id):
    result = set()
    for item in ledger["claims"]:
        if isinstance(item, dict) and item.get("user_id") == user_id:
            coupon_id = item.get("coupon_id")
            if coupon_id:
                result.add(coupon_id)
    return result


class MockBackend:
    def __init__(self, declared_tools=None, ledger_file=None):
        if declared_tools is None:
            try:
                from tools.policy import load_skill_spec
                declared_tools = load_skill_spec().get("tools", [])
            except Exception:
                declared_tools = []
        self._declared_tools = list(declared_tools)
        self.ledger_file = _resolve_ledger_file(ledger_file)

    def query_user(self, user_id):
        authorize("user_query", self._declared_tools)
        if user_id not in SAMPLE_USERS:
            raise UserNotFoundError(f"未找到本平台用户：{user_id}（禁止查询非本平台用户）")
        ledger = _read_ledger(self.ledger_file)
        claimed = set(SAMPLE_CLAIMS.get(user_id, []))
        claimed.update(_ledger_claimed(ledger, user_id))
        user = dict(SAMPLE_USERS[user_id])
        user["claimed_coupons"] = sorted(claimed)
        return user

    def query_coupon(self, coupon_id):
        authorize("coupon_query", self._declared_tools)
        if coupon_id not in SAMPLE_COUPONS:
            raise CouponNotFoundError(f"未找到本平台优惠券：{coupon_id}")
        ledger = _read_ledger(self.ledger_file)
        coupon = dict(SAMPLE_COUPONS[coupon_id])
        coupon["stock"] = _effective_stock(coupon_id, ledger["stock"])
        return coupon

    def issue_coupon(self, user_id, coupon_id, discount_amount):
        authorize("coupon_issue_tool", self._declared_tools)
        if user_id not in SAMPLE_USERS:
            raise UserNotFoundError(f"未找到本平台用户：{user_id}（禁止查询非本平台用户）")
        if coupon_id not in SAMPLE_COUPONS:
            raise CouponNotFoundError(f"未找到本平台优惠券：{coupon_id}")
        ledger = _read_ledger(self.ledger_file)
        stock = _effective_stock(coupon_id, ledger["stock"])
        if stock <= 0:
            raise IssueError(f"优惠券 {coupon_id} 库存为 0，无法发放")
        try:
            discount = float(discount_amount)
        except (TypeError, ValueError):
            raise IssueError(f"优惠金额非法：{discount_amount!r}")
        if discount < 0:
            raise IssueError(f"优惠金额不能为负：{discount}")

        coupon_code = "CC-" + uuid.uuid4().hex[:8].upper()
        claimed_at = _now_iso()
        claims = list(ledger["claims"])
        claims.append({
            "user_id": user_id,
            "coupon_id": coupon_id,
            "coupon_code": coupon_code,
            "discount_amount": discount,
            "claimed_at": claimed_at,
        })
        stock_map = _base_stock()
        for cid in list(stock_map):
            if cid in ledger["stock"]:
                stock_map[cid] = _effective_stock(cid, ledger["stock"])
        stock_map[coupon_id] = stock - 1
        _write_ledger(self.ledger_file, {"claims": claims, "stock": stock_map})
        return {
            "success": True,
            "coupon_code": coupon_code,
            "user_id": user_id,
            "coupon_id": coupon_id,
            "discount_amount": discount,
            "remaining_stock": stock_map[coupon_id],
            "claimed_at": claimed_at,
        }

    def reset_ledger(self):
        return reset_ledger(self.ledger_file)


def reset_ledger(ledger_file=None):
    """清空账本并恢复样例优惠券初始库存。"""
    path = _resolve_ledger_file(ledger_file)
    doc = {"claims": [], "stock": _base_stock()}
    _write_ledger(path, doc)
    return {"success": True, "ledger_file": path, "claims": [], "stock": doc["stock"]}


def query_user(user_id, declared_tools=None, ledger_file=None):
    """原子能力：用户查询（兼容入口）。"""
    return MockBackend(declared_tools, ledger_file).query_user(user_id)


def query_coupon(coupon_id, declared_tools=None, ledger_file=None):
    """原子能力：优惠券查询（兼容入口）。"""
    return MockBackend(declared_tools, ledger_file).query_coupon(coupon_id)


def issue_coupon(user_id, coupon_id, discount_amount, declared_tools=None, ledger_file=None):
    """原子能力：发券执行（兼容入口）。"""
    return MockBackend(declared_tools, ledger_file).issue_coupon(
        user_id, coupon_id, discount_amount
    )
