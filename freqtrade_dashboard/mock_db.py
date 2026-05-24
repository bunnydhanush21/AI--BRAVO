import sqlite3
import datetime
import os

DB_NAME = "mock_freqtrade.sqlite"

def create_mock_db():
    if os.path.exists(DB_NAME):
        os.remove(DB_NAME)
        print(f"Removed existing {DB_NAME}")

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    # Create Freqtrade trades table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exchange TEXT NOT NULL,
            pair TEXT NOT NULL,
            is_open INTEGER NOT NULL, -- 1 = Open, 0 = Closed
            open_rate REAL NOT NULL,
            close_rate REAL,
            stake_amount REAL NOT NULL,
            amount REAL NOT NULL,
            fee_open REAL NOT NULL,
            fee_close REAL,
            open_date TEXT NOT NULL,
            close_date TEXT,
            strategy TEXT,
            enter_tag TEXT,
            exit_reason TEXT
        )
    """)

    # Create Telegram signals table (for the signal overlay parsed by the agent)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS telegram_signals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            action TEXT NOT NULL, -- BUY, SELL
            price REAL NOT NULL,
            raw_message TEXT
        )
    """)

    # Insert sample completed trades
    now = datetime.datetime.utcnow()
    
    # 1. Closed Trade BTC/USDT (Profitable)
    t1_open = (now - datetime.timedelta(hours=5)).strftime("%Y-%m-%d %H:%M:%S")
    t1_close = (now - datetime.timedelta(hours=3)).strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO trades (exchange, pair, is_open, open_rate, close_rate, stake_amount, amount, fee_open, fee_close, open_date, close_date, strategy, enter_tag, exit_reason)
        VALUES ('binance', 'BTC/USDT', 0, 92000.0, 93500.0, 100.0, 0.001087, 0.0001, 0.0001, ?, ?, 'AtlasGridStrategy', 'llm_signal_buy', 'target_reached')
    """, (t1_open, t1_close))

    # 2. Closed Trade ETH/USDT (Loss)
    t2_open = (now - datetime.timedelta(hours=8)).strftime("%Y-%m-%d %H:%M:%S")
    t2_close = (now - datetime.timedelta(hours=6)).strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO trades (exchange, pair, is_open, open_rate, close_rate, stake_amount, amount, fee_open, fee_close, open_date, close_date, strategy, enter_tag, exit_reason)
        VALUES ('binance', 'ETH/USDT', 0, 3100.0, 3050.0, 100.0, 0.032258, 0.0001, 0.0001, ?, ?, 'AtlasGridStrategy', 'vjepa_confluence', 'stop_loss')
    """, (t2_open, t2_close))

    # 3. Active Open Position BTC/USDT (Open)
    t3_open = (now - datetime.timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO trades (exchange, pair, is_open, open_rate, close_rate, stake_amount, amount, fee_open, fee_close, open_date, close_date, strategy, enter_tag, exit_reason)
        VALUES ('binance', 'BTC/USDT', 1, 92500.0, NULL, 150.0, 0.001621, 0.0001, NULL, ?, NULL, 'AtlasGridStrategy', 'telegram_fast_signal', NULL)
    """, (t3_open,))

    # 4. Closed Stock Trade AAPL (Profitable)
    t4_open = (now - datetime.timedelta(days=2)).strftime("%Y-%m-%d %H:%M:%S")
    t4_close = (now - datetime.timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO trades (exchange, pair, is_open, open_rate, close_rate, stake_amount, amount, fee_open, fee_close, open_date, close_date, strategy, enter_tag, exit_reason)
        VALUES ('yfinance', 'AAPL', 0, 180.0, 185.0, 500.0, 2.777778, 0.0, 0.0, ?, ?, 'StockAtlasStrategy', 'macro_sentiment', 'trailing_stop')
    """, (t4_open, t4_close))

    # Insert parsed Telegram signals (which led to the trades above, or stood as alerts)
    # Signal that triggered BTC Trade #1
    s1_time = (now - datetime.timedelta(hours=5, minutes=10)).strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO telegram_signals (symbol, timestamp, action, price, raw_message)
        VALUES ('BTC/USDT', ?, 'BUY', 91950.0, 'ALERT: Bullish engulfing pattern detected on BTC. Support at 91800. Strong buy volume. [Parsed via VL-JEPA]')
    """, (s1_time,))

    # Signal that triggered ETH Trade #2
    s2_time = (now - datetime.timedelta(hours=8, minutes=15)).strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO telegram_signals (symbol, timestamp, action, price, raw_message)
        VALUES ('ETH/USDT', ?, 'BUY', 3098.0, 'ALERT: ETH cross above 200 EMA on 15m. Sentiment index is 75% bullish. Enter long.')
    """, (s2_time,))

    # Signal that triggered BTC Trade #3
    s3_time = (now - datetime.timedelta(hours=1, minutes=5)).strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO telegram_signals (symbol, timestamp, action, price, raw_message)
        VALUES ('BTC/USDT', ?, 'BUY', 92480.0, 'VIP CHANNEL: BTC breakout above flag. Target 94000. SL 91500.')
    """, (s3_time,))

    # Extra signal that did not trigger a trade (filtered out by pre-trade validators)
    s4_time = (now - datetime.timedelta(hours=4)).strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO telegram_signals (symbol, timestamp, action, price, raw_message)
        VALUES ('BTC/USDT', ?, 'SELL', 93100.0, 'SCALPER CHANNEL: Quick short BTC. Target 92500. [Rejected: Trend Confluence Alignment failed]')
    """, (s4_time,))

    conn.commit()
    conn.close()
    print(f"Mock database '{DB_NAME}' created successfully with 4 trades and 4 Telegram signals.")

if __name__ == "__main__":
    create_mock_db()
