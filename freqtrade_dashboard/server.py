import os
import sqlite3
import datetime
import argparse
import logging
import aiohttp
import pandas as pd
import numpy as np
import yfinance as yf
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [Dashboard] %(levelname)s - %(message)s")
logger = logging.getLogger("FreqtradeDashboard")

app = FastAPI(title="Freqtrade SQLite Visual Dashboard")

# CORS middleware for local API queries
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Parse command line database path
DB_PATH = "mock_freqtrade.sqlite"

class TelegramSignalInput(BaseModel):
    symbol: str
    action: str
    price: float
    raw_message: str = ""

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# Helper to normalize Freqtrade pairs to Binance format (e.g., BTC/USDT -> BTCUSDT)
def get_binance_symbol(pair: str) -> str:
    return pair.replace("/", "").replace(":", "")

# Helper to format Freqtrade timestamp strings to Unix timestamps (seconds)
def parse_date_to_timestamp(date_str: str) -> int:
    if not date_str:
        return 0
    try:
        # Freqtrade format: '2026-05-24 14:00:00'
        dt = datetime.datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
        return int(dt.replace(tzinfo=datetime.timezone.utc).timestamp())
    except Exception:
        try:
            # ISO format
            dt = datetime.datetime.fromisoformat(date_str.replace("Z", "+00:00"))
            return int(dt.timestamp())
        except Exception:
            return 0

# --- API ENDPOINTS ---

