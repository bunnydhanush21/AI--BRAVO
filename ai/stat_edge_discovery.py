"""
ai/stat_edge_discovery.py — Renaissance-Style Statistical Edge Discovery (Phase 3.5)

Mines repeatable edges from:
  - Session-of-day patterns (London open, NY open, Asian overlap)
  - Day-of-week patterns
  - Funding-rate cycle patterns
  - Behavior around macro-event windows

Each edge is surfaced as a hypothesis with sample size, hit-rate, significance,
and a status lifecycle: hypothesis → candidate → promoted.

Edges only earn weight after passing the promotion gate (no curve-fitting to noise).
"""

import logging
import sqlite3
import os
import json
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict

log = logging.getLogger("StatEdgeDiscovery")


@dataclass
class EdgeHypothesis:
    """A discovered statistical edge."""
    edge_name: str
    edge_type: str  # "session", "day_of_week", "funding_rate", "event_window"
    description: str
    win_rate: float
    sample_size: int
    oos_hit_rate: Optional[float]  # Out-of-sample hit rate
    significance_pvalue: Optional[float]
    status: str  # "hypothesis", "candidate", "promoted", "rejected"
    parameters: Dict[str, Any]  # Edge-specific parameters
    created_at: str
    last_evaluated: str
    paper_pnl: float = 0.0  # Cumulative paper P&L during validation

    def to_dict(self) -> dict:
        return asdict(self)


