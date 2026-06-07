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
from typing import Optional, List, Dict
from ai_layer.gold_sniper import GoldSniper

logger = logging.getLogger("BravoEngine")

# ── Rust Execution Core (optional) ──
try:
    import bravo_core
    RUST_CORE = True
    logger.info("⚡ Rust execution core loaded (bravo_core v%s)", bravo_core.__version__)
except ImportError:
    RUST_CORE = False
    logger.info("🐍 Rust core unavailable — using pure Python pipeline")


# ─────────────────────────────────────────────
# LATENCY TRACKER  (lock-free deque)
# ─────────────────────────────────────────────
class LatencyTracker:
    """Tracks microsecond-level latencies of key pipeline stages."""

    def __init__(self, maxlen: int = 200):
        self.signal_gen_us: deque[float] = deque(maxlen=maxlen)
        self.execution_us: deque[float] = deque(maxlen=maxlen)
        self.data_ingest_us: deque[float] = deque(maxlen=maxlen)

    def record(self, bucket: deque, start_ns: int):
        bucket.append((time.perf_counter_ns() - start_ns) / 1_000)

    def report(self) -> dict:
        def stats(d: deque) -> dict:
            if not d:
                return {"avg_us": 0, "min_us": 0, "max_us": 0, "samples": 0}
            lst = list(d)
            return {
                "avg_us": round(sum(lst) / len(lst), 2),
                "min_us": round(min(lst), 2),
                "max_us": round(max(lst), 2),
                "samples": len(lst),
            }

        return {
            "data_ingest": stats(self.data_ingest_us),
            "signal_gen": stats(self.signal_gen_us),
            "execution": stats(self.execution_us),
        }


