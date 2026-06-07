import logging
from typing import Dict, Any

from .specialists.liquidity_specialist import LiquiditySpecialist
from .specialists.volatility_specialist import VolatilitySpecialist

log = logging.getLogger("GoldSniper")

class GoldSniper:
    """
    Adaptive Market Intelligence Companion for XAUUSD.
    The Gold Sniper forms a consensus across specialized agents.
    It demands an 85% confidence score to greenlight a 20-pip precision strike.
    """

    def __init__(self):
        self.liquidity_specialist = LiquiditySpecialist()
        self.volatility_specialist = VolatilitySpecialist()
        self.confidence_threshold = 85.0

    def evaluate_opportunity(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Polls the specialists and builds a consensus score.
        market_data requires:
          - current_spread_pips
          - current_atr_pips
          - trend_score (0-100) from the autonomous scanner/trend engine
        """
        log.info("🎯 Gold Sniper is analyzing the crosshairs...")

        # 1. Query Specialists
        liq_eval = self.liquidity_specialist.evaluate()
        vol_eval = self.volatility_specialist.evaluate(
            current_spread_pips=market_data.get("current_spread_pips", 1.5),
            current_atr_pips=market_data.get("current_atr_pips", 25.0)
        )
        
        # Trend is handled by existing pipeline, passed in here
        trend_score = market_data.get("trend_score", 50.0)

        # 2. Consensus Logic (Weights can be adjusted by MetaLearning Engine)
        consensus_score = (liq_eval["score"] * 0.3) + (vol_eval["score"] * 0.3) + (trend_score * 0.4)
        
        # 3. Human-first reasoning
        reasons = [
            f"Liquidity ({liq_eval['score']}%): {liq_eval['explanation']}",
            f"Volatility ({vol_eval['score']}%): {vol_eval['explanation']}",
            f"Trend Alignment ({trend_score}%): Base technical alignment."
        ]

        decision = "WAIT"
        if consensus_score >= self.confidence_threshold:
            decision = "EXECUTE_20_PIP_STRIKE"
            log.warning(f"🔫 [EXECUTE] Confidence {consensus_score:.1f}% >= Threshold. Precision strike authorized.")
        else:
            log.info(f"🛑 [WAIT] Confidence {consensus_score:.1f}% < Threshold. Capital preserved.")

        return {
            "decision": decision,
            "confidence_score": consensus_score,
            "reasoning": reasons,
            "specialist_breakdown": {
                "liquidity": liq_eval["score"],
                "volatility": vol_eval["score"],
                "trend": trend_score
            }
        }
