import os
import json
import logging
from typing import Dict, Any, List
from openai import AsyncOpenAI
from pydantic import BaseModel, Field

log = logging.getLogger("MarketAnalyst")

class AnalysisResult(BaseModel):
    is_favorable: bool = Field(description="True if market structure supports the signal direction")
    market_context: str = Field(description="Brief explanation of current market structure (trend, SR levels)")
    confidence_modifier: float = Field(description="Multiplier from 0.0 to 1.5 based on how well the market supports the signal")
    suggested_action: str = Field(description="EXECUTE, REJECT, or HOLD")

PROMPT = """
You are an expert Autonomous Quantitative Trader (ATLAS).
You are scanning the market for a potential setup. You will be provided with:
1. Recent OHLCV candle data (last 20 hours).
2. OMNI-INTELLIGENCE: A massive context sheet aggregating 8 different AI brains:
   - News & Macro Data
   - Quant Regime & Microstructure Order Flow
   - Telegram Consensus & EA Intelligence
   - Market Sentiment

Analyze the market structure, support/resistance, and trend. Weigh the conflicting intelligence data (e.g. prioritize Microstructure for short-term entries, but heed Macro for overall bias).
If you find a valid setup, suggest a direction (BUY/SELL), entry, SL, TP, and a confidence modifier (0.0 to 1.5).
If the market is choppy, intelligence is conflicting, or the setup is weak, return suggested_action: HOLD.

Return a JSON object matching the provided schema.
"""

class ContextualMarketAnalyst:
    """Evaluates parsed signals against real-time market data to validate them."""

    def __init__(self, exchange_client, global_aggregator=None):
        self.exchange = exchange_client
        self.global_aggregator = global_aggregator
        
        provider = os.getenv("LLM_PROVIDER", "anthropic").lower()
        api_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
        base_url = "https://openrouter.ai/api/v1" if os.getenv("OPENROUTER_API_KEY") else None
        
        # Default to a highly capable reasoning model for analysis
        self.model = os.getenv("LLM_MODEL") or "anthropic/claude-3-5-sonnet-20240620"

        client_args = {"api_key": api_key}
        if base_url:
            client_args["base_url"] = base_url

        self.client = AsyncOpenAI(**client_args) if api_key else None

    async def fetch_context(self, asset: str) -> List[Dict]:
        """Fetches recent candles to provide context to the LLM."""
        try:
            # Fetch last 50 candles on 1h timeframe
            candles = await self.exchange.get_candles(asset, interval="1h", count=50)
            return candles
        except Exception as e:
            log.warning(f"Failed to fetch market context for {asset}: {e}")
            return []

    async def analyze_context(self, exploratory_signal: Dict[str, Any]) -> Dict[str, Any]:
        """Uses LLM to evaluate the market and generate an autonomous trade setup."""
        if not self.client:
            log.warning("LLM client not configured. Skipping market analysis.")
            return {"is_favorable": True, "confidence_modifier": 1.0, "market_context": "LLM Disabled", "suggested_action": "HOLD"}

        asset = exploratory_signal.get("asset")
        if not asset:
            return {"is_favorable": False, "confidence_modifier": 0.0, "market_context": "No asset provided", "suggested_action": "HOLD"}

        candles = await self.fetch_context(asset)
        
        compressed_candles = [
            f"T:{c['t']} O:{c['open']:.5f} H:{c['high']:.5f} L:{c['low']:.5f} C:{c['close']:.5f}" 
            for c in candles[-20:]
        ]
        
        omni_intelligence = "No advanced intelligence available."
        if self.global_aggregator:
            omni_intelligence = await self.global_aggregator.gather_all_context(asset)

        payload = {
            "asset": asset,
            "recent_price_action": compressed_candles,
            "omni_intelligence": omni_intelligence
        }

        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": PROMPT},
                    {"role": "user", "content": f"Analyze this setup:\n{json.dumps(payload, indent=2)}"}
                ],
                temperature=0.1,
                response_format={"type": "json_object"}
            )
            
            raw_content = response.choices[0].message.content.strip()
            if raw_content.startswith("```json"):
                raw_content = raw_content[7:-3]
            elif raw_content.startswith("```"):
                raw_content = raw_content[3:-3]

            result = json.loads(raw_content)
            log.info(f"Market Analysis for {asset}: {result.get('suggested_action')} (Mod: {result.get('confidence_modifier')})")
            return result

        except Exception as e:
            log.error(f"Market analysis failed: {e}")
            return {"is_favorable": True, "confidence_modifier": 1.0, "market_context": "Analysis Error", "suggested_action": "EXECUTE"}
