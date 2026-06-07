import sqlite3
import json
import os
import logging
from datetime import datetime

log = logging.getLogger("TelegramDB")

class TelegramDB:
    def __init__(self, db_path="data/db/telegram_intel.db"):
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path, timeout=10) as conn:
            conn.execute('PRAGMA journal_mode=WAL;')
            cursor = conn.cursor()
            
            # Messages Table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    message_id INTEGER,
                    chat_id INTEGER,
                    chat_name TEXT,
                    sender_id INTEGER,
                    sender_name TEXT,
                    timestamp TEXT,
                    content TEXT,
                    is_edited BOOLEAN,
                    reply_to_msg_id INTEGER,
                    has_media BOOLEAN,
                    image_path TEXT,
                    symbols_mentioned TEXT,
                    hashtags TEXT,
                    links TEXT,
                    UNIQUE(message_id, chat_id)
                )
            ''')
            
            # Extracted Signals Table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS signals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    message_id INTEGER,
                    chat_id INTEGER,
                    timestamp TEXT,
                    asset TEXT,
                    action TEXT,
                    signal_type TEXT DEFAULT 'ENTRY',
                    entry_price REAL,
                    sl REAL,
                    tp REAL,
                    tp2 REAL,
                    tp3 REAL,
                    ticket INTEGER,
                    confidence_score REAL,
                    ai_rating TEXT,
                    status TEXT DEFAULT 'PENDING_REVIEW',
                    FOREIGN KEY(message_id) REFERENCES messages(message_id)
                )
            ''')
            
            # Groups Analytics Table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS groups (
                    chat_id INTEGER PRIMARY KEY,
                    chat_name TEXT,
                    is_active BOOLEAN DEFAULT 1,
                    accuracy REAL DEFAULT 0,
                    win_rate REAL DEFAULT 0,
                    signal_count INTEGER DEFAULT 0,
                    quality_score REAL DEFAULT 0
                )
            ''')
            conn.commit()

    def save_message(self, data: dict):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            try:
                cursor.execute('''
                    INSERT INTO messages (
                        message_id, chat_id, chat_name, sender_id, sender_name, timestamp,
                        content, is_edited, reply_to_msg_id, has_media, image_path, symbols_mentioned,
                        hashtags, links
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(message_id, chat_id) DO UPDATE SET
                        content=excluded.content,
                        is_edited=1
                ''', (
                    data.get("message_id"),
                    data.get("chat_id"),
                    data.get("chat_name", ""),
                    data.get("sender_id"),
                    data.get("sender_name", ""),
                    data.get("timestamp", datetime.utcnow().isoformat()),
                    data.get("content", ""),
                    data.get("is_edited", False),
                    data.get("reply_to_msg_id"),
                    data.get("has_media", False),
                    data.get("image_path"),
                    json.dumps(data.get("symbols_mentioned", [])),
                    json.dumps(data.get("hashtags", [])),
                    json.dumps(data.get("links", []))
                ))
                conn.commit()
            except Exception as e:
                log.error(f"Failed to save message: {e}")

    def save_signal(self, data: dict):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO signals (
                    message_id, chat_id, timestamp, asset, action, signal_type, entry_price, sl, tp, tp2, tp3, ticket,
                    confidence_score, ai_rating, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                data.get("message_id"),
                data.get("chat_id"),
                data.get("timestamp", datetime.utcnow().isoformat()),
                data.get("asset"),
                data.get("action"),
                data.get("signal_type", "ENTRY"),
                data.get("entry_price"),
                data.get("sl"),
                data.get("tp"),
                data.get("tp2"),
                data.get("tp3"),
                data.get("ticket"),
                data.get("confidence_score", 0),
                data.get("ai_rating", "PENDING"),
                data.get("status", "PENDING_REVIEW")
            ))
            conn.commit()

    def get_recent_messages(self, limit=100):
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM messages ORDER BY timestamp DESC LIMIT ?', (limit,))
            return [dict(row) for row in cursor.fetchall()]

    def get_recent_signals(self, limit=50):
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute('''
                SELECT s.*, m.content as original_message, m.chat_name 
                FROM signals s 
                LEFT JOIN messages m ON s.message_id = m.message_id AND s.chat_id = m.chat_id
                ORDER BY s.timestamp DESC LIMIT ?
            ''', (limit,))
            return [dict(row) for row in cursor.fetchall()]

    def update_group_stats(self, chat_id: int, chat_name: str):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO groups (chat_id, chat_name) 
                VALUES (?, ?)
                ON CONFLICT(chat_id) DO UPDATE SET chat_name=excluded.chat_name
            ''', (chat_id, chat_name))
            conn.commit()
