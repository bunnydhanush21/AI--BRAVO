"""
AI Bravo — MetaTrader 5 Exchange Client
Connects to funded prop firm accounts using Native MT5 library.
On macOS/Linux, acts as a simulated direct feed without bridge execution.
"""

import os
import logging
import asyncio
from enum import Enum
import random
from datetime import datetime, timezone
from typing import Optional, Dict, List, Any
from trading.data_feed import DirectDataFeed

log = logging.getLogger("BravoMT5")

class OrderType(Enum):
    MARKET = "market"
    LIMIT = "limit"
    STOP = "stop"

try:
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
except ImportError:
    mt5 = None
    MT5_AVAILABLE = False


class BravoMT5:
    """AI Bravo MT5 client."""

    MAGIC = 234000

    def __init__(self):
        self.use_bridge = not MT5_AVAILABLE
        self.connected = False

        self.starting_balance:    Optional[float] = None
        self.daily_start_balance: Optional[float] = None
        self.daily_start_equity:  Optional[float] = None

        # Direct data feed fallback (yfinance)
        self._direct_feed: Optional[DirectDataFeed] = None
        if self.use_bridge:
            self._direct_feed = DirectDataFeed()
            log.info("📊 MT5 not available natively. Simulation mode / Direct Feed active.")

    # ──────────────────────────────────────────────────────────────────
    # CONNECTION
    # ──────────────────────────────────────────────────────────────────

    def connect(self, **kwargs) -> dict:
        """Initialize connection to MT5."""
        if self.use_bridge:
            sim_balance = float(os.getenv("MT5_SIM_BALANCE", "100000"))
            self.starting_balance    = sim_balance
            self.daily_start_balance = sim_balance
            self.daily_start_equity  = sim_balance

            self.connected = True
            return {
                "status":  "direct_feed_active",
                "message": "Direct data feed active. MT5 simulated.",
                "account_name": f"AI Bravo (${sim_balance:,.0f} sim)",
                "balance": sim_balance, "equity": sim_balance,
                "server": os.getenv("MT5_SERVER", "DirectFeed"), "currency": "USD",
            }

        # ── Native Windows ──
        login    = int(os.getenv("MT5_LOGIN", "0"))
        password = os.getenv("MT5_PASSWORD", "")
        server   = os.getenv("MT5_SERVER", "")
        path     = os.getenv("MT5_PATH") or None

        init_kwargs = {}
        if path:
            init_kwargs["path"] = path

        if not mt5.initialize(**init_kwargs):
            raise ConnectionError(f"MT5 init failed: {mt5.last_error()}")

        if not mt5.login(login, password=password, server=server):
            mt5.shutdown()
            raise ConnectionError(f"MT5 login failed: {mt5.last_error()}")

        self.connected = True
        info = mt5.account_info()._asdict()
        self.starting_balance    = info["balance"]
        self.daily_start_balance = info["balance"]
        self.daily_start_equity  = info["equity"]
        log.info(
            f"✅ MT5 connected — account={info['login']} | server={info['server']} | "
            f"balance={info['balance']:.2f} {info['currency']}"
        )
        return self.get_account_verification()

    # ──────────────────────────────────────────────────────────────────
    # ACCOUNT INFO
    # ──────────────────────────────────────────────────────────────────

    def _get_raw_account_info(self) -> dict:
        if self.use_bridge:
            return {
                "balance": self.starting_balance or 100000.0,
                "equity": self.starting_balance or 100000.0,
                "currency": "USD", "name": "Simulated", "server": "SimServer"
            }
        return mt5.account_info()._asdict()

    def get_account_verification(self) -> dict:
        info = self._get_raw_account_info()
        return {
            "account_name": info.get("name", "Unknown"),
            "balance":      round(float(info.get("balance", 0)), 2),
            "equity":       round(float(info.get("equity", 0)), 2),
            "server":       info.get("server", "Unknown"),
            "currency":     info.get("currency", "USD"),
        }

    # ──────────────────────────────────────────────────────────────────
    # USER STATE / POSITIONS
    # ──────────────────────────────────────────────────────────────────

    def get_user_state_sync(self) -> dict:
        if self.use_bridge:
            return {
                "balance": self.starting_balance or 100000.0,
                "total_value": self.starting_balance or 100000.0,
                "positions": [],
            }

        # Native
        info      = mt5.account_info()._asdict()
        positions = mt5.positions_get() or []
        pos_list  = []
        for p in positions:
            pd = p._asdict()
            pos_list.append({
                "coin":   pd["symbol"],
                "szi":    pd["volume"] if pd["type"] == mt5.ORDER_TYPE_BUY else -pd["volume"],
                "pnl":    pd["profit"],
                "type":   "LONG" if pd["type"] == mt5.ORDER_TYPE_BUY else "SHORT",
                "ticket": pd["ticket"],
            })
        return {
            "balance":     info["balance"],
            "total_value": info["equity"],
            "positions":   pos_list,
        }

    async def get_user_state(self) -> dict:
        return self.get_user_state_sync()

    # ──────────────────────────────────────────────────────────────────
    # MARKET DATA
    # ──────────────────────────────────────────────────────────────────

    async def get_current_price(self, symbol: str) -> float:
        if self.use_bridge:
            if self._direct_feed:
                tick = await self._direct_feed.get_tick(symbol)
                if tick:
                    return float(tick.get("mid", 0))
            return 0.0

        tick = mt5.symbol_info_tick(symbol)
        if not tick:
            return 0.0
        return (tick.bid + tick.ask) / 2

    async def get_candles(self, symbol: str, interval: str = "1h", count: int = 100) -> list:
        if self.use_bridge:
            if self._direct_feed:
                raw = await self._direct_feed.fetch_candles(symbol, interval, count)
                if raw:
                    return [
                        {
                            "t":      b.get("t"),
                            "open":   float(b.get("o", 0)),
                            "high":   float(b.get("h", 0)),
                            "low":    float(b.get("l", 0)),
                            "close":  float(b.get("c", 0)),
                            "volume": float(b.get("v", 0)),
                        }
                        for b in raw
                    ]
            return []

        # Native
        tf_map = {
            "1m": mt5.TIMEFRAME_M1,  "5m":  mt5.TIMEFRAME_M5,
            "15m": mt5.TIMEFRAME_M15, "30m": mt5.TIMEFRAME_M30,
            "1h": mt5.TIMEFRAME_H1,  "4h":  mt5.TIMEFRAME_H4,
            "1d": mt5.TIMEFRAME_D1,
        }
        tf   = tf_map.get(interval, mt5.TIMEFRAME_H1)
        bars = mt5.copy_rates_from_pos(symbol, tf, 0, count)
        if bars is None or len(bars) == 0:
            return []
        return [
            {
                "t":      int(b["time"]),
                "open":   float(b["open"]),
                "high":   float(b["high"]),
                "low":    float(b["low"]),
                "close":  float(b["close"]),
                "volume": float(b["real_volume"] if b["real_volume"] else b["tick_volume"]),
            }
            for b in bars
        ]

    # ──────────────────────────────────────────────────────────────────
    # POSITION SIZING
    # ──────────────────────────────────────────────────────────────────

    def calculate_lot_size(self, symbol: str, sl_pips: float, risk_pct: float = 0.01) -> float:
        if sl_pips <= 0:
            return 0.01

        info = self._get_raw_account_info()
        balance = float(info.get("balance", 0)) or 10_000.0
        risk_usd = balance * risk_pct

        if self.use_bridge:
            pip_value_per_lot = 10.0
        else:
            sym_info = mt5.symbol_info(symbol)
            if sym_info:
                pip_value_per_lot = (
                    sym_info.trade_tick_value / sym_info.trade_tick_size * 0.0001
                ) if sym_info.trade_tick_size else 10.0
            else:
                pip_value_per_lot = 10.0

        if pip_value_per_lot <= 0:
            pip_value_per_lot = 10.0

        raw_lot = risk_usd / (sl_pips * pip_value_per_lot)
        lot = max(0.01, min(round(raw_lot, 2), 10.0))
        return lot

    # ──────────────────────────────────────────────────────────────────
    # ORDER EXECUTION
    # ──────────────────────────────────────────────────────────────────

    async def place_buy_order(self, symbol: str, volume: float, sl: float = 0, tp: float = 0, order_type: OrderType = OrderType.MARKET, entry_price: float = 0) -> dict:
        tick = await self.get_current_price(symbol) if self.use_bridge else mt5.symbol_info_tick(symbol)
        
        if self.use_bridge:
            # Slippage and Commission Simulation
            slippage_pips = random.uniform(0.1, 0.5)
            # Simulated ask price
            ask = tick + 0.00010  # approximate spread
            execution_price = entry_price if order_type == OrderType.LIMIT else (ask + (slippage_pips * 0.0001))
            commission = max(0.5, 0.0001 * 0.3) * volume # rough simulated commission
            log.info(f"Simulated BUY {order_type.value.upper()} {symbol} vol={volume:.2f} price={execution_price:.5f} sl={sl:.5f} tp={tp:.5f} | Slip={slippage_pips:.1f} Comm={commission:.2f}")
            return {"status": "ok", "ticket": random.randint(10000, 99999), "execution_price": execution_price, "commission": commission}

        if not tick:
            return {"status": "error", "message": f"No tick for {symbol}"}

        mt5_order_type = mt5.ORDER_TYPE_BUY
        price = tick.ask
        if order_type == OrderType.LIMIT:
            mt5_order_type = mt5.ORDER_TYPE_BUY_LIMIT
            price = entry_price

        request = {
            "action":      mt5.TRADE_ACTION_PENDING if order_type == OrderType.LIMIT else mt5.TRADE_ACTION_DEAL,
            "symbol":      symbol,
            "volume":      volume,
            "type":        mt5_order_type,
            "price":       price,
            "sl":          sl,
            "tp":          tp,
            "magic":       self.MAGIC,
            "comment":     "AI Bravo BUY",
            "type_time":   mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        result = mt5.order_send(request)
        if result and result.retcode == mt5.TRADE_RETCODE_DONE:
            return {"status": "ok", "ticket": result.order}
        err = result.comment if result else mt5.last_error()
        log.error("BUY order failed: %s", err)
        return {"status": "error", "message": str(err)}

    async def place_sell_order(self, symbol: str, volume: float, sl: float = 0, tp: float = 0, order_type: OrderType = OrderType.MARKET, entry_price: float = 0) -> dict:
        tick = await self.get_current_price(symbol) if self.use_bridge else mt5.symbol_info_tick(symbol)
        
        if self.use_bridge:
            # Slippage and Commission Simulation
            slippage_pips = random.uniform(0.1, 0.5)
            bid = tick - 0.00010
            execution_price = entry_price if order_type == OrderType.LIMIT else (bid - (slippage_pips * 0.0001))
            commission = max(0.5, 0.0001 * 0.3) * volume
            log.info(f"Simulated SELL {order_type.value.upper()} {symbol} vol={volume:.2f} price={execution_price:.5f} sl={sl:.5f} tp={tp:.5f} | Slip={slippage_pips:.1f} Comm={commission:.2f}")
            return {"status": "ok", "ticket": random.randint(10000, 99999), "execution_price": execution_price, "commission": commission}

        if not tick:
            return {"status": "error", "message": f"No tick for {symbol}"}

        mt5_order_type = mt5.ORDER_TYPE_SELL
        price = tick.bid
        if order_type == OrderType.LIMIT:
            mt5_order_type = mt5.ORDER_TYPE_SELL_LIMIT
            price = entry_price

        request = {
            "action":      mt5.TRADE_ACTION_PENDING if order_type == OrderType.LIMIT else mt5.TRADE_ACTION_DEAL,
            "symbol":      symbol,
            "volume":      volume,
            "type":        mt5_order_type,
            "price":       price,
            "sl":          sl,
            "tp":          tp,
            "magic":       self.MAGIC,
            "comment":     "AI Bravo SELL",
            "type_time":   mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        result = mt5.order_send(request)
        if result and result.retcode == mt5.TRADE_RETCODE_DONE:
            return {"status": "ok", "ticket": result.order}
        err = result.comment if result else mt5.last_error()
        log.error("SELL order failed: %s", err)
        return {"status": "error", "message": str(err)}

    async def modify_position(self, ticket: int, sl: float = 0, tp: float = 0) -> dict:
        if self.use_bridge: return {"status": "ok"}
        positions = mt5.positions_get(ticket=ticket)
        if not positions: return {"status": "error", "message": "Position not found"}
        pos = positions[0]
        request = {
            "action": mt5.TRADE_ACTION_SLTP, "position": ticket, "symbol": pos.symbol,
            "sl": sl if sl > 0 else pos.sl, "tp": tp if tp > 0 else pos.tp, "magic": self.MAGIC,
        }
        res = mt5.order_send(request)
        if res and res.retcode == mt5.TRADE_RETCODE_DONE: return {"status": "ok"}
        return {"status": "error", "message": res.comment if res else str(mt5.last_error())}

    async def close_partial(self, ticket: int, volume: float) -> dict:
        if self.use_bridge: return {"status": "ok"}
        positions = mt5.positions_get(ticket=ticket)
        if not positions: return {"status": "error", "message": "Position not found"}
        pos = positions[0]
        tick = mt5.symbol_info_tick(pos.symbol)
        if not tick: return {"status": "error"}

        close_type = mt5.ORDER_TYPE_SELL if pos.type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY
        price = tick.bid if close_type == mt5.ORDER_TYPE_SELL else tick.ask

        request = {
            "action": mt5.TRADE_ACTION_DEAL, "position": ticket, "symbol": pos.symbol,
            "volume": volume, "type": close_type, "price": price, "deviation": 10,
            "magic": self.MAGIC, "type_time": mt5.ORDER_TIME_GTC, "type_filling": mt5.ORDER_FILLING_IOC,
        }
        res = mt5.order_send(request)
        if res and res.retcode == mt5.TRADE_RETCODE_DONE: return {"status": "ok"}
        return {"status": "error", "message": res.comment if res else str(mt5.last_error())}

    # ──────────────────────────────────────────────────────────────────
    # CLOSE ALL POSITIONS
    # ──────────────────────────────────────────────────────────────────

    def close_all_positions_sync(self) -> list:
        if self.use_bridge: return [{"status": "ok"}]
        positions = mt5.positions_get() or []
        results   = []
        for p in positions:
            pd = p._asdict()
            sym, vol, ptype = pd["symbol"], pd["volume"], pd["type"]
            tick = mt5.symbol_info_tick(sym)
            if not tick:
                results.append({"symbol": sym, "status": "error", "message": "no tick"})
                continue
            close_type = mt5.ORDER_TYPE_SELL if ptype == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY
            price      = tick.bid if close_type == mt5.ORDER_TYPE_SELL else tick.ask
            req = {
                "action": mt5.TRADE_ACTION_DEAL, "position": pd["ticket"], "symbol": sym,
                "volume": vol, "type": close_type, "price": price, "deviation": 10,
                "magic": self.MAGIC, "comment": "AI Bravo CLOSE",
                "type_time": mt5.ORDER_TIME_GTC, "type_filling": mt5.ORDER_FILLING_IOC,
            }
            res = mt5.order_send(req)
            ok  = res and res.retcode == mt5.TRADE_RETCODE_DONE
            results.append({"symbol": sym, "ticket": pd["ticket"], "status": "ok" if ok else "error", "retcode": res.retcode if res else -1})
        return results

    async def close_all_positions(self) -> list:
        return self.close_all_positions_sync()

    async def cancel_all_pending_orders(self) -> list:
        if self.use_bridge: return [{"status": "ok"}]
        orders  = mt5.orders_get() or []
        results = []
        for o in orders:
            od  = o._asdict()
            req = {"action": mt5.TRADE_ACTION_REMOVE, "order":  od["ticket"]}
            res = mt5.order_send(req)
            ok  = res and res.retcode == mt5.TRADE_RETCODE_DONE
            results.append({"ticket": od["ticket"], "status": "ok" if ok else "error"})
        return results

    # ──────────────────────────────────────────────────────────────────
    # PNL / DRAWDOWN HELPERS
    # ──────────────────────────────────────────────────────────────────

    def get_daily_pnl(self) -> dict:
        info   = self._get_raw_account_info()
        balance = float(info.get("balance", 0))
        equity  = float(info.get("equity",  0))
        pnl     = equity - self.daily_start_equity if self.daily_start_equity else 0.0
        dstart  = self.daily_start_balance or balance or 1.0
        return {
            "daily_pnl":           round(pnl, 2),
            "daily_pnl_pct":       round(pnl / dstart * 100, 4),
            "current_balance":     round(balance, 2),
            "current_equity":      round(equity, 2),
            "daily_start_balance": round(self.daily_start_balance or 0, 2),
        }

    def get_total_drawdown(self) -> dict:
        info   = self._get_raw_account_info()
        equity = float(info.get("equity", 0))
        start  = self.starting_balance or equity or 1.0
        dd     = max(start - equity, 0.0)
        return {
            "drawdown_pct": round(dd / start * 100, 4),
            "buffer_usd":   round(equity - start * 0.90, 2),
        }

    def get_open_position_count(self) -> int:
        if self.use_bridge: return 0
        positions = mt5.positions_get()
        return len(positions) if positions else 0

    def disconnect(self):
        if not self.use_bridge and mt5:
            mt5.shutdown()
            log.info("MT5 disconnected.")

    def extract_oids(self, res: dict) -> list:
        return [res.get("ticket", res.get("order", "0"))]
