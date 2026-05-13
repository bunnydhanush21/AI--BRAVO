"""
risk/fundingpips_protection.py — FundingPips Account Protection Layer

PRIMARY OBJECTIVE: Protect the FundingPips funded account at ALL COSTS.

Hard limits enforced here (never overridable):
  - 5% daily drawdown limit  → halt at 4% warning, close all at 4.5%
  - 10% total drawdown limit → halt immediately at 9.5%
  - Stop loss REQUIRED on every trade
  - News blackout window (configurable minutes before/after high-impact)
  - Consecutive loss pause (3 losses → reduce size, 5 losses → halt)
  - Minimum R:R ratio filter (default 1.5)
  - Correlation overexposure guard
  - Spread/slippage validation
  - MT5 disconnect emergency handler
  - Latency anomaly detection
"""

import logging
import time
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, List, Tuple

log = logging.getLogger("FundingPipsProtection")

# ─────────────────────────────────────────────────────────────
# FUNDINGPIPS RULE SET  (hardcoded — never touch)
# ─────────────────────────────────────────────────────────────
FUNDINGPIPS_RULES = {
    "name":                    "FundingPips",
    "daily_loss_limit_pct":    5.0,
    "max_drawdown_pct":        10.0,
    "risk_per_trade_pct":      1.0,
    "max_open_risk_pct":       3.0,
    "max_open_positions":      5,
    "max_trades_per_day":      20,
    "min_rr_ratio":            1.5,
    "max_spread_pips":         3.0,       # reject if spread > 3 pips
    "max_slippage_pips":       2.0,
    "news_blackout_minutes":   5,         # 5 min before + after high-impact news
    "consecutive_loss_pause":  3,         # reduce size after N losses
    "consecutive_loss_halt":   5,         # halt after N losses
    "correlated_pairs":        [          # pairs that move together
        {"EURUSD", "GBPUSD", "AUDUSD"},
        {"USDJPY", "USDCHF", "USDCAD"},
        {"XAUUSD", "XAGUSD"},
    ],
    "max_correlated_exposure": 2,         # max positions from same correlation group
    "emergency_thresholds": {
        "warn":  4.0,    # daily DD warn
        "close": 4.5,    # daily DD close all
        "halt":  5.0,    # daily DD halt
    },
    "total_dd_warn":           9.0,       # total DD warn
    "total_dd_halt":           9.5,       # total DD halt (0.5% buffer before 10%)
    "latency_max_ms":          500,       # reject if broker RTT > 500ms
    "server_keywords":         ["fundingpips", "fpips", "funding"],
    "hedging_allowed":         False,
    "weekend_holding":         "check_plan",
    "ea_allowed":              True,
}


# ─────────────────────────────────────────────────────────────
# NEWS EVENT STORE  (loaded from NewsBrain or manual schedule)
# ─────────────────────────────────────────────────────────────
class NewsBlackoutManager:
    """Tracks high-impact news events and enforces blackout windows."""

    def __init__(self, blackout_minutes: int = 5):
        self.blackout_minutes = blackout_minutes
        self._events: List[Dict] = []          # [{time: datetime, currency: str, impact: str}]
        self._last_update = 0.0

    def update_events(self, events: List[Dict]):
        """Load events from NewsBrain or manual list."""
        self._events = [
            e for e in events
            if e.get("impact", "").upper() in ("HIGH", "CRITICAL", "RED")
        ]
        self._last_update = time.time()
        log.info("NewsBlackout: loaded %d high-impact events", len(self._events))

    def is_blackout(self, asset: str = "") -> Tuple[bool, str]:
        """Return (True, reason) if currently inside a news blackout window."""
        now = datetime.now(timezone.utc)
        window = timedelta(minutes=self.blackout_minutes)
        currencies = self._get_asset_currencies(asset)

        for event in self._events:
            event_time = event.get("time")
            if not isinstance(event_time, datetime):
                continue
            # Check if within window
            if abs((now - event_time).total_seconds()) <= self.blackout_minutes * 60:
                event_currency = event.get("currency", "")
                if not currencies or event_currency in currencies or not event_currency:
                    return True, (
                        f"NEWS BLACKOUT: [{event.get('impact','?')}] "
                        f"{event.get('headline', event_currency)} @ "
                        f"{event_time.strftime('%H:%M')} UTC"
                    )
        return False, ""

    @staticmethod
    def _get_asset_currencies(asset: str) -> set:
        """Extract currency codes from a forex pair."""
        asset = asset.upper().replace("_", "").replace("/", "")
        if len(asset) == 6:
            return {asset[:3], asset[3:]}
        if asset in ("XAUUSD", "XAGUSD"):
            return {"USD", "XAU", "XAG"}
        return set()


