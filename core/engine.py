"""
core/engine.py — AI Bravo High-Performance Event Engine

Architecture:
  Single sequential async loop: DataIngest → SignalGen (ATLAS + Validator) → Execution
"""

import asyncio
import logging
import time
import json
from collections import deque
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger("BravoEngine")


# ─────────────────────────────────────────────
# LATENCY TRACKER  (lock-free deque)
# ─────────────────────────────────────────────
class LatencyTracker:
    """Tracks microsecond-level latencies of key pipeline stages."""

    def __init__(self, maxlen: int = 200):
        self.signal_gen_us:   deque[float] = deque(maxlen=maxlen)
        self.execution_us:    deque[float] = deque(maxlen=maxlen)
        self.data_ingest_us:  deque[float] = deque(maxlen=maxlen)

    def record(self, bucket: deque, start_ns: int):
        bucket.append((time.perf_counter_ns() - start_ns) / 1_000)

    def report(self) -> dict:
        def stats(d: deque) -> dict:
            if not d:
                return {"avg_us": 0, "min_us": 0, "max_us": 0, "samples": 0}
            lst = list(d)
            return {
                "avg_us":  round(sum(lst) / len(lst), 2),
                "min_us":  round(min(lst), 2),
                "max_us":  round(max(lst), 2),
                "samples": len(lst),
            }
        return {
            "data_ingest": stats(self.data_ingest_us),
            "signal_gen":  stats(self.signal_gen_us),
            "execution":   stats(self.execution_us),
        }


