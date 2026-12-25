"""Metrics on supplied labels. No model judge or real RAG evaluation."""
import math

def unique(items):
    return list(dict.fromkeys(items))

def recall_at_k(ranked, relevant, k):
    if k <= 0:
        raise ValueError("k must be positive")
    if not relevant:
        return None  # Undefined for no gold relevant items; do not silently count as success.
    return len(set(unique(ranked)[:k]) & set(relevant)) / len(set(relevant))

def rr_at_k(ranked, relevant, k):
    if k <= 0:
        raise ValueError("k must be positive")
    return next((1/i for i,x in enumerate(unique(ranked)[:k], 1) if x in relevant), 0.0)

def ndcg_at_k(ranked, grades, k):
    if k <= 0 or any(v < 0 for v in grades.values()):
        raise ValueError("Require k > 0 and nonnegative relevance grades")
    def dcg(values):
        return sum((2**v - 1)/math.log2(i+1) for i,v in enumerate(values, 1))
    actual = [grades.get(x, 0) for x in unique(ranked)[:k]]
    ideal = sorted(grades.values(), reverse=True)[:k]
    den = dcg(ideal)
    return dcg(actual)/den if den else 0.0  # Explicit convention for this exercise.

def faithfulness(supported_labels):
    if not supported_labels:
        return None  # No assessable claims: report separately, not automatically perfect.
    if any(type(x) is not bool for x in supported_labels):
        raise ValueError("Supply already reviewed boolean claim labels")
    return sum(supported_labels)/len(supported_labels)

def main():
    ranked = ["X","A","Y","B","Z"]
    gold = {"A","B"}
    assert recall_at_k(ranked,gold,3) == 0.5
    assert recall_at_k(ranked,gold,5) == 1.0
    assert rr_at_k(ranked,gold,5) == 0.5
    mrr = sum([1.0,0.5,0.0])/3
    assert mrr == 0.5
    ndcg = ndcg_at_k(["X","A","B"], {"X":0,"A":2,"B":1}, 3)
    assert abs(ndcg - 0.6590018048024133) < 1e-9
    assert ndcg_at_k(["X"], {}, 3) == 0.0
    assert recall_at_k(["X"],set(),3) is None
    assert faithfulness([]) is None
    assert faithfulness([True,True,False]) == 2/3
    print(f"Recall@3=0.500; Recall@5=1.000; RR@5=0.500; MRR={mrr:.3f}")
    print(f"nDCG@3={ndcg:.6f}; 忠实性=2/3={faithfulness([True,True,False]):.2%}")
    print("本脚本不生成相关性或主张支持标签；标签必须先按口径标注和复核。")

if __name__ == "__main__":
    main()
