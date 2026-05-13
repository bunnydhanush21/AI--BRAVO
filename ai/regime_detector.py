"""
ai/regime_detector.py — AI Bravo Market Regime Classifier

Classifies current market conditions into regimes:
  - TRENDING_UP    : Strong directional move up (ADX > 25, EMA alignment)
  - TRENDING_DOWN  : Strong directional move down
  - RANGING        : Low ADX, price oscillating within a band
  - HIGH_VOLATILITY: ATR expansion, wide candles, regime instability
  - LOW_LIQUIDITY  : Low volume, wide spreads (detected via volume analysis)

Uses Numba-computed features from fast_features.py — no Pandas in the hot path.
"""

import logging
import numpy as np
from typing import Dict, Optional, Tuple
from collections import deque
from numba import njit

log = logging.getLogger("BravoRegime")


@njit(cache=True)
def _calc_adx_components(highs, lows, closes, period=14):
    """
    Compute +DI, -DI, and ADX using Wilder's smoothing.
    Returns: (plus_di, minus_di, adx) — each a single float (latest value).
    """
    n = len(highs)
    if n < period + 1:
        return 0.0, 0.0, 0.0

    # True Range, +DM, -DM
    tr = np.empty(n - 1)
    plus_dm = np.empty(n - 1)
    minus_dm = np.empty(n - 1)

    for i in range(1, n):
        hl = highs[i] - lows[i]
        hc = abs(highs[i] - closes[i - 1])
        lc = abs(lows[i] - closes[i - 1])
        tr[i - 1] = max(hl, hc, lc)

        up = highs[i] - highs[i - 1]
        down = lows[i - 1] - lows[i]

        plus_dm[i - 1] = up if (up > down and up > 0) else 0.0
        minus_dm[i - 1] = down if (down > up and down > 0) else 0.0

    # Wilder smoothing
    atr_s = np.mean(tr[:period])
    pdm_s = np.mean(plus_dm[:period])
    mdm_s = np.mean(minus_dm[:period])

    dx_vals = np.empty(n - period)
    for i in range(period, len(tr)):
        atr_s = atr_s - atr_s / period + tr[i]
        pdm_s = pdm_s - pdm_s / period + plus_dm[i]
        mdm_s = mdm_s - mdm_s / period + minus_dm[i]

        pdi = 100.0 * pdm_s / atr_s if atr_s > 0 else 0.0
        mdi = 100.0 * mdm_s / atr_s if atr_s > 0 else 0.0

        di_sum = pdi + mdi
        dx_vals[i - period] = abs(pdi - mdi) / di_sum * 100 if di_sum > 0 else 0.0

    # ADX = smoothed DX
    if len(dx_vals) < period:
        return 0.0, 0.0, 0.0

    adx = np.mean(dx_vals[:period])
    for i in range(period, len(dx_vals)):
        adx = (adx * (period - 1) + dx_vals[i]) / period

    # Latest +DI and -DI
    pdi_last = 100.0 * pdm_s / atr_s if atr_s > 0 else 0.0
    mdi_last = 100.0 * mdm_s / atr_s if atr_s > 0 else 0.0

    return pdi_last, mdi_last, adx


@njit(cache=True)
def _calc_bb_width(closes, period=20):
    """Bollinger Band width (normalized) — measures volatility regime."""
    n = len(closes)
    if n < period:
        return 0.0

    sma = np.mean(closes[-period:])
    std = np.std(closes[-period:])
    if sma == 0:
        return 0.0
    return (2 * std * 2) / sma  # Width normalized by price


