"""
ai/knowledge_base.py — AI Bravo Self-Rewriting Knowledge Base

Inspired by the obsidian-second-brain pattern.
Instead of just appending logs, this system synthesizes new data into
existing knowledge pages, reconciling contradictions automatically.
"""

import os
import json
import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional
from ai.memory import TradingMemory

log = logging.getLogger("KnowledgeBase")

KB_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "knowledge")

class TradingKnowledgeBase:
    def __init__(self, memory: TradingMemory):
        self.memory = memory
        os.makedirs(KB_DIR, exist_ok=True)
        log.info("Knowledge Base initialized")

    def _get_page_path(self, topic: str) -> str:
        # Sanitize filename
        safe_name = "".join(c if c.isalnum() else "_" for c in topic)
        return os.path.join(KB_DIR, f"{safe_name}.json")

    def _read_page(self, topic: str) -> Dict:
        path = self._get_page_path(topic)
        if os.path.exists(path):
            try:
                with open(path, "r") as f:
                    return json.load(f)
            except Exception:
                pass
        return {
            "topic": topic,
            "last_updated": "",
            "facts": [],
            "patterns": [],
            "contradictions": []
        }

    def _write_page(self, topic: str, data: Dict) -> None:
        path = self._get_page_path(topic)
        data["last_updated"] = datetime.now(timezone.utc).isoformat()
        with open(path, "w") as f:
            json.dump(data, f, indent=2)

    def ingest_session(self, session_id: str) -> List[str]:
        """
        After a session, rewrite asset and regime notes based on new evidence.
        """
        updates = []
        
        # 1. Update Asset Knowledge
        asset_perf = self.memory.get_performance_by_asset()
        for asset, perf in asset_perf.items():
            page = self._read_page(f"Asset_{asset}")
            win_rate = (perf.get("wins", 0) / max(1, perf.get("total", 1))) * 100
            pnl = perf.get("total_pnl", 0)
            
            # Rewrite facts (not append)
            fact = f"All-time Win Rate: {win_rate:.1f}% | Total PnL: ${pnl:.2f} across {perf.get('total')} trades"
            page["facts"] = [f for f in page["facts"] if not f.startswith("All-time Win Rate")]
            page["facts"].append(fact)
            
            self._write_page(f"Asset_{asset}", page)
            updates.append(f"Updated Asset_{asset}")

        # 2. Update Regime Knowledge
        regime_perf = self.memory.get_win_rate_by_regime()
        for regime, perf in regime_perf.items():
            page = self._read_page(f"Regime_{regime}")
            win_rate = perf.get("win_rate", (perf.get("wins", 0) / max(1, perf.get("total", 1)))) * 100
            
            fact = f"Average Win Rate: {win_rate:.1f}%"
            page["facts"] = [f for f in page["facts"] if not f.startswith("Average Win Rate")]
            page["facts"].append(fact)
            
            self._write_page(f"Regime_{regime}", page)
            updates.append(f"Updated Regime_{regime}")

        return updates

    def reconcile(self) -> List[str]:
        """
        Find and resolve contradictions in the knowledge base.
        """
        resolutions = []
        
        # Example contradiction check:
        # Check if an asset is labeled "Best" in pattern memory, but has negative PnL recently.
        patterns = self.memory.get_pattern_memory()
        best_asset = patterns.get("best_asset")
        
        if best_asset and best_asset != "Unknown":
            recent = self.memory.get_recent_trades(limit=10, asset=best_asset)
            recent_losses = sum(1 for t in recent if t.get("outcome") == "LOSS")
            if recent_losses >= 7: # 70% loss rate recently
                page = self._read_page(f"Asset_{best_asset}")
                resolution = f"Contradiction resolved: {best_asset} is historically best, but currently failing (7/10 recent losses)."
                page["contradictions"].append(resolution)
                self._write_page(f"Asset_{best_asset}", page)
                resolutions.append(resolution)
                
        return resolutions

    def synthesize(self) -> List[str]:
        """
        Find unnamed patterns across sessions.
        """
        synthesis = []
        
        # Look for overconfidence pattern
        conn = self.memory._get_conn()
        rows = conn.execute("SELECT outcome FROM trades WHERE outcome IS NOT NULL ORDER BY id DESC LIMIT 20").fetchall()
        outcomes = [r["outcome"] for r in rows]
        
        # Pattern: Do we lose immediately after a 3-win streak?
        win_streak = 0
        loss_after_streak = 0
        streak_count = 0
        
        for i in range(len(outcomes) - 1):
            if outcomes[i] == "WIN":
                win_streak += 1
            else:
                if win_streak >= 3 and outcomes[i] == "LOSS":
                    loss_after_streak += 1
                if win_streak >= 3:
                    streak_count += 1
                win_streak = 0
                
        if streak_count >= 3 and (loss_after_streak / streak_count) >= 0.7:
            page = self._read_page("Psychology_Meta")
            pattern = "Overconfidence: 70%+ chance of loss immediately following a 3+ win streak. Consider reducing size after 3 wins."
            if pattern not in page.get("patterns", []):
                page["patterns"].append(pattern)
                self._write_page("Psychology_Meta", page)
                synthesis.append(pattern)
                
        return synthesis

    def challenge(self, proposed_trade: Dict, current_regime: str) -> str:
        """
        Push back on a trade using historical evidence (like /obsidian-challenge).
        """
        asset = proposed_trade.get("asset")
        action = proposed_trade.get("action")
        
        if not asset or not action or not current_regime:
            return ""
            
        contradictions = self.memory.get_contradiction_report(asset, action, current_regime)
        if contradictions:
            return "CHALLENGE:\n" + "\n".join(f"- {c}" for c in contradictions)
            
        return ""
