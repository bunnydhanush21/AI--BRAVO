"""
AI Bravo — MetaTrader 5 Exchange Client (Cross-Platform)
Connects to funded prop firm accounts.

Supports:
1. NATIVE Mode (Windows) — Uses official MetaTrader5 library.
2. BRIDGE Mode (macOS/Linux) — Talks to AI_Bravo_Mac_Bridge.mq5 via REST.
"""

import os
import logging
import asyncio
import json
from datetime import datetime, timezone
from typing import Optional, Dict, List, Any
from trading.data_feed import DirectDataFeed

log = logging.getLogger("BravoMT5")

try:
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
except ImportError:
    mt5 = None
    MT5_AVAILABLE = False


class BravoMT5:
    """AI Bravo MT5 client — supports both Native Windows and macOS Bridge."""

    MAGIC = 234000

    def __init__(self):
        self.use_bridge = not MT5_AVAILABLE
        self.connected = False

        # Bridge state — populated by EA heartbeat
        self.bridge_data: Dict[str, Any] = {
            "account":           {"balance": 0, "equity": 0, "currency": "USD", "name": "", "server": ""},
            "positions":         [],
            "orders_to_execute": [],
            # Synthetic candle history per symbol: {symbol: [{"t","o","h","l","c","v"}, ...]}
            "candles":           {},
            "last_tick":         {},  # {symbol: {"bid": x, "ask": x}}
        }

        self.starting_balance:    Optional[float] = None
        self.daily_start_balance: Optional[float] = None
        self.daily_start_equity:  Optional[float] = None

        # Direct data feed fallback (yfinance) — used when EA isn't connected
        self._direct_feed: Optional[DirectDataFeed] = None
        self._ea_connected: bool = False
        if self.use_bridge:
            self._direct_feed = DirectDataFeed()
            log.info("📊 Direct data feed (yfinance) enabled as fallback")

    # ──────────────────────────────────────────────────────────────────
    # CONNECTION
    # ──────────────────────────────────────────────────────────────────

    def connect(self, **kwargs) -> dict:
        """Initialize connection to MT5."""
        if self.use_bridge:
            log.info("🚀 AI Bravo in MAC_BRIDGE mode — direct feed active (yfinance)")
            log.info("📊 Live market data will stream without MT5 EA")
            log.info("💡 Attach AI_Bravo_Mac_Bridge.mq5 in MT5 for order execution")

            # Set simulated account from .env config for paper trading
            sim_balance = float(os.getenv("MT5_SIM_BALANCE", "100000"))
            self.bridge_data["account"] = {
                "balance": sim_balance, "equity": sim_balance,
                "currency": "USD", "name": "AI Bravo Direct Feed",
                "server": os.getenv("MT5_SERVER", "DirectFeed"),
            }
            self.starting_balance    = sim_balance
            self.daily_start_balance = sim_balance
            self.daily_start_equity  = sim_balance

            self.connected = True
            return {
                "status":  "direct_feed_active",
                "message": "Direct data feed active. Live prices streaming via yfinance.",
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
    # BRIDGE SERVER  (macOS / Linux)
    # ──────────────────────────────────────────────────────────────────

    async def start_bridge_server(self):
        """Starts a persistent TCP socket server for ultra-low latency EA connection."""
        if not self.use_bridge:
            return

        async def handle_client(reader, writer):
            peer = writer.get_extra_info('peername')
            log.info(f"✅ EA Connected to Low-Latency TCP Bridge: {peer}")
            self._ea_connected = True
            
            buffer = ""
            try:
                while True:
                    data = await reader.read(65536)
                    if not data:
                        break
                    
                    # Decode and split by newline (framing)
                    buffer += data.decode('utf-8', errors='ignore')
                    while "\n" in buffer:
                        line, buffer = buffer.split("\n", 1)
                        line = line.strip()
                        if not line: continue
                        
                        try:
                            payload = json.loads(line)
                            self._process_bridge_payload(payload)
                        except json.JSONDecodeError as e:
                            log.warning(f"Bridge Socket: bad JSON from EA — {e}")
                            continue

                        # Instantly push pending orders back to EA
                        pending = list(self.bridge_data["orders_to_execute"])
                        self.bridge_data["orders_to_execute"] = []
                        
                        response = json.dumps({"status": "ok", "orders": pending}) + "\n"
                        writer.write(response.encode('utf-8'))
                        await writer.drain()
            
            except asyncio.CancelledError:
                pass
            except Exception as e:
                log.error(f"Bridge socket error: {e}")
            finally:
                log.warning(f"⚠️ EA Disconnected from Bridge Socket: {peer}")
                self._ea_connected = False
                writer.close()
                await writer.wait_closed()

        host = "0.0.0.0"
        port = 8081  # Changed to 8081 to avoid conflict with old HTTP
        server = await asyncio.start_server(handle_client, host, port)
        log.info(f"⚡ Persistent TCP Bridge Server live at {host}:{port}")
        
        async with server:
            await server.serve_forever()

    def _process_bridge_payload(self, data: dict):
        """Parse streaming data from the TCP socket without blocking."""
        if "account" in data:
            self.bridge_data["account"].update(data["account"])
            
        if "positions" in data:
            self.bridge_data["positions"] = data["positions"]

        for tick in data.get("ticks", []):
            sym = tick.get("symbol")
            if sym:
                self.bridge_data["last_tick"][sym] = tick

        for sym, bars in data.get("candles", {}).items():
            existing = self.bridge_data["candles"].setdefault(sym, [])
            for bar in bars:
                if not existing or bar.get("t") != existing[-1].get("t"):
                    existing.append(bar)
            self.bridge_data["candles"][sym] = existing[-500:]

        bal = self.bridge_data["account"].get("balance", 0)
        if self.starting_balance is None and bal > 0:
            self.starting_balance    = bal
            self.daily_start_balance = bal
            self.daily_start_equity  = self.bridge_data["account"].get("equity", 0)
            log.info(f"Bridge: starting balance locked at ${self.starting_balance:,.2f}")

    # ──────────────────────────────────────────────────────────────────
    # ACCOUNT INFO
    # ──────────────────────────────────────────────────────────────────

    def _get_raw_account_info(self) -> dict:
        if self.use_bridge:
            return self.bridge_data["account"]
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
            acc = self.bridge_data["account"]
            pos_list = []
            for p in self.bridge_data["positions"]:
                vol   = float(p.get("volume", 0))
                ptype = int(p.get("type", 0))   # 0=BUY, 1=SELL
                pos_list.append({
                    "coin":    p.get("symbol", ""),
                    "szi":     vol if ptype == 0 else -vol,
                    "pnl":     float(p.get("profit", 0)),
                    "type":    "LONG" if ptype == 0 else "SHORT",
                    "ticket":  p.get("ticket"),
                })
            return {
                "balance":     float(acc.get("balance", 0)),
                "total_value": float(acc.get("equity", 0)),
                "positions":   pos_list,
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
            # Try bridge tick data first (EA connected)
            if self._ea_connected:
                tick = self.bridge_data["last_tick"].get(symbol)
                if tick:
                    bid = float(tick.get("bid", 0))
                    ask = float(tick.get("ask", 0))
                    if bid and ask:
                        return (bid + ask) / 2
                candles = self.bridge_data["candles"].get(symbol, [])
                if candles:
                    return float(candles[-1].get("c", 0))

            # Fallback: direct feed (yfinance)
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
            # Try bridge candles first (EA connected)
            if self._ea_connected:
                stored = self.bridge_data["candles"].get(symbol, [])
                if stored:
                    bars = stored[-count:]
                    return [
                        {
                            "t":      b.get("t"),
                            "open":   float(b.get("o", b.get("open", 0))),
                            "high":   float(b.get("h", b.get("high", 0))),
                            "low":    float(b.get("l", b.get("low", 0))),
                            "close":  float(b.get("c", b.get("close", 0))),
                            "volume": float(b.get("v", b.get("volume", 0))),
                        }
                        for b in bars
                    ]

            # Fallback: direct feed (yfinance)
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

        # Native — map interval string to MT5 timeframe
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
        """
        Risk-based lot sizing:
          lot = (account_balance × risk_pct) / (sl_pips × pip_value_per_lot)

        pip_value_per_lot: ~$10 for 5-digit brokers on USD-quoted pairs.
        For indices / metals we fall back to a conservative 0.01.
        """
        if sl_pips <= 0:
            return 0.01

        info = self._get_raw_account_info()
        balance = float(info.get("balance", 0)) or 10_000.0

        risk_usd = balance * risk_pct

        # Estimate pip value per lot (simplified, broker-agnostic)
        if self.use_bridge:
            pip_value_per_lot = 10.0   # reasonable default for FOREX 0.0001 pip
        else:
            sym_info = mt5.symbol_info(symbol)
            if sym_info:
                # tick_value already in account currency
                pip_value_per_lot = (
                    sym_info.trade_tick_value / sym_info.trade_tick_size * 0.0001
                ) if sym_info.trade_tick_size else 10.0
            else:
                pip_value_per_lot = 10.0

        if pip_value_per_lot <= 0:
            pip_value_per_lot = 10.0

        raw_lot = risk_usd / (sl_pips * pip_value_per_lot)
        # Round to nearest 0.01 and clamp to [0.01, 10.0]
        lot = max(0.01, min(round(raw_lot, 2), 10.0))
        return lot

    # ──────────────────────────────────────────────────────────────────
    # ORDER EXECUTION
    # ──────────────────────────────────────────────────────────────────

    async def place_buy_order(self, symbol: str, volume: float,
                              sl: float = 0, tp: float = 0) -> dict:
        if self.use_bridge:
            order = {"action": "BUY", "symbol": symbol, "volume": volume,
                     "sl": sl, "tp": tp}
            self.bridge_data["orders_to_execute"].append(order)
            log.info("Bridge queued BUY %s vol=%.2f sl=%.5f tp=%.5f", symbol, volume, sl, tp)
            return {"status": "ok", "message": "Queued for bridge"}

        tick = mt5.symbol_info_tick(symbol)
        if not tick:
            return {"status": "error", "message": f"No tick for {symbol}"}

        request = {
            "action":      mt5.TRADE_ACTION_DEAL,
            "symbol":      symbol,
            "volume":      volume,
            "type":        mt5.ORDER_TYPE_BUY,
            "price":       tick.ask,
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

    async def place_sell_order(self, symbol: str, volume: float,
                               sl: float = 0, tp: float = 0) -> dict:
        if self.use_bridge:
            order = {"action": "SELL", "symbol": symbol, "volume": volume,
                     "sl": sl, "tp": tp}
            self.bridge_data["orders_to_execute"].append(order)
            log.info("Bridge queued SELL %s vol=%.2f sl=%.5f tp=%.5f", symbol, volume, sl, tp)
            return {"status": "ok", "message": "Queued for bridge"}

        tick = mt5.symbol_info_tick(symbol)
        if not tick:
            return {"status": "error", "message": f"No tick for {symbol}"}

        request = {
            "action":      mt5.TRADE_ACTION_DEAL,
            "symbol":      symbol,
            "volume":      volume,
            "type":        mt5.ORDER_TYPE_SELL,
            "price":       tick.bid,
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
        if self.use_bridge:
            order = {"action": "MODIFY", "ticket": ticket, "sl": sl, "tp": tp}
            self.bridge_data["orders_to_execute"].append(order)
            return {"status": "queued"}

        # Native
        positions = mt5.positions_get(ticket=ticket)
        if not positions:
            return {"status": "error", "message": "Position not found"}
        
        pos = positions[0]
        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "position": ticket,
            "symbol": pos.symbol,
            "sl": sl if sl > 0 else pos.sl,
            "tp": tp if tp > 0 else pos.tp,
            "magic": self.MAGIC,
        }
        res = mt5.order_send(request)
        if res and res.retcode == mt5.TRADE_RETCODE_DONE:
            return {"status": "ok"}
        return {"status": "error", "message": res.comment if res else str(mt5.last_error())}

    async def close_partial(self, ticket: int, volume: float) -> dict:
        if self.use_bridge:
            order = {"action": "CLOSE_PARTIAL", "ticket": ticket, "volume": volume}
            self.bridge_data["orders_to_execute"].append(order)
            return {"status": "queued"}

        # Native
        positions = mt5.positions_get(ticket=ticket)
        if not positions:
            return {"status": "error", "message": "Position not found"}
            
        pos = positions[0]
        tick = mt5.symbol_info_tick(pos.symbol)
        if not tick:
            return {"status": "error"}

        close_type = mt5.ORDER_TYPE_SELL if pos.type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY
        price = tick.bid if close_type == mt5.ORDER_TYPE_SELL else tick.ask

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "position": ticket,
            "symbol": pos.symbol,
            "volume": volume,
            "type": close_type,
            "price": price,
            "deviation": 10,
            "magic": self.MAGIC,
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        res = mt5.order_send(request)
        if res and res.retcode == mt5.TRADE_RETCODE_DONE:
            return {"status": "ok"}
        return {"status": "error", "message": res.comment if res else str(mt5.last_error())}

    # ──────────────────────────────────────────────────────────────────
    # CLOSE ALL POSITIONS
    # ──────────────────────────────────────────────────────────────────

    def close_all_positions_sync(self) -> list:
        """Close every open position (sync version for dashboard)."""
        if self.use_bridge:
            self.bridge_data["orders_to_execute"].append({"action": "CLOSE_ALL"})
            log.warning("Bridge: CLOSE_ALL queued.")
            return [{"status": "queued"}]

        # Native — iterate positions and send closing orders
        positions = mt5.positions_get() or []
        results   = []
        for p in positions:
            pd    = p._asdict()
            sym   = pd["symbol"]
            vol   = pd["volume"]
            ptype = pd["type"]

            tick = mt5.symbol_info_tick(sym)
            if not tick:
                results.append({"symbol": sym, "status": "error", "message": "no tick"})
                continue

            close_type = mt5.ORDER_TYPE_SELL if ptype == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY
            price      = tick.bid if close_type == mt5.ORDER_TYPE_SELL else tick.ask

            req = {
                "action":       mt5.TRADE_ACTION_DEAL,
                "position":     pd["ticket"],
                "symbol":       sym,
                "volume":       vol,
                "type":         close_type,
                "price":        price,
                "deviation":    10,
                "magic":        self.MAGIC,
                "comment":      "AI Bravo CLOSE",
                "type_time":    mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            res = mt5.order_send(req)
            ok  = res and res.retcode == mt5.TRADE_RETCODE_DONE
            results.append({
                "symbol": sym,
                "ticket": pd["ticket"],
                "status": "ok" if ok else "error",
                "retcode": res.retcode if res else -1,
            })
            log.info("Close %s ticket=%s: %s", sym, pd["ticket"], "ok" if ok else res.comment)

        return results

    async def close_all_positions(self) -> list:
        """Close every open position. Returns list of close results."""
        return self.close_all_positions_sync()

    async def cancel_all_pending_orders(self) -> list:
        """Cancel all pending (non-market) orders."""
        if self.use_bridge:
            self.bridge_data["orders_to_execute"].append({"action": "CANCEL_ALL"})
            return [{"status": "queued"}]

        orders  = mt5.orders_get() or []
        results = []
        for o in orders:
            od  = o._asdict()
            req = {
                "action": mt5.TRADE_ACTION_REMOVE,
                "order":  od["ticket"],
            }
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
        """Returns number of open positions (bridge-aware)."""
        if self.use_bridge:
            return len(self.bridge_data["positions"])
        positions = mt5.positions_get()
        return len(positions) if positions else 0

    # ──────────────────────────────────────────────────────────────────
    # MISC
    # ──────────────────────────────────────────────────────────────────

    def disconnect(self):
        if not self.use_bridge and mt5:
            mt5.shutdown()
            log.info("MT5 disconnected.")

    def extract_oids(self, res: dict) -> list:
        return [res.get("ticket", res.get("order", "0"))]
