"""
ai/north_star.py — AI Bravo Persistent Memory Context Builder

Inspired by the obsidian-mind "North Star" concept.
Ensures the AI agent starts every decision cycle with full historical context,
preventing institutional amnesia and repeating past mistakes.
"""

from typing import Dict, Any
from ai.memory import TradingMemory

class NorthStar:
    def __init__(self, memory: TradingMemory):
        self.memory = memory

    def build_context(self) -> str:
        """
        Builds the complete North Star context string injected into the LLM prompt.
        """
        ns_data = self.memory.get_north_star_context()
        sessions = ns_data.get("sessions", [])
        adjustments = ns_data.get("adjustments", [])
        patterns = ns_data.get("patterns", {})

        lines = ["━━━ ATLAS NORTH STAR — SESSION CONTEXT ━━━"]
        lines.append("MISSION: Maximize risk-adjusted returns via multi-agent AI analysis")
        lines.append("")

        # 1. Session History
        lines.append("SESSION HISTORY (Last 5):")
        if not sessions:
            lines.append("  No previous session history available.")
        else:
            for s in sessions:
                # Calculate metrics
                win_rate = s.get("win_rate", 0) * 100
                sharpe = s.get("sharpe_ratio", 0)
                pnl = s.get("total_pnl", 0)
                trades = s.get("total_trades", 0)
                sid = s.get("session_id", "?")
                lines.append(f"  #{sid}: Win Rate {win_rate:.1f}% | Sharpe {sharpe:.2f} | ${pnl:.2f} | {trades} trades")

        lines.append("")

        # 2. Pattern Insights (from obsidian-mind's synthesis)
        lines.append("PATTERN INSIGHTS:")
        lines.append(f"  ✓ Best performance regime: {patterns.get('best_regime', 'Unknown')}")
        lines.append(f"  ⚠ Worst performance regime: {patterns.get('worst_regime', 'Unknown')} (Avoid or reduce size)")
        lines.append(f"  ★ Best performing asset: {patterns.get('best_asset', 'Unknown')}")
        
        lines.append("")

        # 3. Active Adjustments (Meta-Learning)
        lines.append("ACTIVE ADJUSTMENTS:")
        if not adjustments:
            lines.append("  None")
        else:
            for adj in adjustments:
                param = adj.get("parameter", "?")
                old = adj.get("old_value", "?")
                new = adj.get("new_value", "?")
                reason = adj.get("reason", "?")
                lines.append(f"  {param}: {new} (was {old}, Reason: {reason})")

        return "\n".join(lines)

    def get_asset_decision_history(self, asset: str) -> str:
        """
        Builds a context string for a specific asset's past decisions.
        """
        history = self.memory.get_decision_history(asset, limit=5)
        if not history:
            return f"No decision history found for {asset}."
            
        lines = [f"PAST DECISIONS FOR {asset}:"]
        for h in history:
            action = h.get("action", "")
            outcome = h.get("outcome", "")
            pnl = h.get("pnl", 0)
            rationale = h.get("rationale", "")
            regime = h.get("regime", "")
            time_str = h.get("timestamp", "").split("T")[0]
            
            lines.append(f"  [{time_str}] {action} in {regime} -> {outcome} (${pnl:.2f})")
            if rationale:
                # Truncate rationale if it's too long
                trunc_rat = rationale[:100] + "..." if len(rationale) > 100 else rationale
                lines.append(f"    Reasoning: {trunc_rat}")
                
        return "\n".join(lines)
