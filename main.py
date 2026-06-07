"""
main.py — AI Bravo Entry Point (Clean Architecture)
Boots the high-performance EventEngine and Dashboard server.
Strictly connected to cTrader.
"""

import sys
import argparse
import asyncio
import logging
import os
import threading
from dotenv import load_dotenv

load_dotenv()

from config_loader import CONFIG
from infrastructure.ctrader.client import BravoCTrader
from ai.atlas_agent import ATLASStrategy
from ai.models import RandomForestStrategy, LLMStrategy, EnsembleStrategy

# ── Async logging handler (keeps hot path clean) ──
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [AI Bravo] %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("data/logs/bravo.log", mode="a"),
    ]
)

BANNER = r"""
╔═══════════════════════════════════════════════════════════╗
║                                                           ║
║     █████╗ ██╗    ██████╗ ██████╗  █████╗ ██╗   ██╗ ██████╗ ║
║    ██╔══██╗██║    ██╔══██╗██╔══██╗██╔══██╗██║   ██║██╔═══██╗║
║    ███████║██║    ██████╔╝██████╔╝███████║██║   ██║██║   ██║║
║    ██╔══██║██║    ██╔══██╗██╔══██╗██╔══██║╚██╗ ██╔╝██║   ██║║
║    ██║  ██║██║    ██████╔╝██║  ██║██║  ██║ ╚████╔╝ ╚██████╔╝║
║    ╚═╝  ╚═╝╚═╝    ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝  ╚═══╝   ╚═════╝║
║                                                           ║
║   Powered by ATLAS Financial Intelligence Engine          ║
║   High-Performance Event-Driven | cTrader Integration     ║
║                                                           ║
╚═══════════════════════════════════════════════════════════╝
"""

