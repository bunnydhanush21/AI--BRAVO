import logging
from typing import Dict, Any
from infrastructure.ctrader.client import OrderType

log = logging.getLogger("ExecutionEngine")

class ExecutionEngine:
    """
    Final step in the trading pipeline.
    Applies Risk Management sizing and sends the execution request to cTrader.
    """

    def __init__(self, exchange, risk_manager):
        self.exchange = exchange
        self.risk_manager = risk_manager

    async def execute_signal(self, scored_signal: Dict[str, Any]):
        """Executes a fully vetted and scored signal."""
        asset = scored_signal.get("asset")
        direction = scored_signal.get("direction", "").upper()
        
        # 1. Apply Risk Management
        approved, volume = self.risk_manager.calculate_position_size(scored_signal)
        
        if not approved or volume <= 0:
            log.warning(f"Execution Engine rejected trade for {asset} (Risk Manager denied)")
            return {"status": "error", "message": "Risk limits exceeded"}

        # 2. Extract execution parameters
        entry_price = scored_signal.get("entry", 0.0)
        sl_price = scored_signal.get("sl", 0.0)
        tp_price = scored_signal.get("tp", 0.0)
        
        # Determine order type based on whether entry price is specified
        order_type = OrderType.LIMIT if entry_price > 0 else OrderType.MARKET

        log.info(f"🚀 Executing {direction} on {asset} | Vol: {volume} | Type: {order_type.name} | SL: {sl_price} | TP: {tp_price}")

        # 3. Route to cTrader Client
        if direction == "BUY":
            res = await self.exchange.place_buy_order(
                symbol=asset,
                volume=volume,
                sl=sl_price,
                tp=tp_price,
                order_type=order_type,
                entry_price=entry_price
            )
        elif direction == "SELL":
            res = await self.exchange.place_sell_order(
                symbol=asset,
                volume=volume,
                sl=sl_price,
                tp=tp_price,
                order_type=order_type,
                entry_price=entry_price
            )
        else:
            log.error(f"Unknown direction '{direction}' for {asset}")
            return {"status": "error", "message": "Unknown direction"}

        if res.get("status") == "ok":
            log.info(f"✅ Trade executed successfully on cTrader. Ticket: {res.get('ticket')}")
        else:
            log.error(f"❌ cTrader execution failed: {res.get('message')}")
            
        return res
