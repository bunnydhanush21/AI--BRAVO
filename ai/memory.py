"""
ai/memory.py — AI Bravo Persistent Memory System

SQLite-backed storage for:
  - Trade logs (every executed trade with full metadata)
  - Strategy versions (parameter snapshots)
  - Performance metrics (session-level aggregates)
  - Adjustment history (what was changed and why)

Thread-safe, lock-free reads, write-serialized.
"""

import sqlite3
import json
import logging
import os
import time
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from collections import defaultdict

log = logging.getLogger("BravoMemory")

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "bravo_memory.db")


class TradingMemory:
    """Persistent memory for the self-improving trading system."""

    def __init__(self, db_path: str = DB_PATH):
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.db_path = db_path
        self._conn: Optional[sqlite3.Connection] = None
        self._init_db()
        log.info("Memory system initialized: %s", db_path)

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA synchronous=NORMAL")
        return self._conn

    def _init_db(self):
        conn = self._get_conn()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                asset TEXT NOT NULL,
                action TEXT NOT NULL,
                entry_price REAL NOT NULL,
                exit_price REAL DEFAULT NULL,
                amount REAL NOT NULL,
                tp_price REAL,
                sl_price REAL,
                confidence INTEGER DEFAULT 0,
                source TEXT DEFAULT 'ATLAS',
                rationale TEXT,
                order_status TEXT,
                ticket TEXT,
                slippage_pct REAL DEFAULT 0.0,
                execution_latency_us REAL DEFAULT 0.0,
                pnl REAL DEFAULT NULL,
                pnl_pct REAL DEFAULT NULL,
                rr_ratio REAL DEFAULT NULL,
                outcome TEXT DEFAULT NULL,
                regime TEXT DEFAULT NULL,
                session_id TEXT,
                closed_at TEXT DEFAULT NULL
            );

            CREATE TABLE IF NOT EXISTS strategy_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                version_tag TEXT NOT NULL,
                parameters TEXT NOT NULL,
                metrics TEXT,
                promoted INTEGER DEFAULT 0,
                reason TEXT
            );

            CREATE TABLE IF NOT EXISTS performance_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT UNIQUE NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT,
                total_trades INTEGER DEFAULT 0,
                wins INTEGER DEFAULT 0,
                losses INTEGER DEFAULT 0,
                win_rate REAL DEFAULT 0.0,
                total_pnl REAL DEFAULT 0.0,
                max_drawdown_pct REAL DEFAULT 0.0,
                sharpe_ratio REAL DEFAULT 0.0,
                expectancy REAL DEFAULT 0.0,
                avg_rr REAL DEFAULT 0.0,
                avg_confidence REAL DEFAULT 0.0,
                regime_distribution TEXT,
                notes TEXT
            );

            CREATE TABLE IF NOT EXISTS adjustments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                parameter TEXT NOT NULL,
                old_value TEXT NOT NULL,
                new_value TEXT NOT NULL,
                reason TEXT NOT NULL,
                outcome TEXT DEFAULT NULL,
                session_id TEXT
            );

            CREATE TABLE IF NOT EXISTS regime_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                asset TEXT NOT NULL,
                regime TEXT NOT NULL,
                confidence REAL DEFAULT 0.0,
                volatility REAL DEFAULT 0.0,
                trend_strength REAL DEFAULT 0.0,
                features TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_trades_asset ON trades(asset);
            CREATE INDEX IF NOT EXISTS idx_trades_ts ON trades(timestamp);
            CREATE INDEX IF NOT EXISTS idx_trades_outcome ON trades(outcome);
            CREATE INDEX IF NOT EXISTS idx_regime_asset ON regime_history(asset);
        """)
        conn.commit()

    # ──────────────────────────────────────────────────────────────────
    # TRADE LOGGING
    # ──────────────────────────────────────────────────────────────────

    def log_trade(self, trade: Dict[str, Any]) -> int:
        """Log a new trade. Returns the trade ID."""
        conn = self._get_conn()
        cur = conn.execute("""
            INSERT INTO trades (
                timestamp, asset, action, entry_price, amount,
                tp_price, sl_price, confidence, source, rationale,
                order_status, ticket, slippage_pct, execution_latency_us,
                regime, session_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            trade.get("timestamp", datetime.now(timezone.utc).isoformat()),
            trade["asset"],
            trade["action"],
            trade["entry_price"],
            trade["amount"],
            trade.get("tp_price", 0),
            trade.get("sl_price", 0),
            trade.get("confidence", 0),
            trade.get("source", "ATLAS"),
            trade.get("rationale", ""),
            trade.get("order_status", ""),
            trade.get("ticket", ""),
            trade.get("slippage_pct", 0.0),
            trade.get("execution_latency_us", 0.0),
            trade.get("regime", ""),
            trade.get("session_id", ""),
        ))
        conn.commit()
        return cur.lastrowid

    def close_trade(self, trade_id: int, exit_price: float, pnl: float, pnl_pct: float):
        """Update a trade with exit data."""
        conn = self._get_conn()
        # Calculate RR ratio
        trade = self.get_trade(trade_id)
        rr_ratio = 0.0
        if trade:
            entry = trade["entry_price"]
            sl = trade["sl_price"]
            risk = abs(entry - sl) if sl else 0
            reward = abs(exit_price - entry)
            rr_ratio = reward / risk if risk > 0 else 0

        outcome = "WIN" if pnl > 0 else "LOSS" if pnl < 0 else "BREAKEVEN"

        conn.execute("""
            UPDATE trades SET
                exit_price = ?, pnl = ?, pnl_pct = ?,
                rr_ratio = ?, outcome = ?,
                closed_at = ?
            WHERE id = ?
        """, (
            exit_price, pnl, pnl_pct, round(rr_ratio, 4), outcome,
            datetime.now(timezone.utc).isoformat(), trade_id,
        ))
        conn.commit()

    def get_trade(self, trade_id: int) -> Optional[Dict]:
        conn = self._get_conn()
        row = conn.execute("SELECT * FROM trades WHERE id = ?", (trade_id,)).fetchone()
        return dict(row) if row else None

    def get_recent_trades(self, limit: int = 50, asset: str = None) -> List[Dict]:
        conn = self._get_conn()
        if asset:
            rows = conn.execute(
                "SELECT * FROM trades WHERE asset = ? ORDER BY id DESC LIMIT ?",
                (asset, limit)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM trades ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]

    def get_closed_trades(self, limit: int = 200, asset: str = None) -> List[Dict]:
        conn = self._get_conn()
        if asset:
            rows = conn.execute(
                "SELECT * FROM trades WHERE outcome IS NOT NULL AND asset = ? ORDER BY id DESC LIMIT ?",
                (asset, limit)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM trades WHERE outcome IS NOT NULL ORDER BY id DESC LIMIT ?",
                (limit,)
            ).fetchall()
        return [dict(r) for r in rows]

    def get_trades_since(self, hours: int = 24) -> List[Dict]:
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT * FROM trades WHERE timestamp >= ? ORDER BY id DESC",
            (cutoff,)
        ).fetchall()
        return [dict(r) for r in rows]

    # ──────────────────────────────────────────────────────────────────
    # STRATEGY VERSIONS
    # ──────────────────────────────────────────────────────────────────

    def save_strategy_version(self, version_tag: str, parameters: Dict,
                               metrics: Dict = None, reason: str = "") -> int:
        conn = self._get_conn()
        cur = conn.execute("""
            INSERT INTO strategy_versions (timestamp, version_tag, parameters, metrics, reason)
            VALUES (?, ?, ?, ?, ?)
        """, (
            datetime.now(timezone.utc).isoformat(),
            version_tag,
            json.dumps(parameters),
            json.dumps(metrics or {}),
            reason,
        ))
        conn.commit()
        return cur.lastrowid

    def promote_strategy(self, version_id: int):
        conn = self._get_conn()
        conn.execute("UPDATE strategy_versions SET promoted = 0 WHERE promoted = 1")
        conn.execute("UPDATE strategy_versions SET promoted = 1 WHERE id = ?", (version_id,))
        conn.commit()

    def get_active_strategy(self) -> Optional[Dict]:
        conn = self._get_conn()
        row = conn.execute(
            "SELECT * FROM strategy_versions WHERE promoted = 1 ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if row:
            d = dict(row)
            d["parameters"] = json.loads(d["parameters"])
            d["metrics"] = json.loads(d["metrics"])
            return d
        return None

    def get_strategy_history(self, limit: int = 20) -> List[Dict]:
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT * FROM strategy_versions ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["parameters"] = json.loads(d["parameters"])
            d["metrics"] = json.loads(d["metrics"])
            result.append(d)
        return result

    # ──────────────────────────────────────────────────────────────────
    # PERFORMANCE SESSIONS
    # ──────────────────────────────────────────────────────────────────

    def create_session(self, session_id: str) -> str:
        conn = self._get_conn()
        conn.execute("""
            INSERT OR IGNORE INTO performance_sessions (session_id, start_time)
            VALUES (?, ?)
        """, (session_id, datetime.now(timezone.utc).isoformat()))
        conn.commit()
        return session_id

    def update_session(self, session_id: str, metrics: Dict):
        conn = self._get_conn()
        conn.execute("""
            UPDATE performance_sessions SET
                end_time = ?,
                total_trades = ?, wins = ?, losses = ?,
                win_rate = ?, total_pnl = ?,
                max_drawdown_pct = ?, sharpe_ratio = ?,
                expectancy = ?, avg_rr = ?,
                avg_confidence = ?,
                regime_distribution = ?,
                notes = ?
            WHERE session_id = ?
        """, (
            datetime.now(timezone.utc).isoformat(),
            metrics.get("total_trades", 0),
            metrics.get("wins", 0),
            metrics.get("losses", 0),
            metrics.get("win_rate", 0),
            metrics.get("total_pnl", 0),
            metrics.get("max_drawdown_pct", 0),
            metrics.get("sharpe_ratio", 0),
            metrics.get("expectancy", 0),
            metrics.get("avg_rr", 0),
            metrics.get("avg_confidence", 0),
            json.dumps(metrics.get("regime_distribution", {})),
            metrics.get("notes", ""),
            session_id,
        ))
        conn.commit()

    def get_session_history(self, limit: int = 10) -> List[Dict]:
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT * FROM performance_sessions ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]

    # ──────────────────────────────────────────────────────────────────
    # ADJUSTMENTS
    # ──────────────────────────────────────────────────────────────────

    def log_adjustment(self, parameter: str, old_value: Any,
                        new_value: Any, reason: str, session_id: str = ""):
        conn = self._get_conn()
        conn.execute("""
            INSERT INTO adjustments (timestamp, parameter, old_value, new_value, reason, session_id)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            datetime.now(timezone.utc).isoformat(),
            parameter,
            json.dumps(old_value),
            json.dumps(new_value),
            reason,
            session_id,
        ))
        conn.commit()

    def get_adjustment_history(self, limit: int = 30) -> List[Dict]:
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT * FROM adjustments ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["old_value"] = json.loads(d["old_value"])
            d["new_value"] = json.loads(d["new_value"])
            result.append(d)
        return result

    def get_past_adjustment_outcomes(self, parameter: str) -> List[Dict]:
        """Check what happened after past adjustments of the same parameter."""
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT * FROM adjustments WHERE parameter = ? ORDER BY id DESC LIMIT 10",
            (parameter,)
        ).fetchall()
        return [dict(r) for r in rows]

    # ──────────────────────────────────────────────────────────────────
    # REGIME HISTORY
    # ──────────────────────────────────────────────────────────────────

    def log_regime(self, asset: str, regime: str, confidence: float,
                    volatility: float, trend_strength: float, features: Dict = None):
        conn = self._get_conn()
        conn.execute("""
            INSERT INTO regime_history (timestamp, asset, regime, confidence, volatility, trend_strength, features)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.now(timezone.utc).isoformat(),
            asset, regime, confidence, volatility, trend_strength,
            json.dumps(features or {}),
        ))
        conn.commit()

    def get_regime_history(self, asset: str, limit: int = 50) -> List[Dict]:
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT * FROM regime_history WHERE asset = ? ORDER BY id DESC LIMIT ?",
            (asset, limit)
        ).fetchall()
        return [dict(r) for r in rows]

    # ──────────────────────────────────────────────────────────────────
    # ANALYTICS QUERIES
    # ──────────────────────────────────────────────────────────────────

    def get_win_rate_by_regime(self) -> Dict[str, Dict]:
        """Win rate broken down by market regime."""
        conn = self._get_conn()
        rows = conn.execute("""
            SELECT regime,
                   COUNT(*) as total,
                   SUM(CASE WHEN outcome = 'WIN' THEN 1 ELSE 0 END) as wins,
                   AVG(pnl) as avg_pnl,
                   AVG(rr_ratio) as avg_rr
            FROM trades
            WHERE outcome IS NOT NULL AND regime IS NOT NULL AND regime != ''
            GROUP BY regime
        """).fetchall()
        return {r["regime"]: dict(r) for r in rows}

    def get_win_rate_by_confidence_band(self) -> List[Dict]:
        """Win rate by confidence score buckets (0-3, 4-5, 6-7, 8-10)."""
        conn = self._get_conn()
        rows = conn.execute("""
            SELECT
                CASE
                    WHEN confidence <= 3 THEN '0-3 (Low)'
                    WHEN confidence <= 5 THEN '4-5 (Medium)'
                    WHEN confidence <= 7 THEN '6-7 (High)'
                    ELSE '8-10 (Very High)'
                END as band,
                COUNT(*) as total,
                SUM(CASE WHEN outcome = 'WIN' THEN 1 ELSE 0 END) as wins,
                AVG(pnl) as avg_pnl
            FROM trades
            WHERE outcome IS NOT NULL
            GROUP BY band
            ORDER BY band
        """).fetchall()
        return [dict(r) for r in rows]

    def get_performance_by_asset(self) -> Dict[str, Dict]:
        """Per-asset performance summary."""
        conn = self._get_conn()
        rows = conn.execute("""
            SELECT asset,
                   COUNT(*) as total,
                   SUM(CASE WHEN outcome = 'WIN' THEN 1 ELSE 0 END) as wins,
                   SUM(CASE WHEN outcome = 'LOSS' THEN 1 ELSE 0 END) as losses,
                   SUM(pnl) as total_pnl,
                   AVG(pnl) as avg_pnl,
                   AVG(rr_ratio) as avg_rr,
                   AVG(slippage_pct) as avg_slippage
            FROM trades
            WHERE outcome IS NOT NULL
            GROUP BY asset
        """).fetchall()
        return {r["asset"]: dict(r) for r in rows}

    def get_consecutive_losses(self) -> int:
        """Current streak of consecutive losses."""
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT outcome FROM trades WHERE outcome IS NOT NULL ORDER BY id DESC LIMIT 20"
        ).fetchall()
        streak = 0
        for r in rows:
            if r["outcome"] == "LOSS":
                streak += 1
            else:
                break
        return streak

    def get_trade_count_today(self) -> int:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        conn = self._get_conn()
        row = conn.execute(
            "SELECT COUNT(*) as cnt FROM trades WHERE timestamp LIKE ?",
            (f"{today}%",)
        ).fetchone()
        return row["cnt"] if row else 0

    # ──────────────────────────────────────────────────────────────────
    # NORTH STAR & PERSISTENT CONTEXT
    # ──────────────────────────────────────────────────────────────────

    def get_decision_history(self, asset: str, limit: int = 5) -> List[Dict]:
        """Recall past decisions for a specific asset with their outcomes."""
        conn = self._get_conn()
        rows = conn.execute("""
            SELECT timestamp, action, rationale, outcome, pnl, regime
            FROM trades 
            WHERE asset = ? AND outcome IS NOT NULL 
            ORDER BY id DESC LIMIT ?
        """, (asset, limit)).fetchall()
        return [dict(r) for r in rows]

    def get_pattern_memory(self) -> Dict:
        """Identify recurring patterns from trade history."""
        # Find best regime
        win_rates = self.get_win_rate_by_regime()
        best_regime = None
        worst_regime = None
        if win_rates:
            best_regime = max(win_rates.items(), key=lambda x: x[1].get('win_rate', x[1].get('wins', 0) / max(1, x[1].get('total', 1))))
            worst_regime = min(win_rates.items(), key=lambda x: x[1].get('win_rate', x[1].get('wins', 0) / max(1, x[1].get('total', 1))))
            
        # Find best asset
        asset_perf = self.get_performance_by_asset()
        best_asset = None
        if asset_perf:
            best_asset = max(asset_perf.items(), key=lambda x: x[1].get('total_pnl', 0))

        return {
            "best_regime": best_regime[0] if best_regime else "Unknown",
            "worst_regime": worst_regime[0] if worst_regime else "Unknown",
            "best_asset": best_asset[0] if best_asset else "Unknown"
        }

    def get_contradiction_report(self, asset: str, proposed_action: str, current_regime: str) -> List[str]:
        """Flag when a proposed signal contradicts historical evidence."""
        contradictions = []
        conn = self._get_conn()
        
        # Check historical performance for this action + regime
        row = conn.execute("""
            SELECT COUNT(*) as total, SUM(CASE WHEN outcome = 'WIN' THEN 1 ELSE 0 END) as wins
            FROM trades
            WHERE asset = ? AND action = ? AND regime = ? AND outcome IS NOT NULL
        """, (asset, proposed_action, current_regime)).fetchone()
        
        if row and row['total'] >= 3:
            wr = (row['wins'] / row['total']) * 100
            if wr < 30:
                contradictions.append(
                    f"Warning: You have historically taken {proposed_action} on {asset} in {current_regime} "
                    f"regime {row['total']} times with a poor win rate of {wr:.1f}%. Consider holding."
                )
                
        # Check consecutive losses (tilt warning)
        if self.get_consecutive_losses() >= 3:
            contradictions.append("Warning: You are on a losing streak (3+ losses). Reduce risk or pause.")
            
        return contradictions

    def get_north_star_context(self) -> Dict:
        """Build a comprehensive context summary across sessions."""
        return {
            "sessions": self.get_session_history(limit=5),
            "adjustments": self.get_adjustment_history(limit=3),
            "patterns": self.get_pattern_memory()
        }

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None
