"""
ai/news_brain.py — AI Bravo Real-Time Financial News Intelligence

Fetches, filters, and scores high-impact financial news from:
  - Forex Factory (economic calendar)
  - FXStreet
  - Investing.com
  - CoinDesk / The Block
  - ForexLive / Reuters / Bloomberg (RSS)

Focus: central bank updates, economic data (CPI/NFP/rates),
crypto on-chain activity, regulatory news, major market-moving events.

Output: Top 3-5 highest-impact events as structured JSON.
"""

import asyncio
import aiohttp
import logging
import time
import re
import json
import hashlib
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Tuple
from collections import deque
from dataclasses import dataclass, field, asdict

log = logging.getLogger("BravoNews")

# ──────────────────────────────────────────────────────────────────
# DATA MODELS
# ──────────────────────────────────────────────────────────────────

@dataclass
class NewsEvent:
    headline: str
    source: str
    time: str
    category: str      # MACRO / CENTRAL_BANK / CRYPTO / GEO / REGULATORY
    impact: str        # LOW / MEDIUM / HIGH
    summary: str
    url: str = ""
    score: float = 0.0  # Internal ranking score

    def to_dict(self) -> dict:
        return {
            "headline": self.headline,
            "source": self.source,
            "time": self.time,
            "category": self.category,
            "impact": self.impact,
            "summary": self.summary,
        }


# ──────────────────────────────────────────────────────────────────
# KEYWORD SCORING ENGINE
# ──────────────────────────────────────────────────────────────────

# High-impact keywords with category mapping and score weights
HIGH_IMPACT_KEYWORDS = {
    # Central Bank
    "fed":              ("CENTRAL_BANK", 9),
    "fomc":             ("CENTRAL_BANK", 10),
    "rate decision":    ("CENTRAL_BANK", 10),
    "rate hike":        ("CENTRAL_BANK", 10),
    "rate cut":         ("CENTRAL_BANK", 10),
    "interest rate":    ("CENTRAL_BANK", 9),
    "powell":           ("CENTRAL_BANK", 9),
    "lagarde":          ("CENTRAL_BANK", 8),
    "ecb":              ("CENTRAL_BANK", 9),
    "boj":              ("CENTRAL_BANK", 8),
    "boe":              ("CENTRAL_BANK", 8),
    "rba":              ("CENTRAL_BANK", 7),
    "central bank":     ("CENTRAL_BANK", 8),
    "quantitative":     ("CENTRAL_BANK", 7),
    "taper":            ("CENTRAL_BANK", 8),
    "hawkish":          ("CENTRAL_BANK", 7),
    "dovish":           ("CENTRAL_BANK", 7),
    "monetary policy":  ("CENTRAL_BANK", 8),

    # Macro / Economic Data
    "nfp":              ("MACRO", 10),
    "non-farm":         ("MACRO", 10),
    "cpi":              ("MACRO", 10),
    "inflation":        ("MACRO", 9),
    "gdp":              ("MACRO", 9),
    "pmi":              ("MACRO", 8),
    "unemployment":     ("MACRO", 8),
    "jobless claims":   ("MACRO", 8),
    "retail sales":     ("MACRO", 7),
    "consumer confidence": ("MACRO", 7),
    "trade balance":    ("MACRO", 6),
    "ism":              ("MACRO", 7),
    "pce":              ("MACRO", 9),
    "core pce":         ("MACRO", 10),
    "payrolls":         ("MACRO", 9),
    "jobs report":      ("MACRO", 9),
    "housing":          ("MACRO", 5),
    "recession":        ("MACRO", 9),
    "treasury":         ("MACRO", 7),
    "yield":            ("MACRO", 6),
    "bond":             ("MACRO", 6),

    # Crypto
    "bitcoin":          ("CRYPTO", 7),
    "ethereum":         ("CRYPTO", 7),
    "btc":              ("CRYPTO", 7),
    "eth":              ("CRYPTO", 7),
    "sec":              ("CRYPTO", 8),
    "etf":              ("CRYPTO", 9),
    "bitcoin etf":      ("CRYPTO", 10),
    "halving":          ("CRYPTO", 9),
    "whale":            ("CRYPTO", 6),
    "stablecoin":       ("CRYPTO", 6),
    "defi":             ("CRYPTO", 5),
    "on-chain":         ("CRYPTO", 6),
    "exchange hack":    ("CRYPTO", 9),
    "rug pull":         ("CRYPTO", 7),
    "binance":          ("CRYPTO", 7),
    "coinbase":         ("CRYPTO", 7),
    "tether":           ("CRYPTO", 7),

    # Geopolitical
    "war":              ("GEO", 9),
    "sanction":         ("GEO", 8),
    "tariff":           ("GEO", 8),
    "trade war":        ("GEO", 9),
    "geopolitical":     ("GEO", 7),
    "election":         ("GEO", 7),
    "crisis":           ("GEO", 8),
    "opec":             ("GEO", 8),
    "oil":              ("GEO", 6),
    "gold":             ("MACRO", 6),
    "safe haven":       ("GEO", 7),

    # Regulatory
    "regulation":       ("REGULATORY", 7),
    "regulatory":       ("REGULATORY", 7),
    "ban":              ("REGULATORY", 8),
    "legislation":      ("REGULATORY", 6),
    "compliance":       ("REGULATORY", 5),
}

