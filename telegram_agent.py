import os
import re
import json
import asyncio
import logging
from dotenv import load_dotenv
from openai import AsyncOpenAI
from trading.mt5_api import BravoMT5

# Try importing telethon for the Telegram listener
try:
    from telethon import TelegramClient, events
    TELETHON_AVAILABLE = True
except ImportError:
    TELETHON_AVAILABLE = False

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s [TelegramAgent] %(message)s")

PROMPT = """
You are an AI Trading Assistant parsing a Telegram signal.
Extract the following details and return a JSON object (and ONLY a JSON object, no markdown, no backticks).
If the message is not a trading signal, return an empty JSON object {}.

Fields:
- action: "BUY", "SELL", "CLOSE_ALL", "CANCEL_ALL", "MODIFY", or "CLOSE_PARTIAL"
- symbol: the asset ticker (e.g., "EURUSD", "XAUUSD"). Must be a string. Null if not applicable.
- risk_pct: the risk percentage (float). e.g., "risk 1%" -> 0.01. If not specified, default to 0.01.
- sl_pips: stop loss in pips (float). e.g., "10 pip stop loss". Null if absolute price is provided.
- tp_pips: take profit in pips (float). Null if absolute price is provided.
- ticket: the position ticket number (int) used for MODIFY and CLOSE_PARTIAL actions.
- volume: the trade volume to close (float) used for CLOSE_PARTIAL action.
- sl_price: exact stop loss absolute price (float). Use if specified in the signal instead of pips.
- tp_price: exact take profit absolute price (float). Use if specified in the signal instead of pips.
"""

