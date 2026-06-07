import logging
from typing import Dict, Any

log = logging.getLogger("ConvictionEngine")

class ConvictionEngine:
    """
    Evaluates market conditions and signal parameters to generate a Trade Quality Index (TQI).
    Used primarily in Aggressive Growth Mode to filter sub-optimal trades.
    Grades: S+, S, A, B, C
    """
    def __init__(self):
        log.info("🔥 Conviction Engine initialized. Ready to calculate TQI.")

    def _score_momentum(self, signal: Dict[str, Any]) -> int:
        # Mock logic: In production, this would query the tick_bundle for MACD/RSI slope
        return signal.get("momentum_score", 50)

    def _score_liquidity(self, signal: Dict[str, Any]) -> int:
        # Mock logic: In production, query order book depth from Delta/cTrader
        return signal.get("liquidity_score", 50)

    def _score_trend_alignment(self, signal: Dict[str, Any]) -> int:
        return signal.get("trend_alignment", 50)

    def calculate_tqi(self, signal: Dict[str, Any]) -> str:
        """
        Calculates the Trade Quality Index.
        Returns 'S+', 'S', 'A', 'B', or 'C'.
        """
        asset = signal.get("asset", "")
        base_confidence = signal.get("confidence", 0.5) * 100
        
        momentum = self._score_momentum(signal)
        liquidity = self._score_liquidity(signal)
        trend = self._score_trend_alignment(signal)
        
        # Weighted Score Calculation
        total_score = (base_confidence * 0.4) + (momentum * 0.3) + (trend * 0.2) + (liquidity * 0.1)
        
        # Asset Specific Boosts (ETH & XAUUSD are favored in Aggressive Mode)
        if asset in ["XAUUSD", "ETHUSDT", "ETHUSD"]:
            total_score += 5.0

        if total_score >= 95:
            grade = "S+"
        elif total_score >= 88:
            grade = "S"
        elif total_score >= 75:
            grade = "A"
        elif total_score >= 60:
            grade = "B"
        else:
            grade = "C"

        log.info(f"TQI Evaluated for {asset} -> Score: {total_score:.1f} | Grade: {grade}")
        return grade

    def enrich_signal(self, signal: Dict[str, Any]) -> Dict[str, Any]:
        """Adds TQI metrics directly into the signal dictionary."""
        grade = self.calculate_tqi(signal)
        signal["tqi_score"] = grade
        signal["final_confidence"] = signal.get("confidence", 0.5) # Preserve base
        return signal
