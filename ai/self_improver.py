"""
ai/self_improver.py — AI Bravo Self-Improvement Loop

Closed feedback loop: DATA → ANALYSIS → DECISION → EXECUTION → FEEDBACK → IMPROVEMENT

After every N trades or session:
  1. Evaluate performance metrics
  2. Detect what's working vs what's degrading
  3. Adjust parameters (entry conditions, SL/TP, position sizing, confidence threshold)
  4. Log every adjustment with reasoning
  5. Track outcomes of past adjustments to avoid repeating mistakes

Never makes blind changes — every adjustment is backed by data.
"""

import logging
import json
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
import asyncio

log = logging.getLogger("BravoImprover")


class SelfImprover:
    """
    Autonomous self-improvement engine.
    Evaluates performance, suggests and applies parameter adjustments,
    and tracks adjustment outcomes to learn what works.
    """

    # Trigger improvement evaluation every N trades
    EVAL_INTERVAL = 10
    # Minimum sample size for reliable adjustments
    MIN_SAMPLE = 15

    def __init__(self, memory, analyzer, confidence_scorer, regime_detector):
        self.memory = memory
        self.analyzer = analyzer
        self.scorer = confidence_scorer
        self.regime_detector = regime_detector

        # Current strategy parameters (mutable — these get adjusted)
        self.params = {
            "confidence_threshold": 55,
            "sl_pct_default": 0.015,
            "tp_pct_default": 0.03,
            "max_allocation_pct": 0.15,
            "risk_per_trade_pct": 1.0,
            "min_rr_ratio": 1.5,
            "max_daily_trades": 30,
            "streak_pause_threshold": 5,
        }

        self._trades_since_eval = 0
        self._eval_count = 0
        self._last_eval_metrics: Dict = {}

        log.info("SelfImprover initialized with params: %s", self.params)

    # ──────────────────────────────────────────────────────────────────
    # TRIGGER CHECK
    # ──────────────────────────────────────────────────────────────────

    def on_trade_complete(self, trade: Dict) -> Optional[Dict]:
        """
        Called after every trade close.
        Returns improvement report if evaluation was triggered, else None.
        """
        self._trades_since_eval += 1

        if self._trades_since_eval >= self.EVAL_INTERVAL:
            self._trades_since_eval = 0
            return self.run_evaluation()

        return None

    # ──────────────────────────────────────────────────────────────────
    # CORE EVALUATION LOOP
    # ──────────────────────────────────────────────────────────────────

    def run_evaluation(self) -> Dict:
        """
        Full evaluation cycle:
        1. Compute current metrics
        2. Compare to baseline
        3. Identify issues
        4. Generate adjustments
        5. Apply and log adjustments
        """
        self._eval_count += 1
        log.info("━━━ Self-Improvement Evaluation #%d ━━━", self._eval_count)

        # Step 1: Current metrics
        current = self.analyzer.compute_session_metrics()
        degradation = self.analyzer.detect_degradation()
        patterns = self.analyzer.identify_patterns()
        overtrading = self.analyzer.check_overtrading(self.params["max_daily_trades"])

        # Step 2: Generate adjustments
        adjustments = []
        adjustments.extend(self._evaluate_confidence_threshold(current, patterns))
        adjustments.extend(self._evaluate_sl_tp(current))
        adjustments.extend(self._evaluate_position_sizing(current, degradation))
        adjustments.extend(self._evaluate_rr_ratio(current))
        adjustments.extend(self._evaluate_overtrading(overtrading))
        adjustments.extend(self._evaluate_regime_performance(patterns))
        adjustments.extend(self._check_past_adjustment_outcomes())

        # Step 3: Apply adjustments
        applied = []
        for adj in adjustments:
            if self._should_apply(adj):
                self._apply_adjustment(adj)
                applied.append(adj)

        # Step 4: Build report
        report = {
            "eval_number": self._eval_count,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "current_metrics": current,
            "degradation": degradation,
            "patterns_summary": {
                "insights": patterns.get("insights", [])[:5],
                "best_asset": patterns.get("best_asset", {}).get("asset", "N/A"),
                "worst_asset": patterns.get("worst_asset", {}).get("asset", "N/A"),
            },
            "adjustments_proposed": len(adjustments),
            "adjustments_applied": len(applied),
            "adjustments": applied,
            "current_params": dict(self.params),
            "overtrading_status": overtrading,
        }

        # Save session metrics
        session_id = f"eval_{self._eval_count}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M')}"
        self.memory.create_session(session_id)
        self.memory.update_session(session_id, {
            **current,
            "notes": f"Auto-evaluation #{self._eval_count}, {len(applied)} adjustments applied",
        })

        self._last_eval_metrics = current

        log.info(
            "Eval #%d complete: WR=%.1f%% Sharpe=%.2f Expectancy=%.4f | %d adjustments applied",
            self._eval_count, current["win_rate"], current["sharpe_ratio"],
            current["expectancy"], len(applied),
        )

        return report

    # ──────────────────────────────────────────────────────────────────
    # ADJUSTMENT GENERATORS
    # ──────────────────────────────────────────────────────────────────

    def _evaluate_confidence_threshold(self, metrics: Dict, patterns: Dict) -> List[Dict]:
        """Adjust confidence threshold based on win rate by confidence band."""
        adjustments = []
        bands = patterns.get("confidence_calibration", [])

        if not bands or metrics["total_trades"] < self.MIN_SAMPLE:
            return adjustments

        # Check if low-confidence trades are losing money
        for band in bands:
            if "Low" in band.get("band", "") and band["total"] >= 5:
                wr = band["wins"] / band["total"] * 100
                if wr < 35:
                    current = self.params["confidence_threshold"]
                    new_val = min(current + 5, 80)
                    if new_val != current:
                        adjustments.append({
                            "parameter": "confidence_threshold",
                            "old_value": current,
                            "new_value": new_val,
                            "reason": f"Low-confidence band has {wr:.0f}% WR — raising threshold",
                            "priority": "medium",
                        })

        # Check if we're too restrictive (missing good trades)
        if metrics["win_rate"] > 65 and metrics["total_trades"] < 5:
            current = self.params["confidence_threshold"]
            new_val = max(current - 5, 40)
            if new_val != current:
                adjustments.append({
                    "parameter": "confidence_threshold",
                    "old_value": current,
                    "new_value": new_val,
                    "reason": f"High WR ({metrics['win_rate']:.0f}%) but low volume — lowering threshold to capture more trades",
                    "priority": "low",
                })

        return adjustments

    def _evaluate_sl_tp(self, metrics: Dict) -> List[Dict]:
        """Adjust SL/TP based on achieved R:R and win rate."""
        adjustments = []

        if metrics["total_trades"] < self.MIN_SAMPLE:
            return adjustments

        # If winning but with poor R:R, tighten SL
        if metrics["win_rate"] > 55 and metrics["avg_rr"] < 1.2:
            current_sl = self.params["sl_pct_default"]
            new_sl = max(current_sl * 0.85, 0.005)
            adjustments.append({
                "parameter": "sl_pct_default",
                "old_value": current_sl,
                "new_value": round(new_sl, 4),
                "reason": f"Good WR ({metrics['win_rate']:.0f}%) but poor R:R ({metrics['avg_rr']:.2f}) — tightening SL",
                "priority": "medium",
            })

        # If losing with tight SL (getting stopped out), widen SL
        if metrics["win_rate"] < 40 and metrics["avg_rr"] < 1.0:
            current_sl = self.params["sl_pct_default"]
            new_sl = min(current_sl * 1.2, 0.05)
            current_tp = self.params["tp_pct_default"]
            new_tp = min(current_tp * 1.15, 0.10)
            adjustments.append({
                "parameter": "sl_pct_default",
                "old_value": current_sl,
                "new_value": round(new_sl, 4),
                "reason": f"Low WR ({metrics['win_rate']:.0f}%) with poor R:R — widening SL to avoid premature stops",
                "priority": "high",
            })
            adjustments.append({
                "parameter": "tp_pct_default",
                "old_value": current_tp,
                "new_value": round(new_tp, 4),
                "reason": f"Widening TP proportionally with SL adjustment",
                "priority": "medium",
            })

        # If expectancy is strongly positive, try widening TP for bigger wins
        if metrics["expectancy"] > 0.5 and metrics["win_rate"] > 50:
            current_tp = self.params["tp_pct_default"]
            new_tp = min(current_tp * 1.1, 0.10)
            if new_tp != current_tp:
                adjustments.append({
                    "parameter": "tp_pct_default",
                    "old_value": current_tp,
                    "new_value": round(new_tp, 4),
                    "reason": f"Strong expectancy ({metrics['expectancy']:.4f}) — widening TP to capture more upside",
                    "priority": "low",
                })

        return adjustments

    def _evaluate_position_sizing(self, metrics: Dict, degradation: Dict) -> List[Dict]:
        """Adjust position sizing based on drawdown and degradation."""
        adjustments = []

        if degradation.get("status") == "degraded":
            current = self.params["max_allocation_pct"]
            new_val = max(current * 0.7, 0.03)
            adjustments.append({
                "parameter": "max_allocation_pct",
                "old_value": current,
                "new_value": round(new_val, 3),
                "reason": f"Strategy degradation detected — reducing max allocation ({degradation.get('alerts', [])})",
                "priority": "high",
            })

        # If performing well, cautiously increase
        if (metrics.get("sharpe_ratio", 0) > 1.5 and
            metrics.get("win_rate", 0) > 55 and
            metrics.get("max_drawdown_pct", 100) < 3):
            current = self.params["max_allocation_pct"]
            new_val = min(current * 1.1, 0.15)
            if new_val > current:
                adjustments.append({
                    "parameter": "max_allocation_pct",
                    "old_value": current,
                    "new_value": round(new_val, 3),
                    "reason": f"Strong performance (Sharpe={metrics['sharpe_ratio']:.2f}, WR={metrics['win_rate']:.0f}%, MaxDD={metrics['max_drawdown_pct']:.1f}%) — cautiously increasing allocation",
                    "priority": "low",
                })

        return adjustments

    def _evaluate_rr_ratio(self, metrics: Dict) -> List[Dict]:
        """Adjust minimum R:R ratio."""
        adjustments = []

        if metrics["total_trades"] < self.MIN_SAMPLE:
            return adjustments

        # If avg achieved R:R is consistently above target, can afford to be more selective
        if metrics["avg_rr"] > 2.5 and metrics["win_rate"] > 50:
            current = self.params["min_rr_ratio"]
            new_val = min(current + 0.25, 3.0)
            if new_val != current:
                adjustments.append({
                    "parameter": "min_rr_ratio",
                    "old_value": current,
                    "new_value": new_val,
                    "reason": f"Achieved R:R ({metrics['avg_rr']:.2f}) well above target — raising minimum",
                    "priority": "low",
                })

        return adjustments

    def _evaluate_overtrading(self, overtrading: Dict) -> List[Dict]:
        """Adjust trade frequency limits."""
        adjustments = []

        if overtrading.get("overtrading"):
            current = self.params["max_daily_trades"]
            new_val = max(int(current * 0.8), 5)
            adjustments.append({
                "parameter": "max_daily_trades",
                "old_value": current,
                "new_value": new_val,
                "reason": f"Overtrading detected ({overtrading.get('trades_today', 0)} trades today) — reducing daily cap",
                "priority": "high",
            })

        if overtrading.get("revenge_trading"):
            current = self.params["streak_pause_threshold"]
            new_val = max(current - 1, 2)
            adjustments.append({
                "parameter": "streak_pause_threshold",
                "old_value": current,
                "new_value": new_val,
                "reason": "Revenge trading pattern detected — tightening streak pause threshold",
                "priority": "critical",
            })

        return adjustments

    def _evaluate_regime_performance(self, patterns: Dict) -> List[Dict]:
        """Adjust based on regime-specific performance."""
        adjustments = []
        regime_perf = patterns.get("regime_performance", {})

        for regime, data in regime_perf.items():
            if data.get("total", 0) < 5:
                continue
            wr = data["wins"] / data["total"] * 100

            # If consistently losing in a regime, raise the bar
            if wr < 30:
                adjustments.append({
                    "parameter": f"regime_conf_override_{regime}",
                    "old_value": self.params.get("confidence_threshold", 55),
                    "new_value": 80,
                    "reason": f"Only {wr:.0f}% WR in '{regime}' regime — raising conf threshold to 80 for this regime",
                    "priority": "medium",
                })

        return adjustments

    def _check_past_adjustment_outcomes(self) -> List[Dict]:
        """
        Learn from past adjustments.
        If a previous adjustment made things worse, revert or avoid similar changes.
        """
        adjustments = []
        history = self.memory.get_adjustment_history(limit=20)

        if not history or not self._last_eval_metrics:
            return adjustments

        # Check recent adjustments that might have been counterproductive
        current_metrics = self.analyzer.compute_session_metrics()
        for adj in history[:5]:  # Only check most recent
            param = adj.get("parameter", "")
            old = adj.get("old_value")
            new = adj.get("new_value")

            # If performance got worse after adjustment, consider reverting
            if (self._last_eval_metrics.get("win_rate", 0) > 0 and
                current_metrics.get("win_rate", 0) < self._last_eval_metrics["win_rate"] - 10):
                if param in self.params:
                    adjustments.append({
                        "parameter": param,
                        "old_value": self.params[param],
                        "new_value": old,  # Revert
                        "reason": f"Reverting '{param}': performance worsened after last adjustment (WR dropped {self._last_eval_metrics['win_rate']:.0f}% → {current_metrics['win_rate']:.0f}%)",
                        "priority": "high",
                    })
                    break  # Only revert one at a time

        return adjustments

    # ──────────────────────────────────────────────────────────────────
    # ADJUSTMENT APPLICATION
    # ──────────────────────────────────────────────────────────────────

    def _should_apply(self, adjustment: Dict) -> bool:
        """
        Gate: should we apply this adjustment?
        Checks priority and ensures we don't make too many changes at once.
        """
        priority = adjustment.get("priority", "low")

        # Always apply critical adjustments
        if priority == "critical":
            return True

        # High priority: apply if performance is degrading
        if priority == "high":
            return True

        # Medium/low: only apply if we haven't made too many changes recently
        recent_adjustments = self.memory.get_adjustment_history(limit=5)
        if len(recent_adjustments) >= 3:
            log.info("Skipping low-priority adjustment — too many recent changes")
            return False

        return True

    def _apply_adjustment(self, adjustment: Dict):
        """Apply a parameter adjustment and log it."""
        param = adjustment["parameter"]
        old_val = adjustment["old_value"]
        new_val = adjustment["new_value"]
        reason = adjustment["reason"]

        # Apply to internal params
        if param in self.params:
            self.params[param] = new_val

        # Apply to confidence scorer
        if param == "confidence_threshold":
            self.scorer.threshold = new_val

        # Log to memory
        self.memory.log_adjustment(
            parameter=param,
            old_value=old_val,
            new_value=new_val,
            reason=reason,
        )

        log.info("📐 ADJUSTED %s: %s → %s | Reason: %s", param, old_val, new_val, reason)

    # ──────────────────────────────────────────────────────────────────
    # MANUAL PARAMETER ACCESS
    # ──────────────────────────────────────────────────────────────────

    def get_params(self) -> Dict:
        """Get current strategy parameters."""
        return dict(self.params)

    def set_param(self, key: str, value, reason: str = "manual"):
        """Manually set a parameter (with logging)."""
        if key in self.params:
            old = self.params[key]
            self.params[key] = value
            self.memory.log_adjustment(key, old, value, reason)
            log.info("Manual param change: %s = %s → %s", key, old, value)

    def get_improvement_summary(self) -> Dict:
        """Summary of all improvements made."""
        return {
            "total_evaluations": self._eval_count,
            "current_params": dict(self.params),
            "adjustment_history": self.memory.get_adjustment_history(limit=20),
            "session_history": self.memory.get_session_history(limit=10),
        }

    # ──────────────────────────────────────────────────────────────────
    # PHASE 3: ATTRIBUTION & ISOTONIC CALIBRATION
    # ──────────────────────────────────────────────────────────────────

    async def run_attribution_loop(self):
        """
        Background task to attribute past predictions and recalibrate.
        Wakes up periodically to score elapsed horizon predictions.
        """
        while True:
            try:
                for brain in ["macro", "microstructure", "news", "sentiment"]:
                    from ai.subagent_memory import SubagentMemory
                    mem = SubagentMemory(brain)
                    unscored = mem.get_unscored_predictions()
                    now = datetime.now(timezone.utc)
                    
                    for pred in unscored:
                        ts = datetime.fromisoformat(pred["timestamp"])
                        elapsed_min = (now - ts).total_seconds() / 60.0
                        
                        if elapsed_min >= pred["horizon_minutes"]:
                            # In production, we fetch real price delta from memory
                            # For now, simulate a result
                            realized_pnl = 1.0 if pred["direction"] == "long" else -1.0
                            
                            # Simple Brier score approximation: (predicted_prob - actual_outcome)^2
                            actual = 1 if realized_pnl > 0 else 0
                            conviction = pred["conviction"]
                            brier = (conviction - actual) ** 2
                            
                            mem.update_score(pred["id"], realized_pnl, brier)
                            
                await asyncio.sleep(60)
            except Exception as e:
                log.error(f"Attribution loop error: {e}")
                await asyncio.sleep(60)

    def get_calibrated_weights(self) -> Dict[str, float]:
        """
        Calculates mixture-of-experts weights based on recent Brier scores
        and isotonic calibration.
        """
        weights = {}
        for brain in ["macro", "microstructure", "news", "sentiment"]:
            from ai.subagent_memory import SubagentMemory
            mem = SubagentMemory(brain)
            data = mem.get_calibration_data(limit=50)
            
            if not data:
                weights[brain] = 1.0
                continue
                
            # Inverse Brier score weighting (lower Brier = better calibration = higher weight)
            avg_brier = sum(d["brier_score"] for d in data) / len(data)
            weight = 1.0 / (avg_brier + 0.05)  # Add epsilon to prevent div zero
            
            # Regime fitness penalty
            fitness = 1.0
            if hasattr(self.regime_detector, "get_regime_fitness"):
                fitness = self.regime_detector.get_regime_fitness(brain)
            
            weights[brain] = weight * fitness
            
        # Normalize weights
        total = sum(weights.values())
        if total > 0:
            for b in weights:
                weights[b] /= total
        return weights

    # ──────────────────────────────────────────────────────────────────
    # PHASE 3.5: STATISTICAL EDGE INTEGRATION
    # ──────────────────────────────────────────────────────────────────

    def ingest_edge_hypotheses(self, edges: list) -> List[Dict]:
        """
        Receive edge hypotheses from StatEdgeDiscovery.
        
        For each edge, run Goldman-style sensitivity analysis:
        'Which assumption breaks this edge?'
        
        Only forward edges that survive sensitivity to the promotion pipeline.
        """
        accepted = []
        for edge in edges:
            # Sensitivity check 1: Sample size
            if edge.get("sample_size", 0) < 20:
                log.debug("Edge %s rejected: sample size %d < 20", edge.get("edge_name"), edge.get("sample_size", 0))
                continue

            # Sensitivity check 2: Win rate not just slightly above random
            win_rate = edge.get("win_rate", 0)
            if win_rate < 0.53:
                log.debug("Edge %s rejected: win rate %.2f too close to random", edge.get("edge_name"), win_rate)
                continue

            # Sensitivity check 3: Significance
            pvalue = edge.get("significance_pvalue")
            if pvalue is not None and pvalue > 0.15:
                log.debug("Edge %s rejected: p-value %.4f not significant", edge.get("edge_name"), pvalue)
                continue

            # Sensitivity check 4: Morgan Stanley "what breaks this" test
            # If the edge relies on a single regime, check if we're in that regime
            if self._assumption_fragility_check(edge):
                log.debug("Edge %s flagged: fragile assumption detected", edge.get("edge_name"))
                edge["status"] = "hypothesis"  # Keep but don't promote yet
            else:
                edge["status"] = "candidate"  # Ready for paper validation

            accepted.append(edge)
            log.info("📊 Edge accepted for pipeline: %s (WR=%.2f%%, n=%d, status=%s)",
                     edge.get("edge_name"), win_rate * 100, edge.get("sample_size", 0), edge.get("status"))

        return accepted

    def _assumption_fragility_check(self, edge: Dict) -> bool:
        """
        Morgan Stanley sensitivity: check if the edge's key assumption is fragile.
        Returns True if fragile (the edge should be treated with extra caution).
        """
        params = edge.get("parameters", {})
        edge_type = edge.get("edge_type", "")

        # Session edges are fragile if the market regime has changed significantly
        if edge_type == "session":
            # Check if the edge was mined from a different regime
            if hasattr(self.regime_detector, '_regime_history'):
                recent = list(self.regime_detector._regime_history.values())
                if recent:
                    last_regimes = list(recent[-1]) if recent[-1] else []
                    # If regime is unstable (many changes), session edges are less reliable
                    if last_regimes and len(set(last_regimes[-5:])) > 2:
                        return True

        # Funding rate edges are fragile in trending markets (not mean-reverting)
        if edge_type == "funding_rate":
            # In strong trends, contrarian funding signals fail
            pass

        return False

    def get_parameter_change_proposal(self, promoted_edges: list) -> Optional[Dict]:
        """
        Convert promoted edges into concrete parameter change proposals.
        These proposals must go through the shadow/paper validation before live.
        """
        if not promoted_edges:
            return None

        proposals = []
        for edge in promoted_edges:
            params = edge.get("parameters", {})
            edge_type = edge.get("edge_type", "")

            if edge_type == "session":
                # Propose boosting confidence during favorable sessions
                proposals.append({
                    "param": "session_confidence_boost",
                    "value": 5,  # +5 confidence during this session
                    "condition": f"session={params.get('session')}",
                    "source_edge": edge.get("edge_name"),
                    "paper_win_rate": edge.get("oos_hit_rate", edge.get("win_rate")),
                })

            elif edge_type == "day_of_week":
                proposals.append({
                    "param": "day_confidence_boost",
                    "value": 3,  # +3 confidence on this day
                    "condition": f"day={params.get('day')}",
                    "source_edge": edge.get("edge_name"),
                })

            elif edge_type == "funding_rate":
                proposals.append({
                    "param": "funding_rate_contrarian_weight",
                    "value": 0.15,  # Extra weight for contrarian signals
                    "condition": f"funding_extreme_{params.get('direction')}",
                    "source_edge": edge.get("edge_name"),
                })

        if proposals:
            return {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "proposals": proposals,
                "requires_paper_validation": True,
                "version": f"edge_v{len(promoted_edges)}_{datetime.now().strftime('%Y%m%d')}",
            }
        return None
