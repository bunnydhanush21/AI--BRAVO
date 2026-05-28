"""
AI Bravo — Sentiment Brain
Aggregates retail sentiment data from free public APIs
(Fear & Greed, social media proxies) to detect extreme
imbalances for contrarian trading opportunities.
"""

import asyncio
import logging
import time
from typing import Optional

import aiohttp

log = logging.getLogger("SentimentBrain")

# Free public sentiment endpoints
_FEAR_GREED_URL = "https://api.alternative.me/fng/?limit=1&format=json"
_COINGLASS_LONG_SHORT = "https://open-api.coinglass.com/public/v2/index/fear-greed-history?limit=1"


class SentimentBrain:
    """
    Sentiment Arbitrage Brain.
    Scours retail sentiment to find extreme imbalances (squeezes/contrarian setups).
    Uses free APIs — no API key required for basic data.
    """

    # Extreme thresholds
    EXTREME_FEAR = 25
    EXTREME_GREED = 75

    def __init__(self):
        self._cache: dict = {}
        self._cache_ts: float = 0
        self._cache_ttl: float = 120.0  # 2 minute cache
        log.info("🧠 SentimentBrain initialized (live mode).")

    async def _fetch_fear_greed(self) -> Optional[dict]:
        """Fetch Crypto Fear & Greed Index from alternative.me (free, no key)."""
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
                async with session.get(_FEAR_GREED_URL) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        entry = data.get("data", [{}])[0]
                        return {
                            "value": int(entry.get("value", 50)),
                            "classification": entry.get("value_classification", "Neutral"),
                            "timestamp": entry.get("timestamp", ""),
                        }
        except Exception as exc:
            log.warning("Fear & Greed fetch failed: %s", exc)
        return None

    async def _fetch_social_signals(self) -> dict:
        """
        Aggregate social signals. For now returns a synthesized view.
        In production, would hit Twitter/Reddit/StockTwits APIs.
        """
        # Use Fear & Greed as primary signal (most reliable free source)
        fg = await self._fetch_fear_greed()
        if not fg:
            return {
                "source": "unavailable",
                "bullish_pct": 50.0,
                "bearish_pct": 50.0,
                "extreme_sentiment": False,
                "fear_greed_value": 50,
                "fear_greed_label": "Neutral",
            }

        value = fg["value"]
        # Map 0-100 fear/greed to bull/bear percentages
        bullish_pct = value  # Higher FG = more bullish
        bearish_pct = 100 - value

        extreme = value <= self.EXTREME_FEAR or value >= self.EXTREME_GREED

        return {
            "source": "fear_greed_index",
            "bullish_pct": bullish_pct,
            "bearish_pct": bearish_pct,
            "extreme_sentiment": extreme,
            "fear_greed_value": value,
            "fear_greed_label": fg["classification"],
            "direction": "CONTRARIAN_SHORT" if value >= self.EXTREME_GREED else (
                "CONTRARIAN_LONG" if value <= self.EXTREME_FEAR else "NEUTRAL"
            ),
        }

    async def get_sentiment(self, asset: str = "GLOBAL") -> dict:
        """Fetch sentiment data with caching."""
        now = time.time()
        if self._cache and (now - self._cache_ts) < self._cache_ttl:
            return self._cache

        data = await self._fetch_social_signals()
        data["asset"] = asset
        self._cache = data
        self._cache_ts = now
        return data

    async def get_market_sentiment_context(self) -> str:
        """Returns a formatted string summary for the ATLAS LLM."""
        data = await self.get_sentiment("GLOBAL")

        if data.get("source") == "unavailable":
            return "[SENTIMENT] Data unavailable — sentiment APIs unreachable."

        fg_val = data.get("fear_greed_value", 50)
        fg_label = data.get("fear_greed_label", "Neutral")
        bull = data.get("bullish_pct", 50)
        direction = data.get("direction", "NEUTRAL")

        parts = [
            f"[SENTIMENT] Fear & Greed Index: {fg_val}/100 ({fg_label}).",
            f"Retail Positioning: {bull:.0f}% Bullish / {100 - bull:.0f}% Bearish.",
        ]

        if data.get("extreme_sentiment"):
            if fg_val >= self.EXTREME_GREED:
                parts.append(
                    f"⚠️ EXTREME GREED detected ({fg_val}). "
                    "High probability of mean-reversion. Consider contrarian SHORT bias."
                )
            elif fg_val <= self.EXTREME_FEAR:
                parts.append(
                    f"⚠️ EXTREME FEAR detected ({fg_val}). "
                    "Possible capitulation bottom. Consider contrarian LONG bias."
                )
        else:
            parts.append("Sentiment is within normal range — no contrarian edge.")

        return " ".join(parts)
