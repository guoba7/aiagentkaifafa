"""A deterministic baseline, deliberately NOT an autonomous Agent."""
import json

def route(request):
    if request["intent"] == "policy":
        return {"path": "fixed_rag", "steps": ["filter", "retrieve", "answer_with_sources"]}
    if request["intent"] == "refund":
        return {"path": "controlled_workflow", "steps": ["clarify", "authorize", "approve", "execute", "query_status"]}
    return {"path": "manual_review", "steps": ["collect_known_facts", "escalate"]}

def main():
    cases = [
        {"intent": "policy", "text": "查询当前有效政策"},
        {"intent": "refund", "text": "提交退款申请"},
        {"intent": "investigate", "text": "两套系统的记录不一致"},
    ]
    outputs = [route(x) for x in cases]
    assert [x["path"] for x in outputs] == ["fixed_rag", "controlled_workflow", "manual_review"]
    for q, a in zip(cases, outputs):
        print(json.dumps({"request":q, "result":a}, ensure_ascii=False))
    print("规则固定选择路径；没有调用模型、向量库或真实业务接口。")

if __name__ == "__main__":
    main()
