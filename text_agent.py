import os
import json
import asyncio
from dotenv import load_dotenv
from openai import AsyncOpenAI
from trading.mt5_api import BravoMT5

load_dotenv()

PROMPT = """
You are an AI Trading Assistant. The user will give you a natural language command to execute a trade.
Extract the following details and return a JSON object (and ONLY a JSON object, no markdown, no backticks).

Fields:
- action: "BUY", "SELL", "CLOSE_ALL", "CANCEL_ALL", "MODIFY", or "CLOSE_PARTIAL"
- symbol: the asset ticker (e.g., "EURUSD", "XAUUSD"). Must be a string. Null if not applicable.
- risk_pct: the risk percentage (float). e.g., "risk 1%" -> 0.01. "risk 2.5%" -> 0.025. If not specified, default to 0.01.
- sl_pips: stop loss in pips (float). e.g., "10 pip stop loss" -> 10.0. If not specified, default to 10.0.
- tp_pips: take profit in pips (float). e.g., "20 pip tp" -> 20.0. If not specified, default to 0.0.
- ticket: the position ticket number (int) used for MODIFY and CLOSE_PARTIAL actions.
- volume: the trade volume to close (float) used for CLOSE_PARTIAL action.
- sl_price: exact stop loss absolute price (float). Use if specified instead of pips.
- tp_price: exact take profit absolute price (float). Use if specified instead of pips.

Examples:
1. "Buy EURUSD risk 2% with 15 pip sl and 30 pip tp"
{"action": "BUY", "symbol": "EURUSD", "risk_pct": 0.02, "sl_pips": 15.0, "tp_pips": 30.0}

2. "Modify position 123456 to have a new SL at 1.0800 and TP at 1.0900"
{"action": "MODIFY", "ticket": 123456, "sl_price": 1.0800, "tp_price": 1.0900}

3. "Close half of position 654321, 0.5 volume"
{"action": "CLOSE_PARTIAL", "ticket": 654321, "volume": 0.5}
"""

