import logging
from datetime import datetime, timezone

log = logging.getLogger("LiquiditySpecialist")

class LiquiditySpecialist:
    """
    Evaluates market liquidity and session quality for XAUUSD.
    Focuses on institutional activity, primarily during London and NY sessions.
    """
    
    def __init__(self):
        self.name = "Liquidity"

    def evaluate(self, current_time: datetime = None) -> dict:
        """
        Returns a confidence score (0-100) and an explanation based on liquidity.
        """
        if current_time is None:
            current_time = datetime.now(timezone.utc)
            
        hour = current_time.hour
        
        # London Session: ~07:00 UTC to 16:00 UTC
        # NY Session: ~13:00 UTC to 22:00 UTC
        # Optimal Overlap: 13:00 UTC to 16:00 UTC
        
        score = 0
        reason = ""
        
        if 13 <= hour < 16:
            score = 95
            reason = "Optimal liquidity: London and New York session overlap."
        elif 7 <= hour < 13:
            score = 80
            reason = "Strong liquidity: London session active."
        elif 16 <= hour < 21:
            score = 70
            reason = "Moderate liquidity: New York session active."
        else:
            score = 30
            reason = "Poor liquidity: Asian session or post-NY drain. Avoid unless strong news catalyst."

        log.debug(f"[LiquiditySpecialist] Score: {score}% | {reason}")
        
        return {
            "score": score,
            "explanation": reason
        }