@app.get("/api/trades")
async def get_trades():
    """Retrieve historical trades and active open positions from the Freqtrade SQLite database."""
    if not os.path.exists(DB_PATH):
        raise HTTPException(status_code=404, detail=f"Database file not found at {DB_PATH}")
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, exchange, pair, is_open, open_rate, close_rate, 
                   stake_amount, amount, fee_open, fee_close, open_date, close_date, 
                   strategy, enter_tag, exit_reason 
            FROM trades
            ORDER BY open_date DESC
        """)
        rows = cursor.fetchall()
        conn.close()
        
        trades = []
        for r in rows:
            trade = dict(r)
            # Add Unix timestamps for the charting engine
            trade["open_timestamp"] = parse_date_to_timestamp(trade["open_date"])
            trade["close_timestamp"] = parse_date_to_timestamp(trade["close_date"]) if trade["close_date"] else None
            trades.append(trade)
            
        return trades
    except Exception as e:
        logger.error(f"Error querying trades: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/signals")
async def get_signals():
    """Retrieve parsed Telegram signals."""
    if not os.path.exists(DB_PATH):
        return []
    
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        # Verify if table exists first
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='telegram_signals'")
        if not cursor.fetchone():
            conn.close()
            return []
            
        cursor.execute("SELECT id, symbol, timestamp, action, price, raw_message FROM telegram_signals ORDER BY timestamp DESC")
        rows = cursor.fetchall()
        conn.close()
        
        signals = []
        for r in rows:
            sig = dict(r)
            sig["timestamp_unix"] = parse_date_to_timestamp(sig["timestamp"])
            signals.append(sig)
        return signals
    except Exception as e:
        logger.error(f"Error querying signals: {e}")
        return []

@app.post("/api/signals")
async def add_signal(sig: TelegramSignalInput):
    """Receive and record a new Telegram signal parsed by the agent."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Ensure table exists
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS telegram_signals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                action TEXT NOT NULL,
                price REAL NOT NULL,
                raw_message TEXT
            )
        """)
        
        now_str = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute("""
            INSERT INTO telegram_signals (symbol, timestamp, action, price, raw_message)
            VALUES (?, ?, ?, ?, ?)
        """, (sig.symbol, now_str, sig.action.upper(), sig.price, sig.raw_message))
        
        conn.commit()
        conn.close()
        logger.info(f"Recorded Telegram signal for {sig.symbol}: {sig.action} @ {sig.price}")
        return {"status": "ok", "message": "Signal recorded successfully"}
    except Exception as e:
        logger.error(f"Failed to record signal: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/candles")
async def get_candles(symbol: str, timeframe: str = "1h", limit: int = 300):
    """Retrieve historical price candles. Uses Binance for Crypto, Yahoo Finance for Stocks."""
    symbol_upper = symbol.upper()
    
    # 1. Fetch Stock candles via yfinance
    if "/" not in symbol_upper:
        try:
            logger.info(f"Fetching stock candles for {symbol_upper} from yfinance")
            period_map = {"1m": "1d", "5m": "5d", "15m": "7d", "1h": "1mo", "1d": "1y"}
            interval_map = {"1m": "1m", "5m": "5m", "15m": "15m", "1h": "1h", "1d": "1d"}
            
            period = period_map.get(timeframe, "1mo")
            interval = interval_map.get(timeframe, "1h")
            
            ticker = yf.Ticker(symbol_upper)
            df = ticker.history(period=period, interval=interval)
            
            if df.empty:
                raise HTTPException(status_code=404, detail=f"No yfinance data found for stock {symbol_upper}")
                
            candles = []
            for idx, row in df.iterrows():
                # Get unix timestamp in seconds
                t_sec = int(idx.to_pydatetime().replace(tzinfo=datetime.timezone.utc).timestamp())
                candles.append({
                    "time": t_sec,
                    "open": float(row["Open"]),
                    "high": float(row["High"]),
                    "low": float(row["Low"]),
                    "close": float(row["Close"]),
                    "volume": float(row["Volume"])
                })
            return candles[:limit]
        except Exception as e:
            logger.error(f"Error fetching stock data for {symbol_upper}: {e}")
            raise HTTPException(status_code=500, detail=str(e))
            
    # 2. Fetch Crypto candles via Binance API
    else:
        binance_symbol = get_binance_symbol(symbol_upper)
        # Standardize timeframe to binance format
        tf_map = {"1m": "1m", "5m": "5m", "15m": "15m", "1h": "1h", "1d": "1d"}
        binance_tf = tf_map.get(timeframe, "1h")
        
        url = f"https://api.binance.com/api/v3/klines?symbol={binance_symbol}&interval={binance_tf}&limit={limit}"
        logger.info(f"Fetching crypto candles for {binance_symbol} from Binance API: {url}")
        
        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(url) as response:
                    if response.status != 200:
                        err_text = await response.text()
                        raise HTTPException(status_code=response.status, detail=f"Binance API returned: {err_text}")
                    data = await response.json()
                    
                    candles = []
                    for k in data:
                        candles.append({
                            "time": int(k[0] // 1000), # convert ms to seconds
                            "open": float(k[1]),
                            "high": float(k[2]),
                            "low": float(k[3]),
                            "close": float(k[4]),
                            "volume": float(k[5])
                        })
                    return candles
            except Exception as e:
                logger.error(f"Error fetching crypto candles: {e}")
                raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/indicators")
async def get_indicators(symbol: str, timeframe: str = "1h", limit: int = 300):
    """Calculate standard and advanced technical indicators on historical candles."""
    candles = await get_candles(symbol, timeframe, limit)
    if not candles:
        return {}
        
    df = pd.DataFrame(candles)
    
    # --- Standard Indicators ---
    
    # 1. Bollinger Bands (20 period, 2 Standard Deviations)
    df["sma20"] = df["close"].rolling(window=20).mean()
    df["std20"] = df["close"].rolling(window=20).std()
    df["bb_upper"] = df["sma20"] + (df["std20"] * 2)
    df["bb_lower"] = df["sma20"] - (df["std20"] * 2)
    
    # 2. RSI (14 period)
    delta = df["close"].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / (loss + 1e-9)
    df["rsi"] = 100 - (100 / (1 + rs))
    
    # 3. MACD (EMA 12, EMA 26, Signal 9)
    df["ema12"] = df["close"].ewm(span=12, adjust=False).mean()
    df["ema26"] = df["close"].ewm(span=26, adjust=False).mean()
    df["macd"] = df["ema12"] - df["ema26"]
    df["macd_signal"] = df["macd"].ewm(span=9, adjust=False).mean()
    df["macd_hist"] = df["macd"] - df["macd_signal"]
    
    # Fill NaNs for safety
    df = df.replace({np.nan: None})
    
    # Prepare Bollinger, RSI, and MACD response datasets
    times = df["time"].tolist()
    
    bb_data = []
    rsi_data = []
    macd_data = []
    
    for i in range(len(df)):
        t = times[i]
        if df["sma20"].iloc[i] is not None:
            bb_data.append({
                "time": t,
                "middle": df["sma20"].iloc[i],
                "upper": df["bb_upper"].iloc[i],
                "lower": df["bb_lower"].iloc[i]
            })
        if df["rsi"].iloc[i] is not None:
            rsi_data.append({
                "time": t,
                "value": df["rsi"].iloc[i]
            })
        if df["macd"].iloc[i] is not None:
            macd_data.append({
                "time": t,
                "macd": df["macd"].iloc[i],
                "signal": df["macd_signal"].iloc[i],
                "histogram": df["macd_hist"].iloc[i]
            })

    # --- Advanced Indicators ---
    
    # 4. Fair Value Gaps (FVG)
    # Highlight imbalance gaps: 3-candle pattern.
    # Bullish FVG: Low[i+2] > High[i]
    # Bearish FVG: High[i+2] < Low[i]
    fvgs = []
    for i in range(len(df) - 2):
        high_i = df["high"].iloc[i]
        low_i = df["low"].iloc[i]
        
        high_i2 = df["high"].iloc[i+2]
        low_i2 = df["low"].iloc[i+2]
        
        t_gap = times[i+1]
        
        # Bullish Gap
        if low_i2 > high_i:
            fvgs.append({
                "time": t_gap,
                "type": "bullish",
                "top": low_i2,
                "bottom": high_i,
                "color": "rgba(16, 185, 129, 0.15)" # Semi-transparent green
            })
        # Bearish Gap
        elif high_i2 < low_i:
            fvgs.append({
                "time": t_gap,
                "type": "bearish",
                "top": low_i,
                "bottom": high_i2,
                "color": "rgba(239, 68, 68, 0.15)" # Semi-transparent red
            })

    # 5. Volume Profile (Volume at Price range)
    # Bin closure prices into 24 ranges and sum volumes
    close_min = df["close"].min()
    close_max = df["close"].max()
    price_range = close_max - close_min
    
    volume_profile = []
    if price_range > 0:
        bins = 24
        bin_size = price_range / bins
        bin_edges = [close_min + i * bin_size for i in range(bins + 1)]
        
        volumes_in_bins = [0.0] * bins
        for idx, row in df.iterrows():
            c = row["close"]
            v = row["volume"]
            # Find matching bin index
            bin_idx = min(int((c - close_min) / bin_size), bins - 1)
            volumes_in_bins[bin_idx] += v
            
        for i in range(bins):
            center_price = bin_edges[i] + (bin_size / 2)
            volume_profile.append({
                "price": round(center_price, 4),
                "volume": float(volumes_in_bins[i])
            })
            
    return {
        "bollinger": bb_data,
        "rsi": rsi_data,
        "macd": macd_data,
        "fvg": fvgs,
        "volume_profile": volume_profile
    }

# --- PAGE ROUTING & STATIC FILES ---

# Fallback route for index.html
@app.get("/")
async def root():
    return FileResponse(os.path.join(os.path.dirname(__file__), "static", "index.html"))

# Mount static folder
static_path = os.path.join(os.path.dirname(__file__), "static")
if not os.path.exists(static_path):
    os.makedirs(static_path)
app.mount("/static", StaticFiles(directory=static_path), name="static")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Launch Freqtrade Visual Dashboard")
    parser.add_argument("--db", type=str, default="mock_freqtrade.sqlite", help="Path to Freqtrade SQLite database")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Server host IP")
    parser.add_argument("--port", type=int, default=8000, help="Server port number")
    args = parser.parse_args()
    
    DB_PATH = args.db
    logger.info(f"Starting server pointing to database: {DB_PATH}")
    
    import uvicorn
    uvicorn.run(app, host=args.host, port=args.port)
