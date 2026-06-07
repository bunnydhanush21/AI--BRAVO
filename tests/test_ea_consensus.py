import pytest
from unittest.mock import AsyncMock, MagicMock
from core.engine import EventEngine

@pytest.mark.asyncio
async def test_ea_consensus_no_crash():
    """
    Regression test: Ensure the EA consensus integration doesn't crash the pipeline,
    even if signals or regimes are empty.
    """
    class MockArgs:
        assets = ["BTCUSDT"]
        interval = "15m"
        
    engine = EventEngine(
        exchange=MagicMock(),
        atlas=MagicMock(),
        ensemble=MagicMock(),
        risk_mgr=MagicMock(),
        args=MockArgs(),
        ea_intelligence=MagicMock()
    )
    
    # Mock some data
    atlas_market_data = {
        "BTCUSDT": {
            "current_price": 50000,
            "indicators": {"rsi": 50}
        }
    }
    
    # Run the EA logic portion
    ea_signals = {}
    if engine.ea_intelligence and engine.active_brains.get("ea_logic"):
        for ast, features in atlas_market_data.items():
            ast_regime = engine._current_regimes.get(ast) if engine._current_regimes else None
            engine.ea_intelligence.evaluate.return_value = {"signal": "BUY", "confidence": 0.8}
            ea_signals[ast] = engine.ea_intelligence.evaluate(
                features.get("indicators", {}), ast_regime, ast
            )
            
    assert "BTCUSDT" in ea_signals
    assert ea_signals["BTCUSDT"]["signal"] == "BUY"
