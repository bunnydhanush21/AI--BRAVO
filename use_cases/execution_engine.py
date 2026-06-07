import logging
import os
from typing import Dict, Any
from infrastructure.ctrader.client import OrderType
from core.rust_bridge import get_bybit_client, get_execution_pipeline, OrderRequest

from use_cases.execution_multiplexer import ExecutionMultiplexer

log = logging.getLogger("ExecutionEngine")

class ExecutionEngine:
    """
    Final step in the trading pipeline.
    Applies Risk Management sizing and sends the execution request to the Multiplexer.
    """

    def __init__(self, exchange, risk_manager, delta_client=None):
        self.exchange = exchange
        self.risk_manager = risk_manager
        self.delta_client = delta_client
        
        # Phase 2: Rust Execution Core Integration
        self.pipeline = get_execution_pipeline(1024)
        
        bybit_api_key = os.getenv("BYBIT_API_KEY", "")
        bybit_api_secret = os.getenv("BYBIT_API_SECRET", "")
        bybit_testnet = os.getenv("BYBIT_TESTNET", "true").lower() == "true"
        
        self.bybit = get_bybit_client(bybit_api_key, bybit_api_secret, bybit_testnet)
        
        # Initialize Multiplexer
        self.multiplexer = ExecutionMultiplexer(exchange, self.bybit, self.delta_client)
        
        if self.bybit:
            log.info("🚀 Rust Bybit Execution Client Initialized")
        else:
            log.warning("Rust Bybit Client unavailable. Crypto execution disabled.")

    async def execute_signal(self, scored_signal: Dict[str, Any]):
        """Executes a fully vetted and scored signal."""
        asset = scored_signal.get("asset")
        direction = scored_signal.get("direction", "").upper()
        
        # 1. Conviction Engine Filter (Aggressive Growth Mode)
        conviction_score = scored_signal.get("tqi_score", "A") # Default A if not scored
        is_aggressive_mode = os.getenv("AGGRESSIVE_MODE", "true").lower() == "true"
        
        if is_aggressive_mode and conviction_score in ["B", "C"]:
            log.warning(f"🛡️ Aggressive Mode: Rejected {asset} trade. Conviction too low (TQI: {conviction_score})")
            return {"status": "error", "message": f"Rejected by Conviction Engine: TQI {conviction_score}"}

        # 2. Apply Risk Management
        approved, volume = self.risk_manager.calculate_position_size(scored_signal)
        
        if not approved or volume <= 0:
            log.warning(f"Execution Engine rejected trade for {asset} (Risk Manager denied)")
            return {"status": "error", "message": "Risk limits exceeded"}

        # 3. Extract execution parameters
        entry_price = scored_signal.get("entry", 0.0)
        sl_price = scored_signal.get("sl", 0.0)
        tp_price = scored_signal.get("tp", 0.0)
        
        order_type = OrderType.LIMIT if entry_price > 0 else OrderType.MARKET

        log.info(f"🚀 Executing {direction} on {asset} | Vol: {volume} | TQI: {conviction_score} | Type: {order_type.name}")

        if self.pipeline:
            try:
                order = OrderRequest(asset, direction, volume, sl_price, tp_price, "")
                self.pipeline.submit(order)
            except Exception as e:
                log.debug(f"Pipeline submission error: {e}")

        # 4. Route to Multiplexer
        res = await self.multiplexer.route_order(
            asset=asset,
            direction=direction,
            volume=volume,
            sl_price=sl_price,
            tp_price=tp_price,
            order_type=order_type,
            conviction_score=conviction_score
        )
        return res