class StatEdgeDiscovery:
    """
    Renaissance-style statistical edge discovery engine.
    
    Lifecycle:
    1. Discovery: Mine patterns from historical data
    2. Hypothesis: Surface as a hypothesis with stats
    3. Candidate: Passes initial significance tests  
    4. Promotion gate: Must beat baseline on paper/held-out window
    5. Promoted: Feeds into self_improver as a parameter change
    
    Edges that fail the promotion gate are REJECTED, not recycled.
    """

    # Promotion criteria
    MIN_SAMPLE_SIZE = 30  # Minimum trades to form a hypothesis
    MIN_WIN_RATE = 0.52  # Must beat random (50%)
    MIN_SIGNIFICANCE = 0.10  # p-value threshold (relaxed for initial screening)
    PROMOTION_PAPER_TRADES = 20  # Paper trades before promotion
    PROMOTION_MIN_WIN_RATE = 0.55  # Higher bar for promotion

    def __init__(self):
        db_dir = os.path.join(os.path.dirname(__file__), "memory")
        os.makedirs(db_dir, exist_ok=True)
        self.db_path = os.path.join(db_dir, "stat_edges.db")
        self._init_db()
        self._edges: List[EdgeHypothesis] = []
        self._load_edges()
        log.info("📊 StatEdgeDiscovery initialized (Renaissance-style)")

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        conn = self._get_conn()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS edges (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                edge_name TEXT UNIQUE NOT NULL,
                edge_type TEXT NOT NULL,
                description TEXT,
                win_rate REAL,
                sample_size INTEGER,
                oos_hit_rate REAL,
                significance_pvalue REAL,
                status TEXT DEFAULT 'hypothesis',
                parameters TEXT DEFAULT '{}',
                created_at TEXT,
                last_evaluated TEXT,
                paper_pnl REAL DEFAULT 0.0
            );
            CREATE INDEX IF NOT EXISTS idx_edge_status ON edges(status);

            CREATE TABLE IF NOT EXISTS edge_paper_trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                edge_name TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                direction TEXT,
                result TEXT,
                pnl REAL DEFAULT 0.0
            );
            CREATE INDEX IF NOT EXISTS idx_paper_edge ON edge_paper_trades(edge_name);
        """)
        conn.commit()
        conn.close()

    def _load_edges(self):
        """Load existing edges from DB."""
        conn = self._get_conn()
        rows = conn.execute("SELECT * FROM edges").fetchall()
        conn.close()
        self._edges = []
        for r in rows:
            self._edges.append(EdgeHypothesis(
                edge_name=r["edge_name"],
                edge_type=r["edge_type"],
                description=r["description"] or "",
                win_rate=r["win_rate"] or 0,
                sample_size=r["sample_size"] or 0,
                oos_hit_rate=r["oos_hit_rate"],
                significance_pvalue=r["significance_pvalue"],
                status=r["status"],
                parameters=json.loads(r["parameters"] or "{}"),
                created_at=r["created_at"] or "",
                last_evaluated=r["last_evaluated"] or "",
                paper_pnl=r["paper_pnl"] or 0.0,
            ))

    # ── Edge Mining ─────────────────────────────────────────────────

    def mine_session_edges(self, trade_history: List[Dict]) -> List[EdgeHypothesis]:
        """Mine session-of-day patterns from trade history."""
        if len(trade_history) < self.MIN_SAMPLE_SIZE:
            return []

        sessions = {
            "asian": (0, 8),      # 00:00-08:00 UTC
            "london": (8, 16),    # 08:00-16:00 UTC
            "new_york": (13, 21), # 13:00-21:00 UTC
            "overlap": (13, 16),  # London/NY overlap
        }

        edges = []
        for session_name, (start_h, end_h) in sessions.items():
            session_trades = [
                t for t in trade_history
                if self._trade_in_session(t, start_h, end_h)
            ]

            if len(session_trades) >= self.MIN_SAMPLE_SIZE:
                wins = sum(1 for t in session_trades if t.get("pnl", 0) > 0)
                win_rate = wins / len(session_trades)

                if win_rate >= self.MIN_WIN_RATE:
                    edge = EdgeHypothesis(
                        edge_name=f"session_{session_name}_edge",
                        edge_type="session",
                        description=f"Higher win rate during {session_name} session ({start_h:02d}-{end_h:02d} UTC)",
                        win_rate=round(win_rate, 4),
                        sample_size=len(session_trades),
                        oos_hit_rate=None,
                        significance_pvalue=self._compute_pvalue(wins, len(session_trades)),
                        status="hypothesis",
                        parameters={"session": session_name, "start_hour": start_h, "end_hour": end_h},
                        created_at=datetime.now(timezone.utc).isoformat(),
                        last_evaluated=datetime.now(timezone.utc).isoformat(),
                    )
                    edges.append(edge)

        return edges

    def mine_day_of_week_edges(self, trade_history: List[Dict]) -> List[EdgeHypothesis]:
        """Mine day-of-week patterns."""
        if len(trade_history) < self.MIN_SAMPLE_SIZE:
            return []

        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
        edges = []

        for day_idx, day_name in enumerate(days):
            day_trades = [
                t for t in trade_history
                if self._trade_on_day(t, day_idx)
            ]

            if len(day_trades) >= self.MIN_SAMPLE_SIZE // 2:  # Relaxed since each day is 1/5
                wins = sum(1 for t in day_trades if t.get("pnl", 0) > 0)
                win_rate = wins / len(day_trades)

                if win_rate >= self.MIN_WIN_RATE:
                    edge = EdgeHypothesis(
                        edge_name=f"day_{day_name.lower()}_edge",
                        edge_type="day_of_week",
                        description=f"Higher win rate on {day_name}",
                        win_rate=round(win_rate, 4),
                        sample_size=len(day_trades),
                        oos_hit_rate=None,
                        significance_pvalue=self._compute_pvalue(wins, len(day_trades)),
                        status="hypothesis",
                        parameters={"day": day_name, "day_index": day_idx},
                        created_at=datetime.now(timezone.utc).isoformat(),
                        last_evaluated=datetime.now(timezone.utc).isoformat(),
                    )
                    edges.append(edge)

        return edges

    def mine_funding_rate_edges(self, funding_history: List[Dict]) -> List[EdgeHypothesis]:
        """Mine funding rate cycle patterns for crypto."""
        if len(funding_history) < self.MIN_SAMPLE_SIZE:
            return []

        edges = []
        # Edge: Trade against extreme funding rates
        extreme_positive = [f for f in funding_history if f.get("rate", 0) > 0.01]
        extreme_negative = [f for f in funding_history if f.get("rate", 0) < -0.01]

        if len(extreme_positive) >= self.MIN_SAMPLE_SIZE // 3:
            # When funding is very positive, shorts tend to pay longs → bearish contrarian
            wins = sum(1 for f in extreme_positive if f.get("subsequent_return", 0) < 0)
            win_rate = wins / len(extreme_positive) if extreme_positive else 0

            if win_rate >= self.MIN_WIN_RATE:
                edges.append(EdgeHypothesis(
                    edge_name="funding_extreme_positive_fade",
                    edge_type="funding_rate",
                    description="Fade extreme positive funding rates (contrarian short)",
                    win_rate=round(win_rate, 4),
                    sample_size=len(extreme_positive),
                    oos_hit_rate=None,
                    significance_pvalue=self._compute_pvalue(wins, len(extreme_positive)),
                    status="hypothesis",
                    parameters={"threshold": 0.01, "direction": "short"},
                    created_at=datetime.now(timezone.utc).isoformat(),
                    last_evaluated=datetime.now(timezone.utc).isoformat(),
                ))

        return edges

    # ── Edge Management ─────────────────────────────────────────────

    def submit_hypothesis(self, edge: EdgeHypothesis) -> bool:
        """Submit a new edge hypothesis to the DB."""
        try:
            conn = self._get_conn()
            conn.execute("""
                INSERT OR REPLACE INTO edges 
                (edge_name, edge_type, description, win_rate, sample_size,
                 oos_hit_rate, significance_pvalue, status, parameters,
                 created_at, last_evaluated, paper_pnl)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                edge.edge_name, edge.edge_type, edge.description,
                edge.win_rate, edge.sample_size, edge.oos_hit_rate,
                edge.significance_pvalue, edge.status,
                json.dumps(edge.parameters), edge.created_at,
                edge.last_evaluated, edge.paper_pnl,
            ))
            conn.commit()
            conn.close()
            self._load_edges()
            log.info("📊 Edge hypothesis submitted: %s (WR=%.2f%%, n=%d)",
                     edge.edge_name, edge.win_rate * 100, edge.sample_size)
            return True
        except Exception as exc:
            log.error("Failed to submit edge: %s", exc)
            return False

    def log_paper_trade(self, edge_name: str, direction: str, result: str, pnl: float):
        """Log a paper trade for an edge during the validation period."""
        conn = self._get_conn()
        conn.execute("""
            INSERT INTO edge_paper_trades (edge_name, timestamp, direction, result, pnl)
            VALUES (?, ?, ?, ?, ?)
        """, (edge_name, datetime.now(timezone.utc).isoformat(), direction, result, pnl))

        # Update paper PnL
        conn.execute("""
            UPDATE edges SET paper_pnl = paper_pnl + ?, last_evaluated = ? WHERE edge_name = ?
        """, (pnl, datetime.now(timezone.utc).isoformat(), edge_name))
        conn.commit()
        conn.close()
        self._load_edges()

    def evaluate_promotion(self, edge_name: str) -> str:
        """
        Evaluate if an edge should be promoted from candidate → promoted.
        
        Promotion criteria:
        1. Minimum paper trades completed
        2. Win rate exceeds promotion threshold
        3. Positive paper P&L
        
        Returns: "promoted", "continue", or "rejected"
        """
        conn = self._get_conn()
        paper_trades = conn.execute(
            "SELECT * FROM edge_paper_trades WHERE edge_name = ?", (edge_name,)
        ).fetchall()
        edge_row = conn.execute(
            "SELECT * FROM edges WHERE edge_name = ?", (edge_name,)
        ).fetchone()
        conn.close()

        if not edge_row:
            return "rejected"

        if len(paper_trades) < self.PROMOTION_PAPER_TRADES:
            return "continue"  # Not enough data yet

        wins = sum(1 for t in paper_trades if t["result"] == "win")
        paper_win_rate = wins / len(paper_trades)

        if paper_win_rate >= self.PROMOTION_MIN_WIN_RATE and edge_row["paper_pnl"] > 0:
            # PROMOTED
            conn = self._get_conn()
            conn.execute(
                "UPDATE edges SET status = 'promoted', oos_hit_rate = ?, last_evaluated = ? WHERE edge_name = ?",
                (paper_win_rate, datetime.now(timezone.utc).isoformat(), edge_name)
            )
            conn.commit()
            conn.close()
            log.info("🏆 Edge PROMOTED: %s (paper WR=%.2f%%)", edge_name, paper_win_rate * 100)
            self._load_edges()
            return "promoted"
        else:
            # REJECTED
            conn = self._get_conn()
            conn.execute(
                "UPDATE edges SET status = 'rejected', last_evaluated = ? WHERE edge_name = ?",
                (datetime.now(timezone.utc).isoformat(), edge_name)
            )
            conn.commit()
            conn.close()
            log.info("❌ Edge REJECTED: %s (paper WR=%.2f%%, PnL=%.2f)",
                     edge_name, paper_win_rate * 100, edge_row["paper_pnl"])
            self._load_edges()
            return "rejected"

    # ── Query ───────────────────────────────────────────────────────

    def get_active_edges(self) -> List[Dict]:
        """Get all non-rejected edges for display."""
        return [e.to_dict() for e in self._edges if e.status != "rejected"]

    def get_promoted_edges(self) -> List[Dict]:
        """Get only promoted edges (ready for live integration)."""
        return [e.to_dict() for e in self._edges if e.status == "promoted"]

    def get_candidates(self) -> List[Dict]:
        """Get edges currently in paper validation."""
        return [e.to_dict() for e in self._edges if e.status == "candidate"]

    # ── Helpers ─────────────────────────────────────────────────────

    @staticmethod
    def _trade_in_session(trade: Dict, start_h: int, end_h: int) -> bool:
        """Check if a trade occurred during a specific session."""
        ts = trade.get("timestamp", trade.get("open_time", ""))
        try:
            if isinstance(ts, str):
                dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            else:
                dt = datetime.fromtimestamp(ts, tz=timezone.utc)
            hour = dt.hour
            if start_h <= end_h:
                return start_h <= hour < end_h
            else:
                return hour >= start_h or hour < end_h
        except Exception:
            return False

    @staticmethod
    def _trade_on_day(trade: Dict, day_index: int) -> bool:
        """Check if a trade occurred on a specific day of the week."""
        ts = trade.get("timestamp", trade.get("open_time", ""))
        try:
            if isinstance(ts, str):
                dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            else:
                dt = datetime.fromtimestamp(ts, tz=timezone.utc)
            return dt.weekday() == day_index
        except Exception:
            return False

    @staticmethod
    def _compute_pvalue(successes: int, trials: int) -> float:
        """Compute one-sided binomial test p-value (null: p=0.5)."""
        if trials == 0:
            return 1.0
        # Simple normal approximation for large n
        p0 = 0.5
        p_hat = successes / trials
        se = (p0 * (1 - p0) / trials) ** 0.5
        if se == 0:
            return 1.0
        z = (p_hat - p0) / se
        # Approximate p-value from z-score (one-sided)
        # Using error function approximation
        import math
        p_value = 0.5 * math.erfc(z / math.sqrt(2))
        return round(p_value, 6)