# Low-value keywords to filter out noise
NOISE_KEYWORDS = {
    "sponsored", "advertisement", "subscribe", "sign up", "webinar",
    "opinion:", "editorial:", "podcast", "weekly recap", "roundup",
    "price prediction", "meme coin", "airdrop", "giveaway",
}


# ──────────────────────────────────────────────────────────────────
# NEWS BRAIN
# ──────────────────────────────────────────────────────────────────

class NewsBrain:
    """
    Real-time financial news collector and scorer.
    Fetches from multiple sources, deduplicates, scores by impact,
    and returns the top 3-5 market-moving events.
    """

    MAX_EVENTS = 50          # Max events to hold in memory
    TOP_N = 5                # Return top N events
    FETCH_INTERVAL = 300     # Fetch every 5 minutes
    DEDUPE_WINDOW_H = 6      # Deduplicate within 6 hours
    REQUEST_TIMEOUT = 15     # HTTP timeout in seconds

    def __init__(self):
        self._events: deque = deque(maxlen=self.MAX_EVENTS)
        self._seen_hashes: deque = deque(maxlen=500)
        self._last_fetch: float = 0
        self._session: Optional[aiohttp.ClientSession] = None
        self._calendar_cache: List[Dict] = []
        self._calendar_cache_time: float = 0
        log.info("NewsBrain initialized — multi-source financial news intelligence")

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=self.REQUEST_TIMEOUT),
                headers={
                    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                                  "AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                }
            )
        return self._session

    # ──────────────────────────────────────────────────────────────────
    # PUBLIC API
    # ──────────────────────────────────────────────────────────────────

    async def get_top_events(self, force_refresh: bool = False) -> List[Dict]:
        """
        Return top 3-5 highest-impact news events.
        Fetches fresh data if cache is stale or force_refresh=True.
        """
        now = time.time()
        if force_refresh or (now - self._last_fetch > self.FETCH_INTERVAL):
            await self.fetch_all()
            self._last_fetch = now

        # Sort by score descending, return top N
        sorted_events = sorted(self._events, key=lambda e: e.score, reverse=True)
        # Filter to only HIGH and MEDIUM impact
        filtered = [e for e in sorted_events if e.impact in ("HIGH", "MEDIUM")]
        top = filtered[:self.TOP_N] if filtered else sorted_events[:3]
        return [e.to_dict() for e in top]

    async def get_trading_context(self) -> str:
        """
        Returns a formatted string for injection into LLM prompts.
        """
        events = await self.get_top_events()
        if not events:
            return "NEWS: No significant market-moving events detected."

        lines = ["━━━ LIVE NEWS INTELLIGENCE ━━━"]
        for i, e in enumerate(events, 1):
            lines.append(
                f"  {i}. [{e['impact']}] [{e['category']}] {e['headline']}\n"
                f"     Source: {e['source']} | {e['time']}\n"
                f"     {e['summary']}"
            )
        return "\n".join(lines)

    # ──────────────────────────────────────────────────────────────────
    # FETCH ALL SOURCES
    # ──────────────────────────────────────────────────────────────────

    async def fetch_all(self):
        """Fetch from all news sources concurrently."""
        tasks = [
            self._fetch_forex_factory(),
            self._fetch_fxstreet_rss(),
            self._fetch_investing_rss(),
            self._fetch_coindesk_rss(),
            self._fetch_theblock_rss(),
            self._fetch_forexlive_rss(),
            self._fetch_reuters_rss(),
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        total_new = 0
        for result in results:
            if isinstance(result, Exception):
                log.debug("News fetch error: %s", result)
                continue
            if isinstance(result, list):
                for event in result:
                    if self._add_event(event):
                        total_new += 1

        log.info("NewsBrain: fetched %d new events (total cached: %d)",
                 total_new, len(self._events))

    # ──────────────────────────────────────────────────────────────────
    # SOURCE: FOREX FACTORY (Economic Calendar)
    # ──────────────────────────────────────────────────────────────────

    async def _fetch_forex_factory(self) -> List[NewsEvent]:
        """Fetch Forex Factory economic calendar via their JSON endpoint."""
        events = []
        try:
            now = datetime.now(timezone.utc)
            # FF calendar covers today and tomorrow
            url = f"https://nfs.faireconomy.media/ff_calendar_thisweek.json"
            session = await self._get_session()
            async with session.get(url) as resp:
                if resp.status != 200:
                    return events
                data = await resp.json(content_type=None)

            for item in data:
                impact_raw = item.get("impact", "").lower()
                if impact_raw not in ("high", "medium"):
                    continue

                title = item.get("title", "")
                country = item.get("country", "")
                date_str = item.get("date", "")
                forecast = item.get("forecast", "")
                previous = item.get("previous", "")

                # Only include today's and tomorrow's events
                try:
                    event_dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
                    if event_dt < now - timedelta(hours=2):
                        continue
                    if event_dt > now + timedelta(hours=36):
                        continue
                    time_str = event_dt.strftime("%Y-%m-%d %H:%M UTC")
                except Exception:
                    time_str = date_str

                impact = "HIGH" if impact_raw == "high" else "MEDIUM"
                summary_parts = [f"{country} economic data"]
                if forecast:
                    summary_parts.append(f"Forecast: {forecast}")
                if previous:
                    summary_parts.append(f"Previous: {previous}")

                category = self._classify_headline(title)

                events.append(NewsEvent(
                    headline=f"[{country}] {title}",
                    source="Forex Factory",
                    time=time_str,
                    category=category,
                    impact=impact,
                    summary=" | ".join(summary_parts),
                    score=self._score_headline(title, impact),
                ))

        except Exception as exc:
            log.debug("Forex Factory fetch error: %s", exc)

        return events

    # ──────────────────────────────────────────────────────────────────
    # RSS FEED PARSERS
    # ──────────────────────────────────────────────────────────────────

    async def _fetch_fxstreet_rss(self) -> List[NewsEvent]:
        return await self._parse_rss(
            "https://www.fxstreet.com/rss/news",
            "FXStreet",
        )

    async def _fetch_investing_rss(self) -> List[NewsEvent]:
        return await self._parse_rss(
            "https://www.investing.com/rss/news.rss",
            "Investing.com",
        )

    async def _fetch_coindesk_rss(self) -> List[NewsEvent]:
        return await self._parse_rss(
            "https://www.coindesk.com/arc/outboundfeeds/rss/",
            "CoinDesk",
        )

    async def _fetch_theblock_rss(self) -> List[NewsEvent]:
        return await self._parse_rss(
            "https://www.theblock.co/rss.xml",
            "The Block",
        )

    async def _fetch_forexlive_rss(self) -> List[NewsEvent]:
        return await self._parse_rss(
            "https://www.forexlive.com/feed",
            "ForexLive",
        )

    async def _fetch_reuters_rss(self) -> List[NewsEvent]:
        return await self._parse_rss(
            "https://www.reutersagency.com/feed/?taxonomy=best-sectors&post_type=best",
            "Reuters",
        )

    async def _parse_rss(self, url: str, source: str) -> List[NewsEvent]:
        """Generic RSS/XML parser — extracts titles, dates, descriptions."""
        events = []
        try:
            session = await self._get_session()
            async with session.get(url) as resp:
                if resp.status != 200:
                    return events
                text = await resp.text()

            # Lightweight XML parsing without lxml dependency
            items = re.findall(r"<item>(.*?)</item>", text, re.DOTALL)
            if not items:
                items = re.findall(r"<entry>(.*?)</entry>", text, re.DOTALL)

            for item_xml in items[:20]:  # Only process latest 20
                title = self._extract_xml_tag(item_xml, "title")
                pub_date = (self._extract_xml_tag(item_xml, "pubDate") or
                           self._extract_xml_tag(item_xml, "published") or
                           self._extract_xml_tag(item_xml, "updated") or "")
                description = (self._extract_xml_tag(item_xml, "description") or
                              self._extract_xml_tag(item_xml, "summary") or "")
                link = (self._extract_xml_tag(item_xml, "link") or
                       self._extract_xml_attr(item_xml, "link", "href") or "")

                if not title:
                    continue

                # Clean HTML from description
                description = re.sub(r"<[^>]+>", "", description).strip()
                description = description[:200] if description else ""

                # Filter noise
                if self._is_noise(title):
                    continue

                # Score and classify
                score = self._score_headline(title)
                if score < 3:
                    continue  # Skip low-relevance items

                category = self._classify_headline(title + " " + description)
                impact = self._score_to_impact(score)

                # Parse time
                time_str = self._parse_datetime(pub_date)

                events.append(NewsEvent(
                    headline=title.strip(),
                    source=source,
                    time=time_str,
                    category=category,
                    impact=impact,
                    summary=description[:150] if description else f"From {source}",
                    url=link,
                    score=score,
                ))

        except Exception as exc:
            log.debug("%s RSS fetch error: %s", source, exc)

        return events

    # ──────────────────────────────────────────────────────────────────
    # SCORING & CLASSIFICATION
    # ──────────────────────────────────────────────────────────────────

    def _score_headline(self, headline: str, preset_impact: str = None) -> float:
        """Score a headline by keyword matching. Higher = more important."""
        text = headline.lower()
        max_score = 0.0
        for keyword, (cat, weight) in HIGH_IMPACT_KEYWORDS.items():
            if keyword in text:
                max_score = max(max_score, weight)

        # Boost for preset impact (e.g., from Forex Factory)
        if preset_impact == "HIGH":
            max_score = max(max_score, 8)
        elif preset_impact == "MEDIUM":
            max_score = max(max_score, 5)

        return max_score

    def _classify_headline(self, text: str) -> str:
        """Classify a headline into a category."""
        text_lower = text.lower()
        best_cat = "MACRO"
        best_score = 0

        for keyword, (cat, weight) in HIGH_IMPACT_KEYWORDS.items():
            if keyword in text_lower and weight > best_score:
                best_cat = cat
                best_score = weight

        return best_cat

    def _score_to_impact(self, score: float) -> str:
        if score >= 8:
            return "HIGH"
        elif score >= 5:
            return "MEDIUM"
        return "LOW"

    def _is_noise(self, text: str) -> bool:
        """Check if headline is low-value noise."""
        text_lower = text.lower()
        return any(noise in text_lower for noise in NOISE_KEYWORDS)

    # ──────────────────────────────────────────────────────────────────
    # DEDUPLICATION
    # ──────────────────────────────────────────────────────────────────

    def _add_event(self, event: NewsEvent) -> bool:
        """Add event if not a duplicate. Returns True if added."""
        # Hash based on normalized headline
        normalized = re.sub(r"\s+", " ", event.headline.lower().strip())
        h = hashlib.md5(normalized.encode()).hexdigest()[:12]

        if h in self._seen_hashes:
            return False

        self._seen_hashes.append(h)
        self._events.append(event)
        return True

    # ──────────────────────────────────────────────────────────────────
    # XML HELPERS
    # ──────────────────────────────────────────────────────────────────

    @staticmethod
    def _extract_xml_tag(xml: str, tag: str) -> Optional[str]:
        """Extract text content from an XML tag."""
        # Handle CDATA
        pattern = rf"<{tag}[^>]*>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</{tag}>"
        match = re.search(pattern, xml, re.DOTALL)
        if match:
            return match.group(1).strip()
        return None

    @staticmethod
    def _extract_xml_attr(xml: str, tag: str, attr: str) -> Optional[str]:
        """Extract attribute value from a self-closing XML tag."""
        pattern = rf'<{tag}[^>]*{attr}="([^"]*)"'
        match = re.search(pattern, xml)
        return match.group(1) if match else None

    @staticmethod
    def _parse_datetime(date_str: str) -> str:
        """Parse various date formats into consistent UTC string."""
        if not date_str:
            return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

        for fmt in (
            "%a, %d %b %Y %H:%M:%S %z",      # RFC 2822
            "%a, %d %b %Y %H:%M:%S %Z",
            "%Y-%m-%dT%H:%M:%S%z",             # ISO 8601
            "%Y-%m-%dT%H:%M:%SZ",
            "%Y-%m-%d %H:%M:%S",
        ):
            try:
                dt = datetime.strptime(date_str.strip(), fmt)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt.strftime("%Y-%m-%d %H:%M UTC")
            except ValueError:
                continue

        return date_str[:25]

    # ──────────────────────────────────────────────────────────────────
    # CLEANUP
    # ──────────────────────────────────────────────────────────────────

    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()
