"""
ai/response_cache.py — LRU Cache for LLM Responses

Caches LLM predictions based on a hash of the asset, price bucket, and
indicator state. Prevents redundant LLM calls when the market is flat/ranging.
"""

import time
import hashlib
import json
import logging
from collections import OrderedDict
from typing import Optional, Dict, Any, List

log = logging.getLogger("ResponseCache")


class ResponseCache:
    """
    LRU (Least Recently Used) Cache for LLM prediction responses.

    This cache prevents redundant, expensive calls to the LLM by hashing the current
    market state (asset, price bucket, and technical indicators).

    Attributes
    ----------
    ttl_seconds : int
        Time-to-live for cache entries in seconds.
    max_size : int
        Maximum number of entries before the oldest is evicted.
    """

    def __init__(self, ttl_seconds: int = 300, max_size: int = 100) -> None:
        self.ttl_seconds: int = ttl_seconds
        self.max_size: int = max_size
        self._cache: OrderedDict[str, tuple[float, str]] = OrderedDict()

    def _clean(self) -> None:
        """Removes expired entries from the cache."""
        now: float = time.time()
        keys_to_delete: List[str] = [
            key for key, (expire_at, _) in self._cache.items() if now > expire_at
        ]

        for key in keys_to_delete:
            del self._cache[key]

    def make_key(self, asset: str, price: float, indicators: Dict[str, Any]) -> str:
        """
        Generates a deterministic hash key for the current market state.

        Parameters
        ----------
        asset : str
            The asset symbol (e.g., 'EURUSD').
        price : float
            The current asset price.
        indicators : Dict[str, Any]
            The state of technical indicators.

        Returns
        -------
        str
            MD5 hash representing the state.
        """
        # Bucket price to 4 decimal places to ignore micro-fluctuations
        price_bucket: float = round(price, 4)

        try:
            # Hash the indicator state deterministically
            ind_str: str = json.dumps(indicators, sort_keys=True)
            return hashlib.md5(f"{asset}_{price_bucket}_{ind_str}".encode()).hexdigest()
        except TypeError as e:
            log.warning(f"Failed to serialize indicators for hashing: {e}")
            # Fallback hash if JSON serialization fails
            return hashlib.md5(
                f"{asset}_{price_bucket}_{time.time()}".encode()
            ).hexdigest()

    def get(self, key: str) -> Optional[str]:
        """
        Retrieves a cached response if valid, and updates its LRU position.

        Parameters
        ----------
        key : str
            The hash key for the state.

        Returns
        -------
        Optional[str]
            The cached LLM response, or None if not found/expired.
        """
        self._clean()
        if key in self._cache:
            # Move to end (most recently used)
            expire_at, value = self._cache.pop(key)
            self._cache[key] = (expire_at, value)
            log.debug(f"Cache HIT for key {key}")
            return value
        return None

    def set(self, key: str, response: str) -> None:
        """
        Stores a new LLM response in the cache.

        Parameters
        ----------
        key : str
            The hash key for the state.
        response : str
            The text response from the LLM.
        """
        self._clean()
        if len(self._cache) >= self.max_size:
            # Remove oldest (FIFO/LRU)
            self._cache.popitem(last=False)

        expire_at: float = time.time() + self.ttl_seconds
        self._cache[key] = (expire_at, response)
