import sqlite3
import json
import logging
from typing import Dict, Any, List
from datetime import datetime

log = logging.getLogger("TradeDNA")

class TradeDNADatabase:
    """
    AAMIES Trade DNA Database.
    Logs microscopic details of every trade to fuel the Meta-Learning Engine.
    Records Entry context, Regime, Strategy params, Outcome, and R-Multiples.
    """

    def __init__(self, db_path: str = "data/trade_dna.sqlite"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        import os
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS trade_dna (
                    ticket_id TEXT PRIMARY KEY,
                    asset TEXT,
                    direction TEXT,
                    entry_time TEXT,
                    exit_time TEXT,
                    regime_state TEXT,
                    market_context TEXT, -- JSON
                    strategy_scores TEXT, -- JSON
                    portfolio_exposure REAL,
                    sl_price REAL,
                    tp_price REAL,
                    entry_price REAL,
                    exit_price REAL,
                    pnl_usd REAL,
                    r_multiple REAL,
                    meta_tags TEXT, -- JSON
                    confidence_score REAL,
                    session_quality TEXT,
                    human_reasoning TEXT -- JSON
                )
            """)
            conn.commit()
            log.info("Trade DNA Database initialized.")

    def log_entry(self, ticket_id: str, asset: str, direction: str, regime: str, 
                  context: Dict[str, Any], scores: Dict[str, float], exposure: float, 
                  sl: float, tp: float, entry_price: float, tags: List[str] = None,
                  confidence: float = 0.0, session_quality: str = "", reasoning: List[str] = None):
        """Log the exact state of the market and system when entering a trade."""
        tags = tags or []
        reasoning = reasoning or []
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO trade_dna 
                (ticket_id, asset, direction, entry_time, regime_state, market_context, strategy_scores, portfolio_exposure, sl_price, tp_price, entry_price, meta_tags, confidence_score, session_quality, human_reasoning)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                ticket_id, asset, direction, datetime.utcnow().isoformat(), regime,
                json.dumps(context), json.dumps(scores), exposure, sl, tp, entry_price, json.dumps(tags),
                confidence, session_quality, json.dumps(reasoning)
            ))
            conn.commit()

    def log_exit(self, ticket_id: str, exit_price: float, pnl_usd: float):
        """Log the trade exit and calculate R-Multiple."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Fetch entry data to calculate R-Multiple
            cursor.execute("SELECT entry_price, sl_price, direction FROM trade_dna WHERE ticket_id=?", (ticket_id,))
            row = cursor.fetchone()
            
            r_multiple = 0.0
            if row:
                entry, sl, direction = row
                risk_per_share = abs(entry - sl)
                if risk_per_share > 0:
                    if direction.upper() == "BUY":
                        r_multiple = (exit_price - entry) / risk_per_share
                    else:
                        r_multiple = (entry - exit_price) / risk_per_share
                        
            cursor.execute("""
                UPDATE trade_dna 
                SET exit_time = ?, exit_price = ?, pnl_usd = ?, r_multiple = ?
                WHERE ticket_id = ?
            """, (datetime.utcnow().isoformat(), exit_price, pnl_usd, r_multiple, ticket_id))
            conn.commit()
            
    def fetch_dna(self, limit: int = 100) -> List[Dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM trade_dna ORDER BY entry_time DESC LIMIT ?", (limit,))
            rows = cursor.fetchall()
            return [dict(r) for r in rows]
