"""
trading/data_feed.py — Direct Market Data Feed (No MT5 EA Required)

Fetches live OHLCV and tick data via yfinance for:
  - Forex: EURUSD, GBPUSD, etc.
  - Commodities: XAUUSD (Gold)
  - Indices: US30 (Dow Jones)

Used as a fallback when the MT5 bridge EA is not connected.
"""

import logging
import time
import asyncio
from datetime import datetime, timezone
from typing import Dict, List, Optional

log = logging.getLogger("BravoFeed")

# ── Yahoo Finance symbol mapping ──
# MT5 symbol → Yahoo Finance ticker
YF_SYMBOL_MAP = {
    # Forex
    "EURUSD": "EURUSD=X",
    "GBPUSD": "GBPUSD=X",
    "USDJPY": "USDJPY=X",
    "AUDUSD": "AUDUSD=X",
    "USDCAD": "USDCAD=X",
    "USDCHF": "USDCHF=X",
    "NZDUSD": "NZDUSD=X",
    "EURGBP": "EURGBP=X",
    "EURJPY": "EURJPY=X",
    "GBPJPY": "GBPJPY=X",
    # Commodities
    "XAUUSD": "GC=F",       # Gold futures
    "XAGUSD": "SI=F",       # Silver futures
    "XTIUSD": "CL=F",       # WTI Crude Oil
    # Indices
    "US30":   "YM=F",       # Dow Jones Mini futures
    "US100":  "NQ=F",       # Nasdaq futures
    "US500":  "ES=F",       # S&P 500 futures
    "GER40":  "^GDAXI",     # DAX
    "UK100":  "^FTSE",      # FTSE 100
    "JP225":  "^N225",      # Nikkei
}

# yfinance interval mapping
YF_INTERVAL_MAP = {
    "1m":  "1m",
    "2m":  "2m",
    "5m":  "5m",
    "15m": "15m",
    "30m": "30m",
    "1h":  "60m",
    "4h":  "60m",   # yfinance max intraday is 60m; we'll resample
    "1d":  "1d",
}

# yfinance period for intraday data
YF_PERIOD_MAP = {
    "1m":  "1d",     # 1m data: max 7 days
    "2m":  "5d",
    "5m":  "5d",     # 5m data: max 60 days
    "15m": "5d",
    "30m": "1mo",
    "1h":  "1mo",
    "4h":  "1mo",
    "1d":  "6mo",
}


