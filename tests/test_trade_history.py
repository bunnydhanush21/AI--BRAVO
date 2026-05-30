"""Tests for trade history persistence and analytics."""

import os
import sqlite3
import pytest


class TestTradeHistory:
    """Test the trade history persistence module."""

    @pytest.fixture
    def history(self, tmp_path):
        """Create a TradeHistory with a temp database."""
        from trading.trade_history import TradeHistory
        db_path = str(tmp_path / "test_trades.db")
        return TradeHistory(db_path=db_path)

    def test_record_entry(self, history):
        """Should record a trade entry and return an ID."""
        trade_id = history.record_entry({
            "asset": "EURUSD",
            "action": "BUY",
            "entry_price": 1.0850,
            "amount": 0.1,
            "tp_price": 1.0900,
            "sl_price": 1.0800,
            "confidence": 75.0,
            "ticket": "12345",
        })
        assert trade_id > 0

    def test_open_trade_tracking(self, history):
        """Should track open trades."""
        history.record_entry({
            "asset": "XAUUSD",
            "action": "SELL",
            "entry_price": 2340.0,
            "amount": 0.5,
            "ticket": "99999",
        })
        open_trades = history.get_open_trades()
        assert len(open_trades) == 1
        assert open_trades[0]["asset"] == "XAUUSD"
        assert open_trades[0]["status"] == "OPEN"

    def test_record_exit_with_pnl(self, history):
        """Should calculate PnL on exit."""
        history.record_entry({
            "asset": "EURUSD",
            "action": "BUY",
            "entry_price": 1.0800,
            "amount": 1.0,
            "ticket": "111",
        })
        history.record_exit("111", exit_price=1.0850, exit_reason="TP_HIT")

        closed = history.get_closed_trades()
        assert len(closed) == 1
        assert closed[0]["pnl"] > 0  # Should be profitable
        assert closed[0]["exit_reason"] == "TP_HIT"
        assert closed[0]["status"] == "CLOSED"

    def test_sell_pnl_calculation(self, history):
        """SELL trades should have correct PnL direction."""
        history.record_entry({
            "asset": "GBPUSD",
            "action": "SELL",
            "entry_price": 1.2700,
            "amount": 0.5,
            "ticket": "222",
        })
        history.record_exit("222", exit_price=1.2650, exit_reason="TP_HIT")

        closed = history.get_closed_trades()
        assert closed[0]["pnl"] > 0  # Sell at 1.2700, exit at 1.2650 = profit

    def test_performance_summary_empty(self, history):
        """Empty history should return zeros."""
        stats = history.get_performance_summary()
        assert stats["total_trades"] == 0
        assert stats["win_rate"] == 0

    def test_performance_summary(self, history):
        """Should calculate correct aggregate stats."""
        # Record 2 wins, 1 loss
        for ticket, action, entry, exit_p in [
            ("1", "BUY", 1.0800, 1.0850),   # Win
            ("2", "BUY", 1.0800, 1.0900),   # Win
            ("3", "BUY", 1.0800, 1.0750),   # Loss
        ]:
            history.record_entry({
                "asset": "EURUSD", "action": action,
                "entry_price": entry, "amount": 1.0, "ticket": ticket,
            })
            history.record_exit(ticket, exit_price=exit_p)

        stats = history.get_performance_summary()
        assert stats["total_trades"] == 3
        assert stats["wins"] == 2
        assert stats["losses"] == 1
        assert stats["win_rate"] == pytest.approx(66.7, abs=0.1)
        assert stats["total_pnl"] > 0

    def test_asset_breakdown(self, history):
        """Should break down performance by asset."""
        for ticket, asset, entry, exit_p in [
            ("1", "EURUSD", 1.08, 1.09),
            ("2", "XAUUSD", 2340, 2350),
        ]:
            history.record_entry({
                "asset": asset, "action": "BUY",
                "entry_price": entry, "amount": 0.1, "ticket": ticket,
            })
            history.record_exit(ticket, exit_price=exit_p)

        breakdown = history.get_asset_breakdown()
        assert len(breakdown) == 2
        assets = {row["asset"] for row in breakdown}
        assert "EURUSD" in assets
        assert "XAUUSD" in assets
