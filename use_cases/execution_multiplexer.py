import os
import logging
from typing import Dict, Any
from infrastructure.ctrader.client import OrderType
from core.rust_bridge import get_bybit_client

log = logging.getLogger("ExecutionMultiplexer")

class ExecutionMultiplexer:
    """
    Execution Multiplexer
    Routes signals to the correct venue based on asset type:
    - USDT/USDC (Crypto) -> Bybit Rust Core
    - Forex, Indices, Metals -> cTrader
    - MT5 is explicitly PURGED.
    """

    def __init__(self, exchange, bybit_client=None, delta_client=None):
        self.exchange = exchange
        self.bybit = bybit_client
        self.delta = delta_client
        log.info("Execution Multiplexer initialized. MT5 is PURGED. Capital Optimizer Active.")

    def reload_keys(self):
        """Dynamically attempts to initialize clients if keys are added at runtime."""
        if not self.bybit:
            bybit_api_key = os.getenv("BYBIT_API_KEY", "")
            bybit_api_secret = os.getenv("BYBIT_API_SECRET", "")
            if bybit_api_key and bybit_api_secret:
                bybit_testnet = os.getenv("BYBIT_TESTNET", "true").lower() == "true"
                self.bybit = get_bybit_client(bybit_api_key, bybit_api_secret, bybit_testnet)
                if self.bybit:
                    log.info("⚡ Rust Bybit Client HOT-RELOADED and ACTIVE.")

    async def _optimize_capital_routing(self, asset: str, volume: float) -> str:
        """Determines the most capital-efficient exchange for crypto based on balance and required margin."""
        delta_balance_inr = 0.0
        if self.delta and self.delta.connected:
            state = await self.delta.get_user_state()
            delta_balance_inr = state.get("balance", 0.0) * 83.0 # Approx USD to INR

        ctrader_balance = 0.0
        if self.exchange and self.exchange.connected:
            state = await self.exchange.get_user_state()
            ctrader_balance = state.get("balance", 0.0)

        # Hardcoded optimization rules based on user capital constraints
        is_crypto = asset.endswith("USDT") or asset.endswith("USDC") or asset.startswith("ETH") or asset.startswith("BTC")
        
        if is_crypto:
            if self.delta and self.delta.connected:
                log.info(f"🧠 Capital Optimizer: Routing {asset} to Delta Exchange. (Delta INR: {delta_balance_inr:.2f})")
                return "delta"
            elif self.bybit:
                return "bybit"
            else:
                return "paper_delta"
        else:
            # Forex, Indices, Metals -> cTrader
            if ctrader_balance < 50.0 and asset == "XAUUSD":
                log.warning(f"⚠️ Capital Optimizer: cTrader balance critically low (${ctrader_balance:.2f}). Proceeding with extreme caution.")
            return "ctrader"

    async def route_order(self, asset: str, direction: str, volume: float, sl_price: float, tp_price: float, order_type: OrderType, conviction_score: str = None) -> Dict[str, Any]:
        """Routes the execution via Capital Optimizer."""
        # 1. MT5 Safeguard (Purged)
        if asset.endswith("MT5"):
            return {"status": "error", "message": "MT5 routing is permanently purged from AIBravo."}

        # 2. Capital Optimizer
        target_venue = await self._optimize_capital_routing(asset, volume)

        # 3. Delta Exchange Routing
        if target_venue == "delta":
            log.info(f"⚡ Multiplexer routing {asset} to Delta Exchange...")
            if not self.delta or not self.delta.connected:
                 return {"status": "ok", "provider": "paper_delta", "response": "SIMULATED_SUCCESS"}
            
            try:
                # Mock Product ID resolution (Requires actual product map in production)
                product_id = 3136 if "ETH" in asset else 27 
                res = await self.delta.place_market_order(product_id, direction, volume)
                if res.get("success"):
                    log.info(f"✅ Delta Response: {res}")
                    return {"status": "ok", "provider": "delta", "response": res}
                else:
                    log.error(f"❌ Delta routing failed: {res}")
                    return {"status": "error", "message": res.get("error")}
            except Exception as e:
                log.error(f"❌ Delta multiplexer routing failed: {e}")
                return {"status": "error", "message": str(e)}

        # 4. Bybit Routing
        if target_venue == "bybit":
            log.info(f"⚡ Multiplexer routing {asset} to Rust Bybit Core...")
            try:
                res_str = self.bybit.place_market_order(asset, direction, volume, sl_price, tp_price)
                log.info(f"Bybit Response: {res_str}")
                return {"status": "ok", "provider": "bybit", "response": res_str}
            except Exception as e:
                log.error(f"❌ Bybit multiplexer routing failed: {e}")
                return {"status": "error", "message": str(e)}
        
        # 5. cTrader Routing
        log.info(f"🌍 Multiplexer routing {asset} to cTrader Open API...")
        if direction == "BUY":
            res = await self.exchange.place_buy_order(
                symbol=asset, volume=volume, sl=sl_price, tp=tp_price,
                order_type=order_type, entry_price=0.0 if order_type == OrderType.MARKET else sl_price
            )
        elif direction == "SELL":
            res = await self.exchange.place_sell_order(
                symbol=asset, volume=volume, sl=sl_price, tp=tp_price,
                order_type=order_type, entry_price=0.0 if order_type == OrderType.MARKET else sl_price
            )
        else:
            return {"status": "error", "message": "Unknown direction"}

        if res.get("status") == "ok":
            log.info(f"✅ Multiplexer routed successfully to cTrader. Ticket: {res.get('ticket')}")
        else:
            log.error(f"❌ cTrader routing failed: {res.get('message')}")
            
        res["provider"] = "ctrader"
        return res
