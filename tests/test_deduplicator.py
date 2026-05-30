"""Tests for Telegram signal deduplication."""

import os
import sqlite3
import tempfile
import pytest
from datetime import datetime, timezone


class TestSignalDeduplicator:
    """Test the signal deduplication system."""

    @pytest.fixture
    def db_path(self, tmp_path):
        """Create a temporary SQLite database with test data."""
        path = str(tmp_path / "test_telegram.db")
        with sqlite3.connect(path) as conn:
            conn.execute('''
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
            conn.execute('''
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
                    status TEXT DEFAULT 'PENDING_REVIEW'
                )
            ''')
            # Insert a signal from group A
            now = datetime.now(timezone.utc).isoformat()
            conn.execute('''
                INSERT INTO signals (message_id, chat_id, timestamp, asset, action, sl, tp, status)
                VALUES (1, 100, ?, 'XAUUSD', 'BUY', 2330.0, 2350.0, 'APPROVED')
            ''', (now,))
            conn.execute('''
                INSERT INTO messages (message_id, chat_id, chat_name, timestamp, content)
                VALUES (1, 100, 'Gold Signals Pro', ?, 'BUY XAUUSD SL 2330 TP 2350')
            ''', (now,))
            conn.commit()
        return path

    def test_exact_duplicate_detected(self, db_path):
        """Same asset+action from different group should be flagged."""
        from telegram.deduplicator import SignalDeduplicator
        dedup = SignalDeduplicator(db_path=db_path)

        # Signal from group B with same setup
        signal = {
            "asset": "XAUUSD",
            "action": "BUY",
            "chat_id": 200,  # Different group
            "sl": 2330.0,
            "tp": 2350.0,
        }
        is_dup, original = dedup.is_duplicate(signal)
        assert is_dup is True
        assert original is not None

    def test_same_group_not_flagged(self, db_path):
        """Same asset+action from the SAME group should NOT be flagged."""
        from telegram.deduplicator import SignalDeduplicator
        dedup = SignalDeduplicator(db_path=db_path)

        signal = {
            "asset": "XAUUSD",
            "action": "BUY",
            "chat_id": 100,  # Same group as original
            "sl": 2330.0,
            "tp": 2350.0,
        }
        is_dup, _ = dedup.is_duplicate(signal)
        assert is_dup is False

    def test_different_asset_not_flagged(self, db_path):
        """Different asset should NOT be flagged."""
        from telegram.deduplicator import SignalDeduplicator
        dedup = SignalDeduplicator(db_path=db_path)

        signal = {
            "asset": "EURUSD",
            "action": "BUY",
            "chat_id": 200,
        }
        is_dup, _ = dedup.is_duplicate(signal)
        assert is_dup is False

    def test_opposite_action_not_flagged(self, db_path):
        """Same asset but opposite action should NOT be flagged."""
        from telegram.deduplicator import SignalDeduplicator
        dedup = SignalDeduplicator(db_path=db_path)

        signal = {
            "asset": "XAUUSD",
            "action": "SELL",
            "chat_id": 200,
        }
        is_dup, _ = dedup.is_duplicate(signal)
        assert is_dup is False

    def test_empty_signal_not_flagged(self, db_path):
        """Signals with missing fields should not crash."""
        from telegram.deduplicator import SignalDeduplicator
        dedup = SignalDeduplicator(db_path=db_path)

        is_dup, _ = dedup.is_duplicate({})
        assert is_dup is False

    def test_fingerprint_consistency(self):
        """Fingerprints should be deterministic."""
        from telegram.deduplicator import SignalDeduplicator
        dedup = SignalDeduplicator()
        fp1 = dedup._fingerprint("XAUUSD", "BUY", 2330.0, 2350.0)
        fp2 = dedup._fingerprint("XAUUSD", "BUY", 2330.0, 2350.0)
        fp3 = dedup._fingerprint("XAUUSD", "SELL", 2330.0, 2350.0)
        assert fp1 == fp2
        assert fp1 != fp3
