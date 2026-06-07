"""
core/safe_mode.py — Emergency Safe Mode & Kill Switch

Activates when any emergency condition is detected:
  - Broker disconnect
  - DD threshold exceeded
  - Spread spike
  - API failure
  - Consecutive losses exceeded
  - Manual kill

In SAFE MODE:
  - No new trades opened
  - Existing trades managed (trailing/BE only)
  - All state saved to disk
  - Awaits manual RESUME approval
"""

import logging
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, List, Dict
from enum import Enum

log = logging.getLogger("SafeMode")

SAFE_LOG_PATH = Path("data/logs/safe_mode_log.jsonl")


class SafeModeReason(str, Enum):
    BROKER_DISCONNECT     = "BROKER_DISCONNECT"
    DAILY_DD_EXCEEDED     = "DAILY_DD_EXCEEDED"
    TOTAL_DD_EXCEEDED     = "TOTAL_DD_EXCEEDED"
    SPREAD_SPIKE          = "SPREAD_SPIKE"
    CONSECUTIVE_LOSSES    = "CONSECUTIVE_LOSSES"
    API_FAILURE           = "API_FAILURE"
    LATENCY_ABNORMAL      = "LATENCY_ABNORMAL"
    MANUAL_KILL           = "MANUAL_KILL"
    NEWS_EMERGENCY        = "NEWS_EMERGENCY"


class SafeModeController:
    """
    Central emergency controller.

    Integration:
        controller = SafeModeController()
        # In engine cycle:
        if controller.is_active:
            return  # skip signal generation / execution
        # On any emergency:
        controller.activate(SafeModeReason.DAILY_DD_EXCEEDED, detail="4.8%")
    """

    def __init__(self):
        self._active:      bool            = False
        self._reason:      Optional[str]   = None
        self._detail:      Optional[str]   = None
        self._activated_at: Optional[float] = None
        self._history:     List[Dict]      = []
        log.info("SafeModeController initialised — monitoring enabled")

    # ─────────────────────────────────────────
    # STATE
    # ─────────────────────────────────────────
    @property
    def is_active(self) -> bool:
        return self._active

    @property
    def status(self) -> dict:
        return {
            "safe_mode":    self._active,
            "reason":       self._reason,
            "detail":       self._detail,
            "activated_at": datetime.fromtimestamp(self._activated_at, tz=timezone.utc).isoformat()
                            if self._activated_at else None,
            "duration_min": round((time.time() - self._activated_at) / 60, 1)
                            if self._activated_at else 0,
            "event_count":  len(self._history),
        }

    # ─────────────────────────────────────────
    # ACTIVATE
    # ─────────────────────────────────────────
    def activate(self, reason: SafeModeReason, detail: str = ""):
        if self._active and self._reason == reason.value:
            return  # already active for same reason

        self._active       = True
        self._reason       = reason.value
        self._detail       = detail
        self._activated_at = time.time()

        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event":     "SAFE_MODE_ACTIVATED",
            "reason":    reason.value,
            "detail":    detail,
        }
        self._history.append(event)
        self._write_log(event)

        log.critical(
            "🚨 SAFE MODE ACTIVATED | Reason: %s | Detail: %s | "
            "No new trades. Managing open positions only.",
            reason.value, detail
        )

    # ─────────────────────────────────────────
    # RESUME (manual approval required)
    # ─────────────────────────────────────────
    def resume(self, operator_code: str) -> bool:
        """Requires operator_code='RESUME_OK' to prevent accidental resume."""
        if operator_code != "RESUME_OK":
            log.warning("Safe mode resume rejected — wrong code")
            return False

        prev_reason = self._reason
        self._active       = False
        self._reason       = None
        self._detail       = None
        self._activated_at = None

        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event":     "SAFE_MODE_RESUMED",
            "prev_reason": prev_reason,
        }
        self._history.append(event)
        self._write_log(event)
        log.info("✅ Safe mode RESUMED by operator — trading enabled")
        return True

    # ─────────────────────────────────────────
    # AUTO-CHECKS  (call from engine cycle)
    # ─────────────────────────────────────────
    def check_broker(self, connected: bool, latency_ms: float,
                  max_latency_ms: float = 500):
        if not connected:
            self.activate(SafeModeReason.BROKER_DISCONNECT, "Broker connection lost")
        elif latency_ms > max_latency_ms:
            self.activate(SafeModeReason.LATENCY_ABNORMAL,
                          f"RTT {latency_ms:.0f}ms > {max_latency_ms:.0f}ms")

    def check_drawdown(self, daily_dd_pct: float, total_dd_pct: float,
                       daily_limit: float = 5.0, total_limit: float = 10.0,
                       soft_daily: float = 3.0):
        """soft_daily = stop new trades at 3% (before hard 5% limit)."""
        if total_dd_pct >= total_limit * 0.95:
            self.activate(SafeModeReason.TOTAL_DD_EXCEEDED,
                          f"Total DD {total_dd_pct:.2f}% near {total_limit}% limit")
        if daily_dd_pct >= soft_daily:
            self.activate(SafeModeReason.DAILY_DD_EXCEEDED,
                          f"Daily DD {daily_dd_pct:.2f}% ≥ soft limit {soft_daily}%")

    def check_spread(self, asset: str, spread_pips: float, max_pips: float = 5.0):
        if spread_pips > max_pips:
            self.activate(SafeModeReason.SPREAD_SPIKE,
                          f"{asset} spread {spread_pips:.1f} pips > {max_pips:.1f} max")

    def check_consecutive_losses(self, streak: int, max_streak: int = 2):
        if streak >= max_streak:
            self.activate(SafeModeReason.CONSECUTIVE_LOSSES,
                          f"{streak} consecutive losses (max={max_streak})")

    def manual_kill(self, reason: str = "Operator triggered kill switch"):
        self.activate(SafeModeReason.MANUAL_KILL, reason)

    # ─────────────────────────────────────────
    # LOGGING
    # ─────────────────────────────────────────
    @staticmethod
    def _write_log(event: dict):
        try:
            with SAFE_LOG_PATH.open("a") as f:
                f.write(json.dumps(event) + "\n")
        except Exception as exc:
            log.error("Safe mode log write failed: %s", exc)

    def get_history(self, last_n: int = 20) -> List[Dict]:
        return self._history[-last_n:]
