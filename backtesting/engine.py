import yfinance as yf
import pandas as pd
import numpy as np
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("BacktestEngine")

class BacktestEngine:
    """
    Simulates historical trading over 1 year of yfinance data.
    Uses mocked technical signals to simulate ATLAS decisions without extreme LLM costs.
    """
    
    def __init__(self, symbol: str = "BTC-USD", start_balance: float = 100000.0):
        self.symbol = symbol
        self.balance = start_balance
        self.initial_balance = start_balance
        self.equity_curve = [start_balance]
        self.trades = []
        self.open_position = None

    def fetch_data(self):
        log.info(f"Fetching 1 year of 1h historical data for {self.symbol}...")
        df = yf.download(self.symbol, period="1y", interval="1h")
        if df.empty:
            log.error("No data fetched.")
            return None
            
        # Calculate basic fast features
        df['ema_9'] = df['Close'].ewm(span=9).mean()
        df['ema_21'] = df['Close'].ewm(span=21).mean()
        
        delta = df['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        df['rsi_14'] = 100 - (100 / (1 + rs))
        
        df.dropna(inplace=True)
        return df

    def run(self):
        df = self.fetch_data()
        if df is None: return

        log.info(f"Starting backtest loop on {len(df)} candles...")
        
        for index, row in df.iterrows():
            current_price = row['Close']
            
            # 1. Manage open positions (Check SL/TP)
            if self.open_position:
                pos = self.open_position
                is_buy = pos['type'] == 'BUY'
                
                tp_hit = (is_buy and current_price >= pos['tp']) or (not is_buy and current_price <= pos['tp'])
                sl_hit = (is_buy and current_price <= pos['sl']) or (not is_buy and current_price >= pos['sl'])
                
                if tp_hit or sl_hit:
                    # Close position
                    exit_price = pos['tp'] if tp_hit else pos['sl']
                    pnl = (exit_price - pos['entry']) * pos['amount'] if is_buy else (pos['entry'] - exit_price) * pos['amount']
                    self.balance += pnl
                    self.trades.append({
                        "type": pos['type'],
                        "pnl": pnl,
                        "win": pnl > 0
                    })
                    self.open_position = None
            
            # 2. Mock ATLAS Decision (EMA Cross + RSI)
            if not self.open_position:
                signal = "HOLD"
                if row['ema_9'] > row['ema_21'] and row['rsi_14'] < 70:
                    signal = "BUY"
                elif row['ema_9'] < row['ema_21'] and row['rsi_14'] > 30:
                    signal = "SELL"
                    
                if signal != "HOLD":
                    # Simulated execution
                    risk_pct = 0.02
                    sl_pct = 0.02
                    tp_pct = 0.04
                    
                    tp = current_price * (1 + tp_pct) if signal == "BUY" else current_price * (1 - tp_pct)
                    sl = current_price * (1 - sl_pct) if signal == "BUY" else current_price * (1 + sl_pct)
                    
                    amount = (self.balance * risk_pct) / current_price
                    
                    self.open_position = {
                        "type": signal,
                        "entry": current_price,
                        "amount": amount,
                        "tp": tp,
                        "sl": sl
                    }
                    
            self.equity_curve.append(self.balance)
            
        self.report()

    def report(self):
        log.info("=== BACKTEST RESULTS ===")
        log.info(f"Initial Balance: ${self.initial_balance:.2f}")
        log.info(f"Final Balance:   ${self.balance:.2f}")
        
        if not self.trades:
            log.info("No trades executed.")
            return
            
        wins = sum(1 for t in self.trades if t['win'])
        total = len(self.trades)
        win_rate = (wins / total) * 100
        
        log.info(f"Total Trades: {total}")
        log.info(f"Win Rate:     {win_rate:.1f}%")
        
        # Max Drawdown
        eq_array = np.array(self.equity_curve)
        peak = np.maximum.accumulate(eq_array)
        drawdown = (eq_array - peak) / peak
        max_dd = drawdown.min() * 100
        
        log.info(f"Max Drawdown: {max_dd:.2f}%")
        
        # Sharpe (simplified, assuming risk free rate = 0)
        returns = pd.Series(self.equity_curve).pct_change().dropna()
        if returns.std() > 0:
            sharpe = (returns.mean() / returns.std()) * np.sqrt(252 * 24)  # 24h crypto market
            log.info(f"Sharpe Ratio: {sharpe:.2f}")

if __name__ == "__main__":
    engine = BacktestEngine()
    engine.run()
