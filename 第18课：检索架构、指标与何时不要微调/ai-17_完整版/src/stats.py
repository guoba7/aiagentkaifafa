"""胜负统计：recall@5 与符号检验（精确双侧二项检验）。"""
import math


def recall5(hits: int, total: int) -> float:
    return hits / total if total else 0.0


def sign_test(a_wins: int, b_wins: int, ties: int = 0) -> float:
    """对非平局对做双侧符号检验，H0: A/B 胜率各 0.5。返回 p 值。"""
    n = a_wins + b_wins
    if n == 0:
        return 1.0
    k = min(a_wins, b_wins)
    p = 0.0
    for i in range(k + 1):
        p += math.comb(n, i) * (0.5 ** n)
    return min(1.0, 2.0 * p)