# ─────────────────────────────────────────────────────────────
# CONSECUTIVE LOSS TRACKER
# ─────────────────────────────────────────────────────────────
class ConsecutiveLossTracker:
    """Tracks losing streak and enforces pause/halt."""

    def __init__(self, pause_after: int = 3, halt_after: int = 5):
        self.pause_after  = pause_after
        self.halt_after   = halt_after
        self._streak      = 0
        self._total_today = 0
        self._size_mult   = 1.0      # position size multiplier

    def record_trade(self, pnl: float):
        """Call after every closed trade."""
        self._total_today += 1
        if pnl < 0:
            self._streak += 1
            if self._streak >= self.halt_after:
                self._size_mult = 0.0
                log.critical("🛑 %d consecutive losses — TRADING HALTED", self._streak)
            elif self._streak >= self.pause_after:
                self._size_mult = 0.5
                log.warning("⚠️ %d consecutive losses — lot size halved", self._streak)
        else:
            self._streak    = 0
            self._size_mult = 1.0

    def reset_daily(self):
        self._streak      = 0
        self._total_today = 0
        self._size_mult   = 1.0

    @property
    def is_halted(self) -> bool:
        return self._streak >= self.halt_after

    @property
    def size_multiplier(self) -> float:
        return self._size_mult

    @property
    def streak(self) -> int:
        return self._streak


# ─────────────────────────────────────────────────────────────
# CORRELATION GUARD
# ─────────────────────────────────────────────────────────────
class CorrelationGuard:
    """Prevents overexposure to correlated currency pairs."""

    def __init__(self, groups: List[set], max_per_group: int = 2):
        self.groups        = groups
        self.max_per_group = max_per_group

    def check(self, asset: str, open_assets: List[str]) -> Tuple[bool, str]:
        asset_up = asset.upper()
        for group in self.groups:
            if asset_up not in group:
                continue
            exposed = [a for a in open_assets if a.upper() in group]
            if len(exposed) >= self.max_per_group:
                return False, (
                    f"Correlation overexposure: {asset_up} belongs to group "
                    f"{group}. Already {len(exposed)} positions: {exposed}"
                )
        return True, ""


