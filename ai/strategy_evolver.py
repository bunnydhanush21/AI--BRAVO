"""
ai/strategy_evolver.py — AI Bravo Strategy Evolution Engine

Generates variations of existing strategies:
  - Tweak indicator parameters (EMA periods, RSI thresholds, ATR multipliers)
  - Modify entry/exit timing rules
  - Backtest variations using historical trade data from memory
  - Promote only statistically significant improvements

Uses historical trade outcomes as a pseudo-backtest — no synthetic data needed.
"""

import logging
import random
import json
import math
from typing import Dict, List
from copy import deepcopy

from backtesting.engine import BacktestEngine
from core.ranking_db import RankingDB

log = logging.getLogger("BravoEvolver")


class StrategyEvolver:
    """
    Generates and evaluates strategy variations.
    Promotes winners, discards losers — Darwinian strategy optimization.
    """

    # Minimum improvement threshold (statistically significant)
    MIN_IMPROVEMENT_PCT = 10  # Must be 10% better to justify promotion
    # Minimum trades to evaluate a variation
    MIN_EVAL_TRADES = 15
    # Maximum parameter deviation per generation
    MAX_MUTATION_PCT = 20

    def __init__(self, memory, analyzer):
        self.memory = memory
        self.analyzer = analyzer
        self._generation = 0
        self._variations_tested = 0
        log.info("StrategyEvolver initialized.")

    # ──────────────────────────────────────────────────────────────────
    # VARIATION GENERATION
    # ──────────────────────────────────────────────────────────────────

    def generate_variations(
        self, base_params: Dict, n_variations: int = 5
    ) -> List[Dict]:
        """
        Generate N variations of the base strategy parameters.
        Each variation mutates 1-3 parameters within bounds.
        """
        self._generation += 1
        variations = []

        param_ranges = {
            "confidence_threshold": (35, 85),
            "sl_pct_default": (0.005, 0.05),
            "tp_pct_default": (0.01, 0.10),
            "max_allocation_pct": (0.03, 0.15),
            "risk_per_trade_pct": (0.5, 2.0),
            "min_rr_ratio": (1.0, 3.0),
            "max_daily_trades": (5, 50),
        }

        for i in range(n_variations):
            variant = deepcopy(base_params)
            # Mutate 1-3 random parameters
            n_mutations = random.randint(1, min(3, len(param_ranges)))
            mutated_params = random.sample(list(param_ranges.keys()), n_mutations)

            mutations = []
            for param in mutated_params:
                if param not in variant:
                    continue
                lo, hi = param_ranges[param]
                current = variant[param]

                # Gaussian mutation around current value
                max_delta = current * (self.MAX_MUTATION_PCT / 100)
                delta = random.gauss(0, max_delta)
                new_val = current + delta

                # Clamp to valid range
                if isinstance(current, int):
                    new_val = int(max(lo, min(hi, round(new_val))))
                else:
                    new_val = round(max(lo, min(hi, new_val)), 4)

                variant[param] = new_val
                mutations.append(
                    {
                        "param": param,
                        "from": current,
                        "to": new_val,
                    }
                )

            tag = f"gen{self._generation}_v{i + 1}"
            variations.append(
                {
                    "tag": tag,
                    "params": variant,
                    "mutations": mutations,
                    "generation": self._generation,
                }
            )

        log.info(
            "Generated %d variations (generation %d) from base params",
            len(variations),
            self._generation,
        )

        return variations

    # ──────────────────────────────────────────────────────────────────
    # PSEUDO-BACKTEST EVALUATION
    # ──────────────────────────────────────────────────────────────────

    def evaluate_variation(
        self, variation: Dict, historical_trades: List[Dict] = None
    ) -> Dict:
        """
        Evaluate a strategy variation using historical trade outcomes.

        Simulates how the variation's parameter changes would have affected
        historical trade selection and outcomes.
        """
        self._variations_tested += 1

        if historical_trades is None:
            historical_trades = self.memory.get_closed_trades(limit=100)

        if len(historical_trades) < self.MIN_EVAL_TRADES:
            return {
                "tag": variation["tag"],
                "status": "insufficient_data",
                "trades_needed": self.MIN_EVAL_TRADES,
            }

        params = variation["params"]
        conf_threshold = params.get("confidence_threshold", 55)
        min_rr = params.get("min_rr_ratio", 1.5)
        sl_pct = params.get("sl_pct_default", 0.015)
        tp_pct = params.get("tp_pct_default", 0.03)

        # Simulate: which historical trades would this variation have taken?
        selected_trades = []
        for trade in historical_trades:
            # Would this trade have passed the confidence filter?
            trade_conf = trade.get("confidence", 0) * 10  # ATLAS 1-10 → 0-100
            if trade_conf < conf_threshold:
                continue

            # Would it have passed the R:R filter?
            trade_rr = trade.get("rr_ratio", 0)
            if trade_rr and trade_rr < min_rr:
                continue

            # Simulate adjusted SL/TP outcomes
            sim_trade = self._simulate_adjusted_trade(trade, sl_pct, tp_pct)
            selected_trades.append(sim_trade)

        if not selected_trades:
            return {
                "tag": variation["tag"],
                "status": "no_trades_selected",
                "reason": "All historical trades filtered out by this variation",
            }

        # Compute metrics for this simulated portfolio
        metrics = self._compute_variation_metrics(selected_trades)

        return {
            "tag": variation["tag"],
            "status": "evaluated",
            "trades_evaluated": len(selected_trades),
            "trades_filtered_out": len(historical_trades) - len(selected_trades),
            "metrics": metrics,
            "mutations": variation["mutations"],
        }

    def _simulate_adjusted_trade(
        self, trade: Dict, target_sl_pct: float, target_tp_pct: float
    ) -> Dict:
        """
        Simulate how a historical trade would have performed with
        different SL/TP parameters.
        """
        sim = deepcopy(trade)
        entry = trade.get("entry_price", 0)
        exit_price = trade.get("exit_price", 0)
        action = trade.get("action", "BUY")

        if entry <= 0:
            return sim

        is_buy = action.upper() == "BUY"

        # New SL/TP prices
        if is_buy:
            new_sl = entry * (1 - target_sl_pct)
            new_tp = entry * (1 + target_tp_pct)
        else:
            new_sl = entry * (1 + target_sl_pct)
            new_tp = entry * (1 - target_tp_pct)

        # Check: would the new SL have been hit before exit?
        # (Simplified: use the actual exit price as proxy)
        if exit_price:
            if is_buy:
                if exit_price <= new_sl:
                    # Would have been stopped out
                    sim["exit_price"] = new_sl
                    sim["pnl"] = (new_sl - entry) / entry * -100  # Loss
                    sim["outcome"] = "LOSS"
                elif exit_price >= new_tp:
                    sim["exit_price"] = new_tp
                    sim["pnl"] = (new_tp - entry) / entry * 100
                    sim["outcome"] = "WIN"
            else:
                if exit_price >= new_sl:
                    sim["exit_price"] = new_sl
                    sim["pnl"] = (entry - new_sl) / entry * -100
                    sim["outcome"] = "LOSS"
                elif exit_price <= new_tp:
                    sim["exit_price"] = new_tp
                    sim["pnl"] = (entry - new_tp) / entry * 100
                    sim["outcome"] = "WIN"

        return sim

    def _compute_variation_metrics(self, trades: List[Dict]) -> Dict:
        """Compute performance metrics for a set of simulated trades."""
        pnls = [t.get("pnl", 0) for t in trades if t.get("pnl") is not None]
        if not pnls:
            return {"win_rate": 0, "expectancy": 0, "sharpe": 0, "total_pnl": 0}

        wins = sum(1 for p in pnls if p > 0)
        total = len(pnls)
        win_rate = wins / total * 100

        avg_win = sum(p for p in pnls if p > 0) / wins if wins else 0
        losses = total - wins
        avg_loss = abs(sum(p for p in pnls if p < 0) / losses) if losses else 0

        expectancy = (win_rate / 100 * avg_win) - ((1 - win_rate / 100) * avg_loss)

        mean_pnl = sum(pnls) / len(pnls)
        variance = (
            sum((p - mean_pnl) ** 2 for p in pnls) / len(pnls) if len(pnls) > 1 else 0
        )
        std = math.sqrt(variance)
        sharpe = (mean_pnl / std * math.sqrt(252)) if std > 0 else 0

        return {
            "win_rate": round(win_rate, 2),
            "expectancy": round(expectancy, 4),
            "sharpe": round(sharpe, 3),
            "total_pnl": round(sum(pnls), 4),
            "avg_win": round(avg_win, 4),
            "avg_loss": round(avg_loss, 4),
            "trades_taken": total,
        }

    # ──────────────────────────────────────────────────────────────────
    # SELECTION & PROMOTION
    # ──────────────────────────────────────────────────────────────────

    # ──────────────────────────────────────────────────────────────────
    # NATIVE STRATEGY BUILDER (CLAUDE AI)
    # ──────────────────────────────────────────────────────────────────

    def generate_ai_strategy_rules(self, asset: str = "BTC-USD") -> dict:
        """
        Ask Claude to generate a new JSON rule-set for the Backtester.
        """
        try:
            import os
            from google import genai

            client = genai.Client(
                api_key=os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
            )

            prompt = (
                "You are an elite quantitative researcher. We are testing a Native Python Backtester.\n"
                "Generate a JSON object containing technical rules to BUY and SELL an asset.\n"
                "Available indicators: ema_9, ema_21, rsi_14, Close\n"
                "Operators allowed: >, <, >=, <=, ==\n"
                "\n"
                "CRITICAL INSTRUCTIONS:\n"
                "1. Avoid sideways markets: Ensure you use trend confirmation indicators.\n"
                "2. Avoid curve fitting: These rules will be tested across multiple assets simultaneously to ensure robustness.\n"
                "3. Focus on Net Profit and Max Drawdown. Higher Reward vs Risk Score wins.\n"
                "\n"
                "Format strictly as JSON:\n"
                "{\n"
                '  "buy": [{"indicator": "ema_9", "operator": ">", "value": "ema_21"}, {"indicator": "rsi_14", "operator": "<", "value": "30"}],\n'
                '  "sell": [{"indicator": "ema_9", "operator": "<", "value": "ema_21"}, {"indicator": "rsi_14", "operator": ">", "value": "70"}]\n'
                "}\n"
                "Output ONLY the JSON object. Do not include markdown formatting or prose."
            )
            response = client.models.generate_content(
                model="gemini-2.5-pro",
                contents=prompt,
                config=genai.types.GenerateContentConfig(
                    response_mime_type="application/json", temperature=0.7
                ),
            )

            return json.loads(response.text.strip())
        except Exception as e:
            log.error(f"Failed to generate AI rules: {e}")
            return None

    def evolve_and_select(self, base_params: Dict, n_variations: int = 5) -> Dict:
        """
        Full evolution cycle:
        1. Generate AI JSON Rules via Claude
        2. Test the rules in the BacktestEngine
        3. Evaluate traditional pseudo-variations
        """
        log.info("━━━ Strategy Evolution Cycle (Gen %d) ━━━", self._generation + 1)

        # 1. Native Strategy Builder (Cross-Asset Backtest & Ranking)
        ai_rules = self.generate_ai_strategy_rules()
        if ai_rules:
            log.info(
                "Successfully generated Native AI Strategy Rules. Running Cross-Asset Backtest..."
            )
            backtester = BacktestEngine(
                symbols=["BTC-USD", "ETH-USD", "AAPL", "EURUSD=X"], rules=ai_rules
            )
            bt_metrics = backtester.run()
            if bt_metrics:
                log.info(
                    f"AI Strategy Backtest Results: Win Rate: {bt_metrics.get('win_rate', 0):.2f}%, Risk/Reward Score: {bt_metrics.get('risk_reward_score', 0):.2f}"
                )

                # Save to XLSX Ranking Database
                rank_db = RankingDB()
                tag = f"gemini_native_v{self._generation}"
                rank_db.save_and_rank(tag, bt_metrics, json.dumps(ai_rules))

                # If the AI generated strategy has a good score, we could promote it.
                if bt_metrics.get("risk_reward_score", 0) > 10.0:
                    log.info(
                        "🚀 AI Generated Strategy is highly robust! Saving to memory."
                    )
                    self.memory.save_strategy_version(
                        version_tag=tag,
                        parameters={"rules": ai_rules},
                        metrics=bt_metrics,
                        reason="Native Cross-Asset Backtest passed Top Ranking",
                    )

        variations = self.generate_variations(base_params, n_variations)

        # Evaluate baseline
        baseline_trades = self.memory.get_closed_trades(limit=100)
        baseline_metrics = self.analyzer.compute_session_metrics(baseline_trades)

        # Evaluate variations
        results = []
        for var in variations:
            result = self.evaluate_variation(var, baseline_trades)
            if result.get("status") == "evaluated":
                results.append(result)

        if not results:
            return {
                "status": "no_viable_variations",
                "baseline": baseline_metrics,
                "generation": self._generation,
            }

        # Find best variation
        best = max(results, key=lambda r: r["metrics"].get("expectancy", -999))
        best_metrics = best["metrics"]

        # Statistical significance check
        improvement = self._calc_improvement(baseline_metrics, best_metrics)

        promoted = False
        if improvement >= self.MIN_IMPROVEMENT_PCT:
            # Save and promote the winning strategy
            version_id = self.memory.save_strategy_version(
                version_tag=best["tag"],
                parameters=variations[results.index(best)]["params"],
                metrics=best_metrics,
                reason=f"Evolution gen {self._generation}: {improvement:.1f}% improvement in expectancy",
            )
            self.memory.promote_strategy(version_id)
            promoted = True
            log.info(
                "🏆 PROMOTED %s: expectancy %.4f → %.4f (+%.1f%%)",
                best["tag"],
                baseline_metrics.get("expectancy", 0),
                best_metrics["expectancy"],
                improvement,
            )
        else:
            log.info(
                "No significant improvement (best: +%.1f%%, threshold: %d%%)",
                improvement,
                self.MIN_IMPROVEMENT_PCT,
            )

        return {
            "status": "completed",
            "generation": self._generation,
            "baseline_metrics": baseline_metrics,
            "variations_tested": len(results),
            "best_variation": best,
            "improvement_pct": round(improvement, 1),
            "promoted": promoted,
            "all_results": results,
        }

    def _calc_improvement(self, baseline: Dict, candidate: Dict) -> float:
        """Calculate percentage improvement in key metric (expectancy)."""
        base_exp = baseline.get("expectancy", 0)
        cand_exp = candidate.get("expectancy", 0)

        if base_exp <= 0:
            # If baseline expectancy is negative or zero, any positive is improvement
            return 100.0 if cand_exp > 0 else 0.0

        return ((cand_exp - base_exp) / abs(base_exp)) * 100

    # ──────────────────────────────────────────────────────────────────
    # REPORTING
    # ──────────────────────────────────────────────────────────────────

    def get_evolution_summary(self) -> Dict:
        """Summary of all evolution cycles."""
        return {
            "total_generations": self._generation,
            "total_variations_tested": self._variations_tested,
            "strategy_history": self.memory.get_strategy_history(limit=20),
            "active_strategy": self.memory.get_active_strategy(),
        }
