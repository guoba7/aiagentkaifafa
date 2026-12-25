"""Risk-control result types."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    BLOCK = "block"


@dataclass
class RiskCheck:
    name: str
    passed: bool
    detail: str = ""


@dataclass
class RiskResult:
    allowed: bool
    level: RiskLevel
    checks: list[RiskCheck] = field(default_factory=list)
    reason: str = ""
    data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "level": self.level.value,
            "reason": self.reason,
            "checks": [
                {"name": c.name, "passed": c.passed, "detail": c.detail} for c in self.checks
            ],
            "data": self.data,
        }
