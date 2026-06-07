import os
import logging
from typing import Dict, Any

log = logging.getLogger("Preflight")

class BootStatus:
    ACTIVE = "\033[92mACTIVE\033[0m"
    DEGRADED = "\033[93mDEGRADED\033[0m"
    PAPER = "\033[94mPAPER-ONLY\033[0m"

def print_preflight_status():
    """
    Reads the configured account profile and checks API keys to build a 
    graceful degradation matrix, printing it as an ASCII table.
    """
    account_profile = os.getenv("ACCOUNT_PROFILE", "own_capital")
    
    # Check LLMs
    has_openai = bool(os.getenv("OPENAI_API_KEY"))
    has_anthropic = bool(os.getenv("ANTHROPIC_API_KEY"))
    has_google = bool(os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY"))
    has_llm = has_openai or has_anthropic or has_google or bool(os.getenv("GROQ_API_KEY")) or bool(os.getenv("OPENROUTER_API_KEY")) or bool(os.getenv("APIFREELLM_API_KEY"))

    # Check Brokers
    has_bybit = bool(os.getenv("BYBIT_API_KEY") and os.getenv("BYBIT_API_SECRET"))
    has_ctrader = bool(os.getenv("CTRADER_CLIENT_ID") and os.getenv("CTRADER_ACCESS_TOKEN"))

    # Check Data Sources
    has_news = bool(os.getenv("NEWS_API_KEY"))

    llm_status = BootStatus.ACTIVE if has_llm else BootStatus.DEGRADED
    llm_details = "ATLAS Enabled" if has_llm else "ATLAS Disabled (No API Keys)"

    crypto_status = BootStatus.ACTIVE if has_bybit else BootStatus.PAPER
    crypto_details = "Rust Bybit Core" if has_bybit else "Simulated Execution"

    forex_status = BootStatus.ACTIVE if has_ctrader else BootStatus.PAPER
    forex_details = "cTrader MCP" if has_ctrader else "Simulated Execution"

    news_status = BootStatus.ACTIVE if has_news else BootStatus.DEGRADED
    news_details = "Live Feeds" if has_news else "Downweighted / Free Feeds"

    rule_set = "Strict Prop Rules" if account_profile == "prop_ctrader" else "Standard Risk Rules"

    print("\n" + "="*70)
    print("                 AI BRAVO — PREFLIGHT STATUS MATRIX")
    print("="*70)
    print(f" Account Profile:   {account_profile.upper()} ({rule_set})")
    print("-" * 70)
    print(f" {'COMPONENT':<20} | {'STATUS':<20} | {'DETAILS'}")
    print("-" * 70)
    print(f" {'LLM Intelligence':<20} | {llm_status:<29} | {llm_details}")
    print(f" {'Crypto (USDT)':<20} | {crypto_status:<29} | {crypto_details}")
    print(f" {'Forex / Metals':<20} | {forex_status:<29} | {forex_details}")
    print(f" {'News Brain':<20} | {news_status:<29} | {news_details}")
    print("="*70)
    print(" Add missing keys via Dashboard (http://localhost:3000) to instantly")
    print(" hot-reload components to ACTIVE without restarting.")
    print("="*70 + "\n")
