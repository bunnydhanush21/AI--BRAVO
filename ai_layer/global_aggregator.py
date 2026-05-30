import asyncio
import logging
from typing import Dict, Any

log = logging.getLogger("GlobalAggregator")

class GlobalContextAggregator:
    """
    Pings all 8 intelligence brains concurrently to build a massive, 
    God-View context sheet for ATLAS before making a trade decision.
    """

    def __init__(self, 
                 news_brain=None, 
                 quant_intel=None, 
                 strategy_evolver=None, 
                 ea_intel=None, 
                 sentiment_brain=None, 
                 macro_brain=None, 
                 microstructure=None, 
                 telegram_brain=None):
                 
        self.news_brain = news_brain
        self.quant_intel = quant_intel
        self.strategy_evolver = strategy_evolver
        self.ea_intel = ea_intel
        self.sentiment_brain = sentiment_brain
        self.macro_brain = macro_brain
        self.microstructure = microstructure
        self.telegram_brain = telegram_brain

    async def gather_all_context(self, asset: str) -> str:
        """
        Gathers intelligence from all available brains.
        If a brain is missing or fails, it degrades gracefully.
        """
        log.info(f"🧠 Aggregating Global Intelligence for {asset}...")
        
        context_parts = []
        
        # 1. News Intelligence
        if self.news_brain:
            try:
                # Assuming get_trading_context is async
                news_ctx = await self.news_brain.get_trading_context()
                context_parts.append(f"=== NEWS INTELLIGENCE ===\n{news_ctx}")
            except Exception as e:
                log.error(f"NewsBrain failed: {e}")

        # 2. Quant Intelligence (Regime Analysis)
        if self.quant_intel:
            try:
                # quant_intel usually returns dict or string
                quant_ctx = self.quant_intel.get_regime(asset)
                context_parts.append(f"=== QUANT INTELLIGENCE (REGIME) ===\n{quant_ctx}")
            except Exception as e:
                log.error(f"QuantIntel failed: {e}")

        # 3. EA Consensus
        if self.ea_intel:
            try:
                ea_ctx = self.ea_intel.get_consensus(asset)
                context_parts.append(f"=== EXPERT ADVISOR (EA) CONSENSUS ===\n{ea_ctx}")
            except Exception as e:
                log.error(f"EA Intel failed: {e}")

        # 4. Market Sentiment (Fear/Greed)
        if self.sentiment_brain:
            try:
                sent_ctx = self.sentiment_brain.get_sentiment_summary()
                context_parts.append(f"=== MARKET SENTIMENT (FEAR/GREED) ===\n{sent_ctx}")
            except Exception as e:
                log.error(f"SentimentBrain failed: {e}")

        # 5. Macro Brain (Central Banks)
        if self.macro_brain:
            try:
                macro_ctx = self.macro_brain.get_macro_context()
                context_parts.append(f"=== MACRO & CENTRAL BANK CONTEXT ===\n{macro_ctx}")
            except Exception as e:
                log.error(f"MacroBrain failed: {e}")

        # 6. Microstructure (Order Flow)
        if self.microstructure:
            try:
                micro_ctx = self.microstructure.get_order_flow(asset)
                context_parts.append(f"=== MICROSTRUCTURE & ORDER FLOW ===\n{micro_ctx}")
            except Exception as e:
                log.error(f"Microstructure failed: {e}")

        # 7. Telegram Consensus (Human Intelligence)
        if self.telegram_brain:
            try:
                tg_ctx = self.telegram_brain.get_consensus(asset)
                context_parts.append(f"=== TELEGRAM HUMAN CONSENSUS ===\n{tg_ctx}")
            except Exception as e:
                log.error(f"TelegramBrain failed: {e}")

        # Combine everything
        if not context_parts:
            return "NO ADVANCED INTELLIGENCE AVAILABLE."
            
        return "\n\n".join(context_parts)
        
    def get_structured_snapshot(self) -> Dict[str, Any]:
        """
        Returns a synchronous, structured JSON snapshot of all 8 brains
        for the dashboard frontend to visualize.
        """
        snapshot = {
            "news": [],
            "quant": {},
            "ea_consensus": {},
            "sentiment": {},
            "macro": {},
            "microstructure": {},
            "telegram": {}
        }
        
        if self.news_brain:
            try:
                # Synchronous access to cached events
                snapshot["news"] = [e.to_dict() for e in self.news_brain._events][-5:] if hasattr(self.news_brain, "_events") else []
            except: pass
            
        if self.quant_intel:
            try:
                snapshot["quant"] = self.quant_intel.get_last_report() if hasattr(self.quant_intel, "get_last_report") else {}
            except: pass
            
        if self.sentiment_brain:
            try:
                snapshot["sentiment"] = dict(self.sentiment_brain.active_sentiment) if hasattr(self.sentiment_brain, "active_sentiment") else {}
            except: pass
            
        return snapshot
