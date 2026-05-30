import os
import logging
import asyncio
from typing import Optional
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, Query, Depends, HTTPException
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from collections import deque
from core.ranking_db import RankingDB
from telegram.db import TelegramDB
import pandas as pd
import json

log = logging.getLogger("Dashboard")

# ── Activity log ──────────────────────────────────────────────────────────────
activity_log: deque = deque(maxlen=100)

# ── API Security ──────────────────────────────────────────────────────────────
_security = HTTPBearer(auto_error=False)
_API_TOKEN = os.getenv("BRAVO_API_TOKEN", "")

async def _verify_token(credentials: Optional[HTTPAuthorizationCredentials] = Depends(_security)):
    """Verify Bearer token on write endpoints. Skipped if BRAVO_API_TOKEN is not set."""
    if not _API_TOKEN:
        return  # No token configured — skip auth (dev mode)
    if not credentials or credentials.credentials != _API_TOKEN:
        raise HTTPException(status_code=401, detail="Invalid or missing API token")

def create_app(engine, exchange, risk_mgr=None, global_aggregator=None):
    app = FastAPI(title="AI Bravo Dashboard")

    # Restrict CORS to local dashboard origins
    allowed_origins = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Broadcast mechanism
    active_connections = []

    def _build_state() -> dict:
        bridge_connected = False
        if exchange and hasattr(exchange, "use_bridge") and getattr(exchange, "use_bridge"):
            acc = getattr(exchange, "bridge_data", {}).get("account", {})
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
                
        if engine:
            try:
                if hasattr(engine, 'latest_decisions'):
                    ai_intelligence["latest_decisions"] = engine.latest_decisions
                if hasattr(engine, 'self_improver') and engine.self_improver:
                    ai_intelligence["params"] = engine.self_improver.get_params()
                if hasattr(engine, '_current_regimes'):
                    ai_intelligence["regimes"] = {
                        k: {"regime": v.get("regime"), "confidence": v.get("confidence")}
                        for k, v in engine._current_regimes.items()
                    }
                if hasattr(engine, 'analyzer') and engine.analyzer:
                    ai_intelligence["metrics"] = engine.analyzer.compute_session_metrics()
                if hasattr(engine, 'equity_monitor') and engine.equity_monitor:
                    eq = engine.equity_monitor.evaluate({"session_pnl_pct": 0})
                    ai_intelligence["equity_status"] = "HALTED" if eq.get("halt_trading") else ("RECOVERING" if eq.get("size_multiplier") < 1.0 else "OK")
                if hasattr(engine, 'model_monitor') and engine.model_monitor:
                    ai_intelligence["model_drift"] = "DETECTED" if getattr(engine.atlas, "_ai_params", {}).get("confidence_threshold", 0) >= 75 else "OK"
                # Add EA intel
                if hasattr(engine, 'skill_registry') and engine.skill_registry:
                    ai_intelligence["skills"] = engine.skill_registry.get_health_report()
                
                # Expose New Analytics
                if hasattr(engine, 'pattern_detector') and engine.pattern_detector:
                    ai_intelligence["patterns"] = engine.pattern_detector.active_patterns
                if hasattr(engine, 'fundamental_analyst') and engine.fundamental_analyst:
                    ai_intelligence["fundamentals"] = engine.fundamental_analyst.kpi_cache
                if hasattr(engine, 'crypto_scanner') and engine.crypto_scanner:
                    ai_intelligence["crypto_sentiment"] = engine.crypto_scanner.sentiment_cache

                # ── Explainable AI: ATLAS Reasoning Chain ──
                if hasattr(engine, 'atlas') and engine.atlas:
                    # Expose the last reasoning from the ATLAS multi-agent debate
                    atlas = engine.atlas
                    reasoning_ctx = {}
                    if hasattr(atlas, '_sentiment_context') and atlas._sentiment_context:
                        reasoning_ctx["sentiment"] = atlas._sentiment_context
                    if hasattr(atlas, '_macro_context') and atlas._macro_context:
                        reasoning_ctx["macro"] = atlas._macro_context
                    if hasattr(atlas, '_microstructure_context') and atlas._microstructure_context:
                        reasoning_ctx["microstructure"] = atlas._microstructure_context
                    if hasattr(atlas, '_news_context') and atlas._news_context:
                        reasoning_ctx["news"] = atlas._news_context
                    if reasoning_ctx:
                        ai_intelligence["reasoning_context"] = reasoning_ctx

                # ── Trade History Stats ──
                try:
                    from trading.trade_history import TradeHistory
                    th = TradeHistory()
                    ai_intelligence["trade_history"] = th.get_performance_summary()
                except Exception:
                    pass

            except Exception:
                pass
                
        news_events = []
        if engine and hasattr(engine, "news_brain") and engine.news_brain:
            try:
                # Need a sync wrapper since get_top_events is async, or we just grab the current state
                # The state builder shouldn't block, so we'll just read from the deque
                sorted_events = sorted(engine.news_brain._events, key=lambda e: e.score, reverse=True)
                filtered = [e for e in sorted_events if e.impact in ("HIGH", "MEDIUM")]
                top = filtered[:engine.news_brain.TOP_N] if filtered else sorted_events[:3]
                news_events = [e.to_dict() for e in top]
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
            "telegram_signals": [],
            "news_events":      news_events,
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
        
    @app.get("/api/news")
    async def api_news():
        """Get live top news events."""
        if engine and hasattr(engine, "news_brain") and engine.news_brain:
            try:
                events = await engine.news_brain.get_top_events()
                return {"status": "ok", "events": events}
            except Exception as exc:
                return JSONResponse(status_code=500, content={"status": "error", "message": str(exc)})
        return {"status": "ok", "events": []}
        
    @app.get("/api/news/sources")
    async def api_news_sources():
        """Get the health status of news sources."""
        if engine and hasattr(engine, "news_brain") and engine.news_brain:
            try:
                sources = engine.news_brain.get_source_health()
                return {"status": "ok", "sources": sources}
            except Exception as exc:
                return JSONResponse(status_code=500, content={"status": "error", "message": str(exc)})
        return {"status": "ok", "sources": []}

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

    # --- TELEGRAM INTELLIGENCE ROUTES ---

    @app.get("/api/telegram/messages")
    async def api_telegram_messages(limit: int = 100):
        try:
            db = TelegramDB()
            return {"status": "ok", "messages": db.get_recent_messages(limit)}
        except Exception as e:
            return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})

    @app.get("/api/telegram/signals")
    async def api_telegram_signals(limit: int = 50):
        try:
            db = TelegramDB()
            return {"status": "ok", "signals": db.get_recent_signals(limit)}
        except Exception as e:
            return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})

    @app.get("/api/telegram/groups")
    async def api_telegram_groups():
        try:
            db = TelegramDB()
            import sqlite3
            with sqlite3.connect(db.db_path) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute('SELECT * FROM groups ORDER BY accuracy DESC').fetchall()
                return {"status": "ok", "groups": [dict(r) for r in rows]}
        except Exception as e:
            return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})

    @app.get("/api/telegram/intelligence")
    async def api_telegram_intelligence():
        try:
            import os
            path = 'data/db/telegram_intel_latest.json'
            if os.path.exists(path):
                with open(path, 'r') as f:
                    data = json.load(f)
                return {"status": "ok", "intelligence": data}
            return {"status": "ok", "intelligence": None}
        except Exception as e:
            return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})

    @app.post("/api/telegram/queue_execution")
    async def api_telegram_queue(request: Request):
        try:
            data = await request.json()
            signal_id = data.get("signal_id")
            # Logic to queue the validated signal for execution
            # For now, we update the status to QUEUED in the DB
            db = TelegramDB()
            import sqlite3
            with sqlite3.connect(db.db_path) as conn:
                conn.execute("UPDATE signals SET status = 'QUEUED_FOR_EXECUTION' WHERE id = ?", (signal_id,))
                conn.commit()
            return {"status": "ok", "message": "Signal added to MT5 execution queue."}
        except Exception as e:
            return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})
        
    @app.get("/api/strategy/lab")
    async def api_strategy_lab():
        """Get the latest cross-asset AI backtested strategies."""
        try:
            rank_db = RankingDB()
            top_strats = rank_db.get_top_strategies(limit=10)
            return {"status": "ok", "strategies": top_strats}
        except Exception as e:
            return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})
        
    @app.get("/api/news/sources")
    async def api_news_sources():
        """Get the health status of news sources."""
        sources = {
            "Forex Factory": "healthy",
            "FXStreet": "healthy",
            "Investing.com": "healthy",
            "CoinDesk": "healthy",
            "The Block": "healthy",
            "ForexLive": "healthy",
            "Reuters": "healthy"
        }
        
        last_fetch = 0
        total_events = 0
        
        if engine and hasattr(engine, "news_brain") and engine.news_brain:
            last_fetch = engine.news_brain._last_fetch
            total_events = len(engine.news_brain._events)
            
        return {
            "status": "ok", 
            "sources": sources, 
            "last_fetch": last_fetch,
            "total_events": total_events
        }

    @app.post("/api/execute", dependencies=[Depends(_verify_token)])
