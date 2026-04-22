"""
AI Bravo — Exchange API
Async exchange client with retry logic, order execution, and state queries.
"""

import asyncio
import logging
import aiohttp
from typing import TYPE_CHECKING
from config_loader import CONFIG
from hyperliquid.exchange import Exchange
from hyperliquid.info import Info
from hyperliquid.utils import constants
from eth_account import Account as _Account
from eth_account.signers.local import LocalAccount
from websocket._exceptions import WebSocketConnectionClosedException
import socket

if TYPE_CHECKING:
    class Account:
        @staticmethod
        def from_key(_private_key: str) -> LocalAccount: ...
        @staticmethod
        def from_mnemonic(_mnemonic: str) -> LocalAccount: ...
        @staticmethod
        def enable_unaudited_hdwallet_features() -> None: ...
else:
    Account = _Account


class BravoExchange:
    """AI Bravo exchange client — handles all order execution and market data."""

    def __init__(self):
        self._meta_cache = None
        self._hip3_meta_cache = {}

        if CONFIG.get("private_key"):
            self.wallet = Account.from_key(CONFIG["private_key"])
        elif CONFIG.get("mnemonic"):
            Account.enable_unaudited_hdwallet_features()
            self.wallet = Account.from_mnemonic(CONFIG["mnemonic"])
        else:
            raise ValueError("BRAVO_PRIVATE_KEY or BRAVO_MNEMONIC must be set in .env")

        network = (CONFIG.get("network") or "mainnet").lower()
        if network == "testnet":
            self.base_url = getattr(constants, "TESTNET_API_URL", constants.MAINNET_API_URL)
        else:
            self.base_url = constants.MAINNET_API_URL

        self.account_address = CONFIG.get("vault_address")
        self.query_address = self.account_address or self.wallet.address
        self._build_clients()

    def _build_clients(self):
        self.info = Info(self.base_url)
        self.exchange = Exchange(self.wallet, self.base_url, account_address=self.account_address)

    def _reset_clients(self):
        try:
            self._build_clients()
            logging.warning("AI Bravo exchange clients re-instantiated after connection issue")
        except Exception as e:
            logging.error("Failed to reset exchange clients: %s", e)

    async def _retry(self, fn, *args, max_attempts: int = 3, backoff_base: float = 0.5, reset_on_fail: bool = True, to_thread: bool = True, **kwargs):
        last_err = None
        for attempt in range(max_attempts):
            try:
                if to_thread:
                    return await asyncio.to_thread(fn, *args, **kwargs)
                return await fn(*args, **kwargs)
            except Exception as e:
                last_err = e
                logging.warning("Exchange call failed (attempt %s/%s): %s", attempt + 1, max_attempts, e)
                if reset_on_fail:
                    self._reset_clients()
                await asyncio.sleep(backoff_base * (2 ** attempt))
                continue
        raise last_err if last_err else RuntimeError("AI Bravo exchange retry: unknown error")

    def round_size(self, asset, amount):
        return round(amount, 4)

    # ── Order Execution ──

    async def place_buy_order(self, asset, amount, slippage=0.01):
        amount = self.round_size(asset, amount)
        return await self._retry(lambda: self.exchange.market_open(asset, True, amount, None, slippage))

    async def place_sell_order(self, asset, amount, slippage=0.01):
        amount = self.round_size(asset, amount)
        return await self._retry(lambda: self.exchange.market_open(asset, False, amount, None, slippage))

    async def place_limit_buy(self, asset, amount, limit_price, tif="Gtc"):
        amount = self.round_size(asset, amount)
        order_type = {"limit": {"tif": tif}}
        return await self._retry(lambda: self.exchange.order(asset, True, amount, limit_price, order_type))

    async def place_limit_sell(self, asset, amount, limit_price, tif="Gtc"):
        amount = self.round_size(asset, amount)
        order_type = {"limit": {"tif": tif}}
        return await self._retry(lambda: self.exchange.order(asset, False, amount, limit_price, order_type))

    async def place_take_profit(self, asset, is_buy, amount, tp_price):
        amount = self.round_size(asset, amount)
        order_type = {"trigger": {"triggerPx": tp_price, "isMarket": True, "tpsl": "tp"}}
        return await self._retry(lambda: self.exchange.order(asset, not is_buy, amount, tp_price, order_type, True))

    async def place_stop_loss(self, asset, is_buy, amount, sl_price):
        amount = self.round_size(asset, amount)
        order_type = {"trigger": {"triggerPx": sl_price, "isMarket": True, "tpsl": "sl"}}
        return await self._retry(lambda: self.exchange.order(asset, not is_buy, amount, sl_price, order_type, True))

    async def cancel_order(self, asset, oid):
        return await self._retry(lambda: self.exchange.cancel(asset, oid))

    async def cancel_all_orders(self, asset):
        try:
            open_orders = await self._retry(lambda: self.info.frontend_open_orders(self.query_address))
            for order in open_orders:
                if order.get("coin") == asset:
                    oid = order.get("oid")
                    if oid:
                        await self.cancel_order(asset, oid)
            return {"status": "ok"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    # ── Account State ──

    async def get_user_state(self):
        state = await self._retry(lambda: self.info.user_state(self.query_address))
        positions = state.get("assetPositions", [])
        total_value = float(state.get("accountValue", 0.0))
        balance = float(state.get("withdrawable", 0.0))

        enriched_positions = []
        for pos_wrap in positions:
            pos = pos_wrap["position"]
            entry_px = float(pos.get("entryPx", 0) or 0)
            size = float(pos.get("szi", 0) or 0)
            side = "long" if size > 0 else "short"
            current_px = await self.get_current_price(pos["coin"]) if entry_px and size else 0.0
            pnl = (current_px - entry_px) * abs(size) if side == "long" else (entry_px - current_px) * abs(size)
            pos["pnl"] = pnl
            enriched_positions.append(pos)

        return {"balance": balance, "total_value": total_value, "positions": enriched_positions}

    async def get_current_price(self, asset):
        mids = await self._retry(self.info.all_mids)
        return float(mids.get(asset, 0.0))

    async def get_candles(self, asset, interval="5m", count=100):
        import time as _time
        interval_ms_map = {"1m": 60_000, "5m": 300_000, "15m": 900_000, "1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}
        interval_ms = interval_ms_map.get(interval, 300_000)
        end_time = int(_time.time() * 1000)
        start_time = end_time - (count * interval_ms)

        raw = await self._retry(lambda: self.info.candles_snapshot(asset, interval, start_time, end_time))
        candles = []
        for c in raw:
            candles.append({
                "t": c.get("t"), "open": float(c.get("o", 0)), "high": float(c.get("h", 0)),
                "low": float(c.get("l", 0)), "close": float(c.get("c", 0)), "volume": float(c.get("v", 0))
            })
        return candles

    def extract_oids(self, order_result):
        oids = []
        try:
            statuses = order_result["response"]["data"]["statuses"]
            for st in statuses:
                if "resting" in st and "oid" in st["resting"]:
                    oids.append(st["resting"]["oid"])
                if "filled" in st and "oid" in st["filled"]:
                    oids.append(st["filled"]["oid"])
        except (KeyError, TypeError, ValueError):
            pass
        return oids
