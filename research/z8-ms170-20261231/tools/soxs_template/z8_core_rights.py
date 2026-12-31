"""Identity of a strategy turn, independent of real fills. No trading or external I/O."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Leg:
    symbol: str
    intention: float = 0.
    campaign: int = 0

    def advance(self, target):
        if not math.isfinite(target):
            raise ValueError("策略申请无效")
        fresh = target != 0 and self.intention * target <= 0
        return Leg(self.symbol, target, self.campaign + int(fresh))

    def continues(self, target):
        return self.intention * target > 0

    def buy_class(self, target):
        if not math.isfinite(target) or target <= 0:
            raise ValueError("无新增多头许可")
        if not self.continues(target):
            return "first"
        return "raise" if target > self.intention + 1.e-12 else "drift"


def priority_mask(previous, request, held, goal, scope):
    """Stock still limits free notional, but no longer assigns strategy priority."""
    if len(previous) != 7 or len(request) != 7 or scope not in ("none","crypto","v7","both"):
        raise ValueError("持有资格输入不完整")
    # Only the untouched comparison sleeve uses the old inventory test.
    return [
        Leg(str(i), previous[i]).continues(request[i]) and request[i]*goal[i] > 0
        if scope in ("both", "crypto" if i<4 else "v7") else held[i]*goal[i] > 0.
        for i in range(7)
    ]

