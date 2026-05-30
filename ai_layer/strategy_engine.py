import logging
from typing import Dict, Any, List

log = logging.getLogger("StrategyEngine")

class StrategyEngine:
    """
    Multi-strategy support framework. 
    Routes scored signals to the appropriate execution strategy.
    """

    def __init__(self, execution_engine=None):
        self.strategies = []
        self.execution_engine = execution_engine

    def register_strategy(self, strategy_name: str):
        """Phase 4 will implement specific strategy objects."""
        self.strategies.append(strategy_name)
        log.info(f"Registered strategy: {strategy_name}")

    async def process_scored_signal(self, scored_signal: Dict[str, Any]):
        """
        Receives a fully scored and analyzed signal.
        Decides whether to route it to the Risk Engine for execution.
        """
        action = scored_signal.get("execution_action")
        asset = scored_signal.get("asset")
        confidence = scored_signal.get("final_confidence", 0.0)
        
        if action == "REJECT":
            log.info(f"Strategy Engine REJECTED signal for {asset}. Confidence too low ({confidence:.2f}).")
            return None
            
        if action == "HOLD":
            log.info(f"Strategy Engine holding signal for {asset}. Awaiting better confirmation.")
            return None
            
        log.info(f"Strategy Engine ACCEPTED signal for {asset}. Routing to Execution Engine...")
        
        if self.execution_engine:
            await self.execution_engine.execute_signal(scored_signal)
        else:
            log.warning("Execution Engine not injected. Trade will not be placed.")
            
        return scored_signal
