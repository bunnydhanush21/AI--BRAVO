import asyncio
import logging

log = logging.getLogger("AutonomousScanner")

class AutonomousScanner:
    """
    Wakes up periodically (e.g. every hour) to scan the market, 
    consult the SentimentBrain, and trigger ATLAS to make independent trades.
    """
    def __init__(self, exchange, analyst, strategy_engine, interval_minutes=60):
        self.exchange = exchange
        self.analyst = analyst
        self.strategy_engine = strategy_engine
        self.interval_minutes = interval_minutes
        self.assets_to_scan = ["EURUSD", "GBPUSD", "XAUUSD", "BTCUSD", "US30"] # Default watchlist

    async def scan_market(self):
        log.info("🔍 Initiating Autonomous Market Scan...")
        
        for asset in self.assets_to_scan:
            try:
                # 1. Fetch current context
                log.info(f"Scanning {asset}...")
                
                # 2. Trigger Market Analyst to build a dummy "setup"
                # Since we aren't relying on a Telegram signal, we create an exploratory request
                exploratory_signal = {
                    "asset": asset,
                    "direction": "UNKNOWN",
                    "entry": 0.0,
                    "sl": 0.0,
                    "tp": 0.0,
                    "rationale": "Autonomous Periodic Scan"
                }
                
                # 3. Market analyst will inject the SentimentBrain consensus into its output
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
