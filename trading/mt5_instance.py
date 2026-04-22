# trading/mt5_instance.py
# Global singleton for sharing the MT5 client between the engine and dashboard.

exchange = None
engine = None  # EventEngine reference for Start/Stop control from dashboard
