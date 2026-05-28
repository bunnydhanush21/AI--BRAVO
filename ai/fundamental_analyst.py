import os
import requests
import logging
from typing import Dict, Any

class FundamentalAnalyst:
    """
    Company Data Chat and Filings Q&A substitute using AlphaVantage free tier.
    Fetches fundamental scores and sentiment to feed to Claude.
    """

    def __init__(self):
        self.api_key = os.getenv("ALPHAVANTAGE_API_KEY", "demo")
        self.base_url = "https://www.alphavantage.co/query"

    def get_company_overview(self, symbol: str) -> Dict[str, Any]:
        """Fetch basic KPIs like P/E, EPS, EBITDA, 52W High/Low."""
        if not self.api_key or self.api_key == "demo":
            return {}

        # Strip any forex/crypto formatting to get pure ticker if applicable
        clean_symbol = symbol.split('_')[0] if '_' in symbol else symbol

        try:
            params = {
                "function": "OVERVIEW",
                "symbol": clean_symbol,
                "apikey": self.api_key
            }
            response = requests.get(self.base_url, params=params, timeout=5)
            response.raise_for_status()
            data = response.json()
            
            if "Symbol" not in data:
                return {} # Not a stock, or limit reached

            return {
                "Sector": data.get("Sector"),
                "PE_Ratio": data.get("PERatio"),
                "EPS": data.get("EPS"),
                "DividendYield": data.get("DividendYield"),
                "52WeekHigh": data.get("52WeekHigh"),
                "52WeekLow": data.get("52WeekLow"),
                "AnalystTargetPrice": data.get("AnalystTargetPrice")
            }
        except Exception as e:
            logging.error(f"Fundamental fetch failed for {symbol}: {e}")
            return {}

    def get_fundamental_report(self, assets: list) -> str:
        """Synthesize fundamental KPIs into a readable string for the LLM."""
        report = "FUNDAMENTAL KPI OVERVIEW:\n"
        has_data = False
        for asset in assets:
            data = self.get_company_overview(asset)
            if data:
                has_data = True
                report += f"[{asset}] Sector: {data.get('Sector')} | P/E: {data.get('PE_Ratio')} | EPS: {data.get('EPS')} | Target Price: {data.get('AnalystTargetPrice')}\n"

        if not has_data:
            return ""

        return report + "\n"
