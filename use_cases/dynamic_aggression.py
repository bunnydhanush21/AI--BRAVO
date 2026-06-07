import logging

log = logging.getLogger("DynamicAggression")

class DynamicAggressionController:
    """
    AAMIES Dynamic Aggression Controller.
    Detects market mode from the Regime Engine and shifts the system's
    aggression level (Conservative, Balanced, Aggressive).
    This dynamically alters position sizing and risk tolerance.
    """

    def __init__(self):
        self.current_mode = "Balanced"
        self.risk_multiplier = 1.0

    def evaluate_regime(self, regime_state: str, volatility_regime: str) -> float:
        """
        Determines the risk multiplier based on the market regime.
        - Trend / High Volatility -> Aggressive (1.5x)
        - Range / Low Volatility -> Balanced (1.0x)
        - Panic / Compression -> Conservative (0.5x)
        """
        state = regime_state.lower()
        vol = volatility_regime.lower()
        
        if state in ["panic", "compression", "exhaustion"] or vol == "extreme":
            self.current_mode = "Conservative"
            self.risk_multiplier = 0.5
            log.info(f"Aggression shifted to CONSERVATIVE (0.5x) due to Regime: {state.upper()}")
            
        elif state == "trend" and vol in ["high", "expansion"]:
            self.current_mode = "Aggressive"
            self.risk_multiplier = 1.5
            log.info(f"Aggression shifted to AGGRESSIVE (1.5x) due to Regime: {state.upper()}")
            
        else:
            self.current_mode = "Balanced"
            self.risk_multiplier = 1.0
            
        return self.risk_multiplier
