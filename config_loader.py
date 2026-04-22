"""AI Bravo — Configuration Loader"""
import os
from dotenv import load_dotenv

load_dotenv()

CONFIG = {
    # ── Exchange Connection (Perps) ──
    "private_key": os.getenv("BRAVO_PRIVATE_KEY"),
    "mnemonic": os.getenv("BRAVO_MNEMONIC"),
    "network": os.getenv("BRAVO_NETWORK", "mainnet"),
    "vault_address": os.getenv("BRAVO_VAULT_ADDRESS"),

    # ── MT5 Funded Account ──
    "mt5_login": os.getenv("MT5_LOGIN"),
    "mt5_password": os.getenv("MT5_PASSWORD"),
    "mt5_server": os.getenv("MT5_SERVER"),
    "mt5_path": os.getenv("MT5_PATH"),
    "mt5_prop_firm": os.getenv("MT5_PROP_FIRM"),  # Override: fundednext, ftmo, the5ers, myforexfunds

    # ── Trading ──
    "mode": os.getenv("BRAVO_MODE", "perps"),  # "perps" or "mt5"
    "assets": os.getenv("BRAVO_ASSETS", "BTC"),
    "interval": os.getenv("BRAVO_INTERVAL", "1h"),

    # ── ATLAS LLM ──
    "llm_provider": os.getenv("LLM_PROVIDER", "openai"),
    "llm_model": os.getenv("LLM_MODEL"),

    # ── API Keys ──
    "openai_api_key": os.getenv("OPENAI_API_KEY"),
    "anthropic_api_key": os.getenv("ANTHROPIC_API_KEY"),
    "google_api_key": os.getenv("GOOGLE_API_KEY"),

    # ── Local API server ──
    "api_host": os.getenv("BRAVO_API_HOST", "0.0.0.0"),
    "api_port": os.getenv("BRAVO_API_PORT", "8080"),
}
