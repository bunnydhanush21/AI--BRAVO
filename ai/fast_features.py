import numpy as np
from numba import njit
from collections import deque

@njit(cache=True)
def calc_ema_numba(prices, period):
    """
    Fast EMA calculation using Numba.
    prices: numpy array of close prices
    """
    n = len(prices)
    if n < period:
        return np.full(n, np.nan)
    
    alpha = 2.0 / (period + 1.0)
    ema = np.empty(n)
    
    # Simple moving average for the first 'period' window
    ema[period-1] = np.mean(prices[:period])
    for i in range(period-1):
        ema[i] = np.nan
        
    for i in range(period, n):
        ema[i] = (prices[i] - ema[i-1]) * alpha + ema[i-1]
        
    return ema

@njit(cache=True)
def calc_rsi_numba(prices, period=14):
    n = len(prices)
    if n <= period:
        return np.full(n, np.nan)
        
    deltas = np.diff(prices)
    gains = np.maximum(deltas, 0.0)
    losses = np.maximum(-deltas, 0.0)
    
    avg_gain = np.empty(n)
    avg_loss = np.empty(n)
    rsi = np.full(n, np.nan)
    
    avg_gain[period] = np.mean(gains[:period])
    avg_loss[period] = np.mean(losses[:period])
    
    if avg_loss[period] == 0:
        rsi[period] = 100.0
    else:
        rs = avg_gain[period] / avg_loss[period]
        rsi[period] = 100.0 - (100.0 / (1.0 + rs))
        
    for i in range(period + 1, n):
        avg_gain[i] = (avg_gain[i-1] * (period - 1) + gains[i-1]) / period
        avg_loss[i] = (avg_loss[i-1] * (period - 1) + losses[i-1]) / period
        
        if avg_loss[i] == 0:
            rsi[i] = 100.0
        else:
            rs = avg_gain[i] / avg_loss[i]
            rsi[i] = 100.0 - (100.0 / (1.0 + rs))
            
    return rsi

@njit(cache=True)
def calc_macd_numba(prices, fast=12, slow=26, signal=9):
    n = len(prices)
    if n < slow + signal:
        return np.full(n, np.nan), np.full(n, np.nan), np.full(n, np.nan)
        
    ema_fast = calc_ema_numba(prices, fast)
    ema_slow = calc_ema_numba(prices, slow)
    macd_line = ema_fast - ema_slow
    
    # Calculate signal line (EMA of MACD line)
    # We must slice out the NaNs before doing EMA
    macd_valid = macd_line[slow-1:]
    signal_line_valid = calc_ema_numba(macd_valid, signal)
    
    signal_line = np.full(n, np.nan)
    signal_line[slow-1:] = signal_line_valid
    
    macd_hist = macd_line - signal_line
    return macd_line, signal_line, macd_hist

@njit(cache=True)
def calc_atr_numba(highs, lows, closes, period=14):
    n = len(highs)
    if n <= period:
        return np.full(n, np.nan)
        
    tr = np.empty(n)
    tr[0] = highs[0] - lows[0]
    
    for i in range(1, n):
        hl = highs[i] - lows[i]
        hc = np.abs(highs[i] - closes[i-1])
        lc = np.abs(lows[i] - closes[i-1])
        tr[i] = max(hl, hc, lc)
        
    atr = np.full(n, np.nan)
    # Wilder's Smoothing for ATR
    atr[period] = np.mean(tr[1:period+1])
    for i in range(period+1, n):
        atr[i] = (atr[i-1] * (period - 1) + tr[i]) / period
        
    return atr

class RollingWindow:
    """
    Maintains a rolling window of OHLCV data using fast collections.deque.
    Converts to numpy arrays on demand for Numba execution.
    """
    def __init__(self, maxlen=100):
        self.maxlen = maxlen
        self.closes = deque(maxlen=maxlen)
        self.highs = deque(maxlen=maxlen)
        self.lows = deque(maxlen=maxlen)
        self.volumes = deque(maxlen=maxlen)
        
    def add_tick(self, high, low, close, volume):
        self.highs.append(float(high))
        self.lows.append(float(low))
        self.closes.append(float(close))
        self.volumes.append(float(volume))
        
    def is_ready(self):
        return len(self.closes) == self.maxlen
        
    def get_latest_features(self):
        """Calculates features using Numba and returns the latest values."""
        if not self.is_ready():
            return None
            
        c = np.array(self.closes)
        h = np.array(self.highs)
        l = np.array(self.lows)
        v = np.array(self.volumes)
        
        ema_9 = calc_ema_numba(c, 9)[-1]
        ema_21 = calc_ema_numba(c, 21)[-1]
        ema_50 = calc_ema_numba(c, 50)[-1]
        rsi_14 = calc_rsi_numba(c, 14)[-1]
        macd_line, macd_signal, macd_hist = calc_macd_numba(c)
        atr_14 = calc_atr_numba(h, l, c, 14)[-1]
        
        # Volatility & Returns
        ret_1 = (c[-1] - c[-2]) / c[-2]
        ret_5 = (c[-1] - c[-6]) / c[-6]
        
        returns = np.diff(c) / c[:-1]
        volatility_14 = np.std(returns[-14:])
        
        return {
            "ema_9": ema_9,
            "ema_21": ema_21,
            "ema_50": ema_50,
            "rsi_14": rsi_14,
            "macd_line": macd_line[-1],
            "macd_signal": macd_signal[-1],
            "macd_hist": macd_hist[-1],
            "atr_14": atr_14,
            "return_1": ret_1,
            "return_5": ret_5,
            "volatility_14": volatility_14
        }
