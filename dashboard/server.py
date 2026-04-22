# dashboard/server.py  —  AI Bravo Pro Dashboard Backend
import os
import logging
import threading
import time
from collections import deque

from flask import Flask, jsonify, request, send_from_directory
from flask_socketio import SocketIO

import trading.mt5_instance as mt5_singleton
import trading.risk_instance as risk_singleton

log = logging.getLogger("BravoDashboard")

# ── Flask / SocketIO ──────────────────────────────────────────────────────────
app = Flask(
    __name__,
    static_folder=os.path.join(os.path.dirname(__file__), "static"),
    static_url_path="",
)
app.config["SECRET_KEY"] = os.getenv("DASHBOARD_SECRET", "bravo-atlas-secret")
socketio = SocketIO(app, async_mode="eventlet", cors_allowed_origins="*")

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

    return {
        "bridge_connected": bridge_connected,
        "account":          account,
        "user_state":       user_state,
        "risk":             risk,
        "latency":          latency,
        "cycle":            cycle,
        "agent_running":    agent_running,
        "activity":         list(activity_log),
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


@app.route("/api/order", methods=["POST"])
def api_order():
    """Expose CLOSE_ALL only — queues to bridge EA or runs natively."""
    exchange = mt5_singleton.exchange
    if exchange is None:
        return jsonify({"status": "error", "message": "Exchange not connected"}), 503

    data   = (request.get_json(force=True) or {})
    action = data.get("action", "").upper()
    if action != "CLOSE_ALL":
        return jsonify({"status": "error", "message": "Only CLOSE_ALL is permitted"}), 400

    try:
        result = exchange.close_all_positions_sync()
        activity_log.appendleft("🔴 Manual: Close All Positions triggered")
        socketio.emit("toast", {"msg": "Closing all positions…", "type": "warn"})
        return jsonify({"status": "ok", "result": result})
    except Exception as exc:
        log.error("close_all_positions_sync error: %s", exc, exc_info=True)
        return jsonify({"status": "error", "message": str(exc)}), 500


@app.route("/api/control", methods=["POST"])
def api_control():
    """START or STOP the trading engine."""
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

    return jsonify({"status": "error", "message": "Invalid action (START or STOP)"}), 400


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


# ─────────────────────────────────────────────────────────────────────────────
# STARTUP  —  called from main.py in a daemon thread
# ─────────────────────────────────────────────────────────────────────────────

def start_app():
    threading.Thread(target=_push_loop, daemon=True, name="DashboardPush").start()
    host = os.getenv("DASHBOARD_HOST", "127.0.0.1")
    port = int(os.getenv("DASHBOARD_PORT", "5000"))
    log.info("🚀 Dashboard → http://%s:%s", host, port)
    socketio.run(app, host=host, port=port, use_reloader=False, log_output=False)
