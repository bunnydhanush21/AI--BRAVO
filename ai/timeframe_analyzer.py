import logging
from typing import Dict, Optional

log = logging.getLogger("TimeframeAnalyzer")

class TimeframeAnalyzer:
    """
    Multi-Timeframe Confluence Checker.
    Evaluates alignment across 5m, 1h, and 4h structural trends.
    """
    
    def __init__(self):
        self.required_timeframes = ["5m", "1h", "4h"]

    def check_confluence(self, multi_tf_features: Dict[str, Dict]) -> Dict[str, str]:
        """
        Takes a dict of features mapped by timeframe.
        Returns {"status": "bullish" | "bearish" | "mixed" | "insufficient_data"}
        """
        for tf in self.required_timeframes:
            if tf not in multi_tf_features or multi_tf_features[tf] is None:
                return {"status": "insufficient_data"}

        trends = {}
        for tf in self.required_timeframes:
            feats = multi_tf_features[tf]
            ema_9 = feats.get("ema_9", 0)
            ema_21 = feats.get("ema_21", 0)
            ema_50 = feats.get("ema_50", 0)

            # Simple trend heuristic based on EMAs
            if ema_9 > ema_21 and ema_21 > ema_50:
                trends[tf] = "bullish"
            elif ema_9 < ema_21 and ema_21 < ema_50:
                trends[tf] = "bearish"
            else:
                trends[tf] = "mixed"

        # Check confluence
        all_bullish = all(t == "bullish" for t in trends.values())
        all_bearish = all(t == "bearish" for t in trends.values())

        if all_bullish:
            return {"status": "bullish"}
        if all_bearish:
            return {"status": "bearish"}
            
        return {"status": "mixed"}
