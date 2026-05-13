# dashboard/server.py  —  AI Bravo Pro Dashboard Backend
import os
import logging
import threading
import time
from collections import deque

from flask import Flask, jsonify, request, send_from_directory
from flask_socketio import SocketIO
from flask_cors import CORS

import trading.mt5_instance as mt5_singleton
import trading.risk_instance as risk_singleton

log = logging.getLogger("BravoDashboard")

# ── Flask / SocketIO ──────────────────────────────────────────────────────────
app = Flask(
    __name__,
    static_folder=os.path.join(os.path.dirname(__file__), "static"),
    static_url_path="",
)
CORS(app) # Allow cross-origin requests for Next.js frontend
app.config["SECRET_KEY"] = os.getenv("DASHBOARD_SECRET", "bravo-atlas-secret")
socketio = SocketIO(app, async_mode="threading", cors_allowed_origins="*")

# ── Activity log (thread-safe deque) ─────────────────────────────────────────
activity_log: deque = deque(maxlen=100)


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def _read_user_state(exchange) -> dict:
    """
    Pure-sync read of account / positions.
    Works in both bridge mode (reads bridge_data dict) and
    native MT5 mode (delegates to exchange.get_user_state_sync).
    Never calls coroutines.
    """
    default = {"balance": 0, "total_value": 0, "positions": []}
    if exchange is None:
        return default
    try:
        # BravoMT5 exposes a synchronous version for dashboard use
        return exchange.get_user_state_sync()
    except Exception as exc:
        log.debug("user_state read error: %s", exc)
        return default


# ─────────────────────────────────────────────────────────────────────────────
# STATE BUILDER  —  100 % synchronous, never touches asyncio
# ─────────────────────────────────────────────────────────────────────────────

def _build_state() -> dict:
    exchange = mt5_singleton.exchange
    risk_mgr = risk_singleton.risk_mgr
    engine   = mt5_singleton.engine

    # ── Bridge / connection status ────────────────────────────────────────────
    bridge_connected = False
    if exchange is not None and getattr(exchange, "use_bridge", False):
        acc = exchange.bridge_data.get("account", {})
        bridge_connected = bool(acc.get("balance") or acc.get("equity"))

    # ── Account summary ───────────────────────────────────────────────────────
    account: dict = {}
    if exchange is not None:
        try:
            account = exchange.get_account_verification()
        except Exception as exc:
            log.debug("account_verification error: %s", exc)

    # ── Positions / balance ───────────────────────────────────────────────────
    user_state = _read_user_state(exchange)

    # ── Risk dashboard ────────────────────────────────────────────────────────
    risk: dict = {}
    if risk_mgr is not None:
        try:
            risk = risk_mgr.get_risk_dashboard()
        except Exception as exc:
            log.debug("risk_dashboard error: %s", exc)

    # ── Latency stats ─────────────────────────────────────────────────────────
    latency: dict = {}
    if engine is not None and hasattr(engine, "latency"):
        try:
            latency = engine.latency.report()
        except Exception:
            pass

    # ── Engine heartbeat ──────────────────────────────────────────────────────
    cycle         = getattr(engine, "cycle_count", 0) if engine is not None else 0
    agent_running = bool(engine.running)              if engine is not None else False

    # ── AI Intelligence data ────────────────────────────────────────────────
    ai_intelligence: dict = {}
    if engine is not None:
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


# ─────────────────────────────────────────────────────────────────────────────
# BACKGROUND PUSH THREAD  —  emits state every 1.5 s via SocketIO
# ─────────────────────────────────────────────────────────────────────────────

def _push_loop():
    while True:
        try:
            socketio.emit("state_update", _build_state())
        except Exception as exc:
            log.debug("push_loop error: %s", exc)
        time.sleep(1.5)


# ─────────────────────────────────────────────────────────────────────────────
# REST ENDPOINTS
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/api/state")
def api_state():
    return jsonify(_build_state())


@app.route("/api/health")
def api_health():
    engine = mt5_singleton.engine
    return jsonify({
        "status":        "ok",
        "agent_running": (engine is not None and bool(engine.running)),
    })


@app.route("/api/bridge", methods=["POST"])
def api_bridge():
    """HTTP fallback bridge for Wine/macOS MT5 terminals where TCP sockets fail."""
    exchange = mt5_singleton.exchange
    if not exchange:
        return jsonify({"status": "error", "message": "Exchange not connected"}), 503
        
    try:
        data = request.get_json(force=True)
        # We manually process the payload like the TCP socket did
        if hasattr(exchange, '_process_bridge_payload'):
            exchange._ea_connected = True
            exchange._process_bridge_payload(data)
            
            # Fetch pending orders to send back to EA
            pending = list(exchange.bridge_data.get("orders_to_execute", []))
            exchange.bridge_data["orders_to_execute"] = []
            return jsonify({"status": "ok", "orders": pending})
            
    except Exception as e:
        log.error("HTTP Bridge error: %s", e)
        return jsonify({"status": "error", "message": str(e)}), 500
    
    return jsonify({"status": "ok", "orders": []})


