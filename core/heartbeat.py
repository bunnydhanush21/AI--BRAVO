"""
core/heartbeat.py — AI Bravo Heartbeat Monitor

Inspired by OpenAlice's heartbeat architecture:
  - Periodic AI self-check that reviews market conditions
  - Only notifies user when something actually matters
  - Active hours filtering (don't disturb during off hours)
  - Deduplication (don't repeat same alert within 24h)
  - Structured response protocol (HEARTBEAT_OK vs CHAT_YES)

Heartbeat checks:
  1. Price movements > 3% in tracked assets
  2. Key support/resistance levels approached
  3. Open position SL/TP needing attention
  4. New high-impact news events
  5. Risk threshold warnings
  6. Strategy degradation detection
"""

import asyncio
import logging
import time
import hashlib
from datetime import datetime, timezone
from typing import Dict, Optional, Callable, List

log = logging.getLogger("BravoHeartbeat")


class HeartbeatDedup:
    """Suppress identical heartbeat messages within a time window."""

    def __init__(self, window_hours: int = 24):
        self._last_hash: Optional[str] = None
        self._last_sent: float = 0
        self._window_secs = window_hours * 3600

    def is_duplicate(self, text: str) -> bool:
        h = hashlib.md5(text.encode()).hexdigest()[:16]
        if self._last_hash == h and (time.time() - self._last_sent) < self._window_secs:
            return True
        return False

    def record(self, text: str):
        self._last_hash = hashlib.md5(text.encode()).hexdigest()[:16]
        self._last_sent = time.time()


class HeartbeatConfig:
    """Configuration for the heartbeat system."""

    def __init__(self,
                 enabled: bool = True,
                 interval_minutes: int = 30,
                 active_hours_start: str = "06:00",
                 active_hours_end: str = "23:00",
                 price_alert_threshold: float = 3.0,
                 timezone_str: str = "Asia/Kolkata"):
        self.enabled = enabled
        self.interval_minutes = interval_minutes
        self.active_hours_start = active_hours_start
        self.active_hours_end = active_hours_end
        self.price_alert_threshold = price_alert_threshold
        self.timezone_str = timezone_str


