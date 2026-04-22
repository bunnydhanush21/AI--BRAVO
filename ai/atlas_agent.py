"""
ATLAS Strategy — Institution-grade LLM trading decisions powered by 
the ATLAS multi-framework financial intelligence system.

Supports: OpenAI (GPT-4), Anthropic (Claude), and Google (Gemini).
"""

import os
import json
import logging
from typing import Dict, Any

from ai.atlas_prompt import build_trading_system_prompt, build_user_prompt

logging.basicConfig(level=logging.INFO)


class ATLASStrategy:
    """
    Calls an LLM with the full ATLAS system prompt to generate 
    institution-grade trading decisions.
    
    Supports multiple LLM providers:
    - "openai"    → OpenAI GPT-4 / GPT-4o
    - "anthropic" → Anthropic Claude Sonnet / Opus
    - "google"    → Google Gemini Pro
    """

    SUPPORTED_PROVIDERS = ("openai", "anthropic", "google")

    def __init__(self, provider: str = "openai", model: str = None):
        self.provider = provider.lower()
        if self.provider not in self.SUPPORTED_PROVIDERS:
            raise ValueError(f"Unsupported provider '{provider}'. Choose from: {self.SUPPORTED_PROVIDERS}")

        self.system_prompt = build_trading_system_prompt()

        # Default model selection per provider
        self._model = model or {
            "openai": "gpt-4o",
            "anthropic": "claude-sonnet-4-20250514",
            "google": "gemini-2.5-pro",
        }.get(self.provider, "gpt-4o")

        # Validate API keys
        self._validate_api_key()
        logging.info(f"ATLAS initialized with provider={self.provider}, model={self._model}")

    def _validate_api_key(self):
        key_map = {
            "openai": "OPENAI_API_KEY",
            "anthropic": "ANTHROPIC_API_KEY",
            "google": "GOOGLE_API_KEY",
        }
        env_var = key_map[self.provider]
        if not os.getenv(env_var):
            logging.warning(f"⚠️  {env_var} not found in environment. ATLAS will not be able to call the LLM.")

    def predict(self, features: Dict[str, Any]) -> str:
        """
        Given a features dict (from the live loop), call the LLM and parse the response.
        Returns: "BUY", "SELL", or "HOLD"
        """
        # The features dict already contains everything we need
        asset = features.get("_asset", "UNKNOWN")
        account_state = features.get("_account_state", {})
        market_data = features.get("_market_data", {})
        assets = features.get("_assets", [asset])

        user_prompt = build_user_prompt(market_data, account_state, assets)

        try:
            raw_response = self._call_llm(user_prompt)
            parsed = self._parse_response(raw_response, asset)
            return parsed
        except Exception as e:
            logging.error(f"ATLAS LLM call failed: {e}")
            return "HOLD"

    def predict_full(self, account_state: dict, market_data: dict, assets: list) -> dict:
        """
        Full prediction that returns the complete ATLAS JSON response 
        with decisions for ALL assets, allocation percentages, TP/SL, etc.
        
        This is the preferred method for the main trading loop.
        """
        user_prompt = build_user_prompt(market_data, account_state, assets)

        try:
            raw_response = self._call_llm(user_prompt)
            return self._parse_full_response(raw_response)
        except Exception as e:
            logging.error(f"ATLAS full prediction failed: {e}")
            return {"trade_decisions": [], "reasoning": f"Error: {e}"}

    def _call_llm(self, user_prompt: str) -> str:
        """Route the call to the appropriate LLM provider."""
        if self.provider == "openai":
            return self._call_openai(user_prompt)
        elif self.provider == "anthropic":
            return self._call_anthropic(user_prompt)
        elif self.provider == "google":
            return self._call_google(user_prompt)

    def _call_openai(self, user_prompt: str) -> str:
        from openai import OpenAI
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        response = client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.3,
            max_tokens=4096,
            response_format={"type": "json_object"}
        )
        return response.choices[0].message.content

    def _call_anthropic(self, user_prompt: str) -> str:
        import anthropic
        client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        response = client.messages.create(
            model=self._model,
            max_tokens=4096,
            system=self.system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
            temperature=0.3
        )
        return response.content[0].text

    def _call_google(self, user_prompt: str) -> str:
        from google import genai
        client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
        full_prompt = f"{self.system_prompt}\n\n{user_prompt}"
        response = client.models.generate_content(
            model=self._model,
            contents=full_prompt,
            config=genai.types.GenerateContentConfig(
                temperature=0.3,
                max_output_tokens=4096
            )
        )
        return response.text

    def _parse_response(self, raw: str, asset: str) -> str:
        """Parse the LLM JSON response and extract the action for a specific asset."""
        try:
            # Strip markdown fences if present
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1]
                cleaned = cleaned.rsplit("```", 1)[0]

            data = json.loads(cleaned)
            decisions = data.get("trade_decisions", [])
            for d in decisions:
                if d.get("asset", "").upper() == asset.upper():
                    action = d.get("action", "hold").upper()
                    confidence = d.get("confidence", 0)
                    # Hard rule: confidence < 6 = HOLD
                    if confidence < 6:
                        return "HOLD"
                    return action
            return "HOLD"
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            logging.error(f"ATLAS parse error: {e}")
            return "HOLD"

    def _parse_full_response(self, raw: str) -> dict:
        """Parse the full ATLAS JSON response."""
        try:
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1]
                cleaned = cleaned.rsplit("```", 1)[0]
            
            data = json.loads(cleaned)
            
            # Enforce hard-coded risk rules on the parsed response
            for d in data.get("trade_decisions", []):
                confidence = d.get("confidence", 0)
                if confidence < 6:
                    d["action"] = "hold"
                    d["rationale"] = f"Overridden to HOLD: confidence {confidence} < 6 threshold"
                
                # Cap allocation
                alloc = d.get("allocation_pct", 0)
                if alloc > 0.15:
                    d["allocation_pct"] = 0.15
                    d["rationale"] += " | Allocation capped at 15%"
                    
                # Enforce minimum risk-reward
                rr = d.get("risk_reward_ratio", 0)
                if rr < 1.5 and d.get("action") in ("buy", "sell"):
                    d["action"] = "hold"
                    d["rationale"] += f" | Overridden: R:R {rr} < 1.5 minimum"

            return data
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            logging.error(f"ATLAS full parse error: {e}")
            return {"trade_decisions": [], "reasoning": f"Parse error: {e}"}
