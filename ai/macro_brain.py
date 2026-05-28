"""
AI Bravo — Macro Brain
Monitors high-impact economic calendar events from free public APIs
to detect upcoming volatility catalysts (CPI, NFP, FOMC, etc.).
"""

import asyncio
import logging
import time
from datetime import datetime, timezone, timedelta
from typing import Optional

import aiohttp

log = logging.getLogger("MacroBrain")

# Free economic calendar endpoints
_NAGER_HOLIDAYS_URL = "https://date.nager.at/api/v3/NextPublicHolidays/US"
_TRADING_ECONOMICS_CAL = "https://tradingeconomics.com/calendar"  # For reference only
_FX_STREET_CAL = "https://calendar-api.fxstreet.com/en/api/v1/eventDates"


class MacroEvent:
    """A single macro economic event."""

    def __init__(self, name: str, impact: str, time_until_min: float,
                 forecast: str = "", previous: str = "", actual: str = "",
                 country: str = "US", source: str = ""):
        self.name = name
        self.impact = impact  # "HIGH", "MEDIUM", "LOW"
        self.time_until_min = time_until_min
        self.forecast = forecast
        self.previous = previous
        self.actual = actual
        self.country = country
        self.source = source

    def to_dict(self) -> dict:
        return {
            "event": self.name,
            "impact": self.impact,
            "time_until_minutes": round(self.time_until_min, 1),
            "forecast": self.forecast,
            "previous": self.previous,
            "actual": self.actual,
            "country": self.country,
        }


# Known high-impact recurring events (session-aware static schedule)
_HIGH_IMPACT_EVENTS = [
    {"name": "US Non-Farm Payrolls (NFP)", "day": 4, "hour": 13, "min": 30, "week": "first_friday"},
    {"name": "US Core CPI m/m", "day": None, "hour": 13, "min": 30},
    {"name": "FOMC Rate Decision", "day": None, "hour": 19, "min": 0},
    {"name": "US GDP q/q", "day": None, "hour": 13, "min": 30},
    {"name": "US Retail Sales m/m", "day": None, "hour": 13, "min": 30},
    {"name": "US ISM Manufacturing PMI", "day": None, "hour": 15, "min": 0},
    {"name": "ECB Rate Decision", "day": None, "hour": 13, "min": 15},
    {"name": "UK CPI y/y", "day": None, "hour": 7, "min": 0},
]


class MacroBrain:
    """
    Macroeconomic Calendar Brain.
    Monitors high-impact global news events to detect upcoming
    volatility catalysts and pre-position opportunities.
    """

    NEWS_BLACKOUT_MINUTES = 15  # No trading window before high-impact events

    def __init__(self):
        self._cache: list = []
        self._cache_ts: float = 0
        self._cache_ttl: float = 300.0  # 5 minute cache
        log.info("🧠 MacroBrain initialized (live mode).")

    async def _fetch_fxstreet_calendar(self) -> list[MacroEvent]:
        """Attempt to fetch from FXStreet free calendar API."""
        events = []
        try:
            now = datetime.now(timezone.utc)
            start = now.strftime("%Y-%m-%dT00:00:00Z")
            end = (now + timedelta(days=1)).strftime("%Y-%m-%dT23:59:59Z")

            url = f"{_FX_STREET_CAL}/{start}/{end}"
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
                async with session.get(url) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        for item in data:
                            event_time = datetime.fromisoformat(
                                item.get("dateUtc", "").replace("Z", "+00:00")
                            )
                            time_until = (event_time - now).total_seconds() / 60.0

                            # Only care about upcoming events (next 24h)
                            if -30 < time_until < 1440:
                                volatility = item.get("volatilityExpected", 0)
                                impact = "HIGH" if volatility >= 3 else (
                                    "MEDIUM" if volatility >= 2 else "LOW"
                                )
                                events.append(MacroEvent(
                                    name=item.get("name", "Unknown"),
                                    impact=impact,
                                    time_until_min=time_until,
                                    forecast=str(item.get("consensus", "")),
                                    previous=str(item.get("previous", "")),
                                    actual=str(item.get("actual", "")),
                                    country=item.get("countryCode", "US"),
                                    source="fxstreet",
                                ))
        except Exception as exc:
            log.debug("FXStreet calendar fetch failed: %s", exc)
        return events

    def _get_static_schedule(self) -> list[MacroEvent]:
        """
        Generate known high-impact event proximity warnings from a static schedule.
        This is the fallback when external APIs are unavailable.
        """
        now = datetime.now(timezone.utc)
        events = []

        # Check if we're near any known high-impact time windows
        for template in _HIGH_IMPACT_EVENTS:
            event_today = now.replace(
                hour=template["hour"], minute=template["min"], second=0, microsecond=0
            )
            time_until = (event_today - now).total_seconds() / 60.0

            # Only include if within ±60 minutes
            if -30 <= time_until <= 60:
                events.append(MacroEvent(
                    name=template["name"],
                    impact="HIGH",
                    time_until_min=time_until,
                    source="static_schedule",
                ))

        return events

    async def get_upcoming_events(self) -> list[dict]:
        """Fetch upcoming macro events with caching."""
        now = time.time()
        if self._cache and (now - self._cache_ts) < self._cache_ttl:
            return [e.to_dict() for e in self._cache]

        # Try live API first
        events = await self._fetch_fxstreet_calendar()

        # Merge with static schedule for redundancy
        static = self._get_static_schedule()
        seen_names = {e.name for e in events}
        for s in static:
            if s.name not in seen_names:
                events.append(s)

        # Sort by time until event
        events.sort(key=lambda e: e.time_until_min)

        # Filter to HIGH/MEDIUM only
        events = [e for e in events if e.impact in ("HIGH", "MEDIUM")]

        self._cache = events
        self._cache_ts = now
        return [e.to_dict() for e in events]

    def is_in_blackout(self) -> tuple[bool, str]:
        """Check if we're within a news blackout window."""
        static = self._get_static_schedule()
        for event in static:
            if 0 < event.time_until_min <= self.NEWS_BLACKOUT_MINUTES:
                return True, f"News blackout: {event.name} in {event.time_until_min:.0f} min"
        return False, ""

    async def get_macro_context(self) -> str:
        """Returns a formatted string summary for the ATLAS LLM."""
        events = await self.get_upcoming_events()

        if not events:
            return "[MACRO] No high-impact economic events imminent in the next 24h."

        # Check for imminent events (< 30 min)
        imminent = [e for e in events if 0 < e.get("time_until_minutes", 999) <= 30]
        upcoming = [e for e in events if e.get("time_until_minutes", 0) > 30]

        parts = []
        if imminent:
            parts.append("[MACRO ALERT] ⚠️ HIGH-IMPACT events IMMINENT:")
            for e in imminent:
                parts.append(
                    f"  • {e['event']} ({e['country']}) in {e['time_until_minutes']:.0f} min "
                    f"| Impact: {e['impact']}"
                    + (f" | Forecast: {e['forecast']}, Prev: {e['previous']}" if e.get("forecast") else "")
                )
            parts.append("  → REDUCE POSITION SIZE or AVOID NEW ENTRIES during this window.")
        elif upcoming:
            parts.append("[MACRO] Upcoming high-impact events today:")
            for e in upcoming[:5]:  # Top 5
                parts.append(
                    f"  • {e['event']} ({e['country']}) in {e['time_until_minutes']:.0f} min"
                )

        return "\n".join(parts)
