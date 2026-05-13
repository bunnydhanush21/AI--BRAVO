"""
ai/signal_engine.py — FundingPips AI Signal Engine

Multi-timeframe analysis producing high-confidence institutional signals.
Every signal includes: entry, SL, TP, risk%, confidence score.

Analysis stack:
  - EMA alignment (9/21/50/200) across M15 + H1 + H4
  - ADX trend strength filter (min 25)
  - Order Block detection (last significant imbalance candle)
  - Liquidity sweep detection (grab above/below swing highs/lows)
  - Market structure (HH/HL = bullish, LH/LL = bearish)
  - Volume confirmation (OBV divergence)
  - ATR volatility filter (no trade if ATR > 2× average)
  - Minimum R:R 1:2 enforced at signal level
"""

import logging
import numpy as np
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field

log = logging.getLogger("SignalEngine")


# ─────────────────────────────────────────────────────────────────
# SIGNAL DATACLASS
# ─────────────────────────────────────────────────────────────────
@dataclass
class TradeSignal:
    asset:          str
    action:         str          # "BUY" | "SELL" | "HOLD"
    entry:          float
    sl:             float
    tp:             float
    sl_pips:        float
    tp_pips:        float
    rr_ratio:       float
    risk_pct:       float        # 0.25 – 0.5
    confidence:     int          # 0 – 100
    timeframe:      str
    reasons:        List[str] = field(default_factory=list)
    order_block:    Optional[Dict] = None
    liquidity_grab: bool = False

    @property
    def is_valid(self) -> bool:
        return (
            self.action in ("BUY", "SELL")
            and self.sl > 0
            and self.tp > 0
            and self.rr_ratio >= 2.0
            and self.confidence >= 65
        )

    def to_dict(self) -> dict:
        return {
            "asset":          self.asset,
            "action":         self.action,
            "entry":          round(self.entry, 5),
            "sl":             round(self.sl, 5),
            "tp":             round(self.tp, 5),
            "sl_pips":        round(self.sl_pips, 1),
            "tp_pips":        round(self.tp_pips, 1),
            "rr_ratio":       round(self.rr_ratio, 2),
            "risk_pct":       self.risk_pct,
            "confidence":     self.confidence,
            "timeframe":      self.timeframe,
            "reasons":        self.reasons,
            "liquidity_grab": self.liquidity_grab,
            "valid":          self.is_valid,
        }


# ─────────────────────────────────────────────────────────────────
# INDICATOR HELPERS  (pure numpy — no pandas)
# ─────────────────────────────────────────────────────────────────
def _ema(closes: np.ndarray, period: int) -> np.ndarray:
    k = 2 / (period + 1)
    out = np.empty_like(closes)
    out[0] = closes[0]
    for i in range(1, len(closes)):
        out[i] = closes[i] * k + out[i - 1] * (1 - k)
    return out


def _atr(highs, lows, closes, period=14) -> np.ndarray:
    n = len(closes)
    tr = np.empty(n)
    tr[0] = highs[0] - lows[0]
    for i in range(1, n):
        tr[i] = max(highs[i] - lows[i],
                    abs(highs[i] - closes[i - 1]),
                    abs(lows[i] - closes[i - 1]))
    atr = np.empty(n)
    atr[:period] = np.mean(tr[:period])
    for i in range(period, n):
        atr[i] = atr[i - 1] * (period - 1) / period + tr[i] / period
    return atr


def _adx(highs, lows, closes, period=14) -> float:
    n = len(closes)
    if n < period + 2:
        return 0.0
    tr = plus_dm = minus_dm = 0.0
    dx_vals = []
    for i in range(1, n):
        h, l, pc = highs[i], lows[i], closes[i - 1]
        cur_tr   = max(h - l, abs(h - pc), abs(l - pc))
        up       = h - highs[i - 1]
        down     = lows[i - 1] - l
        p_dm     = up   if (up > down and up > 0)   else 0.0
        m_dm     = down if (down > up and down > 0) else 0.0
        tr       = tr * (period - 1) / period + cur_tr
        plus_dm  = plus_dm  * (period - 1) / period + p_dm
        minus_dm = minus_dm * (period - 1) / period + m_dm
        pdi = 100 * plus_dm  / tr if tr > 0 else 0.0
        mdi = 100 * minus_dm / tr if tr > 0 else 0.0
        s   = pdi + mdi
        dx_vals.append(abs(pdi - mdi) / s * 100 if s > 0 else 0.0)
    return float(np.mean(dx_vals[-period:])) if dx_vals else 0.0