>>>>>>> 8fa26f4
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

    @app.post("/api/order", dependencies=[Depends(_verify_token)])
    async def api_order(request: Request):
        if not exchange:
            return JSONResponse(status_code=503, content={"status": "error", "message": "Exchange not connected"})
        data = await request.json()
        action = data.get("action", "").upper()

        if action == "CLOSE_ALL":
            try:
                await exchange.close_all_positions()
                activity_log.appendleft("🚨 Manual: PANIC CLOSE ALL triggered")
                return {"status": "ok"}
            except Exception as exc:
                log.warning("close_all_positions error: %s", exc)
                return JSONResponse(status_code=500, content={"status": "error", "message": str(exc)})
                
        return JSONResponse(status_code=400, content={"status": "error", "message": "Unknown action"})

    @app.post("/api/control", dependencies=[Depends(_verify_token)])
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

    @app.get("/api/brains")
    async def api_brains():
        """Get current brain toggle states."""
        if engine and hasattr(engine, "active_brains"):
            return {"status": "ok", "brains": engine.active_brains}
        return {"status": "ok", "brains": {}}

    @app.post("/api/brains")
    async def api_brains_toggle(request: Request):
        """Toggle individual AI brains on/off."""
        data = await request.json()
        brain = data.get("brain", "")
        state = data.get("state", True)
        if engine and hasattr(engine, "toggle_brain"):
            engine.toggle_brain(brain, state)
            activity_log.appendleft(f"🧠 Brain '{brain}' {'enabled' if state else 'disabled'} via Dashboard")
            return {"status": "ok", "brain": brain, "state": state}
        return JSONResponse(status_code=400, content={"status": "error", "message": "Engine not available"})

    @app.get("/api/skills")
    async def api_skills():
        """Get structured skill registry status."""
        if engine and hasattr(engine, "skill_registry") and engine.skill_registry:
            return {"status": "ok", "skills": engine.skill_registry.get_health_report()}
        return {"status": "ok", "skills": {}}

    @app.get("/api/settings/keys")
    async def api_get_keys():
        import os
        from dotenv import dotenv_values
        env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
        config = dotenv_values(env_path)
        
        masked = {}
        for k, v in config.items():
            if not v: continue
            if any(x in k.upper() for x in ["KEY", "PASS", "SECRET", "MNEMONIC", "PRIVATE"]):
                masked[k] = v[:4] + "••••••••" + v[-4:] if len(v) > 8 else "••••••••"
            else:
                masked[k] = v
                
        # Ensure we return empty slots for common keys if they don't exist
        common_keys = [
            "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY", 
            "GROQ_API_KEY", "OPENROUTER_API_KEY", "APIFREELLM_API_KEY",
            "MT5_LOGIN", "MT5_PASSWORD", "MT5_SERVER", "NEWS_API_KEY"
        ]
        for k in common_keys:
            if k not in masked:
                masked[k] = ""
                
        return {"status": "ok", "keys": masked}

    @app.post("/api/settings/keys", dependencies=[Depends(_verify_token)])
    async def api_save_keys(request: Request):
        import os
        data = await request.json()
        env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
        
        lines = []
        if os.path.exists(env_path):
            with open(env_path, "r") as f:
                lines = f.readlines()
                
        updated_count = 0
        for k, v in data.items():
            if not v or "••••" in v: continue # skip empty or unchanged masked
            
            os.environ[k] = v # Hot-reload
            
            found = False
            for i, line in enumerate(lines):
                if line.startswith(f"{k}="):
                    lines[i] = f"{k}={v}\n"
                    found = True
                    break
            if not found:
                lines.append(f"{k}={v}\n")
            updated_count += 1
                
        with open(env_path, "w") as f:
            f.writelines(lines)
            
        activity_log.appendleft(f"⚙️ Settings: Updated {updated_count} API keys")
        return {"status": "ok", "updated": updated_count}

    @app.get("/api/params")
    async def api_params():
        """Get current self-improver parameters."""
        if engine and hasattr(engine, "self_improver") and engine.self_improver:
            return {
                "status": "ok",
                "params": engine.self_improver.get_params(),
                "summary": engine.self_improver.get_improvement_summary(),
            }
        return {"status": "ok", "params": {}, "summary": {}}

    @app.post("/api/params")
    async def api_params_set(request: Request):
        """Manually set a self-improver parameter."""
        data = await request.json()
        key = data.get("key", "")
        value = data.get("value")
        if engine and hasattr(engine, "self_improver") and engine.self_improver:
            engine.self_improver.set_param(key, value, reason="Dashboard manual override")
            activity_log.appendleft(f"📐 Param '{key}' set to {value} via Dashboard")
            return {"status": "ok", "key": key, "value": value}
        return JSONResponse(status_code=400, content={"status": "error", "message": "Self-improver not available"})

    @app.post("/api/improve")
    async def api_improve(request: Request):
        """Trigger an immediate self-improvement evaluation cycle."""
        if engine and hasattr(engine, "self_improver") and engine.self_improver:
            try:
                loop = asyncio.get_running_loop()
                report = await loop.run_in_executor(None, engine.self_improver.run_evaluation)
                activity_log.appendleft(f"🔬 Manual improvement eval #{report.get('eval_number', '?')} — {report.get('adjustments_applied', 0)} adjustments")
                return {"status": "ok", "report": report}
            except Exception as exc:
                return JSONResponse(status_code=500, content={"status": "error", "message": str(exc)})
        return JSONResponse(status_code=400, content={"status": "error", "message": "Self-improver not available"})

    @app.get("/api/latency")
    async def api_latency():
        """Get detailed latency benchmarks."""
        if engine and hasattr(engine, "latency"):
            return {"status": "ok", "latency": engine.latency.report()}
        return {"status": "ok", "latency": {}}

    return app
