import logging
from .schemas import TradeProposal

logger = logging.getLogger("SafetySwarm")

class RiskGovernor:
    """
    Role: Mathematical veto engine. No LLMs used here for safety.
    """
    def __init__(self, max_daily_drawdown: float = 5.0, max_risk_per_trade: float = 1.0):
        self.max_daily_drawdown = max_daily_drawdown
        self.max_risk_per_trade = max_risk_per_trade
        self.current_drawdown = 0.0

    def evaluate_proposal(self, proposal: TradeProposal) -> bool:
        logger.info(f"RiskGovernor: Evaluating {proposal.asset} {proposal.direction} proposal...")
        
        if self.current_drawdown >= self.max_daily_drawdown:
            logger.warning("RiskGovernor: VETO. Max daily drawdown breached.")
            return False
            
        # Basic position sizing math placeholder
        risk_distance = abs(proposal.entry_price - proposal.stop_loss)
        if risk_distance == 0:
            logger.warning("RiskGovernor: VETO. Invalid Stop Loss distance.")
            return False
            
        logger.info("RiskGovernor: APPROVED.")
        return True


class ConsensusEngine:
    """
    Role: Weighted mathematical formula combining Strategy Agent's confidence, 
    Telegram Agent's source score, and Risk Governor's limits into a final GO/NO-GO.
    """
    def __init__(self, risk_governor: RiskGovernor):
        self.risk_governor = risk_governor

    def get_final_verdict(self, proposal: TradeProposal, source_reputation: int) -> bool:
        logger.info("ConsensusEngine: Calculating final Swarm alignment...")
        
        # 1. Base Confidence Check
        if proposal.confidence < 75:
            logger.info("ConsensusEngine: REJECTED. Low strategy confidence.")
            return False
            
        # 2. Source Reputation Weighting
        if source_reputation < 50:
            logger.info("ConsensusEngine: REJECTED. Source reputation too low.")
            return False
            
        # 3. Final Mathematical Veto
        return self.risk_governor.evaluate_proposal(proposal)
