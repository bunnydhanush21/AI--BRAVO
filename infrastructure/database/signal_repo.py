import sqlite3
import json
import logging
from typing import Dict, Any, Optional

log = logging.getLogger("SignalRepo")

class SignalRepository:
    """Handles SQLite storage for Telegram trading signals."""

    def __init__(self, db_path: str = "signals.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS signals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    raw_text TEXT NOT NULL,
                    asset TEXT,
                    direction TEXT,
                    entry_price REAL,
                    sl_price REAL,
                    tp_price REAL,
                    leverage INTEGER,
                    confidence REAL,
                    parsed_json TEXT,
                    status TEXT DEFAULT 'pending',
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    hash TEXT UNIQUE
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS trade_history (
                    ticket INTEGER PRIMARY KEY,
                    asset TEXT,
                    direction TEXT,
                    entry_price REAL,
                    close_price REAL,
                    pnl_usd REAL,
                    pnl_pct REAL,
                    duration_minutes INTEGER,
                    confidence REAL,
                    close_time DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS learning_adjustments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    parameter TEXT,
                    old_value REAL,
                    new_value REAL,
                    reason TEXT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()

    def log_trade(self, ticket: int, asset: str, direction: str, entry: float, close: float, pnl_usd: float, pnl_pct: float, duration: int, confidence: float):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT OR REPLACE INTO trade_history 
                (ticket, asset, direction, entry_price, close_price, pnl_usd, pnl_pct, duration_minutes, confidence)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (ticket, asset, direction, entry, close, pnl_usd, pnl_pct, duration, confidence))
            conn.commit()
            
    def get_recent_trades(self, limit: int = 50) -> list:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cur = conn.cursor()
            cur.execute("SELECT * FROM trade_history ORDER BY close_time DESC LIMIT ?", (limit,))
            return [dict(row) for row in cur.fetchall()]

    def log_adjustment(self, parameter: str, old_val: float, new_val: float, reason: str):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO learning_adjustments (parameter, old_value, new_value, reason)
                VALUES (?, ?, ?, ?)
            """, (parameter, old_val, new_val, reason))
            conn.commit()

    def is_duplicate(self, text_hash: str) -> bool:
        """Check if a signal with this hash already exists (duplicate detection)."""
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.cursor()
            cur.execute("SELECT 1 FROM signals WHERE hash = ?", (text_hash,))
            return cur.fetchone() is not None

    def store_signal(self, raw_text: str, text_hash: str, parsed: Optional[Dict[str, Any]] = None) -> int:
        """Store a parsed signal into the database."""
        with sqlite3.connect(self.db_path) as conn:
            cur = conn.cursor()
            
            if not parsed:
                # Store unparsable / spam
                cur.execute("""
                    INSERT INTO signals (raw_text, status, hash)
                    VALUES (?, ?, ?)
                """, (raw_text, "spam_or_invalid", text_hash))
            else:
                cur.execute("""
                    INSERT INTO signals 
                    (raw_text, asset, direction, entry_price, sl_price, tp_price, leverage, confidence, parsed_json, status, hash)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    raw_text,
                    parsed.get("asset"),
                    parsed.get("direction"),
                    parsed.get("entry"),
                    parsed.get("sl"),
                    parsed.get("tp"),
                    parsed.get("leverage"),
                    parsed.get("confidence"),
                    json.dumps(parsed),
                    "parsed",
                    text_hash
                ))
            
            conn.commit()
            return cur.lastrowid
