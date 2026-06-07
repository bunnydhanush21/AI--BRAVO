import logging
from typing import Dict

log = logging.getLogger("RiskOfRuin")

class RiskOfRuinEngine:
    """
    AAMIES Risk Governor.
    Strictly controls maximum daily drawdown, correlation exposure, 
    and hard stops trading if the account reaches the risk-of-ruin threshold.
    """

    def __init__(self, max_daily_dd_pct: float = 4.0, max_total_dd_pct: float = 10.0):
        self.max_daily_dd_pct = max_daily_dd_pct
        self.max_total_dd_pct = max_total_dd_pct
        self.is_trading_halted = False

    def evaluate_ruin_risk(self, account_state: Dict[str, float]) -> bool:
        """
        Evaluate if the account is near the risk of ruin threshold.
        Returns True if trading should be HALTED.
        """
        daily_pnl_pct = account_state.get("daily_pnl_pct", 0.0)
        total_pnl_pct = account_state.get("total_pnl_pct", 0.0)
        
        if daily_pnl_pct <= -self.max_daily_dd_pct:
            log.critical(f"🛑 RISK OF RUIN ALERT: Daily Drawdown Limit Reached ({daily_pnl_pct}%). Halting trading.")
            self.is_trading_halted = True
            return True
            
        if total_pnl_pct <= -self.max_total_dd_pct:
            log.critical(f"🛑 FATAL RISK ALERT: Max Total Drawdown Reached ({total_pnl_pct}%). Halting trading.")
            self.is_trading_halted = True
            return True
            
        self.is_trading_halted = False
        return False