class TelegramSignalAgent:
    def __init__(self, risk_pct: float = 0.01):
        self.risk_pct = risk_pct
        self.exchange = BravoMT5()
        self.exchange.connect()
        
        provider = os.getenv("LLM_PROVIDER", "openai").lower()
        api_key = None
        base_url = None
        self.model = os.getenv("LLM_MODEL")
        
        if provider == "openai":
            api_key = os.getenv("OPENAI_API_KEY")
            if not self.model: self.model = "gpt-4o"
        elif provider == "openrouter":
            api_key = os.getenv("OPENROUTER_API_KEY")
            base_url = "https://openrouter.ai/api/v1"
            if not self.model: self.model = "google/gemini-2.5-pro"
        elif provider == "groq":
            api_key = os.getenv("GROQ_API_KEY")
            base_url = "https://api.groq.com/openai/v1"
            if not self.model: self.model = "llama3-70b-8192"
        elif provider == "apifreellm":
            api_key = os.getenv("APIFREELLM_API_KEY")
            base_url = "https://apifreellm.com/api/v1"
            if not self.model: self.model = "apifreellm"
        else:
            api_key = os.getenv("OPENAI_API_KEY")
            if not self.model: self.model = "gpt-4o"

        if not api_key:
            logging.error(f"Error: API key for provider '{provider}' not found in .env")
            
        client_args = {"api_key": api_key}
        if base_url:
            client_args["base_url"] = base_url

        self.client = AsyncOpenAI(**client_args)

    async def parse_signal(self, text: str):
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": PROMPT},
                    {"role": "user", "content": text}
                ],
                temperature=0.0
            )
            raw_content = response.choices[0].message.content.strip()

            if raw_content.startswith("```json"):
                raw_content = raw_content[7:-3]
            elif raw_content.startswith("```"):
                raw_content = raw_content[3:-3]

            data = json.loads(raw_content)

            action = data.get("action")
            if not action:
                return None

            return {
                "action": action,
                "symbol": data.get("symbol"),
                "risk_pct": float(data.get("risk_pct", self.risk_pct)),
                "sl_pips": float(data.get("sl_pips", 0.0)) if data.get("sl_pips") is not None else None,
                "tp_pips": float(data.get("tp_pips", 0.0)) if data.get("tp_pips") is not None else None,
                "ticket": data.get("ticket"),
                "volume": data.get("volume"),
                "sl_price": float(data.get("sl_price", 0.0)) if data.get("sl_price") is not None else 0.0,
                "tp_price": float(data.get("tp_price", 0.0)) if data.get("tp_price") is not None else 0.0,
                "raw": text
            }
        except Exception as e:
            logging.error(f"Error parsing signal via LLM: {e}")
            return None

    async def execute_parsed_signal(self, parsed: dict):
        action = parsed['action']
        symbol = parsed['symbol']
        sl_price = parsed['sl_price']
        tp_price = parsed['tp_price']
        sl_pips = parsed['sl_pips']
        risk_pct = parsed['risk_pct']
        ticket = parsed['ticket']
        volume = parsed['volume']
        
        if action == "CLOSE_ALL":
            logging.info("Executing CLOSE_ALL via Telegram signal...")
            res = await self.exchange.close_all_positions()
            logging.info(f"Result: {res}")
            return
            
        if action == "CANCEL_ALL":
            logging.info("Executing CANCEL_ALL via Telegram signal...")
            res = await self.exchange.cancel_all_pending_orders()
            logging.info(f"Result: {res}")
            return
            
        if action == "MODIFY" and ticket is not None:
            logging.info(f"Executing MODIFY for ticket {ticket} | SL: {sl_price} | TP: {tp_price}")
            res = await self.exchange.modify_position(int(ticket), sl=sl_price, tp=tp_price)
            logging.info(f"Result: {res}")
            return

        if action == "CLOSE_PARTIAL" and ticket is not None and volume is not None:
            logging.info(f"Executing CLOSE_PARTIAL {volume} vol for ticket {ticket}")
            res = await self.exchange.close_partial(int(ticket), float(volume))
            logging.info(f"Result: {res}")
            return

        if action in ["BUY", "SELL"] and symbol:
            current_price = await self.exchange.get_current_price(symbol)
            if not current_price:
                logging.error(f"Could not fetch current price for {symbol}")
                return

            # Determine pip multiplier to calculate SL pips for risk sizing if only SL price is provided
            pip_multiplier = 0.0001 if current_price < 50 else 1.0

            if sl_price > 0 and sl_pips is None:
                sl_dist = abs(current_price - sl_price)
                sl_pips = sl_dist / pip_multiplier
            elif sl_pips is None:
                sl_pips = 20.0  # Default to 20 pips if no SL provided

            # Calculate Lot Size
            lot_size = self.exchange.calculate_lot_size(symbol, sl_pips, risk_pct)

            logging.info(f"Executing {action} {lot_size} lots of {symbol} | SL: {sl_price} | TP: {tp_price}")

            if action == "BUY":
                res = await self.exchange.place_buy_order(symbol, lot_size, sl_price, tp_price)
                logging.info(f"Result: {res}")
            elif action == "SELL":
                res = await self.exchange.place_sell_order(symbol, lot_size, sl_price, tp_price)
                logging.info(f"Result: {res}")

async def run_telethon_bot():
    api_id = os.getenv("TELEGRAM_API_ID")
    api_hash = os.getenv("TELEGRAM_API_HASH")
    
    if not api_id or not api_hash:
        logging.error("Please set TELEGRAM_API_ID and TELEGRAM_API_HASH in your .env file.")
        logging.info("For now, running in terminal test mode. Type a signal to test the regex parser.")
        agent = TelegramSignalAgent()
        while True:
            text = input("Test Signal> ")
            if text.lower() in ['exit', 'quit']: break
            parsed = await agent.parse_signal(text)
            if parsed:
                print("Parsed:", parsed)
                await agent.execute_parsed_signal(parsed)
            else:
                print("No signal detected.")
        return

    client = TelegramClient('data/sessions/bravo_signal_copier', int(api_id), api_hash)
    agent = TelegramSignalAgent()
    
    @client.on(events.NewMessage)
    async def my_event_handler(event):
        import core.engine

        text = event.raw_text
        parsed = await agent.parse_signal(text)
        if parsed:
            logging.info(f"Signal Detected from chat {event.chat_id}: {parsed}")
            await agent.execute_parsed_signal(parsed)
            
    await client.start()
    logging.info("Telegram Signal Copier running... Listening for signals.")
    await client.run_until_disconnected()

if __name__ == '__main__':
    try:
        asyncio.run(run_telethon_bot())
    except KeyboardInterrupt:
        logging.info("Shutting down.")
