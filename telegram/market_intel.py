import sqlite3
import time
import json
import logging
from datetime import datetime, timedelta
from telegram.db import TelegramDB
from google import genai
import os

log = logging.getLogger("TeleIntel")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [MarketIntel] %(message)s")

class TelegramMarketIntel:
    def __init__(self):
        self.db = TelegramDB()
        self.api_key = os.getenv("GOOGLE_API_KEY")
        self.client = genai.Client(api_key=self.api_key)

    def get_recent_messages_text(self, hours=24):
        cutoff = (datetime.utcnow() - timedelta(hours=hours)).isoformat()
        with sqlite3.connect(self.db.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT content FROM messages 
                WHERE timestamp > ? AND content != ''
            ''', (cutoff,))
            rows = cursor.fetchall()
            return [r[0] for r in rows]

    def generate_intel(self):
        messages = self.get_recent_messages_text(hours=24)
        if not messages:
            log.info("No messages in the last 24h to analyze.")
            return None

        # Take a sample if there are too many messages (max 500 to save tokens)
        sample = messages[-500:] if len(messages) > 500 else messages
        text_corpus = "\n---\n".join(sample)

        prompt = f"""
You are an expert market intelligence analyst. Read the following recent Telegram messages from various trading groups.
Analyze the overall sentiment, trader consensus, top discussed assets, and dominant narratives.

Return your analysis strictly in JSON format:
{{
    "top_assets": ["BTC", "GOLD", "EURUSD"],
    "overall_sentiment": "BULLISH", // or BEARISH, NEUTRAL, MIXED
    "fear_greed_score": 65, // 0 to 100
    "narratives": [
        "Strong community bias toward long positions on Gold due to inflation fears",
        "BTC breakout incoming consensus among multiple groups"
    ],
    "bullish_ratio": 70, // percentage
    "ai_summary": "A 2-3 sentence executive summary of the Telegram chat consensus."
}}

Message Data:
{text_corpus}
"""
        try:
            response = self.client.models.generate_content(
                model="gemini-2.5-pro",
                contents=prompt,
                config=genai.types.GenerateContentConfig(
                    temperature=0.3,
                    response_mime_type="application/json"
                )
            )
            data = json.loads(response.text)
            
            # Save the intel to a file so the dashboard can read it
            os.makedirs('data/db', exist_ok=True)
            with open('data/db/telegram_intel_latest.json', 'w') as f:
                json.dump(data, f, indent=2)
            
            log.info("Generated new Market Intel successfully.")
            return data
            
        except Exception as e:
            log.error(f"Failed to generate market intel: {e}")
            return None

    def start_loop(self, interval=3600):
        log.info(f"Starting Telegram Market Intel Generator (runs every {interval}s)...")
        while True:
            self.generate_intel()
            time.sleep(interval)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    
    intel = TelegramMarketIntel()
    if args.once:
        intel.generate_intel()
    else:
        intel.start_loop()
