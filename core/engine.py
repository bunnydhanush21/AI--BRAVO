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
    """

    QUEUE_MAXSIZE = 128  # Back-pressure cap

    def __init__(self, exchange, atlas, ensemble, risk_mgr, args):
        self.exchange  = exchange
        self.atlas     = atlas
        self.ensemble  = ensemble
        self.risk_mgr  = risk_mgr
        self.args      = args
        self.is_mt5    = risk_mgr is not None

        # Inter-task queues
        self.market_data_queue: asyncio.Queue = asyncio.Queue(maxsize=self.QUEUE_MAXSIZE)
        self.signal_queue:      asyncio.Queue = asyncio.Queue(maxsize=self.QUEUE_MAXSIZE)

        # Latency benchmarking
        self.latency = LatencyTracker()

        # Shared state (read by dashboard)
        self.running:       bool  = True
        self.cycle_count:   int   = 0
        self.initial_value: Optional[float] = None

        # Pre-compute static risk limits (avoid hot-path dict lookups)
        self._daily_loss_limit = risk_mgr.rules.get("daily_loss_limit_pct") if risk_mgr else None
        self._max_drawdown     = risk_mgr.rules.get("max_drawdown_pct")     if risk_mgr else None

        # Per-asset RollingWindows — populated on first tick
        self._rolling_windows: dict = {}

        # Diary paths
        self.diary_path     = "diary.jsonl"
        self.decisions_path = "decisions.jsonl"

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
                        last = candles[-1]
                        rw.add_tick(last["high"], last["low"], last["close"],
                                    last.get("volume", 0))

                    tick_bundle[asset]["features"] = (
                        rw.get_latest_features() if rw.is_ready() else None
                    )

                self.latency.record(self.latency.data_ingest_us, t0)

                if tick_bundle:
                    self._queue_put_nowait(self.market_data_queue, tick_bundle, "market_data")

            except Exception as exc:
                logger.error("DataIngestionTask error: %s", exc, exc_info=True)

            await asyncio.sleep(interval_secs)

    async def _fetch_asset(self, asset: str) -> Optional[dict]:
        """Fetch one asset concurrently. Non-blocking."""
        price, candles = await asyncio.gather(
            self.exchange.get_current_price(asset),
            self.exchange.get_candles(asset, self.args.interval, 100),
        )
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
                                break
                    else:
                        feats = tick_bundle.get(asset, {}).get("features") or {}
                        if feats:
                            action = self.ensemble.predict(feats)
                        rationale = "Ensemble fallback"

                    signals.append({
                        "asset":      asset,
                        "action":     action,
                        "price":      atlas_market_data[asset]["current_price"],
                        "alloc_pct":  alloc_pct,
                        "tp_pct":     tp_pct,
                        "sl_pct":     sl_pct,
                        "confidence": confidence,
                        "rationale":  rationale,
                        "balance":    balance,
                        "source":     "ATLAS" if use_atlas else "Ensemble",
                    })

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

                    if self.is_mt5 and order.get("status") == "ok":
                        self.risk_mgr.register_trade(asset, amount)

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
                "  Data Ingest : avg=%(di_avg)sµs min=%(di_min)sµs max=%(di_max)sµs n=%(di_n)s\n"
                "  Signal Gen  : avg=%(sg_avg)sµs min=%(sg_min)sµs max=%(sg_max)sµs n=%(sg_n)s\n"
                "  Execution   : avg=%(ex_avg)sµs min=%(ex_min)sµs max=%(ex_max)sµs n=%(ex_n)s\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
                di_avg=r["data_ingest"]["avg_us"], di_min=r["data_ingest"]["min_us"],
                di_max=r["data_ingest"]["max_us"], di_n=r["data_ingest"]["samples"],
                sg_avg=r["signal_gen"]["avg_us"],  sg_min=r["signal_gen"]["min_us"],
                sg_max=r["signal_gen"]["max_us"],  sg_n=r["signal_gen"]["samples"],
                ex_avg=r["execution"]["avg_us"],   ex_min=r["execution"]["min_us"],
                ex_max=r["execution"]["max_us"],   ex_n=r["execution"]["samples"],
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
    async def run(self):
        """Launch all tasks concurrently."""
        tasks = [
            asyncio.create_task(self.data_ingestion_task(),    name="DataIngest"),
            asyncio.create_task(self.signal_generation_task(), name="SignalGen"),
            asyncio.create_task(self.execution_task(),         name="Execution"),
            asyncio.create_task(self.latency_report_task(),    name="LatencyReport"),
        ]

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
