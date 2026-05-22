"""
core/engine.py — AI Bravo High-Performance Event Engine

Architecture:
  ┌─────────────────┐    asyncio.Queue    ┌───────────────────┐    asyncio.Queue    ┌─────────────────┐
  │ DataIngestion   │ ── market_data ───> │ SignalGeneration  │ ── signal_queue ──> │ ExecutionTask   │
  │ Task            │                     │ Task (ATLAS + ML) │                     │ (Risk + Order)  │
  └─────────────────┘                     └───────────────────┘                     └─────────────────┘

No blocking calls, no Pandas in the hot path.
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
    Central orchestrator for all async tasks.
    Launches three concurrent tasks and wires them via asyncio.Queue.

    AI Intelligence Pipeline:
      DataIngest → RegimeDetect → SignalGen → ConfidenceScore → Execute → Analyze → SelfImprove
    """

    QUEUE_MAXSIZE = 128  # Back-pressure cap

    def __init__(self, exchange, atlas, ensemble, risk_mgr, args,
                 memory=None, analyzer=None, regime_detector=None,
                 confidence_scorer=None, exec_optimizer=None,
                 self_improver=None, strategy_evolver=None,
                 quant_intelligence=None, news_brain=None,
                 event_log=None, guard_pipeline=None, heartbeat=None,
                 ea_intelligence=None, signal_engine=None,
                 safe_mode=None, position_manager=None,
                 sentiment_brain=None, macro_brain=None, microstructure_brain=None):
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
        self.guard_pipeline     = guard_pipeline
        self.heartbeat          = heartbeat
        self.ea_intelligence    = ea_intelligence
        self.signal_engine      = signal_engine
        self.safe_mode          = safe_mode
        self.position_manager   = position_manager
        self.sentiment_brain    = sentiment_brain
        self.macro_brain        = macro_brain
        self.microstructure_brain = microstructure_brain

        # Cached news context (refreshed by _news_fetch_task)
        self._news_context: str = ""
        # Cached prices for heartbeat
        self._current_prices: dict = {}

        # Per-asset regime cache (updated each cycle)
        self._current_regimes: dict = {}

        # ── Dynamic Brain Toggles ──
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

        # Inter-task queues
        self.market_data_queue: asyncio.Queue = asyncio.Queue(maxsize=self.QUEUE_MAXSIZE)
        self.signal_queue:      asyncio.Queue = asyncio.Queue(maxsize=self.QUEUE_MAXSIZE)

        # Latency benchmarking
        self.latency = LatencyTracker()

        # Shared state (read by dashboard)
        self.running:       bool  = True
        self.cycle_count:   int   = 0
        self.initial_value: Optional[float] = None
        self.latest_decisions: dict = {}

        # Pre-compute static risk limits (avoid hot-path dict lookups)
        self._daily_loss_limit = risk_mgr.rules.get("daily_loss_limit_pct") if risk_mgr else None
        self._max_drawdown     = risk_mgr.rules.get("max_drawdown_pct")     if risk_mgr else None

        # Per-asset RollingWindows — populated on first tick
        self._rolling_windows: dict = {}

        # Diary paths
        self.diary_path     = "diary.jsonl"
        self.decisions_path = "decisions.jsonl"

    def toggle_brain(self, brain_name: str, state: bool):
        """Dynamically enable or disable an AI Brain subsystem at runtime."""
        if brain_name in self.active_brains:
            self.active_brains[brain_name] = state
            logger.info(f"🧠 Brain {brain_name} state updated to: {state}")
        else:
            logger.warning(f"⚠️  Brain {brain_name} not found.")

    # ── Public Control ──────────────────────────────────────────────
    def stop(self):
        self.running = False
        logger.info("🛑 EventEngine stop requested.")

    def resume(self):
        self.running = True
        logger.info("▶ EventEngine resumed.")

    # ─────────────────────────────────────────
    # TASK 1: DATA INGESTION
    # ─────────────────────────────────────────
    async def data_ingestion_task(self):
        """
        Fast async loop that fetches market data for all assets
        and pushes raw OHLCV into the market_data_queue.
        """
        from ai.fast_features import RollingWindow

        interval_secs = _parse_interval(self.args.interval)
        logger.info("📡 DataIngestionTask started | assets=%s | interval=%s",
                    self.args.assets, self.args.interval)

        # Pre-warm rolling windows
        for asset in self.args.assets:
            self._rolling_windows.setdefault(asset, RollingWindow(maxlen=100))

        while self.running:
            t0 = time.perf_counter_ns()
            try:
                results = await asyncio.gather(
                    *[self._fetch_asset(a) for a in self.args.assets],
                    return_exceptions=True,
                )

                tick_bundle: dict = {}
                for asset, result in zip(self.args.assets, results):
                    if isinstance(result, Exception):
                        logger.debug("Data skip %s: %s", asset, result)
                        continue
                    if not result:
                        continue

                    tick_bundle[asset] = result
                    rw = self._rolling_windows[asset]
                    candles = result.get("candles", [])
                    if candles:
                        # Bulk-load candles into rolling window if it's not yet ready
                        if not rw.is_ready() and len(candles) > 1:
                            for bar in candles:
                                rw.add_tick(bar["high"], bar["low"], bar["close"],
                                            bar.get("volume", 0))
                            logger.info("📊 %s: Pre-warmed %d candles → RollingWindow ready=%s",
                                        asset, len(candles), rw.is_ready())
                        else:
                            last = candles[-1]
                            rw.add_tick(last["high"], last["low"], last["close"],
                                        last.get("volume", 0))

                    tick_bundle[asset]["features"] = (
                        rw.get_latest_features() if rw.is_ready() else None
                    )

                    # ── Regime Detection (Numba — fast, no blocking) ──
                    if self.regime_detector and rw.is_ready():
                        import numpy as np
                        h = np.array(rw.highs)
                        l = np.array(rw.lows)
                        c = np.array(rw.closes)
                        v = np.array(rw.volumes)
                        regime_result = self.regime_detector.classify(h, l, c, v, asset)
                        self._current_regimes[asset] = regime_result
                        tick_bundle[asset]["regime"] = regime_result

                self.latency.record(self.latency.data_ingest_us, t0)

                if tick_bundle:
                    self._queue_put_nowait(self.market_data_queue, tick_bundle, "market_data")

            except Exception as exc:
                logger.error("DataIngestionTask error: %s", exc, exc_info=True)

            await asyncio.sleep(interval_secs)

    async def _fetch_asset(self, asset: str) -> Optional[dict]:
        """Fetch one asset concurrently. Non-blocking with timeout."""
        try:
            price, candles = await asyncio.wait_for(
                asyncio.gather(
                    self.exchange.get_current_price(asset),
                    self.exchange.get_candles(asset, self.args.interval, 100),
                ),
                timeout=2.0
            )
        except asyncio.TimeoutError:
            logger.warning("⏱️ MT5 timeout fetching %s", asset)
            return None

        if not candles or len(candles) < 20:
            return None
        return {"asset": asset, "price": price, "candles": candles}

    # ─────────────────────────────────────────
    # TASK 2: SIGNAL GENERATION
    # ─────────────────────────────────────────
    async def signal_generation_task(self):
        """
        Consumes market_data_queue, queries ATLAS (CPU-heavy offloaded),
        emits trade signals to signal_queue.
        """
        logger.info("🧠 SignalGenerationTask started")

        while self.running:
            try:
                tick_bundle = await asyncio.wait_for(
                    self.market_data_queue.get(), timeout=2.0
                )
            except asyncio.TimeoutError:
                continue

            t0 = time.perf_counter_ns()
            try:
                state       = await self.exchange.get_user_state()
                balance     = state["balance"]
                total_value = state["total_value"]
                positions   = state["positions"]

                if self.initial_value is None and total_value > 0:
                    self.initial_value = total_value

                pnl_pct = (
                    (total_value - self.initial_value) / self.initial_value * 100
                    if self.initial_value else 0
                )

                # ── Safe Mode Check ──
                if self.safe_mode and self.safe_mode.is_active:
                    logger.critical("Safe mode active: %s — managing positions only.", self.safe_mode._reason)
                    if self.position_manager:
                        await self.position_manager.manage_all(self._current_prices, {})
                    self.market_data_queue.task_done()
                    continue

                # ── Position Management ──
                if self.position_manager:
                    # Collect ATRs for trailing stop logic
                    atrs = {a: d.get("features", {}).get("atr_14", 0.0) for a, d in tick_bundle.items()}
                    await self.position_manager.manage_all(self._current_prices, atrs)

                # ── Prop-firm risk check ──
                if self.is_mt5:
                    risk_status = await self.risk_mgr.check_and_enforce()
                    if "HALT" in risk_status or "BLOWN" in risk_status:
                        logger.critical("Risk halt: %s — skipping cycle.", risk_status)
                        self.market_data_queue.task_done()
                        continue

                # ── Build ATLAS market context (Numba-computed features only) ──
                atlas_market_data: dict = {}
                for asset, data in tick_bundle.items():
                    feats = data.get("features")
                    if feats is None:
                        continue
                    atlas_market_data[asset] = {
                        "current_price": data["price"],
                        "indicators":    {k: round(v, 6) for k, v in feats.items()},
                    }

                if not atlas_market_data:
                    self.market_data_queue.task_done()
                    continue

                account_state = {
                    "balance_usd":       round(balance, 2),
                    "total_value_usd":   round(total_value, 2),
                    "session_pnl_pct":   round(pnl_pct, 2),
                    "active_positions":  [
                        {
                            "coin":            p.get("coin"),
                            "size":            float(p.get("szi", 0)),
                            "unrealized_pnl":  round(p.get("pnl", 0), 2),
                        }
                        for p in positions
                    ],
                }

                # ── Feed intelligence context into ATLAS ──
                if hasattr(self.atlas, 'update_context'):
                    perf = None
                    if self.analyzer:
                        try:
                            perf = self.analyzer.compute_session_metrics()
                        except Exception:
                            pass
                    params = None
                    if self.self_improver:
                        try:
                            params = self.self_improver.get_params()
                        except Exception:
                            pass
                    
                    ea_signals = {}
