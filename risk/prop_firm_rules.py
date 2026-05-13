"""
AI Bravo — Prop Firm Risk Manager
Auto-detects prop firm rules and enforces them in real-time.

Supports: FundedNext, FTMO, MyForexFunds, The5ers, and generic prop firms.
"""

import logging
from datetime import datetime, timezone
from typing import Optional

log = logging.getLogger("BravoRisk")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PROP FIRM RULE SETS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

PROP_FIRM_RULES = {
    "fundingpips": {
        "name":                    "FundingPips",
        "daily_loss_limit_pct":    5.0,
        "max_drawdown_pct":        10.0,
        "soft_daily_dd_pct":       3.0,
        "risk_per_trade_pct":      0.5,
        "risk_per_trade_low_pct":  0.25,
        "max_open_risk_pct":       1.5,
        "min_trading_days":        0,
        "max_trades_per_day":      10,
        "max_open_positions":      3,
        "min_rr_ratio":            2.0,
        "max_spread_pips":         3.0,
        "news_blackout_minutes":   5,
        "consecutive_loss_pause":  2,
        "consecutive_loss_halt":   2,
        "hedging_allowed":         False,
        "martingale_allowed":      False,
        "grid_allowed":            False,
        "weekend_holding":         "check_plan",
        "ea_allowed":              True,
        "emergency_thresholds":    {"warn": 3.0, "close": 4.0, "halt": 5.0},
        "total_dd_warn":           8.0,
        "total_dd_halt":           9.0,
        "max_latency_ms":          500,
        "server_keywords":         ["fundingpips", "fpips", "funding"],
    },
    "fundednext": {
        "name": "FundedNext Competition",
        "daily_loss_limit_pct": 5.0,
        "max_drawdown_pct": 10.0,
        "risk_per_trade_pct": 1.0,
        "max_open_risk_pct": 3.0,
        "min_trading_days": 5,
        "max_trades_per_day": 50,
        "max_open_positions": 5,
        "lot_limits": {
            "forex": 5.0,
            "indices": 3.0,
            "commodities": 3.0,
        },
        "allowed_instruments": [
            "AUDCAD","AUDCHF","AUDJPY","AUDNZD","AUDSGD","AUDUSD",
            "CADCHF","CADJPY","CHFJPY","EURAUD","EURCAD","EURCHF",
            "EURGBP","EURHKD","EURJPY","EURNOK","EURNZD","EURSGD",
            "EURTRY","EURUSD","GBPAUD","GBPCAD","GBPCHF","GBPJPY",
            "GBPNZD","GBPSGD","GBPUSD","NZDCAD","NZDCHF","NZDJPY",
            "NZDSGD","SGDJPY","USDBRL","USDCAD","USDCHF","USDCNH",
            "USDDKK","USDHUF","USDJPY","USDMXN","USDNOK","USDPLN",
            "USDSGD","USDTRY","USDZAR","NZDUSD","USDRUB",
            "XAGUSD","XPTUSD","XAUUSD","UKOUSD","USOUSD",
            "AUS200","EUSTX50","FRA40","GER30","HK50",
            "SPX500","NDX100","NTH25","SWI20","UK100","US30",
        ],
        "commissions": {"forex": 3.0, "commodities": 3.0, "indices": 0.0},
        "emergency_thresholds": {"warn": 4.0, "close": 4.5, "halt": 5.0},
        "news_blackout_minutes": 2,
        "hedging_allowed": False,
        "weekend_holding": "allowed",
        "ea_allowed": False,
        "server_keywords": ["fundednext", "fnext"],
    },
    "ftmo": {
        "name": "FTMO",
        "daily_loss_limit_pct": 5.0,
        "max_drawdown_pct": 10.0,
        "risk_per_trade_pct": 1.0,
        "max_open_risk_pct": 3.0,
        "min_trading_days": 4,
        "max_trades_per_day": 200,
        "max_open_positions": 10,
        "news_blackout_minutes": 0,
        "hedging_allowed": False,
        "weekend_holding": "allowed",
        "ea_allowed": True,
        "profit_target_phase1_pct": 10.0,
        "profit_target_phase2_pct": 5.0,
        "server_keywords": ["ftmo"],
    },
    "the5ers": {
        "name": "The5ers",
        "daily_loss_limit_pct": None,  # No daily limit on some plans
        "max_drawdown_pct": 4.0,
        "risk_per_trade_pct": 0.5,
        "max_open_risk_pct": 2.0,
        "min_trading_days": 0,
        "max_trades_per_day": 200,
        "max_open_positions": 10,
        "news_blackout_minutes": 0,
        "hedging_allowed": True,
        "weekend_holding": "allowed",
        "ea_allowed": True,
        "server_keywords": ["5ers", "the5ers", "five"],
    },
    "myforexfunds": {
        "name": "MyForexFunds",
        "daily_loss_limit_pct": 5.0,
        "max_drawdown_pct": 12.0,
        "risk_per_trade_pct": 1.0,
        "max_open_risk_pct": 3.0,
        "min_trading_days": 5,
        "max_trades_per_day": 200,
        "max_open_positions": 10,
        "news_blackout_minutes": 0,
        "hedging_allowed": False,
        "weekend_holding": "check_plan",
        "ea_allowed": True,
        "server_keywords": ["myforexfunds", "mff"],
    },
    "generic": {
        "name": "Generic Funded Account",
        "daily_loss_limit_pct": 5.0,
        "max_drawdown_pct": 10.0,
        "risk_per_trade_pct": 1.0,
        "max_open_risk_pct": 3.0,
        "min_trading_days": 0,
        "max_trades_per_day": 200,
        "max_open_positions": 10,
        "news_blackout_minutes": 2,
        "hedging_allowed": False,
        "weekend_holding": "check_plan",
        "ea_allowed": True,
        "server_keywords": [],
    },
}

