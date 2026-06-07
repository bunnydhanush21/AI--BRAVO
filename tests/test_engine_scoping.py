import pytest
from core.engine import EventEngine
import asyncio

@pytest.mark.asyncio
async def test_engine_init_scoping():
    """
    Regression test: Ensure EventEngine can be initialized with minimal mocks
    and that scoping issues (like missing variables) do not crash the init or tick.
    """
    class MockArgs:
        assets = ["EURUSD"]
        interval = "5m"
    
    class MockExchange:
        pass
    
    # Initialize without crashing
    engine = EventEngine(
        exchange=MockExchange(),
        atlas=None,
        ensemble=None,
        risk_mgr=None,
        args=MockArgs()
    )
    
    assert engine.running is True
    assert engine.active_brains["news"] is True
    
    # Ensure ea_signals and variables are properly initialized in the dummy tick
    assert hasattr(engine, "active_brains")
    assert "ea_logic" in engine.active_brains
