import os
import logging
import asyncio
import hashlib
from typing import Optional

try:
    from telethon import TelegramClient, events
    TELETHON_AVAILABLE = True
except ImportError:
    TELETHON_AVAILABLE = False

from infrastructure.database.signal_repo import SignalRepository
from use_cases.signal_parser import SignalParser

log = logging.getLogger("TelegramListener")

class TelegramSignalListener:
    """
    Subscribes to Telegram channels, filters spam/duplicates, 
    parses signals via LLM, and stores them in SQLite.
    """

    def __init__(self, sentiment_brain=None):
        self.sentiment_brain = sentiment_brain
        
        self.repo = SignalRepository()
        self.parser = SignalParser()
        
        self.api_id = os.getenv("TELEGRAM_API_ID")
        self.api_hash = os.getenv("TELEGRAM_API_HASH")
        
        if TELETHON_AVAILABLE and self.api_id and self.api_hash:
            self.client = TelegramClient('bravo_signal_copier', int(self.api_id), self.api_hash)
        else:
            self.client = None
            log.warning("Telethon missing or credentials not set. Telegram listener disabled.")

    def _hash_message(self, text: str) -> str:
        """Creates a stable hash to detect exact duplicates."""
        return hashlib.md5(text.strip().lower().encode('utf-8')).hexdigest()

    async def _handle_message(self, event):
        text = event.raw_text
        if not text:
            return
            
        msg_hash = self._hash_message(text)
        
        # 1. Duplicate Detection
        if self.repo.is_duplicate(msg_hash):
            log.debug("Duplicate signal detected. Ignoring.")
            return

        # 2. Parsing (Spam filter built into the LLM parser)
        log.info(f"New message received, passing to AI parser...")
        parsed = await self.parser.parse(text)
        
        # 3. Storage
        self.repo.store_signal(text, msg_hash, parsed)
        
        if parsed:
            log.info(f"✅ Valid Signal Parsed: {parsed['direction']} {parsed['asset']} (Conf: {parsed.get('confidence')})")
            
            if self.sentiment_brain:
                log.info("Aggregating signal into Sentiment Knowledge Base...")
                self.sentiment_brain.process_telegram_intel(parsed, text)
            else:
                log.warning("Sentiment Brain not connected.")

    async def start(self):
        """Starts the Telegram listener in the background."""
        if not self.client:
            log.error("Cannot start Telegram listener (missing creds).")
            return
            
        @self.client.on(events.NewMessage)
        async def handler(event):
            await self._handle_message(event)

        await self.client.start()
        log.info("📡 Telegram Signal Listener active.")
        
        # Run until disconnected
        await self.client.run_until_disconnected()

async def run_standalone():
    """For testing the listener directly."""
    from dotenv import load_dotenv
    load_dotenv()
    listener = TelegramSignalListener()
    await listener.start()

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_standalone())
