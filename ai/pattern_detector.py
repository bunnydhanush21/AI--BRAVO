"""
ai/pattern_detector.py — Pattern Recognition Engine

Hybrid Python/Rust implementation:
  - Uses bravo_core.SignalProcessor (Rust) when available → ~130x faster
  - Falls back to pure Python NumPy implementation otherwise
"""

import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Any

log = logging.getLogger("PatternDetector")

# ── Try Rust acceleration ──
try:
    import bravo_core
    _RUST_SP = True
    log.info("⚡ PatternDetector using Rust SignalProcessor (~130x faster)")
except ImportError:
    _RUST_SP = False
    log.info("🐍 PatternDetector using pure Python fallback")


class PatternDetector:
    """
    Pattern recognition engine with optional Rust acceleration.
    Detects swing points, divergences, support/resistance, and chart patterns.
    """

    def __init__(self, lookback: int = 5):
        """
        Args:
            lookback: Number of candles to look left and right to confirm a swing high/low.
        """
        self.lookback = lookback
        self.active_patterns: Dict[str, Any] = {}

        # Initialize Rust processor if available
        if _RUST_SP:
            self._rust_sp = bravo_core.SignalProcessor(lookback)
        else:
            self._rust_sp = None

    def _find_swings(self, prices: np.ndarray) -> tuple[List[int], List[int]]:
        """Find swing highs and swing lows indices."""
        if self._rust_sp is not None:
            return self._rust_sp.find_swing_points(prices.tolist(), self.lookback)

        # Pure Python fallback
        highs = []
        lows = []
        for i in range(self.lookback, len(prices) - self.lookback):
            window = prices[i - self.lookback : i + self.lookback + 1]
            if prices[i] == max(window):
                highs.append(i)
            if prices[i] == min(window):
                lows.append(i)
        return highs, lows

    def _check_divergence(self, price: np.ndarray, rsi: np.ndarray) -> str:
        """Check for regular bullish/bearish divergence on the most recent swings."""
        if self._rust_sp is not None:
            return self._rust_sp.detect_divergence(price.tolist(), rsi.tolist())

        # Pure Python fallback
        highs, lows = self._find_swings(price)

        if len(lows) >= 2:
            idx1, idx2 = lows[-2], lows[-1]
            if price[idx2] < price[idx1] and rsi[idx2] > rsi[idx1]:
                return "BULLISH_DIVERGENCE"

        if len(highs) >= 2:
            idx1, idx2 = highs[-2], highs[-1]
            if price[idx2] > price[idx1] and rsi[idx2] < rsi[idx1]:
                return "BEARISH_DIVERGENCE"

        return "NONE"

    def _find_support_resistance(self, prices: np.ndarray) -> tuple[float, float]:
        """Find the nearest dynamic Support and Resistance levels based on recent swings."""
        if self._rust_sp is not None:
            return self._rust_sp.find_support_resistance(prices.tolist())

        # Pure Python fallback
        highs, lows = self._find_swings(prices)
        current_price = prices[-1]

        valid_res = [prices[i] for i in highs if prices[i] > current_price]
        nearest_res = min(valid_res) if valid_res else current_price * 1.05

        valid_sup = [prices[i] for i in lows if prices[i] < current_price]
        nearest_sup = max(valid_sup) if valid_sup else current_price * 0.95

        return float(nearest_sup), float(nearest_res)

    def analyze(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Analyze an OHLCV dataframe for patterns.
        Expected columns: open, high, low, close, volume, RSI_14 (optional)
        """
        if len(df) < self.lookback * 2 + 1:
            return {"error": "Not enough data for pattern detection"}

        close_prices = df["close"].values
        rsi_values = (
            df["RSI_14"].values
            if "RSI_14" in df.columns
            else np.zeros_like(close_prices)
        )

        # Use Rust full analysis if available
        if self._rust_sp is not None:
            rsi_list = rsi_values.tolist() if "RSI_14" in df.columns else None
            result = dict(self._rust_sp.analyze(close_prices.tolist(), rsi_list))
            self.active_patterns = result
            return result

        # Pure Python fallback
        support, resistance = self._find_support_resistance(close_prices)
        divergence = (
            self._check_divergence(close_prices, rsi_values)
            if "RSI_14" in df.columns
            else "NONE"
        )

        highs, lows = self._find_swings(close_prices)
        pattern = "NONE"

        if len(highs) >= 2:
            h1, h2 = close_prices[highs[-2]], close_prices[highs[-1]]
            if abs(h1 - h2) / h1 < 0.002:
                pattern = "DOUBLE_TOP"

        if len(lows) >= 2 and pattern == "NONE":
            l1, l2 = close_prices[lows[-2]], close_prices[lows[-1]]
            if abs(l1 - l2) / l1 < 0.002:
                pattern = "DOUBLE_BOTTOM"

        current_price = close_prices[-1]
        distance_to_res = (resistance - current_price) / current_price
        distance_to_sup = (current_price - support) / current_price

        result = {
            "patterns_detected": pattern,
            "divergence": divergence,
            "nearest_support": support,
            "nearest_resistance": resistance,
            "dist_to_support_pct": float(distance_to_sup * 100),
            "dist_to_resistance_pct": float(distance_to_res * 100),
        }
        self.active_patterns = result
        return result