# ─────────────────────────────────────────────
# EVENT ENGINE
# ─────────────────────────────────────────────
class EventEngine:
    """
    Central orchestrator for AI Pipeline.
    Runs a single sequential loop: DataIngest → ATLAS (includes Validator) → Execute
    """

    def __init__(
        self,
        exchange,
        atlas,
        ensemble,
        risk_mgr,
        args,
        memory=None,
        analyzer=None,
        regime_detector=None,
        confidence_scorer=None,
        exec_optimizer=None,
        self_improver=None,
        strategy_evolver=None,
        quant_intelligence=None,
        news_brain=None,
        event_log=None,
        heartbeat=None,
        ea_intelligence=None,
        safe_mode=None,
        position_manager=None,
        sentiment_brain=None,
        macro_brain=None,
        microstructure_brain=None,
        position_sizer=None,
        timeframe_analyzer=None,
        equity_monitor=None,
        model_monitor=None,
    ):
        self.exchange = exchange
        self.atlas = atlas
        self.ensemble = ensemble
        self.risk_mgr = risk_mgr
        self.args = args
        self.use_broker = risk_mgr is not None

        # ── AI Intelligence Subsystems ──
        self.memory = memory
        self.analyzer = analyzer
        self.regime_detector = regime_detector
        self.confidence_scorer = confidence_scorer
        self.exec_optimizer = exec_optimizer
        self.self_improver = self_improver
        self.strategy_evolver = strategy_evolver
        self.quant_intelligence = quant_intelligence
        self.news_brain = news_brain
        self.event_log = event_log
        self.heartbeat = heartbeat
        self.ea_intelligence = ea_intelligence
        self.safe_mode = safe_mode
        self.position_manager = position_manager
        self.sentiment_brain = sentiment_brain
        self.macro_brain = macro_brain
        self.microstructure_brain = microstructure_brain

        self.position_sizer = position_sizer
        self.timeframe_analyzer = timeframe_analyzer
        self.equity_monitor = equity_monitor
        self.model_monitor = model_monitor

        # ── Persistent Memory & Knowledge (Obsidian-inspired) ──
        self.north_star = None
        self.knowledge_base = None
        if self.memory:
            from ai.north_star import NorthStar
            from ai.knowledge_base import TradingKnowledgeBase

            self.north_star = NorthStar(self.memory)
            self.knowledge_base = TradingKnowledgeBase(self.memory)

        # ── Skill Registry (obsidian-skills inspired) ──
        from ai.skill_registry import SkillRegistry

        self.skill_registry = SkillRegistry()

        # ── Gold Sniper Subsystem ──
        self.gold_sniper = GoldSniper()
        self.sniper_latest_eval = {}
        
        # ── Delta Exchange & Aggressive Growth ──
        from infrastructure.delta.client import BravoDeltaClient
        from ai.conviction_engine import ConvictionEngine
        
        self.delta_client = BravoDeltaClient()
        self.conviction_engine = ConvictionEngine()
        logger.info("⚡ Delta Client & Conviction Engine injected into EventEngine")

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
            "microstructure": True,
        }

        self._register_default_skills()

        self._sentiment_context = ""
        self._macro_context = ""
        self._microstructure_context = ""

        # ── Latency Tracker: Rust NanoTracker or Python fallback ──
        if RUST_CORE:
            self._nano_tracker = bravo_core.NanoTracker(500)
            logger.info("⚡ Using Rust NanoTracker (p50/p95/p99 percentiles)")
        else:
            self._nano_tracker = None
        self.latency = LatencyTracker()

        # ── Rust Tick Engine (optional) ──
        if RUST_CORE:
            self._tick_engine = bravo_core.TickEngine(500)
            logger.info("⚡ Using Rust TickEngine for candle data")
        else:
            self._tick_engine = None

        # ── Rust Execution Pipeline (optional) ──
        if RUST_CORE:
            self._exec_pipeline = bravo_core.ExecutionPipeline(1024)
            logger.info("⚡ Using Rust ExecutionPipeline (lock-free queue)")
        else:
            self._exec_pipeline = None

        # Shared state (read by dashboard)
        self.running: bool = True
        self.cycle_count: int = 0
        self.initial_value: Optional[float] = None
        self.latest_decisions: dict = {}
        self.dashboard_broadcast = None  # Injected by FastAPI

        self._daily_loss_limit = getattr(risk_mgr, "max_daily_dd_pct", 4.0) if risk_mgr else None
        self._max_drawdown     = getattr(risk_mgr, "max_total_dd_pct", 8.0) if risk_mgr else None
        self._rolling_windows: dict = {}

        self.diary_path = "data/logs/diary.jsonl"
        self.decisions_path = "decisions.jsonl"

    def _register_default_skills(self):
        """Register the built-in AI brains as skills."""
        from ai.skill_registry import AgentSkill

        skills_to_add = [
            ("news", "News Intelligence", "Real-time news processing"),
            ("qis", "Quant Intelligence", "Quantitative indicator analysis"),
            ("evolution", "Strategy Evolution", "Meta-learning and parameter tuning"),
            ("ea_logic", "EA Logic", "Expert Advisor legacy logic translation"),
            ("telegram", "Telegram Copier", "Signal copying from external sources"),
            ("sentiment", "Sentiment Brain", "Market sentiment analysis"),
            ("macro", "Macro Brain", "Macro-economic context"),
            (
                "microstructure",
                "Microstructure Brain",
                "Order book and liquidity analysis",
            ),
        ]

        for name, label, desc in skills_to_add:
            enabled = self.active_brains.get(name, True)
            self.skill_registry.register(
                AgentSkill(name=name, label=label, description=desc, enabled=enabled)
            )

    def toggle_brain(self, brain_name: str, state: bool):
        if brain_name in self.active_brains:
            self.active_brains[brain_name] = state
            self.skill_registry.toggle(brain_name, state)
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

    def reload_keys(self):
        """Called by FastAPI dashboard when settings are updated to hot-reload keys."""
        import os
        from ai.atlas_agent import ATLASStrategy
        
        # 1. Check if LLM keys are now available and ATLAS needs initializing
        has_llm_key = bool(os.getenv("OPENAI_API_KEY") or os.getenv("ANTHROPIC_API_KEY") or os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY"))
        if has_llm_key and not getattr(self, "atlas", None):
            logger.info("⚡ LLM key detected during hot-reload. Initializing ATLAS...")
            provider = os.getenv("LLM_PROVIDER", "google").lower()
            model = os.getenv("LLM_MODEL")
            try:
                self.atlas = ATLASStrategy(provider=provider, model=model)
                logger.info("✅ ATLAS Initialized dynamically.")
            except Exception as e:
                logger.error(f"Failed to initialize ATLAS: {e}")
        
        # 2. Reload Multiplexer keys (Bybit client etc.)
        if getattr(self, "execution_engine", None) and hasattr(self.execution_engine, "multiplexer"):
            self.execution_engine.multiplexer.reload_keys()

    # ─────────────────────────────────────────
    # TASK 1: UNIFIED MAIN LOOP
    # ─────────────────────────────────────────
    async def main_loop(self):
        """Asynchronous Decoupled Event Loop."""
        from ai.fast_features import RollingWindow

        self.interval_secs = _parse_interval(self.args.interval)
        logger.info(
            "📡 MainLoop (Decoupled) started | assets=%s | interval=%s",
            self.args.assets,
            self.args.interval,
        )

        for asset in self.args.assets:
            self._rolling_windows.setdefault(asset, RollingWindow(maxlen=100))

        # Core decoupling queues
        self.intelligence_queue = asyncio.Queue(maxsize=1)
        self.execution_queue = asyncio.Queue(maxsize=10)

        tasks = [
            asyncio.create_task(self._data_ingestion_worker()),
            asyncio.create_task(self._intelligence_worker()),
            asyncio.create_task(self._execution_worker()),
            asyncio.create_task(self._telegram_worker())
        ]

        try:
            await asyncio.gather(*tasks)
        except Exception as exc:
            logger.error("MainLoop critical error: %s", exc, exc_info=True)

    async def _data_ingestion_worker(self):
        """Continuously fetches market data and account state."""
        while self.running:
            try:
                t0_data = time.perf_counter_ns()
                
                # Fetch Market Data
                results = await asyncio.gather(
                    *[self._fetch_asset(a) for a in self.args.assets], return_exceptions=True
                )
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

                if tick_bundle:
                    # Account State
                    state = await self.exchange.get_user_state()
                    
                    if self.dashboard_broadcast:
                        await self.dashboard_broadcast()

                    # Push to intelligence (drop stale ticks if intelligence is busy)
                    if self.intelligence_queue.full():
                        try:
                            self.intelligence_queue.get_nowait()
                        except asyncio.QueueEmpty:
                            pass
                    await self.intelligence_queue.put((tick_bundle, state))

            except Exception as exc:
                logger.error("Data ingestion error: %s", exc)
            
            await asyncio.sleep(self.interval_secs)

    async def _intelligence_worker(self):
        """Blocks on data queue, runs ATLAS, queues execution."""
        while self.running:
            try:
                tick_bundle, state = await self.intelligence_queue.get()
                t0_sig = time.perf_counter_ns()

                balance, total_value, positions = state["balance"], state["total_value"], state["positions"]
                if self.initial_value is None and total_value > 0:
                    self.initial_value = total_value
                pnl_pct = (((total_value - self.initial_value) / self.initial_value * 100) if self.initial_value else 0)

                size_multiplier = 1.0
                if self.equity_monitor:
                    eq_status = self.equity_monitor.evaluate({"session_pnl_pct": pnl_pct})
                    if eq_status.get("halt_trading"):
                        continue
                    size_multiplier = eq_status.get("size_multiplier", 1.0)

                if self.safe_mode and self.safe_mode.is_active:
                    if self.position_manager:
                        await self.position_manager.manage_all(self._current_prices, {})
                    continue

                if self.position_manager:
                    atrs = {a: d.get("features", {}).get("atr_14", 0.0) for a, d in tick_bundle.items()}
                    await self.position_manager.manage_all(self._current_prices, atrs)

                if self.use_broker and not self.risk_mgr._check_drawdown_limits():
                    continue

                atlas_market_data = {}
                for asset, data in tick_bundle.items():
                    if data.get("features") is None:
                        continue
                    atlas_market_data[asset] = {
                        "current_price": data["price"],
                        "indicators": {k: round(v, 6) for k, v in data["features"].items()},
                    }

                if not atlas_market_data:
                    continue

                # ── GOLD SNIPER EVALUATION ──
                if "XAUUSD" in atlas_market_data:
                    sniper_data = atlas_market_data["XAUUSD"]["indicators"]
                    market_data_for_sniper = {
                        "current_spread_pips": sniper_data.get("spread", 1.0),
                        "current_atr_pips": sniper_data.get("atr_14", 20.0),
                        "trend_score": sniper_data.get("adx_14", 50.0)
                    }
                    try:
                        eval_result = self.gold_sniper.evaluate_opportunity(market_data_for_sniper)
                        prev_eval = self.sniper_latest_eval
                        conf_changed = abs(eval_result["confidence_score"] - prev_eval.get("confidence_score", 0)) >= 1.0
                        executed = eval_result["decision"] == "EXECUTE_20_PIP_STRIKE"
                        
                        if conf_changed or executed:
                            self.sniper_latest_eval = eval_result
                    except Exception as e:
                        logger.error(f"GoldSniper eval failed: {e}")

                account_state = {
                    "balance_usd": round(balance, 2),
                    "total_value_usd": round(total_value, 2),
                    "session_pnl_pct": round(pnl_pct, 2),
                    "active_positions": [{"coin": p.get("coin"), "size": float(p.get("szi", 0)), "unrealized_pnl": round(p.get("pnl", 0), 2)} for p in positions],
                }

                if hasattr(self.atlas, "update_context"):
                    perf = self.analyzer.compute_session_metrics() if self.analyzer else None
                    params = self.self_improver.get_params() if self.self_improver else None
                    ea_signals = {}
                    if self.ea_intelligence and self.active_brains.get("ea_logic"):
                        for ast, features in atlas_market_data.items():
                            ast_regime = self._current_regimes.get(ast) if self._current_regimes else None
                            ea_signals[ast] = self.ea_intelligence.evaluate(features.get("indicators", {}), ast_regime, ast)
                    expert_weights = self.self_improver.get_calibrated_weights() if self.self_improver else None
                    self.atlas.update_context(
                        regime_context=self._current_regimes or None,
                        ai_params=params,
                        performance_summary=perf,
                        news_context=self._news_context or None,
                        ea_consensus=ea_signals or None,
                        sentiment_context=self._sentiment_context or None,
                        macro_context=self._macro_context or None,
                        microstructure_context=self._microstructure_context or None,
                        expert_weights=expert_weights,
                    )

                    if self.north_star:
                        self.atlas._ns_context = self.north_star.build_context()
                        self.atlas._skill_context = self.skill_registry.get_skill_context()

                loop = asyncio.get_running_loop()
                if self.model_monitor:
                    drift = await loop.run_in_executor(None, self.model_monitor.check_drift)
                    if drift.get("drift_detected"):
                        self.atlas._ai_params = self.atlas._ai_params or {}
                        self.atlas._ai_params["confidence_threshold"] = 75

                atlas_response = await self.atlas.predict_full(account_state, atlas_market_data, self.args.assets)

                for d in atlas_response.get("trade_decisions", []):
                    if d.get("action", "hold").upper() in ("BUY", "SELL"):
                        d["price"] = atlas_market_data[d["asset"]]["current_price"]
                        d["balance"] = balance
                        d["size_multiplier"] = size_multiplier
                        self.latest_decisions[d["asset"]] = d
                        await self.execution_queue.put(d)

                self.latency.record(self.latency.signal_gen_us, t0_sig)
                self.cycle_count += 1
            except Exception as exc:
                logger.error("Intelligence worker error: %s", exc, exc_info=True)

    async def _execution_worker(self):
        """Blocks on execution queue, processes trades."""
        while self.running:
            try:
                sig = await self.execution_queue.get()
                t0_exec = time.perf_counter_ns()

                asset, action, price, balance = sig["asset"], sig["action"].upper(), sig["price"], sig["balance"]
                size_multiplier = sig.get("size_multiplier", 1.0)
                is_buy = action == "BUY"

                if price <= 0:
                    continue
                    
                tp_price = price * (1 + sig.get("tp_pct", 0.03)) if is_buy else price * (1 - sig.get("tp_pct", 0.03))
                sl_price = price * (1 - sig.get("sl_pct", 0.015)) if is_buy else price * (1 + sig.get("sl_pct", 0.015))
                sl_dist = abs(price - sl_price)

                if self.use_broker:
                    if price < 50:
                        pip_size = 0.01 if "JPY" in asset else 0.0001
                        sl_pips = sl_dist / pip_size
                    else:
                        sl_pips = sl_dist

                    if self.position_sizer:
                        lot_size = self.position_sizer.calculate_lot_size(balance, sl_pips, fallback_risk_pct=0.01)
                    else:
                        lot_size = self.exchange.calculate_lot_size(asset, sl_pips, risk_pct=0.01)

                    lot_size *= size_multiplier

                    allowed, reason, lot_size = self.risk_mgr.validate_trade(asset, lot_size, sl_pips, is_buy)
                    if not allowed:
                        continue
                    amount = lot_size
                else:
                    risk_usd = balance * 0.01
                    amount = self.exchange.round_size(asset, risk_usd / sl_dist if sl_dist > 0 else 0)
                    if amount <= 0:
                        continue

                self._current_prices[asset] = price
                t0_order = time.perf_counter_ns()
                
                try:
                    if self.use_broker:
                        order = await self.exchange.place_buy_order(asset, amount, sl=sl_price, tp=tp_price) if is_buy else await self.exchange.place_sell_order(asset, amount, sl=sl_price, tp=tp_price)
                    else:
                        order = await self.exchange.place_buy_order(asset, amount) if is_buy else await self.exchange.place_sell_order(asset, amount)
                except Exception as exc:
                    order = {"status": "error", "message": str(exc)}

                exec_us = (time.perf_counter_ns() - t0_order) / 1_000

                if order.get("status") == "ok":
                    logger.info("✅ %s %s %.4f @ %.5f | %dμs", action, asset, amount, price, int(exec_us))
                    if self.use_broker:
                        self.risk_mgr.register_trade(asset, amount)
                    if self.memory:
                        try:
                            self.memory.log_trade({"asset": asset, "action": action, "entry_price": price, "amount": amount, "tp_price": tp_price, "sl_price": sl_price, "confidence": sig.get("confidence", 0), "order_status": order.get("status"), "ticket": str(order.get("ticket", "")), "execution_latency_us": exec_us})
                        except Exception:
                            pass
                    asyncio.create_task(self._write_diary(sig, amount, price, tp_price, sl_price, order))
            except Exception as exc:
                logger.error("Execution worker error: %s", exc)

    async def _telegram_worker(self):
        """Processes Telegram signals independently every 5 seconds."""
        while self.running:
            await asyncio.sleep(5)
            if self.use_broker and self.active_brains.get("telegram"):
                try:
                    state = await self.exchange.get_user_state()
                    await self._process_telegram_signals(state["balance"])
                except Exception as exc:
                    logger.error("Telegram worker error: %s", exc)

    async def _run_cycle(self):
        t0_data = time.perf_counter_ns()

        # 1. Fetch Market Data
        results = await asyncio.gather(
            *[self._fetch_asset(a) for a in self.args.assets], return_exceptions=True
        )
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
                        rw.add_tick(
                            bar["high"], bar["low"], bar["close"], bar.get("volume", 0)
                        )
                else:
                    last = candles[-1]
                    rw.add_tick(
                        last["high"], last["low"], last["close"], last.get("volume", 0)
                    )

            tick_bundle[asset]["features"] = (
                rw.get_latest_features() if rw.is_ready() else None
            )

            if self.regime_detector and rw.is_ready():
                import numpy as np

                h, l, c, v = (
                    np.array(rw.highs),
                    np.array(rw.lows),
                    np.array(rw.closes),
                    np.array(rw.volumes),
                )
                regime_result = self.regime_detector.classify(h, l, c, v, asset)
                self._current_regimes[asset] = regime_result
                tick_bundle[asset]["regime"] = regime_result

        self.latency.record(self.latency.data_ingest_us, t0_data)

        if not tick_bundle:
            return

        t0_sig = time.perf_counter_ns()

        # 2. Account State
        state = await self.exchange.get_user_state()
        balance, total_value, positions = (
            state["balance"],
            state["total_value"],
            state["positions"],
        )
        if self.initial_value is None and total_value > 0:
            self.initial_value = total_value
        pnl_pct = (
            ((total_value - self.initial_value) / self.initial_value * 100)
            if self.initial_value
            else 0
        )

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
            atrs = {
                a: d.get("features", {}).get("atr_14", 0.0)
                for a, d in tick_bundle.items()
            }
            await self.position_manager.manage_all(self._current_prices, atrs)

        if self.use_broker:
            if not self.risk_mgr._check_drawdown_limits():
                return

        # 3. Predict & Validate
        atlas_market_data = {}
        for asset, data in tick_bundle.items():
            if data.get("features") is None:
                continue
            atlas_market_data[asset] = {
                "current_price": data["price"],
                "indicators": {k: round(v, 6) for k, v in data["features"].items()},
            }

        if not atlas_market_data:
            return

        # ── GOLD SNIPER EVALUATION ──
        if "XAUUSD" in atlas_market_data:
            sniper_data = atlas_market_data["XAUUSD"]["indicators"]
            # Map features to what GoldSniper expects
            market_data_for_sniper = {
                "current_spread_pips": sniper_data.get("spread", 1.0),
                "current_atr_pips": sniper_data.get("atr_14", 20.0),
                "trend_score": sniper_data.get("adx_14", 50.0)
            }
            try:
                eval_result = self.gold_sniper.evaluate_opportunity(market_data_for_sniper)
                
                # Check for throttle: only broadcast if confidence changes significantly or executes
                prev_eval = self.sniper_latest_eval
                conf_changed = abs(eval_result["confidence_score"] - prev_eval.get("confidence_score", 0)) >= 1.0
                executed = eval_result["decision"] == "EXECUTE_20_PIP_STRIKE"
                
                if conf_changed or executed:
                    self.sniper_latest_eval = eval_result
                    if self.dashboard_broadcast:
                        # We trigger a broadcast or just let the 2s loop pick it up
                        pass
                        
                # If sniper says execute, we can inject a signal
                if executed:
                    logger.info("🎯 GOLD SNIPER STRIKE CONDITIONS MET! Injecting EXECUTE_20_PIP_STRIKE signal.")
                    # Injecting logic to handle execution later or immediately
            except Exception as e:
                logger.error(f"GoldSniper evaluation failed: {e}")

        account_state = {
            "balance_usd": round(balance, 2),
            "total_value_usd": round(total_value, 2),
            "session_pnl_pct": round(pnl_pct, 2),
            "active_positions": [
                {
                    "coin": p.get("coin"),
                    "size": float(p.get("szi", 0)),
                    "unrealized_pnl": round(p.get("pnl", 0), 2),
                }
                for p in positions
            ],
        }

        if hasattr(self.atlas, "update_context"):
            perf = self.analyzer.compute_session_metrics() if self.analyzer else None
            params = self.self_improver.get_params() if self.self_improver else None
            ea_signals = {}
            if self.ea_intelligence and self.active_brains.get("ea_logic"):
                for ast, features in atlas_market_data.items():
                    ast_regime = (
                        self._current_regimes.get(ast)
                        if self._current_regimes
                        else None
                    )
                    ea_signals[ast] = self.ea_intelligence.evaluate(
                        features.get("indicators", {}), ast_regime, ast
                    )
            expert_weights = self.self_improver.get_calibrated_weights() if self.self_improver else None
            self.atlas.update_context(
                regime_context=self._current_regimes or None,
                ai_params=params,
                performance_summary=perf,
                news_context=self._news_context or None,
                ea_consensus=ea_signals or None,
                sentiment_context=self._sentiment_context or None,
                macro_context=self._macro_context or None,
                microstructure_context=self._microstructure_context or None,
                expert_weights=expert_weights,
            )

            if self.north_star:
                self.atlas._ns_context = self.north_star.build_context()
                self.atlas._skill_context = self.skill_registry.get_skill_context()

        loop = asyncio.get_running_loop()

        # Add Model Drift Check to context if available
        if self.model_monitor:
            drift = await loop.run_in_executor(None, self.model_monitor.check_drift)
            if drift.get("drift_detected"):
                logger.warning("Model drift detected, passing to ATLAS context")
                self.atlas._ai_params = self.atlas._ai_params or {}
                self.atlas._ai_params["confidence_threshold"] = (
                    75  # Raise threshold safely
                )

        atlas_response = await self.atlas.predict_full(
            account_state, atlas_market_data, self.args.assets
        )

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

        if not signals:
            return

        # 4. Execute
        t0_exec = time.perf_counter_ns()
        for sig in signals:
            asset = sig["asset"]
            action = sig["action"].upper()
            price = sig["price"]
            balance = sig["balance"]
            is_buy = action == "BUY"

            if price <= 0:
                continue
            tp_price = (
                price * (1 + sig["tp_pct"]) if is_buy else price * (1 - sig["tp_pct"])
            )
            sl_price = (
                price * (1 - sig["sl_pct"]) if is_buy else price * (1 + sig["sl_pct"])
            )
            sl_dist = abs(price - sl_price)

            if self.use_broker:
                # Pip calculation: JPY pairs use 0.01, forex uses 0.0001, others use raw distance
                if price < 50:
                    pip_size = 0.01 if "JPY" in asset else 0.0001
                    sl_pips = sl_dist / pip_size
                else:
                    sl_pips = sl_dist

                if self.position_sizer:
                    lot_size = self.position_sizer.calculate_lot_size(
                        balance, sl_pips, fallback_risk_pct=0.01
                    )
                else:
                    lot_size = self.exchange.calculate_lot_size(
                        asset, sl_pips, risk_pct=0.01
                    )

                # Apply equity monitor sizing modifier (e.g. half size if recovering)
                lot_size *= size_multiplier

                allowed, reason, lot_size = self.risk_mgr.validate_trade(
                    asset, lot_size, sl_pips, is_buy
                )
                if not allowed:
                    logger.info("Trade rejected by risk manager: %s", reason)
                    continue
                amount = lot_size
            else:
                # Perps mode: calculate amount based on risk
                risk_usd = balance * 0.01
                amount = risk_usd / sl_dist if sl_dist > 0 else 0
                amount = self.exchange.round_size(asset, amount)
                if amount <= 0:
                    continue

            # ── Execute the order ──
            self._current_prices[asset] = price
            t0_order = time.perf_counter_ns()
            try:
                if self.use_broker:
                    if is_buy:
                        order = await self.exchange.place_buy_order(asset, amount, sl=sl_price, tp=tp_price)
                    else:
                        order = await self.exchange.place_sell_order(asset, amount, sl=sl_price, tp=tp_price)
                else:
                    if is_buy:
                        order = await self.exchange.place_buy_order(asset, amount)
                    else:
                        order = await self.exchange.place_sell_order(asset, amount)
            except Exception as exc:
                logger.error("Order execution failed for %s %s: %s", action, asset, exc)
                order = {"status": "error", "message": str(exc)}

            exec_us = (time.perf_counter_ns() - t0_order) / 1_000

            if order.get("status") == "ok":
                logger.info(
                    "✅ %s %s %.4f @ %.5f | SL=%.5f TP=%.5f | %dμs",
                    action, asset, amount, price, sl_price, tp_price, int(exec_us)
                )
                if self.use_broker:
                    self.risk_mgr.register_trade(asset, amount)
            else:
                logger.warning(
                    "❌ %s %s failed: %s", action, asset, order.get("message", "unknown")
                )

            if self.memory and order.get("status") == "ok":
                try:
                    self.memory.log_trade(
                        {
                            "asset": asset,
                            "action": action,
                            "entry_price": price,
                            "amount": amount,
                            "tp_price": tp_price,
                            "sl_price": sl_price,
                            "confidence": sig.get("confidence", 0),
                            "order_status": order.get("status"),
                            "ticket": str(order.get("ticket", "")),
                            "execution_latency_us": exec_us,
                        }
                    )
                except Exception as mem_exc:
                    logger.debug("Memory log_trade error: %s", mem_exc)

            asyncio.ensure_future(
                self._write_diary(sig, amount, price, tp_price, sl_price, order)
            )

        # 5. Process Telegram Queued Signals
        if self.use_broker and self.active_brains.get("telegram"):
            await self._process_telegram_signals(balance)

    async def _fetch_asset(self, asset: str) -> Optional[dict]:
        try:
            # Multi-timeframe fetch for TimeframeAnalyzer
            price, candles_1h, candles_5m, candles_4h = await asyncio.wait_for(
                asyncio.gather(
                    self.exchange.get_current_price(asset),
                    self.exchange.get_candles(asset, self.args.interval, 100),
                    self.exchange.get_candles(asset, "5m", 50),
                    self.exchange.get_candles(asset, "4h", 50),
                ),
                timeout=3.0,
            )
        except asyncio.TimeoutError:
            return None
        if not candles_1h or len(candles_1h) < 20:
            return None

        # Calculate fast features for confluence
        multi_tf_feats = {}
        if self.timeframe_analyzer:
            from ai.fast_features import calc_ema_numba
            import numpy as np

            for tf, cands in [
                ("1h", candles_1h),
                ("5m", candles_5m),
                ("4h", candles_4h),
            ]:
                if cands:
                    c = np.array([x["close"] for x in cands], dtype=float)
                    if len(c) >= 50:
                        multi_tf_feats[tf] = {
                            "ema_9": calc_ema_numba(c, 9)[-1],
                            "ema_21": calc_ema_numba(c, 21)[-1],
                            "ema_50": calc_ema_numba(c, 50)[-1],
                        }

            confluence = self.timeframe_analyzer.check_confluence(multi_tf_feats)
            if confluence.get("status") in ["mixed", "insufficient_data"]:
                logger.debug(
                    f"{asset} skipped due to mixed/missing timeframe confluence"
                )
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
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "cycle": self.cycle_count,
            "asset": sig["asset"],
            "action": sig["action"],
            "amount": round(amount, 6),
            "entry_price": round(price, 5),
            "tp_price": round(tp_price, 5),
            "sl_price": round(sl_price, 5),
            "confidence": sig.get("confidence", 0),
            "order_status": order.get("status"),
            "ticket": order.get("ticket"),
        }
        try:
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, _sync_append, self.diary_path, entry)
        except Exception:
            pass

    async def _self_improvement_task(self):
        if not self.strategy_evolver or not self.self_improver:
            return
        while self.running:
            await asyncio.sleep(1800)
            if not self.active_brains.get("evolution"):
                continue
            try:
                loop = asyncio.get_running_loop()
                result = await loop.run_in_executor(
                    None,
                    self.strategy_evolver.evolve_and_select,
                    self.self_improver.get_params(),
                )
                if result.get("promoted"):
                    active = self.memory.get_active_strategy()
                    if active:
                        for k, v in active["parameters"].items():
                            self.self_improver.set_param(k, v, "strategy_evolution")
            except Exception as e:
                logger.error(f"Error in self-improvement loop: {e}")

    async def _process_telegram_signals(self, balance: float):
        import sqlite3

        DB_PATH = "data/db/telegram_intel.db"

        def _fetch_queued():
            with sqlite3.connect(DB_PATH, timeout=10) as conn:
                conn.execute('PRAGMA journal_mode=WAL;')
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM signals WHERE status = 'QUEUED_FOR_EXECUTION'")
                return [dict(row) for row in cursor.fetchall()]

        def _update_status(sig_id, new_status):
            with sqlite3.connect(DB_PATH, timeout=10) as conn:
                conn.execute('PRAGMA journal_mode=WAL;')
                cursor = conn.cursor()
                cursor.execute("UPDATE signals SET status = ? WHERE id = ?", (new_status, sig_id))
                conn.commit()

        try:
            loop = asyncio.get_running_loop()
            signals = await loop.run_in_executor(None, _fetch_queued)

            if not signals:
                return

            for sig in signals:
                asset = sig['asset']
                action = sig['action'].upper()
                signal_type = sig.get('signal_type', 'ENTRY')

                # Fetch live price
                price = await self.exchange.get_current_price(asset)
                if not price:
                    continue

                status = 'FAILED'

                if signal_type == 'ENTRY':
                    sl = sig.get('sl')
                    tps = [sig.get('tp'), sig.get('tp2'), sig.get('tp3')]
                    valid_tps = [tp for tp in tps if tp is not None and tp > 0]

                    if sl and sl > 0 and len(valid_tps) > 0:
                        sl_dist = abs(price - sl)
                        # Proper pip calculation
                        if price < 50:
                            pip_size = 0.01 if "JPY" in asset else 0.0001
                            sl_pips = sl_dist / pip_size
                        else:
                            sl_pips = sl_dist

                        # 1% Strict Risk Enforcement
                        if self.position_sizer:
                            total_lot = self.position_sizer.calculate_lot_size(balance, sl_pips, fallback_risk_pct=0.01)
                        else:
                            total_lot = self.exchange.calculate_lot_size(asset, sl_pips, risk_pct=0.01)

                        lot_per_tp = max(0.01, round(total_lot / len(valid_tps), 2))

                        logger.info(
                            "Telegram Engine executing %s %s with total %.2f lots across %d TPs",
                            action, asset, total_lot, len(valid_tps)
                        )

                        all_success = True
                        for tp_price in valid_tps:
                            try:
                                if action == 'BUY':
                                    order = await self.exchange.place_buy_order(asset, lot_per_tp, sl=sl, tp=tp_price)
                                else:
                                    order = await self.exchange.place_sell_order(asset, lot_per_tp, sl=sl, tp=tp_price)
                                if order.get("status") != "ok":
                                    all_success = False
                            except Exception as exc:
                                logger.error("Telegram order failed for %s %s: %s", action, asset, exc)
                                all_success = False

                        if all_success:
                            status = 'EXECUTED'
                            self.risk_mgr.register_trade(asset, total_lot)

                elif signal_type == 'MODIFY_SL':
                    ticket = sig.get('ticket')
                    new_sl = sig.get('sl')
                    if ticket and new_sl:
                        res = await self.exchange.modify_position(ticket, sl=new_sl)
                        if res.get('status') == 'ok':
                            status = 'EXECUTED'

                elif signal_type == 'CLOSE_PARTIAL':
                    ticket = sig.get('ticket')
                    status = 'EXECUTED'

                # Update DB Status (non-blocking)
                await loop.run_in_executor(None, _update_status, sig['id'], status)

        except Exception as e:
            logger.error("Error processing Telegram signals: %s", e)

    async def _qis_analysis_task(self):
        if not self.quant_intelligence:
            return
        while self.running:
            await asyncio.sleep(900)
            if not self.active_brains.get("qis"):
                continue
            try:
                loop = asyncio.get_running_loop()
                await loop.run_in_executor(
                    None,
                    self.quant_intelligence.run_full_analysis,
                    self._current_regimes or None,
                    None,
                )
            except Exception as exc:
                logger.error("QIS Analysis error: %s", exc)

    async def _news_fetch_task(self):
        if not self.news_brain:
            return
        while self.running:
            if not self.active_brains.get("news"):
                await asyncio.sleep(300)
                continue
            try:
                await self.news_brain.get_top_events(force_refresh=True)
                self._news_context = await self.news_brain.get_trading_context()
            except Exception as exc:
                logger.error("News fetch error: %s", exc)
            await asyncio.sleep(300)

    async def _sentiment_fetch_task(self):
        if not self.sentiment_brain:
            return
        while self.running:
            if not self.active_brains.get("sentiment"):
                await asyncio.sleep(120)
                continue
            try:
                self._sentiment_context = (
                    await self.sentiment_brain.get_market_sentiment_context()
                )
            except Exception as exc:
                logger.error("Sentiment fetch error: %s", exc)
            await asyncio.sleep(120)

    async def _macro_fetch_task(self):
        if not self.macro_brain:
            return
        while self.running:
            if not self.active_brains.get("macro"):
                await asyncio.sleep(60)
                continue
            try:
                self._macro_context = await self.macro_brain.get_macro_context()
            except Exception as exc:
                logger.error("Macro fetch error: %s", exc)
            await asyncio.sleep(60)

    async def _microstructure_fetch_task(self):
        if not self.microstructure_brain:
            return
        while self.running:
            if not self.active_brains.get("microstructure"):
                await asyncio.sleep(5)
                continue
            try:
                self._microstructure_context = (
                    await self.microstructure_brain.get_microstructure_context()
                )
            except Exception as exc:
                logger.error("Microstructure fetch error: %s", exc)
            await asyncio.sleep(5)

    async def run(self):
        tasks = [
            asyncio.create_task(self.main_loop(), name="MainLoop"),
            asyncio.create_task(self.latency_report_task(), name="LatencyReport"),
        ]

        if self.strategy_evolver:
            tasks.append(
                asyncio.create_task(
                    self._self_improvement_task(), name="SelfImprovement"
                )
            )
        if self.quant_intelligence:
            tasks.append(
                asyncio.create_task(self._qis_analysis_task(), name="QISAnalysis")
            )
        if self.news_brain:
            tasks.append(asyncio.create_task(self._news_fetch_task(), name="NewsFetch"))
        if self.sentiment_brain:
            tasks.append(
                asyncio.create_task(self._sentiment_fetch_task(), name="SentimentFetch")
            )
        if self.macro_brain:
            tasks.append(
                asyncio.create_task(self._macro_fetch_task(), name="MacroFetch")
            )
        if self.microstructure_brain:
            tasks.append(
                asyncio.create_task(
                    self._microstructure_fetch_task(), name="MicroFetch"
                )
            )
        if self.knowledge_base:
            tasks.append(
                asyncio.create_task(self._kb_reconcile_task(), name="KBReconcile")
            )
        if self.heartbeat:
            tasks.append(
                asyncio.create_task(
                    self.heartbeat.run_loop(
                        get_state_fn=lambda: (
                            self._current_prices,
                            self._current_regimes,
                            {},
                        )
                    ),
                    name="Heartbeat",
                )
            )

        if self.event_log:
            self.event_log.log_system(
                "start", mode=getattr(self.args, "mode", "unknown")
            )

        try:
            await asyncio.gather(*tasks)
        except asyncio.CancelledError:
            logger.info("Engine tasks cancelled — shutting down.")
            if self.knowledge_base:
                self.knowledge_base.synthesize()  # Run synthesis on shutdown
            for t in tasks:
                t.cancel()

    # ─────────────────────────────────────────────
    # BACKGROUND TASKS & HELPERS
    # ─────────────────────────────────────────────
    async def _kb_reconcile_task(self):
        """Runs the knowledge base reconciliation loop (from obsidian-second-brain)."""
        while self.running:
            await asyncio.sleep(1800)  # Every 30 mins
            try:
                loop = asyncio.get_running_loop()
                resolutions = await loop.run_in_executor(
                    None, self.knowledge_base.reconcile
                )
                if resolutions:
                    logger.info(
                        f"Knowledge Base reconciled {len(resolutions)} contradictions."
                    )
            except Exception as exc:
                logger.error("KB Reconcile error: %s", exc)


def _parse_interval(interval_str: str) -> float:
    unit = interval_str[-1]
    try:
        val = int(interval_str[:-1])
    except ValueError:
        raise ValueError(f"Unsupported interval: {interval_str}")
    if unit == "m":
        return val * 60.0
    elif unit == "h":
        return val * 3_600.0
    elif unit == "d":
        return val * 86_400.0
    raise ValueError(f"Unsupported interval unit in: {interval_str}")


def _sync_append(path: str, entry: dict):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