def _swing_highs_lows(highs, lows, lookback=5) -> Tuple[List[float], List[float]]:
    """Returns (swing_highs, swing_lows) as price lists."""
    sh, sl = [], []
    for i in range(lookback, len(highs) - lookback):
        if highs[i] == max(highs[i - lookback: i + lookback + 1]):
            sh.append(highs[i])
        if lows[i] == min(lows[i - lookback: i + lookback + 1]):
            sl.append(lows[i])
    return sh, sl


def _detect_order_block(opens, highs, lows, closes,
                         direction: str, lookback: int = 20) -> Optional[Dict]:
    """
    Find the last significant order block candle.
    Bullish OB: last bearish candle before strong bullish move.
    Bearish OB: last bullish candle before strong bearish move.
    """
    n = len(closes)
    if n < lookback + 3:
        return None
    for i in range(n - 3, n - lookback - 1, -1):
        body = abs(closes[i] - opens[i])
        rng  = highs[i] - lows[i]
        if rng == 0:
            continue
        body_pct = body / rng
        if body_pct < 0.5:
            continue
        if direction == "BUY":
            # Bearish candle (red) followed by bullish move
            if closes[i] < opens[i] and closes[i + 1] > opens[i + 1]:
                return {"top": highs[i], "bottom": lows[i], "index": i}
        else:
            # Bullish candle (green) followed by bearish move
            if closes[i] > opens[i] and closes[i + 1] < opens[i + 1]:
                return {"top": highs[i], "bottom": lows[i], "index": i}
    return None


def _detect_liquidity_grab(closes, highs, lows,
                            direction: str, lookback: int = 10) -> bool:
    """
    Liquidity grab: price swept above recent swing high (then reversed)
    or swept below recent swing low (then reversed).
    """
    n = len(closes)
    if n < lookback + 2:
        return False
    recent_high = max(highs[-lookback - 1:-1])
    recent_low  = min(lows[-lookback - 1:-1])
    last_high   = highs[-1]
    last_low    = lows[-1]
    last_close  = closes[-1]
    if direction == "BUY":
        # Swept below swing low then closed back above → bullish grab
        return last_low < recent_low and last_close > recent_low
    else:
        # Swept above swing high then closed back below → bearish grab
        return last_high > recent_high and last_close < recent_high


def _market_structure(closes, highs, lows) -> str:
    """Returns 'BULLISH', 'BEARISH', or 'NEUTRAL'."""
    sh, sl = _swing_highs_lows(highs, lows)
    if len(sh) >= 2 and len(sl) >= 2:
        if sh[-1] > sh[-2] and sl[-1] > sl[-2]:
            return "BULLISH"   # HH + HL
        if sh[-1] < sh[-2] and sl[-1] < sl[-2]:
            return "BEARISH"   # LH + LL
    return "NEUTRAL"


