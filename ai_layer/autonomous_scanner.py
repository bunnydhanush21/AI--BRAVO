import asyncio
import logging
import os
import json
from openai import AsyncOpenAI

log = logging.getLogger("AutonomousScanner")

class AutonomousScanner:
    """
    Wakes up periodically (e.g. every hour) to scan the market using a CHEAP model (Gemini 1.5 Flash).
    If a setup is found, it passes the data to the God-View Strategy Agent (Claude 3.5 Sonnet) for final approval.
    """
    def __init__(self, exchange, analyst, strategy_engine, interval_minutes=15):
        self.exchange = exchange
        self.analyst = analyst
        self.strategy_engine = strategy_engine
        self.interval_minutes = interval_minutes
        self.assets_to_scan = ["EURUSD", "GBPUSD", "XAUUSD", "BTCUSDT", "ETHUSDT", "US30"] # Updated watchlist for Bybit
        
        # Fast, cheap scanner model
        api_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("GEMINI_API_KEY")
        base_url = "https://openrouter.ai/api/v1" if os.getenv("OPENROUTER_API_KEY") else None
        self.fast_model = "google/gemini-1.5-flash"
        
        client_args = {"api_key": api_key}
        if base_url:
            client_args["base_url"] = base_url
            
        self.client = AsyncOpenAI(**client_args) if api_key else None

    async def scan_market(self):
        log.info("🔍 Initiating Autonomous Market Scan...")
        
        for asset in self.assets_to_scan:
            try:
                # 1. Fetch current context
                log.info(f"Scanning {asset} with Gemini 1.5 Flash...")
                
                # Fetch recent candles for fast pre-scan
                try:
                    candles = await self.exchange.get_candles(asset, interval="15m", count=20)
                    compressed = [f"T:{c['t']} O:{c['open']:.4f} H:{c['high']:.4f} L:{c['low']:.4f} C:{c['close']:.4f}" for c in candles[-10:]]
                except Exception:
                    compressed = []
                
                # 2. Fast LLM Pre-scan
                is_compelling = False
                suggested_dir = "UNKNOWN"
                
                if self.client and compressed:
                    try:
                        prompt = (
                            f"You are a fast market scanner. Look at these recent OHLCV candles for {asset}:\n{compressed}\n"
                            "Is there a strong breakout, trend continuation, or reversal forming right now? "
                            "Respond with ONLY JSON: {\"compelling\": true/false, \"direction\": \"BUY\"/\"SELL\"/\"HOLD\"}"
                        )
                        response = await self.client.chat.completions.create(
                            model=self.fast_model,
                            messages=[{"role": "user", "content": prompt}],
                            temperature=0.1,
                            response_format={"type": "json_object"}
                        )
                        result = json.loads(response.choices[0].message.content.strip())
                        is_compelling = result.get("compelling", False)
                        suggested_dir = result.get("direction", "HOLD")
                    except Exception as e:
                        log.warning(f"Fast scanner failed: {e}")
                
                if not is_compelling or suggested_dir not in ["BUY", "SELL"]:
                    log.debug(f"Nothing interesting on {asset}.")
                    continue
                
                log.info(f"⚡ Fast Scan found {suggested_dir} setup on {asset}. Escalating to Claude (God-View)...")
                
                # 3. Trigger Market Analyst (Claude CEO) to validate with Omni-Intelligence
                exploratory_signal = {
                    "asset": asset,
                    "direction": suggested_dir,
                    "entry": 0.0,
                    "sl": 0.0,
                    "tp": 0.0,
                    "rationale": "Autonomous Fast Scan triggered God-View Evaluation"
                }
                
                # 4. Market analyst evaluates the 8 brains
                analysis = await self.analyst.analyze_context(exploratory_signal)
                
                # 4. If the analyst finds something compelling, it will suggest a direction
                suggested = analysis.get("suggested_action", "HOLD")
                if suggested in ["BUY", "SELL"]:
                    exploratory_signal["direction"] = suggested
                    exploratory_signal["final_confidence"] = analysis.get("confidence_modifier", 0.5)
                    exploratory_signal["analysis"] = analysis
                    
                    log.info(f"🎯 Autonomous Scan found potential setup on {asset}: {suggested}")
                    
                    # 5. Route to Strategy Engine for execution
                    await self.strategy_engine.process_scored_signal(exploratory_signal)
                    
            except Exception as e:
                log.error(f"Error scanning {asset}: {e}")
                
        log.info("✅ Autonomous Scan Complete.")

    async def start(self):
        log.info(f"⏱️ Starting Autonomous Scanner (Interval: {self.interval_minutes}m)")
        while True:
            await self.scan_market()
            await asyncio.sleep(self.interval_minutes * 60)
