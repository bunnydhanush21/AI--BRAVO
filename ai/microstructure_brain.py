"""
AI Bravo — Microstructure Brain
Analyzes order book imbalances and market microstructure using
real tick data from the exchange (MT5 or HyperLiquid).
"""

import asyncio
import logging
import time
from typing import Optional

log = logging.getLogger("MicrostructureBrain")


class MicrostructureBrain:
    """
    HFT Market Microstructure Brain.
    Detects extreme order book imbalances and spread anomalies
    to identify liquidity grabs and micro-scalping opportunities.

    Works with both MT5 (native tick data) and HyperLiquid (L2 book).
    """

    # Imbalance thresholds
    EXTREME_IMBALANCE_RATIO = 3.0  # Bid/Ask volume ratio threshold
    SPREAD_ANOMALY_MULT = 2.0  # Multiple of average spread to flag

    def __init__(self, exchange=None):
        self._exchange = exchange
        self._spread_history: dict[str, list[float]] = {}
        self._cache: dict = {}
        self._cache_ts: float = 0
        self._cache_ttl: float = 5.0  # 5 second cache (HFT data)
        log.info("🧠 MicrostructureBrain initialized.")

    def set_exchange(self, exchange):
        """Set the exchange adapter (MT5 or HyperLiquid)."""
        self._exchange = exchange

    async def _analyze_tick_data(self, asset: str) -> dict:
        """Analyze tick/spread data from the exchange."""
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
            # Try to get native tick data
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
                    # Estimate spread from mid price
                    pip_size = 0.01 if "JPY" in asset else 0.0001
                    estimated_spread = pip_size * 1.5  # typical 1.5 pip spread
                    result["bid"] = price - estimated_spread / 2
                    result["ask"] = price + estimated_spread / 2
        except Exception as exc:
            log.debug("Tick data fetch error for %s: %s", asset, exc)
            return result

        # Calculate spread
        if result["bid"] > 0 and result["ask"] > 0:
            spread = result["ask"] - result["bid"]
            pip_size = 0.01 if "JPY" in asset else (1.0 if result["bid"] > 50 else 0.0001)
            result["spread_pips"] = spread / pip_size if pip_size > 0 else 0

            # Track spread history for anomaly detection
            if asset not in self._spread_history:
                self._spread_history[asset] = []
            self._spread_history[asset].append(result["spread_pips"])

            # Keep last 100 readings
            if len(self._spread_history[asset]) > 100:
                self._spread_history[asset] = self._spread_history[asset][-100:]

            # Calculate average spread
            history = self._spread_history[asset]
            if len(history) >= 10:
                avg = sum(history) / len(history)
                result["avg_spread"] = round(avg, 2)
                result["spread_anomaly"] = result["spread_pips"] > avg * self.SPREAD_ANOMALY_MULT

        # Analyze volume imbalance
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

    async def get_orderbook_imbalance(self, asset: str) -> dict:
        """Get orderbook imbalance analysis with caching."""
        cache_key = f"{asset}"
        now = time.time()

        if cache_key in self._cache and (now - self._cache_ts) < self._cache_ttl:
            return self._cache[cache_key]

        data = await self._analyze_tick_data(asset)
        self._cache[cache_key] = data
        self._cache_ts = now
        return data

    async def get_multi_asset_analysis(self, assets: list[str]) -> dict[str, dict]:
        """Analyze multiple assets concurrently."""
        tasks = [self.get_orderbook_imbalance(a) for a in assets]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        return {
            asset: result if isinstance(result, dict) else {"asset": asset, "error": str(result)}
            for asset, result in zip(assets, results)
        }

    async def get_microstructure_context(self) -> str:
        """Returns a formatted string summary for the ATLAS LLM."""
        if not self._exchange:
            return "[MICROSTRUCTURE] Exchange not connected — microstructure analysis unavailable."

        # Analyze key assets
        assets_to_check = ["XAUUSD", "EURUSD", "GBPUSD", "US30"]
        analyses = await self.get_multi_asset_analysis(assets_to_check)

        alerts = []
        normal = []

        for asset, data in analyses.items():
            if "error" in data:
                continue

            if data.get("imbalance_flag"):
                ratio = data.get("imbalance_ratio", 1.0)
                bias = data.get("direction_bias", "NEUTRAL")
                alerts.append(
                    f"⚠️ {asset}: L2 Imbalance {ratio:.1f}x → {bias} bias"
                )
            elif data.get("spread_anomaly"):
                spread = data.get("spread_pips", 0)
                avg = data.get("avg_spread", 0)
                alerts.append(
                    f"⚠️ {asset}: Spread anomaly {spread:.1f} pips (avg: {avg:.1f}) — possible liquidity drain"
                )
            else:
                normal.append(asset)

        if alerts:
            context = "[MICROSTRUCTURE ALERT]\n" + "\n".join(alerts)
            if normal:
                context += f"\nNormal: {', '.join(normal)}"
            return context

        return "[MICROSTRUCTURE] All monitored assets show balanced orderbook liquidity."