class RegimeDetector:
    """
    Classifies market regime using Numba-optimized technical indicators.
    Operates on raw numpy arrays — no Pandas, no blocking.
    """

    # ADX thresholds
    ADX_TRENDING = 25.0
    ADX_STRONG_TREND = 40.0
    ADX_RANGING = 20.0

    # Volatility thresholds (ATR relative expansion)
    VOL_HIGH_THRESHOLD = 1.5  # ATR > 1.5x 50-period average
    VOL_LOW_THRESHOLD = 0.5   # ATR < 0.5x 50-period average

    # Volume thresholds for liquidity
    VOLUME_LOW_THRESHOLD = 0.4  # Volume < 40% of average

    # History for regime persistence check
    REGIME_HISTORY_LEN = 10

    def __init__(self, memory=None):
        self.memory = memory
        self._regime_history: Dict[str, deque] = {}
        log.info("RegimeDetector initialized.")

    def classify(self, highs: np.ndarray, lows: np.ndarray,
                 closes: np.ndarray, volumes: np.ndarray,
                 asset: str = "UNKNOWN") -> Dict:
        """
        Classify current market regime for an asset.
        
        Args:
            highs, lows, closes, volumes: numpy arrays of OHLCV data
            asset: asset symbol for logging/memory
            
        Returns:
            {
                "regime": str,
                "confidence": float (0-100),
                "adx": float,
                "trend_strength": float,
                "volatility_ratio": float,
                "liquidity_score": float,
                "details": str,
            }
        """
        n = len(closes)
        if n < 50:
            return self._default_regime("insufficient_data")

        # ── 1. ADX + Directional Movement ──
        pdi, mdi, adx = _calc_adx_components(highs, lows, closes)

        # ── 2. Trend direction via EMA alignment ──
        from ai.fast_features import calc_ema_numba
        ema_9 = calc_ema_numba(closes, 9)[-1]
        ema_21 = calc_ema_numba(closes, 21)[-1]
        ema_50 = calc_ema_numba(closes, 50)[-1]

        ema_aligned_bull = ema_9 > ema_21 > ema_50
        ema_aligned_bear = ema_9 < ema_21 < ema_50
        trend_strength = abs(ema_9 - ema_50) / ema_50 * 100 if ema_50 > 0 else 0

        # ── 3. Volatility (ATR expansion ratio) ──
        from ai.fast_features import calc_atr_numba
        atr_arr = calc_atr_numba(highs, lows, closes, 14)
        atr_now = atr_arr[-1] if not np.isnan(atr_arr[-1]) else 0
        # Average ATR over last 50 periods
        atr_recent = atr_arr[-50:]
        atr_avg = np.nanmean(atr_recent) if len(atr_recent) > 0 else atr_now
        vol_ratio = atr_now / atr_avg if atr_avg > 0 else 1.0

        # ── 4. BB Width for volatility confirmation ──
        bb_width = _calc_bb_width(closes)

        # ── 5. Volume (liquidity proxy) ──
        vol_avg = np.mean(volumes[-50:]) if len(volumes) >= 50 else np.mean(volumes)
        vol_now = volumes[-1]
        liquidity_score = vol_now / vol_avg if vol_avg > 0 else 1.0

        # ── REGIME CLASSIFICATION ──
        regime = "RANGING"
        confidence = 50.0
        details = ""

        if vol_ratio >= self.VOL_HIGH_THRESHOLD and bb_width > 0.04:
            regime = "HIGH_VOLATILITY"
            confidence = min(50 + (vol_ratio - 1.0) * 30, 95)
            details = f"ATR expansion {vol_ratio:.2f}x, BB width {bb_width:.4f}"

        elif liquidity_score < self.VOLUME_LOW_THRESHOLD:
            regime = "LOW_LIQUIDITY"
            confidence = min(50 + (1.0 - liquidity_score) * 50, 90)
            details = f"Volume at {liquidity_score:.0%} of average"

        elif adx >= self.ADX_TRENDING:
            if pdi > mdi or ema_aligned_bull:
                regime = "TRENDING_UP"
                confidence = min(50 + (adx - 20) * 1.5, 95)
                details = f"ADX={adx:.1f}, +DI={pdi:.1f} > -DI={mdi:.1f}, EMA bull={ema_aligned_bull}"
            elif mdi > pdi or ema_aligned_bear:
                regime = "TRENDING_DOWN"
                confidence = min(50 + (adx - 20) * 1.5, 95)
                details = f"ADX={adx:.1f}, -DI={mdi:.1f} > +DI={pdi:.1f}, EMA bear={ema_aligned_bear}"
            else:
                regime = "TRENDING_UP" if closes[-1] > ema_50 else "TRENDING_DOWN"
                confidence = 55
                details = f"ADX={adx:.1f} trending, direction uncertain"

        elif adx < self.ADX_RANGING:
            regime = "RANGING"
            confidence = min(50 + (self.ADX_RANGING - adx) * 3, 90)
            details = f"ADX={adx:.1f} < {self.ADX_RANGING}, no directional conviction"

        else:
            # Transitional zone
            regime = "RANGING"
            confidence = 40
            details = f"ADX={adx:.1f} — transitional, no clear regime"

        # ── Persist regime ──
        self._regime_history.setdefault(asset, deque(maxlen=self.REGIME_HISTORY_LEN))
        self._regime_history[asset].append(regime)

        # Regime persistence boost: if same regime for 3+ consecutive readings
        history = self._regime_history[asset]
        if len(history) >= 3 and all(r == regime for r in list(history)[-3:]):
            confidence = min(confidence + 10, 98)
            details += " | Regime confirmed (3+ consecutive)"

        # Log to memory
        if self.memory:
            try:
                self.memory.log_regime(
                    asset=asset,
                    regime=regime,
                    confidence=confidence,
                    volatility=vol_ratio,
                    trend_strength=trend_strength,
                    features={
                        "adx": round(adx, 2),
                        "pdi": round(pdi, 2),
                        "mdi": round(mdi, 2),
                        "bb_width": round(bb_width, 5),
                        "liquidity_score": round(liquidity_score, 3),
                    }
                )
            except Exception as exc:
                log.debug("Regime log error: %s", exc)

        return {
            "regime": regime,
            "confidence": round(confidence, 1),
            "adx": round(adx, 2),
            "trend_strength": round(trend_strength, 4),
            "volatility_ratio": round(vol_ratio, 3),
            "liquidity_score": round(liquidity_score, 3),
            "bb_width": round(bb_width, 5),
            "details": details,
        }

    def get_regime_for_strategy(self, regime_result: Dict) -> Dict:
        """
        Returns strategy modifications based on current regime.
        The engine applies these to dynamically adjust parameters.
        """
        regime = regime_result.get("regime", "RANGING")
        vol_ratio = regime_result.get("volatility_ratio", 1.0)

        mods = {
            "regime": regime,
            "confidence_threshold": 6,      # Minimum confidence to trade
            "allocation_multiplier": 1.0,    # Scale position size
            "sl_multiplier": 1.0,            # Widen/tighten SL
            "tp_multiplier": 1.0,            # Widen/tighten TP
            "prefer_limit_orders": False,     # Use limit vs market
            "trade_frequency_cap": None,      # Max trades per hour
            "skip_trade": False,
        }

        if regime == "TRENDING_UP":
            mods["allocation_multiplier"] = 1.2
            mods["tp_multiplier"] = 1.3      # Let winners run
            mods["sl_multiplier"] = 1.1      # Slightly wider SL
            mods["confidence_threshold"] = 5

        elif regime == "TRENDING_DOWN":
            mods["allocation_multiplier"] = 1.2
            mods["tp_multiplier"] = 1.3
            mods["sl_multiplier"] = 1.1
            mods["confidence_threshold"] = 5

        elif regime == "RANGING":
            mods["allocation_multiplier"] = 0.8  # Reduce size in chop
            mods["tp_multiplier"] = 0.8           # Tighter TP (mean reversion)
            mods["sl_multiplier"] = 0.9
            mods["confidence_threshold"] = 7      # Higher bar to trade

        elif regime == "HIGH_VOLATILITY":
            mods["allocation_multiplier"] = 0.5   # Halve position size
            mods["sl_multiplier"] = 1.5            # Much wider SL
            mods["tp_multiplier"] = 1.5            # Bigger targets
            mods["confidence_threshold"] = 8       # Very high bar
            mods["prefer_limit_orders"] = True
            mods["trade_frequency_cap"] = 3        # Max 3 trades/hour

            if vol_ratio > 2.5:
                mods["skip_trade"] = True
                mods["reason"] = "Extreme volatility — sitting out"

        elif regime == "LOW_LIQUIDITY":
            mods["allocation_multiplier"] = 0.3
            mods["sl_multiplier"] = 1.3
            mods["prefer_limit_orders"] = True
            mods["confidence_threshold"] = 8
            mods["trade_frequency_cap"] = 2

        return mods

    @staticmethod
    def _default_regime(reason: str) -> Dict:
        return {
            "regime": "UNKNOWN",
            "confidence": 0,
            "adx": 0,
            "trend_strength": 0,
            "volatility_ratio": 1.0,
            "liquidity_score": 1.0,
            "bb_width": 0,
            "details": reason,
        }
