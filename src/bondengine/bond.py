"""Term-sheet model with strict validation (fail loudly on malformed input)."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from .daycount import DayCount

VALID_FREQ = (1, 2, 4, 12)


@dataclass(frozen=True)
class Bond:
    maturity: date
    coupon_rate: float          # annual, decimal (0.07 = 7%); 0 => zero-coupon
    frequency: int = 2          # coupons per year
    day_count: DayCount = DayCount.D30_360_US
    face: float = 100.0
    redemption: float = 100.0   # per `face`; allows premium/discount redemption

    def __post_init__(self):
        if not isinstance(self.maturity, date):
            raise TypeError("maturity must be a datetime.date")
        if self.frequency not in VALID_FREQ:
            raise ValueError(f"frequency must be one of {VALID_FREQ}")
        if not (0.0 <= self.coupon_rate < 1.0):
            raise ValueError("coupon_rate must be in [0, 1)")
        if self.face <= 0 or self.redemption <= 0:
            raise ValueError("face and redemption must be positive")
        if not isinstance(self.day_count, DayCount):
            object.__setattr__(self, "day_count", DayCount(self.day_count))

    @classmethod
    def from_dict(cls, d: dict) -> "Bond":
        return cls(
            maturity=date.fromisoformat(d["maturity"]),
            coupon_rate=float(d["coupon_rate"]),
            frequency=int(d.get("frequency", 2)),
            day_count=DayCount(d.get("day_count", "30/360")),
            face=float(d.get("face", 100.0)),
            redemption=float(d.get("redemption", 100.0)),
        )
