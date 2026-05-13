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
- action: "BUY", "SELL", "CLOSE_ALL", or "CANCEL_ALL"
- symbol: the asset ticker (e.g., "EURUSD", "XAUUSD"). Must be a string. Null if not applicable.
- risk_pct: the risk percentage (float). e.g., "risk 1%" -> 0.01. "risk 2.5%" -> 0.025. If not specified, default to 0.01.
- sl_pips: stop loss in pips (float). e.g., "10 pip stop loss" -> 10.0. If not specified, default to 10.0.
- tp_pips: take profit in pips (float). e.g., "20 pip tp" -> 20.0. If not specified, default to 0.0.

Example: "Buy EURUSD risk 2% with 15 pip sl and 30 pip tp"
{"action": "BUY", "symbol": "EURUSD", "risk_pct": 0.02, "sl_pips": 15.0, "tp_pips": 30.0}
"""

async def main():
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("Error: OPENAI_API_KEY not found in .env")
        return

    # Using standard OpenAI endpoint, if using openrouter you would configure base_url
    # For now, we stick to OpenAI client pointing to OpenAI.
    client = AsyncOpenAI(api_key=api_key)
    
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
                model="gpt-4o",  # or gpt-3.5-turbo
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
                    sl_price = price - sl_dist if sl_dist else 0.0
                    tp_price = price + tp_dist if tp_dist else 0.0
                    print(f"Executing BUY: {lot_size} lots {symbol} @ ~{price:.5f} | SL: {sl_price:.5f} | TP: {tp_price:.5f}")
                    res = await exchange.place_buy_order(symbol, lot_size, sl_price, tp_price)
                    print(f"Result: {res}")
                
                elif action == "SELL":
                    sl_price = price + sl_dist if sl_dist else 0.0
                    tp_price = price - tp_dist if tp_dist else 0.0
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
