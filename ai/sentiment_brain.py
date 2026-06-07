"""
AI Bravo — Sentiment Brain (Phase 3.5: Behavioral Finance Institutional Scaffold)
Aggregates retail sentiment data from multiple sources with provenance-tagged
outputs for contrarian trading opportunities.

Sources (weighted by reliability):
  - Fear & Greed Index (free, no key) — Primary
  - Alpha Vantage Sentiment (key required) — Medium weight
  - CryptoPanic (key optional) — Medium weight
  - On-chain proxies via free APIs — High weight when available
"""

import asyncio
import logging
import os
import time
from typing import Optional, Dict, Any

import aiohttp
from ai.base_agent import BaseSubAgent

log = logging.getLogger("SentimentBrain")

# Free public sentiment endpoints
_FEAR_GREED_URL = "https://api.alternative.me/fng/?limit=1&format=json"


class SentimentBrain(BaseSubAgent):
    """
    Sentiment Arbitrage Brain — Behavioral Finance Institutional Scaffold.
    Multi-source contrarian sentiment analysis with provenance-tagged outputs.
    """

    # Extreme thresholds
    EXTREME_FEAR = 25
    EXTREME_GREED = 75

    def __init__(self, atlas_agent=None):
        super().__init__(name="sentiment", atlas_agent=atlas_agent)
        self._cache: dict = {}
        self._cache_ts: float = 0
        self._cache_ttl: float = 120.0  # 2 minute cache
        self._alpha_vantage_key = os.getenv("ALPHA_VANTAGE_API_KEY", "")
        self._cryptopanic_key = os.getenv("CRYPTOPANIC_API_KEY", "")
        log.info("🧠 SentimentBrain sub-agent initialized (Behavioral Finance scaffold).")

    # ── Fear & Greed Index ──────────────────────────────────────────

    async def _fetch_fear_greed(self) -> Dict[str, Any]:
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
                            "source": "alternative.me",
                            "available": True,
                        }
        except Exception as exc:
            log.warning("Fear & Greed fetch failed: %s", exc)
        return {"value": 50, "classification": "Neutral", "source": "alternative.me", "available": False}

    # ── Alpha Vantage Sentiment ─────────────────────────────────────

    async def _fetch_alpha_vantage_sentiment(self, asset: str = "CRYPTO:BTC") -> Dict[str, Any]:
        """Fetch news sentiment from Alpha Vantage (requires API key)."""
        if not self._alpha_vantage_key:
            return {"sentiment_score": None, "magnitude": None, "source": "alpha_vantage",
                    "available": False, "reason": "ALPHA_VANTAGE_API_KEY not set"}

        try:
            # Map common asset names to Alpha Vantage tickers
            ticker_map = {
                "BTCUSDT": "CRYPTO:BTC", "ETHUSDT": "CRYPTO:ETH",
                "XAUUSD": "COMMODITY:GOLD", "EURUSD": "FOREX:EUR",
            }
            ticker = ticker_map.get(asset.upper(), asset)

            url = (
                f"https://www.alphavantage.co/query?function=NEWS_SENTIMENT"
                f"&tickers={ticker}&apikey={self._alpha_vantage_key}&limit=10"
            )
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12)) as session:
                async with session.get(url) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        feed = data.get("feed", [])
                        if feed:
                            scores = []
                            for article in feed[:10]:
                                sentiment = article.get("overall_sentiment_score", 0)
                                scores.append(float(sentiment))

                            avg_score = sum(scores) / len(scores) if scores else 0
                            magnitude = sum(abs(s) for s in scores) / len(scores) if scores else 0

                            return {
                                "sentiment_score": round(avg_score, 4),
                                "magnitude": round(magnitude, 4),
                                "article_count": len(scores),
                                "source": "alpha_vantage",
                                "available": True,
                            }
        except Exception as exc:
            log.debug("Alpha Vantage sentiment fetch failed: %s", exc)

        return {"sentiment_score": None, "magnitude": None, "source": "alpha_vantage", "available": False}

    # ── CryptoPanic ─────────────────────────────────────────────────

    async def _fetch_cryptopanic(self) -> Dict[str, Any]:
        """Fetch CryptoPanic headlines with bullish/bearish vote counts."""
        try:
            params = "?auth_token=" + self._cryptopanic_key if self._cryptopanic_key else ""
            url = f"https://cryptopanic.com/api/v1/posts/{params}&filter=hot&public=true"
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
                async with session.get(url) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        results = data.get("results", [])
                        if results:
                            bullish = 0
                            bearish = 0
                            total = 0
                            for post in results[:20]:
                                votes = post.get("votes", {})
                                bullish += votes.get("positive", 0) + votes.get("liked", 0)
                                bearish += votes.get("negative", 0) + votes.get("disliked", 0)
                                total += 1

                            total_votes = bullish + bearish
                            bullish_pct = (bullish / total_votes * 100) if total_votes > 0 else 50

                            return {
                                "bullish_votes": bullish,
                                "bearish_votes": bearish,
                                "bullish_pct": round(bullish_pct, 1),
                                "headlines_analyzed": total,
                                "source": "cryptopanic",
                                "available": True,
                            }
        except Exception as exc:
            log.debug("CryptoPanic fetch failed: %s", exc)

        return {"bullish_pct": 50, "source": "cryptopanic", "available": False}

    # ── Aggregated Social Signals ──────────────────────────────────

    async def _fetch_social_signals(self, asset: str = "GLOBAL") -> Dict[str, Any]:
        """
        Aggregate social signals from all available sources.
        Missing sources reduce weight, never block.
        """
        # Fetch all sources concurrently
        fg_task = self._fetch_fear_greed()
        av_task = self._fetch_alpha_vantage_sentiment(asset)
        cp_task = self._fetch_cryptopanic()

        fg, av, cp = await asyncio.gather(fg_task, av_task, cp_task, return_exceptions=True)

        # Handle exceptions
        if isinstance(fg, Exception):
            fg = {"value": 50, "available": False}
        if isinstance(av, Exception):
            av = {"available": False}
        if isinstance(cp, Exception):
            cp = {"available": False}

        # Count available sources
        sources_available = sum(1 for s in [fg, av, cp] if s.get("available", False))
        sources_total = 3

        # Primary signal: Fear & Greed
        fg_value = fg.get("value", 50)
        fg_label = fg.get("classification", "Neutral")
        bullish_pct = fg_value  # Higher FG = more bullish
        bearish_pct = 100 - fg_value

        extreme = fg_value <= self.EXTREME_FEAR or fg_value >= self.EXTREME_GREED

        # Alpha Vantage overlay
        av_signal = "neutral"
        if av.get("available"):
            av_score = av.get("sentiment_score", 0)
            if av_score > 0.15:
                av_signal = "bullish"
            elif av_score < -0.15:
                av_signal = "bearish"
            else:
                av_signal = "neutral"

        # CryptoPanic overlay
        cp_signal = "neutral"
        if cp.get("available"):
            cp_bullish = cp.get("bullish_pct", 50)
            if cp_bullish > 65:
                cp_signal = "bullish"
            elif cp_bullish < 35:
                cp_signal = "bearish"

        # Contrarian direction logic
        if extreme:
            if fg_value >= self.EXTREME_GREED:
                direction = "CONTRARIAN_SHORT"
            else:
                direction = "CONTRARIAN_LONG"
        else:
            direction = "NEUTRAL"

        # On-chain signal placeholder (from Santiment/LunarCrush if available)
        on_chain_signal = "unavailable"

        return {
            "source": "multi_source_aggregation",
            "bullish_pct": bullish_pct,
            "bearish_pct": bearish_pct,
            "extreme_sentiment": extreme,
            "fear_greed_value": fg_value,
            "fear_greed_label": fg_label,
            "fear_greed_available": fg.get("available", False),
            "alpha_vantage": av,
            "alpha_vantage_signal": av_signal,
            "cryptopanic": cp,
            "cryptopanic_signal": cp_signal,
            "on_chain_signal": on_chain_signal,
            "direction": direction,
            "data_sources_available": sources_available,
            "data_sources_total": sources_total,
        }

    # ── Perceive (Phase 3.5 Enhanced) ───────────────────────────────

    async def perceive(self, asset: str = "GLOBAL", **kwargs) -> Dict[str, Any]:
        """
        1. Perceive: typed snapshot with per-field provenance.
        Phase 3.5: Multi-source aggregation with data quality tracking.
        """
        now = time.time()
        cache_key = f"sentiment_{asset}"
        if cache_key in self._cache and (now - self._cache_ts) < self._cache_ttl:
            return {"asset": asset, "sentiment": self._cache[cache_key]}

        data = await self._fetch_social_signals(asset)
        data["asset"] = asset
        data["timestamp"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        self._cache[cache_key] = data
        self._cache_ts = now
        return {"asset": asset, "sentiment": data}

    # Legacy method wrapper
    async def get_sentiment_context(self) -> str:
        snapshot = await self.perceive()
        data = snapshot.get("sentiment", {})
        if data.get("source") == "unavailable":
            return "[SENTIMENT] Data unavailable — sentiment APIs unreachable."

        fg_val = data.get("fear_greed_value", 50)
        fg_label = data.get("fear_greed_label", "Neutral")
        bull = data.get("bullish_pct", 50)
        direction = data.get("direction", "NEUTRAL")
        sources = data.get("data_sources_available", 0)
        total_sources = data.get("data_sources_total", 3)

        parts = [
            f"[SENTIMENT] Fear & Greed Index: {fg_val}/100 ({fg_label}).",
            f"Retail Positioning: {bull:.0f}% Bullish / {100 - bull:.0f}% Bearish.",
            f"Data Sources: {sources}/{total_sources} active.",
        ]

        # Alpha Vantage detail
        av_signal = data.get("alpha_vantage_signal", "neutral")
        if av_signal != "neutral" and data.get("alpha_vantage", {}).get("available"):
            parts.append(f"📰 Alpha Vantage news sentiment: {av_signal}")

        # CryptoPanic detail
        cp_signal = data.get("cryptopanic_signal", "neutral")
        if cp_signal != "neutral" and data.get("cryptopanic", {}).get("available"):
            parts.append(f"🔥 CryptoPanic crowd: {cp_signal}")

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

        if sources < 2:
            parts.append("⚠️ Low data quality — insufficient sources for high-conviction call.")

        return " ".join(parts)
