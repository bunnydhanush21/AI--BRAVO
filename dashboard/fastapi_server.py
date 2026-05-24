import os
import logging
import asyncio
from typing import Optional
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from collections import deque

log = logging.getLogger("BravoDashboard")

# ── Activity log ──────────────────────────────────────────────────────────────
activity_log: deque = deque(maxlen=100)

def create_app(engine, exchange, risk_mgr=None):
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

        ai_intelligence = {}
        if engine:
            try:
                if hasattr(engine, 'self_improver') and engine.self_improver:
                    ai_intelligence["params"] = engine.self_improver.get_params()
                if hasattr(engine, '_current_regimes'):
                    ai_intelligence["regimes"] = {
                        k: {"regime": v.get("regime"), "confidence": v.get("confidence")}
                        for k, v in engine._current_regimes.items()
                    }
                if hasattr(engine, 'analyzer') and engine.analyzer:
                    ai_intelligence["metrics"] = engine.analyzer.compute_session_metrics()
                if hasattr(engine, 'latest_decisions'):
                    ai_intelligence["latest_decisions"] = engine.latest_decisions
                if hasattr(engine, 'equity_monitor') and engine.equity_monitor:
                    eq = engine.equity_monitor.evaluate({"session_pnl_pct": 0})
                    ai_intelligence["equity_status"] = "HALTED" if eq.get("halt_trading") else ("RECOVERING" if eq.get("size_multiplier") < 1.0 else "OK")
                if hasattr(engine, 'model_monitor') and engine.model_monitor:
                    ai_intelligence["model_drift"] = "DETECTED" if getattr(engine.atlas, "_ai_params", {}).get("confidence_threshold", 0) >= 75 else "OK"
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
        }

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket):
        await websocket.accept()
        active_connections.append(websocket)
        try:
            while True:
                # We can receive commands from websocket if needed, but for now just block
                # The streaming is done via engine pushing to connections
                data = await websocket.receive_text()
        except WebSocketDisconnect:
            active_connections.remove(websocket)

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

        return JSONResponse(status_code=400, content={"status": "error", "message": "Invalid action"})

    return app
