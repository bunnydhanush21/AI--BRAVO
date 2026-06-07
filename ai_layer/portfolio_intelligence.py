import logging
from typing import List, Dict, Any

log = logging.getLogger("PortfolioBrain")

class PortfolioBrainEngine:
    """
    AAMIES Portfolio Brain Engine.
    Handles asset allocation, correlation exposure matrices, 
    and multi-asset position sizing logic.
    """

    def __init__(self, base_risk_pct: float = 0.01):
        self.base_risk_pct = base_risk_pct
        self.exposure_matrix = {}

    def calculate_position_size(self, account_balance: float, sl_pct: float, aggression_multiplier: float) -> float:
        """
        Calculate optimal position size based on balance, risk limits, and dynamic aggression.
        Uses a fractional Kelly or fixed fractional approach.
        """
        if sl_pct <= 0:
            log.warning("Stop loss percentage is zero or negative. Using default 1% risk.")
            sl_pct = 0.01
            
        # Target risk amount in USD
        risk_amount = account_balance * self.base_risk_pct * aggression_multiplier
        
        # Required volume to meet the risk amount given the stop loss distance
        position_size = risk_amount / sl_pct
        
        log.debug(f"Calculated Position Size: {position_size} (Risk: ${risk_amount:.2f}, Mult: {aggression_multiplier})")
        return position_size

    def check_correlation_exposure(self, asset: str, current_positions: List[Dict[str, Any]]) -> bool:
        """
        Checks if adding this asset violates correlation exposure limits.
        E.g., prevent holding long EURUSD, long GBPUSD, and short USDCHF simultaneously
        if the combined USD exposure is too high.
        """
        # Simplified correlation check for Phase 1
        usd_exposure = 0
        crypto_exposure = 0
        
        for pos in current_positions:
            symbol = pos.get("symbol", "")
            direction = pos.get("direction", "BUY").upper()
            
            # Very basic exposure tracking
            if "USD" in symbol:
                usd_exposure += 1 if direction == "BUY" else -1
            if symbol.endswith("USDT"):
                crypto_exposure += 1
                
        # Hard limits
        if ("USD" in asset) and abs(usd_exposure) >= 3:
            log.warning(f"Correlation limit reached for USD block. Rejecting {asset}.")
            return False
            
        if asset.endswith("USDT") and crypto_exposure >= 4:
            log.warning(f"Crypto exposure limit reached. Rejecting {asset}.")
            return False
            
        return True
