"""
ATLAS Strategy — Institution-grade LLM trading decisions powered by
the ATLAS multi-framework financial intelligence system.

Supports: OpenAI (GPT-4), Anthropic (Claude), and Google (Gemini).
"""

import os
import json
import logging
import asyncio
from typing import Dict, Any

from ai.atlas_prompt import build_trading_system_prompt, build_user_prompt
from ai.pretrade_validator import PreTradeValidator
from ai.pattern_detector import PatternDetector
from ai.crypto_scanner import CryptoScanner
from ai.fundamental_analyst import FundamentalAnalyst
from core.smart_alerts import SmartAlerts
import pydantic

logging.basicConfig(level=logging.INFO)


class TradeDecision(pydantic.BaseModel):
    asset: str
    action: str
    confidence: float
    sl_pct: float = 0.015
    tp_pct: float = 0.03


class AtlasResponse(pydantic.BaseModel):
    trade_decisions: list[TradeDecision]
    reasoning: str


class ATLASStrategy:
    """
    Calls an LLM with the full ATLAS system prompt to generate
    institution-grade trading decisions.

    Supports multiple LLM providers:
    - "openai"    → OpenAI GPT-4 / GPT-4o
    - "anthropic" → Anthropic Claude Sonnet / Opus
    - "google"    → Google Gemini Pro
    - "antigravity" → Google Antigravity SDK
    """

    SUPPORTED_PROVIDERS = (
        "openai",
        "anthropic",
        "google",
        "apifreellm",
        "openrouter",
        "groq",
        "antigravity",
        "ollama",
    )

    def __init__(self, provider: str = "openai", model: str = None):
        self.provider = provider.lower()
        if self.provider not in self.SUPPORTED_PROVIDERS:
            raise ValueError(
                f"Unsupported provider '{provider}'. Choose from: {self.SUPPORTED_PROVIDERS}"
            )

        # Build initial system prompt (will be rebuilt with live context)
        self.system_prompt = build_trading_system_prompt()
        self._regime_context = {}
        self._ai_params = {}
        self._performance_summary = {}
        self._news_context = ""
        self._ea_consensus = {}
        self._sentiment_context = ""
        self._macro_context = ""
        self._microstructure_context = ""
        self._ns_context = ""
        self._skill_context = ""

        from ai.response_cache import ResponseCache

        self._response_cache = ResponseCache(ttl_seconds=300)
        self._context_dirty = True

        # Default model selection per provider
        self._model = (
            model
            or {
                "openai": "gpt-4o",
                "anthropic": "claude-sonnet-4-20250514",
                "google": "gemini-2.5-pro",
                "apifreellm": "apifreellm",
                "openrouter": "google/gemini-2.5-pro",  # Very capable free model on OpenRouter
                "groq": "llama3-70b-8192",  # Extremely fast free model on Groq
                "antigravity": "gemini-2.5-pro",
                "ollama": "llama3",
            }.get(self.provider, "gpt-4o")
        )

        self.validator = PreTradeValidator()

        # Validate API keys
        self._validate_api_key()
        logging.info(
            f"ATLAS initialized with provider={self.provider}, model={self._model}"
        )

    def update_context(
        self,
        regime_context: dict = None,
        ai_params: dict = None,
        performance_summary: dict = None,
        news_context: str = None,
        ea_consensus: dict = None,
        sentiment_context: str = None,
        macro_context: str = None,
        microstructure_context: str = None,
        expert_weights: Dict[str, float] = None,
        telegram_context: str = None,
    ):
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
        if sentiment_context is not None:
            self._sentiment_context = sentiment_context
            changed = True
        if macro_context is not None:
            self._macro_context = macro_context
            changed = True
        if microstructure_context is not None:
            self._microstructure_context = microstructure_context
            changed = True
        if telegram_context is not None:
            self._telegram_context = telegram_context
            changed = True
        if changed:
            # Rebuild system prompt with latest regime + self-improvement params
            self.system_prompt = build_trading_system_prompt(
                regime_context=self._regime_context,
                ai_params=self._ai_params,
                ea_consensus=self._ea_consensus,
            )
            if hasattr(self, "_sentiment_context") and self._sentiment_context:
                self.system_prompt += (
                    f"\n\n[MARKET SENTIMENT]\n{self._sentiment_context}"
                )
            if hasattr(self, "_macro_context") and self._macro_context:
                self.system_prompt += f"\n\n[MACRO CALENDAR]\n{self._macro_context}"
            if hasattr(self, "_ea_consensus") and self._ea_consensus:
                self.system_prompt += f"\n\n[EA CONSENSUS]\n{self._ea_consensus}"
            if hasattr(self, "_microstructure_context") and self._microstructure_context:
                self.system_prompt += f"\n\n[MARKET MICROSTRUCTURE]\n{self._microstructure_context}"
            if hasattr(self, "_telegram_context") and self._telegram_context:
                self.system_prompt += f"\n\n[TELEGRAM INTELLIGENCE (EXTERNAL SIGNALS)]\n{self._telegram_context}"
            if hasattr(self, "_ns_context") and self._ns_context:
                self.system_prompt += f"\n\n{self._ns_context}"
            if hasattr(self, "_skill_context") and self._skill_context:
                self.system_prompt += f"\n\n{self._skill_context}"
            if hasattr(self, "_expert_weights") and self._expert_weights:
                weights_str = "\n".join([f"  - {k.capitalize()}: {v:.2f}" for k, v in self._expert_weights.items()])
                self.system_prompt += (
                    f"\n\n[MIXTURE-OF-EXPERTS WEIGHTS]\n"
                    f"Prioritize the context segments based on these calibrated confidence weights:\n"
                    f"{weights_str}"
                )
            self._context_dirty = False

    def _validate_api_key(self):
        key_map = {
            "openai": "OPENAI_API_KEY",
            "anthropic": "ANTHROPIC_API_KEY",
            "google": "GOOGLE_API_KEY",
            "apifreellm": "APIFREELLM_API_KEY",
            "openrouter": "OPENROUTER_API_KEY",
            "groq": "GROQ_API_KEY",
            "antigravity": "GEMINI_API_KEY",
        }
        env_var = key_map[self.provider]
        if not os.getenv(env_var):
            logging.warning(
                f"⚠️  {env_var} not found in environment. ATLAS will not be able to call the LLM."
            )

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

        pattern_data = {}
        crypto_metrics = ""
        fundamentals = ""
        try:
            import pandas as pd

            detector = PatternDetector(lookback=5)
            # market_data[asset]["candles"] contains history
            if asset in market_data and "candles" in market_data[asset]:
                df = pd.DataFrame(market_data[asset]["candles"])
                # Extract RSI if present in indicator history, else leave to detector defaults
                pattern_data[asset] = detector.analyze(df)

            crypto_scanner = CryptoScanner()
            crypto_metrics = crypto_scanner.get_crypto_sentiment_report()

            fundamental_analyst = FundamentalAnalyst()
            fundamentals = fundamental_analyst.get_fundamental_report([asset])

        except Exception as e:
            logging.warning(f"Feature extraction failed: {e}")

        user_prompt = build_user_prompt(
            market_data,
            account_state,
            assets,
            regime_data=self._regime_context,
            performance_summary=self._performance_summary,
            pattern_data=pattern_data,
            crypto_metrics=crypto_metrics,
            fundamentals=fundamentals,
        )

        try:
            raw_response = self._call_llm(user_prompt)
            parsed = self._parse_response(raw_response, asset)
            return parsed
        except Exception as e:
            logging.error(f"ATLAS LLM call failed: {e}")
            return "HOLD"

    async def predict_full(
        self, account_state: dict, market_data: dict, assets: list
    ) -> dict:
        """
        Full prediction using multi-agent debate and consensus architecture.
        """
        try:
            # Check cache first to avoid redundant LLM calls in flat markets
            cache_keys = [
                self._response_cache.make_key(
                    a, market_data[a]["current_price"], market_data[a]["indicators"]
                )
                for a in assets
                if a in market_data
            ]
            combined_key = "_".join(cache_keys)

            cached = self._response_cache.get(combined_key)
            if cached and not self._context_dirty:
                logging.debug("ATLAS predict_full: CACHE HIT")
                return self._parse_full_response(cached, account_state, market_data)

            pattern_data = {}
            try:
                import pandas as pd

                detector = PatternDetector(lookback=5)
                for a in assets:
                    if a in market_data and "candles" in market_data[a]:
                        df = pd.DataFrame(market_data[a]["candles"])
                        pattern_data[a] = detector.analyze(df)
            except Exception as e:
                logging.warning(f"Pattern detection failed: {e}")

            import time
            from datetime import datetime
            
            tech_report_str = ""
            sent_report_str = ""
            debate_str = ""
            user_prompt_str = ""
            
            if self.provider == "antigravity":
                # Delegate entirely to the native Antigravity multi-agent orchestration
                user_prompt = build_user_prompt(
                    market_data,
                    account_state,
                    assets,
                    regime_data=self._regime_context,
                    performance_summary=self._performance_summary,
                    pattern_data=pattern_data,
                )
                user_prompt_str = user_prompt
                prompt = (
                    f"You are the ATLAS Trader Executive. You have the ability to spawn subagents.\n"
                    f"You MUST spawn a Technical Analyst subagent and a Sentiment Analyst subagent to "
                    f"gather intelligence before making your final decision.\n\n"
                    f"{user_prompt}"
                )
                raw_response = await asyncio.to_thread(self._call_antigravity, prompt)
            else:
                # 1. Concurrent Analysts
                tech_task = asyncio.to_thread(
                    self._run_technical_analyst, market_data, assets
                )
                sent_task = asyncio.to_thread(
                    self._run_sentiment_analyst, market_data, account_state, assets
                )
                tech_report_str, sent_report_str = await asyncio.gather(tech_task, sent_task)

                # 2. Bull vs Bear Debate
                debate_str = await asyncio.to_thread(
                    self._run_bull_bear_debate, tech_report_str, sent_report_str, assets
                )

                # 3. Trader Consensus
                raw_response = await asyncio.to_thread(
                    self._run_trader_consensus,
                    tech_report_str,
                    sent_report_str,
                    debate_str,
                    account_state,
                    market_data,
                    assets,
                )

            # Save to cache
            if combined_key:
                self._response_cache.set(combined_key, raw_response)

            parsed_data = self._parse_full_response(raw_response, account_state, market_data)
            
            # --- PHASE 2: BRAIN DUMP LOGGING ---
            try:
                import os
                import random
                
                has_trade = any(d.get("action", "hold").upper() in ["BUY", "SELL"] for d in parsed_data.get("trade_decisions", []))
                # "best choice possible": log all trades, but only 1% of pure HOLD evaluations to prevent bloat
                if has_trade or random.random() < 0.01:
                    os.makedirs("data/logs", exist_ok=True)
                    diary_entry = {
                        "timestamp": datetime.utcnow().isoformat(),
                        "trigger_asset": ", ".join(assets),
                        "regime_context": self._regime_context,
                        "news_context": getattr(self, "_news_context", ""),
                        "sentiment_context": getattr(self, "_sentiment_context", ""),
                        "technical_context": pattern_data,
                        "system_prompt": self.system_prompt,
                        "user_prompt": user_prompt_str if self.provider == "antigravity" else "See Executive Prompt/Reports",
                        "technical_report": tech_report_str,
                        "sentiment_report": sent_report_str,
                        "debate_transcript": debate_str,
                        "raw_response": raw_response,
                        "parsed_decisions": parsed_data.get("trade_decisions", [])
                    }
                    with open("data/logs/diary.jsonl", "a") as f:
                        f.write(json.dumps(diary_entry) + "\n")
            except Exception as log_err:
                logging.error(f"Failed to log Brain Dump to diary.jsonl: {log_err}")

            return parsed_data
        except Exception as e:
            logging.error(f"ATLAS full prediction failed: {e}")
            return {"trade_decisions": [], "reasoning": f"Error: {e}"}

    def _run_technical_analyst(self, market_data: dict, assets: list) -> str:
        prompt = (
            f"Analyze the technical data for the following assets: {assets}.\n"
            f"Data: {json.dumps(market_data, indent=2)}\n"
            f"Identify any EMAs, crossovers, momentum signals, and FVGs."
        )

        # Fast-path: Use local Ollama for grunt work if enabled
        if os.getenv("OLLAMA_FAST_PATH", "false").lower() == "true":
            try:
                # Temporarily override model to use a fast local model if specified
                original_model = self._model
                self._model = os.getenv("OLLAMA_FAST_MODEL", "qwen")
                result = self._call_ollama(f"Role: Technical Analyst.\n\n{prompt}")
                self._model = original_model
                return result
            except Exception as e:
                logging.warning(f"Ollama fast-path failed, falling back to main provider: {e}")

        # Groq fast-path
        if os.getenv("GROQ_API_KEY"):
            try:
                return self._call_groq(f"Role: Technical Analyst.\n\n{prompt}")
            except Exception as e:
                logging.warning(
                    f"Groq fast-path failed, falling back to main provider. Error: {e}"
                )

        return self._call_llm(f"Role: Technical Analyst.\n\n{prompt}")

    def _run_sentiment_analyst(
        self, market_data: dict, account_state: dict, assets: list
    ) -> str:
        news = getattr(self, "_news_context", "")
        sent = getattr(self, "_sentiment_context", "")
        ea = getattr(self, "_ea_consensus", "")
        prompt = (
            f"Analyze the market sentiment for {assets}.\n"
            f"News Context: {news}\n"
            f"Market Sentiment: {sent}\n"
            f"EA Consensus: {ea}\n"
            f"Current Account State (PNL/Positions): {json.dumps(account_state)}\n"
            f"Assess the psychological and narrative drivers for these assets."
        )

        if os.getenv("OLLAMA_FAST_PATH", "false").lower() == "true":
            try:
                original_model = self._model
                self._model = os.getenv("OLLAMA_FAST_MODEL", "qwen")
                result = self._call_ollama(f"Role: Sentiment Analyst.\n\n{prompt}")
                self._model = original_model
                return result
            except Exception as e:
                logging.warning(f"Ollama sentiment fast-path failed: {e}")

        return self._call_llm(f"Role: Sentiment Analyst.\n\n{prompt}")

    def _run_bull_bear_debate(
        self, tech_report: str, sent_report: str, assets: list
    ) -> str:
        prompt = (
            f"You are hosting a debate between a Bull and a Bear regarding {assets}.\n\n"
            f"--- TECHNICAL REPORT ---\n{tech_report}\n\n"
            f"--- SENTIMENT REPORT ---\n{sent_report}\n\n"
            f"Argue both sides intensely. State the Bull case, then the Bear case, and highlight conflicts."
        )
        return self._call_llm(f"Role: Bull vs Bear Debater.\n\n{prompt}")

    def _run_trader_consensus(
        self,
        tech_report: str,
        sent_report: str,
        debate_transcript: str,
        account_state: dict,
        market_data: dict,
        assets: list,
    ) -> str:
        base_prompt = build_user_prompt(
            market_data,
            account_state,
            assets,
            regime_data=self._regime_context,
            performance_summary=self._performance_summary,
            news_context=getattr(self, "_news_context", None),
            sentiment_context=getattr(self, "_sentiment_context", None),
        )
        executive_prompt = (
            f"You are the Trader Executive. Evaluate the preceding reports and debate to make final execution decisions.\n\n"
            f"--- TECHNICAL REPORT ---\n{tech_report}\n\n"
            f"--- SENTIMENT REPORT ---\n{sent_report}\n\n"
            f"--- DEBATE TRANSCRIPT ---\n{debate_transcript}\n\n"
            f"Based on all the above intelligence, fulfill the core trading prompt below and return EXACTLY the required JSON format.\n\n"
            f"{base_prompt}"
        )
        return self._call_llm(executive_prompt)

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
        elif self.provider == "antigravity":
            return self._call_antigravity(user_prompt)
        elif self.provider == "ollama":
            return self._call_ollama(user_prompt)

    def _call_ollama(self, user_prompt: str) -> str:
        import requests
        host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        
        full_prompt = (
            f"{self.system_prompt}\n\n"
            f"IMPORTANT: You MUST respond with ONLY a valid JSON object. "
            f"No markdown, no explanation, no code fences. Pure JSON only.\n\n"
            f"{user_prompt}"
        )
        
        try:
            resp = requests.post(
                f"{host}/api/generate",
                json={
                    "model": self._model,
                    "prompt": full_prompt,
                    "stream": False,
                    "format": "json",
                    "options": {
                        "temperature": 0.3
                    }
                },
                timeout=120
            )
            resp.raise_for_status()
            data = resp.json()
            return data.get("response", "")
        except Exception as e:
            logging.error(f"Ollama call failed: {e}")
            raise

    def _call_openai(self, user_prompt: str) -> str:
        from openai import OpenAI

        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        response = client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
            max_tokens=4096,
            response_format={"type": "json_object"},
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
            temperature=0.3,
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
                max_output_tokens=4096,
                response_mime_type="application/json"
            ),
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
                {"role": "user", "content": user_prompt},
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
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
            max_tokens=4096,
            response_format={"type": "json_object"},
        )
        return response.choices[0].message.content

    def _call_antigravity(self, user_prompt: str) -> str:
        """Call Google Antigravity SDK with structured output enforcement."""
        from google.antigravity import Agent, LocalAgentConfig, types
        import asyncio
        import json

        async def _run_agent():
            config = LocalAgentConfig(
                model=self._model,
                system_instruction=self.system_prompt,
                response_schema=AtlasResponse,
                api_key=os.getenv("GEMINI_API_KEY"),
                capabilities=types.CapabilitiesConfig(enable_subagents=True),
            )
            async with Agent(config) as agent:
                response = await agent.chat(user_prompt)
                structured_data = await response.structured_output()
                # Return the structured data as a JSON string to match the rest of the engine's expectations
                return json.dumps(structured_data)

        # Run the async agent call synchronously
        return asyncio.run(_run_agent())

    def _parse_response(self, raw: str, asset: str) -> str:
        """Parse the LLM JSON response and extract the action for a specific asset."""
        try:
            # Strip markdown fences if present
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1]
                cleaned = cleaned.rsplit("```", 1)[0]

            import json

            data = json.loads(cleaned)
            decisions = data.get("trade_decisions", [])
            for d in decisions:
                if d.get("asset", "").upper() == asset.upper():
                    action = d.get("action", "hold").upper()
                    confidence = d.get("confidence", 0)

                    # Hard rule: confidence < 60 = HOLD
                    min_conf = (self._performance_summary or {}).get(
                        "confidence_threshold", 60
                    )
                    if confidence < min_conf:
                        action = "HOLD"

                    # Trigger Smart Alerts
                    try:
                        alert_engine = SmartAlerts()
                        alert_engine.evaluate_and_alert(
                            asset, d, {}, "", ""
                        )  # Placeholder for now, pattern data ideally passed
                    except Exception as alert_err:
                        logging.warning(f"Smart Alert failed: {alert_err}")

                    return action
        except Exception as e:
            logging.error(f"Failed to parse LLM response: {e}")
        return "HOLD"

    def _parse_full_response(
        self, raw: str, account_state: dict, market_data: dict
    ) -> dict:
        """Parse the full ATLAS JSON response and validate via PreTradeValidator."""
        try:
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1]
                cleaned = cleaned.rsplit("```", 1)[0]

            data = json.loads(cleaned)

            pnl_pct = account_state.get("session_pnl_pct", 0)
            dd = abs(min(0, pnl_pct))  # simple drawdown heuristic from session pnl
            open_positions = account_state.get("active_positions", [])

            for d in data.get("trade_decisions", []):
                asset = d.get("asset", "").upper()
                atr = 0.0
                if asset in market_data and "indicators" in market_data[asset]:
                    atr = market_data[asset]["indicators"].get("atr_14", 0.0)

                context = {
                    "open_positions": open_positions,
                    "current_drawdown_pct": dd,
                    "current_atr": atr,
                }

                passed, reason = self.validator.validate(d, context)
                if not passed:
                    d["action"] = "hold"
                    d["rationale"] = f"Validation Failed: {reason}"

            return data
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            logging.error(f"ATLAS full parse error: {e}")
            return {"trade_decisions": [], "reasoning": f"Parse error: {e}"}
