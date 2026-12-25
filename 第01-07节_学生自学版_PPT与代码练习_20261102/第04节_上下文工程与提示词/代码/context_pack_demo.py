"""Deterministic evidence eligibility. Not a tokenizer, LLM or permission service."""
from datetime import date
import json

def build_pack(question, trusted_tenant, day, docs):
    today = date.fromisoformat(day)
    valid = []
    rejected = []
    for d in docs:
        eligible = (
            d["tenant"] == trusted_tenant
            and d["status"] == "active"
            and date.fromisoformat(d["valid_from"]) <= today
            and today <= date.fromisoformat(d["valid_to"])
        )
        if eligible:
            valid.append({k:d[k] for k in ["id", "text", "version", "source"]})
        else:
            rejected.append(d["id"])
    pack = {
        "current_goal": question,
        "allowed_action": "answer_only",
        "evidence": valid,
        "missing_evidence": not bool(valid),
    }
    # rejected IDs are server-side diagnostic information, not returned to end users.
    return pack, rejected

def main():
    base = {"tenant":"A", "status":"active", "valid_from":"2026-01-01", "valid_to":"2026-12-31", "source":"fictional-policy", "version":"v2", "text":"示例条款：只咨询，不自动提交操作。"}
    docs = [dict(base, id="current"), dict(base, id="expired", valid_to="2026-10-01"),
            dict(base, id="future", valid_from="2026-12-01"), dict(base, id="other_tenant", tenant="B")]
    pack, rejected = build_pack("仅查询资格", "A", "2026-11-02", docs)
    assert [d["id"] for d in pack["evidence"]] == ["current"]
    assert set(rejected) == {"expired", "future", "other_tenant"}
    missing, _ = build_pack("仅查询资格", "A", "2027-01-01", docs)
    assert missing["missing_evidence"] is True and missing["evidence"] == []
    print(json.dumps(pack, ensure_ascii=False, indent=2))
    print("通过：范围、有效期、未生效和无证据用例。身份必须由上游可信认证提供。")

if __name__ == "__main__":
    main()
