"""
AI Bravo — Microstructure Brain (Phase 3.5: Citadel-Style Institutional Scaffold)
Analyzes order book imbalances, multi-timeframe technical structure,
and funding rate carry signals with provenance-tagged outputs.
"""

import asyncio
import logging
import os
import time
import numpy as np
from typing import Optional, Dict, Any

import aiohttp
from ai.base_agent import BaseSubAgent

log = logging.getLogger("MicrostructureBrain")


class MicrostructureBrain(BaseSubAgent):
    """
    HFT Market Microstructure Brain — Citadel-style institutional scaffold.
    Detects order book imbalances, multi-timeframe trend alignment,
    technical indicator signals, and funding rate carry.
    """

    EXTREME_IMBALANCE_RATIO = 3.0  # Bid/Ask volume ratio threshold
    SPREAD_ANOMALY_MULT = 2.0  # Multiple of average spread to flag

    def __init__(self, exchange=None, atlas_agent=None):
        super().__init__(name="microstructure", atlas_agent=atlas_agent)
        self._exchange = exchange
        self._spread_history: dict[str, list[float]] = {}
        self._cache: dict = {}
        self._cache_ts: float = 0
        self._cache_ttl: float = 5.0  # 5 second cache (HFT data)
        self._funding_cache: dict = {}
        self._funding_cache_ts: float = 0
        self._funding_cache_ttl: float = 60.0  # 1 min cache
        log.info("🧠 MicrostructureBrain sub-agent initialized (Citadel scaffold).")

    def set_exchange(self, exchange):
        self._exchange = exchange

    # ── Technical Indicator Computation ─────────────────────────────

    def _compute_rsi(self, closes: np.ndarray, period: int = 14) -> Optional[float]:
        """Compute RSI from close prices."""
        if len(closes) < period + 1:
            return None
        deltas = np.diff(closes)
        gains = np.where(deltas > 0, deltas, 0.0)
        losses = np.where(deltas < 0, -deltas, 0.0)

        avg_gain = np.mean(gains[:period])
        avg_loss = np.mean(losses[:period])

        for i in range(period, len(gains)):
            avg_gain = (avg_gain * (period - 1) + gains[i]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i]) / period

        if avg_loss == 0:
            return 100.0
        rs = avg_gain / avg_loss
        return round(100.0 - (100.0 / (1.0 + rs)), 2)

    def _compute_macd(self, closes: np.ndarray) -> Dict[str, Optional[float]]:
        """Compute MACD, Signal, and Histogram."""
        if len(closes) < 26:
            return {"macd": None, "signal": None, "histogram": None, "available": False}

        def ema(data, period):
            alpha = 2 / (period + 1)
            result = np.empty_like(data)
            result[0] = data[0]
            for i in range(1, len(data)):
                result[i] = alpha * data[i] + (1 - alpha) * result[i - 1]
            return result

        ema12 = ema(closes, 12)
        ema26 = ema(closes, 26)
        macd_line = ema12 - ema26
        signal_line = ema(macd_line, 9)
        histogram = macd_line - signal_line

        return {
            "macd": round(float(macd_line[-1]), 4),
            "signal": round(float(signal_line[-1]), 4),
            "histogram": round(float(histogram[-1]), 4),
            "crossover": "bullish" if macd_line[-1] > signal_line[-1] and macd_line[-2] <= signal_line[-2] else (
                "bearish" if macd_line[-1] < signal_line[-1] and macd_line[-2] >= signal_line[-2] else "none"
            ),
            "available": True,
        }

    def _compute_bollinger(self, closes: np.ndarray, period: int = 20) -> Dict[str, Optional[float]]:
        """Compute Bollinger Bands."""
        if len(closes) < period:
            return {"upper": None, "middle": None, "lower": None, "width": None, "squeeze": False, "available": False}

        sma = np.mean(closes[-period:])
        std = np.std(closes[-period:])
        upper = sma + 2 * std
        lower = sma - 2 * std
        width = (upper - lower) / sma if sma > 0 else 0

        # Squeeze detection: width < 50% of 50-period average width
        squeeze = False
        if len(closes) >= 50:
            widths = []
            for i in range(period, min(len(closes), 50)):
                s = np.mean(closes[i - period:i])
                st = np.std(closes[i - period:i])
                if s > 0:
                    widths.append((2 * st * 2) / s)
            if widths:
                avg_width = np.mean(widths)
                squeeze = width < avg_width * 0.5

        return {
            "upper": round(float(upper), 4),
            "middle": round(float(sma), 4),
            "lower": round(float(lower), 4),
            "width": round(float(width), 6),
            "squeeze": squeeze,
            "available": True,
        }

    def _compute_ma_structure(self, closes: np.ndarray) -> Dict[str, Any]:
        """Compute MA structure and crossover states."""
        result = {"ema_9": None, "ema_21": None, "ema_50": None, "ema_200": None,
                  "alignment": "neutral", "golden_cross": False, "death_cross": False, "available": False}

        if len(closes) < 50:
            return result

        def ema_val(data, period):
            if len(data) < period:
                return None
            alpha = 2 / (period + 1)
            val = data[0]
            for i in range(1, len(data)):
                val = alpha * data[i] + (1 - alpha) * val
            return round(float(val), 4)

        result["ema_9"] = ema_val(closes, 9)
        result["ema_21"] = ema_val(closes, 21)
        result["ema_50"] = ema_val(closes, 50)
        if len(closes) >= 200:
            result["ema_200"] = ema_val(closes, 200)

        e9, e21, e50 = result["ema_9"], result["ema_21"], result["ema_50"]
        if e9 and e21 and e50:
            if e9 > e21 > e50:
                result["alignment"] = "bullish"
            elif e9 < e21 < e50:
                result["alignment"] = "bearish"
            else:
                result["alignment"] = "mixed"

        result["available"] = True
        return result

    def _compute_fibonacci(self, highs: np.ndarray, lows: np.ndarray) -> Dict[str, Any]:
        """Compute Fibonacci retracement levels from recent swing."""
        if len(highs) < 20:
            return {"levels": {}, "available": False}

        swing_high = float(np.max(highs[-50:] if len(highs) >= 50 else highs))
        swing_low = float(np.min(lows[-50:] if len(lows) >= 50 else lows))
        diff = swing_high - swing_low

        if diff <= 0:
            return {"levels": {}, "available": False}

        return {
            "swing_high": round(swing_high, 4),
            "swing_low": round(swing_low, 4),
            "levels": {
                "0.236": round(swing_high - diff * 0.236, 4),
                "0.382": round(swing_high - diff * 0.382, 4),
                "0.500": round(swing_high - diff * 0.500, 4),
                "0.618": round(swing_high - diff * 0.618, 4),
                "0.786": round(swing_high - diff * 0.786, 4),
            },
            "available": True,
        }

    def _compute_support_resistance(self, highs: np.ndarray, lows: np.ndarray, closes: np.ndarray) -> Dict[str, Any]:
        """Identify key S/R levels from swing highs/lows."""
        if len(closes) < 20:
            return {"support": [], "resistance": [], "available": False}

        current_price = float(closes[-1])
        # Simple swing detection using local maxima/minima
        swing_highs = []
        swing_lows = []
        lookback = min(len(closes), 100)

        for i in range(2, lookback - 2):
            idx = len(closes) - lookback + i
            if highs[idx] > highs[idx - 1] and highs[idx] > highs[idx + 1] and highs[idx] > highs[idx - 2] and highs[idx] > highs[idx + 2]:
                swing_highs.append(float(highs[idx]))
            if lows[idx] < lows[idx - 1] and lows[idx] < lows[idx + 1] and lows[idx] < lows[idx - 2] and lows[idx] < lows[idx + 2]:
                swing_lows.append(float(lows[idx]))

        resistance = sorted([h for h in swing_highs if h > current_price])[:3]
        support = sorted([l for l in swing_lows if l < current_price], reverse=True)[:3]

        return {
            "support": [round(s, 4) for s in support],
            "resistance": [round(r, 4) for r in resistance],
            "nearest_support": round(support[0], 4) if support else None,
            "nearest_resistance": round(resistance[0], 4) if resistance else None,
            "available": True,
        }

    # ── Funding Rate (Crypto) ──────────────────────────────────────

    async def _fetch_funding_rate(self, asset: str) -> Dict[str, Any]:
        """Fetch funding rate for crypto instruments."""
        now = time.time()
        cache_key = f"funding_{asset}"
        if cache_key in self._funding_cache and (now - self._funding_cache_ts) < self._funding_cache_ttl:
            return self._funding_cache[cache_key]

        result = {"current": None, "signal": "unavailable", "source": "none", "available": False}

        # Only fetch for crypto-like assets
        is_crypto = any(c in asset.upper() for c in ["BTC", "ETH", "USDT", "SOL", "XRP", "DOGE", "ADA"])
        if not is_crypto:
            return result

        try:
            # Try Coinglass public endpoint
            symbol = asset.upper().replace("USDT", "").replace("USD", "")
            url = f"https://open-api.coinglass.com/public/v2/funding?symbol={symbol}&time_type=h8"
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as session:
                coinglass_key = os.getenv("COINGLASS_API_KEY", "")
                headers = {"coinglassSecret": coinglass_key} if coinglass_key else {}
                async with session.get(url, headers=headers) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        if data.get("success") and data.get("data"):
                            rate_data = data["data"]
                            if isinstance(rate_data, list) and rate_data:
                                rate = rate_data[0].get("uMarginList", [{}])
                                if rate:
                                    funding_rate = rate[0].get("rate", 0)
                                    result = {
                                        "current": funding_rate,
                                        "source": "coinglass",
                                        "available": True,
                                        "timestamp": datetime.now(timezone.utc).isoformat(),
                                    }
                                    # Signal interpretation
                                    if funding_rate > 0.01:
                                        result["signal"] = "carry_short"  # Longs paying shorts
                                    elif funding_rate < -0.01:
                                        result["signal"] = "carry_long"  # Shorts paying longs
                                    else:
                                        result["signal"] = "neutral"
        except Exception as exc:
            log.debug("Funding rate fetch failed for %s: %s", asset, exc)

        self._funding_cache[cache_key] = result
        self._funding_cache_ts = now
        return result

    # ── Tick Data Analysis ─────────────────────────────────────────

    async def _analyze_tick_data(self, asset: str) -> dict:
        result = {
            "asset": asset,
            "bid": 0.0,
            "ask": 0.0,
            "spread_pips": 0.0,
            "spread_anomaly": False,
            "avg_spread": 0.0,
            "imbalance_ratio": 1.0,
            "imbalance_flag": False,
            "bid_volume": 0.0,
            "ask_volume": 0.0,
            "direction_bias": "NEUTRAL",
        }

        if not self._exchange:
            return result

        try:
            if hasattr(self._exchange, "get_tick_data"):
                tick = await self._exchange.get_tick_data(asset)
                if tick:
                    result["bid"] = tick.get("bid", 0)
                    result["ask"] = tick.get("ask", 0)
                    result["bid_volume"] = tick.get("bid_volume", 0)
                    result["ask_volume"] = tick.get("ask_volume", 0)
            elif hasattr(self._exchange, "get_current_price"):
                price = await self._exchange.get_current_price(asset)
                if price and price > 0:
                    pip_size = 0.01 if "JPY" in asset else 0.0001
                    estimated_spread = pip_size * 1.5
                    result["bid"] = price - estimated_spread / 2
                    result["ask"] = price + estimated_spread / 2
        except Exception as exc:
            log.debug("Tick data fetch error for %s: %s", asset, exc)
            return result

        if result["bid"] > 0 and result["ask"] > 0:
            spread = result["ask"] - result["bid"]
            pip_size = 0.01 if "JPY" in asset else (1.0 if result["bid"] > 50 else 0.0001)
            result["spread_pips"] = spread / pip_size if pip_size > 0 else 0

            if asset not in self._spread_history:
                self._spread_history[asset] = []
            self._spread_history[asset].append(result["spread_pips"])

            if len(self._spread_history[asset]) > 100:
                self._spread_history[asset] = self._spread_history[asset][-100:]

            history = self._spread_history[asset]
            if len(history) >= 10:
                avg = sum(history) / len(history)
                result["avg_spread"] = round(avg, 2)
                result["spread_anomaly"] = result["spread_pips"] > avg * self.SPREAD_ANOMALY_MULT

        bid_vol = result["bid_volume"]
        ask_vol = result["ask_volume"]
        if bid_vol > 0 and ask_vol > 0:
            ratio = bid_vol / ask_vol
            result["imbalance_ratio"] = round(ratio, 2)
            result["imbalance_flag"] = (
                ratio >= self.EXTREME_IMBALANCE_RATIO or
                ratio <= 1.0 / self.EXTREME_IMBALANCE_RATIO
            )

            if ratio >= self.EXTREME_IMBALANCE_RATIO:
                result["direction_bias"] = "BULLISH"
            elif ratio <= 1.0 / self.EXTREME_IMBALANCE_RATIO:
                result["direction_bias"] = "BEARISH"

        return result

    # ── Perceive (Phase 3.5 Enhanced) ───────────────────────────────

    async def perceive(self, asset: str = "XAUUSD", **kwargs) -> Dict[str, Any]:
        """
        1. Perceive: typed snapshot with per-field provenance.
        Phase 3.5: Enriched with multi-timeframe indicators and funding rate.
        """
        cache_key = f"{asset}"
        now = time.time()

        if cache_key in self._cache and (now - self._cache_ts) < self._cache_ttl:
            return self._cache[cache_key]

        # Core tick data
        tick_data = await self._analyze_tick_data(asset)

        # Technical indicators (if OHLCV data available from exchange)
        indicators = {"available": False}
        ohlcv = kwargs.get("ohlcv", None)
        if ohlcv is None and self._exchange and hasattr(self._exchange, "get_ohlcv"):
            try:
                ohlcv = await self._exchange.get_ohlcv(asset, timeframe="15m", limit=200)
            except Exception:
                pass

        if ohlcv is not None and len(ohlcv) > 0:
            try:
                if isinstance(ohlcv, list):
                    closes = np.array([c[4] for c in ohlcv], dtype=float)
                    highs = np.array([c[2] for c in ohlcv], dtype=float)
                    lows = np.array([c[3] for c in ohlcv], dtype=float)
                else:
                    closes = np.array(ohlcv.get("close", []), dtype=float)
                    highs = np.array(ohlcv.get("high", []), dtype=float)
                    lows = np.array(ohlcv.get("low", []), dtype=float)

                indicators = {
                    "rsi_14": self._compute_rsi(closes),
                    "macd": self._compute_macd(closes),
                    "bollinger": self._compute_bollinger(closes),
                    "ma_structure": self._compute_ma_structure(closes),
                    "fibonacci": self._compute_fibonacci(highs, lows),
                    "support_resistance": self._compute_support_resistance(highs, lows, closes),
                    "available": True,
                    "source": "computed_from_ohlcv",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            except Exception as exc:
                log.debug("Indicator computation error for %s: %s", asset, exc)
                indicators = {"available": False, "error": str(exc)}

        # Funding rate (crypto only)
        funding = await self._fetch_funding_rate(asset)

        snapshot = {
            "asset": asset,
            "microstructure": tick_data,
            "indicators": indicators,
            "funding_rate": funding,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        self._cache[cache_key] = snapshot
        self._cache_ts = now
        return snapshot

    async def get_multi_asset_analysis(self, assets: list[str]) -> dict[str, dict]:
        tasks = [self.perceive(a) for a in assets]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        return {
            asset: result if isinstance(result, dict) else {"asset": asset, "error": str(result)}
            for asset, result in zip(assets, results)
        }

    # Legacy method wrapper
    async def get_microstructure_context(self) -> str:
        if not self._exchange:
            return "[MICROSTRUCTURE] Exchange not connected — microstructure analysis unavailable."

        assets_to_check = ["XAUUSD", "EURUSD", "GBPUSD", "US30"]
        analyses = await self.get_multi_asset_analysis(assets_to_check)

        alerts = []
        normal = []

        for asset, snapshot in analyses.items():
            if "error" in snapshot:
                continue

            data = snapshot.get("microstructure", {})
            indicators = snapshot.get("indicators", {})

            if data.get("imbalance_flag"):
                ratio = data.get("imbalance_ratio", 1.0)
                bias = data.get("direction_bias", "NEUTRAL")
                alerts.append(f"⚠️ {asset}: L2 Imbalance {ratio:.1f}x → {bias} bias")
            elif data.get("spread_anomaly"):
                spread = data.get("spread_pips", 0)
                avg = data.get("avg_spread", 0)
                alerts.append(f"⚠️ {asset}: Spread anomaly {spread:.1f} pips (avg: {avg:.1f})")
            else:
                normal.append(asset)

            # Add indicator alerts
            if indicators.get("available"):
                rsi = indicators.get("rsi_14")
                if rsi is not None:
                    if rsi > 70:
                        alerts.append(f"📊 {asset}: RSI overbought ({rsi:.1f})")
                    elif rsi < 30:
                        alerts.append(f"📊 {asset}: RSI oversold ({rsi:.1f})")

                bb = indicators.get("bollinger", {})
                if bb.get("squeeze"):
                    alerts.append(f"📊 {asset}: Bollinger squeeze detected")

        if alerts:
            context = "[MICROSTRUCTURE ALERT]\n" + "\n".join(alerts)
            if normal:
                context += f"\nNormal: {', '.join(normal)}"
            return context

        return "[MICROSTRUCTURE] All monitored assets show balanced orderbook liquidity."
