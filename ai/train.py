import os
import pandas as pd
import logging
from ai.features import generate_features
from ai.models import RandomForestStrategy

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def train_model(data_path: str, model_save_path: str):
    if not os.path.exists(data_path):
        logging.error(f"Data file not found: {data_path}")
        return
        
    logging.info(f"Loading data from {data_path}")
    df = pd.read_csv(data_path)
    
    required_cols = ['open', 'high', 'low', 'close', 'volume']
    if not all(col in df.columns for col in required_cols):
        logging.error("Missing required OHLCV columns.")
        return
        
    df_featured = generate_features(df)
    
    feature_cols = [
        'ema_9', 'ema_21', 'ema_50', 'rsi_14', 
        'macd_line', 'macd_signal', 'macd_hist', 
        'atr_14', 'return_1', 'return_5', 'volatility_14'
    ]
    
    X = df_featured[feature_cols]
    y = df_featured['target']
    
    split_idx = int(len(X) * 0.8)
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]
    
    strategy = RandomForestStrategy()
    strategy.train(X_train, y_train)
    
    if strategy.model:
        train_acc = strategy.model.score(X_train, y_train)
        test_acc = strategy.model.score(X_test, y_test)
        logging.info(f"Train Accuracy: {train_acc:.4f}")
        logging.info(f"Test Accuracy:  {test_acc:.4f}")
        strategy.save(model_save_path)

if __name__ == "__main__":
    train_model("data/BTC_1h_historical.csv", "ai/rf_model.pkl")
