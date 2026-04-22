# trading/risk_instance.py
"""Singleton holder for the PropFirmRiskManager instance.
Used by the dashboard server to query risk status and invoke actions.
"""

risk_mgr = None
