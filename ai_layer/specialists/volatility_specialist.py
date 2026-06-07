import logging

log = logging.getLogger("VolatilitySpecialist")

class VolatilitySpecialist:
    """
    Evaluates if market volatility is healthy for a clean 20-pip move.
    Rejects conditions where spreads are too high or ATR is dangerously low/high.
    """

    def __init__(self):
        self.name = "Volatility"

    def evaluate(self, current_spread_pips: float, current_atr_pips: float) -> dict:
        """
        Returns a confidence score (0-100) based on volatility metrics.
        - XAUUSD spread should ideally be under 2.0 pips.
        - ATR should support a 20 pip move easily.
        """
        score = 100
        reasons = []

        # Spread evaluation
        if current_spread_pips <= 1.0:
            reasons.append(f"Spread is excellent ({current_spread_pips} pips).")
        elif current_spread_pips <= 2.5:
            score -= 15
            reasons.append(f"Spread is acceptable ({current_spread_pips} pips).")
        else:
            score -= 50
            reasons.append(f"Spread is suspiciously wide ({current_spread_pips} pips). Liquidity risk.")

        # ATR evaluation (Assuming H1 or M15 ATR)
        if current_atr_pips >= 30.0:
            reasons.append(f"Healthy volatility. ATR ({current_atr_pips} pips) easily supports a 20-pip target.")
        elif current_atr_pips >= 20.0:
            score -= 20
            reasons.append(f"Moderate volatility. ATR ({current_atr_pips} pips) makes a 20-pip target tight but viable.")
        else:
            score -= 60
            reasons.append(f"Market compression. ATR ({current_atr_pips} pips) is too low to safely target 20 pips.")

        score = max(0, min(100, score))
        explanation = " ".join(reasons)
        
        log.debug(f"[VolatilitySpecialist] Score: {score}% | {explanation}")

        return {
            "score": score,
            "explanation": explanation
        }
