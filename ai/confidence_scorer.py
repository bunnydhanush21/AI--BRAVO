"""
ai/confidence_scorer.py — AI Bravo Probabilistic Decision Engine

Multi-factor confidence scoring and Expected Value (EV) computation.

For each trade signal, computes:
  - Confidence score (0-100%)
  - Expected Value (EV) = P(win) × avg_win - P(loss) × avg_loss
  - Risk-reward ratio validation
  - Probability of success (based on historical edge in current conditions)
  - Final GO / NO-GO decision

Rejects trades with negative EV or sub-threshold confidence.
"""

import logging
import math
from typing import Dict, List, Optional
from collections import defaultdict

log = logging.getLogger("BravoConfidence")


class ConfidenceScorer:
    """
    Probabilistic decision engine.
    Scores each trade signal and rejects those without a statistical edge.
    """

    # Minimum confidence to allow a trade
    DEFAULT_THRESHOLD = 55
    # Minimum expected value to allow a trade (in account currency)
    MIN_EV = 0.0
    # Minimum risk-reward ratio
    MIN_RR = 1.5

    def __init__(self, memory, analyzer=None):
        self.memory = memory
        self.analyzer = analyzer
        self._confidence_threshold = self.DEFAULT_THRESHOLD
        # Cache: updated every N trades
        self._cached_stats: Dict = {}
        self._cache_trade_count = 0
        log.info("ConfidenceScorer initialized | threshold=%d%%", self._confidence_threshold)

    @property
    def threshold(self) -> int:
        return self._confidence_threshold

    @threshold.setter
    def threshold(self, value: int):
        self._confidence_threshold = max(30, min(95, value))

    # ──────────────────────────────────────────────────────────────────
    # MAIN SCORING PIPELINE
    # ──────────────────────────────────────────────────────────────────

    def score_signal(self, signal: Dict, regime: Dict = None,
                     balance: float = 0, drawdown_pct: float = 0) -> Dict:
        """
        Score a trade signal through the probabilistic decision pipeline.

        Args:
            signal: {asset, action, price, alloc_pct, tp_pct, sl_pct, confidence, rationale, source}
            regime: output from RegimeDetector.classify()
            balance: current account balance
            drawdown_pct: current drawdown percentage

        Returns:
            {
                "decision": "BUY" / "SELL" / "NO_TRADE",
                "confidence": 0-100,
                "expected_value": float,
                "probability_of_success": float,
                "risk_level": "LOW" / "MEDIUM" / "HIGH",
                "position_size_multiplier": float,
                "reason": str,
                "factors": dict,
                "approved": bool,
            }
        """
        asset = signal.get("asset", "UNKNOWN")
        action = signal.get("action", "HOLD").upper()
        atlas_conf = signal.get("confidence", 0)
        tp_pct = signal.get("tp_pct", 0.03)
        sl_pct = signal.get("sl_pct", 0.015)
        price = signal.get("price", 0)

        # If HOLD from upstream, skip scoring
        if action not in ("BUY", "SELL"):
            return self._no_trade("Upstream signal is HOLD")

        # ── Refresh stats cache periodically ──
        self._refresh_stats_cache()

        # ── Individual scoring factors ──
        factors = {}

        # Factor 1: ATLAS LLM confidence (0-10 scaled to 0-100)
        f_atlas = min(atlas_conf * 10, 100)
        factors["atlas_signal"] = f_atlas

        # Factor 2: Historical win rate for this asset
        f_asset_wr = self._asset_win_rate_score(asset)
        factors["asset_history"] = f_asset_wr

        # Factor 3: Regime alignment
        f_regime = self._regime_alignment_score(action, regime)
        factors["regime_alignment"] = f_regime

        # Factor 4: Risk-reward quality
        f_rr = self._risk_reward_score(tp_pct, sl_pct)
        factors["risk_reward"] = f_rr

        # Factor 5: Drawdown penalty
        f_dd = self._drawdown_penalty(drawdown_pct)
        factors["drawdown_health"] = f_dd

        # Factor 6: Streak analysis (reduce confidence during losing streaks)
        f_streak = self._streak_score()
        factors["streak_health"] = f_streak

        # Factor 7: Trade frequency check (anti-overtrading)
        f_freq = self._frequency_score()
        factors["trade_frequency"] = f_freq

        # ── Weighted composite score ──
        weights = {
            "atlas_signal":     0.30,
            "asset_history":    0.15,
            "regime_alignment": 0.20,
            "risk_reward":      0.10,
            "drawdown_health":  0.10,
            "streak_health":    0.08,
            "trade_frequency":  0.07,
        }

        composite = sum(factors[k] * weights[k] for k in weights)
        confidence = round(max(0, min(100, composite)), 1)

        # ── Expected Value calculation ──
        prob_success = self._estimate_probability(confidence, asset, regime)
        rr_ratio = tp_pct / sl_pct if sl_pct > 0 else 0
        alloc_usd = balance * signal.get("alloc_pct", 0.10) if balance else 0

        # EV = P(win) × potential_win - P(loss) × potential_loss
        potential_win = alloc_usd * tp_pct
        potential_loss = alloc_usd * sl_pct
        ev = (prob_success * potential_win) - ((1 - prob_success) * potential_loss)

        # ── Risk level classification ──
        risk_level = self._classify_risk(drawdown_pct, sl_pct, confidence)

        # ── Position size multiplier (dynamic) ──
        size_mult = self._calc_position_size_multiplier(
            confidence, drawdown_pct, regime, balance
        )

        # ── GO / NO-GO decision ──
        reasons = []
        approved = True

        if confidence < self._confidence_threshold:
            approved = False
            reasons.append(f"Confidence {confidence:.0f}% < threshold {self._confidence_threshold}%")

        if ev < self.MIN_EV and alloc_usd > 0:
            approved = False
            reasons.append(f"Negative EV: ${ev:.2f}")

        if rr_ratio < self.MIN_RR:
            approved = False
            reasons.append(f"R:R {rr_ratio:.2f} < minimum {self.MIN_RR}")

        if regime and regime.get("regime") == "HIGH_VOLATILITY" and confidence < 75:
            approved = False
            reasons.append("High volatility requires confidence >= 75%")

        # Check for overtrading
        overtrading = factors.get("trade_frequency", 100)
        if overtrading < 20:
            approved = False
            reasons.append("Trade frequency too high — overtrading detected")

        reason = " | ".join(reasons) if reasons else "All checks passed"
        decision = action if approved else "NO_TRADE"

        result = {
            "decision": decision,
            "confidence": confidence,
            "expected_value": round(ev, 4),
            "probability_of_success": round(prob_success, 4),
            "risk_reward_ratio": round(rr_ratio, 3),
            "risk_level": risk_level,
            "position_size_multiplier": round(size_mult, 3),
            "reason": reason,
            "factors": factors,
            "approved": approved,
        }

        log.info(
            "Score %s %s: conf=%.0f%% EV=$%.2f P(win)=%.0f%% RR=%.2f → %s",
            action, asset, confidence, ev, prob_success * 100,
            rr_ratio, decision,
        )

        return result

    # ──────────────────────────────────────────────────────────────────
    # SCORING FACTORS
    # ──────────────────────────────────────────────────────────────────

    def _asset_win_rate_score(self, asset: str) -> float:
        """Score based on historical win rate for this asset."""
        asset_perf = self._cached_stats.get("asset_performance", {})
        perf = asset_perf.get(asset)
        if not perf or perf.get("total", 0) < 5:
            return 50.0  # Neutral — not enough data

        total = perf["total"]
        wins = perf.get("wins", 0)
        wr = wins / total * 100

        # Scale: 30% WR = 20 score, 50% = 50, 70% = 80
        return max(10, min(90, wr * 1.2))

    def _regime_alignment_score(self, action: str, regime: Dict = None) -> float:
        """Score based on whether the trade direction aligns with regime."""
        if not regime:
            return 50.0

        r = regime.get("regime", "UNKNOWN")
        conf = regime.get("confidence", 0)

        if r == "TRENDING_UP":
            return 85 if action == "BUY" else 25
        elif r == "TRENDING_DOWN":
            return 85 if action == "SELL" else 25
        elif r == "RANGING":
            return 50  # Both directions valid in range
        elif r == "HIGH_VOLATILITY":
            return 30  # Penalize all trades in high vol
        elif r == "LOW_LIQUIDITY":
            return 20  # Heavily penalize
        return 50

    def _risk_reward_score(self, tp_pct: float, sl_pct: float) -> float:
        """Score the risk-reward ratio quality."""
        if sl_pct <= 0:
            return 0
        rr = tp_pct / sl_pct
        if rr >= 3.0:
            return 95
        elif rr >= 2.0:
            return 80
        elif rr >= 1.5:
            return 60
        elif rr >= 1.0:
            return 35
        return 10

    def _drawdown_penalty(self, drawdown_pct: float) -> float:
        """Reduce confidence as drawdown increases."""
        if drawdown_pct <= 2:
            return 90
        elif drawdown_pct <= 5:
            return 70
        elif drawdown_pct <= 8:
            return 40
        elif drawdown_pct <= 10:
            return 15
        return 0  # Beyond 10% DD — do not trade

    def _streak_score(self) -> float:
        """Penalize during losing streaks, boost during wins."""
        consecutive_losses = self.memory.get_consecutive_losses()
        if consecutive_losses >= 5:
            return 10  # Hard penalty — near-halt
        elif consecutive_losses >= 3:
            return 35
        elif consecutive_losses >= 2:
            return 55
        return 85

    def _frequency_score(self) -> float:
        """Anti-overtrading: penalize excessive trade frequency."""
        count_today = self.memory.get_trade_count_today()
        recent = len(self.memory.get_trades_since(hours=1))

        if recent > 10:
            return 0   # Extreme overtrading
        if recent > 5:
            return 20
        if count_today > 30:
            return 30
        if count_today > 20:
            return 60
        return 90

    # ──────────────────────────────────────────────────────────────────
    # PROBABILITY ESTIMATION
    # ──────────────────────────────────────────────────────────────────

    def _estimate_probability(self, confidence: float, asset: str,
                               regime: Dict = None) -> float:
        """
        Estimate probability of trade success.
        Combines:
          - Baseline win rate from historical data
          - Confidence score calibration
          - Regime-specific adjustments
        """
        # Baseline from historical win rate
        asset_perf = self._cached_stats.get("asset_performance", {})
        perf = asset_perf.get(asset)

        if perf and perf.get("total", 0) >= 10:
            historical_wr = perf["wins"] / perf["total"]
        else:
            # Use overall win rate
            metrics = self._cached_stats.get("session_metrics", {})
            wr = metrics.get("win_rate", 50)
            historical_wr = wr / 100

        # Blend historical win rate with confidence-based estimate
        # Confidence 0-100 maps to ~30%-70% probability range
        conf_prob = 0.30 + (confidence / 100) * 0.40

        # Weighted blend: 60% historical, 40% confidence-based
        prob = 0.60 * historical_wr + 0.40 * conf_prob

        # Regime adjustment
        if regime:
            r = regime.get("regime", "")
            if r == "HIGH_VOLATILITY":
                prob *= 0.85  # Reduce probability in volatile markets
            elif r == "LOW_LIQUIDITY":
                prob *= 0.80
            elif r in ("TRENDING_UP", "TRENDING_DOWN"):
                prob *= 1.05  # Slight boost in trending markets

        return max(0.05, min(0.95, prob))

    # ──────────────────────────────────────────────────────────────────
    # DYNAMIC POSITION SIZING
    # ──────────────────────────────────────────────────────────────────

    def _calc_position_size_multiplier(self, confidence: float,
                                        drawdown_pct: float,
                                        regime: Dict = None,
                                        balance: float = 0) -> float:
        """
        Position size = f(balance, drawdown, confidence, volatility)
        Returns a multiplier (0.1 to 1.5) to apply to base position size.
        """
        # Base: confidence-scaled (50% conf = 0.5x, 80% = 1.0x, 95% = 1.3x)
        if confidence >= 85:
            base = 1.2
        elif confidence >= 70:
            base = 1.0
        elif confidence >= 55:
            base = 0.7
        else:
            base = 0.4

        # Drawdown scale-down
        if drawdown_pct >= 8:
            base *= 0.3
        elif drawdown_pct >= 5:
            base *= 0.5
        elif drawdown_pct >= 3:
            base *= 0.75

        # Regime adjustment
        if regime:
            vol_ratio = regime.get("volatility_ratio", 1.0)
            r = regime.get("regime", "")

            if r == "HIGH_VOLATILITY":
                base *= 0.5
            elif r == "LOW_LIQUIDITY":
                base *= 0.4
            elif r == "RANGING":
                base *= 0.8

            # Additional ATR-based scaling
            if vol_ratio > 2.0:
                base *= 0.5
            elif vol_ratio > 1.5:
                base *= 0.7

        # Losing streak reduction
        streak = self.memory.get_consecutive_losses()
        if streak >= 5:
            base *= 0.25
        elif streak >= 3:
            base *= 0.5

        return max(0.1, min(1.5, base))

    # ──────────────────────────────────────────────────────────────────
    # RISK CLASSIFICATION
    # ──────────────────────────────────────────────────────────────────

    def _classify_risk(self, drawdown_pct: float, sl_pct: float,
                        confidence: float) -> str:
        """Classify trade risk level."""
        risk_score = 0

        # Drawdown contribution
        if drawdown_pct >= 7:
            risk_score += 3
        elif drawdown_pct >= 4:
            risk_score += 2
        elif drawdown_pct >= 2:
            risk_score += 1

        # Stop-loss width
        if sl_pct >= 0.05:
            risk_score += 2
        elif sl_pct >= 0.03:
            risk_score += 1

        # Low confidence adds risk
        if confidence < 50:
            risk_score += 2
        elif confidence < 65:
            risk_score += 1

        if risk_score >= 5:
            return "HIGH"
        elif risk_score >= 3:
            return "MEDIUM"
        return "LOW"

    # ──────────────────────────────────────────────────────────────────
    # CACHE MANAGEMENT
    # ──────────────────────────────────────────────────────────────────

    def _refresh_stats_cache(self):
        """Refresh cached statistics every 5 trades."""
        current_count = self.memory.get_trade_count_today()
        if abs(current_count - self._cache_trade_count) >= 5 or not self._cached_stats:
            self._cached_stats = {
                "asset_performance": self.memory.get_performance_by_asset(),
                "regime_performance": self.memory.get_win_rate_by_regime(),
                "confidence_bands": self.memory.get_win_rate_by_confidence_band(),
                "session_metrics": (
                    self.analyzer.compute_session_metrics()
                    if self.analyzer else {}
                ),
            }
            self._cache_trade_count = current_count

    # ──────────────────────────────────────────────────────────────────
    # HELPERS
    # ──────────────────────────────────────────────────────────────────

    @staticmethod
    def _no_trade(reason: str) -> Dict:
        return {
            "decision": "NO_TRADE",
            "confidence": 0,
            "expected_value": 0,
            "probability_of_success": 0,
            "risk_reward_ratio": 0,
            "risk_level": "LOW",
            "position_size_multiplier": 0,
            "reason": reason,
            "factors": {},
            "approved": False,
        }