# Instruments by asset class (for commission & lot-limit lookup)
_COMMODITIES = {"XAGUSD", "XPTUSD", "XAUUSD", "UKOUSD", "USOUSD"}
_INDICES     = {"AUS200","EUSTX50","FRA40","GER30","HK50",
                "SPX500","NDX100","NTH25","SWI20","UK100","US30"}


def _asset_class(symbol: str) -> str:
    if symbol in _COMMODITIES:
        return "commodities"
    if symbol in _INDICES:
        return "indices"
    return "forex"


class PropFirmRiskManager:
    """
    Enforces prop firm rules in real-time.
    Auto-detects the firm from server name and applies the correct rule set.

    NOTE: All position-count queries go through mt5_client.get_open_position_count()
    so they work in both native and bridge modes.
    """

    def __init__(self, mt5_client, firm_override: Optional[str] = None, news_brain=None):
        self.mt5 = mt5_client
        self.rules: dict = {}
        self.firm_name: str = ""
        self.trading_halted: bool = False
        self.halt_reason: Optional[str] = None
        self.violations_log: list = []
        self._fp_protection = None  # FundingPips-specific layer

        # Daily counters — reset by caller at midnight if desired
        self.trades_today_count: int = 0
        self.commissions_paid_today: float = 0.0

        if firm_override:
            self.rules     = PROP_FIRM_RULES.get(firm_override.lower(), PROP_FIRM_RULES["generic"])
            self.firm_name = self.rules["name"]
        else:
            self._detect_prop_firm()

        # Wire FundingPips extra protection layer
        if "fundingpips" in self.firm_name.lower() or "fundingpips" in (firm_override or "").lower():
            try:
                from risk.fundingpips_protection import FundingPipsProtection
                self._fp_protection = FundingPipsProtection(mt5_client, news_brain=news_brain)
                log.info("🛡️  FundingPips Protection Layer ARMED")
            except Exception as exc:
                log.warning("FundingPips protection layer failed to load: %s", exc)

        log.info("Prop firm: %s", self.firm_name)
        log.info(
            "Rules → Daily Loss=%.1f%% | Max DD=%.1f%% | Risk/Trade=%.1f%%",
            self.rules.get("daily_loss_limit_pct") or 0,
            self.rules["max_drawdown_pct"],
            self.rules["risk_per_trade_pct"],
        )

    # ──────────────────────────────────────────────────────────────────
    # AUTO-DETECTION
    # ──────────────────────────────────────────────────────────────────

    def _detect_prop_firm(self):
        try:
            account     = self.mt5.get_account_verification()
            server      = account.get("server", "").lower()
            search_str  = server

            for firm_id, rules in PROP_FIRM_RULES.items():
                if firm_id == "generic":
                    continue
                for kw in rules.get("server_keywords", []):
                    if kw.lower() in search_str:
                        self.rules     = rules
                        self.firm_name = rules["name"]
                        return

            self.rules     = PROP_FIRM_RULES["generic"]
            self.firm_name = "Generic Funded Account"
        except Exception as exc:
            log.warning("Prop firm detection failed: %s — using generic rules.", exc)
            self.rules     = PROP_FIRM_RULES["generic"]
            self.firm_name = "Generic Funded Account"

    # ──────────────────────────────────────────────────────────────────
    # RISK DASHBOARD
    # ──────────────────────────────────────────────────────────────────

    def get_risk_dashboard(self) -> dict:
        """Safe — never raises; returns empty defaults on error."""
        try:
            daily = self.mt5.get_daily_pnl()
            dd    = self.mt5.get_total_drawdown()
        except Exception as exc:
            log.debug("Risk dashboard data error: %s", exc)
            return {
                "firm": self.firm_name, "status": "⚠️ DATA ERROR",
                "trading_halted": self.trading_halted,
                "halt_reason": self.halt_reason,
            }

        daily_limit = self.rules.get("daily_loss_limit_pct")
        max_dd      = self.rules["max_drawdown_pct"]

        daily_pnl_pct  = abs(min(daily["daily_pnl_pct"], 0))
        total_dd_pct   = dd["drawdown_pct"]

        daily_usage = (daily_pnl_pct / daily_limit * 100) if daily_limit else 0
        dd_usage    = (total_dd_pct  / max_dd      * 100) if max_dd      else 0
        status      = self._determine_status(daily_usage, dd_usage)

        # Remaining daily loss budget
        daily_remaining = 0.0
        if daily_limit:
            start_bal      = daily.get("daily_start_balance") or self.mt5.starting_balance or 0
            daily_remaining = max((daily_limit / 100 * start_bal) - abs(min(daily["daily_pnl"], 0)), 0)

        open_positions = self.mt5.get_open_position_count()

        return {
            "firm":                     self.firm_name,
            "balance":                  daily["current_balance"],
            "equity":                   daily["current_equity"],
            "daily_pnl":                daily["daily_pnl"],
            "daily_pnl_pct":            daily["daily_pnl_pct"],
            "daily_limit_remaining":    round(daily_remaining, 2),
            "daily_limit_usage_pct":    round(daily_usage, 2),
            "total_drawdown_pct":        round(total_dd_pct, 2),
            "total_drawdown_usage_pct": round(dd_usage, 2),
            "dd_buffer_usd":            dd["buffer_usd"],
            "status":                   status,
            "trading_halted":           self.trading_halted,
            "halt_reason":              self.halt_reason,
            "trades_today":             self.trades_today_count,
            "max_trades":               self.rules.get("max_trades_per_day", 200),
            "open_positions":           open_positions,
            "max_positions":            self.rules.get("max_open_positions", 10),
            "commissions":              round(self.commissions_paid_today, 2),
            "net_pnl":                  round(daily["daily_pnl"] - self.commissions_paid_today, 2),
        }

    def _determine_status(self, daily_usage: float, dd_usage: float) -> str:
        max_usage = max(daily_usage, dd_usage)
        if self.trading_halted or max_usage >= 100:
            return "⛔ HALT"
        elif max_usage >= 80:
            return "🔴 DANGER"
        elif max_usage >= 50:
            return "⚠️ CAUTION"
        return "✅ SAFE"

    # ──────────────────────────────────────────────────────────────────
    # TRADE REGISTRATION
    # ──────────────────────────────────────────────────────────────────

    def register_trade(self, symbol: str, lots: float):
        """Track commissions and trade counts after a successful fill."""
        self.trades_today_count += 1
        asset_class = _asset_class(symbol)
        rate = self.rules.get("commissions", {}).get(asset_class, 0.0)
        self.commissions_paid_today += lots * rate

    # ──────────────────────────────────────────────────────────────────
    # PRE-TRADE VALIDATION
    # ──────────────────────────────────────────────────────────────────

    def validate_trade(self, symbol: str, lot_size: float,
                       sl_pips: float, is_buy: bool,
                       tp_pips: float = 0.0, spread_pips: float = 0.0,
                       open_assets: list = None) -> tuple:
        """
        Full pre-trade checklist.
        Returns: (allowed: bool, reason: str, adjusted_lot: float)
        """
        if self.trading_halted:
            return False, f"⛔ Trading halted: {self.halt_reason}", 0.0

        # FundingPips extended protection gate (runs first)
        if self._fp_protection:
            ok, reason, adj_lot = self._fp_protection.validate_trade(
                asset=symbol, lot_size=lot_size, sl_pips=sl_pips,
                tp_pips=tp_pips, is_buy=is_buy,
                spread_pips=spread_pips, open_assets=open_assets or [],
            )
            if not ok:
                return False, reason, 0.0
            lot_size = adj_lot  # use FP-adjusted size going forward

        # ── Max trades per day ──
        max_trades = self.rules.get("max_trades_per_day", 200)
        if self.trades_today_count >= max_trades:
            return False, f"⛔ Max daily trades ({max_trades}) reached", 0.0

        # ── Allowed instruments ──
        allowed_instruments = self.rules.get("allowed_instruments")
        if allowed_instruments and symbol not in allowed_instruments:
            return False, f"⛔ {symbol} not allowed by {self.firm_name}", 0.0

        # ── Open positions cap ──
        max_positions  = self.rules.get("max_open_positions", 10)
        open_positions = self.mt5.get_open_position_count()
        if open_positions >= max_positions:
            return False, f"⛔ Max open positions ({max_positions}) reached", 0.0

        # ── Stop-loss required ──
        if sl_pips <= 0:
            return False, "⛔ Stop loss is REQUIRED on every trade", 0.0

        # ── Fetch live P&L/drawdown ──
        try:
            daily = self.mt5.get_daily_pnl()
            dd    = self.mt5.get_total_drawdown()
        except Exception as exc:
            return False, f"⛔ Risk data unavailable: {exc}", 0.0

        asset_class   = _asset_class(symbol)
        adjusted_lot  = lot_size
        checks: list  = []

        # ── Lot limit per asset class ──
        lot_limits = self.rules.get("lot_limits", {})
        max_lots   = lot_limits.get(asset_class, 100.0)
        if adjusted_lot > max_lots:
            adjusted_lot = max_lots
            checks.append(f"⚠️ Lot capped at {max_lots} ({asset_class})")

        # ── Max drawdown check ──
        max_dd = self.rules["max_drawdown_pct"]
        if dd["drawdown_pct"] >= max_dd:
            self._trigger_halt("Maximum drawdown breached")
            return False, f"⛔ Max drawdown {max_dd}% breached ({dd['drawdown_pct']:.2f}%)", 0.0
        checks.append("✅ Drawdown OK")

        # ── Drawdown approaching → halve size ──
        if dd["drawdown_pct"] >= (max_dd - 1.0):
            adjusted_lot = round(adjusted_lot * 0.5, 2)
            checks.append(f"⚠️ DD approaching — lot halved to {adjusted_lot}")

        # ── Daily loss limit ──
        daily_limit = self.rules.get("daily_loss_limit_pct")
        if daily_limit:
            thresholds = self.rules.get(
                "emergency_thresholds",
                {"warn": daily_limit * 0.8, "close": daily_limit * 0.9, "halt": daily_limit},
            )
            daily_loss_pct = abs(min(daily["daily_pnl_pct"], 0))
            if daily_loss_pct >= thresholds["halt"]:
                self._trigger_halt("Daily loss limit breached")
                return False, f"⛔ Daily loss {daily_limit}% breached ({daily_loss_pct:.2f}%)", 0.0
            elif daily_loss_pct >= thresholds.get("warn", daily_limit):
                checks.append(f"⚠️ Daily loss approaching ({daily_loss_pct:.2f}%)")
            else:
                checks.append("✅ Daily loss OK")
        else:
            checks.append("✅ No daily loss limit")

        # ── Risk per trade ──
        risk_pct     = self.rules["risk_per_trade_pct"]
        balance      = max(daily["current_balance"], 1.0)
        max_risk_usd = balance * (risk_pct / 100)
        # Approximate: lot × sl_pips × $10/pip/lot (standard FOREX)
        trade_risk_usd = adjusted_lot * sl_pips * 10.0
        if trade_risk_usd > max_risk_usd:
            adjusted_lot = round(max_risk_usd / (sl_pips * 10.0), 2)
            checks.append(f"⚠️ Risk capped — lot → {adjusted_lot}")
        else:
            checks.append(f"✅ Trade risk ${trade_risk_usd:.2f} ≤ ${max_risk_usd:.2f}")

        adjusted_lot = max(adjusted_lot, 0.01)
        log.info("Pre-trade: %s", " | ".join(checks))
        return True, "All checks passed", adjusted_lot

    # ──────────────────────────────────────────────────────────────────
    # EMERGENCY PROTOCOLS
    # ──────────────────────────────────────────────────────────────────

    def _trigger_halt(self, reason: str):
        self.trading_halted = True
        self.halt_reason    = reason
        self.violations_log.append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "type":      "HALT",
            "reason":    reason,
        })
        log.critical("⛔ TRADING HALTED: %s", reason)

    async def emergency_daily_limit_hit(self) -> dict:
        log.critical("🚨 DAILY LIMIT HIT — Executing emergency protocol")
        close_results  = await self.mt5.close_all_positions()
        cancel_results = await self.mt5.cancel_all_pending_orders()
        self._trigger_halt("DAILY LIMIT HIT — Trading locked until next calendar day")
        return {
            "protocol":          "daily_limit_emergency",
            "positions_closed":  len(close_results),
            "orders_cancelled":  len(cancel_results),
            "status":            "Trading locked until next day",
        }

    async def emergency_drawdown_breach(self) -> dict:
        log.critical("🚨 MAX DRAWDOWN BREACHED — Account blown")
        close_results  = await self.mt5.close_all_positions()
        cancel_results = await self.mt5.cancel_all_pending_orders()
        self._trigger_halt("ACCOUNT BLOWN — Max drawdown breached. Contact prop firm.")
        return {
            "protocol":          "drawdown_breach_emergency",
            "positions_closed":  len(close_results),
            "orders_cancelled":  len(cancel_results),
            "status":            "⛔ ALL TRADING PERMANENTLY HALTED",
        }

    async def check_and_enforce(self) -> str:
        """
        Run every cycle to check limits and trigger emergency protocols.
        Returns the current status string.
        """
        # FundingPips full cycle check (most restrictive — runs first)
        if self._fp_protection:
            fp_status = await self._fp_protection.check_and_enforce()
            if "HALTED" in fp_status or "BLOWN" in fp_status or "HIT" in fp_status:
                self.trading_halted = True
                self.halt_reason    = fp_status
                return fp_status

        if self.trading_halted:
            return f"⛔ HALTED: {self.halt_reason}"

        try:
            daily = self.mt5.get_daily_pnl()
            dd    = self.mt5.get_total_drawdown()
        except Exception as exc:
            log.warning("check_and_enforce: data error — %s", exc)
            return "⚠️ DATA ERROR"

        daily_limit = self.rules.get("daily_loss_limit_pct")
        max_dd      = self.rules["max_drawdown_pct"]

        # Max drawdown — most severe; check first
        if dd["drawdown_pct"] >= max_dd:
            await self.emergency_drawdown_breach()
            return "⛔ ACCOUNT BLOWN"

        # Daily loss
        if daily_limit and daily["daily_pnl"] < 0:
            thresholds = self.rules.get(
                "emergency_thresholds",
                {"warn": daily_limit * 0.8, "close": daily_limit * 0.9, "halt": daily_limit},
            )
            daily_loss_pct = abs(daily["daily_pnl_pct"])
            if daily_loss_pct >= thresholds["halt"]:
                await self.emergency_daily_limit_hit()
                return "⛔ DAILY LIMIT HIT"
            elif daily_loss_pct >= thresholds.get("close", daily_limit * 0.9):
                log.critical("🚨 DAILY LOSS %.2f%% — closing positions", daily_loss_pct)
                await self.mt5.close_all_positions()
                return "🔴 POSITIONS CLOSED"
            elif daily_loss_pct >= thresholds.get("warn", daily_limit * 0.8):
                log.warning("⚠️ DAILY LOSS WARNING: %.2f%% → limit %.1f%%",
                            daily_loss_pct, daily_limit)
                return "🔴 DANGER"

        # Drawdown approaching
        if dd["drawdown_pct"] >= (max_dd - 1.0):
            log.warning("⚠️ DRAWDOWN WARNING: %.2f%% → limit %.1f%%",
                        dd["drawdown_pct"], max_dd)
            return "🔴 DANGER"

        # Compute usage
        daily_usage = (abs(min(daily["daily_pnl_pct"], 0)) / daily_limit * 100) if daily_limit else 0
        dd_usage    = dd["drawdown_pct"] / max_dd * 100
        max_usage   = max(daily_usage, dd_usage)

        if max_usage >= 80:
            return "🔴 DANGER"
        if max_usage >= 50:
            return "⚠️ CAUTION"
        return "✅ SAFE"

    # ──────────────────────────────────────────────────────────────────
    # DAILY REPORT
    # ──────────────────────────────────────────────────────────────────

    def generate_daily_report(self, trades_today: list) -> dict:
        daily = self.mt5.get_daily_pnl()
        dd    = self.mt5.get_total_drawdown()

        wins     = [t for t in trades_today if t.get("pnl", 0) > 0]
        win_rate = len(wins) / len(trades_today) * 100 if trades_today else 0

        best  = max(trades_today, key=lambda t: t.get("pnl", 0), default={})
        worst = min(trades_today, key=lambda t: t.get("pnl", 0), default={})

        daily_limit = self.rules.get("daily_loss_limit_pct") or 0
        max_dd      = self.rules["max_drawdown_pct"]
        daily_usage = abs(min(daily["daily_pnl_pct"], 0)) / daily_limit * 100 if daily_limit else 0

        tomorrow_max_risk = daily["current_balance"] * (daily_limit / 100) if daily_limit else 0

        if dd["drawdown_pct"] > (max_dd * 0.7):
            recommendation = "🔴 REDUCE SIZE — Drawdown over 70% of limit"
        elif daily_usage > 60:
            recommendation = "⚠️ TAKE DAY OFF — Heavy daily loss today"
        elif win_rate > 60 and daily["daily_pnl"] > 0:
            recommendation = "✅ CONTINUE — Profitable and disciplined"
        else:
            recommendation = "⚠️ REDUCE SIZE — Rebuild confidence"

        return {
            "date":                   datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "firm":                   self.firm_name,
            "trades_taken":           len(trades_today),
            "win_rate_pct":           round(win_rate, 1),
            "gross_pnl":              daily["daily_pnl"],
            "commissions":            self.commissions_paid_today,
            "net_pnl":                daily["daily_pnl"] - self.commissions_paid_today,
            "daily_pnl_pct":          daily["daily_pnl_pct"],
            "best_trade":             {"symbol": best.get("symbol","N/A"), "pnl": best.get("pnl",0)},
            "worst_trade":            {"symbol": worst.get("symbol","N/A"), "pnl": worst.get("pnl",0)},
            "daily_limit_used_pct":   round(daily_usage, 2),
            "total_drawdown_pct":      round(dd["drawdown_pct"], 2),
            "violations":             self.violations_log,
            "account_status":         "Active" if dd["drawdown_pct"] < max_dd else "Restricted",
            "tomorrow_max_risk_usd":  round(tomorrow_max_risk, 2),
            "recommendation":         recommendation,
        }