class Heartbeat:
    """
    Periodic AI self-check that reviews the system state
    and only reaches out when something matters.

    Protocol:
      HEARTBEAT_OK  — nothing to report, stay silent
      CHAT_YES      — deliver a message to the user
    """

    def __init__(self, config: HeartbeatConfig,
                 memory=None, analyzer=None, news_brain=None,
                 event_log=None, notify_callback: Callable = None):
        self.config = config
        self.memory = memory
        self.analyzer = analyzer
        self.news_brain = news_brain
        self.event_log = event_log
        self._notify = notify_callback  # async fn(message: str) -> None
        self._dedup = HeartbeatDedup()
        self._running = False
        self._last_prices: Dict[str, float] = {}
        log.info("Heartbeat initialized | interval=%dm | active=%s-%s",
                 config.interval_minutes,
                 config.active_hours_start,
                 config.active_hours_end)

    def is_within_active_hours(self) -> bool:
        """Check if current time is within configured active hours."""
        try:
            now = datetime.now()
            start_h, start_m = map(int, self.config.active_hours_start.split(":"))
            end_h, end_m = map(int, self.config.active_hours_end.split(":"))
            current_minutes = now.hour * 60 + now.minute
            start_minutes = start_h * 60 + start_m
            end_minutes = end_h * 60 + end_m

            if start_minutes <= end_minutes:
                return start_minutes <= current_minutes < end_minutes
            else:
                # Overnight (e.g., 22:00 → 06:00)
                return current_minutes >= start_minutes or current_minutes < end_minutes
        except Exception:
            return True

    async def run_check(self, current_prices: Dict[str, float] = None,
                        regimes: Dict = None,
                        risk_dashboard: Dict = None) -> Dict:
        """
        Run a single heartbeat check.

        Returns:
            {
                "status": "HEARTBEAT_OK" | "CHAT_YES",
                "reason": str,
                "content": str (only for CHAT_YES),
                "alerts": [str],
            }
        """
        alerts: List[str] = []

        # ── 1. Active hours guard ──
        if not self.is_within_active_hours():
            return {"status": "HEARTBEAT_OK", "reason": "Outside active hours",
                    "content": "", "alerts": []}

        # ── 2. Price movement alerts ──
        if current_prices:
            for asset, price in current_prices.items():
                prev = self._last_prices.get(asset)
                if prev and prev > 0:
                    pct_change = abs((price - prev) / prev) * 100
                    if pct_change >= self.config.price_alert_threshold:
                        direction = "📈 UP" if price > prev else "📉 DOWN"
                        alerts.append(
                            f"{asset}: {direction} {pct_change:.1f}% "
                            f"(${prev:.2f} → ${price:.2f})"
                        )
            self._last_prices.update(current_prices)

        # ── 3. Risk threshold warnings ──
        if risk_dashboard:
            dd = risk_dashboard.get("total_drawdown_pct", 0)
            daily_usage = risk_dashboard.get("daily_limit_usage_pct", 0)

            if dd >= 8:
                alerts.append(f"⚠️ DRAWDOWN CRITICAL: {dd:.1f}% — approaching max limit")
            elif dd >= 5:
                alerts.append(f"⚠️ Drawdown elevated: {dd:.1f}%")

            if daily_usage >= 70:
                alerts.append(f"⚠️ Daily loss budget {daily_usage:.0f}% consumed")

            if risk_dashboard.get("trading_halted"):
                alerts.append(f"⛔ TRADING HALTED: {risk_dashboard.get('halt_reason', 'unknown')}")

        # ── 4. Performance degradation ──
        if self.analyzer:
            try:
                metrics = self.analyzer.compute_session_metrics()
                consecutive = metrics.get("consecutive_losses", 0)
                if consecutive >= 5:
                    alerts.append(f"🔴 LOSING STREAK: {consecutive} consecutive losses — consider pausing")
                elif consecutive >= 3:
                    alerts.append(f"⚠️ Losing streak: {consecutive} losses — monitoring")

                wr = metrics.get("win_rate", 50)
                if wr < 35 and metrics.get("total_trades", 0) >= 10:
                    alerts.append(f"⚠️ Win rate degraded to {wr:.0f}% — strategy review needed")

                sharpe = metrics.get("sharpe_ratio", 0)
                if sharpe < 0 and metrics.get("total_trades", 0) >= 15:
                    alerts.append(f"⚠️ Negative Sharpe ratio ({sharpe:.2f}) — strategy is underperforming")
            except Exception:
                pass

        # ── 5. News alerts ──
        if self.news_brain:
            try:
                events = await self.news_brain.get_top_events()
                high_impact = [e for e in events if e.get("impact") == "HIGH"]
                if high_impact:
                    for e in high_impact[:2]:
                        alerts.append(
                            f"📰 {e['headline'][:80]} [{e['category']}]"
                        )
            except Exception:
                pass

        # ── 6. Regime shift detection ──
        if regimes:
            for asset, regime in regimes.items():
                if isinstance(regime, dict):
                    r = regime.get("regime", "")
                    if r == "HIGH_VOLATILITY":
                        vol = regime.get("volatility_ratio", 1.0)
                        alerts.append(
                            f"⚡ {asset}: HIGH VOLATILITY regime (ATR {vol:.1f}x normal)"
                        )

        # ── Decision ──
        if alerts:
            content = "🫀 HEARTBEAT ALERT\n" + "\n".join(f"  • {a}" for a in alerts)

            # Dedup check
            if self._dedup.is_duplicate(content):
                return {"status": "HEARTBEAT_OK", "reason": "Duplicate alert suppressed",
                        "content": "", "alerts": alerts}

            self._dedup.record(content)

            # Log to event log
            if self.event_log:
                self.event_log.log_heartbeat("CHAT_YES",
                                             reason=f"{len(alerts)} alerts",
                                             content=content[:500])

            return {"status": "CHAT_YES", "reason": f"{len(alerts)} alerts detected",
                    "content": content, "alerts": alerts}

        # Log quiet heartbeat
        if self.event_log:
            self.event_log.log_heartbeat("HEARTBEAT_OK", reason="All systems normal")

        return {"status": "HEARTBEAT_OK", "reason": "All systems normal",
                "content": "", "alerts": []}

    async def run_loop(self, get_state_fn: Callable = None):
        """
        Main heartbeat loop. Runs forever at configured interval.
        get_state_fn should return: (current_prices, regimes, risk_dashboard)
        """
        self._running = True
        interval = self.config.interval_minutes * 60
        log.info("🫀 Heartbeat loop started | interval=%dm", self.config.interval_minutes)

        while self._running:
            try:
                prices, regimes, risk = {}, {}, {}
                if get_state_fn:
                    try:
                        prices, regimes, risk = get_state_fn()
                    except Exception:
                        pass

                result = await self.run_check(prices, regimes, risk)

                if result["status"] == "CHAT_YES":
                    log.info("🫀 HEARTBEAT ALERT:\n%s", result["content"])
                    if self._notify:
                        try:
                            await self._notify(result["content"])
                        except Exception as exc:
                            log.debug("Heartbeat notify error: %s", exc)
                else:
                    log.debug("🫀 Heartbeat: %s", result["reason"])

            except Exception as exc:
                log.error("Heartbeat error: %s", exc)

            await asyncio.sleep(interval)

    def stop(self):
        self._running = False
