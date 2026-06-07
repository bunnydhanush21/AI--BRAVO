import time
from datetime import datetime
import logging
from typing import Dict, List, Tuple, Optional
import numpy as np

from ai.risk_overlay import RiskOverlay

log = logging.getLogger("PreTradeValidator")

class PreTradeValidator:
    """
    Unified one-pass validator for AI trade decisions.
    Merges old SignalEngine rules (confidence, RR) and GuardPipeline rules 
    (cooldowns, drawdowns, spreads) into a single synchronous check.
    """
    
    def __init__(self, allowed_assets: List[str] = None):
        self.allowed_assets = set(s.upper() for s in (allowed_assets or []))
        
        # Guard configurations
        self.max_lots = 1.0
        self.cooldown_seconds = 300
        self.max_open_positions = 5
        self.max_drawdown_pct = 10.0
        self.max_atr_limit = 0.0050
        self.blocked_hours = [0] # 00:00 UTC rollover
        
        # State
        self._last_trade: Dict[str, float] = {}
        
        # Phase 3.5: Bridgewater-style Risk Overlay
        self._risk_overlay = RiskOverlay()
        self._last_overlay_verdict: Optional[Dict] = None
        
    def record_execution(self, asset: str):
        self._last_trade[asset] = time.time()
        
    def validate(self, decision: Dict, context: Dict) -> Tuple[bool, str]:
        """
        Validate a raw trade decision from ATLAS.
        Returns (passed, reason_if_failed)
        """
        action = decision.get("action", "").upper()
        if action not in ["BUY", "SELL"]:
            return False, f"Invalid action: {action}"
            
        asset = decision.get("asset", "").upper()
        
        # 1. Signal Rules (formerly in signal_engine / parse_full_response)
        confidence = decision.get("confidence", 0)
        if confidence < 65:
            return False, f"Confidence {confidence} < 65 minimum"
            
        rr = decision.get("risk_reward_ratio", 0)
        if rr < 1.5:
            return False, f"R:R {rr} < 1.5 minimum"
            
        # 2. Symbol Whitelist
        if self.allowed_assets and asset not in self.allowed_assets:
            return False, f"{asset} not in whitelist"
            
        # 3. Session Time
        current_hour = datetime.utcnow().hour
        if current_hour in self.blocked_hours:
            return False, f"Hour {current_hour:02d} UTC is blocked session"
            
        # 4. Drawdown check
        dd = context.get("current_drawdown_pct", 0)
        if dd >= self.max_drawdown_pct:
            return False, f"Drawdown {dd:.1f}% >= halt threshold {self.max_drawdown_pct}%"
            
        # 5. Cooldown
        last = self._last_trade.get(asset, 0)
        elapsed = time.time() - last
        if elapsed < self.cooldown_seconds:
            return False, f"{asset} in cooldown, {int(self.cooldown_seconds - elapsed)}s left"
            
        # 6. Max Open Positions
        current_pos = len(context.get("open_positions", []))
        if current_pos >= self.max_open_positions:
            return False, f"{current_pos} positions open (max {self.max_open_positions})"
            
        # 7. Spread / Volatility
        atr = context.get("current_atr", 0.0)
        if atr > self.max_atr_limit:
            return False, f"Extreme Volatility: ATR {atr:.4f} > limit {self.max_atr_limit:.4f}"
            
        # 7.5 Phase 3.5: Bridgewater-style Risk Overlay (tighten-only)
        try:
            overlay_verdict = self._risk_overlay.evaluate(
                proposed_trade=decision,
                open_positions=context.get("open_positions", []),
                historical_prices=context.get("historical_prices", {}),
                account_balance=context.get("account_balance", 0),
            )
            self._last_overlay_verdict = overlay_verdict.to_dict()
            
            if overlay_verdict.action == "VETO":
                return False, f"Risk Overlay VETO: {'; '.join(overlay_verdict.reasons)}"
            elif overlay_verdict.action == "SHRINK":
                # Shrink allocation (never grow)
                current_alloc = decision.get("allocation_pct", 0.1)
                new_alloc = min(current_alloc, overlay_verdict.adjusted_allocation_pct)
                decision["allocation_pct"] = new_alloc
                decision["rationale"] = decision.get("rationale", "") + \
                    f" | RiskOverlay shrunk allocation to {new_alloc:.3f}"
        except Exception as exc:
            log.warning("Risk Overlay evaluation failed: %s (proceeding without overlay)", exc)
            
        # 8. Portfolio Correlation Guard
        # If correlation > 0.8 with any open position, reject.
        historical_prices = context.get("historical_prices", {})
        target_prices = historical_prices.get(asset, [])
        if target_prices and len(target_prices) > 20:
            for pos in context.get("open_positions", []):
                open_asset = pos.get("coin", "").upper()
                if open_asset == asset: continue
                open_prices = historical_prices.get(open_asset, [])
                if open_prices and len(open_prices) == len(target_prices):
                    # Pearson correlation
                    corr = np.corrcoef(target_prices, open_prices)[0, 1]
                    if corr > 0.8:
                        return False, f"High correlation ({corr:.2f}) with open position {open_asset}"

        # 9. News Event Gating
        news_context = context.get("news_context", "").lower()
        if "nfp" in news_context or "fomc" in news_context or "cpi" in news_context:
            # Simple check: if high impact event is detected in context, block trades
            # In a real setup, we'd parse timestamps, but here we block if it's active in the current feed
            if "upcoming within 1h" in news_context or "high impact" in news_context:
                return False, "Blocked by High Impact News Event (NFP/FOMC/CPI)"

        # 10. Sentiment Weighting
        sentiment_context = context.get("sentiment_context", "").lower()
        alloc = decision.get("allocation_pct", 0.1)
        
        # Reduce position size if sentiment contradicts technical action
        if action == "BUY" and "bearish" in sentiment_context:
            alloc *= 0.5
            decision["rationale"] = decision.get("rationale", "") + " | Reduced size due to bearish sentiment"
        elif action == "SELL" and "bullish" in sentiment_context:
            alloc *= 0.5
            decision["rationale"] = decision.get("rationale", "") + " | Reduced size due to bullish sentiment"

        # Max Size limits (approximate based on alloc)
        if alloc > 0.15:
            alloc = 0.15  # Cap it
        decision["allocation_pct"] = alloc
            
        return True, "Passed all validations"

    def get_last_overlay_verdict(self) -> Optional[Dict]:
        """Return the last Risk Overlay verdict for UI display."""
        return self._last_overlay_verdict
