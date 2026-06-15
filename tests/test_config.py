"""Tests for the Pydantic configuration loader."""

import os
import pytest


class TestBravoConfig:
    """Test the Pydantic-based configuration system."""

    def test_default_values(self):
        """Config should provide sensible defaults."""
        from config_loader import BravoConfig
        config = BravoConfig()
        assert config.mode in ("perps", "ctrader")
        assert config.network == "mainnet"
        assert config.interval in ("1h", "5m", "15m", "30m", "1m", "4h", "1d")  # .env may override
        assert config.dashboard_port in (8000, 5000)

    def test_asset_list_parsing(self):
        """asset_list should parse space-separated assets."""
        from config_loader import BravoConfig
        config = BravoConfig()
        # Override for testing
        config.assets = "EURUSD GBPUSD XAUUSD"
        assert config.asset_list == ["EURUSD", "GBPUSD", "XAUUSD"]

    def test_single_asset(self):
        from config_loader import BravoConfig
        config = BravoConfig()
        config.assets = "BTC"
        assert config.asset_list == ["BTC"]

    def test_legacy_dict_compat(self):
        """to_legacy_dict() should return a flat dict for backward compat."""
        from config_loader import BravoConfig
        config = BravoConfig()
        legacy = config.to_legacy_dict()
        assert isinstance(legacy, dict)
        assert "mode" in legacy
        assert "ctrader_client_id" in legacy
        assert "llm_provider" in legacy

    def test_config_singleton(self):
        """The CONFIG global should be importable."""
        from config_loader import CONFIG
        assert isinstance(CONFIG, dict)
        assert "mode" in CONFIG
