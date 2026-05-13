"""
core/guard_pipeline.py — AI Bravo Pre-Execution Guard Pipeline

Inspired by OpenAlice's guard system:
  - Configurable chain of safety checks before any order executes
  - Each guard can PASS or REJECT with a reason
  - Guards run in order; first rejection stops the pipeline
  - Guards are independent, testable, and composable

Built-in guards:
  1. MaxPositionSizeGuard — cap individual position size
  2. CooldownGuard       — minimum time between trades per asset
  3. SymbolWhitelistGuard — only trade approved symbols
  4. MaxOpenPositionsGuard — limit concurrent positions
  5. DrawdownGuard        — halt if drawdown exceeds threshold
  6. SpreadGuard          — reject if spread is abnormally wide
  7. SessionTimeGuard     — block trading during risky sessions
"""

import logging
import time
from datetime import datetime
from typing import Dict, List, Optional, Tuple

log = logging.getLogger("BravoGuard")


class GuardResult:
    """Result of a guard check."""
    __slots__ = ("passed", "guard_name", "reason")

    def __init__(self, passed: bool, guard_name: str, reason: str = ""):
        self.passed = passed
        self.guard_name = guard_name
        self.reason = reason

    def __repr__(self):
        status = "✅ PASS" if self.passed else "❌ REJECT"
        return f"{status} [{self.guard_name}] {self.reason}"


class Guard:
    """Base guard — override `check()` to implement."""

    name: str = "BaseGuard"
    enabled: bool = True

    def check(self, order: Dict, context: Dict) -> GuardResult:
        return GuardResult(True, self.name)


# ──────────────────────────────────────────────────────────────────
# BUILT-IN GUARDS
# ──────────────────────────────────────────────────────────────────

class MaxPositionSizeGuard(Guard):
    """Reject if position size exceeds configured maximum."""

    name = "MaxPositionSize"

    def __init__(self, max_lots: float = 0.5):
        self.max_lots = max_lots

    def check(self, order: Dict, context: Dict) -> GuardResult:
        lots = order.get("amount", 0)
        if lots > self.max_lots:
            return GuardResult(False, self.name,
                               f"Size {lots} exceeds max {self.max_lots}")
        return GuardResult(True, self.name, f"Size {lots} ≤ {self.max_lots}")


class CooldownGuard(Guard):
    """Enforce minimum time between trades per asset."""

    name = "Cooldown"

    def __init__(self, cooldown_seconds: int = 300):
        self.cooldown_seconds = cooldown_seconds
        self._last_trade: Dict[str, float] = {}

    def check(self, order: Dict, context: Dict) -> GuardResult:
        asset = order.get("asset", "")
        now = time.time()
        last = self._last_trade.get(asset, 0)
        elapsed = now - last

        if elapsed < self.cooldown_seconds:
            remaining = int(self.cooldown_seconds - elapsed)
            return GuardResult(False, self.name,
                               f"{asset}: cooldown active, {remaining}s remaining")
        return GuardResult(True, self.name, f"{asset}: cooldown clear")

    def record_trade(self, asset: str):
        """Call after a successful trade execution."""
        self._last_trade[asset] = time.time()


class SymbolWhitelistGuard(Guard):
    """Only allow trading on pre-approved symbols."""

    name = "SymbolWhitelist"

    def __init__(self, allowed: List[str] = None):
        self.allowed = set(s.upper() for s in (allowed or []))

    def check(self, order: Dict, context: Dict) -> GuardResult:
        if not self.allowed:
            return GuardResult(True, self.name, "No whitelist configured — all allowed")

        asset = order.get("asset", "").upper()
        if asset not in self.allowed:
            return GuardResult(False, self.name,
                               f"{asset} not in whitelist: {sorted(self.allowed)}")
        return GuardResult(True, self.name, f"{asset} whitelisted")


class MaxOpenPositionsGuard(Guard):
    """Limit total number of concurrent open positions."""

    name = "MaxOpenPositions"

    def __init__(self, max_positions: int = 5):
        self.max_positions = max_positions

    def check(self, order: Dict, context: Dict) -> GuardResult:
        current = len(context.get("open_positions", []))
        if current >= self.max_positions:
            return GuardResult(False, self.name,
                               f"{current} positions open (max {self.max_positions})")
        return GuardResult(True, self.name,
                           f"{current}/{self.max_positions} positions used")


