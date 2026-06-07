import logging
import sqlite3
from typing import Dict, Any

log = logging.getLogger("MetaLearningEngine")

class MetaLearningEngine:
    """
    AAMIES Meta-Learning Layer.
    Continuously reviews the Trade DNA Database to adjust 
    agent rankings, ensemble weights, and system logic.
    "What Works?" - Ranks Sources, Strategies, Regimes, and Risk Profiles.
    """

    def __init__(self, trade_dna_db_path: str = "data/trade_dna.sqlite"):
        self.db_path = trade_dna_db_path
        self.ensemble_weights = {
            "Technical": 1.0,
            "Orderflow": 1.0,
            "Narrative": 1.0,
            "Macro": 1.0,
            "Regime": 1.0,
            "Risk": 1.0
        }

    def evaluate_recent_performance(self):
        """Analyzes recent trades to dynamically update ensemble weights."""
        log.info("Meta-Learning Engine running performance evaluation...")
        
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                # We check performance of the last 50 closed trades
                cursor.execute("""
                    SELECT r_multiple, strategy_scores, pnl_usd, human_reasoning, confidence_score
                    FROM trade_dna 
                    WHERE exit_time IS NOT NULL 
                    ORDER BY exit_time DESC LIMIT 50
                """)
                rows = cursor.fetchall()
                
                if not rows:
                    log.info("Not enough trade data for Meta-Learning.")
                    return
                    
                total_r = sum(r[0] for r in rows if r[0] is not None)
                total_pnl = sum(r[2] for r in rows if r[2] is not None)
                log.info(f"Recent Total R-Multiple: {total_r:.2f} | PnL: ${total_pnl:.2f}")
                
                # Dynamic Optimization for Gold Sniper:
                # If we are failing to hit the 20-pip precision mark (e.g. low R, negative PnL),
                # we need to heavily penalize the Trend agent and lean strictly on Liquidity/Volatility.
                if total_r < 0:
                    self.ensemble_weights["Technical"] *= 0.8
                    self.ensemble_weights["Narrative"] *= 0.8
                    self.ensemble_weights["Liquidity"] = min(2.0, self.ensemble_weights.get("Liquidity", 1.0) * 1.2)
                    self.ensemble_weights["Volatility"] = min(2.0, self.ensemble_weights.get("Volatility", 1.0) * 1.2)
                    log.warning("System underperforming the 20-pip strike goal. Penalizing Technicals, heavily boosting Liquidity and Volatility strictness.")
                else:
                    log.info("System is hitting the 20-pip targets consistently. No major weight changes needed.")
                    
        except sqlite3.OperationalError:
            log.warning("Trade DNA database not ready for Meta-Learning yet.")

    def get_ensemble_weights(self) -> Dict[str, float]:
        return self.ensemble_weights
