"""
ai/subagent_memory.py

SQLite-backed persistent memory per brain for Phase 3 attribution and learning.
"""
import sqlite3
import json
import os
import logging
from datetime import datetime, timezone

log = logging.getLogger("SubagentMemory")

class SubagentMemory:
    def __init__(self, brain_name: str):
        self.brain_name = brain_name
        
        # Ensure directory exists
        db_dir = os.path.join(os.path.dirname(__file__), "memory")
        os.makedirs(db_dir, exist_ok=True)
        
        self.db_path = os.path.join(db_dir, f"{brain_name}.db")
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        conn = self._get_conn()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                asset TEXT NOT NULL,
                direction TEXT NOT NULL,
                conviction REAL NOT NULL,
                horizon_minutes INTEGER NOT NULL,
                thesis TEXT,
                evidence TEXT,
                realized_pnl REAL DEFAULT NULL,
                brier_score REAL DEFAULT NULL,
                scored INTEGER DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS idx_predictions_scored ON predictions(scored);
            CREATE INDEX IF NOT EXISTS idx_predictions_ts ON predictions(timestamp);
        """)
        conn.commit()
        conn.close()

    def log_prediction(self, asset: str, direction: str, conviction: float, horizon_minutes: int, thesis: str, evidence: list) -> int:
        conn = self._get_conn()
        cur = conn.execute("""
            INSERT INTO predictions (timestamp, asset, direction, conviction, horizon_minutes, thesis, evidence)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.now(timezone.utc).isoformat(),
            asset, direction, conviction, horizon_minutes, thesis, json.dumps(evidence)
        ))
        conn.commit()
        pid = cur.lastrowid
        conn.close()
        return pid

    def get_unscored_predictions(self) -> list:
        conn = self._get_conn()
        rows = conn.execute("SELECT * FROM predictions WHERE scored = 0").fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def update_score(self, prediction_id: int, realized_pnl: float, brier_score: float):
        conn = self._get_conn()
        conn.execute("""
            UPDATE predictions SET realized_pnl = ?, brier_score = ?, scored = 1
            WHERE id = ?
        """, (realized_pnl, brier_score, prediction_id))
        conn.commit()
        conn.close()

    def get_calibration_data(self, limit=100) -> list:
        """Returns past scored predictions for isotonic calibration."""
        conn = self._get_conn()
        rows = conn.execute("""
            SELECT direction, conviction, realized_pnl, brier_score 
            FROM predictions WHERE scored = 1 ORDER BY id DESC LIMIT ?
        """, (limit,)).fetchall()
        conn.close()
        return [dict(r) for r in rows]
