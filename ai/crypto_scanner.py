import requests
import logging
from typing import Dict, Any

class CryptoScanner:
    """
    Fetches global crypto behavioral metrics and sentiment 
    using the free CoinGecko API.
    """

    def __init__(self):
        self.base_url = "https://api.coingecko.com/api/v3"

    def get_global_metrics(self) -> Dict[str, Any]:
        """Fetch global market cap, volume, and BTC dominance."""
        try:
            url = f"{self.base_url}/global"
            response = requests.get(url, timeout=5)
            response.raise_for_status()
            data = response.json()["data"]

            return {
                "total_market_cap_usd": data["total_market_cap"]["usd"],
                "total_volume_usd": data["total_volume"]["usd"],
                "btc_dominance": data["market_cap_percentage"]["btc"],
                "market_cap_change_percentage_24h": data["market_cap_change_percentage_24h_usd"]
            }
        except Exception as e:
            logging.error(f"CoinGecko global metrics fetch failed: {e}")
            return {}

    def get_trending_coins(self) -> list:
        """Fetch top 7 trending coins to gauge retail sentiment."""
        try:
            url = f"{self.base_url}/search/trending"
            response = requests.get(url, timeout=5)
            response.raise_for_status()
            coins = response.json()["coins"]
            
            return [coin["item"]["symbol"] for coin in coins[:7]]
        except Exception as e:
            logging.error(f"CoinGecko trending fetch failed: {e}")
            return []

    def get_crypto_sentiment_report(self) -> str:
        """Synthesize metrics into a readable string for the LLM."""
        metrics = self.get_global_metrics()
        trending = self.get_trending_coins()

        if not metrics:
            return "Crypto behavioral metrics currently unavailable."

        sentiment = "BULLISH (Risk-On)" if metrics.get("market_cap_change_percentage_24h", 0) > 0 else "BEARISH (Risk-Off)"
        
        report = (
            f"CRYPTO MARKET BEHAVIOR ({sentiment}):\n"
            f"- 24h Global Market Cap Change: {metrics.get('market_cap_change_percentage_24h', 0):.2f}%\n"
            f"- BTC Dominance: {metrics.get('btc_dominance', 0):.2f}%\n"
            f"- Trending Retail Coins: {', '.join(trending) if trending else 'None'}\n"
        )
        return report