# ─────────────────────────────────────────────────────────────
# MAIN PROTECTION CLASS
# ─────────────────────────────────────────────────────────────
class FundingPipsProtection:
    """
    Master protection layer for FundingPips funded accounts.

    Wraps PropFirmRiskManager with additional enforcements:
      - Stricter daily DD warning at 4% (not just 5%)
      - Total DD halt at 9.5% (0.5% buffer)
      - News blackout windows
      - Consecutive loss tracking
      - Correlation overexposure guard
      - Spread/slippage validation
      - MT5 connectivity check
      - Latency anomaly detection
    """

    def __init__(self, mt5_client, news_brain=None):
        self.mt5           = mt5_client
        self.news_brain    = news_brain
        self.rules         = FUNDINGPIPS_RULES
        self.firm_name     = "FundingPips"

        # Sub-systems
        self.news_mgr    = NewsBlackoutManager(
            blackout_minutes=self.rules["news_blackout_minutes"]
        )
        self.loss_tracker = ConsecutiveLossTracker(
            pause_after=self.rules["consecutive_loss_pause"],
            halt_after =self.rules["consecutive_loss_halt"],
        )
        self.corr_guard  = CorrelationGuard(
            groups       =self.rules["correlated_pairs"],
            max_per_group=self.rules["max_correlated_exposure"],
        )

        # State
        self.trading_halted: bool          = False
        self.halt_reason:    Optional[str] = None
        self.emergency_log:  List[Dict]    = []
        self._last_latency_ms: float       = 0.0
        self._mt5_connected: bool          = True

        log.info("✅ FundingPips Protection Layer ARMED")
        log.info(
            "Rules: DailyDD=%.0f%% TotalDD=%.0f%% Risk/Trade=%.0f%% "
            "MinRR=%.1f Spread≤%.0fpips News±%dmin",
            self.rules["daily_loss_limit_pct"],
            self.rules["max_drawdown_pct"],
            self.rules["risk_per_trade_pct"],
            self.rules["min_rr_ratio"],
            self.rules["max_spread_pips"],
            self.rules["news_blackout_minutes"],
        )

    # ─────────────────────────────────
    # NEWS SYNC
    # ─────────────────────────────────
    async def refresh_news(self):
        """Pull latest high-impact events from NewsBrain."""
        if not self.news_brain:
            return
        try:
            events = await self.news_brain.get_top_events(force_refresh=True)
            if events:
                self.news_mgr.update_events(events)
        except Exception as exc:
            log.warning("News refresh failed: %s", exc)

    # ─────────────────────────────────
    # CONNECTIVITY CHECK
    # ─────────────────────────────────
    def check_connectivity(self) -> Tuple[bool, str]:
        """Verify MT5 is connected and latency is acceptable."""
        try:
            t0  = time.perf_counter()
            _   = self.mt5.get_open_position_count()
            rtt = (time.perf_counter() - t0) * 1000
            self._last_latency_ms = rtt
            self._mt5_connected   = True

            max_ms = self.rules["latency_max_ms"]
            if rtt > max_ms:
                return False, f"Broker latency abnormal: {rtt:.0f}ms > {max_ms}ms limit"
            return True, f"MT5 OK ({rtt:.0f}ms)"
        except Exception as exc:
            self._mt5_connected = False
            return False, f"MT5 DISCONNECTED: {exc}"

    # ─────────────────────────────────
    # SPREAD VALIDATION
    # ─────────────────────────────────
    def validate_spread(self, asset: str, spread_pips: float) -> Tuple[bool, str]:
        max_spread = self.rules["max_spread_pips"]
        if spread_pips > max_spread:
            return False, f"Spread {spread_pips:.1f} pips > max {max_spread:.1f} pips on {asset}"
        return True, f"Spread OK ({spread_pips:.1f} pips)"

    # ─────────────────────────────────
    # R:R VALIDATION
    # ─────────────────────────────────
    def validate_rr(self, tp_pips: float, sl_pips: float) -> Tuple[bool, str]:
        if sl_pips <= 0:
            return False, "Stop loss REQUIRED — SL pips = 0"
        rr = tp_pips / sl_pips
        min_rr = self.rules["min_rr_ratio"]
        if rr < min_rr:
            return False, f"R:R {rr:.2f} < minimum {min_rr:.1f} — trade rejected"
        return True, f"R:R {rr:.2f} ≥ {min_rr:.1f} ✅"

    # ─────────────────────────────────
    # DRAWDOWN CHECKS
    # ─────────────────────────────────
    def _check_daily_dd(self, daily_loss_pct: float) -> Tuple[str, str]:
        """Returns (action, reason): action = 'OK'|'WARN'|'CLOSE'|'HALT'"""
        t = self.rules["emergency_thresholds"]
        loss = abs(min(daily_loss_pct, 0))
        if loss >= t["halt"]:
            return "HALT",  f"Daily loss {loss:.2f}% ≥ {t['halt']}% LIMIT"
        if loss >= t["close"]:
            return "CLOSE", f"Daily loss {loss:.2f}% ≥ {t['close']}% — closing all"
        if loss >= t["warn"]:
            return "WARN",  f"Daily loss {loss:.2f}% ≥ {t['warn']}% — warning"
        return "OK", ""

    def _check_total_dd(self, dd_pct: float) -> Tuple[str, str]:
        max_dd   = self.rules["max_drawdown_pct"]
        halt_dd  = self.rules["total_dd_halt"]
        warn_dd  = self.rules["total_dd_warn"]
        if dd_pct >= halt_dd:
            return "HALT",  f"Total DD {dd_pct:.2f}% ≥ {halt_dd}% — emergency halt"
        if dd_pct >= warn_dd:
            return "WARN",  f"Total DD {dd_pct:.2f}% ≥ {warn_dd}% — danger zone"
        return "OK", ""

    # ─────────────────────────────────
    # FULL PRE-TRADE GATE
    # ─────────────────────────────────
    def validate_trade(
        self,
        asset:       str,
        lot_size:    float,
        sl_pips:     float,
        tp_pips:     float,
        is_buy:      bool,
        spread_pips: float   = 0.0,
        open_assets: List[str] = None,
    ) -> Tuple[bool, str, float]:
        """
        Full FundingPips pre-trade gate.
        Returns: (allowed, reason, adjusted_lot)
        """
        open_assets = open_assets or []

        # 1. Global halt
        if self.trading_halted:
            return False, f"⛔ TRADING HALTED: {self.halt_reason}", 0.0

        # 2. Consecutive loss halt
        if self.loss_tracker.is_halted:
            return False, (
                f"⛔ {self.loss_tracker.streak} consecutive losses — "
                "trading paused. Review your edge before resuming."
            ), 0.0

        # 3. MT5 connectivity
        ok, reason = self.check_connectivity()
        if not ok:
            return False, f"⛔ {reason}", 0.0

        # 4. Stop loss required
        if sl_pips <= 0:
            return False, "⛔ Stop loss REQUIRED on every trade (FundingPips rule)", 0.0

        # 5. R:R check
        ok, reason = self.validate_rr(tp_pips, sl_pips)
        if not ok:
            return False, f"⛔ {reason}", 0.0

        # 6. Spread check
        if spread_pips > 0:
            ok, reason = self.validate_spread(asset, spread_pips)
            if not ok:
                return False, f"⛔ {reason}", 0.0

        # 7. News blackout
        in_blackout, reason = self.news_mgr.is_blackout(asset)
        if in_blackout:
            return False, f"⛔ {reason}", 0.0

        # 8. Correlation guard
        ok, reason = self.corr_guard.check(asset, open_assets)
        if not ok:
            return False, f"⛔ {reason}", 0.0

        # 9. Live drawdown data
        try:
            daily = self.mt5.get_daily_pnl()
            dd    = self.mt5.get_total_drawdown()
        except Exception as exc:
            return False, f"⛔ Risk data unavailable: {exc}", 0.0

        # 10. Daily DD
        action, reason = self._check_daily_dd(daily["daily_pnl_pct"])
        if action == "HALT":
            self._trigger_halt(reason)
            return False, f"⛔ {reason}", 0.0
        if action == "CLOSE":
            log.critical("🚨 %s — blocking new trades", reason)
            return False, f"⛔ {reason}", 0.0

        # 11. Total DD
        action, reason = self._check_total_dd(dd["drawdown_pct"])
        if action == "HALT":
            self._trigger_halt(reason)
            return False, f"⛔ {reason}", 0.0

        # 12. Risk per trade sizing
        balance      = max(daily["current_balance"], 1.0)
        max_risk_usd = balance * (self.rules["risk_per_trade_pct"] / 100)
        trade_risk   = lot_size * sl_pips * 10.0
        adjusted_lot = lot_size

        if trade_risk > max_risk_usd:
            adjusted_lot = round(max_risk_usd / max(sl_pips * 10.0, 1), 2)
            log.warning("⚠️ Lot adjusted %.2f → %.2f (risk cap)", lot_size, adjusted_lot)

        # 13. Apply consecutive loss multiplier
        mult = self.loss_tracker.size_multiplier
        if mult < 1.0:
            adjusted_lot = round(adjusted_lot * mult, 2)
            log.warning("⚠️ Lot ×%.1f (loss streak=%d): %.2f",
                        mult, self.loss_tracker.streak, adjusted_lot)

        # DD approaching → halve size
        if dd["drawdown_pct"] >= (self.rules["max_drawdown_pct"] - 2.0):
            adjusted_lot = round(adjusted_lot * 0.5, 2)
            log.warning("⚠️ DD buffer tight — lot halved: %.2f", adjusted_lot)

        adjusted_lot = max(adjusted_lot, 0.01)

        log.info(
            "✅ FundingPips GATE PASSED | %s %s | lot=%.2f | SL=%.0fpips | "
            "TP=%.0fpips | R:R=%.2f | DD=%.2f%% | DailyDD=%.2f%%",
            "BUY" if is_buy else "SELL", asset, adjusted_lot,
            sl_pips, tp_pips, tp_pips / max(sl_pips, 1),
            dd["drawdown_pct"], abs(min(daily["daily_pnl_pct"], 0)),
        )
        return True, "All FundingPips checks passed", adjusted_lot

    # ─────────────────────────────────
    # CYCLE ENFORCEMENT (called every engine cycle)
    # ─────────────────────────────────
    async def check_and_enforce(self) -> str:
        """Run every cycle. Returns status string."""
        if self.trading_halted:
            return f"⛔ HALTED: {self.halt_reason}"

        # Connectivity
        ok, reason = self.check_connectivity()
        if not ok:
            log.critical("🚨 %s — halting trading", reason)
            self._trigger_halt(reason)
            return f"⛔ {reason}"

        try:
            daily = self.mt5.get_daily_pnl()
            dd    = self.mt5.get_total_drawdown()
        except Exception as exc:
            log.warning("check_and_enforce data error: %s", exc)
            return "⚠️ DATA ERROR"

        # Total DD — highest priority
        action, reason = self._check_total_dd(dd["drawdown_pct"])
        if action == "HALT":
            await self._emergency_close_all("TOTAL DD BREACH: " + reason)
            return "⛔ ACCOUNT BLOWN"

        # Daily DD
        action, reason = self._check_daily_dd(daily["daily_pnl_pct"])
        if action == "HALT":
            await self._emergency_close_all("DAILY LIMIT HIT: " + reason)
            return "⛔ DAILY LIMIT HIT"
        if action == "CLOSE":
            log.critical("🚨 %s — closing all positions", reason)
            try:
                await self.mt5.close_all_positions()
            except Exception as exc:
                log.error("Emergency close failed: %s", exc)
            return "🔴 POSITIONS CLOSED"

        # Consecutive loss halt
        if self.loss_tracker.is_halted:
            return f"⛔ LOSS STREAK HALT ({self.loss_tracker.streak} losses)"

        # Compute status
        daily_limit  = self.rules["daily_loss_limit_pct"]
        daily_loss   = abs(min(daily["daily_pnl_pct"], 0))
        daily_usage  = daily_loss / daily_limit * 100
        dd_usage     = dd["drawdown_pct"] / self.rules["max_drawdown_pct"] * 100
        max_usage    = max(daily_usage, dd_usage)

        if max_usage >= 80:
            return "🔴 DANGER"
        if max_usage >= 50:
            return "⚠️ CAUTION"
        return "✅ SAFE"

    # ─────────────────────────────────
    # EMERGENCY HELPERS
    # ─────────────────────────────────
    async def _emergency_close_all(self, reason: str):
        self._trigger_halt(reason)
        log.critical("🚨 EMERGENCY CLOSE ALL — %s", reason)
        try:
            await self.mt5.close_all_positions()
            await self.mt5.cancel_all_pending_orders()
        except Exception as exc:
            log.error("Emergency close error: %s", exc)

    def _trigger_halt(self, reason: str):
        self.trading_halted = True
        self.halt_reason    = reason
        self.emergency_log.append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "reason":    reason,
        })
        log.critical("🛑 FUNDINGPIPS PROTECTION — TRADING HALTED: %s", reason)

    def resume(self, override_code: str = ""):
        """Manually resume trading after halt review."""
        if override_code != "RESUME_CONFIRMED":
            log.warning("Resume rejected — use override_code='RESUME_CONFIRMED'")
            return False
        self.trading_halted = False
        self.halt_reason    = None
        self.loss_tracker.reset_daily()
        log.info("✅ Trading RESUMED by operator")
        return True

    # ─────────────────────────────────
    # TRADE OUTCOME RECORDER
    # ─────────────────────────────────
    def record_trade_outcome(self, pnl: float, asset: str = ""):
        """Call after every closed trade to update streak tracker."""
        self.loss_tracker.record_trade(pnl)
        if self.loss_tracker.streak > 0:
            log.warning("Loss streak: %d | Next halt at: %d",
                        self.loss_tracker.streak,
                        self.rules["consecutive_loss_halt"])

    # ─────────────────────────────────
    # RISK DASHBOARD
    # ─────────────────────────────────
    def get_protection_status(self) -> dict:
        """Return current protection state for dashboard."""
        try:
            daily = self.mt5.get_daily_pnl()
            dd    = self.mt5.get_total_drawdown()
            daily_loss = abs(min(daily["daily_pnl_pct"], 0))
            dd_pct     = dd["drawdown_pct"]
        except Exception:
            daily_loss = 0.0
            dd_pct     = 0.0

        daily_limit = self.rules["daily_loss_limit_pct"]
        max_dd      = self.rules["max_drawdown_pct"]

        return {
            "firm":                   self.firm_name,
            "trading_halted":         self.trading_halted,
            "halt_reason":            self.halt_reason,
            "daily_loss_pct":         round(daily_loss, 3),
            "daily_limit_pct":        daily_limit,
            "daily_limit_buffer_pct": round(daily_limit - daily_loss, 3),
            "total_dd_pct":           round(dd_pct, 3),
            "total_dd_limit_pct":     max_dd,
            "total_dd_buffer_pct":    round(max_dd - dd_pct, 3),
            "loss_streak":            self.loss_tracker.streak,
            "size_multiplier":        self.loss_tracker.size_multiplier,
            "mt5_connected":          self._mt5_connected,
            "latency_ms":             round(self._last_latency_ms, 1),
            "emergency_events":       len(self.emergency_log),
            "status": (
                "⛔ HALTED"   if self.trading_halted else
                "🔴 DANGER"  if daily_loss >= 4.0 or dd_pct >= 9.0 else
                "⚠️ CAUTION" if daily_loss >= 2.5 or dd_pct >= 6.0 else
                "✅ SAFE"
            ),
        }


