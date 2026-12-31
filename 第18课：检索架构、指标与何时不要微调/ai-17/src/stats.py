"""胜负统计：recall@5 与符号检验（精确双侧二项检验）。"""
import math


def recall5(hits: int, total: int) -> float:
    """recall@5 = 命中题数 / 总题数。"""
    return hits / total if total else 0.0


def sign_test(a_wins: int, b_wins: int, ties: int = 0) -> float:
    """对非平局对做双侧符号检验，H0: A/B 胜率各 0.5。返回 p 值。

    只统计「一方命中另一方未命中」的题（ties 不参与），
    在 n = a_wins + b_wins 个非平局对上，X ~ Binomial(n, 0.5)。
    双侧 p = 2 * min(P(X<=k), P(X>=k))，k = min(a_wins, b_wins)。
    """
    n = a_wins + b_wins
    if n == 0:
        return 1.0  # 没有可判定的对，无法拒绝 H0
    k = min(a_wins, b_wins)
    p = 0.0
    for i in range(k + 1):
        p += math.comb(n, i) * (0.5 ** n)
    return min(1.0, 2.0 * p)
