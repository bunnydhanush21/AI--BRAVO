import logging
from typing import Dict, Any

log = logging.getLogger("ModelMonitor")

class ModelMonitor:
    """
    Monitors LLM Model drift by analyzing historical confidence scores.
    Flags if average confidence drops significantly week-over-week.
    """
    
    def __init__(self, memory=None):
        self.memory = memory
        self.confidence_drop_threshold = 20.0  # 20% drop

    def check_drift(self) -> Dict[str, Any]:
        """
        Compare this week's average confidence against last week's.
        """
        if not self.memory:
            return {"drift_detected": False}
            
        recent_trades = self.memory.get_trades_since(hours=168)  # Last 7 days
        older_trades = self.memory.get_trades_since(hours=336)   # Last 14 days
        
        # Filter out the recent ones from older to get strictly week 2
        recent_ids = {t["id"] for t in recent_trades if "id" in t}
        baseline_trades = [t for t in older_trades if t.get("id") not in recent_ids]

        if len(recent_trades) < 5 or len(baseline_trades) < 5:
            return {"drift_detected": False, "reason": "Insufficient data"}

        recent_conf = sum(t.get("confidence", 0) for t in recent_trades) / len(recent_trades)
        baseline_conf = sum(t.get("confidence", 0) for t in baseline_trades) / len(baseline_trades)

        if baseline_conf > 0:
            drop_pct = ((baseline_conf - recent_conf) / baseline_conf) * 100
            if drop_pct >= self.confidence_drop_threshold:
                log.warning(f"ModelMonitor: DRIFT DETECTED! Confidence dropped {drop_pct:.1f}% ({baseline_conf:.1f} -> {recent_conf:.1f})")
                return {
                    "drift_detected": True,
                    "baseline": baseline_conf,
                    "recent": recent_conf,
                    "drop_pct": drop_pct
                }

        return {"drift_detected": False}