def main():
    print(BANNER)

    parser = argparse.ArgumentParser(description="AI Bravo — ATLAS-Powered Trading Agent")
    parser.add_argument("--assets",   type=str, nargs="+", required=False)
    parser.add_argument("--interval", type=str, required=False)
    parser.add_argument("--provider", type=str, default=None)
    parser.add_argument("--model",    type=str, default=None)
    parser.add_argument("--mcp",      action="store_true", help="Start the MCP Server")
    args = parser.parse_args()

    if not args.assets:
        assets_env = CONFIG.get("assets", "EURUSD")
        args.assets = [a.strip() for a in assets_env.replace(",", " ").split() if a.strip()]
    if not args.interval:
        args.interval = CONFIG.get("interval", "5m")

    provider = args.provider or os.getenv("LLM_PROVIDER", "anthropic")
    model    = args.model    or os.getenv("LLM_MODEL")

    # ── Infrastructure: cTrader ──
    exchange = BravoCTrader()
    account_info = exchange.connect()
    
    logging.info("━━━ cTrader ACCOUNT VERIFIED ━━━")
    for k, v in account_info.items():
        logging.info(f"  {k}: {v}")

    # Risk Manager (Standard risk for now, will be upgraded in Phase 4)
    risk_mgr = None

    # Start MCP Server in a background thread if requested
    if getattr(args, "mcp", False):
        logging.info("Starting MCP Server on port 8080...")
        from mcp_server import run_mcp_server
        threading.Thread(target=run_mcp_server, args=(exchange, "0.0.0.0", 8080), daemon=True).start()

    # ── Preflight Status ──
    from core.preflight import print_preflight_status
    print_preflight_status()

    # ── AI Models ──
    has_llm_key = bool(os.getenv("OPENAI_API_KEY") or os.getenv("ANTHROPIC_API_KEY") or os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY") or os.getenv("GROQ_API_KEY") or os.getenv("OPENROUTER_API_KEY") or os.getenv("APIFREELLM_API_KEY"))
    if has_llm_key:
        atlas = ATLASStrategy(provider=provider, model=model)
    else:
        logging.warning("⚠️ No LLM keys found. ATLAS is currently DISABLED. Add keys via the UI to activate.")
        atlas = None

    ml_model        = RandomForestStrategy(model_path="ai/rf_model.pkl")
    indicator_model = LLMStrategy(provider="mock")
    ensemble        = EnsembleStrategy(models=[ml_model, indicator_model], mode="majority")
    
    logging.info("Ensemble fallback initialized (RF + Indicators).")

    # ── AI Intelligence Subsystems (Upgraded Phase 3/4 Pipeline) ──
    from ai_layer.market_analyst import ContextualMarketAnalyst
    from use_cases.signal_scorer import SignalScorer
    from ai_layer.strategy_engine import StrategyEngine
    from use_cases.risk_manager import RiskManager
    from use_cases.execution_engine import ExecutionEngine
    
    # Core Pipeline
    from infrastructure.database.signal_repo import SignalRepository
    from ai_layer.learning_engine import ContinuousLearningEngine
    
    db_repo = SignalRepository()
    learning_engine = ContinuousLearningEngine(db_repo)
    
    from infrastructure.delta.client import BravoDeltaClient
    delta_client = BravoDeltaClient()
    
    risk_mgr = RiskManager(exchange, learning_engine=learning_engine, max_daily_dd_pct=4.0, max_total_dd_pct=8.0)
    execution_engine = ExecutionEngine(exchange, risk_mgr, delta_client=delta_client)
    
    market_analyst = ContextualMarketAnalyst(exchange, global_aggregator=None) # Will link below
    signal_scorer = SignalScorer(market_analyst, learning_engine=learning_engine)
    
    strategy_engine = StrategyEngine(execution_engine)
    strategy_engine.register_strategy("Telegram_Signal_Follower")
    
    # ── Intelligence & Sentiment ──
    from ai.sentiment_brain import SentimentBrain
    from ai_layer.autonomous_scanner import AutonomousScanner
    from ai_layer.global_aggregator import GlobalContextAggregator
    
    # Safely load legacy brains
    news_brain = None
    quant_intel = None
    strategy_evolver = None
    ea_intel = None
    macro_brain = None
    microstructure = None
    
    try:
        from ai.news_brain import NewsBrain
        news_brain = NewsBrain()
    except Exception as e: logging.error(f"Failed to load NewsBrain: {e}")
    
    try:
        from ai.quant_intelligence import QuantIntelligenceSystem
        quant_intel = QuantIntelligenceSystem(memory=None, analyzer=None)
    except Exception as e: logging.error(f"Failed to load QuantIntelligence: {e}")
    
    try:
        from ai.strategy_evolver import StrategyEvolver
        strategy_evolver = StrategyEvolver(memory=None, analyzer=None)
    except Exception as e: logging.error(f"Failed to load StrategyEvolver: {e}")
    
    try:
        from ai.ea_strategy_intelligence import EAStrategyIntelligence
        ea_intel = EAStrategyIntelligence()
    except Exception as e: logging.error(f"Failed to load EA Intel: {e}")
    
    try:
        from ai.macro_brain import MacroBrain
        macro_brain = MacroBrain()
    except Exception as e: logging.error(f"Failed to load MacroBrain: {e}")
    
    try:
        from ai.microstructure_brain import MicrostructureBrain
        microstructure = MicrostructureBrain()
    except Exception as e: logging.error(f"Failed to load MicrostructureBrain: {e}")
    
    sentiment_brain = SentimentBrain()
    
    # ── Omni-Intelligence Aggregator ──
    global_aggregator = GlobalContextAggregator(
        news_brain=news_brain,
        quant_intel=quant_intel,
        strategy_evolver=strategy_evolver,
        ea_intel=ea_intel,
        sentiment_brain=sentiment_brain,
        macro_brain=macro_brain,
        microstructure=microstructure,
        telegram_brain=sentiment_brain # Telegram consensus is handled by sentiment brain
    )
    market_analyst.global_aggregator = global_aggregator
    
    autonomous_scanner = AutonomousScanner(
        exchange=exchange,
        analyst=market_analyst,
        strategy_engine=strategy_engine,
        interval_minutes=15 # Scan every 15m
    )
    
    # ── Infrastructure: Telegram (Knowledge Feed) ──
    from infrastructure.telegram.listener import TelegramSignalListener
    telegram_listener = TelegramSignalListener(sentiment_brain=sentiment_brain)
    
    logging.info("━━━ AI Intelligence Pipeline Initialized ━━━")
    logging.info("  Engine:     cTrader Open API Pipeline + ATLAS Learning Engine")

    # ── Boot Event Engine ──
    from core.engine import EventEngine
    # The EventEngine runs the background loops for market state updates
    engine = EventEngine(
        exchange, atlas, ensemble, risk_mgr, args
    )

    telegram_listener.engine = engine

    async def boot():
        tasks = [asyncio.create_task(engine.run(), name="Engine")]
        
        # Start MCP Server in a background thread if requested so it doesn't block the async loop
        if getattr(args, "mcp", False):
            logging.info("Starting MCP Server on port 8080...")
            from mcp_server import run_mcp_server
            loop = asyncio.get_running_loop()
            tasks.append(loop.run_in_executor(None, run_mcp_server, exchange, "0.0.0.0", 8080))
        
        # Start Dashboard Server
        from dashboard.fastapi_server import create_app
        import uvicorn
        app = create_app(engine, exchange, risk_mgr, global_aggregator)
        config = uvicorn.Config(app, host="0.0.0.0", port=5001, log_level="warning")
        server = uvicorn.Server(config)
        tasks.append(asyncio.create_task(server.serve(), name="Dashboard"))
        
        # Start Telegram Listener (Gathering Intelligence)
        tasks.append(asyncio.create_task(telegram_listener.start(), name="Telegram"))
        
        # Start Autonomous Market Scanner (Trading)
        tasks.append(asyncio.create_task(autonomous_scanner.start(), name="AutonomousScanner"))
        await asyncio.gather(*tasks)

    try:
        asyncio.run(boot())
    except KeyboardInterrupt:
        logging.info("AI Bravo shut down by user.")
    finally:
        exchange.disconnect()
        logging.info("AI Bravo exited cleanly.")

if __name__ == "__main__":
    main()