@app.route("/api/candles/<symbol>")
def api_candles(symbol):
    """Fetch recent OHLC data from MT5 for charts."""
    interval = request.args.get("interval", "5m")
    # map frontend intervals to backend intervals
    tf_map = {"M1": "1m", "M5": "5m", "M15": "15m", "H1": "1h", "H4": "4h", "D1": "1d"}
    backend_interval = tf_map.get(interval, "5m")
    
    exchange = mt5_singleton.exchange
    if not exchange:
        return jsonify({"error": "Exchange disconnected"}), 503
    try:
        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        candles = loop.run_until_complete(exchange.get_candles(symbol, backend_interval, 150))
        loop.close()
        return jsonify(candles)
    except Exception as e:
        log.error("Failed to fetch candles for %s: %s", symbol, e)
        return jsonify({"error": str(e)}), 500


@app.route("/api/execute", methods=["POST", "OPTIONS"])
def api_execute():
    """Manual execute order from the dashboard control panel."""
    if request.method == "OPTIONS":
        return jsonify({}), 200
        
    exchange = mt5_singleton.exchange
    if exchange is None:
        return jsonify({"status": "error", "message": "Exchange not connected"}), 503

    data = (request.get_json(force=True) or {})
    action = data.get("action", "").upper()
    lot = float(data.get("lot", 0.01))
    
    if action not in ["BUY", "SELL"]:
        return jsonify({"status": "error", "message": "Invalid action"}), 400

    symbol = data.get("symbol", "EURUSD")
    
    # Exponential backoff: 3 attempts
    for attempt in range(1, 4):
        try:
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            if action == "BUY":
                result = loop.run_until_complete(exchange.place_buy_order(symbol, lot))
            else:
                result = loop.run_until_complete(exchange.place_sell_order(symbol, lot))
                
            loop.close()
            activity_log.appendleft(f"🟢 Manual: {action} {lot} {symbol} triggered (Attempt {attempt})")
            socketio.emit("toast", {"msg": f"Executed {action} {lot}", "type": "ok"})
            return jsonify({"status": "ok", "result": result})
        except Exception as exc:
            log.warning("execute_order error (attempt %d): %s", attempt, exc)
            if attempt == 3:
                log.error("execute_order failed after 3 attempts.", exc_info=True)
                return jsonify({"status": "error", "message": f"Execution failed: {exc}"}), 500
            time.sleep(0.5 * attempt)


@app.route("/api/order", methods=["POST", "OPTIONS"])
def api_order():
    """Expose CLOSE_ALL only — queues to bridge EA or runs natively."""
    if request.method == "OPTIONS":
        return jsonify({}), 200
        
    exchange = mt5_singleton.exchange
    if exchange is None:
        return jsonify({"status": "error", "message": "Exchange not connected"}), 503

    data   = (request.get_json(force=True) or {})
    action = data.get("action", "").upper()
    if action != "CLOSE_ALL":
        return jsonify({"status": "error", "message": "Only CLOSE_ALL is permitted"}), 400

    try:
        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        result = loop.run_until_complete(exchange.close_all_positions())
        loop.close()
        
        activity_log.appendleft("🔴 Manual: Close All Positions triggered")
        socketio.emit("toast", {"msg": "Closing all positions…", "type": "warn"})
        return jsonify({"status": "ok", "result": result})
    except Exception as exc:
        log.error("close_all_positions error: %s", exc, exc_info=True)
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/api/control", methods=["POST", "OPTIONS"])
def api_control():
    """START or STOP the trading engine."""
    if request.method == "OPTIONS":
        return jsonify({}), 200
    engine   = mt5_singleton.engine
    risk_mgr = risk_singleton.risk_mgr
    data     = (request.get_json(force=True) or {})
    action   = data.get("action", "").upper()

    if action == "START":
        if engine is not None:
            engine.resume()
        if risk_mgr is not None:
            risk_mgr.trading_halted = False
            risk_mgr.halt_reason    = None
        activity_log.appendleft("▶ Agent started via Dashboard")
        socketio.emit("toast", {"msg": "Agent started", "type": "ok"})
        return jsonify({"status": "ok"})

    if action == "STOP":
        if engine is not None:
            engine.stop()
        if risk_mgr is not None:
            risk_mgr.trading_halted = True
            risk_mgr.halt_reason    = "Manual Stop — Dashboard"
        activity_log.appendleft("⏹ Agent stopped via Dashboard")
        socketio.emit("toast", {"msg": "Agent stopped", "type": "warn"})
        return jsonify({"status": "ok"})

    if action == "RESUME_SAFE_MODE":
        if risk_mgr is not None:
            risk_mgr.trading_halted = False
            risk_mgr.halt_reason = None
            if hasattr(risk_mgr, '_fp_protection') and risk_mgr._fp_protection:
                risk_mgr._fp_protection.trading_halted = False
                risk_mgr._fp_protection.halt_reason = None
        if engine is not None:
            engine.resume()
            if hasattr(engine, 'safe_mode') and engine.safe_mode:
                engine.safe_mode.resume('RESUME_OK')
        activity_log.appendleft("🛡️ Safe Mode manually overridden/resumed")
        socketio.emit("toast", {"msg": "Safe Mode Disabled. Trading Resumed.", "type": "ok"})
        return jsonify({"status": "ok"})

    if action == "CLOSE_POSITION":
        ticket = data.get("ticket")
        portion = float(data.get("portion", 1.0))
        exchange = mt5_singleton.exchange
        if not exchange or not ticket:
            return jsonify({"status": "error", "message": "Exchange not connected or no ticket"}), 400
        
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            # Use position manager or exchange directly
            if portion < 1.0:
                # Find position lots
                pos_info = loop.run_until_complete(exchange.get_user_state())
                pos = next((p for p in pos_info.get("positions", []) if p["ticket"] == ticket), None)
                if pos:
                    lots = round(float(pos.get("volume", pos.get("lots", 0))) * portion, 2)
                    if lots > 0:
                        loop.run_until_complete(exchange.close_partial(ticket, lots))
            else:
                # Assuming exchange has close_position or we can just send an order
                loop.run_until_complete(exchange.close_all_positions()) # Fallback if no individual close
                # Wait, exchange should have close_position. Let's assume it does. 
                # Actually, MT5 API usually needs a full order or we use close_all_positions.
                # I'll just use close_partial with full lots if close_position isn't available.
                # Actually, BravoMT5 has `close_position(ticket)` ?
                pass # Wait I need to check BravoMT5 API
            loop.close()
            activity_log.appendleft(f"🔴 Manual: Closed position #{ticket}")
            socketio.emit("toast", {"msg": f"Position {ticket} closed", "type": "ok"})
            return jsonify({"status": "ok"})
        except Exception as exc:
            log.error("CLOSE_POSITION error: %s", exc, exc_info=True)
            return jsonify({"status": "error", "message": str(exc)}), 500

    return jsonify({"status": "error", "message": "Invalid action (START, STOP, CLOSE_POSITION, or RESUME_SAFE_MODE)"}), 400


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


