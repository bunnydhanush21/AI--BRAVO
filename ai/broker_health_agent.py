import logging
import time
from typing import Dict, Any

log = logging.getLogger("BrokerHealthAgent")

class BrokerHealthAgent:
    """
    AAMIES Broker Health Agent.
    Monitors execution quality across connected exchanges.
    Tracks latency, slippage, fill quality, and API rate limits.
    If a broker degrades, it can route executions to a backup or halt.
    """

    def __init__(self):
        self.metrics = {
            "bybit": {"latency_ms": [], "slippage_pct": [], "errors": 0},
            "ctrader": {"latency_ms": [], "slippage_pct": [], "errors": 0}
        }
        self.max_history = 50

    def record_execution(self, broker: str, start_time: float, end_time: float, 
                         expected_price: float, fill_price: float, error: bool = False):
        """Record the metrics of a single execution."""
        if broker not in self.metrics:
            return
            
        b_metrics = self.metrics[broker]
        
        if error:
            b_metrics["errors"] += 1
            log.warning(f"BrokerHealth: {broker.upper()} recorded an execution error.")
            return

        latency = (end_time - start_time) * 1000
        b_metrics["latency_ms"].append(latency)
        
        if expected_price > 0 and fill_price > 0:
            slippage = abs((fill_price - expected_price) / expected_price) * 100
            b_metrics["slippage_pct"].append(slippage)
            
        # Keep history bounded
        if len(b_metrics["latency_ms"]) > self.max_history:
            b_metrics["latency_ms"].pop(0)
        if len(b_metrics["slippage_pct"]) > self.max_history:
            b_metrics["slippage_pct"].pop(0)

    def evaluate_broker_health(self, broker: str) -> Dict[str, Any]:
        """Assess the current health of a broker based on recent metrics."""
        if broker not in self.metrics:
            return {"status": "unknown"}
            
        b_metrics = self.metrics[broker]
        
        avg_latency = sum(b_metrics["latency_ms"]) / len(b_metrics["latency_ms"]) if b_metrics["latency_ms"] else 0
        avg_slippage = sum(b_metrics["slippage_pct"]) / len(b_metrics["slippage_pct"]) if b_metrics["slippage_pct"] else 0
        
        status = "HEALTHY"
        if avg_latency > 1500 or avg_slippage > 0.5 or b_metrics["errors"] > 3:
            status = "DEGRADED"
        if avg_latency > 5000 or b_metrics["errors"] > 10:
            status = "CRITICAL"
            
        if status != "HEALTHY":
            log.warning(f"BrokerHealth: {broker.upper()} is {status}. Latency: {avg_latency:.2f}ms, Slippage: {avg_slippage:.4f}%")
            
        return {
            "status": status,
            "avg_latency_ms": avg_latency,
            "avg_slippage_pct": avg_slippage,
            "recent_errors": b_metrics["errors"]
        }
