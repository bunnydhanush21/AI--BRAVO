"""
AI Bravo — Macro Brain (Phase 3.5: McKinsey-Style Institutional Scaffold)
Monitors high-impact economic calendar events from free public APIs
and enriches with FRED economic data to provide provenance-tagged
macroeconomic intelligence.
"""

import asyncio
import logging
import os
import time
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any

import aiohttp
from ai.base_agent import BaseSubAgent

log = logging.getLogger("MacroBrain")

_FX_STREET_CAL = "https://calendar-api.fxstreet.com/en/api/v1/eventDates"

# FRED Series IDs for free API access
_FRED_SERIES = {
    "fed_funds_rate": "FEDFUNDS",
    "us_10y_yield": "DGS10",
    "us_2y_yield": "DGS2",
    "us_cpi_yoy": "CPIAUCSL",
    "us_pce": "PCEPI",
    "us_unemployment": "UNRATE",
    "us_gdp_growth": "A191RL1Q225SBEA",
    "dxy_proxy": "DTWEXBGS",  # Trade-weighted USD index (broad)
    "us_ism_pmi": "MANEMP",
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


class MacroEvent:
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
            "source": self.source,
        }


class MacroBrain(BaseSubAgent):
    """
    Macroeconomic Calendar Brain — McKinsey-style institutional scaffold.
    Inherits 5-part sub-agent loop from BaseSubAgent.
    Enriched with FRED data and provenance-tagged outputs.
    """
    NEWS_BLACKOUT_MINUTES = 15  # No trading window before high-impact events

    def __init__(self, atlas_agent=None):
        super().__init__(name="macro", atlas_agent=atlas_agent)
        self._cache: list = []
        self._cache_ts: float = 0
        self._cache_ttl: float = 300.0  # 5 minute cache
        self._fred_cache: Dict[str, Any] = {}
        self._fred_cache_ts: float = 0
        self._fred_cache_ttl: float = 3600.0  # 1 hour cache for FRED data
        self._fred_api_key = os.getenv("FRED_API_KEY", "")
        log.info("🧠 MacroBrain sub-agent initialized (McKinsey scaffold).")

    # ── FRED Economic Data ──────────────────────────────────────────

    async def _fetch_fred_series(self, series_id: str) -> Dict[str, Any]:
        """Fetch latest observation from FRED API."""
        if not self._fred_api_key:
            return {"value": None, "source": "fred", "available": False, "reason": "FRED_API_KEY not set"}

        try:
            url = (
                f"https://api.stlouisfed.org/fred/series/observations"
                f"?series_id={series_id}&api_key={self._fred_api_key}"
                f"&sort_order=desc&limit=1&file_type=json"
            )
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as session:
                async with session.get(url) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        observations = data.get("observations", [])
                        if observations:
                            obs = observations[0]
                            val = obs.get("value", ".")
                            return {
                                "value": float(val) if val != "." else None,
                                "date": obs.get("date", ""),
                                "source": "fred",
                                "series_id": series_id,
                                "available": val != ".",
                                "timestamp": datetime.now(timezone.utc).isoformat(),
                            }
        except Exception as exc:
            log.debug("FRED fetch failed for %s: %s", series_id, exc)

        return {"value": None, "source": "fred", "series_id": series_id, "available": False}

    async def _fetch_all_fred_data(self) -> Dict[str, Any]:
        """Fetch all FRED series with caching."""
        now = time.time()
        if self._fred_cache and (now - self._fred_cache_ts) < self._fred_cache_ttl:
            return self._fred_cache

        results = {}
        tasks = []
        field_names = []
        for field_name, series_id in _FRED_SERIES.items():
            field_names.append(field_name)
            tasks.append(self._fetch_fred_series(series_id))

        fetched = await asyncio.gather(*tasks, return_exceptions=True)
        for name, result in zip(field_names, fetched):
            if isinstance(result, Exception):
                results[name] = {"value": None, "source": "fred", "available": False, "error": str(result)}
            else:
                results[name] = result

        self._fred_cache = results
        self._fred_cache_ts = now
        return results

    # ── Calendar Data ───────────────────────────────────────────────

    async def _fetch_fxstreet_calendar(self) -> list[MacroEvent]:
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

                            if -30 < time_until < 1440:
                                volatility = item.get("volatilityExpected", 0)
                                impact = "HIGH" if volatility >= 3 else ("MEDIUM" if volatility >= 2 else "LOW")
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
        now = datetime.now(timezone.utc)
        events = []
        for template in _HIGH_IMPACT_EVENTS:
            event_today = now.replace(hour=template["hour"], minute=template["min"], second=0, microsecond=0)
            time_until = (event_today - now).total_seconds() / 60.0
            if -30 <= time_until <= 60:
                events.append(MacroEvent(
                    name=template["name"],
                    impact="HIGH",
                    time_until_min=time_until,
                    source="static_schedule",
                ))
        return events

    # ── Perceive (Phase 3.5 Enhanced) ───────────────────────────────

    async def perceive(self, **kwargs) -> Dict[str, Any]:
        """
        1. Perceive: typed snapshot with per-field provenance + timestamps.
        Phase 3.5: Enriched with FRED economic data.
        """
        now = time.time()
        if self._cache and (now - self._cache_ts) < self._cache_ttl:
            events_dict = [e.to_dict() for e in self._cache]
        else:
            events = await self._fetch_fxstreet_calendar()
            static = self._get_static_schedule()
            seen_names = {e.name for e in events}
            for s in static:
                if s.name not in seen_names:
                    events.append(s)

            events.sort(key=lambda e: e.time_until_min)
            events = [e for e in events if e.impact in ("HIGH", "MEDIUM")]

            self._cache = events
            self._cache_ts = now
            events_dict = [e.to_dict() for e in events]

        # Check blackout
        blackout, blackout_msg = self.is_in_blackout()

        # Fetch FRED economic data (provenance-tagged)
        fred_data = await self._fetch_all_fred_data()

        # Compute data quality metrics
        available_count = sum(1 for v in fred_data.values() if v.get("available", False))
        total_fields = len(fred_data)

        # Derive yield curve signal
        yield_curve_signal = "unavailable"
        us_10y = fred_data.get("us_10y_yield", {})
        us_2y = fred_data.get("us_2y_yield", {})
        if us_10y.get("available") and us_2y.get("available"):
            spread = us_10y["value"] - us_2y["value"]
            if spread < 0:
                yield_curve_signal = "inverted_recession_risk"
            elif spread < 0.5:
                yield_curve_signal = "flat_caution"
            else:
                yield_curve_signal = "normal_growth"

        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "upcoming_events": events_dict,
            "blackout_active": blackout,
            "blackout_msg": blackout_msg,
            "economic_data": fred_data,
            "yield_curve_signal": yield_curve_signal,
            "data_quality": {
                "available_fields": available_count,
                "total_fields": total_fields,
                "degraded": available_count < (total_fields * 0.6),
            },
        }

    def is_in_blackout(self) -> tuple[bool, str]:
        static = self._get_static_schedule()
        for event in static:
            if 0 < event.time_until_min <= self.NEWS_BLACKOUT_MINUTES:
                return True, f"News blackout: {event.name} in {event.time_until_min:.0f} min"
        return False, ""

    # Legacy method wrapper to prevent breaking other things
    async def get_macro_context(self) -> str:
        snapshot = await self.perceive()
        events = snapshot.get("upcoming_events", [])
        fred = snapshot.get("economic_data", {})
        data_quality = snapshot.get("data_quality", {})

        parts = []

        # FRED summary section
        fred_parts = []
        rate = fred.get("fed_funds_rate", {})
        if rate.get("available"):
            fred_parts.append(f"Fed Funds Rate: {rate['value']}% (src: FRED, date: {rate.get('date', 'N/A')})")
        us_10y = fred.get("us_10y_yield", {})
        if us_10y.get("available"):
            fred_parts.append(f"US 10Y Yield: {us_10y['value']}% (src: FRED)")
        unemp = fred.get("us_unemployment", {})
        if unemp.get("available"):
            fred_parts.append(f"Unemployment: {unemp['value']}% (src: FRED)")

        yc = snapshot.get("yield_curve_signal", "unavailable")
        if yc != "unavailable":
            fred_parts.append(f"Yield Curve: {yc}")

        if fred_parts:
            parts.append("[MACRO ECONOMIC DATA]\n" + "\n".join(f"  • {fp}" for fp in fred_parts))

        if data_quality.get("degraded"):
            parts.append(
                f"  ⚠️ Data quality degraded: {data_quality['available_fields']}/{data_quality['total_fields']} fields available"
            )

        # Events section
        if not events:
            parts.append("[MACRO] No high-impact economic events imminent in the next 24h.")
        else:
            imminent = [e for e in events if 0 < e.get("time_until_minutes", 999) <= 30]
            upcoming = [e for e in events if e.get("time_until_minutes", 0) > 30]

            if imminent:
                parts.append("[MACRO ALERT] ⚠️ HIGH-IMPACT events IMMINENT:")
                for e in imminent:
                    parts.append(
                        f"  • {e['event']} ({e['country']}) in {e['time_until_minutes']:.0f} min "
                        f"| Impact: {e['impact']} | Source: {e.get('source', 'unknown')}"
                    )
                parts.append("  → REDUCE POSITION SIZE or AVOID NEW ENTRIES during this window.")
            elif upcoming:
                parts.append("[MACRO] Upcoming high-impact events today:")
                for e in upcoming[:5]:
                    parts.append(f"  • {e['event']} ({e['country']}) in {e['time_until_minutes']:.0f} min")

        return "\n".join(parts)