# ─────────────────────────────────────────────────────────────
# GUARD PIPELINE INTEGRATION
# ─────────────────────────────────────────────────────────────
class FundingPipsGuard:
    """
    GuardPipeline-compatible guard that delegates all checks to
    FundingPipsProtection. Drop this into create_default_pipeline().
    """
    name    = "FundingPipsProtection"
    enabled = True

    def __init__(self, fp_protection: "FundingPipsProtection"):
        self._fp = fp_protection

    def check(self, order: dict, context: dict):
        from core.guard_pipeline import GuardResult

        # Build minimal params from order/context
        asset        = order.get("asset", "")
        lot_size     = order.get("amount", 0.01)
        sl_pips      = order.get("sl_pips", 0.0)
        tp_pips      = order.get("tp_pips", 0.0)
        is_buy       = order.get("action", "BUY").upper() == "BUY"
        spread_pips  = context.get("spread_pips", 0.0)
        open_assets  = [p.get("asset", p.get("coin", ""))
                        for p in context.get("open_positions", [])]

        # News blackout fast-path
        in_blackout, reason = self._fp.news_mgr.is_blackout(asset)
        if in_blackout:
            return GuardResult(False, self.name, reason)

        # Connectivity fast-path
        if not self._fp._mt5_connected:
            return GuardResult(False, self.name, "MT5 disconnected")

        # Consecutive loss halt
        if self._fp.loss_tracker.is_halted:
            return GuardResult(False, self.name,
                f"{self._fp.loss_tracker.streak} consecutive losses — trading halted")

        # Global halt
        if self._fp.trading_halted:
            return GuardResult(False, self.name,
                f"FundingPips HALT: {self._fp.halt_reason}")

        # R:R check (if we have the data)
        if sl_pips > 0 and tp_pips > 0:
            ok, reason = self._fp.validate_rr(tp_pips, sl_pips)
            if not ok:
                return GuardResult(False, self.name, reason)

        # Spread check
        if spread_pips > 0:
            ok, reason = self._fp.validate_spread(asset, spread_pips)
            if not ok:
                return GuardResult(False, self.name, reason)

        # Correlation check
        ok, reason = self._fp.corr_guard.check(asset, open_assets)
        if not ok:
            return GuardResult(False, self.name, reason)

        return GuardResult(True, self.name, "FundingPips checks passed")
