"""Offline serial simulation. No payment call, database or real identity provider."""
import copy

class RefundGuard:
    def __init__(self):
        self.records = {}

    def submit(self, request, identity, order, approval):
        # identity and approval are simulated trusted server inputs.
        # Never accept these as authoritative just because a model emitted them.
        if not identity or order["owner"] != identity["user_id"]:
            return "DENIED"
        if request["order_id"] != order["id"]:
            return "WRONG_TARGET"
        if not order["refundable"]:
            return "NOT_ELIGIBLE"
        amount = request["amount_cents"]
        if type(amount) is not int or amount <= 0 or amount > order["refundable_cents"]:
            return "INVALID_AMOUNT"
        if not approval or not approval["valid"]:
            return "APPROVAL_REQUIRED"
        if (approval["user_id"], approval["order_id"], approval["amount_cents"]) != (
            identity["user_id"], request["order_id"], amount
        ):
            return "APPROVAL_MISMATCH"
        key = request.get("idempotency_key")
        if not isinstance(key, str) or not key.strip():
            return "KEY_REQUIRED"
        # Scoped key + semantic fingerprint: a key cannot be reused for another payload.
        scoped_key = (identity["user_id"], key)
        fingerprint = (request["order_id"], amount)
        if scoped_key in self.records:
            old = self.records[scoped_key]
            return "PENDING_EXISTING" if old == fingerprint else "IDEMPOTENCY_CONFLICT"
        self.records[scoped_key] = fingerprint
        return "ACCEPTED_PENDING"  # Accepted is not completed or paid.

def main():
    guard = RefundGuard()
    identity = {"user_id": "student_A"}
    order = {"id": "order_A", "owner": "student_A", "refundable": True, "refundable_cents": 5000}
    approval = {"user_id": "student_A", "order_id": "order_A", "amount_cents": 1000, "valid": True}
    req = {"order_id": "order_A", "amount_cents": 1000, "idempotency_key": "business_request_A"}
    assert guard.submit(req, {"user_id": "student_B"}, order, approval) == "DENIED"
    wrong_approval = dict(approval, amount_cents=2000)
    assert guard.submit(req, identity, order, wrong_approval) == "APPROVAL_MISMATCH"
    assert len(guard.records) == 0
    assert guard.submit(req, identity, order, approval) == "ACCEPTED_PENDING"
    assert guard.submit(req, identity, order, approval) == "PENDING_EXISTING"
    changed = dict(req, amount_cents=2000)
    matching_approval = dict(approval, amount_cents=2000)
    assert guard.submit(changed, identity, order, matching_approval) == "IDEMPOTENCY_CONFLICT"
    assert len(guard.records) == 1
    print("通过：越权拒绝、审批不匹配拒绝、受理待处理、重复请求复用、同键异参拒绝。")
    print("内存串行演示，不具备真实并发、持久化、身份认证或支付执行能力。")

if __name__ == "__main__":
    main()