class DirectDataFeed:
    """
    Fetches live market data directly from Yahoo Finance.
    Thread-safe candle cache with TTL to avoid hammering the API.
    """

    CACHE_TTL_SECS = 30  # Minimum seconds between API calls per symbol

    def __init__(self):
        self._candle_cache: Dict[str, dict] = {}   # {symbol: {"data": [...], "ts": float}}
        self._tick_cache: Dict[str, dict] = {}      # {symbol: {"bid": x, "ask": x, "ts": float}}
        self._yf_imported = False
        self._yf = None

    def _ensure_yf(self):
        """Lazy import yfinance to avoid startup cost."""
        if not self._yf_imported:
            try:
                import yfinance as yf
                self._yf = yf
                self._yf_imported = True
                log.info("✅ yfinance data feed initialized")
            except ImportError:
                log.error("yfinance not installed. Run: pip install yfinance")
                raise
        return self._yf

    def _get_yf_symbol(self, mt5_symbol: str) -> str:
        """Map MT5 symbol to Yahoo Finance ticker."""
        return YF_SYMBOL_MAP.get(mt5_symbol.upper(), mt5_symbol)

    def fetch_candles_sync(self, symbol: str, interval: str = "5m", count: int = 100) -> List[dict]:
        """
        Fetch OHLCV candles synchronously. Uses cache if fresh enough.
        Returns list of dicts with keys: t, o, h, l, c, v
        """
        cache_key = f"{symbol}_{interval}"
        now = time.time()

        # Check cache
        cached = self._candle_cache.get(cache_key)
        if cached and (now - cached["ts"]) < self.CACHE_TTL_SECS:
            return cached["data"][-count:]

        yf = self._ensure_yf()
        yf_symbol = self._get_yf_symbol(symbol)
        yf_interval = YF_INTERVAL_MAP.get(interval, "5m")
        yf_period = YF_PERIOD_MAP.get(interval, "5d")

        try:
            ticker = yf.Ticker(yf_symbol)
            df = ticker.history(period=yf_period, interval=yf_interval)

            if df is None or df.empty:
                log.warning("No data from yfinance for %s (%s)", symbol, yf_symbol)
                return cached["data"][-count:] if cached else []

            candles = []
            for idx, row in df.iterrows():
                ts = int(idx.timestamp()) if hasattr(idx, 'timestamp') else 0
                candles.append({
                    "t": ts,
                    "o": round(float(row["Open"]), 6),
                    "h": round(float(row["High"]), 6),
                    "l": round(float(row["Low"]), 6),
                    "c": round(float(row["Close"]), 6),
                    "v": round(float(row.get("Volume", 0)), 2),
                })

            if candles:
                self._candle_cache[cache_key] = {"data": candles, "ts": now}

                # Also update tick cache from last candle
                last = candles[-1]
                spread = self._estimate_spread(symbol, last["c"])
                mid = last["c"]
                self._tick_cache[symbol] = {
                    "bid": round(mid - spread / 2, 6),
                    "ask": round(mid + spread / 2, 6),
                    "mid": mid,
                    "ts": now,
                    "symbol": symbol,
                }
                log.debug("Fetched %d candles for %s via yfinance", len(candles), symbol)

            return candles[-count:]

        except Exception as exc:
            log.warning("yfinance fetch error for %s: %s", symbol, exc)
            return cached["data"][-count:] if cached else []

    def get_tick_sync(self, symbol: str) -> Optional[dict]:
        """Get latest tick (bid/ask) for a symbol."""
        tick = self._tick_cache.get(symbol)
        if tick and (time.time() - tick["ts"]) < self.CACHE_TTL_SECS * 2:
            return tick
        # Force a candle fetch to populate tick
        self.fetch_candles_sync(symbol, "1m", 5)
        return self._tick_cache.get(symbol)

    async def fetch_candles(self, symbol: str, interval: str = "5m", count: int = 100) -> List[dict]:
        """Async wrapper — offloads to thread to keep event loop clean."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None, self.fetch_candles_sync, symbol, interval, count
        )

    async def get_tick(self, symbol: str) -> Optional[dict]:
        """Async wrapper for tick data."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self.get_tick_sync, symbol)

    def _estimate_spread(self, symbol: str, price: float) -> float:
        """Estimate realistic bid/ask spread based on instrument type."""
        sym = symbol.upper()
        if sym in ("EURUSD", "GBPUSD", "USDJPY", "USDCHF"):
            return 0.00015  # ~1.5 pips for majors
        elif sym in ("AUDUSD", "USDCAD", "NZDUSD"):
            return 0.00020  # ~2 pips for minors
        elif sym.startswith("XAU"):
            return 0.30     # ~30 cents for gold
        elif sym.startswith("XAG"):
            return 0.03     # 3 cents for silver
        elif sym in ("US30",):
            return 3.0      # 3 points for Dow
        elif sym in ("US100",):
            return 2.0      # 2 points for Nasdaq
        elif sym in ("US500",):
            return 0.50     # 0.5 points for S&P
        else:
            return price * 0.0002  # Generic 2 pip equivalent

    def is_market_open(self) -> bool:
        """Check if forex market is likely open (Sun 17:00 EST to Fri 17:00 EST)."""
        now = datetime.now(timezone.utc)
        weekday = now.weekday()  # Mon=0, Sun=6
        hour = now.hour

        # Forex is closed: Saturday all day, Sunday before ~22:00 UTC, Friday after ~22:00 UTC
        if weekday == 5:  # Saturday
            return False
        if weekday == 6 and hour < 22:  # Sunday before market open
            return False
        if weekday == 4 and hour >= 22:  # Friday after market close
            return False
        return True
