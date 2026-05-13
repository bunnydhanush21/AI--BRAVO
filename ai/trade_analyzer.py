"""
ai/trade_analyzer.py — AI Bravo Trade Analysis Engine

Analyzes every executed trade:
  - Win/loss classification, risk-reward ratios, slippage measurement
  - Pattern identification in profitable vs losing trades
  - Overfitting detection (comparing in-sample vs out-of-sample)
  - Strategy degradation alerts

Runs after every trade close and on session summaries.
"""

import logging
import math
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
from collections import defaultdict

log = logging.getLogger("BravoAnalyzer")


class TradeAnalyzer:
    """
    Post-trade analysis engine.
    Consumes closed trade data from Memory and produces actionable insights.
    """

    # Rolling window for Sharpe / drawdown calculation
    SHARPE_WINDOW = 50
    # Minimum trades needed for reliable statistics
    MIN_TRADES_FOR_STATS = 10
    # Degradation detection: compare last N vs previous N
    DEGRADATION_WINDOW = 20

    def __init__(self, memory):
        self.memory = memory
        self._peak_equity = 0.0
        self._running_dd = 0.0
        log.info("TradeAnalyzer initialized.")

    # ──────────────────────────────────────────────────────────────────
    # SINGLE TRADE ANALYSIS
    # ──────────────────────────────────────────────────────────────────

    def analyze_trade(self, trade: Dict) -> Dict:
        """
        Analyze a single completed trade.
        Returns a diagnostic report dict.
        """
        entry = trade.get("entry_price", 0)
        exit_ = trade.get("exit_price", 0)
        sl = trade.get("sl_price", 0)
        tp = trade.get("tp_price", 0)
        pnl = trade.get("pnl", 0)
        action = trade.get("action", "BUY")
        confidence = trade.get("confidence", 0)
        slippage = trade.get("slippage_pct", 0)

        is_buy = action.upper() == "BUY"

        # Risk-Reward Achieved
        risk = abs(entry - sl) if sl else 0
        reward = abs(exit_ - entry)
        rr_achieved = reward / risk if risk > 0 else 0

        # Risk-Reward Target
        target_reward = abs(tp - entry) if tp else 0
        rr_target = target_reward / risk if risk > 0 else 0

        # Execution quality
        tp_reached = False
        sl_hit = False
        if exit_ and tp and sl:
            if is_buy:
                tp_reached = exit_ >= tp
                sl_hit = exit_ <= sl
            else:
                tp_reached = exit_ <= tp
                sl_hit = exit_ >= sl

        # Price movement efficiency: how much of the move did we capture?
        if is_buy and exit_ and entry:
            efficiency = (exit_ - entry) / (tp - entry) * 100 if (tp - entry) != 0 else 0
        elif exit_ and entry:
            efficiency = (entry - exit_) / (entry - tp) * 100 if (entry - tp) != 0 else 0
        else:
            efficiency = 0

        report = {
            "trade_id": trade.get("id"),
            "asset": trade.get("asset"),
            "outcome": trade.get("outcome", "UNKNOWN"),
            "pnl": round(pnl, 4),
            "rr_achieved": round(rr_achieved, 3),
            "rr_target": round(rr_target, 3),
            "tp_reached": tp_reached,
            "sl_hit": sl_hit,
            "slippage_pct": round(slippage, 5),
            "confidence": confidence,
            "efficiency_pct": round(efficiency, 1),
            "diagnostics": [],
        }

        # Generate diagnostic messages
        if slippage > 0.1:
            report["diagnostics"].append(
                f"⚠️ High slippage ({slippage:.3f}%) — consider limit orders"
            )
        if confidence >= 8 and pnl < 0:
            report["diagnostics"].append(
                f"🔍 High-confidence loss (conf={confidence}) — check signal quality"
            )
        if confidence <= 5 and pnl > 0:
            report["diagnostics"].append(
                f"💡 Low-confidence win (conf={confidence}) — signal may be under-calibrated"
            )
        if rr_achieved < 1.0 and pnl > 0:
            report["diagnostics"].append(
                f"⚠️ Win with poor R:R ({rr_achieved:.2f}) — tighten TP or widen SL"
            )
        if sl_hit:
            report["diagnostics"].append("🛑 Stop-loss hit — check SL placement")

        return report

    # ──────────────────────────────────────────────────────────────────
    # SESSION METRICS
    # ──────────────────────────────────────────────────────────────────

    def compute_session_metrics(self, trades: List[Dict] = None) -> Dict:
        """
        Compute comprehensive metrics for a batch of closed trades.
        If trades=None, pulls the last SHARPE_WINDOW trades from memory.
        """
        if trades is None:
            trades = self.memory.get_closed_trades(limit=self.SHARPE_WINDOW)

        if not trades:
            return self._empty_metrics()

        pnls = [t.get("pnl", 0) for t in trades if t.get("pnl") is not None]
        if not pnls:
            return self._empty_metrics()

        total = len(pnls)
        wins = sum(1 for p in pnls if p > 0)
        losses = sum(1 for p in pnls if p < 0)
        win_rate = wins / total * 100 if total else 0

        avg_win = sum(p for p in pnls if p > 0) / wins if wins else 0
        avg_loss = abs(sum(p for p in pnls if p < 0) / losses) if losses else 0

        # Expectancy = (win_rate × avg_win) - (loss_rate × avg_loss)
        expectancy = (win_rate / 100 * avg_win) - ((100 - win_rate) / 100 * avg_loss)

        # Profit Factor
        gross_profit = sum(p for p in pnls if p > 0)
        gross_loss = abs(sum(p for p in pnls if p < 0))
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float("inf")

        # Sharpe Ratio (annualized, assuming ~252 trading days)
        mean_pnl = sum(pnls) / len(pnls)
        variance = sum((p - mean_pnl) ** 2 for p in pnls) / len(pnls) if len(pnls) > 1 else 0
        std_pnl = math.sqrt(variance)
        sharpe = (mean_pnl / std_pnl * math.sqrt(252)) if std_pnl > 0 else 0

        # Max Drawdown
        max_dd = self._calc_max_drawdown(pnls)

        # Average R:R
        rrs = [t.get("rr_ratio", 0) for t in trades if t.get("rr_ratio") is not None]
        avg_rr = sum(rrs) / len(rrs) if rrs else 0

        # Average confidence
        confs = [t.get("confidence", 0) for t in trades]
        avg_conf = sum(confs) / len(confs) if confs else 0

        # Consecutive losses (current streak)
        consecutive_losses = self.memory.get_consecutive_losses()

        # Regime distribution
        regime_counts = defaultdict(int)
        for t in trades:
            r = t.get("regime", "unknown") or "unknown"
            regime_counts[r] += 1

        return {
            "total_trades": total,
            "wins": wins,
            "losses": losses,
            "win_rate": round(win_rate, 2),
            "avg_win": round(avg_win, 4),
            "avg_loss": round(avg_loss, 4),
            "expectancy": round(expectancy, 4),
            "profit_factor": round(profit_factor, 3),
            "sharpe_ratio": round(sharpe, 3),
            "max_drawdown_pct": round(max_dd, 4),
            "total_pnl": round(sum(pnls), 4),
            "avg_rr": round(avg_rr, 3),
            "avg_confidence": round(avg_conf, 1),
            "consecutive_losses": consecutive_losses,
            "regime_distribution": dict(regime_counts),
        }

    # ──────────────────────────────────────────────────────────────────
    # PATTERN DETECTION
    # ──────────────────────────────────────────────────────────────────

    def identify_patterns(self) -> Dict:
        """
        Identify patterns in winning vs losing trades.
        Looks at: confidence, regime, asset, time-of-day, slippage.
        """
        trades = self.memory.get_closed_trades(limit=200)
        if len(trades) < self.MIN_TRADES_FOR_STATS:
            return {"status": "insufficient_data", "min_required": self.MIN_TRADES_FOR_STATS}

        winners = [t for t in trades if t.get("outcome") == "WIN"]
        losers = [t for t in trades if t.get("outcome") == "LOSS"]

        patterns = {
            "sample_size": len(trades),
            "winning_patterns": {},
            "losing_patterns": {},
            "insights": [],
        }

        # Confidence comparison
        if winners:
            avg_win_conf = sum(t.get("confidence", 0) for t in winners) / len(winners)
            patterns["winning_patterns"]["avg_confidence"] = round(avg_win_conf, 1)
        if losers:
            avg_loss_conf = sum(t.get("confidence", 0) for t in losers) / len(losers)
            patterns["losing_patterns"]["avg_confidence"] = round(avg_loss_conf, 1)

        # Best/worst performing assets
        asset_perf = self.memory.get_performance_by_asset()
        if asset_perf:
            best = max(asset_perf.items(), key=lambda x: x[1].get("total_pnl", 0))
            worst = min(asset_perf.items(), key=lambda x: x[1].get("total_pnl", 0))
            patterns["best_asset"] = {"asset": best[0], **best[1]}
            patterns["worst_asset"] = {"asset": worst[0], **worst[1]}

        # Regime performance
        regime_perf = self.memory.get_win_rate_by_regime()
        if regime_perf:
            patterns["regime_performance"] = regime_perf
            # Find best/worst regime
            for regime, data in regime_perf.items():
                wr = data["wins"] / data["total"] * 100 if data["total"] > 0 else 0
                if wr > 60 and data["total"] >= 5:
                    patterns["insights"].append(
                        f"✅ Strong in '{regime}' regime: {wr:.0f}% win rate over {data['total']} trades"
                    )
                elif wr < 40 and data["total"] >= 5:
                    patterns["insights"].append(
                        f"⚠️ Weak in '{regime}' regime: {wr:.0f}% win rate — consider skipping"
                    )

        # Confidence calibration
        conf_bands = self.memory.get_win_rate_by_confidence_band()
        if conf_bands:
            patterns["confidence_calibration"] = conf_bands
            for band in conf_bands:
                wr = band["wins"] / band["total"] * 100 if band["total"] > 0 else 0
                if "High" in band["band"] and wr < 50:
                    patterns["insights"].append(
                        f"🔍 High-confidence trades underperforming ({wr:.0f}% WR) — confidence model needs recalibration"
                    )

        # Slippage analysis
        if winners and losers:
            avg_slip_w = sum(t.get("slippage_pct", 0) for t in winners) / len(winners)
            avg_slip_l = sum(t.get("slippage_pct", 0) for t in losers) / len(losers)
            if avg_slip_l > avg_slip_w * 2:
                patterns["insights"].append(
                    f"⚠️ Losers have {avg_slip_l / avg_slip_w:.1f}x more slippage — execution timing issue"
                )

        return patterns

    # ──────────────────────────────────────────────────────────────────
    # DEGRADATION DETECTION
    # ──────────────────────────────────────────────────────────────────

    def detect_degradation(self) -> Dict:
        """
        Compare recent performance vs historical baseline.
        Flags strategy degradation early.
        """
        recent = self.memory.get_closed_trades(limit=self.DEGRADATION_WINDOW)
        older = self.memory.get_closed_trades(limit=self.DEGRADATION_WINDOW * 2)

        # Split older into the second batch (skip first DEGRADATION_WINDOW)
        if len(older) > self.DEGRADATION_WINDOW:
            baseline = older[self.DEGRADATION_WINDOW:]
        else:
            return {"status": "insufficient_data"}

        if len(recent) < self.MIN_TRADES_FOR_STATS or len(baseline) < self.MIN_TRADES_FOR_STATS:
            return {"status": "insufficient_data"}

        recent_metrics = self.compute_session_metrics(recent)
        baseline_metrics = self.compute_session_metrics(baseline)

        degradation = {
            "status": "ok",
            "recent": recent_metrics,
            "baseline": baseline_metrics,
            "alerts": [],
        }

        # Win rate degradation (> 15% drop)
        wr_delta = recent_metrics["win_rate"] - baseline_metrics["win_rate"]
        if wr_delta < -15:
            degradation["status"] = "degraded"
            degradation["alerts"].append(
                f"🔴 Win rate dropped {abs(wr_delta):.1f}% ({baseline_metrics['win_rate']:.0f}% → {recent_metrics['win_rate']:.0f}%)"
            )

        # Expectancy degradation
        if baseline_metrics["expectancy"] > 0 and recent_metrics["expectancy"] <= 0:
            degradation["status"] = "degraded"
            degradation["alerts"].append(
                f"🔴 Expectancy turned negative ({recent_metrics['expectancy']:.4f})"
            )

        # Sharpe ratio degradation
        sharpe_delta = recent_metrics["sharpe_ratio"] - baseline_metrics["sharpe_ratio"]
        if sharpe_delta < -0.5:
            degradation["alerts"].append(
                f"⚠️ Sharpe ratio dropped {abs(sharpe_delta):.2f} ({baseline_metrics['sharpe_ratio']:.2f} → {recent_metrics['sharpe_ratio']:.2f})"
            )

        # Consecutive losses
        if recent_metrics["consecutive_losses"] >= 5:
            degradation["status"] = "degraded"
            degradation["alerts"].append(
                f"🔴 {recent_metrics['consecutive_losses']} consecutive losses — consider pausing"
            )

        # Profit factor collapse
        if baseline_metrics["profit_factor"] > 1.5 and recent_metrics["profit_factor"] < 1.0:
            degradation["status"] = "degraded"
            degradation["alerts"].append(
                f"🔴 Profit factor collapsed: {baseline_metrics['profit_factor']:.2f} → {recent_metrics['profit_factor']:.2f}"
            )

        if not degradation["alerts"]:
            degradation["alerts"].append("✅ No degradation detected")

        return degradation

    # ──────────────────────────────────────────────────────────────────
    # ANTI-OVERTRADING / REVENGE TRADING DETECTION
    # ──────────────────────────────────────────────────────────────────

    def check_overtrading(self, max_daily: int = 30) -> Dict:
        """Detect overtrading or revenge trading patterns."""
        trades_today = self.memory.get_trade_count_today()
        consecutive_losses = self.memory.get_consecutive_losses()
        recent = self.memory.get_trades_since(hours=1)

        result = {
            "trades_today": trades_today,
            "max_daily": max_daily,
            "trades_last_hour": len(recent),
            "consecutive_losses": consecutive_losses,
            "overtrading": False,
            "revenge_trading": False,
            "alerts": [],
        }

        # Overtrading check
        if trades_today >= max_daily:
            result["overtrading"] = True
            result["alerts"].append(f"⛔ Max daily trades ({max_daily}) reached — HALT")

        if len(recent) > 10:
            result["overtrading"] = True
            result["alerts"].append(f"⚠️ {len(recent)} trades in last hour — excessive frequency")

        # Revenge trading: rapid trades after losses
        if consecutive_losses >= 3 and len(recent) > 5:
            result["revenge_trading"] = True
            result["alerts"].append(
                f"🔴 REVENGE TRADING DETECTED: {consecutive_losses} losses then {len(recent)} rapid trades"
            )

        return result

    # ──────────────────────────────────────────────────────────────────
    # HELPERS
    # ──────────────────────────────────────────────────────────────────

    @staticmethod
    def _calc_max_drawdown(pnls: List[float]) -> float:
        """Maximum drawdown from a PnL series."""
        if not pnls:
            return 0.0
        cumulative = 0.0
        peak = 0.0
        max_dd = 0.0
        for pnl in pnls:
            cumulative += pnl
            if cumulative > peak:
                peak = cumulative
            dd = peak - cumulative
            if dd > max_dd:
                max_dd = dd
        return max_dd

    @staticmethod
    def _empty_metrics() -> Dict:
        return {
            "total_trades": 0, "wins": 0, "losses": 0,
            "win_rate": 0, "avg_win": 0, "avg_loss": 0,
            "expectancy": 0, "profit_factor": 0,
            "sharpe_ratio": 0, "max_drawdown_pct": 0,
            "total_pnl": 0, "avg_rr": 0, "avg_confidence": 0,
            "consecutive_losses": 0, "regime_distribution": {},
        }