async def main():
    provider = os.getenv("LLM_PROVIDER", "openai").lower()

    api_key = None
    base_url = None
    model = os.getenv("LLM_MODEL")

    if provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY")
        if not model: model = "gpt-4o"
    elif provider == "openrouter":
        api_key = os.getenv("OPENROUTER_API_KEY")
        base_url = "https://openrouter.ai/api/v1"
        if not model: model = "google/gemini-2.5-pro"
    elif provider == "groq":
        api_key = os.getenv("GROQ_API_KEY")
        base_url = "https://api.groq.com/openai/v1"
        if not model: model = "llama3-70b-8192"
    elif provider == "apifreellm":
        api_key = os.getenv("APIFREELLM_API_KEY")
        base_url = "https://apifreellm.com/api/v1"
        if not model: model = "apifreellm"
    else:
        # Fallback to standard OpenAI config if unknown
        api_key = os.getenv("OPENAI_API_KEY")
        if not model: model = "gpt-4o"

    if not api_key:
        print(f"Error: API key for provider '{provider}' not found in .env")
        return

    client_args = {"api_key": api_key}
    if base_url:
        client_args["base_url"] = base_url

    client = AsyncOpenAI(**client_args)
    
    # Initialize exchange
    exchange = BravoMT5()
    info = exchange.connect()
    
    print("\n" + "="*50)
    print("🤖 TEXT-BASED TRADING AGENT")
    print("="*50)
    print(f"Connected to: {info.get('account_name', 'Unknown')}")
    print(f"Balance: ${info.get('balance', 0):.2f}")
    print("Enter your trade command natively (e.g., 'Buy EURUSD risk 2% with 20 pip SL').")
    print("Type 'exit' to quit.")
    print("="*50 + "\n")

    while True:
        try:
            cmd = input("Agent> ")
        except (KeyboardInterrupt, EOFError):
            break
            
        if cmd.lower() in ['exit', 'quit']:
            break
        if not cmd.strip():
            continue
            
        print("Thinking...")
        try:
            response = await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": PROMPT},
                    {"role": "user", "content": cmd}
                ],
                temperature=0.0
            )
            content = response.choices[0].message.content.strip()
            
            # Clean markdown if present
            if content.startswith("```json"):
                content = content[7:-3]
            elif content.startswith("```"):
                content = content[3:-3]
                
            data = json.loads(content)
            action = data.get("action")
            symbol = data.get("symbol")
            risk_pct = float(data.get("risk_pct", 0.01))
            sl_pips = float(data.get("sl_pips", 10.0))
            tp_pips = float(data.get("tp_pips", 0.0))
            ticket = data.get("ticket")
            volume = data.get("volume")
            sl_price_val = data.get("sl_price")
            tp_price_val = data.get("tp_price")
            
            print(f"Parsed Intent -> Action: {action} | Symbol: {symbol} | Risk: {risk_pct*100}% | SL: {sl_pips} pips | TP: {tp_pips} pips")
            
            if action == "CLOSE_ALL":
                print("Closing all positions...")
                await exchange.close_all_positions()
                print("Done.")
                continue
            
            if action == "CANCEL_ALL":
                print("Canceling all pending orders...")
                await exchange.cancel_all_pending_orders()
                print("Done.")
                continue

            if action == "MODIFY" and ticket is not None:
                sl = float(sl_price_val) if sl_price_val is not None else 0.0
                tp = float(tp_price_val) if tp_price_val is not None else 0.0
                print(f"Modifying position {ticket} -> SL: {sl} | TP: {tp}")
                res = await exchange.modify_position(int(ticket), sl=sl, tp=tp)
                print(f"Result: {res}")
                continue

            if action == "CLOSE_PARTIAL" and ticket is not None and volume is not None:
                vol = float(volume)
                print(f"Closing {vol} volume for position {ticket}")
                res = await exchange.close_partial(int(ticket), volume=vol)
                print(f"Result: {res}")
                continue

            if action in ["BUY", "SELL"] and symbol:
                # 1. Calculate lot size based on risk and balance
                lot_size = exchange.calculate_lot_size(symbol, sl_pips, risk_pct)
                
                # 2. Get current price to calculate SL/TP absolute prices
                price = await exchange.get_current_price(symbol)
                if not price:
                    print(f"Error: Could not fetch price for {symbol}.")
                    continue
                    
                # Basic pip multiplier: 0.0001 for typical forex (price < 50), else 1.0 (indices)
                pip_multiplier = 0.0001 if price < 50 else 1.0
                
                sl_dist = sl_pips * pip_multiplier
                tp_dist = tp_pips * pip_multiplier
                
                sl_price = 0.0
                tp_price = 0.0
                
                if action == "BUY":
                    sl_price = float(sl_price_val) if sl_price_val is not None else (price - sl_dist if sl_dist else 0.0)
                    tp_price = float(tp_price_val) if tp_price_val is not None else (price + tp_dist if tp_dist else 0.0)
                    print(f"Executing BUY: {lot_size} lots {symbol} @ ~{price:.5f} | SL: {sl_price:.5f} | TP: {tp_price:.5f}")
                    res = await exchange.place_buy_order(symbol, lot_size, sl_price, tp_price)
                    print(f"Result: {res}")
                
                elif action == "SELL":
                    sl_price = float(sl_price_val) if sl_price_val is not None else (price + sl_dist if sl_dist else 0.0)
                    tp_price = float(tp_price_val) if tp_price_val is not None else (price - tp_dist if tp_dist else 0.0)
                    print(f"Executing SELL: {lot_size} lots {symbol} @ ~{price:.5f} | SL: {sl_price:.5f} | TP: {tp_price:.5f}")
                    res = await exchange.place_sell_order(symbol, lot_size, sl_price, tp_price)
                    print(f"Result: {res}")

            else:
                print(f"Action '{action}' requires a symbol, but none was understood.")
                
        except Exception as e:
            print(f"Error processing command: {e}")

if __name__ == "__main__":
    # Workaround for Windows/Mac asyncio issues if any
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nExiting Agent.")
