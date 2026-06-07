import logging
from typing import Dict, Any, Tuple

log = logging.getLogger("RiskManager")

class RiskManager:
    """
    Handles Drawdown Protection, Portfolio Exposure Caps, and Dynamic Position Sizing.
    """

    def __init__(self, exchange, learning_engine=None, max_daily_dd_pct: float = 4.0, max_total_dd_pct: float = 8.0):
        self.exchange = exchange
        self.learning_engine = learning_engine
        self.max_daily_dd_pct = max_daily_dd_pct
        self.max_total_dd_pct = max_total_dd_pct
        self.trading_halted = False
        self.halt_reason = None

    def _check_drawdown_limits(self) -> bool:
        """Checks if current drawdown exceeds hard limits."""
        if self.trading_halted:
            return False

        daily_metrics = self.exchange.get_daily_pnl()
        total_metrics = self.exchange.get_total_drawdown()

        daily_pnl_pct = daily_metrics.get("daily_pnl_pct", 0)
        total_dd_pct = total_metrics.get("drawdown_pct", 0)

        # Negative daily PnL is a daily drawdown
        if daily_pnl_pct < -self.max_daily_dd_pct:
            self.trading_halted = True
            self.halt_reason = f"Daily Drawdown Limit Hit ({daily_pnl_pct:.2f}%)"
            log.warning(f"🚨 {self.halt_reason}")
            return False

        if total_dd_pct > self.max_total_dd_pct:
            self.trading_halted = True
            self.halt_reason = f"Total Drawdown Limit Hit ({total_dd_pct:.2f}%)"
            log.warning(f"🚨 {self.halt_reason}")
            return False

        return True

    def calculate_position_size(self, scored_signal: Dict[str, Any]) -> Tuple[bool, float]:
        """
        Dynamically sizes a position based on AI confidence.
        Base risk is 1%, modulated by confidence (e.g. 50% conf = 0.5% risk, 90% conf = 0.9% risk).
        """
        if not self._check_drawdown_limits():
            log.warning(f"Trade rejected: {self.halt_reason}")
            return False, 0.0

        asset = scored_signal.get("asset")
        confidence = scored_signal.get("final_confidence", 0.5)
        
        # Max risk per trade (dynamically adjusted by the learning engine, default 0.25% for small accounts)
        base_risk_pct = 0.0025 
        if self.learning_engine:
            base_risk_pct = self.learning_engine.get_param("max_risk_per_trade_pct", 0.0025)
        
        # Aggressive Growth Mode Scaling
        tqi_score = scored_signal.get("tqi_score", "A")
        tqi_multiplier = 1.0
        
        import os
        is_aggressive_mode = os.getenv("AGGRESSIVE_MODE", "true").lower() == "true"
        
        if is_aggressive_mode:
            if tqi_score == "S+":
                tqi_multiplier = 3.0
                log.info(f"🔥 AGGRESSIVE MODE: S+ Setup Detected. Scaling position size by {tqi_multiplier}x")
            elif tqi_score == "S":
                tqi_multiplier = 2.0
                log.info(f"🔥 AGGRESSIVE MODE: S Setup Detected. Scaling position size by {tqi_multiplier}x")
                
        # Dynamic risk based on confidence score and TQI multiplier
        dynamic_risk_pct = base_risk_pct * confidence * tqi_multiplier

        # Calculate lot size based on stop loss distance
        sl_price = scored_signal.get("sl")
        entry_price = scored_signal.get("entry")
        
        # Fallback if specific prices aren't provided (e.g. market execution)
        if not sl_price or not entry_price:
            sl_pips = 20.0  # Default assumed risk distance
        else:
            # Simplistic pip calculation - in production, this needs precision multiplier per asset
            sl_dist = abs(entry_price - sl_price)
            pip_multiplier = 0.0001 if entry_price < 50 else 1.0
            sl_pips = max(sl_dist / pip_multiplier, 10.0) 

        # Call exchange to calculate exact lots based on the dynamic risk %
        # In a real implementation, this would use the cTrader API's exact pip value
        # For now, we simulate the calculation logic
        balance = self.exchange.get_user_state_sync().get("balance", 100000.0)
        risk_usd = balance * dynamic_risk_pct
        pip_value_per_lot = 10.0 # Assumed standard
        
        raw_lot = risk_usd / (sl_pips * pip_value_per_lot)
        lot_size = max(0.01, min(round(raw_lot, 2), 10.0))

        log.info(f"Risk calc for {asset}: Conf {confidence:.2f} -> Risk {dynamic_risk_pct*100:.2f}% -> Size {lot_size} lots")
        return True, lot_size
