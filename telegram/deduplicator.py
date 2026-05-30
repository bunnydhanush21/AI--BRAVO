"""
AI Bravo — Telegram Signal Deduplication
Detects duplicate and near-duplicate trading signals across
multiple Telegram groups to prevent double-execution.
"""

import sqlite3
import logging
import hashlib
from datetime import datetime, timezone, timedelta
from typing import Optional

log = logging.getLogger("SignalDedup")


class SignalDeduplicator:
    """
    Detects duplicate signals across Telegram groups.
    
    Two signals are considered duplicates if:
    1. Same asset + same action within the time window (exact match)
    2. Same asset + same action + similar SL/TP within the time window (fuzzy match)
    """

    # Configuration
    DEDUP_WINDOW_MINUTES = 30   # Time window to check for duplicates
    PRICE_TOLERANCE_PCT = 0.5   # 0.5% tolerance for SL/TP price matching

    def __init__(self, db_path: str = "data/db/telegram_intel.db"):
        self.db_path = db_path
        log.info("🔍 SignalDeduplicator initialized (window=%d min, tolerance=%.1f%%)",
                 self.DEDUP_WINDOW_MINUTES, self.PRICE_TOLERANCE_PCT)

    def _fingerprint(self, asset: str, action: str, sl: float = None, tp: float = None) -> str:
        """Create a normalized fingerprint for a signal."""
        # Round prices to reduce noise
        sl_rounded = round(sl, 2) if sl else 0
        tp_rounded = round(tp, 2) if tp else 0
        raw = f"{asset.upper()}|{action.upper()}|{sl_rounded}|{tp_rounded}"
        return hashlib.md5(raw.encode()).hexdigest()[:12]

    def is_duplicate(self, signal: dict) -> tuple[bool, Optional[dict]]:
        """
        Check if a signal is a duplicate of a recently processed signal.
        
        Returns: (is_dup: bool, original_signal: Optional[dict])
        """
        asset = (signal.get("asset") or "").upper()
        action = (signal.get("action") or "").upper()
        chat_id = signal.get("chat_id")
        sl = signal.get("sl")
        tp = signal.get("tp")

        if not asset or not action:
            return False, None

        cutoff = (datetime.now(timezone.utc) - timedelta(minutes=self.DEDUP_WINDOW_MINUTES)).isoformat()

        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()

                # 1. Exact match: same asset + action from a DIFFERENT group
                cursor.execute('''
                    SELECT s.*, m.chat_name 
                    FROM signals s
                    LEFT JOIN messages m ON s.message_id = m.message_id AND s.chat_id = m.chat_id
                    WHERE UPPER(s.asset) = ? 
                      AND UPPER(s.action) = ?
                      AND s.chat_id != ?
                      AND s.timestamp >= ?
                      AND s.status NOT IN ('NOT_A_SIGNAL', 'REJECTED', 'ERROR')
                    ORDER BY s.timestamp DESC
                    LIMIT 1
                ''', (asset, action, chat_id, cutoff))

                match = cursor.fetchone()
                if match:
                    original = dict(match)
                    
                    # If SL/TP are provided, do fuzzy price matching
                    if sl and tp and original.get("sl") and original.get("tp"):
                        sl_diff = abs(sl - original["sl"]) / sl * 100 if sl > 0 else 0
                        tp_diff = abs(tp - original["tp"]) / tp * 100 if tp > 0 else 0

                        if sl_diff <= self.PRICE_TOLERANCE_PCT and tp_diff <= self.PRICE_TOLERANCE_PCT:
                            log.info(
                                "🔍 DUPLICATE detected: %s %s from chat %s "
                                "(original from chat '%s', SL diff=%.2f%%, TP diff=%.2f%%)",
                                action, asset, chat_id,
                                original.get("chat_name", "unknown"),
                                sl_diff, tp_diff
                            )
                            return True, original
                    else:
                        # No prices to compare — exact asset+action match is enough
                        log.info(
                            "🔍 DUPLICATE detected: %s %s from chat %s "
                            "(original from chat '%s')",
                            action, asset, chat_id,
                            original.get("chat_name", "unknown")
                        )
                        return True, original

        except Exception as exc:
            log.error("Dedup check failed: %s", exc)

        return False, None

    def mark_as_duplicate(self, signal_id: int, original_id: int):
        """Mark a signal as a duplicate in the database."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "UPDATE signals SET status = 'DUPLICATE', ai_rating = ? WHERE id = ?",
                    (f"Duplicate of signal #{original_id}", signal_id)
                )
                conn.commit()
        except Exception as exc:
            log.error("Failed to mark duplicate: %s", exc)

    def get_dedup_stats(self) -> dict:
        """Get deduplication statistics."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                total = conn.execute(
                    "SELECT COUNT(*) FROM signals WHERE status != 'NOT_A_SIGNAL'"
                ).fetchone()[0]
                dupes = conn.execute(
                    "SELECT COUNT(*) FROM signals WHERE status = 'DUPLICATE'"
                ).fetchone()[0]
                return {
                    "total_signals": total,
                    "duplicates_caught": dupes,
                    "dedup_rate": round(dupes / total * 100, 1) if total > 0 else 0,
                }
        except Exception:
            return {"total_signals": 0, "duplicates_caught": 0, "dedup_rate": 0}
