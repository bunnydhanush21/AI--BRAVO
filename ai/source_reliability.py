import sqlite3
import logging
from typing import Dict, Any

log = logging.getLogger("SourceReliability")

class SourceReliabilityEngine:
    """
    AAMIES Source Reliability Engine.
    Scores Telegram channels, Twitter accounts, and News Feeds.
    Sources that consistently provide losing signals are penalized.
    Sources with high R-Multiple outcomes are promoted.
    """

    def __init__(self, db_path: str = "data/source_scores.sqlite"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        import os
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS source_scores (
                    source_id TEXT PRIMARY KEY,
                    source_type TEXT,
                    total_signals INTEGER DEFAULT 0,
                    successful_signals INTEGER DEFAULT 0,
                    failed_signals INTEGER DEFAULT 0,
                    cumulative_r_multiple REAL DEFAULT 0.0,
                    reputation_score REAL DEFAULT 50.0
                )
            """)
            conn.commit()
            log.info("Source Reliability Database initialized.")

    def register_signal(self, source_id: str, source_type: str = "telegram"):
        """Register that a source provided a signal (called before outcome is known)."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO source_scores (source_id, source_type, total_signals)
                VALUES (?, ?, 1)
                ON CONFLICT(source_id) DO UPDATE SET
                total_signals = total_signals + 1
            """, (source_id, source_type))
            conn.commit()

    def update_outcome(self, source_id: str, r_multiple: float):
        """Update source reputation based on trade outcome."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            is_success = 1 if r_multiple > 0 else 0
            is_fail = 1 if r_multiple <= 0 else 0
            
            # Reputation logic: Exponential moving average or simple shift
            # +2 for positive R, -2 for negative R, bounded between 0 and 100.
            rep_shift = 2.0 if is_success else -2.0
            if r_multiple > 2.0:
                rep_shift = 5.0 # High quality signal
            elif r_multiple < -1.0:
                rep_shift = -5.0 # Catastrophic signal
                
            cursor.execute("""
                UPDATE source_scores 
                SET successful_signals = successful_signals + ?,
                    failed_signals = failed_signals + ?,
                    cumulative_r_multiple = cumulative_r_multiple + ?,
                    reputation_score = MAX(0.0, MIN(100.0, reputation_score + ?))
                WHERE source_id = ?
            """, (is_success, is_fail, r_multiple, rep_shift, source_id))
            conn.commit()

    def get_source_score(self, source_id: str) -> float:
        """Get the current reputation score of a source (0 to 100). Default is 50."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT reputation_score FROM source_scores WHERE source_id=?", (source_id,))
            row = cursor.fetchone()
            if row:
                return float(row[0])
            return 50.0