# ─────────────────────────────────────────────
# EVENT ENGINE
# ─────────────────────────────────────────────
class EventEngine:
    """
    Central orchestrator for AI Pipeline.
    Runs a single sequential loop: DataIngest → ATLAS (includes Validator) → Execute
    """

    def __init__(self, exchange, atlas, ensemble, risk_mgr, args,
                 memory=None, analyzer=None, regime_detector=None,
                 confidence_scorer=None, exec_optimizer=None,
                 self_improver=None, strategy_evolver=None,
                 quant_intelligence=None, news_brain=None,
                 event_log=None, heartbeat=None,
                 ea_intelligence=None,
                 safe_mode=None, position_manager=None,
                 sentiment_brain=None, macro_brain=None, microstructure_brain=None,
                 position_sizer=None, timeframe_analyzer=None, equity_monitor=None, model_monitor=None):
        self.exchange  = exchange
        self.atlas     = atlas
        self.ensemble  = ensemble
        self.risk_mgr  = risk_mgr
        self.args      = args
        self.is_mt5    = risk_mgr is not None

        # ── AI Intelligence Subsystems ──
        self.memory             = memory
        self.analyzer           = analyzer
        self.regime_detector    = regime_detector
        self.confidence_scorer  = confidence_scorer
        self.exec_optimizer     = exec_optimizer
        self.self_improver      = self_improver
        self.strategy_evolver   = strategy_evolver
        self.quant_intelligence = quant_intelligence
        self.news_brain         = news_brain
        self.event_log          = event_log
        self.heartbeat          = heartbeat
        self.ea_intelligence    = ea_intelligence
        self.safe_mode          = safe_mode
        self.position_manager   = position_manager
        self.sentiment_brain    = sentiment_brain
        self.macro_brain        = macro_brain
        self.microstructure_brain = microstructure_brain
        
        self.position_sizer     = position_sizer
        self.timeframe_analyzer = timeframe_analyzer
        self.equity_monitor     = equity_monitor
        self.model_monitor      = model_monitor

        self._news_context: str = ""
        self._current_prices: dict = {}
        self._current_regimes: dict = {}

        self.active_brains = {
            "news": True,
            "qis": True,
            "evolution": True,
            "ea_logic": True,
            "telegram": True,
            "sentiment": True,
            "macro": True,
            "microstructure": True
        }

        self._sentiment_context = ""
        self._macro_context = ""
        self._microstructure_context = ""

        self.latency = LatencyTracker()

        # Shared state (read by dashboard)
        self.running:       bool  = True
        self.cycle_count:   int   = 0
        self.initial_value: Optional[float] = None
        self.latest_decisions: dict = {}
        self.dashboard_broadcast = None # Injected by FastAPI

        self._daily_loss_limit = getattr(risk_mgr, "max_daily_dd_pct", 4.0) if risk_mgr else None
        self._max_drawdown     = getattr(risk_mgr, "max_total_dd_pct", 8.0) if risk_mgr else None
        self._rolling_windows: dict = {}

        self.diary_path     = "diary.jsonl"
        self.decisions_path = "decisions.jsonl"

    def toggle_brain(self, brain_name: str, state: bool):
        if brain_name in self.active_brains:
            self.active_brains[brain_name] = state
            logger.info(f"🧠 Brain {brain_name} state updated to: {state}")
        else:
            logger.warning(f"⚠️  Brain {brain_name} not found.")

    def stop(self):
        self.running = False
        logger.info("🛑 EventEngine stop requested.")
        if self.dashboard_broadcast:
            asyncio.create_task(self.dashboard_broadcast())

    def resume(self):
        self.running = True
        logger.info("▶ EventEngine resumed.")
        if self.dashboard_broadcast:
            asyncio.create_task(self.dashboard_broadcast())

    # ─────────────────────────────────────────
    # TASK 1: UNIFIED MAIN LOOP
    # ─────────────────────────────────────────
    async def main_loop(self):
        """Unified sequential event loop."""
        from ai.fast_features import RollingWindow
        interval_secs = _parse_interval(self.args.interval)
        logger.info("📡 MainLoop started | assets=%s | interval=%s", self.args.assets, self.args.interval)

        for asset in self.args.assets:
            self._rolling_windows.setdefault(asset, RollingWindow(maxlen=100))

        while self.running:
            try:
                await self._run_cycle()
                if self.dashboard_broadcast:
                    await self.dashboard_broadcast()
            except Exception as exc:
                logger.error("MainLoop cycle error: %s", exc, exc_info=True)
            await asyncio.sleep(interval_secs)

    async def _run_cycle(self):
        t0_data = time.perf_counter_ns()
        
        # 1. Fetch Market Data
        results = await asyncio.gather(*[self._fetch_asset(a) for a in self.args.assets], return_exceptions=True)
        tick_bundle = {}
        for asset, result in zip(self.args.assets, results):
            if isinstance(result, Exception) or not result:
                continue
            tick_bundle[asset] = result
            rw = self._rolling_windows[asset]
            candles = result.get("candles", [])
            if candles:
                if not rw.is_ready() and len(candles) > 1:
                    for bar in candles:
                        rw.add_tick(bar["high"], bar["low"], bar["close"], bar.get("volume", 0))
                else:
                    last = candles[-1]
                    rw.add_tick(last["high"], last["low"], last["close"], last.get("volume", 0))
            
            tick_bundle[asset]["features"] = rw.get_latest_features() if rw.is_ready() else None
            
            if self.regime_detector and rw.is_ready():
                import numpy as np
                h, l, c, v = np.array(rw.highs), np.array(rw.lows), np.array(rw.closes), np.array(rw.volumes)
                regime_result = self.regime_detector.classify(h, l, c, v, asset)
                self._current_regimes[asset] = regime_result
                tick_bundle[asset]["regime"] = regime_result
                
        self.latency.record(self.latency.data_ingest_us, t0_data)
        
        if not tick_bundle:
            return

        t0_sig = time.perf_counter_ns()
        
        # 2. Account State
        state = await self.exchange.get_user_state()
        balance, total_value, positions = state["balance"], state["total_value"], state["positions"]
        if self.initial_value is None and total_value > 0:
            self.initial_value = total_value
        pnl_pct = ((total_value - self.initial_value) / self.initial_value * 100) if self.initial_value else 0

        # Equity Monitor check
        size_multiplier = 1.0
        if self.equity_monitor:
            eq_status = self.equity_monitor.evaluate({"session_pnl_pct": pnl_pct})
            if eq_status.get("halt_trading"):
                logger.warning(f"EquityMonitor HALT: {eq_status.get('reason')}")
                return
            size_multiplier = eq_status.get("size_multiplier", 1.0)

        if self.safe_mode and self.safe_mode.is_active:
            if self.position_manager:
                await self.position_manager.manage_all(self._current_prices, {})
            return

        if self.position_manager:
            atrs = {a: d.get("features", {}).get("atr_14", 0.0) for a, d in tick_bundle.items()}
            await self.position_manager.manage_all(self._current_prices, atrs)

        if self.is_mt5:
            risk_status = await self.risk_mgr.check_and_enforce()
            if "HALT" in risk_status or "BLOWN" in risk_status:
                return

        # 3. Predict & Validate
        atlas_market_data = {}
        for asset, data in tick_bundle.items():
            if data.get("features") is None: continue
            atlas_market_data[asset] = {
                "current_price": data["price"],
                "indicators": {k: round(v, 6) for k, v in data["features"].items()}
            }
            
        if not atlas_market_data: return

        account_state = {
            "balance_usd": round(balance, 2), "total_value_usd": round(total_value, 2),
            "session_pnl_pct": round(pnl_pct, 2),
            "active_positions": [{"coin": p.get("coin"), "size": float(p.get("szi", 0)), "unrealized_pnl": round(p.get("pnl", 0), 2)} for p in positions]
        }

        if hasattr(self.atlas, 'update_context'):
            perf = self.analyzer.compute_session_metrics() if self.analyzer else None
            params = self.self_improver.get_params() if self.self_improver else None
            ea_signals = {}
            if self.ea_intelligence and self.active_brains.get('ea_logic'):
                for ast, features in atlas_market_data.items():
                    ast_regime = self._current_regimes.get(ast) if self._current_regimes else None
                    ea_signals[ast] = self.ea_intelligence.evaluate(features.get("indicators", {}), ast_regime, ast)
            self.atlas.update_context(
                regime_context=self._current_regimes or None, ai_params=params, performance_summary=perf,
                news_context=self._news_context or None, ea_consensus=ea_signals or None,
                sentiment_context=self._sentiment_context or None, macro_context=self._macro_context or None,
                microstructure_context=self._microstructure_context or None
            )

        loop = asyncio.get_running_loop()
        
        # Add Model Drift Check to context if available
        if self.model_monitor:
            drift = await loop.run_in_executor(None, self.model_monitor.check_drift)
            if drift.get("drift_detected"):
                logger.warning("Model drift detected, passing to ATLAS context")
                self.atlas._ai_params = self.atlas._ai_params or {}
                self.atlas._ai_params["confidence_threshold"] = 75 # Raise threshold safely
                
        atlas_response = await loop.run_in_executor(None, self.atlas.predict_full, account_state, atlas_market_data, self.args.assets)
        
        signals = []
        for d in atlas_response.get("trade_decisions", []):
            if d.get("action", "hold").upper() in ("BUY", "SELL"):
                asset = d["asset"]
                price = atlas_market_data[asset]["current_price"]
                sl_pct = d.get("sl_pct", 0.015)
                tp_pct = d.get("tp_pct", 0.03)
                d["price"] = price
                d["balance"] = balance
                self.latest_decisions[asset] = d
                signals.append(d)

        self.latency.record(self.latency.signal_gen_us, t0_sig)
        self.cycle_count += 1

        if not signals: return
        
        # 4. Execute
        t0_exec = time.perf_counter_ns()
        for sig in signals:
            asset = sig["asset"]
            action = sig["action"].upper()
            price = sig["price"]
            balance = sig["balance"]
            is_buy = action == "BUY"

            if price <= 0: continue
            tp_price = price * (1 + sig["tp_pct"]) if is_buy else price * (1 - sig["tp_pct"])
            sl_price = price * (1 - sig["sl_pct"]) if is_buy else price * (1 + sig["sl_pct"])
            sl_dist = abs(price - sl_price)

            if self.is_mt5:
                sl_pips = sl_dist / 0.0001 if price < 50 else sl_dist
                
                if self.position_sizer:
                    lot_size = self.position_sizer.calculate_lot_size(balance, sl_pips, fallback_risk_pct=0.01)
                else:
                    lot_size = self.exchange.calculate_lot_size(asset, sl_pips, risk_pct=0.01)
                
                # Apply equity monitor sizing modifier (e.g. half size if recovering)
                lot_size *= size_multiplier

                allowed, reason, lot_size = self.risk_mgr.validate_trade(asset, lot_size, sl_pips, is_buy)
                if not allowed: continue
                amount = lot_size
            else:
                alloc_usd = balance * sig.get("allocation_pct", 0.1) * size_multiplier
                if alloc_usd < 10: continue
                amount = alloc_usd / price

            if is_buy:
                order = await self.exchange.place_buy_order(asset, amount, sl=sl_price, tp=tp_price)
            else:
                order = await self.exchange.place_sell_order(asset, amount, sl=sl_price, tp=tp_price)

            self.latency.record(self.latency.execution_us, t0_exec)
            exec_us = self.latency.execution_us[-1] if self.latency.execution_us else 0
            
            # Note: We still call record_execution on Validator so it tracks cooldowns
            if hasattr(self.atlas, 'validator'):
                self.atlas.validator.record_execution(asset)

            self._current_prices[asset] = price
            if self.is_mt5 and order.get("status") == "ok":
                self.risk_mgr.register_trade(asset, amount)
            if self.memory and order.get("status") == "ok":
                try:
                    self.memory.log_trade({
                        "asset": asset, "action": action, "entry_price": price, "amount": amount,
                        "tp_price": tp_price, "sl_price": sl_price, "confidence": sig.get("confidence", 0),
                        "order_status": order.get("status"), "ticket": str(order.get("ticket", "")),
                        "execution_latency_us": exec_us
                    })
                except Exception: pass
            
            asyncio.ensure_future(self._write_diary(sig, amount, price, tp_price, sl_price, order))


    async def _fetch_asset(self, asset: str) -> Optional[dict]:
        try:
            # Multi-timeframe fetch for TimeframeAnalyzer
            price, candles_1h, candles_5m, candles_4h = await asyncio.wait_for(
                asyncio.gather(
                    self.exchange.get_current_price(asset),
                    self.exchange.get_candles(asset, self.args.interval, 100),
                    self.exchange.get_candles(asset, "5m", 50),
                    self.exchange.get_candles(asset, "4h", 50),
                ), timeout=3.0
            )
        except asyncio.TimeoutError:
            return None
        if not candles_1h or len(candles_1h) < 20: return None
        
        # Calculate fast features for confluence
        multi_tf_feats = {}
        if self.timeframe_analyzer:
            from ai.fast_features import calc_ema_numba
            import numpy as np
            for tf, cands in [("1h", candles_1h), ("5m", candles_5m), ("4h", candles_4h)]:
                if cands:
                    c = np.array([x["close"] for x in cands], dtype=float)
                    if len(c) >= 50:
                        multi_tf_feats[tf] = {
                            "ema_9": calc_ema_numba(c, 9)[-1],
                            "ema_21": calc_ema_numba(c, 21)[-1],
                            "ema_50": calc_ema_numba(c, 50)[-1]
                        }
            
            confluence = self.timeframe_analyzer.check_confluence(multi_tf_feats)
            if confluence.get("status") in ["mixed", "insufficient_data"]:
                logger.debug(f"{asset} skipped due to mixed/missing timeframe confluence")
                return None  # Skip if no confluence

        return {"asset": asset, "price": price, "candles": candles_1h}

    # ─────────────────────────────────────────
    # LATENCY & PERIPHERALS
    # ─────────────────────────────────────────
    async def latency_report_task(self):
        while self.running:
            await asyncio.sleep(300)
            r = self.latency.report()
            logger.info("Latency Benchmarks: %s", r)

    async def _write_diary(self, sig, amount, price, tp_price, sl_price, order):
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(), "cycle": self.cycle_count,
            "asset": sig["asset"], "action": sig["action"], "amount": round(amount, 6),
            "entry_price": round(price, 5), "tp_price": round(tp_price, 5), "sl_price": round(sl_price, 5),
            "confidence": sig.get("confidence", 0), "order_status": order.get("status"), "ticket": order.get("ticket"),
        }
        try:
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, _sync_append, self.diary_path, entry)
        except Exception: pass

    async def _self_improvement_task(self):
        if not self.strategy_evolver or not self.self_improver: return
        while self.running:
            await asyncio.sleep(1800)
            if not self.active_brains.get("evolution"): continue
            try:
                loop = asyncio.get_running_loop()
                result = await loop.run_in_executor(None, self.strategy_evolver.evolve_and_select, self.self_improver.get_params())
                if result.get("promoted"):
                    active = self.memory.get_active_strategy()
                    if active:
                        for k, v in active["parameters"].items():
                            self.self_improver.set_param(k, v, "strategy_evolution")
            except Exception as exc: logger.error("EvolutionTask error: %s", exc)

    async def _qis_analysis_task(self):
        if not self.quant_intelligence: return
        while self.running:
            await asyncio.sleep(900)
            if not self.active_brains.get("qis"): continue
            try:
                loop = asyncio.get_running_loop()
                await loop.run_in_executor(None, self.quant_intelligence.run_full_analysis, self._current_regimes or None, None)
            except Exception as exc: logger.error("QIS Analysis error: %s", exc)

    async def _news_fetch_task(self):
        if not self.news_brain: return
        while self.running:
            if not self.active_brains.get("news"):
                await asyncio.sleep(300); continue
            try:
                await self.news_brain.get_top_events(force_refresh=True)
                self._news_context = await self.news_brain.get_trading_context()
            except Exception as exc: logger.error("News fetch error: %s", exc)
            await asyncio.sleep(300)

    async def _sentiment_fetch_task(self):
        if not self.sentiment_brain: return
        while self.running:
            if not self.active_brains.get("sentiment"):
                await asyncio.sleep(120); continue
            try:
                self._sentiment_context = await self.sentiment_brain.get_market_sentiment_context()
            except Exception as exc: logger.error("Sentiment fetch error: %s", exc)
            await asyncio.sleep(120)

    async def _macro_fetch_task(self):
        if not self.macro_brain: return
        while self.running:
            if not self.active_brains.get("macro"):
                await asyncio.sleep(60); continue
            try:
                self._macro_context = await self.macro_brain.get_macro_context()
            except Exception as exc: logger.error("Macro fetch error: %s", exc)
            await asyncio.sleep(60)

    async def _microstructure_fetch_task(self):
        if not self.microstructure_brain: return
        while self.running:
            if not self.active_brains.get("microstructure"):
                await asyncio.sleep(5); continue
            try:
                self._microstructure_context = await self.microstructure_brain.get_microstructure_context()
            except Exception as exc: logger.error("Microstructure fetch error: %s", exc)
            await asyncio.sleep(5)

    async def run(self):
        tasks = [
            asyncio.create_task(self.main_loop(), name="MainLoop"),
            asyncio.create_task(self.latency_report_task(), name="LatencyReport"),
        ]

        if self.strategy_evolver: tasks.append(asyncio.create_task(self._self_improvement_task(), name="SelfImprovement"))
        if self.quant_intelligence: tasks.append(asyncio.create_task(self._qis_analysis_task(), name="QISAnalysis"))
        if self.news_brain: tasks.append(asyncio.create_task(self._news_fetch_task(), name="NewsFetch"))
        if self.sentiment_brain: tasks.append(asyncio.create_task(self._sentiment_fetch_task(), name="SentimentFetch"))
        if self.macro_brain: tasks.append(asyncio.create_task(self._macro_fetch_task(), name="MacroFetch"))
        if self.microstructure_brain: tasks.append(asyncio.create_task(self._microstructure_fetch_task(), name="MicroFetch"))
        if self.heartbeat:
            tasks.append(asyncio.create_task(self.heartbeat.run_loop(get_state_fn=lambda: (self._current_prices, self._current_regimes, {})), name="Heartbeat"))

        if self.event_log: self.event_log.log_system("start", mode=getattr(self.args, 'mode', 'unknown'))

        try:
            await asyncio.gather(*tasks)
        except asyncio.CancelledError:
            logger.info("Engine tasks cancelled — shutting down.")
            for t in tasks: t.cancel()

# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────
def _parse_interval(interval_str: str) -> float:
    unit = interval_str[-1]
    try: val = int(interval_str[:-1])
    except ValueError: raise ValueError(f"Unsupported interval: {interval_str}")
    if unit == "m": return val * 60.0
    elif unit == "h": return val * 3_600.0
    elif unit == "d": return val * 86_400.0
    raise ValueError(f"Unsupported interval unit in: {interval_str}")

def _sync_append(path: str, entry: dict):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
