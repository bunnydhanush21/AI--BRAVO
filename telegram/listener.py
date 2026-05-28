import os
import re
import json
import asyncio
import logging
from datetime import datetime
from dotenv import load_dotenv

try:
    from telethon import TelegramClient, events
except ImportError:
    raise ImportError("Telethon is not installed. Please run pip install telethon")

from telegram.db import TelegramDB

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s [TeleListener] %(message)s")

class TelegramListener:
    def __init__(self, session_name='data/sessions/bravo_intel'):
        self.api_id = os.getenv("TELEGRAM_API_ID")
        self.api_hash = os.getenv("TELEGRAM_API_HASH")
        
        if not self.api_id or not self.api_hash:
            raise ValueError("TELEGRAM_API_ID and TELEGRAM_API_HASH not set in .env")
            
        os.makedirs(os.path.dirname(session_name), exist_ok=True)
        self.client = TelegramClient(session_name, int(self.api_id), self.api_hash)
        self.db = TelegramDB()
        
        # We can monitor specific group IDs if needed, otherwise we monitor all
        self.target_chats = [] 

    def _extract_symbols(self, text: str) -> list:
        # Very basic extraction, LLM extractor will do the deep dive
        matches = re.findall(r'\b[A-Z]{3,6}\b', text)
        return list(set(matches))

    async def start(self):
        log = logging.getLogger("TeleListener")
        log.info("Connecting to Telegram...")
        
        # Must be pre-authorized via telethon_login.py
        await self.client.start()
        log.info("Connected successfully. Listening for messages...")

        @self.client.on(events.NewMessage)
        async def new_message_handler(event):
            try:
                chat = await event.get_chat()
                chat_id = event.chat_id
                chat_name = getattr(chat, 'title', getattr(chat, 'username', str(chat_id)))
                
                # Update groups DB
                self.db.update_group_stats(chat_id, chat_name)
                
                sender = await event.get_sender()
                sender_name = getattr(sender, 'username', getattr(sender, 'first_name', str(event.sender_id)))
                
                
                has_media = bool(event.media)
                image_path = None
                
                if has_media and hasattr(event.media, 'photo'):
                    os.makedirs('data/media', exist_ok=True)
                    # Download media asynchronously
                    image_path = await event.download_media('data/media/')
                    log.info(f"Downloaded chart image to {image_path}")
                
                content = event.raw_text or ""
                
                msg_data = {
                    "message_id": event.id,
                    "chat_id": chat_id,
                    "chat_name": chat_name,
                    "sender_id": event.sender_id,
                    "sender_name": sender_name,
                    "timestamp": event.date.isoformat(),
                    "content": content,
                    "is_edited": False,
                    "reply_to_msg_id": event.reply_to_msg_id,
                    "has_media": has_media,
                    "image_path": image_path,
                    "symbols_mentioned": self._extract_symbols(content),
                    "hashtags": [h for h in content.split() if h.startswith('#')],
                    "links": [l for l in content.split() if l.startswith('http')]
                }
                
                self.db.save_message(msg_data)
                
            except Exception as e:
                log.error(f"Error handling message: {e}")

        @self.client.on(events.MessageEdited)
        async def edited_message_handler(event):
            try:
                chat = await event.get_chat()
                chat_name = getattr(chat, 'title', getattr(chat, 'username', str(event.chat_id)))
                msg_data = {
                    "message_id": event.id,
                    "chat_id": event.chat_id,
                    "chat_name": chat_name,
                    "sender_id": event.sender_id,
                    "content": event.raw_text or "",
                    "is_edited": True,
                }
                self.db.save_message(msg_data)
            except Exception as e:
                log.error(f"Error handling edit: {e}")

        await self.client.run_until_disconnected()

if __name__ == "__main__":
    listener = TelegramListener()
    try:
        asyncio.run(listener.start())
    except KeyboardInterrupt:
        logging.info("Shutting down listener.")
