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

    SUPPORTED_PROVIDERS = ("openai", "anthropic", "google", "apifreellm", "openrouter", "groq")

    def __init__(self, provider: str = "openai", model: str = None):
        self.provider = provider.lower()
        if self.provider not in self.SUPPORTED_PROVIDERS:
            raise ValueError(f"Unsupported provider '{provider}'. Choose from: {self.SUPPORTED_PROVIDERS}")

        # Build initial system prompt (will be rebuilt with live context)
        self.system_prompt = build_trading_system_prompt()
<<<<<<< Updated upstream
        self._regime_context = None
        self._ai_params = None
        self._performance_summary = None
        self._news_context = ""
        self._ea_consensus = {}
        self._sentiment_context = ""
        self._macro_context = ""
        self._microstructure_context = ""
=======
        self._regime_context = {}
        self._ai_params = {}
        self._performance_summary = {}
        self._news_context = ""
        self._ea_consensus = {}
>>>>>>> Stashed changes

        # Default model selection per provider
        self._model = model or {
            "openai": "gpt-4o",
            "anthropic": "claude-sonnet-4-20250514",
            "google": "gemini-2.5-pro",
            "apifreellm": "apifreellm",
            "openrouter": "google/gemini-2.5-pro",  # Very capable free model on OpenRouter
            "groq": "llama3-70b-8192",              # Extremely fast free model on Groq
        }.get(self.provider, "gpt-4o")

        # Validate API keys
        self._validate_api_key()
        logging.info(f"ATLAS initialized with provider={self.provider}, model={self._model}")

    def update_context(self, regime_context: dict = None, ai_params: dict = None,
                       performance_summary: dict = None, news_context: str = None,
<<<<<<< Updated upstream
                       ea_consensus: dict = None, sentiment_context: str = None,
                       macro_context: str = None, microstructure_context: str = None):
=======
                       ea_consensus: dict = None):
>>>>>>> Stashed changes
        """Update the live intelligence context. Called by the engine each cycle."""
        changed = False
        if regime_context is not None:
            self._regime_context = regime_context
            changed = True
        if ai_params is not None:
            self._ai_params = ai_params
            changed = True
        if performance_summary is not None:
            self._performance_summary = performance_summary
        if news_context is not None:
            self._news_context = news_context
        if ea_consensus is not None:
            self._ea_consensus = ea_consensus
<<<<<<< Updated upstream
        if sentiment_context is not None:
            self._sentiment_context = sentiment_context
        if macro_context is not None:
            self._macro_context = macro_context
        if microstructure_context is not None:
            self._microstructure_context = microstructure_context
=======
            changed = True
>>>>>>> Stashed changes
        if changed:
            # Rebuild system prompt with latest regime + self-improvement params
            self.system_prompt = build_trading_system_prompt(
                regime_context=self._regime_context,
                ai_params=self._ai_params,
                ea_consensus=self._ea_consensus,
            )
            if hasattr(self, '_sentiment_context') and self._sentiment_context:
                self.system_prompt += f"\n\n[MARKET SENTIMENT]\n{self._sentiment_context}"
            if hasattr(self, '_macro_context') and self._macro_context:
                self.system_prompt += f"\n\n[MACRO CALENDAR]\n{self._macro_context}"
            if hasattr(self, '_ea_consensus') and self._ea_consensus:
                self.system_prompt += f"\n\n[EA CONSENSUS]\n{self._ea_consensus}"
            if hasattr(self, '_microstructure_context') and self._microstructure_context:
                self.system_prompt += f"\n\n[MARKET MICROSTRUCTURE]\n{self._microstructure_context}"


    def _validate_api_key(self):
        key_map = {
            "openai": "OPENAI_API_KEY",
            "anthropic": "ANTHROPIC_API_KEY",
            "google": "GOOGLE_API_KEY",
            "apifreellm": "APIFREELLM_API_KEY",
            "openrouter": "OPENROUTER_API_KEY",
            "groq": "GROQ_API_KEY",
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

        user_prompt = build_user_prompt(
            market_data, account_state, assets,
            regime_data=self._regime_context,
            performance_summary=self._performance_summary,
        )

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
        user_prompt = build_user_prompt(
            market_data, account_state, assets,
            regime_data=self._regime_context,
            performance_summary=self._performance_summary,
            news_context=getattr(self, '_news_context', None),
        )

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
        elif self.provider == "apifreellm":
            return self._call_apifreellm(user_prompt)
        elif self.provider == "openrouter":
            return self._call_openrouter(user_prompt)
        elif self.provider == "groq":
            return self._call_groq(user_prompt)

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

    def _call_apifreellm(self, user_prompt: str) -> str:
        """Call apifreellm.com free LLM API."""
        import requests
        api_key = os.getenv("APIFREELLM_API_KEY")
        # Combine system + user prompt into single message
        # (apifreellm has a simple single-message interface)
        full_prompt = (
            f"{self.system_prompt}\n\n"
            f"IMPORTANT: You MUST respond with ONLY a valid JSON object. "
            f"No markdown, no explanation, no code fences. Pure JSON only.\n\n"
            f"{user_prompt}"
        )
        resp = requests.post(
            "https://apifreellm.com/api/v1/chat",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            json={"message": full_prompt},
            timeout=120,  # Free tier can be slow
        )
        resp.raise_for_status()
        data = resp.json()
        if not data.get("success"):
            raise RuntimeError(f"apifreellm error: {data}")
        return data["response"]

    def _call_openrouter(self, user_prompt: str) -> str:
        from openai import OpenAI
        client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=os.getenv("OPENROUTER_API_KEY"),
            timeout=3.0,  # 3-second circuit breaker
        )
        response = client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.3,
            max_tokens=4096,
        )
        return response.choices[0].message.content

    def _call_groq(self, user_prompt: str) -> str:
        from groq import Groq
        client = Groq(
            api_key=os.getenv("GROQ_API_KEY"),
            timeout=3.0,  # 3-second circuit breaker
        )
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
                    # Hard rule: confidence < 60 = HOLD
                    if confidence < 60:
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
                if confidence < 60:
                    d["action"] = "hold"
                    d["rationale"] = f"Overridden to HOLD: confidence {confidence} < 60 threshold"
                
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
