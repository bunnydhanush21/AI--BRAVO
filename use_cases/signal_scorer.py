import logging
from typing import Dict, Any

log = logging.getLogger("SignalScorer")

class SignalScorer:
    """
    Evaluates a parsed Telegram signal and combines it with Contextual Market Analysis
    to produce a final, probabilistic confidence score (0.0 to 1.0).
    """

    def __init__(self, analyst, learning_engine=None):
        self.analyst = analyst
        self.learning_engine = learning_engine

    async def score_signal(self, parsed_signal: Dict[str, Any]) -> Dict[str, Any]:
        """
        Takes a parsed signal, requests market context analysis, and outputs a final scored signal.
        """
        # 1. Base Confidence from Telegram extraction (0.0 - 1.0)
        base_confidence = parsed_signal.get("confidence", 0.5)
        
        # 2. Get Market Analysis (Modifier 0.0 - 1.5)
        analysis = await self.analyst.analyze_signal(parsed_signal)
        modifier = analysis.get("confidence_modifier", 1.0)
        
        # 3. Calculate Final Confidence
        final_confidence = min(max(base_confidence * modifier, 0.0), 1.0)
        
        # 4. Determine execution viability
        # We reject if suggested action is REJECT, or if final confidence is below dynamic threshold.
        suggested_action = analysis.get("suggested_action", "HOLD")
        
        min_threshold = 0.4
        if self.learning_engine:
            min_threshold = self.learning_engine.get_param("min_confidence_threshold", 0.4)
            
        if final_confidence < min_threshold:
            suggested_action = "REJECT"
            
        scored_signal = {
            **parsed_signal,
            "analysis": analysis,
            "final_confidence": final_confidence,
            "execution_action": suggested_action
        }
        
        log.info(f"Signal Scored | Asset: {parsed_signal.get('asset')} | Base: {base_confidence:.2f} | Mod: {modifier:.2f} | Final: {final_confidence:.2f} | Action: {suggested_action}")
        
        return scored_signal
