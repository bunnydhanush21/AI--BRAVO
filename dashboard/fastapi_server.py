import os
import logging
import asyncio
from typing import Optional
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, Query
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from collections import deque

log = logging.getLogger("BravoDashboard")

# ── Activity log ──────────────────────────────────────────────────────────────
activity_log: deque = deque(maxlen=100)

def create_app(engine, exchange, risk_mgr=None, global_aggregator=None):
    app = FastAPI(title="AI Bravo Dashboard")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    static_dir = os.path.join(os.path.dirname(__file__), "static")
    if os.path.exists(static_dir):
        app.mount("/static", StaticFiles(directory=static_dir), name="static")

    # Broadcast mechanism
    active_connections = []

    def _build_state() -> dict:
        bridge_connected = False
        if exchange and hasattr(exchange, "use_bridge") and getattr(exchange, "use_bridge"):
            acc = exchange.bridge_data.get("account", {})
            bridge_connected = bool(acc.get("balance") or acc.get("equity"))

        account = {}
        if exchange:
            try:
                account = exchange.get_account_verification()
            except Exception as exc:
                log.debug("account_verification error: %s", exc)

        user_state = {"balance": 0, "total_value": 0, "positions": []}
        if exchange:
            try:
                user_state = exchange.get_user_state_sync()
            except Exception as exc:
                log.debug("user_state read error: %s", exc)

        risk = {}
        if risk_mgr:
            try:
                risk = risk_mgr.get_risk_dashboard()
            except Exception as exc:
                log.debug("risk_dashboard error: %s", exc)

        latency = {}
        if engine and hasattr(engine, "latency"):
            try:
                latency = engine.latency.report()
            except Exception:
                pass

        cycle = getattr(engine, "cycle_count", 0) if engine else 0
        agent_running = bool(engine.running) if engine else False

        market_prices = {}
        if engine and hasattr(engine, "_current_prices"):
            market_prices = engine._current_prices

        ai_intelligence = {}
        if global_aggregator:
            try:
                ai_intelligence["omni"] = global_aggregator.get_structured_snapshot()
            except Exception as e:
                log.debug("omni_intelligence error: %s", e)
                
        if engine and hasattr(engine, 'latest_decisions'):
            ai_intelligence["latest_decisions"] = engine.latest_decisions

        market_prices = {}
        if engine and hasattr(engine, '_current_prices'):
            try:
                market_prices = dict(engine._current_prices)
            except Exception:
                pass

        return {
            "bridge_connected": bridge_connected,
            "account":          account,
            "user_state":       user_state,
            "risk":             risk,
            "latency":          latency,
            "cycle":            cycle,
            "agent_running":    agent_running,
            "activity":         list(activity_log),
            "ai_intelligence":  ai_intelligence,
            "market_prices":    market_prices,
            "telegram_signals": telegram_signals,
        }

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket):
        await websocket.accept()
        active_connections.append(websocket)
        
        async def auto_push():
            try:
                while True:
                    await asyncio.sleep(2)
                    if websocket in active_connections:
                        try:
                            await websocket.send_json({"type": "state_update", "data": _build_state()})
                        except Exception:
                            pass
                    else:
                        break
            except asyncio.CancelledError:
                pass

        task = asyncio.create_task(auto_push())
        
        try:
            while True:
                data = await websocket.receive_text()
        except WebSocketDisconnect:
            if websocket in active_connections:
                active_connections.remove(websocket)
            task.cancel()

    async def broadcast_state():
        if not active_connections:
            return
        state = _build_state()
        for connection in active_connections:
            try:
                await connection.send_json({"type": "state_update", "data": state})
            except Exception:
                pass

    # Give engine a way to broadcast state
    if engine:
        engine.dashboard_broadcast = broadcast_state

    @app.get("/api/state")
    async def api_state():
        return _build_state()

    @app.get("/api/health")
    async def api_health():
        return {"status": "ok", "agent_running": engine.running if engine else False}

    @app.get("/api/candles/{symbol}")
    async def api_candles(symbol: str, interval: str = Query("M5")):
        """Fetch candle data from the exchange. Maps frontend timeframes to backend format."""
        if not exchange:
            return JSONResponse(status_code=503, content={"status": "error", "message": "Exchange not connected"})

        tf_map = {
            "M1":  "1m",
            "M5":  "5m",
            "M15": "15m",
            "H1":  "1h",
            "H4":  "4h",
            "D1":  "1d",
        }
        backend_tf = tf_map.get(interval.upper(), "5m")

        try:
            raw = await exchange.get_candles(symbol, backend_tf)
            candles = [
                {
                    "time":   c.get("time") or c.get("timestamp"),
                    "open":   c.get("open"),
                    "high":   c.get("high"),
                    "low":    c.get("low"),
                    "close":  c.get("close"),
                    "volume": c.get("volume", 0),
                }
                for c in (raw if isinstance(raw, list) else [])
            ]
            return candles
        except Exception as exc:
            log.error("candles fetch error: %s", exc)
            return JSONResponse(status_code=500, content={"status": "error", "message": str(exc)})

    @app.post("/api/execute")
    async def api_execute(request: Request):
        if not exchange:
            return JSONResponse(status_code=503, content={"status": "error", "message": "Exchange not connected"})
        data = await request.json()
        action = data.get("action", "").upper()
        lot = float(data.get("lot", 0.01))
        symbol = data.get("symbol", "EURUSD")

        if action not in ["BUY", "SELL"]:
            return JSONResponse(status_code=400, content={"status": "error", "message": "Invalid action"})

        for attempt in range(1, 4):
            try:
                if action == "BUY":
                    result = await exchange.place_buy_order(symbol, lot)
                else:
                    result = await exchange.place_sell_order(symbol, lot)
                    
                activity_log.appendleft(f"🟢 Manual: {action} {lot} {symbol} triggered (Attempt {attempt})")
                return {"status": "ok", "result": result}
            except Exception as exc:
                log.warning("execute_order error (attempt %d): %s", attempt, exc)
                if attempt == 3:
                    return JSONResponse(status_code=500, content={"status": "error", "message": str(exc)})
                await asyncio.sleep(0.5 * attempt)

    @app.post("/api/control")
    async def api_control(request: Request):
        data = await request.json()
        action = data.get("action", "").upper()

        if action == "START":
            if engine:
                engine.resume()
            if risk_mgr:
                risk_mgr.trading_halted = False
                risk_mgr.halt_reason = None
            activity_log.appendleft("▶ Agent started via Dashboard")
            return {"status": "ok"}

        if action == "STOP":
            if engine:
                engine.stop()
            if risk_mgr:
                risk_mgr.trading_halted = True
                risk_mgr.halt_reason = "Manual Stop — Dashboard"
            activity_log.appendleft("⏹ Agent stopped via Dashboard")
            return {"status": "ok"}

        if action == "CLOSE_ALL":
            if not exchange:
                return JSONResponse(status_code=400, content={"status": "error", "message": "No exchange"})
            try:
                await exchange.close_all_positions()
                activity_log.appendleft("🔴 Manual: Closed all positions")
                return {"status": "ok"}
            except Exception as exc:
                return JSONResponse(status_code=500, content={"status": "error", "message": str(exc)})

        if action == "RESUME_SAFE_MODE":
            if risk_mgr:
                risk_mgr.trading_halted = False
                risk_mgr.halt_reason = None
            if engine and hasattr(engine, "safe_mode") and engine.safe_mode:
                engine.safe_mode.deactivate("Manual Resume via Dashboard")
            if engine:
                engine.resume()
            activity_log.appendleft("▶ Safe Mode Resumed via Dashboard")
            return {"status": "ok"}

        if action == "CLOSE_POSITION":
            ticket = data.get("ticket")
            portion = float(data.get("portion", 1.0))
            if not exchange or not ticket:
                return JSONResponse(status_code=400, content={"status": "error", "message": "No exchange or ticket"})
            
            try:
                if portion < 1.0:
                    pos_info = await exchange.get_user_state()
                    pos = next((p for p in pos_info.get("positions", []) if p["ticket"] == ticket), None)
                    if pos:
                        lots = round(float(pos.get("volume", pos.get("lots", 0))) * portion, 2)
                        if lots > 0:
                            await exchange.close_partial(ticket, lots)
                else:
                    await exchange.close_all_positions() # fallback
                
                activity_log.appendleft(f"🔴 Manual: Closed position #{ticket}")
                return {"status": "ok"}
            except Exception as exc:
                return JSONResponse(status_code=500, content={"status": "error", "message": str(exc)})

        if action == "CLOSE_ALL":
            if not exchange:
                return JSONResponse(status_code=503, content={"status": "error", "message": "Exchange not connected"})
            try:
                await exchange.close_all_positions()
                activity_log.appendleft("🔴 Manual: Closed ALL positions via Dashboard")
                return {"status": "ok"}
            except Exception as exc:
                return JSONResponse(status_code=500, content={"status": "error", "message": str(exc)})

        if action == "RESUME_SAFE_MODE":
            if engine and hasattr(engine, 'safe_mode'):
                try:
                    engine.safe_mode.deactivate()
                except Exception as exc:
                    log.warning("safe_mode deactivate error: %s", exc)
            if engine:
                engine.resume()
            activity_log.appendleft("🟢 Safe-mode deactivated & engine resumed via Dashboard")
            return {"status": "ok"}

        return JSONResponse(status_code=400, content={"status": "error", "message": "Invalid action"})

    return app