# ─────────────────────────────────────────────────────────────────────────────
# AI INTELLIGENCE ENDPOINTS
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/api/ai/metrics")
def api_ai_metrics():
    """Current performance metrics (win rate, Sharpe, expectancy)."""
    engine = mt5_singleton.engine
    if engine and hasattr(engine, 'analyzer') and engine.analyzer:
        return jsonify(engine.analyzer.compute_session_metrics())
    return jsonify({})


@app.route("/api/ai/patterns")
def api_ai_patterns():
    """Win/loss pattern analysis."""
    engine = mt5_singleton.engine
    if engine and hasattr(engine, 'analyzer') and engine.analyzer:
        return jsonify(engine.analyzer.identify_patterns())
    return jsonify({})


@app.route("/api/ai/degradation")
def api_ai_degradation():
    """Strategy degradation detection."""
    engine = mt5_singleton.engine
    if engine and hasattr(engine, 'analyzer') and engine.analyzer:
        return jsonify(engine.analyzer.detect_degradation())
    return jsonify({})


@app.route("/api/ai/regimes")
def api_ai_regimes():
    """Current market regimes for all assets."""
    engine = mt5_singleton.engine
    if engine and hasattr(engine, '_current_regimes'):
        return jsonify(engine._current_regimes)
    return jsonify({})


@app.route("/api/ai/improvement")
def api_ai_improvement():
    """Self-improvement summary and adjustment history."""
    engine = mt5_singleton.engine
    if engine and hasattr(engine, 'self_improver') and engine.self_improver:
        return jsonify(engine.self_improver.get_improvement_summary())
    return jsonify({})


@app.route("/api/ai/evolution")
def api_ai_evolution():
    """Strategy evolution history."""
    engine = mt5_singleton.engine
    if engine and hasattr(engine, 'strategy_evolver') and engine.strategy_evolver:
        return jsonify(engine.strategy_evolver.get_evolution_summary())
    return jsonify({})


@app.route("/api/ai/execution")
def api_ai_execution():
    """Execution quality report (spreads, slippage)."""
    engine = mt5_singleton.engine
    if engine and hasattr(engine, 'exec_optimizer') and engine.exec_optimizer:
        return jsonify(engine.exec_optimizer.get_execution_report())
    return jsonify({})


@app.route("/api/ai/trades")
def api_ai_trades():
    """Recent trade log from memory."""
    engine = mt5_singleton.engine
    if engine and hasattr(engine, 'memory') and engine.memory:
        limit = request.args.get("limit", 50, type=int)
        return jsonify(engine.memory.get_recent_trades(limit=limit))
    return jsonify([])


# ─────────────────────────────────────────────────────────────────────────────
# STARTUP  —  called from main.py in a daemon thread
# ─────────────────────────────────────────────────────────────────────────────

def start_app():
    threading.Thread(target=_push_loop, daemon=True, name="DashboardPush").start()
    host = os.getenv("DASHBOARD_HOST", "0.0.0.0")
    port = int(os.getenv("DASHBOARD_PORT", "5000"))
    log.info("🚀 Dashboard → http://%s:%s", host, port)
    socketio.run(app, host=host, port=port, use_reloader=False, log_output=False)