<<<<<<< Updated upstream
                    if self.ea_intelligence and self.active_brains.get('ea_logic'):
                        for ast, features in atlas_market_data.items():
                            ast_regime = self._current_regimes.get(ast) if self._current_regimes else None
                            ea_signals[ast] = self.ea_intelligence.evaluate(
                                features.get("indicators", {}), ast_regime, ast
                            )

=======
                    if self.ea_intelligence:
                        for ast, features in atlas_market_data.items():
                            ast_regime = self._current_regimes.get(ast) if self._current_regimes else None
                            ea_signals[ast] = self.ea_intelligence.evaluate(features, ast_regime, ast)
>>>>>>> Stashed changes
                    self.atlas.update_context(
                        regime_context=self._current_regimes or None,
                        ai_params=params,
                        performance_summary=perf,
                        news_context=self._news_context or None,
                        ea_consensus=ea_signals or None,
                        sentiment_context=self._sentiment_context or None,
                        macro_context=self._macro_context or None,
                        microstructure_context=self._microstructure_context or None,
                    )

                # ── LLM call — offloaded so event loop is never blocked ──
                loop = asyncio.get_running_loop()
                atlas_response = await loop.run_in_executor(
                    None,
                    self.atlas.predict_full,
                    account_state,
                    atlas_market_data,
                    self.args.assets,
                )

                use_atlas = bool(atlas_response.get("trade_decisions"))

                # ── Build signal list ──
                signals: list = []
                for asset in self.args.assets:
                    if asset not in atlas_market_data:
                        continue

                    action     = "HOLD"
                    alloc_pct  = 0.10
                    tp_pct     = 0.03
                    sl_pct     = 0.015
                    confidence = 0
                    rationale  = ""

                    if use_atlas:
                        for d in atlas_response.get("trade_decisions", []):
                            if d.get("asset", "").upper() == asset.upper():
                                action     = d.get("action", "hold").upper()
                                alloc_pct  = min(d.get("allocation_pct", 0.10), 0.15)
                                tp_pct     = d.get("tp_pct", 0.03)
                                sl_pct     = d.get("sl_pct", 0.015)
                                confidence = d.get("confidence", 0)
                                rationale  = d.get("rationale", "")
                                # New multi-dimensional scoring fields
                                trade_score = d.get("trade_score", 0)
                                sub_scores  = d.get("sub_scores", {})
                                edge_type   = d.get("edge_type", "none")
                                edge_desc   = d.get("edge_description", "")
                                bull_case   = d.get("bull_case", {})
                                bear_case   = d.get("bear_case", {})
                                base_case   = d.get("base_case", {})
                                break
                    else:
                        feats = tick_bundle.get(asset, {}).get("features") or {}
                        if feats:
                            action = self.ensemble.predict(feats)
                        rationale = "Ensemble fallback"

                    raw_signal = {
                        "asset":      asset,
                        "action":     action,
                        "price":      atlas_market_data[asset]["current_price"],
                        "atr":        atlas_market_data[asset]["indicators"].get("atr_14", 0.0),
                        "alloc_pct":  alloc_pct,
                        "tp_pct":     tp_pct,
                        "sl_pct":     sl_pct,
                        "confidence": confidence,
                        "rationale":  rationale,
                        "balance":    balance,
                        "source":     "ATLAS" if use_atlas else "Ensemble",
                    }

                    # ── Confidence Scoring & EV Gate ──
                    if self.confidence_scorer and action in ("BUY", "SELL"):
                        regime = self._current_regimes.get(asset)
                        dd = self.risk_mgr and self.risk_mgr.get_risk_dashboard().get("total_drawdown_pct", 0) or 0
                        score = self.confidence_scorer.score_signal(
                            raw_signal, regime=regime, balance=balance, drawdown_pct=dd,
                        )
                        if not score["approved"]:
                            logger.info("⛔ %s %s rejected: %s", action, asset, score["reason"])
                            continue
                        # Apply dynamic sizing
                        raw_signal["alloc_pct"] *= score["position_size_multiplier"]
                        raw_signal["ev"] = score["expected_value"]
                        raw_signal["prob_success"] = score["probability_of_success"]
                        raw_signal["risk_level"] = score["risk_level"]
                        raw_signal["composite_confidence"] = score["confidence"]

                    # ── Regime-based parameter mods ──
                    if self.regime_detector:
                        regime = self._current_regimes.get(asset)
                        if regime:
                            mods = self.regime_detector.get_regime_for_strategy(regime)
                            if mods.get("skip_trade"):
                                logger.info("⛔ %s skipped: %s", asset, mods.get("reason", "regime"))
                                continue
                            raw_signal["tp_pct"] *= mods.get("tp_multiplier", 1.0)
                            raw_signal["sl_pct"] *= mods.get("sl_multiplier", 1.0)
                            raw_signal["regime"] = regime.get("regime", "UNKNOWN")

                    self.latest_decisions[asset] = raw_signal
                    signals.append(raw_signal)

                self.latency.record(self.latency.signal_gen_us, t0)
                self.cycle_count += 1
                logger.info(
                    "Cycle %d | Balance $%.2f | Signals %d | Source %s | SignalLatency %.0fµs",
                    self.cycle_count, balance, len(signals),
                    "ATLAS" if use_atlas else "Ensemble",
                    self.latency.signal_gen_us[-1] if self.latency.signal_gen_us else 0,
                )

                if signals:
                    self._queue_put_nowait(self.signal_queue, signals, "signal")

                self.market_data_queue.task_done()

            except Exception as exc:
                logger.error("SignalGenerationTask error: %s", exc, exc_info=True)
                self._safe_task_done(self.market_data_queue)

    # ─────────────────────────────────────────
    # TASK 3: EXECUTION
    # ─────────────────────────────────────────
    async def execution_task(self):
        """
        Hot path: reads signals and fires orders with minimal latency.
        """
        logger.info("⚡ ExecutionTask started")

        while self.running:
            try:
                signals = await asyncio.wait_for(
                    self.signal_queue.get(), timeout=2.0
                )
            except asyncio.TimeoutError:
                continue

            t0 = time.perf_counter_ns()
            try:
                for sig in signals:
                    if sig["action"] not in ("BUY", "SELL"):
                        continue

                    # ── QIS Quantitative Gate ──
                    if self.quant_intelligence:
                        regime = self._current_regimes.get(sig["asset"])
                        qis_result = self.quant_intelligence.gate_signal(sig, regime)
                        if not qis_result["approved"]:
                            logger.info("⛔ QIS rejected %s %s: %s",
                                        sig["action"], sig["asset"], qis_result["reason"])
                            if self.event_log:
                                self.event_log.log_rejected(
                                    sig["asset"], sig["action"],
                                    qis_result["reason"], "QIS")
                            continue

                    asset    = sig["asset"]
                    action   = sig["action"]
                    price    = sig["price"]
                    balance  = sig["balance"]
                    is_buy   = action == "BUY"

                    if price <= 0:
                        logger.warning("⚠️ %s price=0 — skipping", asset)
                        continue

                    tp_price   = price * (1 + sig["tp_pct"]) if is_buy else price * (1 - sig["tp_pct"])
                    sl_price   = price * (1 - sig["sl_pct"]) if is_buy else price * (1 + sig["sl_pct"])
                    sl_dist    = abs(price - sl_price)

                    # ── MT5 sizing ──
                    if self.is_mt5:
                        # sl_pips: for FOREX 4/5-digit pairs sl in price units → pips
                        sl_pips  = sl_dist / 0.0001 if price < 50 else sl_dist
                        lot_size = self.exchange.calculate_lot_size(asset, sl_pips, risk_pct=0.01)
                        allowed, reason, lot_size = self.risk_mgr.validate_trade(
                            asset, lot_size, sl_pips, is_buy
                        )
                        if not allowed:
                            logger.warning("⛔ %s blocked: %s", asset, reason)
                            continue
                        amount = lot_size
                    else:
                        alloc_usd = balance * sig["alloc_pct"]
                        if alloc_usd < 10:
                            continue
                        amount = alloc_usd / price
                    # ── Guard Pipeline ──
                    if self.guard_pipeline:
                        guard_ctx = {
                            "open_positions": [],
                            "current_drawdown_pct": 0,
                            "spread_multiplier": 1.0,
                            "current_atr": sig.get("atr", 0.0),
                        }
                        passed, results = self.guard_pipeline.run(
                            {"asset": asset, "action": action,
                             "amount": amount, "price": price}, guard_ctx
                        )
                        if not passed:
                            reason = results[-1].reason if results else "Guard rejected"
                            logger.warning("⛔ Guard rejected %s %s: %s",
                                           action, asset, reason)
                            if self.event_log:
                                self.event_log.log_rejected(
                                    asset, action, reason,
                                    results[-1].guard_name if results else "Guard")
                            continue

                    # ── FIRE ORDER ──
                    if is_buy:
                        order = await self.exchange.place_buy_order(
                            asset, amount, sl=sl_price, tp=tp_price
                        )
                    else:
                        order = await self.exchange.place_sell_order(
                            asset, amount, sl=sl_price, tp=tp_price
                        )

                    self.latency.record(self.latency.execution_us, t0)
                    exec_us = self.latency.execution_us[-1] if self.latency.execution_us else 0

                    logger.info(
                        "⚡ %s %s %.4f @ $%.5f | TP $%.5f | SL $%.5f | %.0fµs | %s",
                        action, asset, amount, price, tp_price, sl_price,
                        exec_us, order.get("status"),
                    )

                    # ── Event log + Guard tracking ──
                    if self.event_log:
                        self.event_log.log_executed(
                            asset, action, amount, price,
                            ticket=str(order.get("ticket", "")))
                    if self.guard_pipeline:
                        self.guard_pipeline.record_execution(asset)
                    self._current_prices[asset] = price

                    if self.is_mt5 and order.get("status") == "ok":
                        self.risk_mgr.register_trade(asset, amount)

                    # ── Log to AI Memory ──
                    trade_id = None
                    if self.memory and order.get("status") == "ok":
                        try:
                            trade_id = self.memory.log_trade({
                                "asset": asset, "action": action,
                                "entry_price": price, "amount": amount,
                                "tp_price": tp_price, "sl_price": sl_price,
                                "confidence": sig.get("confidence", 0),
                                "source": sig.get("source", ""),
                                "rationale": sig.get("rationale", ""),
                                "order_status": order.get("status"),
                                "ticket": str(order.get("ticket", "")),
                                "execution_latency_us": exec_us,
                                "regime": sig.get("regime", ""),
                            })
                        except Exception as exc:
                            logger.debug("Memory log error: %s", exc)

                    # ── Track execution quality ──
                    if self.exec_optimizer:
                        self.exec_optimizer._total_executions += 1

                    # Non-blocking diary write
                    asyncio.ensure_future(
                        self._write_diary(sig, amount, price, tp_price, sl_price, order)
                    )

                self.signal_queue.task_done()

            except Exception as exc:
                logger.error("ExecutionTask error: %s", exc, exc_info=True)
                self._safe_task_done(self.signal_queue)

    # ─────────────────────────────────────────
    # LATENCY REPORT TASK
    # ─────────────────────────────────────────
    async def latency_report_task(self):
        """Prints a latency benchmark report every 5 minutes."""
        while self.running:
            await asyncio.sleep(300)
            r = self.latency.report()
            logger.info(
                "\n━━━ LATENCY BENCHMARK REPORT ━━━\n"
                "  Data Ingest : avg={di_avg}µs min={di_min}µs max={di_max}µs n={di_n}\n"
                "  Signal Gen  : avg={sg_avg}µs min={sg_min}µs max={sg_max}µs n={sg_n}\n"
                "  Execution   : avg={ex_avg}µs min={ex_min}µs max={ex_max}µs n={ex_n}\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━".format(
                    di_avg=r["data_ingest"]["avg_us"], di_min=r["data_ingest"]["min_us"],
                    di_max=r["data_ingest"]["max_us"], di_n=r["data_ingest"]["samples"],
                    sg_avg=r["signal_gen"]["avg_us"],  sg_min=r["signal_gen"]["min_us"],
                    sg_max=r["signal_gen"]["max_us"],  sg_n=r["signal_gen"]["samples"],
                    ex_avg=r["execution"]["avg_us"],   ex_min=r["execution"]["min_us"],
                    ex_max=r["execution"]["max_us"],   ex_n=r["execution"]["samples"],
                )
            )

    # ─────────────────────────────────────────
    # ASYNC DIARY WRITER
    # ─────────────────────────────────────────
    async def _write_diary(self, sig, amount, price, tp_price, sl_price, order):
        entry = {
            "timestamp":    datetime.now(timezone.utc).isoformat(),
            "cycle":        self.cycle_count,
            "asset":        sig["asset"],
            "action":       sig["action"],
            "amount":       round(amount, 6),
            "entry_price":  round(price, 5),
            "tp_price":     round(tp_price, 5),
            "sl_price":     round(sl_price, 5),
            "confidence":   sig["confidence"],
            "rationale":    sig["rationale"][:500],
            "source":       sig["source"],
            "order_status": order.get("status"),
            "ticket":       order.get("ticket"),
        }
        try:
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, _sync_append, self.diary_path, entry)
        except Exception as exc:
            logger.debug("Diary write error: %s", exc)

    # ─────────────────────────────────────────
    # MAIN RUN
    # ─────────────────────────────────────────
    async def _self_improvement_task(self):
        """Periodic self-improvement: evolution + evaluation every 30 minutes."""
        if not self.strategy_evolver or not self.self_improver:
            return
        logger.info("🧬 StrategyEvolutionTask started")
        while self.running:
            await asyncio.sleep(1800)  # Every 30 minutes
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
                        logger.info("🧬 Promoted strategy applied: %s", active["version_tag"])
            except Exception as exc:
                logger.error("EvolutionTask error: %s", exc)

    async def _qis_analysis_task(self):
        """Periodic quantitative intelligence analysis every 15 minutes."""
        if not self.quant_intelligence:
            return
        logger.info("📊 QIS Analysis Task started")
        while self.running:
            await asyncio.sleep(900)  # Every 15 minutes
            if not self.active_brains.get("qis"):
                continue
            try:
                loop = asyncio.get_running_loop()
                report = await loop.run_in_executor(
                    None,
                    self.quant_intelligence.run_full_analysis,
                    self._current_regimes or None,
                    None,
                )
                # Log key findings
                v = report.get("strategy_validation", {})
                b = report.get("backtest_estimate", {})
                r = report.get("risk_assessment", {})
                logger.info(
                    "\n━━━ QIS REPORT ━━━\n"
                    "  Strategy Valid : %s\n"
                    "  EV=%.4f | WR=%.1f%% | Sharpe=%.2f\n"
                    "  Risk: %s | Ruin: %.2f%%\n"
                    "  Optimization: %s\n"
                    "━━━━━━━━━━━━━━━━━━",
                    v.get('valid', 'N/A'),
                    v.get('expected_value', 0), b.get('win_rate', 0),
                    b.get('sharpe_ratio', 0),
                    r.get('risk_level', 'N/A'), r.get('risk_of_ruin', 0) * 100,
                    report.get('optimization', 'N/A')[:120],
                )
            except Exception as exc:
                logger.error("QIS Analysis error: %s", exc)

    async def _news_fetch_task(self):
        """Periodic news intelligence fetch every 5 minutes."""
        if not self.news_brain:
            return
        logger.info("📰 News Intelligence Task started")
        while self.running:
            if not self.active_brains.get("news"):
                await asyncio.sleep(300)
                continue
            try:
                events = await self.news_brain.get_top_events(force_refresh=True)
                self._news_context = await self.news_brain.get_trading_context()
                if events:
                    logger.info(
                        "\n━━━ NEWS INTELLIGENCE ━━━\n%s",
                        "\n".join(
                            f"  [{e['impact']}] {e['headline']}"
                            for e in events[:5]
                        )
                    )
            except Exception as exc:
                logger.error("News fetch error: %s", exc)
            await asyncio.sleep(300)  # Every 5 minutes

    async def _sentiment_fetch_task(self):
        """Periodic sentiment analysis fetch."""
        if not self.sentiment_brain:
            return
        logger.info("🎭 Sentiment Brain Task started")
        while self.running:
            if not self.active_brains.get("sentiment"):
                await asyncio.sleep(120)
                continue
            try:
                self._sentiment_context = await self.sentiment_brain.get_market_sentiment_context()
            except Exception as exc:
                logger.error("Sentiment fetch error: %s", exc)
            await asyncio.sleep(120)

    async def _macro_fetch_task(self):
        """Periodic macro calendar check."""
        if not self.macro_brain:
            return
        logger.info("📅 Macro Brain Task started")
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
        """Fast periodic orderbook checking."""
        if not self.microstructure_brain:
            return
        logger.info("⚡ Microstructure Brain Task started")
        while self.running:
            if not self.active_brains.get("microstructure"):
                await asyncio.sleep(5)
                continue
            try:
                self._microstructure_context = await self.microstructure_brain.get_microstructure_context()
            except Exception as exc:
                logger.error("Microstructure fetch error: %s", exc)
            await asyncio.sleep(5)

    async def run(self):
        """Launch all tasks concurrently."""
        tasks = [
            asyncio.create_task(self.data_ingestion_task(),    name="DataIngest"),
            asyncio.create_task(self.signal_generation_task(), name="SignalGen"),
            asyncio.create_task(self.execution_task(),         name="Execution"),
            asyncio.create_task(self.latency_report_task(),    name="LatencyReport"),
        ]

        # AI Intelligence tasks
        if self.strategy_evolver:
            tasks.append(asyncio.create_task(
                self._self_improvement_task(), name="SelfImprovement"
            ))
        if self.quant_intelligence:
            tasks.append(asyncio.create_task(
                self._qis_analysis_task(), name="QISAnalysis"
            ))
        if self.news_brain:
            tasks.append(asyncio.create_task(
                self._news_fetch_task(), name="NewsFetch"
            ))
        if self.sentiment_brain:
            tasks.append(asyncio.create_task(
                self._sentiment_fetch_task(), name="SentimentFetch"
            ))
        if self.macro_brain:
            tasks.append(asyncio.create_task(
                self._macro_fetch_task(), name="MacroFetch"
            ))
        if self.microstructure_brain:
            tasks.append(asyncio.create_task(
                self._microstructure_fetch_task(), name="MicroFetch"
            ))
        if self.heartbeat:
            def _get_hb_state():
                return (self._current_prices, self._current_regimes, {})
            tasks.append(asyncio.create_task(
                self.heartbeat.run_loop(get_state_fn=_get_hb_state),
                name="Heartbeat"
            ))

        # Log engine start event
        if self.event_log:
            self.event_log.log_system("start", mode=getattr(self.args, 'mode', 'unknown'))

        # Start bridge server as a proper gathered task (was silently dying before)
        if self.is_mt5 and self.exchange.use_bridge:
            tasks.append(asyncio.create_task(
                self.exchange.start_bridge_server(), name="BridgeServer"
            ))

        try:
            await asyncio.gather(*tasks)
        except asyncio.CancelledError:
            logger.info("Engine tasks cancelled — shutting down.")
            for t in tasks:
                t.cancel()

    # ─────────────────────────────────────────
    # INTERNAL HELPERS
    # ─────────────────────────────────────────
    def _queue_put_nowait(self, q: asyncio.Queue, item, name: str):
        """Drop oldest item if queue full to keep latency low."""
        try:
            q.put_nowait(item)
        except asyncio.QueueFull:
            logger.warning("⚠️ %s queue full — dropping oldest item", name)
            try:
                q.get_nowait()
            except asyncio.QueueEmpty:
                pass
            q.put_nowait(item)

    @staticmethod
    def _safe_task_done(q: asyncio.Queue):
        try:
            q.task_done()
        except Exception:
            pass


# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────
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
