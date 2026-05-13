"""
ai/quant_intelligence.py — Unified Quantitative Intelligence System (QIS)

Institutional-grade quantitative research and trading intelligence.
Activates specialized capabilities (data analysis, statistical modeling,
backtesting, risk simulation, research reasoning) and produces unified output.

Output Schema:
{
  "market_analysis": { trend, volatility, regime, key_patterns },
  "strategy_validation": { expected_value, win_probability, risk_reward, valid },
  "backtest_estimate": { sharpe_ratio, max_drawdown, win_rate, expectancy },
  "risk_assessment": { risk_level, risk_of_ruin, drawdown_risk },
  "insight": str,
  "optimization": str
}
"""

import logging
import math
import random
import numpy as np
from typing import Dict, List, Optional, Tuple
from collections import deque

log = logging.getLogger("BravoQIS")


class QuantIntelligenceSystem:
    """
    Unified quantitative intelligence engine.
    Combines: Time-series analysis, statistical validation, simulated backtesting,
    risk modeling, Monte Carlo simulation, and self-improvement.
    """

    # Monte Carlo defaults
    MC_SIMULATIONS = 1000
    MC_HORIZON = 100  # trades forward

    # Validation thresholds
    MIN_SHARPE = 0.5
    MIN_WIN_RATE = 40.0
    MIN_EXPECTANCY = 0.0
    MAX_ACCEPTABLE_DD = 15.0
    MIN_SAMPLE_SIZE = 10

    def __init__(self, memory, analyzer, regime_detector=None,
                 confidence_scorer=None, self_improver=None):
        self.memory = memory
        self.analyzer = analyzer
        self.regime_detector = regime_detector
        self.confidence_scorer = confidence_scorer
        self.self_improver = self_improver
        self._last_report: Dict = {}
        log.info("QuantIntelligenceSystem initialized.")

    # ──────────────────────────────────────────────────────────────────
    # 1. FULL ANALYSIS PIPELINE
    # ──────────────────────────────────────────────────────────────────

    def run_full_analysis(self, regime_data: Dict = None,
                          candle_data: Dict = None) -> Dict:
        """
        Execute the complete quantitative analysis pipeline.
        Returns the unified structured output.
        """
        trades = self.memory.get_closed_trades(limit=200)

        market = self._analyze_market(regime_data, candle_data)
        validation = self._validate_strategy(trades)
        backtest = self._estimate_backtest(trades)
        risk = self._assess_risk(trades, regime_data)
        insight = self._generate_insight(market, validation, backtest, risk, trades)
        optimization = self._generate_optimization(market, validation, backtest, risk, trades)

        report = {
            "market_analysis": market,
            "strategy_validation": validation,
            "backtest_estimate": backtest,
            "risk_assessment": risk,
            "insight": insight,
            "optimization": optimization,
        }

        self._last_report = report
        log.info(
            "QIS Report: regime=%s valid=%s sharpe=%.2f risk=%s",
            market.get("regime"), validation.get("valid"),
            backtest.get("sharpe_ratio", 0), risk.get("risk_level"),
        )
        return report

    # ──────────────────────────────────────────────────────────────────
    # 2. DATA ANALYSIS & TIME SERIES
    # ──────────────────────────────────────────────────────────────────

    def _analyze_market(self, regime_data: Dict = None,
                        candle_data: Dict = None) -> Dict:
        """Analyze market conditions: trend, volatility, regime, patterns."""
        result = {
            "trend": "SIDEWAYS",
            "volatility": "MEDIUM",
            "regime": "RANGE",
            "key_patterns": "Insufficient data for pattern detection",
        }

        if regime_data:
            # Aggregate regime across assets
            regimes = []
            vol_ratios = []
            for asset, data in regime_data.items():
                if isinstance(data, dict):
                    regimes.append(data.get("regime", "UNKNOWN"))
                    vol_ratios.append(data.get("volatility_ratio", 1.0))

            if regimes:
                # Dominant regime
                from collections import Counter
                dominant = Counter(regimes).most_common(1)[0][0]
                result["regime"] = dominant

                # Trend
                if dominant in ("TRENDING_UP",):
                    result["trend"] = "UP"
                elif dominant in ("TRENDING_DOWN",):
                    result["trend"] = "DOWN"
                else:
                    result["trend"] = "SIDEWAYS"

                # Volatility
                avg_vol = sum(vol_ratios) / len(vol_ratios) if vol_ratios else 1.0
                if avg_vol > 1.5:
                    result["volatility"] = "HIGH"
                elif avg_vol < 0.7:
                    result["volatility"] = "LOW"
                else:
                    result["volatility"] = "MEDIUM"

                # Patterns
                patterns = []
                up_count = regimes.count("TRENDING_UP")
                down_count = regimes.count("TRENDING_DOWN")
                if up_count > len(regimes) * 0.6:
                    patterns.append("Broad bullish alignment across assets")
                elif down_count > len(regimes) * 0.6:
                    patterns.append("Broad bearish alignment across assets")
                if avg_vol > 2.0:
                    patterns.append("Elevated volatility — regime instability")
                if result["regime"] == "RANGING":
                    patterns.append("Mean-reversion opportunities likely")

                result["key_patterns"] = "; ".join(patterns) if patterns else "No strong patterns"

        # Enrich with candle-level analysis if available
        if candle_data:
            for asset, bars in candle_data.items():
                if not bars or len(bars) < 20:
                    continue
                closes = np.array([b.get("c", b.get("close", 0)) for b in bars[-50:]], dtype=float)
                if len(closes) < 20:
                    continue

                # Stationarity check (simplified ADF proxy via variance ratio)
                returns = np.diff(closes) / closes[:-1]
                if len(returns) > 10:
                    var_1 = np.var(returns)
                    var_5 = np.var([np.mean(returns[i:i+5]) for i in range(0, len(returns)-5, 5)]) * 5
                    vr = var_5 / var_1 if var_1 > 0 else 1.0
                    if abs(vr - 1.0) > 0.3:
                        result["key_patterns"] += f"; {asset}: mean-reversion signal (VR={vr:.2f})"
                break  # Only enrich with first asset to keep it fast

        return result

    # ──────────────────────────────────────────────────────────────────
    # 3. STATISTICAL VALIDATION
    # ──────────────────────────────────────────────────────────────────

    def _validate_strategy(self, trades: List[Dict]) -> Dict:
        """Evaluate current strategy using EV, probability, distribution."""
        if len(trades) < self.MIN_SAMPLE_SIZE:
            return {"expected_value": 0, "win_probability": 0,
                    "risk_reward": 0, "valid": False}

        pnls = [t.get("pnl", 0) for t in trades if t.get("pnl") is not None]
        if not pnls:
            return {"expected_value": 0, "win_probability": 0,
                    "risk_reward": 0, "valid": False}

        wins = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p < 0]

        win_prob = len(wins) / len(pnls) if pnls else 0
        avg_win = sum(wins) / len(wins) if wins else 0
        avg_loss = abs(sum(losses) / len(losses)) if losses else 0

        ev = (win_prob * avg_win) - ((1 - win_prob) * avg_loss)
        rr = avg_win / avg_loss if avg_loss > 0 else 0

        # Stability check: split into halves and compare
        mid = len(pnls) // 2
        first_half_wr = sum(1 for p in pnls[:mid] if p > 0) / mid * 100 if mid > 0 else 0
        second_half_wr = sum(1 for p in pnls[mid:] if p > 0) / (len(pnls) - mid) * 100 if (len(pnls) - mid) > 0 else 0
        stable = abs(first_half_wr - second_half_wr) < 20

        # Reject if unstable, negative EV, or poor stats
        valid = (ev > self.MIN_EXPECTANCY and
                 win_prob * 100 >= self.MIN_WIN_RATE and
                 stable and rr >= 1.0)

        return {
            "expected_value": round(ev, 4),
            "win_probability": round(win_prob, 4),
            "risk_reward": round(rr, 3),
            "valid": valid,
        }

    # ──────────────────────────────────────────────────────────────────
    # 4. BACKTESTING LOGIC (SIMULATED)
    # ──────────────────────────────────────────────────────────────────

    def _estimate_backtest(self, trades: List[Dict]) -> Dict:
        """Estimate backtest metrics from historical trade data."""
        if len(trades) < self.MIN_SAMPLE_SIZE:
            return {"sharpe_ratio": 0, "max_drawdown": 0,
                    "win_rate": 0, "expectancy": 0}

        metrics = self.analyzer.compute_session_metrics(trades)
        return {
            "sharpe_ratio": metrics.get("sharpe_ratio", 0),
            "max_drawdown": metrics.get("max_drawdown_pct", 0),
            "win_rate": metrics.get("win_rate", 0),
            "expectancy": metrics.get("expectancy", 0),
        }

    # ──────────────────────────────────────────────────────────────────
    # 5. RISK MODELING & MONTE CARLO
    # ──────────────────────────────────────────────────────────────────

    def _assess_risk(self, trades: List[Dict],
                     regime_data: Dict = None) -> Dict:
        """Risk assessment with Monte Carlo simulation."""
        if len(trades) < self.MIN_SAMPLE_SIZE:
            return {"risk_level": "MEDIUM", "risk_of_ruin": 0,
                    "drawdown_risk": 0}

        pnls = [t.get("pnl", 0) for t in trades if t.get("pnl") is not None]
        if not pnls:
            return {"risk_level": "LOW", "risk_of_ruin": 0,
                    "drawdown_risk": 0}

        # Monte Carlo simulation
        mc_results = self._monte_carlo_sim(pnls)
        risk_of_ruin = mc_results["risk_of_ruin"]
        worst_dd = mc_results["worst_case_dd"]

        # Risk level classification
        if risk_of_ruin > 0.15 or worst_dd > self.MAX_ACCEPTABLE_DD:
            risk_level = "HIGH"
        elif risk_of_ruin > 0.05 or worst_dd > 10:
            risk_level = "MEDIUM"
        else:
            risk_level = "LOW"

        # Regime adjustment
        if regime_data:
            for asset, data in regime_data.items():
                if isinstance(data, dict) and data.get("regime") == "HIGH_VOLATILITY":
                    if risk_level == "LOW":
                        risk_level = "MEDIUM"
                    elif risk_level == "MEDIUM":
                        risk_level = "HIGH"
                    break

        return {
            "risk_level": risk_level,
            "risk_of_ruin": round(risk_of_ruin, 4),
            "drawdown_risk": round(worst_dd, 2),
        }

    def _monte_carlo_sim(self, pnls: List[float]) -> Dict:
        """Run Monte Carlo simulation on historical PnL distribution."""
        if len(pnls) < 5:
            return {"risk_of_ruin": 0, "worst_case_dd": 0,
                    "median_return": 0, "ci_95_low": 0, "ci_95_high": 0}

        ruin_count = 0
        max_dds = []
        final_equities = []

        for _ in range(self.MC_SIMULATIONS):
            equity = 100.0  # Normalized to 100
            peak = equity
            max_dd = 0.0

            for _ in range(min(self.MC_HORIZON, len(pnls) * 3)):
                pnl = random.choice(pnls)
                equity += pnl
                if equity > peak:
                    peak = equity
                dd = (peak - equity) / peak * 100 if peak > 0 else 0
                if dd > max_dd:
                    max_dd = dd
                if equity <= 0:
                    ruin_count += 1
                    break

            max_dds.append(max_dd)
            final_equities.append(equity)

        max_dds.sort()
        final_equities.sort()

        return {
            "risk_of_ruin": ruin_count / self.MC_SIMULATIONS,
            "worst_case_dd": max_dds[int(len(max_dds) * 0.95)] if max_dds else 0,
            "median_return": final_equities[len(final_equities) // 2] - 100 if final_equities else 0,
            "ci_95_low": final_equities[int(len(final_equities) * 0.025)] - 100 if final_equities else 0,
            "ci_95_high": final_equities[int(len(final_equities) * 0.975)] - 100 if final_equities else 0,
        }

    # ──────────────────────────────────────────────────────────────────
    # 6. RESEARCH REASONING & INSIGHTS
    # ──────────────────────────────────────────────────────────────────

    def _generate_insight(self, market: Dict, validation: Dict,
                          backtest: Dict, risk: Dict,
                          trades: List[Dict]) -> str:
        """Generate evidence-based quantitative reasoning."""
        parts = []

        # Strategy validity
        if validation.get("valid"):
            parts.append(
                f"Strategy is statistically valid: EV={validation['expected_value']:.4f}, "
                f"P(win)={validation['win_probability']:.1%}, R:R={validation['risk_reward']:.2f}"
            )
        else:
            parts.append(
                f"Strategy validation FAILED: EV={validation.get('expected_value', 0):.4f}. "
                "Reduce position sizes or pause until edge is re-established."
            )

        # Regime context
        regime = market.get("regime", "UNKNOWN")
        vol = market.get("volatility", "MEDIUM")
        parts.append(f"Market regime: {regime} | Volatility: {vol}")

        # Performance trajectory
        if backtest.get("sharpe_ratio", 0) > 1.5:
            parts.append(f"Strong risk-adjusted returns (Sharpe={backtest['sharpe_ratio']:.2f})")
        elif backtest.get("sharpe_ratio", 0) < 0.5 and len(trades) >= self.MIN_SAMPLE_SIZE:
            parts.append(f"Weak Sharpe ({backtest['sharpe_ratio']:.2f}) — strategy needs refinement")

        # Risk
        if risk.get("risk_of_ruin", 0) > 0.1:
            parts.append(f"⚠️ Risk of ruin elevated at {risk['risk_of_ruin']:.1%}")

        return " | ".join(parts)

    # ──────────────────────────────────────────────────────────────────
    # 7. SELF-IMPROVEMENT & OPTIMIZATION
    # ──────────────────────────────────────────────────────────────────

    def _generate_optimization(self, market: Dict, validation: Dict,
                                backtest: Dict, risk: Dict,
                                trades: List[Dict]) -> str:
        """Generate actionable optimization suggestions."""
        suggestions = []

        if not validation.get("valid") and len(trades) >= self.MIN_SAMPLE_SIZE:
            if validation.get("win_probability", 0) < 0.4:
                suggestions.append("Raise confidence threshold to filter weak signals")
            if validation.get("risk_reward", 0) < 1.5:
                suggestions.append("Widen TP or tighten SL to improve R:R above 1.5")
            if validation.get("expected_value", 0) < 0:
                suggestions.append("Negative EV detected — reduce position sizing immediately")

        if backtest.get("max_drawdown", 0) > 10:
            suggestions.append(
                f"Max drawdown {backtest['max_drawdown']:.1f}% exceeds threshold — "
                "reduce max allocation per trade"
            )

        if risk.get("risk_level") == "HIGH":
            suggestions.append("High risk detected — switch to defensive mode (halve positions)")

        if market.get("volatility") == "HIGH":
            suggestions.append("High volatility regime — prefer limit orders, wider SL")

        if market.get("regime") == "RANGING":
            suggestions.append("Ranging market — consider mean-reversion entries near Bollinger bands")

        # Check for overfit: if recent performance diverges from historical
        if len(trades) >= 30:
            recent_pnls = [t.get("pnl", 0) for t in trades[:15] if t.get("pnl") is not None]
            older_pnls = [t.get("pnl", 0) for t in trades[15:30] if t.get("pnl") is not None]
            if recent_pnls and older_pnls:
                recent_wr = sum(1 for p in recent_pnls if p > 0) / len(recent_pnls)
                older_wr = sum(1 for p in older_pnls if p > 0) / len(older_pnls)
                if older_wr - recent_wr > 0.2:
                    suggestions.append(
                        f"Performance degradation: WR dropped from {older_wr:.0%} to {recent_wr:.0%} — "
                        "possible overfitting or regime shift"
                    )

        if not suggestions:
            suggestions.append("System operating within acceptable parameters — no changes needed")

        return "; ".join(suggestions)

    # ──────────────────────────────────────────────────────────────────
    # PUBLIC: SIGNAL GATE (called before every trade)
    # ──────────────────────────────────────────────────────────────────

    def gate_signal(self, signal: Dict, regime: Dict = None) -> Dict:
        """
        Final quantitative gate for a trade signal.
        Returns enriched signal with QIS validation.
        """
        trades = self.memory.get_closed_trades(limit=100)
        validation = self._validate_strategy(trades)
        risk = self._assess_risk(trades, {signal.get("asset", ""): regime} if regime else None)

        approved = True
        reasons = []

        # Reject if strategy is invalid with enough data
        if not validation["valid"] and len(trades) >= self.MIN_SAMPLE_SIZE:
            approved = False
            reasons.append(f"Strategy invalid: EV={validation['expected_value']:.4f}")

        # Reject if risk is too high
        if risk["risk_level"] == "HIGH" and signal.get("confidence", 0) < 80:
            approved = False
            reasons.append("HIGH risk requires confidence >= 80")

        return {
            "approved": approved,
            "reason": " | ".join(reasons) if reasons else "QIS approved",
            "strategy_validation": validation,
            "risk_assessment": risk,
        }

    def get_last_report(self) -> Dict:
        return self._last_report