class DrawdownGuard(Guard):
    """Halt trading if drawdown exceeds threshold."""

    name = "DrawdownHalt"

    def __init__(self, max_drawdown_pct: float = 10.0):
        self.max_drawdown_pct = max_drawdown_pct

    def check(self, order: Dict, context: Dict) -> GuardResult:
        dd = context.get("current_drawdown_pct", 0)
        if dd >= self.max_drawdown_pct:
            return GuardResult(False, self.name,
                               f"Drawdown {dd:.1f}% ≥ halt threshold {self.max_drawdown_pct}%")
        return GuardResult(True, self.name,
                           f"Drawdown {dd:.1f}% < {self.max_drawdown_pct}%")


class SpreadGuard(Guard):
    """Reject if volatility/spread exceeds threshold using real-time ATR."""

    name = "SpreadCheck"

    def __init__(self, max_atr_limit: float = 0.0050):
        # Default limit: 50 pips (for 4-digit pairs)
        self.max_atr_limit = max_atr_limit

    def check(self, order: Dict, context: Dict) -> GuardResult:
        atr = context.get("current_atr", 0.0)
        # Fallback to static multiplier check if ATR isn't available
        if atr == 0.0:
            spread_mult = context.get("spread_multiplier", 1.0)
            if spread_mult > 3.0:
                return GuardResult(False, self.name, f"Static spread {spread_mult}x > 3.0x limit")
            return GuardResult(True, self.name, f"Static spread OK")

        if atr > self.max_atr_limit:
            return GuardResult(False, self.name,
                               f"Extreme Volatility: ATR {atr:.4f} > limit {self.max_atr_limit:.4f}")
        return GuardResult(True, self.name, f"Volatility OK (ATR: {atr:.4f})")


class SessionTimeGuard(Guard):
    """Block trading during risky sessions (e.g., rollover, news blackout)."""

    name = "SessionTime"

    def __init__(self, blocked_hours: List[int] = None):
        # Default: block during daily rollover (00:00-01:00 UTC)
        self.blocked_hours = blocked_hours or [0]

    def check(self, order: Dict, context: Dict) -> GuardResult:
        current_hour = datetime.utcnow().hour
        if current_hour in self.blocked_hours:
            return GuardResult(False, self.name,
                               f"Hour {current_hour:02d} UTC is in blocked session")
        return GuardResult(True, self.name, f"Session clear (hour={current_hour})")


# ──────────────────────────────────────────────────────────────────
# PIPELINE
# ──────────────────────────────────────────────────────────────────

class GuardPipeline:
    """
    Pre-execution guard pipeline.
    Runs all enabled guards in order against an order.
    First rejection halts the pipeline.
    """

    def __init__(self, guards: List[Guard] = None):
        self._guards: List[Guard] = guards or []
        log.info("GuardPipeline initialized with %d guards: %s",
                 len(self._guards),
                 [g.name for g in self._guards])

    def add_guard(self, guard: Guard):
        self._guards.append(guard)
        log.info("Guard added: %s", guard.name)

    def run(self, order: Dict, context: Dict = None) -> Tuple[bool, List[GuardResult]]:
        """
        Run all guards against an order.

        Args:
            order: {"asset": str, "action": str, "amount": float, "price": float, ...}
            context: {"open_positions": [...], "current_drawdown_pct": float, ...}

        Returns:
            (passed: bool, results: [GuardResult])
        """
        if context is None:
            context = {}

        results = []
        for guard in self._guards:
            if not guard.enabled:
                continue
            result = guard.check(order, context)
            results.append(result)
            if not result.passed:
                log.warning("⛔ Guard REJECTED: %s", result)
                return False, results

        return True, results

    def record_execution(self, asset: str):
        """Notify guards that a trade was executed (for cooldown tracking)."""
        for guard in self._guards:
            if isinstance(guard, CooldownGuard):
                guard.record_trade(asset)


def create_default_pipeline(assets: List[str] = None) -> GuardPipeline:
    """Create a production-ready guard pipeline with sensible defaults."""
    guards = [
        MaxPositionSizeGuard(max_lots=1.0),
        CooldownGuard(cooldown_seconds=300),
        MaxOpenPositionsGuard(max_positions=5),
        DrawdownGuard(max_drawdown_pct=10.0),
        SpreadGuard(max_atr_limit=0.0050),
        SessionTimeGuard(blocked_hours=[0]),
    ]

    if assets:
        guards.insert(0, SymbolWhitelistGuard(allowed=assets))

    return GuardPipeline(guards)
