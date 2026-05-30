import pytest
from ai.north_star import NorthStar
from ai.memory import TradingMemory
import tempfile
import os

@pytest.fixture
def memory_db():
    # Use a temporary file for the SQLite database
    fd, path = tempfile.mkstemp()
    os.close(fd)
    memory = TradingMemory(db_path=path)
    
    # Insert some mock data
    memory.log_trade({
        "ticket": 1001, "asset": "EURUSD", "action": "BUY",
        "entry_price": 1.100, "close_price": 1.110, "pnl": 100.0,
        "amount": 1.0,
        "regime": "Trend", "sentiment": "Bullish",
        "confidence": 80.5, "timeframe": "5m"
    })
    yield memory
    
    # Cleanup
    os.remove(path)

def test_north_star_context_generation(memory_db):
    ns = NorthStar(memory_db)
    context = ns.build_context()
    
    assert "ATLAS NORTH STAR" in context
    assert "SESSION HISTORY" in context
    assert "PATTERN INSIGHTS" in context
