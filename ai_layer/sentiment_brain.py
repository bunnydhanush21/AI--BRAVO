import logging
from collections import defaultdict
from typing import Dict, Any

log = logging.getLogger("SentimentBrain")

class SentimentBrain:
    """
    Aggregates unstructured knowledge, sentiment, and signals from Telegram
    into a structured 'Consensus' that ATLAS can read when making its own trades.
    """

    def __init__(self, db_repo=None):
        self.db_repo = db_repo
        
        # Internal state tracking recent sentiment
        self.active_sentiment = defaultdict(lambda: {"BUY": 0, "SELL": 0, "TOTAL": 0, "notes": []})

    def process_telegram_intel(self, parsed_data: Dict[str, Any], raw_text: str):
        """
        Takes parsed JSON from the LLM signal parser and stores it 
        as market sentiment rather than executing it.
        """
        asset = parsed_data.get("asset")
        if not asset or asset == "UNKNOWN":
            return
            
        direction = parsed_data.get("direction", "").upper()
        if direction not in ["BUY", "SELL"]:
            return
            
        self.active_sentiment[asset][direction] += 1
        self.active_sentiment[asset]["TOTAL"] += 1
        
        rationale = parsed_data.get("rationale")
        if rationale:
            self.active_sentiment[asset]["notes"].append(rationale)
            
            # Keep notes short (last 5)
            if len(self.active_sentiment[asset]["notes"]) > 5:
                self.active_sentiment[asset]["notes"].pop(0)

        log.info(f"🧠 Intelligence gathered on {asset} -> Sentiment shifts {direction}")

    def get_consensus(self, asset: str) -> str:
        """
        Formats the current sentiment into a string for the ATLAS prompt.
        """
        data = self.active_sentiment.get(asset)
        if not data or data["TOTAL"] == 0:
            return "No recent Telegram consensus or intelligence available for this asset."
            
        buy_pct = (data["BUY"] / data["TOTAL"]) * 100
        sell_pct = (data["SELL"] / data["TOTAL"]) * 100
        
        if buy_pct > 65:
            bias = "STRONGLY BULLISH"
        elif sell_pct > 65:
            bias = "STRONGLY BEARISH"
        else:
            bias = "MIXED / NEUTRAL"
            
        report = f"Retail & EA Telegram Consensus for {asset} is {bias}.\n"
        report += f"Recent mentions: {data['TOTAL']}. Buy Bias: {buy_pct:.0f}%, Sell Bias: {sell_pct:.0f}%.\n"
        
        if data["notes"]:
            report += "Recent human/EA rationales observed:\n"
            for note in data["notes"]:
                report += f"- {note}\n"
                
        return report

    def clear_stale_sentiment(self):
        """Clears old sentiment (e.g., called at the end of the day or every few hours)."""
        self.active_sentiment.clear()
        log.info("🧹 Sentiment Brain cache cleared.")
