"""Compose risk checks into a single policy evaluation."""

from app.risk.models import RiskCheck, RiskLevel, RiskResult
from app.risk.rate_limit import SlidingWindowRateLimiter
from app.risk.sensitive import SensitiveDataDetector


class RiskPolicy:
    def __init__(
        self,
        max_requests: int = 60,
        window_seconds: float = 60.0,
        detector: SensitiveDataDetector | None = None,
    ) -> None:
        self.rate_limiter = SlidingWindowRateLimiter(max_requests, window_seconds)
        self.detector = detector or SensitiveDataDetector()

    def evaluate(self, key: str, prompt: str) -> RiskResult:
        checks: list[RiskCheck] = []

        if not self.rate_limiter.allow(key):
            checks.append(RiskCheck(name="rate_limit", passed=False, detail="rate limit exceeded"))
            return RiskResult(
                allowed=False,
                level=RiskLevel.HIGH,
                checks=checks,
                reason="rate limit exceeded",
            )
        checks.append(RiskCheck(name="rate_limit", passed=True))

        sensitive = self.detector.detect(prompt)
        if sensitive:
            checks.append(
                RiskCheck(
                    name="sensitive_data",
                    passed=False,
                    detail=f"{len(sensitive)} sensitive item(s) detected",
                )
            )
            return RiskResult(
                allowed=False,
                level=RiskLevel.BLOCK,
                checks=checks,
                reason="sensitive data detected",
                data={"items": sensitive},
            )
        checks.append(RiskCheck(name="sensitive_data", passed=True))

        return RiskResult(allowed=True, level=RiskLevel.LOW, checks=checks, reason="ok")
