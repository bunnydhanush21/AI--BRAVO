import os
import time
import hmac
import hashlib
import asyncio
import logging
import json
import aiohttp
from typing import Optional, Dict, Any, List

logger = logging.getLogger("BravoDeltaNative")

class TokenBucketRateLimiter:
    """Manages Delta Exchange API quotas (10000 limit per 5 minutes)."""
    def __init__(self, capacity=10000, refill_rate=10000/(5*60)):
        self.capacity = capacity
        self.tokens = capacity
        self.refill_rate = refill_rate
        self.last_refill = time.monotonic()
        self.lock = asyncio.Lock()

    async def consume(self, weight: int):
        async with self.lock:
            now = time.monotonic()
            elapsed = now - self.last_refill
            self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_rate)
            self.last_refill = now
            
            if self.tokens < weight:
                wait_time = (weight - self.tokens) / self.refill_rate
                logger.warning(f"Delta API Rate Limit hit. Waiting {wait_time:.2f}s")
                await asyncio.sleep(wait_time)
                self.tokens = 0
            else:
                self.tokens -= weight

class BravoDeltaClient:
    """
    Delta Exchange ultra-low-latency asynchronous execution client.
    """
    def __init__(self, use_testnet: bool = False):
        self.api_key = os.getenv("DELTA_API_KEY", "")
        self.api_secret = os.getenv("DELTA_API_SECRET", "")
        
        if use_testnet:
            self.base_url = "https://cdn-ind.testnet.deltaex.org"
            self.ws_url = "wss://cdn-ind.testnet.deltaex.org/ws"
        else:
            self.base_url = "https://api.india.delta.exchange"
            self.ws_url = "wss://api.india.delta.exchange/ws"
            
        self.rate_limiter = TokenBucketRateLimiter()
        self.session: Optional[aiohttp.ClientSession] = None
        self.connected = False

    def _generate_signature(self, method: str, timestamp: str, path: str, query_string: str, payload: str) -> str:
        signature_data = method + timestamp + path + query_string + payload
        message = bytes(signature_data, 'utf-8')
        secret = bytes(self.api_secret, 'utf-8')
        signature = hmac.new(secret, message, hashlib.sha256).hexdigest()
        return signature

    async def _request(self, method: str, path: str, query_params: Dict = None, payload: Dict = None, weight: int = 1) -> Dict:
        if not self.session:
            self.session = aiohttp.ClientSession()

        await self.rate_limiter.consume(weight)

        timestamp = str(int(time.time()))
        query_string = ""
        if query_params:
            query_string = "?" + "&".join([f"{k}={v}" for k, v in query_params.items()])
        
        payload_str = json.dumps(payload, separators=(',', ':')) if payload else ""
        
        signature = self._generate_signature(method, timestamp, path, query_string, payload_str)
        
        headers = {
            "api-key": self.api_key,
            "timestamp": timestamp,
            "signature": signature,
            "User-Agent": "python-aiohttp/AIBravo",
            "Content-Type": "application/json"
        }

        url = f"{self.base_url}{path}{query_string}"
        
        try:
            async with self.session.request(method, url, headers=headers, data=payload_str if payload else None) as resp:
                data = await resp.json()
                if resp.status == 429:
                    logger.error("Delta Rate Limit Exceeded (HTTP 429).")
                    await asyncio.sleep(1) # Penalize
                    return {"success": False, "error": "429 Too Many Requests"}
                return data
        except Exception as e:
            logger.error(f"Delta API Request failed: {e}")
            return {"success": False, "error": str(e)}

    async def connect(self) -> dict:
        """Initialize the client session and verify connectivity."""
        logger.info("Initializing Delta Exchange Connection...")
        if not self.api_key or not self.api_secret:
            logger.warning("Delta credentials missing. Operating in dummy mode.")
            return {"status": "error", "message": "Delta Credentials missing"}
        
        # Test connection by getting balances
        res = await self._request("GET", "/v2/wallet/balances", weight=3)
        if res.get("success"):
            self.connected = True
            return {"status": "connected", "message": "Delta REST API Initialized"}
        return {"status": "error", "message": str(res.get("error", "Failed to connect to Delta"))}

    async def get_user_state(self) -> dict:
        """Fetch balances and active positions."""
        if not self.connected:
            return {"balance": 0.0, "total_value": 0.0, "positions": []}
            
        try:
            # Parallel fetch to reduce latency
            balances_task = asyncio.create_task(self._request("GET", "/v2/wallet/balances", weight=3))
            positions_task = asyncio.create_task(self._request("GET", "/v2/positions", {"state": "open"}, weight=3))
            
            bal_res, pos_res = await asyncio.gather(balances_task, positions_task)
            
            balance = 0.0
            total_value = 0.0
            positions = []
            
            if bal_res.get("success"):
                # Simplify: assume USDT or USD settling
                for b in bal_res.get("result", []):
                    if b["asset_symbol"] in ["USDT", "USD"]:
                        balance += float(b.get("available_balance", 0))
                        total_value += float(b.get("balance", 0))

            if pos_res.get("success"):
                for p in pos_res.get("result", []):
                    positions.append({
                        "ticket": str(p.get("id", "")),
                        "symbol": p.get("symbol", ""),
                        "szi": float(p.get("size", 0)),
                        "entryPrice": float(p.get("entry_price", 0)),
                        "pnl": float(p.get("unrealized_pnl", 0))
                    })
            
            return {
                "balance": balance,
                "total_value": total_value,
                "positions": positions
            }
        except Exception as e:
            logger.error(f"Error fetching Delta state: {e}")
            return {"balance": 0.0, "total_value": 0.0, "positions": []}

    async def place_market_order(self, product_id: int, side: str, size: float) -> dict:
        """Place a market order on Delta Exchange."""
        payload = {
            "product_id": product_id,
            "order_type": "market_order",
            "side": side.lower(),
            "size": size
        }
        return await self._request("POST", "/v2/orders", payload=payload, weight=5)

    async def close_session(self):
        """Cleanup."""
        if self.session:
            await self.session.close()
            self.session = None
            self.connected = False
