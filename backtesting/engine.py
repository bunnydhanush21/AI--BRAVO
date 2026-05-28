import yfinance as yf
import pandas as pd
import numpy as np
import logging

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)
log = logging.getLogger("BacktestEngine")


class BacktestEngine:
    """
    Simulates historical trading over 1 year of yfinance data.
    Uses dynamic JSON rules to simulate AI-generated strategies without Pine Script.
    Now supports CROSS-ASSET backtesting to prevent curve-fitting.
    """

    def __init__(
        self,
        symbols: list = None,
        start_balance: float = 100000.0,
        rules: dict = None,
    ):
        self.symbols = symbols or ["BTC-USD", "ETH-USD"]
        self.balance = start_balance
        self.initial_balance = start_balance
        self.equity_curve = [start_balance]
        self.trades = []
        self.open_position = None
        self.rules = rules or {"buy": [], "sell": []}

    def fetch_data(self, symbol: str):
        log.info(f"Fetching 1 year of 1h historical data for {symbol}...")
        df = yf.download(symbol, period="1y", interval="1h")
        if df.empty:
            log.error("No data fetched.")
            return None

        # Calculate basic fast features
        df["ema_9"] = df["Close"].ewm(span=9).mean()
        df["ema_21"] = df["Close"].ewm(span=21).mean()

        delta = df["Close"].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        df["rsi_14"] = 100 - (100 / (1 + rs))

        df.dropna(inplace=True)
        return df

    def _evaluate_rules(self, df: pd.DataFrame, rule_list: list) -> pd.Series:
        """Vectorized evaluation of a list of rules. All rules must be true (AND)."""
        if not rule_list:
            return pd.Series(False, index=df.index)

        final_mask = pd.Series(True, index=df.index)

        for rule in rule_list:
            ind1 = rule.get("indicator")
            op = rule.get("operator")
            val = rule.get("value")

            if ind1 not in df.columns:
                continue

            series1 = df[ind1]

            # If value is a string, it might be another column (e.g. 'ema_21')
            if isinstance(val, str) and val in df.columns:
                series2 = df[val]
            else:
                try:
                    series2 = float(val)
                except (ValueError, TypeError):
                    continue

            if op == ">":
                final_mask &= series1 > series2
            elif op == "<":
                final_mask &= series1 < series2
            elif op == ">=":
                final_mask &= series1 >= series2
            elif op == "<=":
                final_mask &= series1 <= series2
            elif op == "==":
                final_mask &= series1 == series2

        return final_mask

    def run(self):
        log.info(
            f"Starting CROSS-ASSET backtest on {len(self.symbols)} assets: {self.symbols}"
        )

        for symbol in self.symbols:
            df = self.fetch_data(symbol)
            if df is None:
                continue

            log.info(f"Evaluating {len(df)} candles for {symbol}...")

            # Pre-calculate signal masks to optimize row-by-row lookup
            if self.rules.get("buy") or self.rules.get("sell"):
                buy_mask = self._evaluate_rules(df, self.rules.get("buy", []))
                sell_mask = self._evaluate_rules(df, self.rules.get("sell", []))
            else:
                buy_mask = (df["ema_9"] > df["ema_21"]) & (df["rsi_14"] < 70)
                sell_mask = (df["ema_9"] < df["ema_21"]) & (df["rsi_14"] > 30)

            for index, row in df.iterrows():
                current_price = row["Close"]

                # 1. Manage open positions (Check SL/TP)
                if self.open_position:
                    pos = self.open_position
                    is_buy = pos["type"] == "BUY"

                    tp_hit = (is_buy and current_price >= pos["tp"]) or (
                        not is_buy and current_price <= pos["tp"]
                    )
                    sl_hit = (is_buy and current_price <= pos["sl"]) or (
                        not is_buy and current_price >= pos["sl"]
                    )

                    if tp_hit or sl_hit:
                        # Close position
                        exit_price = pos["tp"] if tp_hit else pos["sl"]
                        pnl = (
                            (exit_price - pos["entry"]) * pos["amount"]
                            if is_buy
                            else (pos["entry"] - exit_price) * pos["amount"]
                        )
                        self.balance += pnl
                        self.trades.append(
                            {
                                "symbol": symbol,
                                "type": pos["type"],
                                "pnl": pnl,
                                "win": pnl > 0,
                            }
                        )
                        self.open_position = None

                # 2. Evaluate Dynamic Strategy Rules
                if not self.open_position:
                    signal = "HOLD"

                    # Check custom rules if defined, else fallback to default EMA cross
                    if self.rules.get("buy") or self.rules.get("sell"):
                        pass  # We handle pre-calculation outside the loop

                    if buy_mask.loc[index]:
                        signal = "BUY"
                    elif sell_mask.loc[index]:
                        signal = "SELL"

                    if signal != "HOLD":
                        # Simulated execution
                        risk_pct = 0.02
                        sl_pct = 0.02
                        tp_pct = 0.04

                        tp = (
                            current_price * (1 + tp_pct)
                            if signal == "BUY"
                            else current_price * (1 - tp_pct)
                        )
                        sl = (
                            current_price * (1 - sl_pct)
                            if signal == "BUY"
                            else current_price * (1 + sl_pct)
                        )

                        amount = (self.balance * risk_pct) / current_price

                        self.open_position = {
                            "type": signal,
                            "entry": current_price,
                            "amount": amount,
                            "tp": tp,
                            "sl": sl,
                        }

                self.equity_curve.append(self.balance)

            # Close any open position at the end of the asset's data
            self.open_position = None

        return self.report()

    def report(self) -> dict:
        log.info("=== BACKTEST RESULTS ===")
        log.info(f"Initial Balance: ${self.initial_balance:.2f}")
        log.info(f"Final Balance:   ${self.balance:.2f}")

        if not self.trades:
            log.info("No trades executed.")
            return

        wins = sum(1 for t in self.trades if t["win"])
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

        metrics = {
            "initial_balance": self.initial_balance,
            "final_balance": self.balance,
            "total_trades": total,
            "win_rate": win_rate,
            "max_drawdown": max_dd,
            "sharpe_ratio": 0.0,
            "expectancy": 0.0,
            "risk_reward_score": 0.0,
        }

        if total > 0:
            avg_win = (
                np.mean([t["pnl"] for t in self.trades if t["win"]]) if wins > 0 else 0
            )
            avg_loss = (
                abs(np.mean([t["pnl"] for t in self.trades if not t["win"]]))
                if (total - wins) > 0
                else 0
            )
            expectancy = ((win_rate / 100) * avg_win) - (
                (1 - (win_rate / 100)) * avg_loss
            )

            # Custom Risk vs Reward Score
            # (Expectancy * Total Trades) / (Max Drawdown + 1)
            score = (expectancy * total) / (abs(max_dd) + 1)

            metrics["expectancy"] = expectancy
            metrics["risk_reward_score"] = float(score)

            log.info(f"Expectancy: ${expectancy:.2f}")
            log.info(f"Risk vs Reward Score: {score:.2f}")

        # Sharpe (simplified, assuming risk free rate = 0)
        returns = pd.Series(self.equity_curve).pct_change().dropna()
        if returns.std() > 0:
            sharpe = (returns.mean() / returns.std()) * np.sqrt(
                252 * 24
            )  # 24h crypto market
            log.info(f"Sharpe Ratio: {sharpe:.2f}")
            metrics["sharpe_ratio"] = float(sharpe)

        return metrics


if __name__ == "__main__":
    engine = BacktestEngine()
    print(engine.run())
