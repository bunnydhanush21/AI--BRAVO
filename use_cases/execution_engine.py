import logging
import os
from typing import Dict, Any
from infrastructure.ctrader.client import OrderType
from core.rust_bridge import get_bybit_client, get_execution_pipeline, OrderRequest

log = logging.getLogger("ExecutionEngine")

class ExecutionEngine:
    """
    Final step in the trading pipeline.
    Applies Risk Management sizing and sends the execution request to cTrader or Bybit.
    """

    def __init__(self, exchange, risk_manager):
        self.exchange = exchange
        self.risk_manager = risk_manager
        
        # Phase 2: Rust Execution Core Integration
        self.pipeline = get_execution_pipeline(1024)
        
        bybit_api_key = os.getenv("BYBIT_API_KEY", "")
        bybit_api_secret = os.getenv("BYBIT_API_SECRET", "")
        bybit_testnet = os.getenv("BYBIT_TESTNET", "true").lower() == "true"
        
        self.bybit = get_bybit_client(bybit_api_key, bybit_api_secret, bybit_testnet)
        if self.bybit:
            log.info("🚀 Rust Bybit Execution Client Initialized")
        else:
            log.warning("Rust Bybit Client unavailable. Crypto execution disabled.")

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

        # If we have the Rust Pipeline, we can enqueue the order (for metrics/latency tracking)
        if self.pipeline:
            try:
                order = OrderRequest(asset, direction, volume, sl_price, tp_price, "")
                self.pipeline.submit(order)
            except Exception as e:
                log.debug(f"Pipeline submission error: {e}")

        # 3. Route to specific exchange (Multiplexer)
        # Identify Crypto pairs (e.g. BTCUSDT, ETHUSDT) by the "USDT" suffix
        is_crypto = asset.endswith("USDT") or asset.endswith("USDC")
        
        if is_crypto and self.bybit:
            log.info(f"⚡ Routing {asset} execution to Rust Bybit Core...")
            try:
                res_str = self.bybit.place_market_order(asset, direction, volume)
                log.info(f"Bybit API Response: {res_str}")
                return {"status": "ok", "provider": "bybit", "response": res_str}
            except Exception as e:
                log.error(f"❌ Bybit execution failed: {e}")
                return {"status": "error", "message": str(e)}

        # Default fallback: cTrader (Forex, Metals, Indices)
        log.info(f"🌍 Routing {asset} execution to cTrader API...")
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
            
        res["provider"] = "ctrader"
        return res