# ─────────────────────────────────────────────────────────────────
# SIGNAL ENGINE
# ─────────────────────────────────────────────────────────────────
class SignalEngine:
    """
    Produces institutional-quality trade signals with strict filters.

    Usage:
        engine = SignalEngine()
        signal = engine.evaluate(asset, candles_h1, candles_m15)
    """

    MIN_ADX        = 22.0
    MIN_CONFIDENCE = 65
    MIN_RR         = 2.0
    ATR_SPIKE_MULT = 2.0      # Skip if ATR > 2× its 50-period average
    RISK_PCT_BASE  = 0.5      # Base risk % per trade
    RISK_PCT_LOW   = 0.25     # Reduced when confidence < 75

    def __init__(self):
        log.info("SignalEngine initialised — Min RR=%.1f, Min Confidence=%d",
                 self.MIN_RR, self.MIN_CONFIDENCE)

    # ──────────────────────────────────────
    # MAIN ENTRY
    # ──────────────────────────────────────
    def evaluate(self, asset: str,
                 candles_h1:  List[Dict],
                 candles_m15: List[Dict],
                 candles_h4:  List[Dict] = None) -> TradeSignal:
        """
        Run full multi-timeframe analysis.
        Returns a TradeSignal (check signal.is_valid before trading).
        """
        def _arr(candles, key):
            return np.array([c[key] for c in candles], dtype=float)

        # H1 arrays
        h1_o = _arr(candles_h1, "open")
        h1_h = _arr(candles_h1, "high")
        h1_l = _arr(candles_h1, "low")
        h1_c = _arr(candles_h1, "close")

        # M15 arrays
        m15_h = _arr(candles_m15, "high")
        m15_l = _arr(candles_m15, "low")
        m15_c = _arr(candles_m15, "close")
        m15_o = _arr(candles_m15, "open")

        reasons   = []
        score     = 0
        direction = "HOLD"

        # ── 1. EMA alignment (H1) ──────────────────────
        e9   = _ema(h1_c, 9)[-1]
        e21  = _ema(h1_c, 21)[-1]
        e50  = _ema(h1_c, 50)[-1]
        e200 = _ema(h1_c, 200)[-1] if len(h1_c) >= 200 else e50

        bull_ema = e9 > e21 > e50 > e200
        bear_ema = e9 < e21 < e50 < e200

        if bull_ema:
            score += 20
            reasons.append("EMA aligned bullish (9>21>50>200)")
            direction = "BUY"
        elif bear_ema:
            score += 20
            reasons.append("EMA aligned bearish (9<21<50<200)")
            direction = "SELL"
        elif e9 > e21 > e50:
            score += 12
            reasons.append("EMA partially aligned bullish")
            direction = "BUY"
        elif e9 < e21 < e50:
            score += 12
            reasons.append("EMA partially aligned bearish")
            direction = "SELL"
        else:
            reasons.append("EMA: no alignment — HOLD")
            return self._hold_signal(asset, h1_c[-1], reasons)

        # ── 2. ADX trend strength ──────────────────────
        adx = _adx(h1_h, h1_l, h1_c)
        if adx >= 30:
            score += 20
            reasons.append(f"ADX={adx:.1f} — strong trend")
        elif adx >= self.MIN_ADX:
            score += 10
            reasons.append(f"ADX={adx:.1f} — moderate trend")
        else:
            reasons.append(f"ADX={adx:.1f} < {self.MIN_ADX} — no trend")
            return self._hold_signal(asset, h1_c[-1], reasons)

        # ── 3. Market structure (H1) ───────────────────
        structure = _market_structure(h1_c, h1_h, h1_l)
        if (structure == "BULLISH" and direction == "BUY") or \
           (structure == "BEARISH" and direction == "SELL"):
            score += 15
            reasons.append(f"Market structure: {structure} ✅")
        elif structure == "NEUTRAL":
            reasons.append("Market structure: NEUTRAL — partial score")
            score += 5
        else:
            score -= 10
            reasons.append(f"Market structure: {structure} conflicts with direction")

        # ── 4. ATR volatility filter ───────────────────
        h1_atr  = _atr(h1_h, h1_l, h1_c)
        atr_now = h1_atr[-1]
        atr_avg = np.mean(h1_atr[-50:]) if len(h1_atr) >= 50 else atr_now
        vol_mult = atr_now / atr_avg if atr_avg > 0 else 1.0

        if vol_mult > self.ATR_SPIKE_MULT:
            reasons.append(f"ATR spike {vol_mult:.1f}× avg — SKIP")
            return self._hold_signal(asset, h1_c[-1], reasons)
        elif vol_mult > 1.5:
            reasons.append(f"ATR elevated {vol_mult:.1f}× — reduced risk")
            score -= 5
        else:
            score += 10
            reasons.append(f"ATR normal ({vol_mult:.1f}×)")

        # ── 5. Order block detection (M15) ────────────
        ob = _detect_order_block(m15_o, m15_h, m15_l, m15_c, direction)
        if ob:
            score += 15
            reasons.append(f"Order block found @ {ob['bottom']:.5f}–{ob['top']:.5f}")
        else:
            reasons.append("No order block found")

        # ── 6. Liquidity grab (M15) ───────────────────
        liq_grab = _detect_liquidity_grab(m15_c, m15_h, m15_l, direction)
        if liq_grab:
            score += 15
            reasons.append("Liquidity grab / sweep confirmed ✅")

        # ── 7. Volume confirmation (simple OBV delta) ─
        if "volume" in candles_h1[0]:
            vols  = np.array([c.get("volume", 0) for c in candles_h1], dtype=float)
            obv   = np.where(np.diff(h1_c) > 0, vols[1:], -vols[1:]).sum()
            if (direction == "BUY" and obv > 0) or (direction == "SELL" and obv < 0):
                score += 5
                reasons.append("Volume confirms direction")

        # ── 8. H4 bias check ──────────────────────────
        if candles_h4 and len(candles_h4) >= 50:
            h4_c  = _arr(candles_h4, "close")
            h4e50 = _ema(h4_c, 50)[-1]
            if (direction == "BUY" and h4_c[-1] > h4e50) or \
               (direction == "SELL" and h4_c[-1] < h4e50):
                score += 10
                reasons.append("H4 bias aligned")
            else:
                score -= 5
                reasons.append("H4 bias conflicts — reduced confidence")

        # ── CONFIDENCE SCORE ──────────────────────────
        confidence = min(max(score, 0), 100)
        if confidence < self.MIN_CONFIDENCE:
            reasons.append(f"Confidence {confidence} < {self.MIN_CONFIDENCE} — HOLD")
            return self._hold_signal(asset, h1_c[-1], reasons)

        # ── ENTRY / SL / TP CALCULATION ───────────────
        entry  = m15_c[-1]
        pip    = 0.0001 if entry < 50 else 0.01   # JPY pairs, metals

        # SL: ATR-based with market structure buffer
        sl_dist = max(atr_now * 1.5, abs(m15_h[-1] - m15_l[-1]) * 1.2)
        sl_pips = sl_dist / pip

        # TP: minimum 2× SL distance
        tp_dist = sl_dist * self.MIN_RR
        tp_pips = tp_dist / pip
        rr      = tp_dist / sl_dist

        if direction == "BUY":
            sl = entry - sl_dist
            tp = entry + tp_dist
        else:
            sl = entry + sl_dist
            tp = entry - tp_dist

        # Risk % — lower when confidence < 75
        risk_pct = self.RISK_PCT_BASE if confidence >= 75 else self.RISK_PCT_LOW

        signal = TradeSignal(
            asset=asset, action=direction,
            entry=entry, sl=sl, tp=tp,
            sl_pips=sl_pips, tp_pips=tp_pips,
            rr_ratio=rr, risk_pct=risk_pct,
            confidence=confidence,
            timeframe="H1+M15",
            reasons=reasons,
            order_block=ob,
            liquidity_grab=liq_grab,
        )

        log.info("Signal [%s] %s | conf=%d | RR=%.2f | risk=%.2f%% | SL=%.0fpips",
                 asset, direction, confidence, rr, risk_pct, sl_pips)
        return signal

    @staticmethod
    def _hold_signal(asset: str, price: float, reasons: List[str]) -> TradeSignal:
        return TradeSignal(
            asset=asset, action="HOLD",
            entry=price, sl=0.0, tp=0.0,
            sl_pips=0.0, tp_pips=0.0,
            rr_ratio=0.0, risk_pct=0.0,
            confidence=0, timeframe="N/A",
            reasons=reasons,
        )
