"""
ai/execution_optimizer.py — AI Bravo Execution Intelligence

Optimizes trade execution:
  - Spread spike detection (reject during wide spreads)
  - Slippage estimation and tracking
  - Optimal order type selection (market vs limit)
  - Execution timing optimization
  - Pre-calculated signal caching for minimal latency
"""

import logging
import time
from typing import Dict, Optional, Tuple
from collections import deque

log = logging.getLogger("BravoExec")


class ExecutionOptimizer:
    """
    Minimizes execution costs and latency.
    Tracks spread history, slippage, and recommends order types.
    """

    # Maximum allowed spread (as percentage of price)
    MAX_SPREAD_PCT = 0.05   # 5 bps
    # Spread spike threshold (relative to average)
    SPREAD_SPIKE_RATIO = 2.5
    # Pre-signal cache TTL
    SIGNAL_CACHE_TTL_SEC = 30

    def __init__(self, memory=None):
        self.memory = memory

        # Per-asset spread tracking
        self._spread_history: Dict[str, deque] = {}
        self._slippage_history: Dict[str, deque] = {}

        # Pre-calculated signal cache
        self._signal_cache: Dict[str, Dict] = {}
        self._cache_timestamps: Dict[str, float] = {}

        # Execution stats
        self._total_executions = 0
        self._rejected_for_spread = 0
        self._total_slippage_cost = 0.0

        log.info("ExecutionOptimizer initialized.")

    # ──────────────────────────────────────────────────────────────────
    # SPREAD ANALYSIS
    # ──────────────────────────────────────────────────────────────────

    def record_spread(self, asset: str, bid: float, ask: float):
        """Record a bid/ask spread observation."""
        if bid <= 0 or ask <= 0:
            return
        spread = ask - bid
        spread_pct = spread / ((bid + ask) / 2) * 100

        self._spread_history.setdefault(asset, deque(maxlen=200))
        self._spread_history[asset].append({
            "spread": spread,
            "spread_pct": spread_pct,
            "timestamp": time.time(),
        })

    def check_spread(self, asset: str, bid: float = 0, ask: float = 0) -> Dict:
        """
        Check if current spread is acceptable for trading.
        Returns: {ok: bool, spread_pct: float, avg_spread_pct: float, reason: str}
        """
        if bid > 0 and ask > 0:
            self.record_spread(asset, bid, ask)
            spread_pct = (ask - bid) / ((bid + ask) / 2) * 100
        else:
            # Use last known spread
            history = self._spread_history.get(asset, deque())
            if not history:
                return {"ok": True, "spread_pct": 0, "avg_spread_pct": 0,
                        "reason": "No spread data — allowing trade"}
            spread_pct = history[-1]["spread_pct"]

        # Average spread
        history = self._spread_history.get(asset, deque())
        if len(history) < 5:
            avg_spread_pct = spread_pct
        else:
            avg_spread_pct = sum(h["spread_pct"] for h in history) / len(history)

        result = {
            "ok": True,
            "spread_pct": round(spread_pct, 5),
            "avg_spread_pct": round(avg_spread_pct, 5),
            "reason": "",
        }

        # Check absolute spread
        if spread_pct > self.MAX_SPREAD_PCT:
            result["ok"] = False
            result["reason"] = f"Spread {spread_pct:.4f}% exceeds max {self.MAX_SPREAD_PCT}%"
            self._rejected_for_spread += 1

        # Check for spike (relative to average)
        elif avg_spread_pct > 0 and spread_pct > avg_spread_pct * self.SPREAD_SPIKE_RATIO:
            result["ok"] = False
            result["reason"] = (
                f"Spread spike: {spread_pct:.4f}% vs avg {avg_spread_pct:.4f}% "
                f"({spread_pct / avg_spread_pct:.1f}x)"
            )
            self._rejected_for_spread += 1

        return result

    # ──────────────────────────────────────────────────────────────────
    # SLIPPAGE TRACKING
    # ──────────────────────────────────────────────────────────────────

    def record_slippage(self, asset: str, expected_price: float,
                         fill_price: float, action: str):
        """Record slippage after a fill."""
        if expected_price <= 0:
            return

        slippage = abs(fill_price - expected_price) / expected_price * 100
        is_adverse = (
            (action == "BUY" and fill_price > expected_price) or
            (action == "SELL" and fill_price < expected_price)
        )

        self._slippage_history.setdefault(asset, deque(maxlen=100))
        self._slippage_history[asset].append({
            "slippage_pct": slippage,
            "adverse": is_adverse,
            "expected": expected_price,
            "filled": fill_price,
            "timestamp": time.time(),
        })

        self._total_slippage_cost += abs(fill_price - expected_price)

        if slippage > 0.1:
            log.warning(
                "⚠️ High slippage on %s: %.4f%% (%s) expected=%.5f filled=%.5f",
                asset, slippage, "adverse" if is_adverse else "favorable",
                expected_price, fill_price,
            )

        return slippage

    def get_avg_slippage(self, asset: str) -> float:
        """Average slippage percentage for an asset."""
        history = self._slippage_history.get(asset, deque())
        if not history:
            return 0.0
        return sum(h["slippage_pct"] for h in history) / len(history)

    # ──────────────────────────────────────────────────────────────────
    # ORDER TYPE RECOMMENDATION
    # ──────────────────────────────────────────────────────────────────

    def recommend_order_type(self, asset: str, regime: Dict = None,
                              confidence: float = 50) -> Dict:
        """
        Recommend market vs limit order based on conditions.
        
        Returns:
            {
                "order_type": "market" | "limit",
                "limit_offset_pct": float (if limit),
                "reason": str,
            }
        """
        avg_slip = self.get_avg_slippage(asset)
        spread_data = self.check_spread(asset)

        # Default to market order
        result = {
            "order_type": "market",
            "limit_offset_pct": 0,
            "reason": "Standard market execution",
        }

        # Use limit orders in specific conditions
        use_limit = False
        offset = 0.0

        # High slippage history → limit order
        if avg_slip > 0.05:
            use_limit = True
            offset = avg_slip * 0.5  # Offset by half the avg slippage
            result["reason"] = f"High avg slippage ({avg_slip:.4f}%) — using limit"

        # Wide spread → limit order
        if spread_data["spread_pct"] > 0.02:
            use_limit = True
            offset = max(offset, spread_data["spread_pct"] * 0.3)
            result["reason"] = f"Wide spread ({spread_data['spread_pct']:.4f}%) — using limit"

        # High volatility regime → limit order
        if regime and regime.get("regime") == "HIGH_VOLATILITY":
            use_limit = True
            offset = max(offset, 0.02)
            result["reason"] = "High volatility regime — using limit"

        # Low liquidity → limit order with wider offset
        if regime and regime.get("regime") == "LOW_LIQUIDITY":
            use_limit = True
            offset = max(offset, 0.03)
            result["reason"] = "Low liquidity — using limit with wider offset"

        # Very high confidence → market for speed
        if confidence >= 85 and not use_limit:
            result["reason"] = "High confidence — market order for speed"

        if use_limit:
            result["order_type"] = "limit"
            result["limit_offset_pct"] = round(offset, 4)

        return result

    # ──────────────────────────────────────────────────────────────────
    # SIGNAL PRE-CACHING
    # ──────────────────────────────────────────────────────────────────

    def cache_signal(self, asset: str, signal: Dict):
        """Pre-cache a calculated signal for fast retrieval."""
        self._signal_cache[asset] = signal
        self._cache_timestamps[asset] = time.time()

    def get_cached_signal(self, asset: str) -> Optional[Dict]:
        """Retrieve a cached signal if still valid (within TTL)."""
        ts = self._cache_timestamps.get(asset, 0)
        if time.time() - ts > self.SIGNAL_CACHE_TTL_SEC:
            return None
        return self._signal_cache.get(asset)

    def invalidate_cache(self, asset: str = None):
        """Invalidate signal cache for an asset or all assets."""
        if asset:
            self._signal_cache.pop(asset, None)
            self._cache_timestamps.pop(asset, None)
        else:
            self._signal_cache.clear()
            self._cache_timestamps.clear()

    # ──────────────────────────────────────────────────────────────────
    # EXECUTION TIMING
    # ──────────────────────────────────────────────────────────────────

    def should_delay_execution(self, asset: str) -> Tuple[bool, float, str]:
        """
        Check if execution should be delayed (e.g., spread normalizing).
        Returns: (should_delay, delay_seconds, reason)
        """
        spread = self.check_spread(asset)
        if not spread["ok"]:
            # Wait for spread to normalize
            return True, 2.0, f"Spread spike — waiting 2s ({spread['reason']})"

        return False, 0, ""

    # ──────────────────────────────────────────────────────────────────
    # REPORTING
    # ──────────────────────────────────────────────────────────────────

    def get_execution_report(self) -> Dict:
        """Execution quality summary."""
        report = {
            "total_executions": self._total_executions,
            "rejected_for_spread": self._rejected_for_spread,
            "total_slippage_cost": round(self._total_slippage_cost, 4),
            "per_asset": {},
        }

        for asset in set(list(self._spread_history.keys()) +
                         list(self._slippage_history.keys())):
            spread_hist = self._spread_history.get(asset, deque())
            slip_hist = self._slippage_history.get(asset, deque())

            report["per_asset"][asset] = {
                "avg_spread_pct": (
                    round(sum(h["spread_pct"] for h in spread_hist) / len(spread_hist), 5)
                    if spread_hist else 0
                ),
                "avg_slippage_pct": (
                    round(sum(h["slippage_pct"] for h in slip_hist) / len(slip_hist), 5)
                    if slip_hist else 0
                ),
                "adverse_fills": sum(1 for h in slip_hist if h["adverse"]),
                "total_fills": len(slip_hist),
            }

        return report
