import os
import re
import asyncio
import logging
from dotenv import load_dotenv
from trading.mt5_api import BravoMT5

# Try importing telethon for the Telegram listener
try:
    from telethon import TelegramClient, events
    TELETHON_AVAILABLE = True
except ImportError:
    TELETHON_AVAILABLE = False

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s [TelegramAgent] %(message)s")

class TelegramSignalAgent:
    def __init__(self, risk_pct: float = 0.01):
        self.risk_pct = risk_pct
        self.exchange = BravoMT5()
        self.exchange.connect()

    def parse_signal(self, text: str):
        """
        Regex-based parser derived from popular signal bots.
        Matches common patterns like:
        'BUY EURUSD @ 1.0900 SL 1.0850 TP 1.1000'
        'SELL GOLD NOW SL: 2300 TP: 2320'
        """
        text_upper = text.upper()
        
        # Action
        action_match = re.search(r'\b(BUY|SELL|LONG|SHORT)\b', text_upper)
        if not action_match:
            return None
            
        action = action_match.group(1)
        if action == 'LONG': action = 'BUY'
        if action == 'SHORT': action = 'SELL'
        
        # Asset
        asset_match = re.search(r'\b([A-Z]{6}|XAUUSD|XAGUSD|US30|GER40|NAS100|SPX500|GOLD|BTCUSD|ETHUSD)\b', text_upper)
        if not asset_match:
            return None
            
        asset = asset_match.group(1)
        if asset == 'GOLD': asset = 'XAUUSD'
        
        # SL and TP Prices
        sl_match = re.search(r'(?:SL|STOP LOSS|STOPLOSS|S/L)[\s:=-]*([0-9.]+)', text_upper)
        tp_match = re.search(r'(?:TP|TAKE PROFIT|TAKEPROFIT|T/P)[\s:=-]*([0-9.]+)', text_upper)
        
        sl = float(sl_match.group(1)) if sl_match else 0.0
        tp = float(tp_match.group(1)) if tp_match else 0.0
        
        return {
            "action": action,
            "symbol": asset,
            "sl_price": sl,
            "tp_price": tp,
            "raw": text
        }

    async def execute_parsed_signal(self, parsed: dict):
        action = parsed['action']
        symbol = parsed['symbol']
        sl_price = parsed['sl_price']
        tp_price = parsed['tp_price']
        
        current_price = await self.exchange.get_current_price(symbol)
        if not current_price:
            logging.error(f"Could not fetch current price for {symbol}")
            return
            
        # Determine pip multiplier to calculate SL pips for risk sizing
        pip_multiplier = 0.0001 if current_price < 50 else 1.0
        
        # Calculate Stop Loss distance in pips if SL price is provided
        if sl_price > 0:
            sl_dist = abs(current_price - sl_price)
            sl_pips = sl_dist / pip_multiplier
        else:
            sl_pips = 20.0  # Default to 20 pips if no SL provided
            
        # Calculate Lot Size
        lot_size = self.exchange.calculate_lot_size(symbol, sl_pips, self.risk_pct)
        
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
            parsed = agent.parse_signal(text)
            if parsed:
                print("Parsed:", parsed)
                await agent.execute_parsed_signal(parsed)
            else:
                print("No signal detected.")
        return

    client = TelegramClient('bravo_signal_copier', int(api_id), api_hash)
    agent = TelegramSignalAgent()
    
    @client.on(events.NewMessage)
    async def my_event_handler(event):
        text = event.raw_text
        parsed = agent.parse_signal(text)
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
