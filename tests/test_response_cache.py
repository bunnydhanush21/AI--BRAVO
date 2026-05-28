import time
import pytest
from ai.response_cache import ResponseCache

def test_cache_hashing_determinism():
    cache = ResponseCache()
    indicators = {"rsi": 45.5, "macd": -0.001}
    
    key1 = cache.make_key("EURUSD", 1.0850, indicators)
    key2 = cache.make_key("EURUSD", 1.08501, indicators) # Same bucket due to round(price, 4)
    key3 = cache.make_key("EURUSD", 1.0851, indicators)  # Different bucket
    
    assert key1 == key2, "Keys should match when prices round to the same bucket"
    assert key1 != key3, "Keys should differ when price buckets differ"

def test_lru_eviction():
    cache = ResponseCache(ttl_seconds=300, max_size=2)
    
    cache.set("k1", "response1")
    cache.set("k2", "response2")
    
    # Access k1 so it becomes most recently used
    _ = cache.get("k1")
    
    # Add k3, should evict k2 (oldest/least recently used)
    cache.set("k3", "response3")
    
    assert cache.get("k1") == "response1"
    assert cache.get("k2") is None, "k2 should have been evicted"
    assert cache.get("k3") == "response3"

def test_ttl_expiration(monkeypatch):
    cache = ResponseCache(ttl_seconds=1)
    
    cache.set("k1", "response1")
    assert cache.get("k1") == "response1"
    
    # Fast-forward time
    original_time = time.time
    monkeypatch.setattr(time, "time", lambda: original_time() + 2)
    
    assert cache.get("k1") is None, "Cache should expire after TTL"
