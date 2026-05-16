from telegram_agent import TelegramSignalAgent
import asyncio

async def train_agent():
    # Initialize the agent in offline mode
    agent = TelegramSignalAgent()
    
    # A set of complex real-world signal formats to "train" and test the parser
    training_data = [
        "BUY EURUSD @ 1.0900 SL 1.0850 TP 1.1000",
        "SELL GOLD NOW SL: 2300 TP: 2320",
        "LONG US30 AT 39000 STOPLOSS 38900 TAKEPROFIT 39500",
        "GBPJPY Sell by market 192.500 SL 193.000 TP 190.000",
        "BTCUSD SHORT 65000 S/L 66000 T/P 60000",
        "🔥 XAUUSD BUY NOW 🔥\nEntry: 2340\nSL: 2335\nTP: 2350",
        "SELL NAS100 @ 18500\nSTOP LOSS - 18600\nTAKE PROFIT - 18000",
        "BUY LIMIT EURUSD 1.0500 SL 1.0400 TP 1.0600", # Advanced limit order
        "CLOSE_ALL ALL TRADES NOW",
        "CLOSE_PARTIAL ticket 1234 volume 0.5",
        "MODIFY 1234 TP 1.0700"
    ]

    print("=== 🧠 SIGNAL ANALYSIS TRAINING & VALIDATION ===")
    success_count = 0
    
    for text in training_data:
        print(f"\n📨 Raw Signal:\n{text}")
        parsed = await agent.parse_signal(text)
        
        if parsed:
            print(f"✅ Parsed Successfully:")
            print(f"   Action: {parsed['action']}")
            print(f"   Asset:  {parsed['symbol']}")
            print(f"   SL:     {parsed['sl_price']}")
            print(f"   TP:     {parsed['tp_price']}")
            success_count += 1
        else:
            print("❌ Failed to parse signal.")
            
    print(f"\n📊 Training Complete: {success_count}/{len(training_data)} signals understood.")

if __name__ == '__main__':
    asyncio.run(train_agent())
