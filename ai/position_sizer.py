import logging

log = logging.getLogger("PositionSizer")

class PositionSizer:
    """
    Dynamic Position Sizing based on the Kelly Criterion.
    """
    def __init__(self, trade_analyzer=None):
        self.analyzer = trade_analyzer
        self.max_kelly_fraction = 0.25  # Quarter Kelly for safety
        self.max_lots_per_trade = 2.0
        self.min_lots = 0.01

    def calculate_lot_size(self, balance: float, sl_pips: float, pip_value: float = 10.0, fallback_risk_pct: float = 0.01) -> float:
        """
        Calculate lot size using Kelly Criterion based on recent performance.
        lot = (balance * kelly_pct) / (sl_pips * pip_value_per_lot)
        """
        if sl_pips <= 0:
            return self.min_lots

        # Default to fallback risk
        risk_pct = fallback_risk_pct

        if self.analyzer:
            metrics = self.analyzer.compute_session_metrics()
            win_rate = metrics.get("win_rate", 0) / 100.0
            avg_win = metrics.get("avg_win", 0)
            avg_loss = metrics.get("avg_loss", 0)

            if win_rate > 0 and avg_win > 0 and avg_loss > 0:
                # Kelly Formula: W - ((1 - W) / R)
                # W = Win Probability, R = Win/Loss Ratio
                w_l_ratio = avg_win / avg_loss
                kelly_pct = win_rate - ((1.0 - win_rate) / w_l_ratio)
                
                # Use a fraction of Kelly for risk management
                adj_kelly = kelly_pct * self.max_kelly_fraction
                
                if adj_kelly > 0:
                    # Cap risk per trade at max 5% even if Kelly says higher
                    risk_pct = min(adj_kelly, 0.05)
                    log.debug(f"Kelly Sizing: WR={win_rate:.2f}, W/L={w_l_ratio:.2f} -> Risk Pct={risk_pct*100:.2f}%")
                else:
                    # Negative expected value -> minimum risk
                    risk_pct = 0.001
                    log.debug(f"Kelly Sizing: Negative EV (Kelly={kelly_pct:.4f}). Minimizing risk.")

        risk_usd = balance * risk_pct
        raw_lot = risk_usd / (sl_pips * pip_value)
        
        # Apply strict limits
        lot = max(self.min_lots, min(round(raw_lot, 2), self.max_lots_per_trade))
        return lot
