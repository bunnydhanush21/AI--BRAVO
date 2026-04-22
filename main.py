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

        firm_override = args.firm or CONFIG.get("mt5_prop_firm")
        risk_mgr = PropFirmRiskManager(exchange, firm_override=firm_override)
        risk_singleton.risk_mgr = risk_mgr
        logging.info(f"Prop firm rules loaded: {risk_mgr.firm_name}")

        # Start dashboard in a background thread (non-blocking)
        from dashboard.server import start_app
        import threading
        threading.Thread(target=start_app, daemon=True).start()

    else:
        exchange = BravoExchange()
        logging.info("AI Bravo perps exchange initialized.")

    # ── AI Models ──
    atlas = ATLASStrategy(provider=provider, model=model)

    ml_model        = RandomForestStrategy(model_path="ai/rf_model.pkl")
    indicator_model = LLMStrategy(provider="mock")
    ensemble        = EnsembleStrategy(models=[ml_model, indicator_model], mode="majority")
    logging.info("Ensemble fallback initialized (RF + Indicators).")

    # ── Boot Event Engine ──
    from core.engine import EventEngine
    engine = EventEngine(exchange, atlas, ensemble, risk_mgr, args)

    # Expose engine to dashboard for Start/Stop control
    if mode == "mt5":
        import trading.mt5_instance as mt5_singleton
        mt5_singleton.engine = engine  # Dashboard reads this

    try:
        asyncio.run(engine.run())
    except KeyboardInterrupt:
        logging.info("AI Bravo shut down by user.")
    finally:
        if mode == "mt5":
            exchange.disconnect()
        logging.info("AI Bravo exited cleanly.")


if __name__ == "__main__":
    main()
