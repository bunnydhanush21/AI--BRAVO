import asyncio
import logging

class MacroBrain:
    """
    Macroeconomic Calendar Brain.
    Monitors high-impact global news events (CPI, NFP, FOMC) to
    exploit pre-positioning and volatility expansions.
    """
    def __init__(self):
        logging.info("🧠 MacroBrain initialized.")

    async def get_upcoming_events(self) -> list:
        """Mock fetching upcoming macroeconomic events."""
        # In production, hit an economic calendar API like ForexFactory
        return [
            {
                "event": "US Core CPI m/m",
                "time_until_minutes": 15,
                "impact": "HIGH",
                "forecast": "0.3%",
                "previous": "0.4%"
            }
        ]

    async def get_macro_context(self) -> str:
        """Returns a formatted string summary for the LLM."""
        events = await self.get_upcoming_events()
        if not events:
            return "[MACRO] No high-impact events imminent."

        context = "[MACRO ALERT] High-Impact events approaching:\\n"
        for e in events:
            context += f"- {e['event']} in {e['time_until_minutes']} mins (Impact: {e['impact']}). Forecast: {e['forecast']}, Prev: {e['previous']}\\n"
        return context
