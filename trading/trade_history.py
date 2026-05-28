"""
AI Bravo — Trade History Persistence
Stores all executed trades in SQLite for portfolio analytics,
performance tracking, and post-session analysis.
"""

import sqlite3
import json
import os
import logging
from datetime import datetime, timezone
from typing import Optional

log = logging.getLogger("TradeHistory")


class TradeHistory:
    """Persistent trade history store with analytics queries."""

    def __init__(self, db_path: str = "data/db/trade_history.db"):
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.db_path = db_path
        self._init_db()
        log.info("📊 TradeHistory initialized at %s", db_path)

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS trades (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    asset TEXT NOT NULL,
                    action TEXT NOT NULL,
                    entry_price REAL,
                    exit_price REAL,
                    amount REAL,
                    pnl REAL,
                    pnl_pct REAL,
                    tp_price REAL,
                    sl_price REAL,
                    confidence REAL,
                    ticket TEXT,
                    source TEXT DEFAULT 'ENGINE',
                    status TEXT DEFAULT 'OPEN',
                    exit_reason TEXT,
                    execution_latency_us REAL,
                    metadata TEXT
                )
            ''')
            conn.execute('''
                CREATE INDEX IF NOT EXISTS idx_trades_asset ON trades(asset)
            ''')
            conn.execute('''
                CREATE INDEX IF NOT EXISTS idx_trades_status ON trades(status)
            ''')
            conn.execute('''
                CREATE INDEX IF NOT EXISTS idx_trades_timestamp ON trades(timestamp)
            ''')
            conn.commit()

    def record_entry(self, trade: dict) -> int:
        """Record a new trade entry. Returns the trade ID."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute('''
                INSERT INTO trades (
                    timestamp, asset, action, entry_price, amount,
                    tp_price, sl_price, confidence, ticket, source,
                    status, execution_latency_us, metadata
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', ?, ?)
            ''', (
                trade.get("timestamp", datetime.now(timezone.utc).isoformat()),
                trade.get("asset", ""),
                trade.get("action", ""),
                trade.get("entry_price", 0),
                trade.get("amount", 0),
                trade.get("tp_price", 0),
                trade.get("sl_price", 0),
                trade.get("confidence", 0),
                str(trade.get("ticket", "")),
                trade.get("source", "ENGINE"),
                trade.get("execution_latency_us", 0),
                json.dumps(trade.get("metadata", {})),
            ))
            conn.commit()
            return cursor.lastrowid

    def record_exit(self, ticket: str, exit_price: float, exit_reason: str = "TP_HIT"):
        """Record a trade exit with P&L calculation."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM trades WHERE ticket = ? AND status = 'OPEN' ORDER BY id DESC LIMIT 1",
                (ticket,)
            )
            row = cursor.fetchone()
            if not row:
                log.warning("No open trade found for ticket %s", ticket)
                return

            trade = dict(row)
            entry_price = trade["entry_price"]
            amount = trade["amount"]
            action = trade["action"]

            # Calculate PnL
            if action == "BUY":
                pnl = (exit_price - entry_price) * amount
            else:
                pnl = (entry_price - exit_price) * amount

            pnl_pct = (pnl / (entry_price * amount) * 100) if entry_price * amount > 0 else 0

            conn.execute('''
                UPDATE trades SET
                    exit_price = ?, pnl = ?, pnl_pct = ?,
                    status = 'CLOSED', exit_reason = ?
                WHERE id = ?
            ''', (exit_price, round(pnl, 4), round(pnl_pct, 4), exit_reason, trade["id"]))
            conn.commit()

    def get_open_trades(self) -> list[dict]:
        """Get all currently open trades."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM trades WHERE status = 'OPEN' ORDER BY timestamp DESC"
            )
            return [dict(row) for row in cursor.fetchall()]

    def get_closed_trades(self, limit: int = 100) -> list[dict]:
        """Get recent closed trades."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM trades WHERE status = 'CLOSED' ORDER BY timestamp DESC LIMIT ?",
                (limit,)
            )
            return [dict(row) for row in cursor.fetchall()]

    def get_performance_summary(self) -> dict:
        """Calculate aggregate performance metrics."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row

            # Total trades
            total = conn.execute("SELECT COUNT(*) as c FROM trades WHERE status = 'CLOSED'").fetchone()["c"]
            if total == 0:
                return {"total_trades": 0, "win_rate": 0, "avg_pnl": 0, "total_pnl": 0}

            wins = conn.execute(
                "SELECT COUNT(*) as c FROM trades WHERE status = 'CLOSED' AND pnl > 0"
            ).fetchone()["c"]

            stats = conn.execute('''
                SELECT 
                    SUM(pnl) as total_pnl,
                    AVG(pnl) as avg_pnl,
                    MAX(pnl) as best_trade,
                    MIN(pnl) as worst_trade,
                    AVG(CASE WHEN pnl > 0 THEN pnl ELSE NULL END) as avg_win,
                    AVG(CASE WHEN pnl < 0 THEN ABS(pnl) ELSE NULL END) as avg_loss
                FROM trades WHERE status = 'CLOSED'
            ''').fetchone()

            avg_win = stats["avg_win"] or 0
            avg_loss = stats["avg_loss"] or 1
            profit_factor = avg_win / avg_loss if avg_loss > 0 else float('inf')

            return {
                "total_trades": total,
                "wins": wins,
                "losses": total - wins,
                "win_rate": round(wins / total * 100, 1),
                "total_pnl": round(stats["total_pnl"] or 0, 2),
                "avg_pnl": round(stats["avg_pnl"] or 0, 2),
                "best_trade": round(stats["best_trade"] or 0, 2),
                "worst_trade": round(stats["worst_trade"] or 0, 2),
                "profit_factor": round(profit_factor, 2),
            }

    def get_asset_breakdown(self) -> list[dict]:
        """Get performance breakdown by asset."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute('''
                SELECT 
                    asset,
                    COUNT(*) as trades,
                    SUM(CASE WHEN pnl > 0 THEN 1 ELSE 0 END) as wins,
                    SUM(pnl) as total_pnl,
                    AVG(pnl) as avg_pnl
                FROM trades 
                WHERE status = 'CLOSED'
                GROUP BY asset
                ORDER BY total_pnl DESC
            ''')
            return [dict(row) for row in cursor.fetchall()]
