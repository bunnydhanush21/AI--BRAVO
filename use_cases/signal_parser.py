import os
import logging
import json
from typing import Optional
from pydantic import BaseModel, Field
from openai import AsyncOpenAI

log = logging.getLogger("SignalParser")

class ParsedSignal(BaseModel):
    is_valid_signal: bool = Field(description="True if this message is a trading signal, False if it is spam or conversation.")
    asset: Optional[str] = Field(None, description="The trading asset/pair (e.g. EURUSD, BTCUSDT)")
    direction: Optional[str] = Field(None, description="BUY or SELL")
    entry: Optional[float] = Field(None, description="Entry price. Null if market execution.")
    sl: Optional[float] = Field(None, description="Stop Loss price.")
    tp: Optional[float] = Field(None, description="Take Profit price.")
    leverage: Optional[int] = Field(None, description="Suggested leverage if specified, otherwise null.")
    confidence: Optional[float] = Field(None, description="Confidence score from 0.0 to 1.0 based on signal clarity and setup.")
    rationale: Optional[str] = Field(None, description="Brief explanation of the extracted parameters.")

PROMPT = """
You are an expert AI Trading Assistant. Your job is to extract precise trading parameters from Telegram messages.
If the message is spam, casual conversation, or lacks clear trading parameters, set is_valid_signal to false.

Extract: asset, direction, entry, stop loss, take profit, leverage, and confidence.
Return the result strictly as a JSON object matching the provided schema.
"""

class SignalParser:
    """Uses LLMs to parse and structure unstructured Telegram signals."""

    def __init__(self):
        provider = os.getenv("LLM_PROVIDER", "anthropic").lower()
        api_key = None
        base_url = None
        self.model = os.getenv("LLM_MODEL")

        if provider == "openai":
            api_key = os.getenv("OPENAI_API_KEY")
            if not self.model: self.model = "gpt-4o"
        elif provider == "anthropic":
            # Using OpenRouter or direct for Claude if supported by AsyncOpenAI wrapper
            # For simplicity in this parser, if anthropic is specified, we assume OpenRouter
            # as native anthropic requires a different SDK. 
            api_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
            base_url = "https://openrouter.ai/api/v1" if os.getenv("OPENROUTER_API_KEY") else None
            if not self.model: self.model = "anthropic/claude-3-5-sonnet-20240620"
        elif provider == "google":
            api_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("GOOGLE_API_KEY")
            base_url = "https://openrouter.ai/api/v1" if os.getenv("OPENROUTER_API_KEY") else None
            if not self.model: self.model = "google/gemini-1.5-pro"
        else:
            api_key = os.getenv("OPENROUTER_API_KEY")
            base_url = "https://openrouter.ai/api/v1"
            if not self.model: self.model = "google/gemini-1.5-pro"

        if not api_key:
            log.warning("No LLM API Key found for SignalParser. Parsing will fail.")

        client_args = {"api_key": api_key}
        if base_url:
            client_args["base_url"] = base_url

        self.client = AsyncOpenAI(**client_args)
        
    async def parse(self, text: str) -> Optional[dict]:
        """Parses raw text into a structured dictionary."""
        try:
            # We use JSON mode if supported, or rely on prompt engineering
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": PROMPT},
                    {"role": "user", "content": f"Parse this message:\n\n{text}"}
                ],
                temperature=0.0,
                response_format={"type": "json_object"}
            )
            
            raw_content = response.choices[0].message.content.strip()
            
            if raw_content.startswith("```json"):
                raw_content = raw_content[7:-3]
            elif raw_content.startswith("```"):
                raw_content = raw_content[3:-3]

            data = json.loads(raw_content)
            
            # Basic validation
            if not data.get("is_valid_signal"):
                log.info("Message determined to be spam/invalid by LLM.")
                return None
                
            if not data.get("asset") or not data.get("direction"):
                log.warning(f"Parsed signal missing critical fields: {data}")
                return None
                
            return data
            
        except Exception as e:
            log.error(f"Signal parsing failed: {e}")
            return None
