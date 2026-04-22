"""
AI Bravo — Strategy Models
Multi-model framework: ML classifiers, LLM strategies, and the ATLAS agent.
"""

import os
import joblib
from typing import Dict, Any, List
import pandas as pd
import logging

logging.basicConfig(level=logging.INFO)


class StrategyModel:
    """Base class for all strategy models."""
    def predict(self, features: Dict[str, Any]) -> str:
        """Returns 'BUY', 'SELL', or 'HOLD'"""
        raise NotImplementedError


class RandomForestStrategy(StrategyModel):
    """Scikit-learn Random Forest classifier for price direction prediction."""
    
    def __init__(self, model_path: str = None):
        self.model = None
        self.model_path = model_path
        if model_path and os.path.exists(model_path):
            self.load(model_path)
            
    def train(self, X_train: pd.DataFrame, y_train: pd.Series):
        from sklearn.ensemble import RandomForestClassifier
        self.model = RandomForestClassifier(n_estimators=100, random_state=42)
        self.model.fit(X_train, y_train)
        logging.info("RandomForestStrategy trained successfully.")

    def predict(self, features: Dict[str, Any]) -> str:
        if not self.model:
            return "HOLD"
        # Filter to only the feature columns the model was trained on
        feature_cols = [
            'ema_9', 'ema_21', 'ema_50', 'rsi_14',
            'macd_line', 'macd_signal', 'macd_hist',
            'atr_14', 'return_1', 'return_5', 'volatility_14'
        ]
        filtered = {k: v for k, v in features.items() if k in feature_cols}
        if len(filtered) < len(feature_cols):
            return "HOLD"
        df = pd.DataFrame([filtered])
        try:
            pred = self.model.predict(df)[0]
            return "BUY" if pred == 1 else "SELL"
        except Exception as e:
            logging.error(f"RF prediction error: {e}")
            return "HOLD"
            
    def save(self, path: str):
        if self.model:
            joblib.dump(self.model, path)
            logging.info(f"Model saved to {path}")
            
    def load(self, path: str):
        self.model = joblib.load(path)
        logging.info(f"Model loaded from {path}")


class LLMStrategy(StrategyModel):
    """
    Simple LLM-based strategy using RSI thresholds as a fallback.
    For production, this is replaced by ATLASStrategy.
    """
    def __init__(self, provider="mock"):
        self.provider = provider
        
    def predict(self, features: Dict[str, Any]) -> str:
        rsi = features.get('rsi_14', 50)
        macd_hist = features.get('macd_hist', 0)
        
        # Multi-indicator confirmation
        signals = 0
        if rsi < 30: signals += 1
        if rsi > 70: signals -= 1
        if macd_hist > 0: signals += 1
        if macd_hist < 0: signals -= 1
        
        ema_9 = features.get('ema_9', 0)
        ema_21 = features.get('ema_21', 0)
        if ema_9 and ema_21:
            if ema_9 > ema_21: signals += 1
            else: signals -= 1
        
        if signals >= 2: return "BUY"
        if signals <= -2: return "SELL"
        return "HOLD"


class EnsembleStrategy(StrategyModel):
    """
    Combines multiple models using a voting mechanism.
    
    Modes:
    - "unanimous": All models must agree (default, most conservative)
    - "majority":  Majority vote wins
    - "weighted":  Models have weights, highest weighted sum wins
    """
    
    def __init__(self, models: List[StrategyModel], mode: str = "unanimous", 
                 weights: List[float] = None):
        self.models = models
        self.mode = mode
        self.weights = weights or [1.0] * len(models)
        
    def predict(self, features: Dict[str, Any]) -> str:
        predictions = []
        for i, m in enumerate(self.models):
            try:
                pred = m.predict(features)
                predictions.append(pred)
                logging.info(f"  [{m.__class__.__name__}] → {pred}")
            except Exception as e:
                logging.error(f"  [{m.__class__.__name__}] error: {e}")
                predictions.append("HOLD")
        
        if self.mode == "unanimous":
            if all(p == "BUY" for p in predictions): return "BUY"
            if all(p == "SELL" for p in predictions): return "SELL"
            return "HOLD"
            
        elif self.mode == "majority":
            buy_count = predictions.count("BUY")
            sell_count = predictions.count("SELL")
            hold_count = predictions.count("HOLD")
            if buy_count > sell_count and buy_count > hold_count: return "BUY"
            if sell_count > buy_count and sell_count > hold_count: return "SELL"
            return "HOLD"
            
        elif self.mode == "weighted":
            score = 0
            for i, pred in enumerate(predictions):
                w = self.weights[i]
                if pred == "BUY": score += w
                elif pred == "SELL": score -= w
            if score > 0.5: return "BUY"
            if score < -0.5: return "SELL"
            return "HOLD"
        
        return "HOLD"
