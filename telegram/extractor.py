import os
import json
import time
import sqlite3
import logging
from dotenv import load_dotenv
from telegram.db import TelegramDB
from google import genai

load_dotenv()
log = logging.getLogger("TeleExtractor")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [Extractor] %(message)s")

PROMPT = """
You are a highly advanced NLP trade signal extractor. 
Analyze the following Telegram message (and optionally attached chart image) and determine if it contains a trading signal or a trade modification command.

Extract these exact fields in JSON:
{
    "is_signal": boolean,
    "signal_type": "ENTRY", "MODIFY_SL", or "CLOSE_PARTIAL" (string),
    "action": "BUY" or "SELL" (string, null if not a signal),
    "asset": "ticker symbol like XAUUSD, BTCUSD, EURUSD" (string, null if unknown),
    "entry_price": float (null if market execution or not provided),
    "sl": float (exact stop loss price, null if not provided),
    "tp": float (Take profit 1 price, null if not provided),
    "tp2": float (Take profit 2 price, null if not provided),
    "tp3": float (Take profit 3 price, null if not provided),
    "ticket": int (ticket ID if provided for modification, else null),
    "risk": float (e.g. 0.01 for 1% risk, null if not provided)
}

Message:
"{message}"
"""

class TelegramExtractor:
    def __init__(self):
        self.db = TelegramDB()
        self.api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError("Google API key missing")
        self.client = genai.Client(api_key=self.api_key)

    def get_unprocessed_messages(self, limit=50):
        with sqlite3.connect(self.db.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute('''
                SELECT m.* FROM messages m
                LEFT JOIN signals s ON m.message_id = s.message_id AND m.chat_id = s.chat_id
                WHERE s.id IS NULL
                ORDER BY m.timestamp ASC
                LIMIT ?
            ''', (limit,))
            return [dict(row) for row in cursor.fetchall()]

    def extract_signal(self, content: str, image_path: str = None):
        if not content and not image_path:
            return None
            
        try:
            contents = [PROMPT.replace("{message}", content)]
            
            # Append image if present (Multimodal)
            if image_path and os.path.exists(image_path):
                try:
                    img = self.client.files.upload(file=image_path)
                    contents.append(img)
                except Exception as e:
                    log.warning(f"Failed to upload image {image_path} to Gemini: {e}")

            response = self.client.models.generate_content(
                model="gemini-1.5-flash",
                contents=contents,
                config=genai.types.GenerateContentConfig(
                    temperature=0.0,
                    response_mime_type="application/json"
                )
            )
            data = json.loads(response.text)
            if data.get("is_signal"):
                return data
        except Exception as e:
            log.error(f"LLM Extraction failed: {e}")
        return None

    def run_cycle(self):
        messages = self.get_unprocessed_messages()
        if not messages:
            return
            
        log.info(f"Processing {len(messages)} messages for signals...")
        for msg in messages:
            extracted = self.extract_signal(msg["content"], msg.get("image_path"))
            if extracted:
                log.info(f"Found signal in message {msg['message_id']}!")
                # 1. Run Conviction Engine for Aggressive Growth Mode
                from ai.conviction_engine import ConvictionEngine
                tqi_engine = ConvictionEngine()
                
                # Setup base signal payload for TQI
                tqi_payload = {
                    "asset": extracted.get("asset"),
                    "confidence": 0.8, # Base starting confidence for VIP Telegram signals
                    "momentum_score": 75, # Placeholder until full market data merged
                    "trend_alignment": 80,
                    "liquidity_score": 85
                }
                
                tqi_score = tqi_engine.calculate_tqi(tqi_payload)

                self.db.save_signal({
                    "message_id": msg["message_id"],
                    "chat_id": msg["chat_id"],
                    "timestamp": msg["timestamp"],
                    "asset": extracted.get("asset"),
                    "action": extracted.get("action"),
                    "signal_type": extracted.get("signal_type", "ENTRY"),
                    "entry_price": extracted.get("entry_price"),
                    "sl": extracted.get("sl"),
                    "tp": extracted.get("tp"),
                    "tp2": extracted.get("tp2"),
                    "tp3": extracted.get("tp3"),
                    "ticket": extracted.get("ticket"),
                    "confidence_score": 0.8,
                    "ai_rating": tqi_score,
                    "status": "PENDING_REVIEW"
                })
            else:
                # Insert a dummy signal entry with status 'NOT_A_SIGNAL' to prevent re-processing
                self.db.save_signal({
                    "message_id": msg["message_id"],
                    "chat_id": msg["chat_id"],
                    "timestamp": msg["timestamp"],
                    "status": "NOT_A_SIGNAL"
                })

    def start_loop(self, interval=10):
        log.info("Starting Telegram Extractor Background Service...")
        while True:
            try:
                self.run_cycle()
            except Exception as e:
                log.error(f"Error in extractor loop: {e}")
            time.sleep(interval)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", type=str, help="Test a single message")
    args = parser.parse_args()
    
    extractor = TelegramExtractor()
    if args.test:
        print(json.dumps(extractor.extract_signal(args.test), indent=2))
    else:
        extractor.start_loop()
