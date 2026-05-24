"""
main.py — AI Bravo Entry Point
Boots the high-performance EventEngine and Dashboard server.
"""

import sys
import argparse
import asyncio
import logging
import os
from dotenv import load_dotenv

load_dotenv()

from config_loader import CONFIG
from trading.exchange_api import BravoExchange
from ai.atlas_agent import ATLASStrategy
from ai.models import RandomForestStrategy, LLMStrategy, EnsembleStrategy

# ── Async logging handler (keeps hot path clean) ──
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [AI Bravo] %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("bravo.log", mode="a"),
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
║   High-Performance Event-Driven | MT5 + Perps             ║
║                                                           ║
╚═══════════════════════════════════════════════════════════╝
"""


def main():
    print(BANNER)

    parser = argparse.ArgumentParser(description="AI Bravo — ATLAS-Powered Trading Agent")
    parser.add_argument("--mode",     type=str, default=None)
    parser.add_argument("--assets",   type=str, nargs="+", required=False)
    parser.add_argument("--interval", type=str, required=False)
    parser.add_argument("--provider", type=str, default=None)
    parser.add_argument("--model",    type=str, default=None)
    parser.add_argument("--firm",     type=str, default=None)
    parser.add_argument("--mcp",      action="store_true", help="Start the MCP Server")
    args = parser.parse_args()

    mode = args.mode or CONFIG.get("mode", "perps")

    if not args.assets:
        assets_env = CONFIG.get("assets", "BTC")
        args.assets = [a.strip() for a in assets_env.replace(",", " ").split() if a.strip()]
    if not args.interval:
        args.interval = CONFIG.get("interval", "1h")

    provider = args.provider or os.getenv("LLM_PROVIDER", "openai")
    model    = args.model    or os.getenv("LLM_MODEL")

    risk_mgr = None
    exchange  = None

    # ── MT5 Mode ──
    if mode == "mt5":
        from trading.mt5_api import BravoMT5
        from risk.prop_firm_rules import PropFirmRiskManager
        import trading.mt5_instance as mt5_singleton
        import trading.risk_instance as risk_singleton

        exchange = BravoMT5()
        mt5_singleton.exchange = exchange
        account_info = exchange.connect()

        logging.info("━━━ MT5 ACCOUNT VERIFIED ━━━")
        for k, v in account_info.items():
            if k != "account_number":
                logging.info(f"  {k}: {v}")

        firm_override = args.firm or CONFIG.get("mt5_prop_firm", "fundingpips")
        risk_mgr = PropFirmRiskManager(exchange, firm_override=firm_override)
        risk_singleton.risk_mgr = risk_mgr
        logging.info(f"Prop firm rules loaded: {risk_mgr.firm_name}")

        # Remove dashboard thread startup from here - will be handled in async boot
        # Start MCP Server in a background thread
        if getattr(args, "mcp", False):
            logging.info("Starting MCP Server on port 8080...")
            from mcp_server import run_mcp_server
            threading.Thread(target=run_mcp_server, args=(exchange, "0.0.0.0", 8080), daemon=True).start()


    else:
        exchange = BravoExchange()
        logging.info("AI Bravo perps exchange initialized.")

    # ── AI Models ──
    atlas = ATLASStrategy(provider=provider, model=model)

    ml_model        = RandomForestStrategy(model_path="ai/rf_model.pkl")
    indicator_model = LLMStrategy(provider="mock")
    ensemble        = EnsembleStrategy(models=[ml_model, indicator_model], mode="majority")
    logging.info("Ensemble fallback initialized (RF + Indicators).")

    # ── AI Intelligence Subsystems ──
    from ai.memory import TradingMemory
    from ai.trade_analyzer import TradeAnalyzer
    from ai.regime_detector import RegimeDetector
    from ai.confidence_scorer import ConfidenceScorer
    from ai.execution_optimizer import ExecutionOptimizer
    from ai.self_improver import SelfImprover
    from ai.strategy_evolver import StrategyEvolver
    from ai.quant_intelligence import QuantIntelligenceSystem
    from ai.news_brain import NewsBrain
    from core.event_log import EventLog
    from core.heartbeat import Heartbeat, HeartbeatConfig
    from core.safe_mode import SafeModeController
    from ai.ea_strategy_intelligence import EAStrategyIntelligence
    from ai.sentiment_brain import SentimentBrain
    from ai.macro_brain import MacroBrain
    from ai.microstructure_brain import MicrostructureBrain
    from trading.position_manager import PositionManager
    
    # New AI Components
    from ai.position_sizer import PositionSizer
    from ai.timeframe_analyzer import TimeframeAnalyzer
    from core.equity_monitor import EquityMonitor
    from ai.model_monitor import ModelMonitor

    memory            = TradingMemory()
    analyzer          = TradeAnalyzer(memory)
    regime_detector   = RegimeDetector(memory)
    confidence_scorer = ConfidenceScorer(memory, analyzer)
    exec_optimizer    = ExecutionOptimizer(memory)
    self_improver     = SelfImprover(memory, analyzer, confidence_scorer, regime_detector)
    strategy_evolver  = StrategyEvolver(memory, analyzer)
    quant_intel       = QuantIntelligenceSystem(
        memory, analyzer, regime_detector, confidence_scorer, self_improver
    )
    news_brain        = NewsBrain()
    ea_intelligence   = EAStrategyIntelligence()
    sentiment_brain   = SentimentBrain()
    macro_brain       = MacroBrain()
    microstructure_brain = MicrostructureBrain()
    safe_mode         = SafeModeController()
    position_manager  = PositionManager(exchange)
    
    position_sizer    = PositionSizer(analyzer)
    timeframe_analyzer = TimeframeAnalyzer()
    equity_monitor    = EquityMonitor(memory)
    model_monitor     = ModelMonitor(memory)

    # Re-init risk_mgr with news_brain now available (FundingPips needs it)
    if mode == "mt5" and risk_mgr is not None:
        try:
            firm_override = args.firm or CONFIG.get("mt5_prop_firm", "fundingpips")
            from risk.prop_firm_rules import PropFirmRiskManager as _PFR
            risk_mgr = _PFR(exchange, firm_override=firm_override, news_brain=news_brain)
            import trading.risk_instance as risk_singleton
            risk_singleton.risk_mgr = risk_mgr
        except Exception as exc:
            logging.warning("Risk mgr news_brain re-init failed: %s", exc)
    event_log         = EventLog()
    
    heartbeat_sys     = Heartbeat(
        config=HeartbeatConfig(enabled=True, interval_minutes=30),
        memory=memory, analyzer=analyzer, news_brain=news_brain,
        event_log=event_log,
    )

    logging.info("━━━ AI Intelligence Pipeline Initialized ━━━")
    logging.info("  Memory:     SQLite persistent trade logs")
    logging.info("  Analyzer:   Win rate, Sharpe, degradation detection")
    logging.info("  Regime:     ADX/ATR/Volume regime classification")
    logging.info("  Confidence: Probabilistic EV scoring engine")
    logging.info("  Execution:  Spread/slippage optimizer")
    logging.info("  Improver:   Self-adjusting parameters")
    logging.info("  Evolver:    Strategy variation + selection")
    logging.info("  QIS:        Quantitative Intelligence System (Monte Carlo + validation)")
    logging.info("  NewsBrain:  Real-time financial news intelligence (7+ sources)")
    logging.info("  EventLog:   Append-only JSONL audit trail + ring buffer")
    logging.info("  Heartbeat:  Periodic AI self-check (every 30m)")
    logging.info("  EAIntel:    Multi-EA consensus engine (%d strategy decoders)",
                 len(ea_intelligence._signal_fns))
    logging.info("  SafeMode:   Emergency kill switch + safe mode controller")
    logging.info("  PosMgr:     BE automation + partial TP + ATR trailing")

    # ── Boot Event Engine ──
    from core.engine import EventEngine
    engine = EventEngine(
        exchange, atlas, ensemble, risk_mgr, args,
        memory=memory,
        analyzer=analyzer,
        regime_detector=regime_detector,
        confidence_scorer=confidence_scorer,
        exec_optimizer=exec_optimizer,
        self_improver=self_improver,
        strategy_evolver=strategy_evolver,
        quant_intelligence=quant_intel,
        news_brain=news_brain,
        event_log=event_log,
        heartbeat=heartbeat_sys,
        ea_intelligence=ea_intelligence,
        safe_mode=safe_mode,
        position_manager=position_manager,
        sentiment_brain=sentiment_brain,
        macro_brain=macro_brain,
        microstructure_brain=microstructure_brain,
        position_sizer=position_sizer,
        timeframe_analyzer=timeframe_analyzer,
        equity_monitor=equity_monitor,
        model_monitor=model_monitor
    )

    # Expose engine to dashboard for Start/Stop control
    if mode == "mt5":
        import trading.mt5_instance as mt5_singleton
        mt5_singleton.engine = engine  # Dashboard reads this

    async def boot():
        tasks = [asyncio.create_task(engine.run(), name="Engine")]
        
        # Start MCP Server in a background thread so it doesn't block the async loop
        from mcp_server import run_mcp_server
        loop = asyncio.get_running_loop()
        tasks.append(loop.run_in_executor(None, run_mcp_server, exchange, "0.0.0.0", 8080))
        
        if mode == "mt5":
            from dashboard.fastapi_server import create_app
            import uvicorn
            app = create_app(engine, exchange, risk_mgr)
            config = uvicorn.Config(app, host="0.0.0.0", port=5000, log_level="warning")
            server = uvicorn.Server(config)
            tasks.append(asyncio.create_task(server.serve(), name="Dashboard"))
        await asyncio.gather(*tasks)

    try:
        asyncio.run(boot())
    except KeyboardInterrupt:
        logging.info("AI Bravo shut down by user.")
    finally:
        event_log.close()
        memory.close()
        if mode == "mt5":
            exchange.disconnect()
        logging.info("AI Bravo exited cleanly.")

if __name__ == "__main__":
    main()
