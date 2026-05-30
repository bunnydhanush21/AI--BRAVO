import logging
from typing import Dict, Any, List

log = logging.getLogger("LearningEngine")

class ContinuousLearningEngine:
    """
    Autonomous self-improvement loop for ATLAS.
    Analyzes historical trade outcomes from SQLite and dynamically 
    adjusts risk and confidence parameters to adapt to market conditions.
    """

    EVAL_INTERVAL = 5  # Evaluate after every 5 closed trades
    MIN_SAMPLE_SIZE = 10

    def __init__(self, db_repo):
        self.db_repo = db_repo
        
        # Dynamic parameters that the system uses (starts with defaults)
        self.params = {
            "min_confidence_threshold": 0.40,  # 40%
            "max_risk_per_trade_pct": 0.01,    # 1%
            "sl_multiplier": 1.0,              # Multiplier for SL distance
        }
        
        self.trades_since_eval = 0

    def get_param(self, key: str, default: Any = None) -> Any:
        return self.params.get(key, default)

    def feedback_trade_closed(self, ticket: int, asset: str, direction: str, entry: float, close: float, pnl_usd: float, pnl_pct: float, duration: int, confidence: float):
        """Called by Strategy Engine when a trade closes."""
        # 1. Log trade to SQLite
        self.db_repo.log_trade(ticket, asset, direction, entry, close, pnl_usd, pnl_pct, duration, confidence)
        log.info(f"Trade {ticket} logged to memory. PnL: {pnl_pct*100:.2f}%")
        
        self.trades_since_eval += 1
        
        # 2. Check if we need to run an evaluation
        if self.trades_since_eval >= self.EVAL_INTERVAL:
            self.trades_since_eval = 0
            self._evaluate_performance()

    def _evaluate_performance(self):
        """Analyzes recent trades and adjusts parameters if degradation is detected."""
        trades = self.db_repo.get_recent_trades(limit=50)
        
        if len(trades) < self.MIN_SAMPLE_SIZE:
            log.info(f"Skipping learning evaluation. Not enough trades in memory ({len(trades)}/{self.MIN_SAMPLE_SIZE})")
            return
            
        wins = [t for t in trades if t["pnl_usd"] > 0]
        losses = [t for t in trades if t["pnl_usd"] <= 0]
        
        win_rate = len(wins) / len(trades) if trades else 0
        
        log.info(f"🧠 Running Continuous Learning Eval. Win Rate: {win_rate*100:.1f}%")
        
        # Scenario A: Degrading Performance (Win rate dropping below 40%)
        if win_rate < 0.40:
            current_conf = self.params["min_confidence_threshold"]
            new_conf = min(current_conf + 0.10, 0.80) # Raise the bar, max 80%
            
            if current_conf != new_conf:
                self.params["min_confidence_threshold"] = new_conf
                self.db_repo.log_adjustment("min_confidence_threshold", current_conf, new_conf, f"Win rate dropped to {win_rate*100:.1f}%. Raising confidence threshold to block marginal trades.")
                log.warning(f"📉 Degradation detected. Raising min confidence to {new_conf*100}%")
                
            current_risk = self.params["max_risk_per_trade_pct"]
            new_risk = max(current_risk * 0.8, 0.0025) # Cut risk by 20%
            if current_risk != new_risk:
                self.params["max_risk_per_trade_pct"] = new_risk
                self.db_repo.log_adjustment("max_risk_per_trade_pct", current_risk, new_risk, "Reducing position sizing due to poor performance.")
                
        # Scenario B: Strong Performance (Win rate above 60%)
        elif win_rate > 0.60:
            current_risk = self.params["max_risk_per_trade_pct"]
            new_risk = min(current_risk * 1.1, 0.02) # Increase risk slowly up to 2%
            
            if current_risk != new_risk:
                self.params["max_risk_per_trade_pct"] = new_risk
                self.db_repo.log_adjustment("max_risk_per_trade_pct", current_risk, new_risk, f"Win rate strong at {win_rate*100:.1f}%. Cautiously increasing risk allocation.")
                log.info(f"📈 Strong performance. Increasing max risk to {new_risk*100:.2f}%")
                
            # If we're performing great, we might lower the confidence threshold slightly to catch more trades
            current_conf = self.params["min_confidence_threshold"]
            new_conf = max(current_conf - 0.05, 0.35)
            if current_conf != new_conf and len(trades) < 15: # Only if trade volume is low
                self.params["min_confidence_threshold"] = new_conf
                self.db_repo.log_adjustment("min_confidence_threshold", current_conf, new_conf, "High win rate but low volume. Relaxing threshold to capture more opportunities.")
