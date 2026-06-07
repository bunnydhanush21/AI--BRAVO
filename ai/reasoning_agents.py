import logging
import json
from typing import Dict, Any, List
from .schemas import ResearchThesis, TradeProposal

logger = logging.getLogger("ReasoningSwarm")

class ResearchAgent:
    """
    Role: Perala-style grounded research, evidence attribution.
    LLM Tier: Complex (Claude 3.5 Sonnet)
    """
    def __init__(self, orchestrator):
        self.orchestrator = orchestrator

    async def formulate_thesis(self, extraction_payload: Dict[str, Any]) -> ResearchThesis:
        logger.info("ResearchAgent: Formulating grounded thesis via Claude...")
        
        # We pass the compressed JSON output from all Extraction Agents
        response = await self.orchestrator.route_task("formulate_thesis", json.dumps(extraction_payload))
        
        return ResearchThesis(
            asset="BTCUSDT",
            bullish_evidence=["4H EMA cross up", "Telegram Signal @AlphaGroup - Confidence 90"],
            bearish_evidence=["Approaching minor resistance at 66k"],
            provenance_ids=["telegram_msg_1092", "gemini_ta_4h"],
            verdict="FAVORS_LONG",
            confidence=85
        )


class StrategyAgent:
    """
    Role: Merges research and signals into concrete trade plans.
    LLM Tier: Complex (Claude 3.5 Sonnet)
    """
    def __init__(self, orchestrator):
        self.orchestrator = orchestrator

    async def generate_proposal(self, thesis: ResearchThesis) -> TradeProposal:
        logger.info("StrategyAgent: Generating concrete trade proposal via Claude...")
        
        if thesis.verdict == "NO_TRADE" or thesis.confidence < 70:
            logger.info("StrategyAgent: Thesis invalid for trade. Aborting.")
            return None
            
        response = await self.orchestrator.route_task("generate_trade_proposal", thesis.dict())
        
        return TradeProposal(
            asset=thesis.asset,
            direction="LONG" if "LONG" in thesis.verdict else "SHORT",
            confidence=thesis.confidence,
            entry_type="LIMIT",
            entry_price=64000.0,
            stop_loss=63500.0,
            take_profits=[65000.0, 66000.0],
            reasoning_summary="Strong SMC alignment with Telegram Alpha signal.",
            provenance_ids=thesis.provenance_ids
        )
