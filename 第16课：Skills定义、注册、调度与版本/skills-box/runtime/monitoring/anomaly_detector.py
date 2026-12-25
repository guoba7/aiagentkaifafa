"""异常检测（基于 z-score 的行为基线）。

实现流程：

    observe(value)
      └─ 增量更新滑动窗口的均值 μ 与标准差 σ（无需存全部历史）

    detect(value)
      ├─ 计算 z = (value - μ) / σ
      └─ |z| > threshold → ANOMALY（含偏离方向与程度）

原理：
- 正常行为建立基线（μ、σ），恶意行为（异常调用频率、异常出网、异常文件访问）
  通常显著偏离基线。
- 增量式 Welford 算法 O(1) 更新 μ/σ，适合实时流。
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class Detection:
    anomaly: bool
    z_score: float
    detail: str


class AnomalyDetector:
    """基于 z-score 的单变量异常检测器（Welford 增量实现）。"""

    def __init__(self, threshold: float = 3.0) -> None:
        self.threshold = threshold
        self._count = 0
        self._mean = 0.0
        self._m2 = 0.0  # 平方差累加，用于计算方差

    def observe(self, value: float) -> None:
        """喂入一个观测值，更新基线。"""
        self._count += 1
        delta = value - self._mean
        self._mean += delta / self._count
        self._m2 += delta * (value - self._mean)

    @property
    def std(self) -> float:
        """样本标准差。"""
        if self._count < 2:
            return 0.0
        return math.sqrt(self._m2 / (self._count - 1))

    @property
    def mean(self) -> float:
        return self._mean

    def detect(self, value: float) -> Detection:
        """判断新观测是否异常。基线不足时返回「数据不足」。"""
        if self._count < 2:
            return Detection(False, 0.0, "基线样本不足，暂不判定")

        # 退化情形：基线完全一致（std=0）时，任何偏离固定基线都是异常
        if self.std == 0.0:
            if value == self._mean:
                return Detection(False, 0.0, "正常")
            return Detection(
                True, float("inf"),
                f"异常：观测值 {value:.2f} 偏离固定基线 {self._mean:.2f}",
            )

        z = (value - self._mean) / self.std
        if abs(z) > self.threshold:
            direction = "偏高" if z > 0 else "偏低"
            return Detection(
                True, z,
                f"异常：观测值 {value:.2f} {direction}（z={z:.2f}，阈值 {self.threshold}）",
            )
        return Detection(False, z, "正常")
