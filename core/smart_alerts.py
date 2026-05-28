import os
import requests
import logging
from typing import Dict, Any

class SmartAlerts:
    """
    Real-time alerting engine pushing high-conviction multi-factor 
    confluence signals to Telegram or Discord.
    """

    def __init__(self):
        self.telegram_bot_token = os.getenv("TG_BOT_TOKEN")
        self.telegram_chat_id = os.getenv("TG_CHAT_ID")
        self.discord_webhook = os.getenv("DISCORD_WEBHOOK_URL")

    def evaluate_and_alert(self, asset: str, decision: Dict[str, Any], pattern_data: Dict[str, Any], fundamentals: str, crypto_metrics: str):
        """
        Evaluate if a decision constitutes a 'Smart Alert' based on score-first confluence.
        """
        confidence = decision.get("confidence", 0)
        action = decision.get("action", "hold").upper()
        
        # Only alert on high conviction trades
        if action == "HOLD" or confidence < 80:
            return

        # Check for technical confluence (e.g. DIVERGENCE + High Confidence)
        patterns = pattern_data.get(asset, {})
        has_divergence = patterns.get("divergence") in ["BULLISH_DIVERGENCE", "BEARISH_DIVERGENCE"]
        dist_to_level = patterns.get("dist_to_support_pct" if action == "BUY" else "dist_to_resistance_pct", 100)

        is_confluent = has_divergence or (dist_to_level < 1.0) # Within 1% of S/R

        if is_confluent:
            msg = (
                f"🚨 **SMART ALERT: {action} {asset}** 🚨\n"
                f"Confidence: {confidence}%\n"
                f"Confluence: {'Divergence Detected' if has_divergence else 'At Key Level'}\n"
                f"Rationale: {decision.get('rationale', 'N/A')}\n"
                f"---\n"
                f"{fundamentals.strip() if fundamentals else ''}\n"
                f"---\n"
                f"Risk Level: {decision.get('risk_level', 'Unknown')}"
            )
            self._send_telegram(msg)
            self._send_discord(msg)

    def _send_telegram(self, message: str):
        if not self.telegram_bot_token or not self.telegram_chat_id:
            return
            
        try:
            url = f"https://api.telegram.org/bot{self.telegram_bot_token}/sendMessage"
            payload = {
                "chat_id": self.telegram_chat_id,
                "text": message,
                "parse_mode": "Markdown"
            }
            requests.post(url, json=payload, timeout=5)
        except Exception as e:
            logging.error(f"Telegram alert failed: {e}")

    def _send_discord(self, message: str):
        if not self.discord_webhook:
            return
            
        try:
            payload = {"content": message}
            requests.post(self.discord_webhook, json=payload, timeout=5)
        except Exception as e:
            logging.error(f"Discord alert failed: {e}")
